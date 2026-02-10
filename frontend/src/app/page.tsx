'use client';

import React, { useState, useEffect, useCallback } from 'react';
import PerformanceChart from '@/components/PerformanceChart';
import PositionsTable from '@/components/PositionsTable';
import TradesHistory from '@/components/TradesHistory';
import ReflectionsPanel from '@/components/ReflectionsPanel';
import { useWebSocket } from '@/hooks/useWebSocket';
import {
  fetchAPI, AgentStatus, Trade, Position,
  Reflection, PortfolioSnapshot, SessionStats
} from '@/lib/api';

type Tab = 'dashboard' | 'reflections' | 'trades';
type TimeFilter = '1h' | '24h' | '5d' | '10d' | '15d' | '1m' | '3m';

const TIME_FILTERS: { label: string; value: TimeFilter; hours: number }[] = [
  { label: '1H', value: '1h', hours: 1 },
  { label: '24H', value: '24h', hours: 24 },
  { label: '5J', value: '5d', hours: 120 },
  { label: '10J', value: '10d', hours: 240 },
  { label: '15J', value: '15d', hours: 360 },
  { label: '1M', value: '1m', hours: 720 },
  { label: '3M', value: '3m', hours: 2160 },
];

export default function Home() {
  const [activeTab, setActiveTab] = useState<Tab>('dashboard');
  const [timeFilter, setTimeFilter] = useState<TimeFilter>('24h');

  const [status, setStatus] = useState<AgentStatus | null>(null);
  const [portfolioHistory, setPortfolioHistory] = useState<PortfolioSnapshot[]>([]);
  const [positions, setPositions] = useState<Position[]>([]);
  const [trades, setTrades] = useState<Trade[]>([]);
  const [reflections, setReflections] = useState<Reflection[]>([]);
  const [stats, setStats] = useState<SessionStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [isStarting, setIsStarting] = useState(false);

  const { isConnected, lastMessage } = useWebSocket();

  // ── Fetch data ─────────────────────────────────────────────
  const loadData = useCallback(async () => {
    try {
      const [statusRes, posRes, tradesRes, reflRes, histRes] = await Promise.allSettled([
        fetchAPI('/api/status'),
        fetchAPI('/api/positions'),
        fetchAPI('/api/trades?limit=50'),
        fetchAPI('/api/reflections?limit=30'),
        fetchAPI(`/api/portfolio/history?hours=${TIME_FILTERS.find(f => f.value === timeFilter)?.hours || 24}`),
      ]);

      if (statusRes.status === 'fulfilled') setStatus(statusRes.value);
      if (posRes.status === 'fulfilled') setPositions(posRes.value);
      if (tradesRes.status === 'fulfilled') setTrades(tradesRes.value);
      if (reflRes.status === 'fulfilled') setReflections(reflRes.value);
      if (histRes.status === 'fulfilled') setPortfolioHistory(histRes.value);

      // Stats
      try {
        const statsRes = await fetchAPI('/api/session/stats');
        if (!statsRes.error) setStats(statsRes);
      } catch {}
    } catch (e) {
      console.error('Error loading data:', e);
    }
  }, [timeFilter]);

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 15000); // Refresh every 15s
    return () => clearInterval(interval);
  }, [loadData]);

  // ── WebSocket updates ──────────────────────────────────────
  useEffect(() => {
    if (!lastMessage) return;
    const { type, data } = lastMessage;

    if (type === 'initial_status' || type === 'status') {
      setStatus(data);
    }
    if (type === 'trading_update' && data) {
      setStatus(prev => prev ? {
        ...prev,
        portfolio_value: data.portfolio_value,
        cash: data.cash,
        pnl: data.pnl,
        pnl_percent: data.pnl_percent,
        positions_count: data.positions_count,
        is_running: true,
      } : prev);

      if (data.positions) setPositions(data.positions);

      // Add to history
      setPortfolioHistory(prev => [...prev, {
        total_value: data.portfolio_value,
        cash: data.cash,
        positions_value: data.portfolio_value - data.cash,
        pnl: data.pnl,
        pnl_percent: data.pnl_percent,
        positions_count: data.positions_count,
        recorded_at: data.timestamp,
      }]);
    }
    if (type === 'trade') {
      loadData(); // Reload trades
    }
    if (type === 'agent_status') {
      setStatus(prev => prev ? { ...prev, is_running: lastMessage.status === 'running' } : prev);
    }
  }, [lastMessage, loadData]);

  // ── Agent controls ─────────────────────────────────────────
  const startAgent = async () => {
    setIsStarting(true);
    try {
      await fetchAPI('/api/agent/start', { method: 'POST' });
      setTimeout(loadData, 2000);
    } catch (e) {
      alert('Erreur démarrage: ' + e);
    }
    setIsStarting(false);
  };

  const stopAgent = async () => {
    try {
      await fetchAPI('/api/agent/stop', { method: 'POST' });
      setTimeout(loadData, 1000);
    } catch (e) {
      alert('Erreur arrêt: ' + e);
    }
  };

  // ── Computed values ────────────────────────────────────────
  const pnl = status?.pnl ?? 0;
  const pnlPct = status?.pnl_percent ?? 0;
  const portfolio = status?.portfolio_value ?? 50000;
  const cash = status?.cash ?? 50000;
  const initialCapital = status?.initial_capital ?? 50000;
  const isRunning = status?.is_running ?? false;
  const realizedPnl = (status as any)?.realized_pnl ?? 0;
  const unrealizedPnl = (status as any)?.unrealized_pnl ?? 0;

  return (
    <div className="min-h-screen bg-white">
      {/* ── Header ──────────────────────────────────────── */}
      <header className="border-b border-gray-100 px-6 py-4">
        <div className="flex items-center justify-between max-w-[1600px] mx-auto">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-gray-900 to-gray-700 flex items-center justify-center">
              <span className="text-white font-bold text-sm">G</span>
            </div>
            <div>
              <h1 className="text-lg font-bold text-gray-900 tracking-tight">GrokTrade</h1>
              <p className="text-xs text-gray-400">Agent SNIPER</p>
            </div>
          </div>

          <div className="flex items-center gap-4">
            {/* Connection status */}
            <div className="flex items-center gap-1.5">
              <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-emerald-400 pulse-dot' : 'bg-red-400'}`} />
              <span className="text-xs text-gray-400">{isConnected ? 'Connecté' : 'Déconnecté'}</span>
            </div>

            {/* Market status */}
            <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gray-50">
              <div className={`w-2 h-2 rounded-full ${status?.market_open ? 'bg-emerald-400' : 'bg-gray-300'}`} />
              <span className="text-xs text-gray-500">
                Marché {status?.market_open ? 'ouvert' : 'fermé'}
              </span>
            </div>

            {/* Start/Stop */}
            <button
              onClick={isRunning ? stopAgent : startAgent}
              disabled={isStarting}
              className={`px-5 py-2 rounded-xl text-sm font-semibold transition-all duration-200
                ${isRunning
                  ? 'bg-red-50 text-red-600 hover:bg-red-100 border border-red-200'
                  : 'bg-gray-900 text-white hover:bg-gray-800 shadow-sm'
                }
                ${isStarting ? 'opacity-50 cursor-not-allowed' : ''}
              `}
            >
              {isStarting ? 'Démarrage...' : isRunning ? '■ Arrêter' : '▶ Démarrer'}
            </button>
          </div>
        </div>
      </header>

      {/* ── Tabs ────────────────────────────────────────── */}
      <nav className="border-b border-gray-100 px-6">
        <div className="flex gap-1 max-w-[1600px] mx-auto">
          {([
            { id: 'dashboard', label: 'Dashboard', icon: '📊' },
            { id: 'reflections', label: 'Réflexions IA', icon: '🧠' },
            { id: 'trades', label: 'Historique Trades', icon: '📋' },
          ] as const).map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-4 py-3 text-sm font-medium transition-all
                ${activeTab === tab.id
                  ? 'text-gray-900 border-b-2 border-gray-900'
                  : 'text-gray-400 hover:text-gray-600 border-b-2 border-transparent'
                }`}
            >
              <span className="mr-1.5">{tab.icon}</span>
              {tab.label}
            </button>
          ))}
        </div>
      </nav>

      {/* ── Content ─────────────────────────────────────── */}
      <main className="max-w-[1600px] mx-auto p-6">

        {/* ── TAB: Dashboard ───────────────────────────── */}
        {activeTab === 'dashboard' && (
          <div className="space-y-6">
            {/* KPI Cards */}
            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-4">
              {/* Portfolio Value */}
              <div className={`col-span-2 rounded-2xl p-5 border ${pnl >= 0 ? 'border-emerald-100 glow-green' : 'border-red-100 glow-red'}`}>
                <p className="text-xs text-gray-400 uppercase tracking-wider font-medium mb-1">Portfolio</p>
                <p className="text-3xl font-bold text-gray-900 tracking-tight">
                  ${portfolio.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </p>
                <div className="flex items-center gap-2 mt-1">
                  <span className={`text-sm font-semibold ${pnl >= 0 ? 'text-emerald-500' : 'text-red-500'}`}>
                    {pnl >= 0 ? '▲' : '▼'} {pnl >= 0 ? '+' : ''}{pnl.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} USD
                  </span>
                  <span className={`text-xs px-2 py-0.5 rounded-full font-semibold
                    ${pnlPct >= 0 ? 'bg-emerald-50 text-emerald-600' : 'bg-red-50 text-red-600'}`}>
                    {pnlPct >= 0 ? '+' : ''}{pnlPct.toFixed(2)}%
                  </span>
                </div>
              </div>

              {/* P&L Réalisé */}
              <div className={`rounded-2xl p-5 border ${realizedPnl >= 0 ? 'border-emerald-100' : 'border-red-100'}`}>
                <p className="text-xs text-gray-400 uppercase tracking-wider font-medium mb-1">P&L Réalisé</p>
                <p className={`text-xl font-bold ${realizedPnl >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                  {realizedPnl >= 0 ? '+' : ''}{realizedPnl.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}$
                </p>
                <p className="text-[10px] text-gray-400 mt-1">Gains encaissés</p>
              </div>

              {/* P&L Non-réalisé */}
              <div className={`rounded-2xl p-5 border ${unrealizedPnl >= 0 ? 'border-emerald-100' : 'border-red-100'}`}>
                <p className="text-xs text-gray-400 uppercase tracking-wider font-medium mb-1">P&L Latent</p>
                <p className={`text-xl font-bold ${unrealizedPnl >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                  {unrealizedPnl >= 0 ? '+' : ''}{unrealizedPnl.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}$
                </p>
                <p className="text-[10px] text-gray-400 mt-1">Positions ouvertes</p>
              </div>

              {/* Cash */}
              <div className="rounded-2xl p-5 bg-gray-50/80 border border-gray-100">
                <p className="text-xs text-gray-400 uppercase tracking-wider font-medium mb-1">Cash</p>
                <p className="text-xl font-bold text-gray-900">${cash.toLocaleString('en-US', { minimumFractionDigits: 0 })}</p>
              </div>

              {/* Positions */}
              <div className="rounded-2xl p-5 bg-gray-50/80 border border-gray-100">
                <p className="text-xs text-gray-400 uppercase tracking-wider font-medium mb-1">Positions</p>
                <p className="text-xl font-bold text-gray-900">{status?.positions_count ?? 0}</p>
              </div>

              {/* Win Rate */}
              <div className="rounded-2xl p-5 bg-gray-50/80 border border-gray-100">
                <p className="text-xs text-gray-400 uppercase tracking-wider font-medium mb-1">Win Rate</p>
                <p className="text-xl font-bold text-gray-900">{stats?.win_rate?.toFixed(0) ?? '—'}%</p>
              </div>

              {/* Objectif */}
              <div className="rounded-2xl p-5 bg-gray-50/80 border border-gray-100">
                <p className="text-xs text-gray-400 uppercase tracking-wider font-medium mb-1">Objectif</p>
                <div className="flex items-center gap-2">
                  <p className="text-xl font-bold text-gray-900">+20%</p>
                  {pnlPct >= 20 && <span className="text-lg">🏆</span>}
                </div>
                <div className="w-full bg-gray-200 rounded-full h-1.5 mt-2">
                  <div
                    className={`h-1.5 rounded-full transition-all duration-500 ${pnlPct >= 20 ? 'bg-emerald-400' : pnlPct >= 0 ? 'bg-blue-400' : 'bg-red-400'}`}
                    style={{ width: `${Math.min(Math.max(pnlPct / 20 * 100, 0), 100)}%` }}
                  />
                </div>
              </div>
            </div>

            {/* Chart + Time Filters */}
            <div className="rounded-2xl border border-gray-100 overflow-hidden">
              <div className="flex items-center justify-between px-5 py-3 border-b border-gray-50">
                <h2 className="text-sm font-semibold text-gray-700">Courbe de Performance</h2>
                <div className="flex gap-1">
                  {TIME_FILTERS.map((f) => (
                    <button
                      key={f.value}
                      onClick={() => setTimeFilter(f.value)}
                      className={`px-3 py-1 rounded-lg text-xs font-medium transition-all
                        ${timeFilter === f.value
                          ? 'bg-gray-900 text-white'
                          : 'text-gray-400 hover:text-gray-600 hover:bg-gray-50'
                        }`}
                    >
                      {f.label}
                    </button>
                  ))}
                </div>
              </div>
              <div className="h-[400px] p-4">
                <PerformanceChart
                  data={portfolioHistory}
                  initialCapital={initialCapital}
                  activeFilter={timeFilter}
                />
              </div>
            </div>

            {/* Positions + Recent Trades */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Positions */}
              <div className="rounded-2xl border border-gray-100 overflow-hidden">
                <div className="px-5 py-3 border-b border-gray-50">
                  <h2 className="text-sm font-semibold text-gray-700">
                    Positions Ouvertes
                    <span className="ml-2 text-xs text-gray-400 font-normal">{positions.length}</span>
                  </h2>
                </div>
                <div className="h-[300px] p-2">
                  <PositionsTable positions={positions} />
                </div>
              </div>

              {/* Recent Trades */}
              <div className="rounded-2xl border border-gray-100 overflow-hidden">
                <div className="px-5 py-3 border-b border-gray-50">
                  <h2 className="text-sm font-semibold text-gray-700">
                    Derniers Trades
                    <span className="ml-2 text-xs text-gray-400 font-normal">{trades.length}</span>
                  </h2>
                </div>
                <div className="h-[300px] p-2 overflow-y-auto">
                  <TradesHistory trades={trades.slice(0, 15)} />
                </div>
              </div>
            </div>

            {/* Dernière réflexion */}
            {reflections.length > 0 && (
              <div className="rounded-2xl border border-gray-100 overflow-hidden">
                <div className="px-5 py-3 border-b border-gray-50 flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-gray-700">🧠 Dernière Réflexion de l&apos;Agent</h2>
                  <button
                    onClick={() => setActiveTab('reflections')}
                    className="text-xs text-blue-500 hover:text-blue-600 font-medium"
                  >
                    Voir tout →
                  </button>
                </div>
                <div className="p-4">
                  <ReflectionsPanel reflections={reflections.slice(0, 1)} />
                </div>
              </div>
            )}
          </div>
        )}

        {/* ── TAB: Réflexions ──────────────────────────── */}
        {activeTab === 'reflections' && (
          <div className="rounded-2xl border border-gray-100 overflow-hidden">
            <div className="px-5 py-3 border-b border-gray-50">
              <h2 className="text-sm font-semibold text-gray-700">
                🧠 Réflexions de l&apos;Agent SNIPER
                <span className="ml-2 text-xs text-gray-400 font-normal">
                  Chaque minute, l&apos;agent analyse et décide
                </span>
              </h2>
            </div>
            <div className="p-4 max-h-[calc(100vh-220px)] overflow-y-auto">
              <ReflectionsPanel reflections={reflections} />
            </div>
          </div>
        )}

        {/* ── TAB: Trades ──────────────────────────────── */}
        {activeTab === 'trades' && (
          <div className="space-y-4">
            {/* Stats */}
            {stats && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="rounded-2xl p-4 bg-gray-50 border border-gray-100">
                  <p className="text-xs text-gray-400 uppercase font-medium">Total Trades</p>
                  <p className="text-2xl font-bold text-gray-900">{stats.total_trades}</p>
                </div>
                <div className="rounded-2xl p-4 bg-gray-50 border border-gray-100">
                  <p className="text-xs text-gray-400 uppercase font-medium">Win Rate</p>
                  <p className="text-2xl font-bold text-emerald-500">{stats.win_rate.toFixed(0)}%</p>
                </div>
                <div className="rounded-2xl p-4 bg-gray-50 border border-gray-100">
                  <p className="text-xs text-gray-400 uppercase font-medium">Gain Moyen</p>
                  <p className="text-2xl font-bold text-emerald-500">+${stats.avg_win.toFixed(2)}</p>
                </div>
                <div className="rounded-2xl p-4 bg-gray-50 border border-gray-100">
                  <p className="text-xs text-gray-400 uppercase font-medium">Perte Moyenne</p>
                  <p className="text-2xl font-bold text-red-500">${stats.avg_loss.toFixed(2)}</p>
                </div>
              </div>
            )}

            <div className="rounded-2xl border border-gray-100 overflow-hidden">
              <div className="px-5 py-3 border-b border-gray-50">
                <h2 className="text-sm font-semibold text-gray-700">
                  📋 Tous les Trades
                  <span className="ml-2 text-xs text-gray-400 font-normal">{trades.length} trades</span>
                </h2>
              </div>
              <div className="p-4 max-h-[calc(100vh-300px)] overflow-y-auto">
                <TradesHistory trades={trades} />
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
