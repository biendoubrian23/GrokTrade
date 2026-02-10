import json
import logging
from datetime import datetime
from typing import Optional
from supabase import create_client, Client
from config import settings

logger = logging.getLogger(__name__)


class SupabaseService:
    def __init__(self):
        self.client: Client = create_client(
            settings.SUPABASE_URL,
            settings.SUPABASE_ANON_KEY
        )
        logger.info("Supabase connecté")

    # ── Sessions ──────────────────────────────────────────────
    def create_session(self, initial_capital: float) -> dict:
        data = {
            "initial_capital": initial_capital,
            "status": "active"
        }
        result = self.client.table("trading_sessions").insert(data).execute()
        logger.info(f"Session créée: {result.data[0]['id']}")
        return result.data[0]

    def end_session(self, session_id: str, final_capital: float, total_pnl: float,
                    total_pnl_percent: float, trades_count: int,
                    winning_trades: int, losing_trades: int):
        data = {
            "ended_at": datetime.utcnow().isoformat(),
            "final_capital": final_capital,
            "total_pnl": total_pnl,
            "total_pnl_percent": total_pnl_percent,
            "status": "completed",
            "trades_count": trades_count,
            "winning_trades": winning_trades,
            "losing_trades": losing_trades
        }
        self.client.table("trading_sessions").update(data).eq("id", session_id).execute()
        logger.info(f"Session terminée: {session_id}")

    def get_active_session(self) -> Optional[dict]:
        result = self.client.table("trading_sessions") \
            .select("*") \
            .eq("status", "active") \
            .order("created_at", desc=True) \
            .limit(1) \
            .execute()
        return result.data[0] if result.data else None

    def get_today_active_session(self) -> Optional[dict]:
        """Récupère la session active du jour (basée sur date UTC)"""
        from datetime import date
        today_start = f"{date.today().isoformat()}T00:00:00"
        result = self.client.table("trading_sessions") \
            .select("*") \
            .eq("status", "active") \
            .gte("created_at", today_start) \
            .order("created_at", desc=True) \
            .limit(1) \
            .execute()
        return result.data[0] if result.data else None

    def update_session_state(self, session_id: str, virtual_cash: float,
                              realized_pnl: float, cycle_count: int = 0):
        """Sauvegarde l'état du capital virtuel dans la session (persistance)"""
        data = {
            "virtual_cash": virtual_cash,
            "realized_pnl": realized_pnl,
            "cycle_count": cycle_count,
        }
        self.client.table("trading_sessions").update(data).eq("id", session_id).execute()

    def pause_session(self, session_id: str, virtual_cash: float,
                       realized_pnl: float, cycle_count: int = 0):
        """Met la session en pause (backend éteint) sans la terminer"""
        data = {
            "status": "paused",
            "virtual_cash": virtual_cash,
            "realized_pnl": realized_pnl,
            "cycle_count": cycle_count,
        }
        self.client.table("trading_sessions").update(data).eq("id", session_id).execute()
        logger.info(f"Session mise en pause: {session_id} | Cash: ${virtual_cash:,.2f} | P&L réalisé: ${realized_pnl:+,.2f}")

    def resume_session(self, session_id: str) -> dict:
        """Réactive une session en pause"""
        data = {"status": "active"}
        result = self.client.table("trading_sessions").update(data).eq("id", session_id).execute()
        logger.info(f"Session reprise: {session_id}")
        return result.data[0] if result.data else None

    def get_resumable_session(self) -> Optional[dict]:
        """Récupère la dernière session active ou en pause (pour reprendre)"""
        result = self.client.table("trading_sessions") \
            .select("*") \
            .in_("status", ["active", "paused"]) \
            .order("created_at", desc=True) \
            .limit(1) \
            .execute()
        return result.data[0] if result.data else None

    # ── Trades ────────────────────────────────────────────────
    def save_trade(self, session_id: str, symbol: str, side: str,
                   quantity: float, price: float, total_value: float,
                   order_id: str = None, status: str = "filled",
                   pnl: float = None, pnl_percent: float = None,
                   reasoning: str = None) -> dict:
        data = {
            "session_id": session_id,
            "symbol": symbol,
            "side": side,
            "quantity": quantity,
            "price": price,
            "total_value": total_value,
            "order_id": order_id,
            "status": status,
            "pnl": pnl,
            "pnl_percent": pnl_percent,
            "reasoning": reasoning
        }
        result = self.client.table("trades").insert(data).execute()
        return result.data[0]

    def get_trades(self, session_id: str = None, limit: int = 50) -> list:
        query = self.client.table("trades").select("*").order("created_at", desc=True)
        if session_id:
            query = query.eq("session_id", session_id)
        result = query.limit(limit).execute()
        return result.data

    def get_recent_trades(self, session_id: str, limit: int = 20) -> list:
        result = self.client.table("trades") \
            .select("*") \
            .eq("session_id", session_id) \
            .order("created_at", desc=True) \
            .limit(limit) \
            .execute()
        return result.data

    # ── Positions ─────────────────────────────────────────────
    def save_position(self, session_id: str, symbol: str, quantity: float,
                      avg_entry_price: float, current_price: float = None,
                      market_value: float = None, stop_loss_price: float = None) -> dict:
        data = {
            "session_id": session_id,
            "symbol": symbol,
            "quantity": quantity,
            "avg_entry_price": avg_entry_price,
            "current_price": current_price or avg_entry_price,
            "market_value": market_value or (quantity * avg_entry_price),
            "stop_loss_price": stop_loss_price
        }
        result = self.client.table("positions").insert(data).execute()
        return result.data[0]

    def update_position(self, position_id: str, **kwargs):
        kwargs["updated_at"] = datetime.utcnow().isoformat()
        self.client.table("positions").update(kwargs).eq("id", position_id).execute()

    def delete_position(self, position_id: str):
        self.client.table("positions").delete().eq("id", position_id).execute()

    def get_positions(self, session_id: str) -> list:
        result = self.client.table("positions") \
            .select("*") \
            .eq("session_id", session_id) \
            .execute()
        return result.data

    def delete_positions_by_symbol(self, session_id: str, symbol: str):
        self.client.table("positions") \
            .delete() \
            .eq("session_id", session_id) \
            .eq("symbol", symbol) \
            .execute()

    # ── Réflexions ────────────────────────────────────────────
    def save_reflection(self, session_id: str, reflection_type: str,
                        market_analysis: str = None, portfolio_review: str = None,
                        decision: str = None, symbols_analyzed: list = None,
                        confidence_score: float = None, current_capital: float = None,
                        current_pnl: float = None, current_pnl_percent: float = None,
                        action_taken: str = None, action_symbol: str = None,
                        action_quantity: float = None, raw_ai_response: str = None) -> dict:
        data = {
            "session_id": session_id,
            "reflection_type": reflection_type,
            "market_analysis": market_analysis,
            "portfolio_review": portfolio_review,
            "decision": decision,
            "symbols_analyzed": symbols_analyzed or [],
            "confidence_score": confidence_score,
            "current_capital": current_capital,
            "current_pnl": current_pnl,
            "current_pnl_percent": current_pnl_percent,
            "action_taken": action_taken,
            "action_symbol": action_symbol,
            "action_quantity": action_quantity,
            "raw_ai_response": raw_ai_response
        }
        result = self.client.table("agent_reflections").insert(data).execute()
        return result.data[0]

    def get_reflections(self, session_id: str = None, limit: int = 30) -> list:
        query = self.client.table("agent_reflections").select("*").order("created_at", desc=True)
        if session_id:
            query = query.eq("session_id", session_id)
        result = query.limit(limit).execute()
        return result.data

    # ── Portfolio History ─────────────────────────────────────
    def save_portfolio_snapshot(self, session_id: str, total_value: float,
                                cash: float, positions_value: float,
                                pnl: float, pnl_percent: float,
                                positions_count: int) -> dict:
        data = {
            "session_id": session_id,
            "total_value": total_value,
            "cash": cash,
            "positions_value": positions_value,
            "pnl": pnl,
            "pnl_percent": pnl_percent,
            "positions_count": positions_count
        }
        result = self.client.table("portfolio_history").insert(data).execute()
        return result.data[0]

    def get_portfolio_history(self, session_id: str = None,
                              hours: int = None, limit: int = 500) -> list:
        query = self.client.table("portfolio_history").select("*").order("recorded_at", desc=False)
        if session_id:
            query = query.eq("session_id", session_id)
        if hours:
            from datetime import timedelta
            since = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
            query = query.gte("recorded_at", since)
        result = query.limit(limit).execute()
        return result.data

    # ── Config ────────────────────────────────────────────────
    def get_config(self, key: str) -> Optional[str]:
        result = self.client.table("agent_config") \
            .select("config_value") \
            .eq("config_key", key) \
            .execute()
        return result.data[0]["config_value"] if result.data else None

    # ── Reset / Clean ─────────────────────────────────────────
    def clean_all_data(self):
        """Supprime TOUTES les données de toutes les tables pour repartir de zéro"""
        tables = ["portfolio_history", "agent_reflections", "trades", "positions", "trading_sessions"]
        for table in tables:
            try:
                self.client.table(table).delete().neq("id", "00000000-0000-0000-0000-000000000000").execute()
                logger.info(f"🧹 Table {table} vidée")
            except Exception as e:
                logger.error(f"Erreur nettoyage {table}: {e}")
        logger.info("✅ Toutes les données ont été nettoyées")

    # ── Stats ─────────────────────────────────────────────────
    def get_session_stats(self, session_id: str) -> dict:
        trades = self.get_trades(session_id, limit=1000)
        sells = [t for t in trades if t["side"] == "sell" and t.get("pnl") is not None]
        winning = [t for t in sells if float(t["pnl"]) > 0]
        losing = [t for t in sells if float(t["pnl"]) <= 0]
        total_pnl = sum(float(t["pnl"]) for t in sells)
        all_pnls = [float(t["pnl"]) for t in sells]

        return {
            "total_trades": len(trades),
            "total_sells": len(sells),
            "winning_trades": len(winning),
            "losing_trades": len(losing),
            "win_rate": (len(winning) / len(sells) * 100) if sells else 0,
            "total_pnl": total_pnl,
            "avg_win": sum(float(t["pnl"]) for t in winning) / len(winning) if winning else 0,
            "avg_loss": sum(float(t["pnl"]) for t in losing) / len(losing) if losing else 0,
            "best_trade_pnl": max(all_pnls) if all_pnls else 0,
            "worst_trade_pnl": min(all_pnls) if all_pnls else 0,
            "avg_trade_pnl": total_pnl / len(sells) if sells else 0,
        }
