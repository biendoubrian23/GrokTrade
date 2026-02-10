# GrokTrade - Démarrage

## Prérequis
- Python 3.11 avec venv dans `backend/venv/`
- Node.js 18+ avec npm
- Fichier `.env` à la racine avec les clés API
- SQL exécuté dans Supabase (`supabase_schema.sql`) ✅

---

## Lancer le Backend (Terminal 1)

```powershell
cd D:\MesApplis\BiendouCorp\GrokTrade\backend
.\venv\Scripts\python.exe main.py
```

> Backend sur **http://localhost:8000**

## Lancer le Frontend (Terminal 2)

```powershell
cd D:\MesApplis\BiendouCorp\GrokTrade\frontend
npm run dev
```

> Dashboard sur **http://localhost:3000**

## Lancer les Tests

```powershell
cd D:\MesApplis\BiendouCorp\GrokTrade\backend
.\venv\Scripts\python.exe test_all.py
```

---

## Utilisation

1. Ouvre **http://localhost:3000**
2. Vérifie "Connecté" (pastille verte) + "Marché ouvert"
3. Clique **▶ Démarrer** → l'agent SNIPER trade toutes les 45s
4. Auto-stop à 22h Paris
5. Clique **■ Arrêter** pour stopper manuellement

---

## Configuration

| Paramètre | Valeur |
|---|---|
| Objectif | **+20%** par session |
| Capital initial | $50,000 |
| Intervalle | 45 secondes |
| Stop-loss | -4% (auto) |
| Take-profit | +5% (auto) |
| Max positions | 8 simultanées |
| Confiance min | 60% pour agir |
| Horaires | 15h30-22h Paris |

---

## API Endpoints

| Méthode | URL | Description |
|---|---|---|
| GET | `/api/status` | Statut de l'agent |
| POST | `/api/agent/start` | Démarrer |
| POST | `/api/agent/stop` | Arrêter |
| GET | `/api/positions` | Positions ouvertes |
| GET | `/api/trades` | Historique trades |
| GET | `/api/reflections` | Réflexions IA |
| GET | `/api/portfolio/history` | Courbe portfolio |
| WS | `/ws` | WebSocket temps réel |


taskkill /F /IM python.exe /IM node.exe