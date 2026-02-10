import sys
sys.path.insert(0, '.')
from config import settings
from services.alpaca_service import AlpacaService

svc = AlpacaService()

# Test compte
account = svc.get_account()
print("=== COMPTE ALPACA ===")
for k, v in account.items():
    print(f"  {k}: {v}")

# Test marché
clock = svc.get_clock()
print("\n=== MARCHE ===")
for k, v in clock.items():
    print(f"  {k}: {v}")

# Test positions
positions = svc.get_positions()
print(f"\n=== POSITIONS ({len(positions)}) ===")
for p in positions:
    print(f"  {p['symbol']}: {p['qty']} actions, P&L: {p['unrealized_pl']}")

# Test stocks tradables
stocks = svc.get_tradeable_stocks()
print(f"\n=== ACTIONS TRADABLES: {len(stocks)} ===")
for s in stocks[:10]:
    print(f"  {s['symbol']}: {s['name']} ({s['exchange']})")
