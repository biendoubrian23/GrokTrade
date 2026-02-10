export interface AgentStatus {
  is_running: boolean;
  session_id: string | null;
  portfolio_value: number;
  initial_capital: number;
  cash: number;
  pnl: number;
  pnl_percent: number;
  realized_pnl: number;
  unrealized_pnl: number;
  positions_count: number;
  watchlist: string[];
  current_time_paris: string;
  market_open: boolean;
}

export interface Position {
  symbol: string;
  qty: number;
  avg_entry_price: number;
  current_price: number;
  market_value: number;
  unrealized_pl: number;
  unrealized_plpc: number;
  side: string;
  hold_time_min?: string;
}

export interface Trade {
  id: string;
  session_id: string;
  symbol: string;
  side: 'buy' | 'sell';
  quantity: number;
  price: number;
  total_value: number;
  order_id?: string;
  status: string;
  pnl?: number;
  pnl_percent?: number;
  reasoning?: string;
  created_at: string;
}

export interface Reflection {
  id: string;
  session_id: string;
  reflection_type: string;
  market_analysis?: string;
  portfolio_review?: string;
  decision?: string;
  symbols_analyzed?: string[];
  confidence_score?: number;
  current_capital?: number;
  current_pnl?: number;
  current_pnl_percent?: number;
  action_taken?: string;
  action_symbol?: string;
  action_quantity?: number;
  raw_ai_response?: string;
  created_at: string;
}

export interface PortfolioSnapshot {
  id: string;
  session_id: string;
  total_value: number;
  cash: number;
  positions_value: number;
  pnl: number;
  pnl_percent: number;
  positions_count: number;
  recorded_at: string;
}

export interface SessionStats {
  total_trades: number;
  total_sells: number;
  winning_trades: number;
  losing_trades: number;
  win_rate: number;
  total_pnl: number;
  avg_win: number;
  avg_loss: number;
  best_trade_pnl: number;
  worst_trade_pnl: number;
  avg_trade_pnl: number;
}

const API_BASE_URL = 'http://localhost:8000';

export async function fetchAPI(endpoint: string, options: RequestInit = {}) {
  const url = `${API_BASE_URL}${endpoint}`;
  const response = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
    ...options,
  });

  if (!response.ok) {
    const errorBody = await response.text();
    throw new Error(`API Error ${response.status}: ${errorBody}`);
  }

  return response.json();
}
