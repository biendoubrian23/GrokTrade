'use client';

import React from 'react';
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, ReferenceLine
} from 'recharts';
import { PortfolioSnapshot } from '@/lib/api';

interface Props {
  data: PortfolioSnapshot[];
  initialCapital: number;
  activeFilter: string;
}

export default function PerformanceChart({ data, initialCapital, activeFilter }: Props) {
  // Déterminer le format d'abscisse selon le filtre
  const getTimeLabel = (dateStr: string) => {
    const date = new Date(dateStr);
    switch (activeFilter) {
      case '1h':
        return date.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
      case '24h':
        return date.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
      case '5d':
      case '10d':
        return date.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit' }) +
          ' ' + date.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
      case '15d':
      case '1m':
        return date.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit' });
      case '3m':
        return date.toLocaleDateString('fr-FR', { day: '2-digit', month: 'short' });
      default:
        return date.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
    }
  };

  // Calculer l'intervalle de ticks selon la plage
  const getTickInterval = () => {
    const len = chartData.length;
    if (len <= 15) return 0; // Afficher tous les points
    if (activeFilter === '1h') return Math.max(1, Math.floor(len / 10));
    if (activeFilter === '24h') return Math.max(1, Math.floor(len / 12));
    if (activeFilter === '5d') return Math.max(1, Math.floor(len / 10));
    if (activeFilter === '10d') return Math.max(1, Math.floor(len / 10));
    return Math.max(1, Math.floor(len / 8));
  };

  const chartData = data.map((d) => {
    return {
      time: getTimeLabel(d.recorded_at),
      recorded_at: d.recorded_at,
      fullTime: new Date(d.recorded_at).toLocaleString('fr-FR'),
      value: d.total_value,
      pnl: d.pnl,
      pnlPercent: d.pnl_percent,
      cash: d.cash,
      positions: d.positions_value,
    };
  });

  const isPositive = chartData.length > 0 &&
    chartData[chartData.length - 1].pnl >= 0;

  const gradientColor = isPositive ? '#10b981' : '#ef4444';
  const strokeColor = isPositive ? '#10b981' : '#ef4444';

  const CustomTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      const d = payload[0].payload;
      return (
        <div className="bg-white border border-gray-200 rounded-xl px-4 py-3 shadow-lg">
          <p className="text-xs text-gray-400 mb-1">{d.fullTime}</p>
          <p className="text-lg font-bold text-gray-900">
            ${d.value?.toLocaleString('en-US', { minimumFractionDigits: 2 })}
          </p>
          <p className={`text-sm font-semibold ${d.pnl >= 0 ? 'text-emerald-500' : 'text-red-500'}`}>
            {d.pnl >= 0 ? '+' : ''}{d.pnl?.toLocaleString('en-US', { minimumFractionDigits: 2 })} USD
            ({d.pnlPercent >= 0 ? '+' : ''}{d.pnlPercent?.toFixed(2)}%)
          </p>
          <div className="flex gap-4 mt-1 text-xs text-gray-500">
            <span>Cash: ${d.cash?.toLocaleString()}</span>
            <span>Positions: ${d.positions?.toLocaleString()}</span>
          </div>
        </div>
      );
    }
    return null;
  };

  if (chartData.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <div className="text-center">
          <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-gray-50 flex items-center justify-center">
            <svg className="w-8 h-8 text-gray-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                d="M7 12l3-3 3 3 4-4M8 21l4-4 4 4M3 4h18M4 4h16v12a1 1 0 01-1 1H5a1 1 0 01-1-1V4z" />
            </svg>
          </div>
          <p className="text-gray-400 text-sm">En attente de données...</p>
          <p className="text-gray-300 text-xs mt-1">Démarrez l&apos;agent pour voir la courbe</p>
        </div>
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={chartData} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="colorPnl" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor={gradientColor} stopOpacity={0.15} />
            <stop offset="95%" stopColor={gradientColor} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
        <XAxis
          dataKey="time"
          tick={{ fontSize: 11, fill: '#94a3b8' }}
          axisLine={{ stroke: '#e2e8f0' }}
          tickLine={false}
          interval={getTickInterval()}
          angle={activeFilter !== '1h' && activeFilter !== '24h' ? -20 : 0}
          textAnchor={activeFilter !== '1h' && activeFilter !== '24h' ? 'end' : 'middle'}
          height={activeFilter !== '1h' && activeFilter !== '24h' ? 50 : 30}
        />
        <YAxis
          tick={{ fontSize: 11, fill: '#94a3b8' }}
          axisLine={false}
          tickLine={false}
          tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`}
          domain={['auto', 'auto']}
          width={55}
        />
        <Tooltip content={<CustomTooltip />} />
        <ReferenceLine
          y={initialCapital}
          stroke="#94a3b8"
          strokeDasharray="4 4"
          strokeWidth={1}
          label={{ value: 'Capital initial', position: 'right', fontSize: 10, fill: '#94a3b8' }}
        />
        <Area
          type="monotone"
          dataKey="value"
          stroke={strokeColor}
          strokeWidth={2.5}
          fillOpacity={1}
          fill="url(#colorPnl)"
          dot={false}
          activeDot={{ r: 5, strokeWidth: 2, fill: '#fff', stroke: strokeColor }}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}
