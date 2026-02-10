import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional
import pytz

from config import settings
from services.alpaca_service import AlpacaService
from services.grok_service import GrokService
from services.supabase_service import SupabaseService

logger = logging.getLogger(__name__)
PARIS_TZ = pytz.timezone("Europe/Paris")


class SniperAgent:
    """Agent Trader IA "SNIPER" - Trade chaque minute avec Grok"""

    def __init__(self):
        self.alpaca = AlpacaService()
        self.grok = GrokService()
        self.db = SupabaseService()

        self.session_id: Optional[str] = None
        self.initial_capital: float = settings.INITIAL_CAPITAL
        self.is_running: bool = False
        self.watchlist: list = []
        self._ws_clients: list = []  # WebSocket clients
        self._cycle_count: int = 0
        self._recently_sold_at_loss: dict = {}  # {symbol: cycle_sold} - anti-rebuy
        self._position_buy_cycle: dict = {}  # {symbol: cycle_bought} - temps de détention minimum
        self.MIN_HOLD_CYCLES = 10  # Garder une position au moins 10 cycles (~7.5 min)

        # Capital virtuel — l'agent gère ses propres $50K, pas le solde Alpaca
        self.virtual_cash: float = settings.INITIAL_CAPITAL
        self.realized_pnl: float = 0.0  # P&L réalisé (somme des ventes)

        logger.info("🎯 Agent SNIPER initialisé")

    def register_ws_client(self, ws):
        self._ws_clients.append(ws)

    def unregister_ws_client(self, ws):
        if ws in self._ws_clients:
            self._ws_clients.remove(ws)

    async def broadcast(self, data: dict):
        """Envoie des données à tous les clients WebSocket"""
        import json
        message = json.dumps(data, default=str)
        disconnected = []
        for ws in self._ws_clients:
            try:
                await ws.send_text(message)
            except Exception:
                disconnected.append(ws)
        for ws in disconnected:
            self.unregister_ws_client(ws)

    # ── Démarrage / Arrêt ─────────────────────────────────────
    def _check_trading_hours(self) -> dict:
        """Vérifie si on est dans les heures de trading (15h30-22h Paris)"""
        now = datetime.now(PARIS_TZ)
        weekday = now.weekday()  # 0=lundi, 6=dimanche

        # Pas de trading le week-end
        if weekday >= 5:
            return {"allowed": False, "reason": f"Week-end ({now.strftime('%A')})", "now": now}

        # Heures de trading: 15h30 - 22h00 Paris
        market_open = now.replace(hour=15, minute=30, second=0, microsecond=0)
        market_close = now.replace(hour=22, minute=0, second=0, microsecond=0)

        if now < market_open:
            return {"allowed": False, "reason": f"Marché pas encore ouvert (ouverture 15h30, il est {now.strftime('%H:%M')})", "now": now}
        if now >= market_close:
            return {"allowed": False, "reason": f"Marché fermé (fermeture 22h00, il est {now.strftime('%H:%M')})", "now": now}

        return {"allowed": True, "reason": "OK", "now": now}

    async def start(self):
        """Démarre l'agent trader — reprend la session existante si possible"""
        if self.is_running:
            logger.warning("Agent déjà en cours")
            return

        # 1. Vérifier les heures de trading
        hours_check = self._check_trading_hours()
        if not hours_check["allowed"]:
            msg = f"🚫 Trading impossible: {hours_check['reason']}"
            logger.warning(msg)
            await self.broadcast({"type": "error", "message": msg})
            raise Exception(msg)

        logger.info("🚀 Démarrage de l'agent SNIPER...")

        # 2. Vérifier le marché via Alpaca
        clock = self.alpaca.get_clock()
        logger.info(f"Marché ouvert (Alpaca): {clock.get('is_open', False)}")

        # 3. Chercher une session à reprendre (active ou en pause)
        existing_session = self.db.get_resumable_session()

        if existing_session:
            # ── REPRISE de session existante ──
            self.session_id = existing_session["id"]
            self.virtual_cash = float(existing_session.get("virtual_cash") or self.initial_capital)
            self.realized_pnl = float(existing_session.get("realized_pnl") or 0.0)
            self._cycle_count = int(existing_session.get("cycle_count") or 0)

            # Remettre la session en "active" si elle était en pause
            if existing_session["status"] == "paused":
                self.db.resume_session(self.session_id)

            logger.info(f"♻️ REPRISE session {self.session_id}")
            logger.info(f"   Cash virtuel: ${self.virtual_cash:,.2f}")
            logger.info(f"   P&L réalisé: ${self.realized_pnl:+,.2f}")
            logger.info(f"   Cycle: #{self._cycle_count}")
        else:
            # ── NOUVELLE session ──
            # Vider les positions existantes pour repartir propre
            existing_positions = self.alpaca.get_positions()
            if existing_positions:
                logger.info(f"Liquidation de {len(existing_positions)} positions existantes...")
                self.alpaca.close_all_positions()
                await asyncio.sleep(2)

            # Annuler les ordres en cours
            self.alpaca.cancel_all_orders()

            # Réinitialiser le capital virtuel
            self.virtual_cash = self.initial_capital
            self.realized_pnl = 0.0
            self._cycle_count = 0

            # Créer une session
            session = self.db.create_session(self.initial_capital)
            self.session_id = session["id"]

            # Sauvegarder l'état initial
            self.db.update_session_state(self.session_id, self.virtual_cash, self.realized_pnl, 0)

            logger.info(f"🆕 Nouvelle session: {self.session_id} | Capital: ${self.initial_capital:,.2f}")

        self._recently_sold_at_loss = {}
        self._position_buy_cycle = {}

        # Charger la watchlist via Grok
        await self._load_watchlist()

        self.is_running = True
        await self.broadcast({"type": "agent_status", "status": "running", "session_id": self.session_id})

        logger.info("✅ Agent SNIPER démarré!")

    def _calc_virtual_portfolio(self) -> dict:
        """Calcule le portfolio virtuel basé sur le capital de $50K"""
        positions = self.alpaca.get_positions()
        positions_value = sum(float(p.get("market_value", 0)) for p in positions)
        unrealized_pnl = sum(float(p.get("unrealized_pl", 0)) for p in positions)
        total_value = self.virtual_cash + positions_value
        total_pnl = total_value - self.initial_capital
        pnl_pct = (total_pnl / self.initial_capital) * 100 if self.initial_capital > 0 else 0

        return {
            "portfolio_value": total_value,
            "cash": self.virtual_cash,
            "positions_value": positions_value,
            "positions": positions,
            "unrealized_pnl": unrealized_pnl,
            "realized_pnl": self.realized_pnl,
            "total_pnl": total_pnl,
            "pnl_percent": pnl_pct,
            "positions_count": len(positions),
        }

    async def stop(self, reason: str = "manual"):
        """Arrête l'agent trader — met en pause (ne perd pas l'état)"""
        self.is_running = False
        logger.info(f"🛑 Arrêt de l'agent SNIPER (raison: {reason})...")

        if self.session_id:
            vp = self._calc_virtual_portfolio()

            if reason == "market_close":
                # Fin de journée → on termine la session proprement
                stats = self.db.get_session_stats(self.session_id)
                self.db.end_session(
                    session_id=self.session_id,
                    final_capital=vp["portfolio_value"],
                    total_pnl=vp["total_pnl"],
                    total_pnl_percent=vp["pnl_percent"],
                    trades_count=stats["total_trades"],
                    winning_trades=stats["winning_trades"],
                    losing_trades=stats["losing_trades"]
                )
                logger.info(f"📊 Session TERMINÉE (fin de marché) | P&L: ${vp['total_pnl']:+.2f} ({vp['pnl_percent']:+.2f}%)")
            else:
                # Arrêt manuel ou crash → PAUSE, on garde l'état pour reprendre
                self.db.pause_session(
                    session_id=self.session_id,
                    virtual_cash=self.virtual_cash,
                    realized_pnl=self.realized_pnl,
                    cycle_count=self._cycle_count
                )
                logger.info(f"⏸️ Session en PAUSE | Cash: ${self.virtual_cash:,.2f} | P&L réalisé: ${self.realized_pnl:+,.2f}")

        await self.broadcast({"type": "agent_status", "status": "stopped"})

    # ── Boucle principale ─────────────────────────────────────
    async def trading_loop(self):
        """Boucle de trading principale - appelée chaque ~45 secondes"""
        if not self.is_running or not self.session_id:
            return

        # Vérifier les heures de trading (15h30-22h Paris, pas le week-end)
        hours_check = self._check_trading_hours()
        if not hours_check["allowed"]:
            logger.info(f"⏰ {hours_check['reason']} - arrêt automatique du trading")
            await self.stop(reason="market_close")
            return

        now_paris = hours_check["now"]

        self._cycle_count += 1

        try:
            logger.info(f"━━━ Cycle #{self._cycle_count} | {now_paris.strftime('%H:%M:%S')} ━━━")

            # 1. Récupérer les positions actuelles
            current_positions = self.alpaca.get_positions()

            # 2. Vérifier les stop-loss ET take-profit automatiques
            await self._check_stops(current_positions)
            await self._check_take_profits(current_positions)

            # 3. Recalculer le portfolio virtuel après éventuelles ventes auto
            vp = self._calc_virtual_portfolio()
            available_cash = vp["cash"]
            portfolio_value = vp["portfolio_value"]
            pnl = vp["total_pnl"]
            pnl_pct = vp["pnl_percent"]
            current_positions = vp["positions"]

            # 4. Récupérer les trades récents du DB (augmenté à 50)
            recent_trades = self.db.get_recent_trades(self.session_id, limit=50)

            # 5. Récupérer les stats de session
            session_stats = self.db.get_session_stats(self.session_id)

            # 6. Rafraîchir la watchlist tous les 10 cycles
            if self._cycle_count % 10 == 0:
                await self._load_watchlist()

            # 7. Récupérer des données de marché enrichies
            market_movers = await self._get_market_movers()

            # 8. Calculer le temps restant
            end_time = now_paris.replace(hour=22, minute=0, second=0)
            time_remaining = (end_time - now_paris).total_seconds() / 3600

            # 9. Nettoyer le cache anti-rebuy (expiration après 3 cycles)
            expired = [s for s, c in self._recently_sold_at_loss.items() if self._cycle_count - c > 3]
            for s in expired:
                del self._recently_sold_at_loss[s]

            # 10. Demander à Grok sa décision
            decision = await self.grok.analyze_and_decide(
                available_cash=available_cash,
                current_positions=current_positions,
                recent_trades=recent_trades,
                market_movers=market_movers,
                portfolio_pnl=pnl,
                portfolio_pnl_pct=pnl_pct,
                session_target_pct=settings.TARGET_PNL_PCT,
                initial_capital=self.initial_capital,
                time_remaining_hours=time_remaining,
                session_stats=session_stats,
            )

            # 11. Exécuter les actions (multi-actions supportées)
            actions_executed = await self._execute_decision(decision, available_cash, current_positions)

            # 12. Sauvegarder la réflexion
            self.db.save_reflection(
                session_id=self.session_id,
                reflection_type="review" if self._cycle_count % 5 == 0 else "analysis",
                market_analysis=decision.get("market_analysis", ""),
                portfolio_review=decision.get("portfolio_review", ""),
                decision=decision.get("decision", ""),
                symbols_analyzed=[m.get("symbol", "") for m in market_movers[:10]] if market_movers else [],
                confidence_score=decision.get("confidence", 0),
                current_capital=portfolio_value,
                current_pnl=pnl,
                current_pnl_percent=pnl_pct,
                action_taken=decision.get("action", "hold"),
                action_symbol=decision.get("symbol"),
                action_quantity=decision.get("quantity"),
                raw_ai_response=decision.get("raw_response", ""),
            )

            # 13. Sauvegarder un snapshot du portfolio
            self.db.save_portfolio_snapshot(
                session_id=self.session_id,
                total_value=portfolio_value,
                cash=available_cash,
                positions_value=vp["positions_value"],
                pnl=pnl,
                pnl_percent=pnl_pct,
                positions_count=len(current_positions),
            )

            # 14. Broadcast aux clients WebSocket
            await self.broadcast({
                "type": "trading_update",
                "data": {
                    "timestamp": now_paris.isoformat(),
                    "cycle": self._cycle_count,
                    "portfolio_value": portfolio_value,
                    "cash": available_cash,
                    "pnl": pnl,
                    "pnl_percent": pnl_pct,
                    "positions": current_positions,
                    "positions_count": len(current_positions),
                    "decision": {
                        "action": decision.get("action"),
                        "symbol": decision.get("symbol"),
                        "confidence": decision.get("confidence"),
                        "reasoning": decision.get("reasoning"),
                        "self_review": decision.get("self_review", ""),
                    },
                    "actions_executed": actions_executed,
                    "time_remaining_hours": time_remaining,
                    "win_rate": session_stats.get("win_rate", 0) if session_stats else 0,
                    "realized_pnl": self.realized_pnl,
                    "unrealized_pnl": vp["unrealized_pnl"],
                }
            })

            logger.info(f"💰 Portfolio: ${portfolio_value:,.2f} | P&L: ${pnl:+,.2f} ({pnl_pct:+.2f}%) | "
                        f"Positions: {len(current_positions)} | Actions: {actions_executed} | "
                        f"Action: {decision.get('action', 'hold').upper()} {decision.get('symbol', '')}")

            # 15. Persister l'état dans Supabase (pour reprise après redémarrage)
            self.db.update_session_state(
                session_id=self.session_id,
                virtual_cash=self.virtual_cash,
                realized_pnl=self.realized_pnl,
                cycle_count=self._cycle_count
            )

        except Exception as e:
            logger.error(f"❌ Erreur cycle trading: {e}", exc_info=True)
            await self.broadcast({"type": "error", "message": str(e)})

    # ── Exécution des décisions ───────────────────────────────
    async def _execute_decision(self, decision: dict, available_cash: float,
                                 current_positions: list) -> int:
        """Exécute la ou les décisions de Grok. Retourne le nombre d'actions exécutées."""
        actions_executed = 0

        # Support multi-actions
        actions_list = decision.get("actions", [])
        # Toujours inclure l'action principale si elle existe
        main_action = decision.get("action", "hold").lower()
        if main_action != "hold" and decision.get("symbol"):
            # Vérifier que l'action principale n'est pas déjà dans la liste
            main_in_list = any(
                a.get("symbol") == decision.get("symbol") and a.get("action") == main_action
                for a in actions_list
            )
            if not main_in_list:
                actions_list.insert(0, {
                    "action": main_action,
                    "symbol": decision.get("symbol"),
                    "amount_usd": decision.get("amount_usd"),
                    "quantity": decision.get("quantity"),
                    "confidence": decision.get("confidence", 0),
                    "reasoning": decision.get("reasoning", ""),
                })

        if not actions_list:
            # Pas d'actions multi, utiliser l'action simple
            actions_list = [{
                "action": main_action,
                "symbol": decision.get("symbol"),
                "amount_usd": decision.get("amount_usd"),
                "quantity": decision.get("quantity"),
                "confidence": decision.get("confidence", 0),
                "reasoning": decision.get("reasoning", ""),
            }]

        for act in actions_list:
            action = act.get("action", "hold").lower()
            symbol = act.get("symbol")
            confidence = act.get("confidence", 0)

            # Filtre de confiance minimum
            if confidence < settings.MIN_CONFIDENCE and action != "hold":
                logger.info(f"⏭️ Skip {action} {symbol} - confiance {confidence}% < {settings.MIN_CONFIDENCE}%")
                continue

            if action == "buy" and symbol:
                result = await self._execute_buy(act, available_cash, current_positions)
                if result:
                    actions_executed += 1
                    # Mettre à jour le cash disponible pour les prochains buys
                    available_cash -= result

            elif action == "sell" and symbol:
                result = await self._execute_sell(act, current_positions)
                if result:
                    actions_executed += 1

            else:
                logger.info(f"📊 HOLD | Raison: {act.get('reasoning', 'N/A')[:80]}")

        return actions_executed

    async def _execute_buy(self, act: dict, available_cash: float, current_positions: list) -> float:
        """Exécute un achat. Retourne le montant dépensé ou 0."""
        symbol = act["symbol"]
        amount = act.get("amount_usd", 0)

        # Anti-rebuy: ne pas racheter une action vendue à perte récemment
        if symbol in self._recently_sold_at_loss:
            logger.info(f"🚫 Anti-rebuy: {symbol} vendu à perte au cycle {self._recently_sold_at_loss[symbol]}")
            return 0

        # Valider que le symbole existe sur Alpaca
        if not self.alpaca.is_valid_symbol(symbol):
            logger.warning(f"❌ Symbole {symbol} invalide ou non-tradable sur Alpaca")
            return 0

        if not amount or amount <= 0:
            amount = min(available_cash * 0.08, self.initial_capital * (settings.MAX_POSITION_PCT / 100))

        # Vérifications
        max_per_position = self.initial_capital * (settings.MAX_POSITION_PCT / 100)
        amount = min(amount, max_per_position, available_cash * 0.95)  # Garder 5% de cash

        if amount < 10:
            logger.info(f"Pas assez de cash pour acheter {symbol} (${amount:.2f})")
            return 0

        # Vérifier qu'on n'a pas trop de positions
        if len(current_positions) >= settings.MAX_POSITIONS:
            logger.info(f"Nombre max de positions atteint ({settings.MAX_POSITIONS})")
            return 0

        # Vérifier qu'on ne double pas une position existante (sauf si intentionnel)
        existing = next((p for p in current_positions if p["symbol"] == symbol), None)
        if existing:
            existing_value = float(existing.get("market_value", 0))
            if existing_value + amount > max_per_position:
                amount = max(max_per_position - existing_value, 0)
                if amount < 10:
                    logger.info(f"Position {symbol} déjà à la limite max")
                    return 0

        # Acheter
        order = self.alpaca.buy_stock(symbol, notional=amount)
        if order:
            quote = self.alpaca.get_latest_quote(symbol)
            price = quote["mid_price"] if quote and quote.get("mid_price") else 0
            qty = amount / price if price > 0 else 0

            self.db.save_trade(
                session_id=self.session_id,
                symbol=symbol,
                side="buy",
                quantity=qty,
                price=price,
                total_value=amount,
                order_id=order.get("order_id"),
                status="filled",
                reasoning=act.get("reasoning", ""),
            )
            # Mettre à jour le cash virtuel
            self.virtual_cash -= amount

            # Tracker le cycle d'achat pour le temps de détention minimum
            self._position_buy_cycle[symbol] = self._cycle_count

            logger.info(f"✅ ACHAT {symbol}: ${amount:,.2f} ({act.get('confidence', 0)}% confiance) | Cash virtuel: ${self.virtual_cash:,.2f}")
            await self.broadcast({
                "type": "trade",
                "data": {"side": "buy", "symbol": symbol, "amount": amount,
                         "confidence": act.get("confidence", 0),
                         "reasoning": act.get("reasoning")}
            })
            return amount
        return 0

    async def _execute_sell(self, act: dict, current_positions: list) -> bool:
        """Exécute une vente. Retourne True si réussie."""
        symbol = act["symbol"]
        position = next((p for p in current_positions if p["symbol"] == symbol), None)
        if not position:
            logger.warning(f"Position {symbol} introuvable pour vente")
            return False

        # Temps de détention minimum — bloquer les ventes trop rapides
        buy_cycle = self._position_buy_cycle.get(symbol, 0)
        cycles_held = self._cycle_count - buy_cycle
        if cycles_held < self.MIN_HOLD_CYCLES:
            logger.info(f"⏳ HOLD FORCÉ {symbol}: détenu {cycles_held}/{self.MIN_HOLD_CYCLES} cycles — trop tôt pour vendre")
            return False

        qty = act.get("quantity") or float(position["qty"])
        if isinstance(qty, str) and qty.lower() == "all":
            qty = float(position["qty"])

        sell_result = self.alpaca.sell_stock(symbol, qty=qty)
        if sell_result:
            entry_price = float(position["avg_entry_price"])
            current_price = float(position["current_price"])
            trade_pnl = (current_price - entry_price) * qty
            trade_pnl_pct = ((current_price - entry_price) / entry_price) * 100
            sell_value = current_price * qty

            # Mettre à jour le cash virtuel: on récupère le produit de la vente
            self.virtual_cash += sell_value
            self.realized_pnl += trade_pnl

            # Anti-rebuy si vendu à perte
            if trade_pnl < 0:
                self._recently_sold_at_loss[symbol] = self._cycle_count

            # Nettoyer le tracking de détention
            self._position_buy_cycle.pop(symbol, None)

            self.db.save_trade(
                session_id=self.session_id,
                symbol=symbol,
                side="sell",
                quantity=qty,
                price=current_price,
                total_value=current_price * qty,
                order_id=sell_result.get("order_id", ""),
                status="filled",
                pnl=trade_pnl,
                pnl_percent=trade_pnl_pct,
                reasoning=act.get("reasoning", ""),
            )
            emoji = "🟢" if trade_pnl > 0 else "🔴"
            logger.info(f"{emoji} VENTE {symbol}: {qty} actions | P&L: ${trade_pnl:+,.2f} ({trade_pnl_pct:+.2f}%)")
            await self.broadcast({
                "type": "trade",
                "data": {"side": "sell", "symbol": symbol, "qty": qty,
                         "pnl": trade_pnl, "pnl_pct": trade_pnl_pct,
                         "reasoning": act.get("reasoning")}
            })
            return True
        return False

    # ── Stop-Loss & Take-Profit ─────────────────────────────────
    async def _check_stops(self, positions: list):
        """Vérifie les stop-loss automatiques"""
        for pos in positions:
            symbol = pos["symbol"]
            unrealized_plpc = float(pos.get("unrealized_plpc", 0))
            loss_pct = unrealized_plpc * 100

            # Stop-loss
            if loss_pct <= -settings.STOP_LOSS_PCT:
                logger.warning(f"🛑 STOP-LOSS {symbol}: {loss_pct:.2f}%")
                self.alpaca.close_position(symbol)
                qty = float(pos["qty"])
                entry_price = float(pos["avg_entry_price"])
                current_price = float(pos["current_price"])
                pnl = (current_price - entry_price) * qty
                sell_value = current_price * qty

                # Mettre à jour le cash virtuel
                self.virtual_cash += sell_value
                self.realized_pnl += pnl
                self._recently_sold_at_loss[symbol] = self._cycle_count

                self.db.save_trade(
                    session_id=self.session_id,
                    symbol=symbol,
                    side="sell",
                    quantity=qty,
                    price=current_price,
                    total_value=current_price * qty,
                    status="filled",
                    pnl=pnl,
                    pnl_percent=loss_pct,
                    reasoning=f"STOP-LOSS automatique à {loss_pct:.2f}%",
                )
                await self.broadcast({
                    "type": "stop_loss",
                    "data": {"symbol": symbol, "loss_pct": loss_pct, "pnl": pnl}
                })

    async def _check_take_profits(self, positions: list):
        """Vérifie les take-profit automatiques"""
        for pos in positions:
            symbol = pos["symbol"]
            unrealized_plpc = float(pos.get("unrealized_plpc", 0))
            gain_pct = unrealized_plpc * 100

            # Take-profit automatique
            if gain_pct >= settings.TAKE_PROFIT_PCT:
                logger.info(f"🎯 TAKE-PROFIT {symbol}: +{gain_pct:.2f}%")
                self.alpaca.close_position(symbol)
                qty = float(pos["qty"])
                entry_price = float(pos["avg_entry_price"])
                current_price = float(pos["current_price"])
                pnl = (current_price - entry_price) * qty
                sell_value = current_price * qty

                # Mettre à jour le cash virtuel
                self.virtual_cash += sell_value
                self.realized_pnl += pnl

                self.db.save_trade(
                    session_id=self.session_id,
                    symbol=symbol,
                    side="sell",
                    quantity=qty,
                    price=current_price,
                    total_value=current_price * qty,
                    status="filled",
                    pnl=pnl,
                    pnl_percent=gain_pct,
                    reasoning=f"TAKE-PROFIT automatique à +{gain_pct:.2f}%",
                )
                await self.broadcast({
                    "type": "take_profit",
                    "data": {"symbol": symbol, "gain_pct": gain_pct, "pnl": pnl}
                })

    # ── Watchlist & Movers ────────────────────────────────────
    async def _load_watchlist(self):
        """Charge la watchlist depuis Grok et valide chaque symbole sur Alpaca"""
        logger.info("📋 Chargement de la watchlist via Grok...")
        recommendations = await self.grok.get_stock_recommendations(count=25)

        # Valider chaque symbole sur Alpaca
        valid_symbols = []
        invalid_symbols = []
        for r in recommendations:
            sym = r["symbol"]
            if self.alpaca.is_valid_symbol(sym):
                valid_symbols.append(sym)
            else:
                invalid_symbols.append(sym)
            if len(valid_symbols) >= 15:
                break

        if invalid_symbols:
            logger.warning(f"⚠️ Symboles invalides ignorés: {', '.join(invalid_symbols)}")

        self.watchlist = valid_symbols
        logger.info(f"Watchlist validée ({len(valid_symbols)} symboles): {', '.join(self.watchlist)}")

    async def _get_market_movers(self) -> list:
        """Récupère les données de marché enrichies pour la watchlist"""
        if not self.watchlist:
            await self._load_watchlist()

        try:
            quotes = self.alpaca.get_latest_quotes_bulk(self.watchlist)
            movers = []
            for sym, q in quotes.items():
                ask = q.get("ask_price", 0)
                bid = q.get("bid_price", 0)
                mid = q.get("mid_price", 0)
                spread = ask - bid if ask and bid else 0
                spread_pct = (spread / mid * 100) if mid > 0 else 0

                movers.append({
                    "symbol": sym,
                    "price": mid,
                    "ask": ask,
                    "bid": bid,
                    "spread": spread,
                    "spread_pct": spread_pct,
                    "volume": q.get("ask_size", 0) + q.get("bid_size", 0),
                    "change_pct": q.get("change_pct", 0),
                })
            # Trier par volume décroissant pour montrer les plus actifs en premier
            movers.sort(key=lambda x: x.get("volume", 0), reverse=True)
            return movers
        except Exception as e:
            logger.error(f"Erreur market movers: {e}")
            return []

    async def full_reset(self):
        """Reset complet: vend tout, clean la DB, repart à zéro"""
        logger.info("🔄 RESET COMPLET en cours...")

        # 1. Arrêter l'agent s'il tourne
        if self.is_running:
            self.is_running = False

        # 2. Vendre toutes les positions sur Alpaca
        positions = self.alpaca.get_positions()
        if positions:
            logger.info(f"Liquidation de {len(positions)} positions...")
            self.alpaca.close_all_positions()
            import asyncio
            await asyncio.sleep(3)

        # 3. Annuler tous les ordres
        self.alpaca.cancel_all_orders()

        # 4. Nettoyer TOUTE la base de données
        self.db.clean_all_data()

        # 5. Réinitialiser l'état interne
        self.session_id = None
        self.virtual_cash = self.initial_capital
        self.realized_pnl = 0.0
        self._cycle_count = 0
        self._recently_sold_at_loss = {}
        self._position_buy_cycle = {}
        self.watchlist = []

        logger.info(f"✅ RESET COMPLET terminé — Capital: ${self.initial_capital:,.2f}")
        await self.broadcast({"type": "agent_status", "status": "reset", "capital": self.initial_capital})

        return {"status": "reset", "capital": self.initial_capital}

    # ── Status ────────────────────────────────────────────────
    def get_status(self) -> dict:
        now_paris = datetime.now(PARIS_TZ)
        vp = self._calc_virtual_portfolio()

        return {
            "is_running": self.is_running,
            "session_id": self.session_id,
            "portfolio_value": vp["portfolio_value"],
            "initial_capital": self.initial_capital,
            "cash": vp["cash"],
            "pnl": vp["total_pnl"],
            "pnl_percent": vp["pnl_percent"],
            "realized_pnl": vp["realized_pnl"],
            "unrealized_pnl": vp["unrealized_pnl"],
            "positions_count": vp["positions_count"],
            "watchlist": self.watchlist,
            "current_time_paris": now_paris.isoformat(),
            "market_open": self.alpaca.is_market_open(),
        }
