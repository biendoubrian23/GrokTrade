import os
from dotenv import load_dotenv
from pathlib import Path

# Charger le .env depuis la racine du projet
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(dotenv_path=env_path)


class Settings:
    # Alpaca
    ALPACA_API_KEY: str = os.getenv("ALPACA_API_KEY", "")
    ALPACA_API_SECRET: str = os.getenv("ALPACA_API_SECRET", "")
    ALPACA_BASE_URL: str = os.getenv("ALPACA_BASE_URL", "https://paper-api.alpaca.markets")

    # OpenRouter (Grok)
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    GROK_MODEL: str = "x-ai/grok-4.1-fast"  # Modèle Grok 4.1 Fast (avec Web)

    # Supabase
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_ANON_KEY: str = os.getenv("SUPABASE_ANON_KEY", "")
    SUPABASE_SERVICE_ROLE_KEY: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

    # Trading Config
    INITIAL_CAPITAL: float = 50000.0  # EUR
    MAX_POSITION_PCT: float = 10.0  # Max 10% du capital par position
    STOP_LOSS_PCT: float = 4.0  # Stop-loss -4% (plus serré pour protéger)
    TARGET_PNL_PCT: float = 20.0  # Objectif +20%
    TRADING_START_HOUR: str = "09:30"  # Heure NY (= 15h30 Paris)
    TRADING_END_HOUR: str = "16:00"  # Heure NY (= 22h Paris) 
    ANALYSIS_INTERVAL_SEC: int = 45  # Toutes les 45 secondes (plus réactif)
    MAX_POSITIONS: int = 8  # Concentré sur moins de positions
    TRAILING_STOP_PCT: float = 2.5
    TAKE_PROFIT_PCT: float = 5.0  # Prendre les profits à +5%
    MIN_CONFIDENCE: int = 60  # Confiance minimum pour trader

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000


settings = Settings()
