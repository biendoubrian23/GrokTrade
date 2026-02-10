# Context - GrokTrade Agent Sniper

## 🎯 Mission
Agent trader IA "Sniper" qui trade des actions US via Alpaca Paper Trading.
Objectif: +10% minimum par session de trading.

## ⚙️ Configuration
- **Capital**: 50 000 € (≈ 54 000 USD)
- **Exchange**: Alpaca Paper Trading
- **IA**: Grok (via OpenRouter, modèle grok-3)
- **BDD**: Supabase PostgreSQL
- **Fuseau horaire**: Europe/Paris (UTC+1)
- **Horaires trading**: 15h30 - 22h00 (heure de Paris)
- **Fréquence**: Analyse + décision toutes les 60 secondes

## 🏗️ Architecture
```
GrokTrade/
├── backend/          # Python FastAPI
│   ├── main.py       # Point d'entrée
│   ├── config.py     # Configuration
│   ├── services/
│   │   ├── alpaca_service.py    # Connexion Alpaca
│   │   ├── grok_service.py      # IA Grok via OpenRouter
│   │   ├── supabase_service.py  # Persistance BDD
│   │   └── sniper_agent.py      # Agent trader principal
│   ├── routes/
│   │   ├── dashboard.py   # API endpoints dashboard
│   │   └── websocket.py   # WebSocket temps réel
│   └── requirements.txt
├── frontend/         # Next.js 14
│   ├── src/app/      # Pages
│   ├── src/components/  # Composants UI
│   └── package.json
├── .env              # Clés API
├── context.md        # Ce fichier
├── FEATURES.md       # Liste des fonctionnalités
└── START.md          # Commandes de démarrage
```

## 📌 Règles de Trading
1. Ne JAMAIS dépasser le capital de 50 000 €
2. Maximum 10% du capital par position
3. Stop-loss à -5% par position
4. Trading UNIQUEMENT pendant les heures de marché
5. Arrêt TOTAL à 22h heure de Paris
6. Reprise automatique à l'ouverture du marché
7. Prendre les bénéfices quand bonne plus-value
8. Auto-évaluation continue des trades passés

## 🔑 APIs utilisées
- **Alpaca**: Paper trading, market data, positions, ordres
- **OpenRouter**: Grok-3 pour l'analyse et les décisions
- **Supabase**: Stockage trades, réflexions, historique
