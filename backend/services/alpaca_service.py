import logging
import httpx
from typing import Optional
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest, GetAssetsRequest
from alpaca.trading.enums import OrderSide, TimeInForce, AssetClass, AssetStatus
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockLatestQuoteRequest, StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from datetime import datetime, timedelta
from config import settings

logger = logging.getLogger(__name__)


class AlpacaService:
    def __init__(self):
        self.trading_client = TradingClient(
            api_key=settings.ALPACA_API_KEY,
            secret_key=settings.ALPACA_API_SECRET,
            paper=True
        )
        self.data_client = StockHistoricalDataClient(
            api_key=settings.ALPACA_API_KEY,
            secret_key=settings.ALPACA_API_SECRET
        )
        logger.info("Alpaca connecté (Paper Trading)")

    # ── Account ───────────────────────────────────────────────
    def get_account(self) -> dict:
        account = self.trading_client.get_account()
        return {
            "id": str(account.id),
            "cash": float(account.cash),
            "portfolio_value": float(account.portfolio_value),
            "buying_power": float(account.buying_power),
            "equity": float(account.equity),
            "currency": account.currency,
            "status": account.status.value if account.status else "unknown",
        }

    # ── Assets ────────────────────────────────────────────────
    def get_tradeable_stocks(self) -> list:
        """Récupère toutes les actions tradables sur Alpaca"""
        request = GetAssetsRequest(
            asset_class=AssetClass.US_EQUITY,
            status=AssetStatus.ACTIVE
        )
        assets = self.trading_client.get_all_assets(request)
        tradeable = [
            {
                "symbol": a.symbol,
                "name": a.name,
                "exchange": a.exchange.value if a.exchange else None,
                "tradable": a.tradable,
                "fractionable": a.fractionable,
            }
            for a in assets if a.tradable
        ]
        logger.info(f"{len(tradeable)} actions tradables trouvées")
        return tradeable

    def is_valid_symbol(self, symbol: str) -> bool:
        """Vérifie qu'un symbole existe et est tradable sur Alpaca"""
        try:
            asset = self.trading_client.get_asset(symbol)
            return asset.tradable and asset.status.value == "active"
        except Exception:
            return False

    # ── Positions ─────────────────────────────────────────────
    def get_positions(self) -> list:
        positions = self.trading_client.get_all_positions()
        return [
            {
                "symbol": p.symbol,
                "qty": float(p.qty),
                "avg_entry_price": float(p.avg_entry_price),
                "current_price": float(p.current_price),
                "market_value": float(p.market_value),
                "unrealized_pl": float(p.unrealized_pl),
                "unrealized_plpc": float(p.unrealized_plpc),
                "side": p.side.value if p.side else "long",
            }
            for p in positions
        ]

    def close_all_positions(self):
        """Vend toutes les positions — repart à zéro"""
        try:
            self.trading_client.close_all_positions(cancel_orders=True)
            logger.info("Toutes les positions vendues")
            return True
        except Exception as e:
            logger.error(f"Erreur fermeture positions: {e}")
            return False

    def close_position(self, symbol: str):
        """Ferme une position spécifique"""
        try:
            self.trading_client.close_position(symbol)
            logger.info(f"Position {symbol} fermée")
            return True
        except Exception as e:
            logger.error(f"Erreur fermeture {symbol}: {e}")
            return False

    # ── Orders ────────────────────────────────────────────────
    def buy_stock(self, symbol: str, qty: float = None, notional: float = None) -> Optional[dict]:
        """Acheter une action (par quantité ou par montant en $)"""
        try:
            if notional:
                order_data = MarketOrderRequest(
                    symbol=symbol,
                    notional=round(notional, 2),
                    side=OrderSide.BUY,
                    time_in_force=TimeInForce.DAY
                )
            else:
                order_data = MarketOrderRequest(
                    symbol=symbol,
                    qty=qty,
                    side=OrderSide.BUY,
                    time_in_force=TimeInForce.DAY
                )
            order = self.trading_client.submit_order(order_data)
            logger.info(f"BUY {symbol}: qty={qty or 'notional'} | order_id={order.id}")
            return {
                "order_id": str(order.id),
                "symbol": order.symbol,
                "qty": str(order.qty) if order.qty else None,
                "notional": str(order.notional) if order.notional else None,
                "side": "buy",
                "status": order.status.value if order.status else "new",
            }
        except Exception as e:
            logger.error(f"Erreur achat {symbol}: {e}")
            return None

    def sell_stock(self, symbol: str, qty: float = None) -> Optional[dict]:
        """Vendre une action"""
        try:
            if qty:
                order_data = MarketOrderRequest(
                    symbol=symbol,
                    qty=qty,
                    side=OrderSide.SELL,
                    time_in_force=TimeInForce.DAY
                )
            else:
                # Vendre toute la position
                return self.close_position(symbol)
            order = self.trading_client.submit_order(order_data)
            logger.info(f"SELL {symbol}: qty={qty} | order_id={order.id}")
            return {
                "order_id": str(order.id),
                "symbol": order.symbol,
                "qty": str(order.qty),
                "side": "sell",
                "status": order.status.value if order.status else "new",
            }
        except Exception as e:
            logger.error(f"Erreur vente {symbol}: {e}")
            return None

    # ── Market Data ───────────────────────────────────────────
    def get_latest_quote(self, symbol: str) -> Optional[dict]:
        """Récupère le dernier prix d'une action"""
        try:
            request = StockLatestQuoteRequest(symbol_or_symbols=symbol)
            quotes = self.data_client.get_stock_latest_quote(request)
            if symbol in quotes:
                q = quotes[symbol]
                return {
                    "symbol": symbol,
                    "ask_price": float(q.ask_price) if q.ask_price else None,
                    "bid_price": float(q.bid_price) if q.bid_price else None,
                    "mid_price": (float(q.ask_price) + float(q.bid_price)) / 2 if q.ask_price and q.bid_price else None,
                }
            return None
        except Exception as e:
            logger.error(f"Erreur quote {symbol}: {e}")
            return None

    def get_latest_quotes_bulk(self, symbols: list) -> dict:
        """Récupère les derniers prix de plusieurs actions"""
        try:
            request = StockLatestQuoteRequest(symbol_or_symbols=symbols)
            quotes = self.data_client.get_stock_latest_quote(request)
            result = {}
            for sym, q in quotes.items():
                result[sym] = {
                    "symbol": sym,
                    "ask_price": float(q.ask_price) if q.ask_price else 0,
                    "bid_price": float(q.bid_price) if q.bid_price else 0,
                    "mid_price": (float(q.ask_price) + float(q.bid_price)) / 2 if q.ask_price and q.bid_price else 0,
                }
            return result
        except Exception as e:
            logger.error(f"Erreur quotes bulk: {e}")
            return {}

    def get_bars(self, symbol: str, timeframe: TimeFrame = TimeFrame.Hour,
                 days: int = 5) -> list:
        """Récupère les barres historiques d'une action"""
        try:
            request = StockBarsRequest(
                symbol_or_symbols=symbol,
                timeframe=timeframe,
                start=datetime.utcnow() - timedelta(days=days),
            )
            bars = self.data_client.get_stock_bars(request)
            if symbol in bars:
                return [
                    {
                        "timestamp": str(b.timestamp),
                        "open": float(b.open),
                        "high": float(b.high),
                        "low": float(b.low),
                        "close": float(b.close),
                        "volume": int(b.volume),
                    }
                    for b in bars[symbol]
                ]
            return []
        except Exception as e:
            logger.error(f"Erreur bars {symbol}: {e}")
            return []

    # ── Market Status ─────────────────────────────────────────
    def is_market_open(self) -> bool:
        """Vérifie si le marché est ouvert"""
        try:
            clock = self.trading_client.get_clock()
            return clock.is_open
        except Exception as e:
            logger.error(f"Erreur clock: {e}")
            return False

    def get_clock(self) -> dict:
        try:
            clock = self.trading_client.get_clock()
            return {
                "is_open": clock.is_open,
                "next_open": str(clock.next_open),
                "next_close": str(clock.next_close),
            }
        except Exception as e:
            logger.error(f"Erreur clock: {e}")
            return {"is_open": False}

    # ── Pending Orders ────────────────────────────────────────
    def cancel_all_orders(self):
        """Annule tous les ordres en cours"""
        try:
            self.trading_client.cancel_orders()
            logger.info("Tous les ordres annulés")
        except Exception as e:
            logger.error(f"Erreur annulation ordres: {e}")
