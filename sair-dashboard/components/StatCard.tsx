import React from 'react';
import { LucideIcon } from 'lucide-react';

interface StatCardProps {
  label: string;
  value: string | number;
  trend?: string;
  trendUp?: boolean;
  icon: LucideIcon;
  color?: string; // Optional, default to yellow/gold logic
}

export const StatCard: React.FC<StatCardProps> = ({ label, value, trend, trendUp, icon: Icon, color }) => {
  // Map incoming generic colors to our Gold/BW theme or keep specific status colors
  // If the color passed is 'text-blue-500', we might swap it to Gold for the theme consistency
  // unless semantic meaning is needed.
  
  const iconColor = color?.includes('blue') ? 'text-yellow-400' : (color || 'text-yellow-400');
  const bgGradient = color?.includes('blue') 
    ? 'from-yellow-400/20 to-yellow-400/5' 
    : `from-${color?.split('-')[1] || 'yellow'}-400/20 to-${color?.split('-')[1] || 'yellow'}-400/5`;

  return (
    <div className="glass-card rounded-3xl p-6 relative overflow-hidden group hover:-translate-y-1 transition-all duration-300">
      {/* Top Gloss Highlight */}
      <div className="absolute top-0 left-0 w-full h-1/2 bg-gradient-to-b from-white/5 to-transparent pointer-events-none"></div>
      
      <div className="relative z-10">
        <div className="flex justify-between items-start mb-4">
          <div className={`p-3 rounded-2xl bg-gradient-to-br ${bgGradient} border border-white/10 shadow-lg`}>
            <Icon className={`w-6 h-6 ${iconColor} drop-shadow-[0_0_8px_rgba(255,255,255,0.2)]`} />
          </div>
          {trend && (
            <div className={`flex items-center text-xs font-bold px-2 py-1 rounded-lg border border-white/5 ${trendUp ? 'bg-green-500/10 text-green-400' : 'bg-red-500/10 text-red-400'}`}>
              {trendUp ? '↑' : '↓'} {trend}
            </div>
          )}
        </div>
        
        <div className="mt-4">
           <h3 className="text-3xl font-bold text-white tracking-tight mb-1">{value}</h3>
           <p className="text-slate-400 text-xs font-bold uppercase tracking-wider opacity-70">{label}</p>
        </div>
      </div>

      {/* Hover Glow */}
      <div className="absolute -bottom-10 -right-10 w-32 h-32 bg-yellow-400/10 rounded-full blur-3xl opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none"></div>
    </div>
  );
};