# GrokTrade - Agent Trader IA "SNIPER"

## 📋 Fonctionnalités Demandées par l'Utilisateur

### 🤖 Agent Trader "Sniper" (Backend)
1. **Agent IA Grok** - Utilise Grok (via OpenRouter) pour analyser et trader
2. **Trading Alpaca Paper** - Connecté au mode paper trading d'Alpaca
3. **Capital 50 000 €** - Ne doit jamais dépasser ce capital
4. **Trading chaque minute** - Analyse et décision toutes les 60 secondes
5. **Actions uniquement** - Trade uniquement des actions (stocks) sur Alpaca
6. **Objectif +10% par session** - Faire minimum +10% avant 22h (heure Paris)
7. **Horaires trading** - Trade de l'ouverture du marché (15h30 Paris) à 22h
8. **Arrêt automatique** - Plus aucun trade après 22h
9. **Recherche de pépites** - Trouver les small/mid caps à fort potentiel
10. **Intelligence Grok/X** - Utiliser les connaissances de Grok (connecté à X)
11. **Prise de bénéfices** - Reprendre les gains quand bonne plus-value
12. **Auto-rétroaction** - Revoir ses propres trades en permanence
13. **Mémoire trading** - Stocker chaque réflexion et trade en BDD
14. **Self-review** - Examiner ses pertes et gains pour s'améliorer
15. **BUY/SELL/HOLD** - Peut acheter, vendre, ou ne rien faire

### 🖥️ Frontend Dashboard (Next.js)
16. **Design minimaliste** - Background blanc, épuré, luxueux
17. **Courbe de performance** - Courbe type action montrant gains/pertes
18. **Filtres temporels** - 1h, 24h, 5j, 10j, 15j, 1m, 3m
19. **Pourcentage gain/perte** - Afficher +5%, -5%, +10%, etc.
20. **Dashboard plein écran** - Le dashboard occupe tout l'écran
21. **Positions actuelles** - Voir toutes les actions détenues par Grok
22. **Page réflexions** - Voir les réflexions/raisonnements de l'agent
23. **Historique trades** - Tous les trades effectués avec plus/moins-value

### 💾 Base de données (Supabase)
24. **Stockage trades** - Chaque trade sauvegardé en BDD
25. **Stockage réflexions** - Raisonnement de l'IA chaque minute
26. **Historique portfolio** - Valeur du portfolio dans le temps
27. **Configuration agent** - Paramètres du trading

---

## 🔧 Fonctionnalités Ajoutées (Essentielles pour la Perfection)

### 🛡️ Gestion des Risques
28. **Stop-Loss automatique** - Limite de perte par position (-5%)
29. **Position sizing** - Ne pas mettre plus de 10% du capital sur une action
30. **Diversification** - Minimum 5 positions simultanées
31. **Trailing stop** - Stop-loss dynamique qui suit les gains

### 📊 Analytics Avancés
32. **Win rate** - Pourcentage de trades gagnants
33. **Sharpe ratio** - Ratio rendement/risque
34. **Drawdown max** - Perte maximale depuis le plus haut
35. **P&L journalier** - Profit/perte par jour

### 🔔 Monitoring
36. **Statut agent** - Agent actif/inactif/en pause
37. **Logs en temps réel** - Stream des logs de l'agent via WebSocket
38. **Alertes** - Notifications quand trade important

### 🏗️ Architecture
39. **WebSocket** - Communication temps réel backend ↔ frontend
40. **API REST** - Endpoints pour consulter données
41. **CORS** - Configuration cross-origin
42. **Error handling** - Gestion d'erreurs robuste
43. **Rate limiting** - Respect des limites API Alpaca/OpenRouter
44. **Graceful shutdown** - Arrêt propre de l'agent

---

## 🏛️ Stack Technique
- **Backend**: Python + FastAPI + WebSocket
- **Frontend**: Next.js 14 + TypeScript + TailwindCSS + Recharts
- **Base de données**: Supabase (PostgreSQL)
- **IA**: Grok via OpenRouter API
- **Trading**: Alpaca Paper Trading API
- **Temps réel**: WebSocket
