'use client';

import React from 'react';
import { Position } from '@/lib/api';

interface Props {
  positions: Position[];
}

export default function PositionsTable({ positions }: Props) {
  if (positions.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-gray-400 text-sm">
        Aucune position ouverte
      </div>
    );
  }

  return (
    <div className="overflow-auto max-h-full">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-xs text-gray-400 uppercase tracking-wider">
            <th className="text-left py-2 px-3 font-medium">Symbol</th>
            <th className="text-right py-2 px-3 font-medium">Qté</th>
            <th className="text-right py-2 px-3 font-medium">Entrée</th>
            <th className="text-right py-2 px-3 font-medium">Actuel</th>
            <th className="text-right py-2 px-3 font-medium">P&L</th>
            <th className="text-right py-2 px-3 font-medium">%</th>
          </tr>
        </thead>
        <tbody>
          {positions.map((pos) => {
            const isPositive = pos.unrealized_pl >= 0;
            return (
              <tr key={pos.symbol} className="border-t border-gray-50 hover:bg-gray-50/50 transition-colors">
                <td className="py-2.5 px-3">
                  <span className="font-semibold text-gray-900">{pos.symbol}</span>
                </td>
                <td className="text-right py-2.5 px-3 text-gray-600 font-mono text-xs">
                  {pos.qty.toFixed(pos.qty % 1 === 0 ? 0 : 2)}
                </td>
                <td className="text-right py-2.5 px-3 text-gray-600 font-mono text-xs">
                  ${pos.avg_entry_price.toFixed(2)}
                </td>
                <td className="text-right py-2.5 px-3 text-gray-900 font-mono text-xs font-medium">
                  ${pos.current_price.toFixed(2)}
                </td>
                <td className={`text-right py-2.5 px-3 font-mono text-xs font-semibold ${isPositive ? 'text-emerald-500' : 'text-red-500'}`}>
                  {isPositive ? '+' : ''}${pos.unrealized_pl.toFixed(2)}
                </td>
                <td className="text-right py-2.5 px-3">
                  <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold
                    ${isPositive ? 'bg-emerald-50 text-emerald-600' : 'bg-red-50 text-red-600'}`}>
                    {isPositive ? '+' : ''}{(pos.unrealized_plpc * 100).toFixed(2)}%
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
