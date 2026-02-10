-- =====================================================
-- GrokTrade - Schema SQL pour Supabase
-- Exécuter ce script dans l'éditeur SQL de Supabase
-- =====================================================

-- 1. Table des sessions de trading
CREATE TABLE IF NOT EXISTS trading_sessions (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ,
    initial_capital DECIMAL(12,2) NOT NULL DEFAULT 50000.00,
    final_capital DECIMAL(12,2),
    total_pnl DECIMAL(12,2) DEFAULT 0,
    total_pnl_percent DECIMAL(8,4) DEFAULT 0,
    status VARCHAR(20) NOT NULL DEFAULT 'active', -- active, completed, stopped
    trades_count INTEGER DEFAULT 0,
    winning_trades INTEGER DEFAULT 0,
    losing_trades INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. Table des trades
CREATE TABLE IF NOT EXISTS trades (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    session_id UUID REFERENCES trading_sessions(id),
    symbol VARCHAR(10) NOT NULL,
    side VARCHAR(4) NOT NULL, -- buy, sell
    quantity DECIMAL(12,4) NOT NULL,
    price DECIMAL(12,4) NOT NULL,
    total_value DECIMAL(12,2) NOT NULL,
    order_id VARCHAR(100),
    status VARCHAR(20) NOT NULL DEFAULT 'pending', -- pending, filled, cancelled, failed
    pnl DECIMAL(12,2), -- profit/loss on this trade (for sells)
    pnl_percent DECIMAL(8,4),
    reasoning TEXT, -- why the agent made this trade
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. Table des positions actuelles
CREATE TABLE IF NOT EXISTS positions (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    session_id UUID REFERENCES trading_sessions(id),
    symbol VARCHAR(10) NOT NULL,
    quantity DECIMAL(12,4) NOT NULL,
    avg_entry_price DECIMAL(12,4) NOT NULL,
    current_price DECIMAL(12,4),
    market_value DECIMAL(12,2),
    unrealized_pnl DECIMAL(12,2) DEFAULT 0,
    unrealized_pnl_percent DECIMAL(8,4) DEFAULT 0,
    stop_loss_price DECIMAL(12,4),
    opened_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 4. Table des réflexions de l'agent (chaque minute)
CREATE TABLE IF NOT EXISTS agent_reflections (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    session_id UUID REFERENCES trading_sessions(id),
    reflection_type VARCHAR(30) NOT NULL DEFAULT 'analysis', -- analysis, review, decision, alert
    market_analysis TEXT, -- analyse du marché
    portfolio_review TEXT, -- revue du portfolio
    decision TEXT, -- décision prise (buy/sell/hold)
    symbols_analyzed TEXT[], -- actions analysées
    confidence_score DECIMAL(5,2), -- score de confiance 0-100
    current_capital DECIMAL(12,2),
    current_pnl DECIMAL(12,2),
    current_pnl_percent DECIMAL(8,4),
    action_taken VARCHAR(10), -- buy, sell, hold
    action_symbol VARCHAR(10),
    action_quantity DECIMAL(12,4),
    raw_ai_response TEXT, -- réponse brute de Grok
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 5. Table de l'historique du portfolio (snapshot chaque minute)
CREATE TABLE IF NOT EXISTS portfolio_history (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    session_id UUID REFERENCES trading_sessions(id),
    total_value DECIMAL(12,2) NOT NULL, -- valeur totale du portfolio
    cash DECIMAL(12,2) NOT NULL,
    positions_value DECIMAL(12,2) NOT NULL DEFAULT 0,
    pnl DECIMAL(12,2) NOT NULL DEFAULT 0,
    pnl_percent DECIMAL(8,4) NOT NULL DEFAULT 0,
    positions_count INTEGER DEFAULT 0,
    recorded_at TIMESTAMPTZ DEFAULT NOW()
);

-- 6. Table de configuration de l'agent
CREATE TABLE IF NOT EXISTS agent_config (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    config_key VARCHAR(50) UNIQUE NOT NULL,
    config_value TEXT NOT NULL,
    description TEXT,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Insérer la configuration par défaut
INSERT INTO agent_config (config_key, config_value, description) VALUES
    ('initial_capital', '50000', 'Capital initial en EUR'),
    ('max_position_pct', '10', 'Max % du capital par position'),
    ('stop_loss_pct', '5', 'Stop-loss en %'),
    ('target_pnl_pct', '10', 'Objectif de gain en %'),
    ('trading_start_hour', '15:30', 'Heure début trading (Paris)'),
    ('trading_end_hour', '22:00', 'Heure fin trading (Paris)'),
    ('analysis_interval_sec', '60', 'Intervalle d analyse en secondes'),
    ('max_positions', '20', 'Nombre max de positions simultanées'),
    ('trailing_stop_pct', '3', 'Trailing stop en %')
ON CONFLICT (config_key) DO NOTHING;

-- Index pour les performances
CREATE INDEX IF NOT EXISTS idx_trades_session ON trades(session_id);
CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol);
CREATE INDEX IF NOT EXISTS idx_trades_created ON trades(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_reflections_session ON agent_reflections(session_id);
CREATE INDEX IF NOT EXISTS idx_reflections_created ON agent_reflections(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_portfolio_history_session ON portfolio_history(session_id);
CREATE INDEX IF NOT EXISTS idx_portfolio_history_recorded ON portfolio_history(recorded_at DESC);
CREATE INDEX IF NOT EXISTS idx_positions_session ON positions(session_id);

-- Activer RLS (Row Level Security) - désactivé pour le service role
ALTER TABLE trading_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE trades ENABLE ROW LEVEL SECURITY;
ALTER TABLE positions ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_reflections ENABLE ROW LEVEL SECURITY;
ALTER TABLE portfolio_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_config ENABLE ROW LEVEL SECURITY;

-- Policies pour permettre l'accès avec le service role et anon key
CREATE POLICY "Allow all for anon" ON trading_sessions FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow all for anon" ON trades FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow all for anon" ON positions FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow all for anon" ON agent_reflections FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow all for anon" ON portfolio_history FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow all for anon" ON agent_config FOR ALL USING (true) WITH CHECK (true);
