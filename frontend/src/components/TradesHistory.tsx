'use client';

import React from 'react';
import { Trade } from '@/lib/api';

interface Props {
  trades: Trade[];
}

export default function TradesHistory({ trades }: Props) {
  if (trades.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-gray-400 text-sm">
        Aucun trade effectué
      </div>
    );
  }

  return (
    <div className="overflow-auto max-h-full space-y-1.5">
      {trades.map((trade) => {
        const isBuy = trade.side === 'buy';
        const date = new Date(trade.created_at);
        return (
          <div
            key={trade.id}
            className="flex items-center gap-3 px-3 py-2.5 rounded-lg bg-gray-50/80 hover:bg-gray-100/80 transition-colors"
          >
            {/* Icon */}
            <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0
              ${isBuy ? 'bg-blue-50 text-blue-500' : 'bg-orange-50 text-orange-500'}`}>
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                {isBuy ? (
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 19V5m0 0l-7 7m7-7l7 7" />
                ) : (
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 5v14m0 0l7-7m-7 7l-7-7" />
                )}
              </svg>
            </div>

            {/* Info */}
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <span className={`text-xs font-bold uppercase ${isBuy ? 'text-blue-500' : 'text-orange-500'}`}>
                  {trade.side}
                </span>
                <span className="font-semibold text-gray-900 text-sm">{trade.symbol}</span>
                <span className="text-xs text-gray-400">
                  {trade.quantity?.toFixed(2)} @ ${trade.price?.toFixed(2)}
                </span>
              </div>
              {trade.reasoning && (
                <p className="text-xs text-gray-400 truncate mt-0.5">{trade.reasoning}</p>
              )}
            </div>

            {/* P&L */}
            <div className="text-right flex-shrink-0">
              {trade.pnl != null ? (
                <>
                  <p className={`text-sm font-semibold font-mono ${trade.pnl >= 0 ? 'text-emerald-500' : 'text-red-500'}`}>
                    {trade.pnl >= 0 ? '+' : ''}${trade.pnl.toFixed(2)}
                  </p>
                  <p className={`text-xs ${trade.pnl_percent && trade.pnl_percent >= 0 ? 'text-emerald-400' : 'text-red-400'}`}>
                    {trade.pnl_percent && trade.pnl_percent >= 0 ? '+' : ''}{trade.pnl_percent?.toFixed(2)}%
                  </p>
                </>
              ) : (
                <p className="text-xs text-gray-400 font-mono">${trade.total_value?.toFixed(0)}</p>
              )}
            </div>

            {/* Time */}
            <div className="text-xs text-gray-300 flex-shrink-0 w-12 text-right">
              {date.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}
            </div>
          </div>
        );
      })}
    </div>
  );
}
