import sys
import asyncio
sys.path.insert(0, '.')
from services.grok_service import GrokService

async def main():
    grok = GrokService()
    
    # Test recommandations
    print("=== TEST RECOMMANDATIONS GROK ===")
    recs = await grok.get_stock_recommendations(count=10)
    for r in recs:
        print(f"  {r['symbol']}: {r.get('reason', 'N/A')}")
    
    # Test analyse et décision
    print("\n=== TEST ANALYSE & DECISION ===")
    decision = await grok.analyze_and_decide(
        available_cash=50000,
        current_positions=[],
        recent_trades=[],
        market_movers=[
            {"symbol": "TSLA", "price": 250.0},
            {"symbol": "NVDA", "price": 800.0},
            {"symbol": "PLTR", "price": 45.0},
        ],
        portfolio_pnl=0,
        portfolio_pnl_pct=0,
        session_target_pct=10.0,
        initial_capital=50000,
        time_remaining_hours=5.0,
    )
    
    for k, v in decision.items():
        if k != 'raw_response':
            print(f"  {k}: {v}")

asyncio.run(main())
