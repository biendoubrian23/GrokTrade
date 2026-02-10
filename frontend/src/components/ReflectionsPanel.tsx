'use client';

import React from 'react';
import { Reflection } from '@/lib/api';

interface Props {
  reflections: Reflection[];
}

export default function ReflectionsPanel({ reflections }: Props) {
  if (reflections.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-gray-400 text-sm">
        En attente des réflexions de l&apos;agent...
      </div>
    );
  }

  const getActionIcon = (action: string | null) => {
    switch (action) {
      case 'buy': return '🟢';
      case 'sell': return '🔴';
      default: return '⏸️';
    }
  };

  const getActionColor = (action: string | null) => {
    switch (action) {
      case 'buy': return 'border-l-emerald-400 bg-emerald-50/30';
      case 'sell': return 'border-l-red-400 bg-red-50/30';
      default: return 'border-l-gray-300 bg-gray-50/30';
    }
  };

  return (
    <div className="overflow-auto max-h-full space-y-3">
      {reflections.map((r) => {
        const date = new Date(r.created_at);
        return (
          <div
            key={r.id}
            className={`border-l-4 rounded-r-lg p-3.5 ${getActionColor(r.action_taken)}`}
          >
            {/* Header */}
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                <span className="text-lg">{getActionIcon(r.action_taken)}</span>
                <span className="font-semibold text-gray-900 text-sm uppercase">
                  {r.action_taken || 'hold'}
                </span>
                {r.action_symbol && (
                  <span className="px-2 py-0.5 bg-white rounded-md text-xs font-bold text-gray-700 border border-gray-200">
                    {r.action_symbol}
                  </span>
                )}
                {r.confidence_score != null && (
                  <span className={`text-xs font-medium px-1.5 py-0.5 rounded-md
                    ${r.confidence_score >= 70 ? 'bg-emerald-100 text-emerald-700' :
                      r.confidence_score >= 40 ? 'bg-amber-100 text-amber-700' :
                      'bg-red-100 text-red-700'}`}>
                    {r.confidence_score}% confiance
                  </span>
                )}
              </div>
              <span className="text-xs text-gray-400">
                {date.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
              </span>
            </div>

            {/* Portfolio status */}
            {r.current_pnl != null && (
              <div className="flex items-center gap-3 mb-2 text-xs">
                <span className="text-gray-500">
                  Portfolio: <span className="font-mono font-medium text-gray-700">${r.current_capital?.toLocaleString()}</span>
                </span>
                <span className={`font-mono font-semibold ${r.current_pnl >= 0 ? 'text-emerald-500' : 'text-red-500'}`}>
                  {r.current_pnl >= 0 ? '+' : ''}${r.current_pnl.toFixed(2)}
                  ({r.current_pnl_percent != null ? `${r.current_pnl_percent >= 0 ? '+' : ''}${r.current_pnl_percent.toFixed(2)}%` : ''})
                </span>
              </div>
            )}

            {/* Analyse */}
            {r.market_analysis && (
              <div className="mb-1.5">
                <p className="text-xs font-medium text-gray-500 mb-0.5">📊 Analyse</p>
                <p className="text-xs text-gray-600 leading-relaxed">{r.market_analysis}</p>
              </div>
            )}

            {/* Decision */}
            {r.decision && (
              <div>
                <p className="text-xs font-medium text-gray-500 mb-0.5">🎯 Décision</p>
                <p className="text-xs text-gray-600 leading-relaxed">{r.decision}</p>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
