"""
GrokTrade - Test complet de toutes les fonctionnalités
Execute: .\.venv39\Scripts\python.exe test_all.py
"""
import asyncio
import sys
import traceback

# Compteurs
passed = 0
failed = 0
errors = []


def test_result(name, success, detail=""):
    global passed, failed, errors
    if success:
        passed += 1
        print(f"  ✅ {name}: OK {detail}")
    else:
        failed += 1
        errors.append(f"{name}: {detail}")
        print(f"  ❌ {name}: FAIL {detail}")


async def main():
    global passed, failed

    print("=" * 60)
    print("🧪 GrokTrade - Test complet")
    print("=" * 60)

    # ══════════════════════════════════════════════════════════
    # 1. TEST CONFIG
    # ══════════════════════════════════════════════════════════
    print("\n📋 1. Configuration")
    try:
        from config import settings
        test_result("ALPACA_API_KEY", bool(settings.ALPACA_API_KEY), f"({len(settings.ALPACA_API_KEY)} chars)")
        test_result("ALPACA_API_SECRET", bool(settings.ALPACA_API_SECRET), f"({len(settings.ALPACA_API_SECRET)} chars)")
        test_result("OPENROUTER_API_KEY", bool(settings.OPENROUTER_API_KEY), f"({len(settings.OPENROUTER_API_KEY)} chars)")
        test_result("SUPABASE_URL", bool(settings.SUPABASE_URL), f"({settings.SUPABASE_URL[:30]}...)")
        test_result("SUPABASE_ANON_KEY", bool(settings.SUPABASE_ANON_KEY), f"({len(settings.SUPABASE_ANON_KEY)} chars)")
        test_result("TARGET_PNL_PCT", settings.TARGET_PNL_PCT == 20.0, f"= {settings.TARGET_PNL_PCT}%")
        test_result("ANALYSIS_INTERVAL", settings.ANALYSIS_INTERVAL_SEC == 45, f"= {settings.ANALYSIS_INTERVAL_SEC}s")
        test_result("MAX_POSITIONS", settings.MAX_POSITIONS == 8, f"= {settings.MAX_POSITIONS}")
        test_result("STOP_LOSS_PCT", settings.STOP_LOSS_PCT == 4.0, f"= {settings.STOP_LOSS_PCT}%")
        test_result("TAKE_PROFIT_PCT", settings.TAKE_PROFIT_PCT == 5.0, f"= {settings.TAKE_PROFIT_PCT}%")
        test_result("MIN_CONFIDENCE", settings.MIN_CONFIDENCE == 60, f"= {settings.MIN_CONFIDENCE}")
    except Exception as e:
        test_result("Config import", False, str(e))

    # ══════════════════════════════════════════════════════════
    # 2. TEST ALPACA
    # ══════════════════════════════════════════════════════════
    print("\n🏦 2. Alpaca Paper Trading")
    try:
        from services.alpaca_service import AlpacaService
        alpaca = AlpacaService()

        # Account
        account = alpaca.get_account()
        test_result("get_account()", bool(account.get("cash")), f"cash=${float(account['cash']):,.2f}")

        # Positions
        positions = alpaca.get_positions()
        test_result("get_positions()", isinstance(positions, list), f"{len(positions)} positions")

        # Market clock
        clock = alpaca.get_clock()
        test_result("get_clock()", "is_open" in clock, f"marché {'ouvert' if clock.get('is_open') else 'fermé'}")

        # is_market_open
        is_open = alpaca.is_market_open()
        test_result("is_market_open()", isinstance(is_open, bool), f"= {is_open}")

        # Latest quote
        quote = alpaca.get_latest_quote("AAPL")
        test_result("get_latest_quote(AAPL)", bool(quote and quote.get("mid_price")),
                     f"${quote['mid_price']:.2f}" if quote and quote.get('mid_price') else "N/A")

        # Bulk quotes
        quotes = alpaca.get_latest_quotes_bulk(["TSLA", "NVDA", "AAPL"])
        test_result("get_latest_quotes_bulk()", len(quotes) >= 2, f"{len(quotes)} quotes récupérées")

        # Bars
        bars = alpaca.get_bars("AAPL", days=2)
        test_result("get_bars(AAPL)", len(bars) > 0, f"{len(bars)} barres")

    except Exception as e:
        test_result("Alpaca import/init", False, str(e))
        traceback.print_exc()

    # ══════════════════════════════════════════════════════════
    # 3. TEST SUPABASE
    # ══════════════════════════════════════════════════════════
    print("\n🗄️ 3. Supabase (Base de données)")
    try:
        from services.supabase_service import SupabaseService
        db = SupabaseService()

        # Test session create
        session = db.create_session(50000.0)
        session_id = session["id"]
        test_result("create_session()", bool(session_id), f"id={session_id[:8]}...")

        # Test save trade
        trade = db.save_trade(
            session_id=session_id,
            symbol="TEST",
            side="buy",
            quantity=10,
            price=100.0,
            total_value=1000.0,
            reasoning="Test automatique"
        )
        test_result("save_trade(buy)", bool(trade.get("id")), f"id={trade['id'][:8]}...")

        # Test save sell trade avec P&L
        sell_trade = db.save_trade(
            session_id=session_id,
            symbol="TEST",
            side="sell",
            quantity=10,
            price=105.0,
            total_value=1050.0,
            pnl=50.0,
            pnl_percent=5.0,
            reasoning="Test vente avec profit"
        )
        test_result("save_trade(sell+pnl)", bool(sell_trade.get("id")), f"P&L=$50")

        # Test get trades
        trades = db.get_trades(session_id, limit=10)
        test_result("get_trades()", len(trades) >= 2, f"{len(trades)} trades")

        # Test get recent trades
        recent = db.get_recent_trades(session_id, limit=50)
        test_result("get_recent_trades()", len(recent) >= 2, f"{len(recent)} trades récents")

        # Test reflection
        refl = db.save_reflection(
            session_id=session_id,
            reflection_type="analysis",
            market_analysis="Test analyse marché",
            portfolio_review="Test revue portfolio",
            decision="Hold - test",
            confidence_score=75.0,
            current_capital=50000.0,
            current_pnl=0,
            current_pnl_percent=0,
            action_taken="hold",
            raw_ai_response='{"test": true}'
        )
        test_result("save_reflection()", bool(refl.get("id")), f"id={refl['id'][:8]}...")

        # Test get reflections
        refls = db.get_reflections(session_id, limit=10)
        test_result("get_reflections()", len(refls) >= 1, f"{len(refls)} réflexions")

        # Test portfolio snapshot
        snap = db.save_portfolio_snapshot(
            session_id=session_id,
            total_value=50000.0,
            cash=45000.0,
            positions_value=5000.0,
            pnl=0,
            pnl_percent=0,
            positions_count=1
        )
        test_result("save_portfolio_snapshot()", bool(snap.get("id")), f"id={snap['id'][:8]}...")

        # Test portfolio history
        history = db.get_portfolio_history(session_id)
        test_result("get_portfolio_history()", len(history) >= 1, f"{len(history)} snapshots")

        # Test session stats
        stats = db.get_session_stats(session_id)
        test_result("get_session_stats()", "win_rate" in stats and "best_trade_pnl" in stats,
                     f"trades={stats['total_trades']}, win_rate={stats['win_rate']:.0f}%, "
                     f"best=${stats['best_trade_pnl']:+.2f}")

        # Test end session
        db.end_session(
            session_id=session_id,
            final_capital=50050.0,
            total_pnl=50.0,
            total_pnl_percent=0.1,
            trades_count=2,
            winning_trades=1,
            losing_trades=0
        )
        test_result("end_session()", True, "session terminée")

        # Test config
        config_val = db.get_config("initial_capital")
        test_result("get_config()", config_val is not None, f"initial_capital={config_val}")

    except Exception as e:
        test_result("Supabase import/init", False, str(e))
        traceback.print_exc()

    # ══════════════════════════════════════════════════════════
    # 4. TEST GROK (OpenRouter)
    # ══════════════════════════════════════════════════════════
    print("\n🤖 4. Grok AI (via OpenRouter)")
    try:
        from services.grok_service import GrokService
        grok = GrokService()

        # Test recommandations
        recs = await grok.get_stock_recommendations(count=5)
        test_result("get_stock_recommendations()", len(recs) >= 3,
                     f"{len(recs)} recommandations: {', '.join(r['symbol'] for r in recs[:5])}")

        # Test analyse et décision
        decision = await grok.analyze_and_decide(
            available_cash=47500.0,
            current_positions=[],
            recent_trades=[],
            market_movers=[
                {"symbol": "TSLA", "price": 250.0, "spread": 0.05, "volume": 1000, "change_pct": 2.5},
                {"symbol": "NVDA", "price": 800.0, "spread": 0.10, "volume": 500, "change_pct": 1.2},
            ],
            portfolio_pnl=0,
            portfolio_pnl_pct=0,
            session_target_pct=20.0,
            initial_capital=50000.0,
            time_remaining_hours=5.0,
            session_stats={"total_trades": 0, "winning_trades": 0, "losing_trades": 0,
                          "win_rate": 0, "best_trade_pnl": 0, "worst_trade_pnl": 0, "avg_trade_pnl": 0},
        )
        action = decision.get("action", "unknown")
        symbol = decision.get("symbol", "N/A")
        confidence = decision.get("confidence", 0)
        test_result("analyze_and_decide()", action in ["buy", "sell", "hold"],
                     f"action={action.upper()} {symbol} (confiance: {confidence}%)")

        # Vérifier que la réponse a tous les champs nécessaires
        required = ["action", "reasoning", "market_analysis", "raw_response"]
        has_all = all(k in decision for k in required)
        test_result("Champs JSON complets", has_all,
                     f"{'OK' if has_all else 'manque: ' + str([k for k in required if k not in decision])}")

    except Exception as e:
        test_result("Grok import/init", False, str(e))
        traceback.print_exc()

    # ══════════════════════════════════════════════════════════
    # 5. TEST AGENT SNIPER (init seulement)
    # ══════════════════════════════════════════════════════════
    print("\n🎯 5. Agent SNIPER")
    try:
        from services.sniper_agent import SniperAgent
        agent = SniperAgent()
        test_result("SniperAgent init", True, "agent créé")

        status = agent.get_status()
        test_result("get_status()", "portfolio_value" in status and "is_running" in status,
                     f"portfolio=${status['portfolio_value']:,.2f}, running={status['is_running']}")

    except Exception as e:
        test_result("Agent import/init", False, str(e))
        traceback.print_exc()

    # ══════════════════════════════════════════════════════════
    # RÉSUMÉ
    # ══════════════════════════════════════════════════════════
    print("\n" + "=" * 60)
    total = passed + failed
    print(f"📊 RÉSULTAT: {passed}/{total} tests passés")
    if failed > 0:
        print(f"❌ {failed} test(s) échoué(s):")
        for e in errors:
            print(f"   - {e}")
    else:
        print("🎉 TOUS LES TESTS SONT PASSÉS!")
    print("=" * 60)

    return failed == 0


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
