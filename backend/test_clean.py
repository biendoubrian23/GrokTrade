import sys
sys.path.insert(0, '.')
from services.alpaca_service import AlpacaService

svc = AlpacaService()

# Vendre toutes les positions
print("Fermeture de toutes les positions...")
result = svc.close_all_positions()
print(f"Résultat: {result}")

import time
time.sleep(3)

# Vérifier
positions = svc.get_positions()
print(f"\nPositions restantes: {len(positions)}")
account = svc.get_account()
print(f"Cash disponible: ${account['cash']}")
print(f"Portfolio value: ${account['portfolio_value']}")
