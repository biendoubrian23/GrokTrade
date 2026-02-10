import asyncio
import logging
import json
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import settings
from services.sniper_agent import SniperAgent

# ── Logging ───────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("GrokTrade")

# ── Agent global ──────────────────────────────────────────────
agent = SniperAgent()
scheduler = AsyncIOScheduler()


async def scheduled_trading():
    """Tâche planifiée: exécutée chaque minute"""
    try:
        await agent.trading_loop()
    except Exception as e:
        logger.error(f"Erreur scheduled trading: {e}", exc_info=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle de l'application"""
    logger.info("=" * 50)
    logger.info("🚀 GrokTrade - Agent SNIPER démarré")
    logger.info("=" * 50)
    yield
    # Shutdown — mettre en pause proprement (pas de perte d'état)
    if scheduler.running:
        scheduler.shutdown()
    if agent.is_running:
        await agent.stop(reason="shutdown")
    logger.info("GrokTrade arrêté")


# ── App FastAPI ───────────────────────────────────────────────
app = FastAPI(
    title="GrokTrade - Agent SNIPER",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "http://127.0.0.1:3000", "http://127.0.0.1:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Routes API ────────────────────────────────────────────────

@app.get("/")
async def root():
    return {"service": "GrokTrade Agent SNIPER", "version": "1.0.0"}


@app.get("/api/status")
async def get_status():
    """Statut complet de l'agent"""
    try:
        return agent.get_status()
    except Exception as e:
        return {"error": str(e), "is_running": False}


@app.post("/api/agent/start")
async def start_agent():
    """Démarre l'agent trader"""
    try:
        await agent.start()
        # Lancer le scheduler
        if not scheduler.running:
            scheduler.add_job(
                scheduled_trading,
                "interval",
                seconds=settings.ANALYSIS_INTERVAL_SEC,
                id="trading_loop",
                replace_existing=True,
            )
            scheduler.start()
            logger.info(f"⏰ Scheduler démarré (interval: {settings.ANALYSIS_INTERVAL_SEC}s)")

        # Premier cycle immédiat
        asyncio.create_task(scheduled_trading())

        return {"status": "started", "session_id": agent.session_id}
    except Exception as e:
        logger.error(f"Erreur démarrage: {e}")
        return {"error": str(e)}


@app.post("/api/agent/stop")
async def stop_agent():
    """Arrête l'agent trader (met en pause, garde l'état)"""
    try:
        if scheduler.running:
            scheduler.shutdown(wait=False)
        await agent.stop(reason="manual")
        return {"status": "paused", "message": "Session en pause, reprendra au prochain démarrage"}
    except Exception as e:
        return {"error": str(e)}


@app.get("/api/account")
async def get_account():
    """Info du compte Alpaca"""
    return agent.alpaca.get_account()


@app.get("/api/positions")
async def get_positions():
    """Positions actuelles sur Alpaca"""
    return agent.alpaca.get_positions()


@app.get("/api/market/clock")
async def get_market_clock():
    """Statut du marché"""
    return agent.alpaca.get_clock()


@app.get("/api/trades")
async def get_trades(session_id: str = None, limit: int = 50):
    """Historique des trades"""
    return agent.db.get_trades(session_id=session_id, limit=limit)


@app.get("/api/reflections")
async def get_reflections(session_id: str = None, limit: int = 30):
    """Réflexions de l'agent"""
    return agent.db.get_reflections(session_id=session_id, limit=limit)


@app.get("/api/portfolio/history")
async def get_portfolio_history(session_id: str = None, hours: int = None):
    """Historique du portfolio"""
    return agent.db.get_portfolio_history(session_id=session_id, hours=hours)


@app.get("/api/session/stats")
async def get_session_stats():
    """Stats de la session active"""
    if agent.session_id:
        return agent.db.get_session_stats(agent.session_id)
    return {"error": "Aucune session active"}


@app.post("/api/positions/close-all")
async def close_all_positions():
    """Ferme toutes les positions"""
    result = agent.alpaca.close_all_positions()
    return {"success": result}


@app.post("/api/reset")
async def reset_agent():
    """Reset complet: vend tout, clean DB, repart à $50K"""
    try:
        # Stopper le scheduler si actif
        if scheduler.running:
            scheduler.shutdown(wait=False)
        result = await agent.full_reset()
        return result
    except Exception as e:
        logger.error(f"Erreur reset: {e}", exc_info=True)
        return {"error": str(e)}


@app.get("/api/stocks/tradeable")
async def get_tradeable_stocks():
    """Liste des actions tradables"""
    stocks = agent.alpaca.get_tradeable_stocks()
    return {"count": len(stocks), "stocks": stocks[:100]}  # Limiter la réponse


@app.get("/api/stocks/quote/{symbol}")
async def get_stock_quote(symbol: str):
    """Prix actuel d'une action"""
    return agent.alpaca.get_latest_quote(symbol.upper())


@app.get("/api/stocks/bars/{symbol}")
async def get_stock_bars(symbol: str, days: int = 5):
    """Historique d'une action"""
    return agent.alpaca.get_bars(symbol.upper(), days=days)


# ── WebSocket ─────────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    agent.register_ws_client(websocket)
    logger.info("🔌 Client WebSocket connecté")

    try:
        # Envoyer le statut initial
        status = agent.get_status()
        await websocket.send_text(json.dumps({"type": "initial_status", "data": status}, default=str))

        while True:
            # Garder la connexion ouverte, écouter les messages du client
            data = await websocket.receive_text()
            msg = json.loads(data)

            if msg.get("type") == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
            elif msg.get("type") == "get_status":
                status = agent.get_status()
                await websocket.send_text(json.dumps({"type": "status", "data": status}, default=str))

    except WebSocketDisconnect:
        agent.unregister_ws_client(websocket)
        logger.info("🔌 Client WebSocket déconnecté")
    except Exception as e:
        agent.unregister_ws_client(websocket)
        logger.error(f"Erreur WebSocket: {e}")


# ── Main ──────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=False,
        log_level="info",
        ws="wsproto",
    )
