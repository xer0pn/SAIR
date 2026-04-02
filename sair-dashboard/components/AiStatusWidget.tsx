
import React, { useState, useEffect } from 'react';
import { Activity, Cpu, Database, Eye, ShieldCheck, Zap } from 'lucide-react';
import { getSystemTelemetry, SystemTelemetry } from '../services/api';

export const AiStatusWidget: React.FC = () => {
  const [telemetry, setTelemetry] = useState<SystemTelemetry | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchTelemetry = async () => {
      try {
        const data = await getSystemTelemetry();
        setTelemetry(data);
        setLoading(false);
        setError(null);
      } catch (err) {
        console.error('Failed to fetch AI telemetry:', err);
        setError('Connection lost');
      }
    };

    fetchTelemetry();
    const interval = setInterval(fetchTelemetry, 2000); // Poll every 2 seconds
    return () => clearInterval(interval);
  }, []);

  if (loading && !telemetry) {
    return (
      <div className="glass-panel p-6 rounded-3xl animate-pulse bg-white/5 border border-white/10">
        <div className="h-4 bg-white/5 rounded w-1/3 mb-4"></div>
        <div className="space-y-3">
          <div className="h-20 bg-white/5 rounded-2xl"></div>
          <div className="h-20 bg-white/5 rounded-2xl"></div>
        </div>
      </div>
    );
  }

  const cameraIds = telemetry ? Object.keys(telemetry).filter(key => key !== 'system') : [];
  const system = telemetry?.system;

  return (
    <div className="glass-panel p-6 rounded-3xl relative overflow-hidden group bg-[#0f1115]/80 border border-white/10 shadow-2xl backdrop-blur-xl transition-all duration-500 hover:border-yellow-400/20">
      <div className="absolute inset-0 bg-gradient-to-br from-yellow-400/5 to-transparent pointer-events-none transition-opacity duration-700 group-hover:opacity-100 opacity-50"></div>
      
      <div className="flex items-center justify-between mb-6 relative z-10">
        <div className="flex items-center space-x-4">
          <div className="p-2.5 bg-yellow-400/10 rounded-2xl border border-yellow-400/20 group-hover:scale-110 transition-transform duration-500">
            <Zap className="w-5 h-5 text-yellow-400" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-white tracking-tight">AI Tracking Health</h3>
            <div className="flex items-center space-x-2">
              <span className="flex h-1.5 w-1.5 rounded-full bg-green-500 animate-pulse"></span>
              <p className="text-[10px] text-slate-500 uppercase tracking-widest font-black">Processor Active</p>
            </div>
          </div>
        </div>
        
        {system && (
          <div className="flex items-center space-x-4 bg-black/40 px-4 py-2 rounded-2xl border border-white/5 shadow-inner">
            <div className="flex items-center space-x-2">
              <Cpu className="w-3.5 h-3.5 text-slate-400" />
              <span className="text-xs font-mono font-bold text-slate-300">{system.cpu_percent}%</span>
            </div>
            <div className="flex items-center space-x-2 border-l border-white/10 pl-4">
              <Database className="w-3.5 h-3.5 text-slate-400" />
              <span className="text-xs font-mono font-bold text-slate-300">{system.memory_percent}%</span>
            </div>
          </div>
        )}
      </div>

      <div className="space-y-3 relative z-10 max-h-[300px] overflow-y-auto pr-1 custom-scrollbar">
        {error ? (
          <div className="p-5 bg-red-500/10 border border-red-500/20 rounded-2xl flex flex-col items-center justify-center space-y-2">
            <Activity className="w-6 h-6 text-red-500 animate-pulse" />
            <span className="text-[10px] font-black text-red-500 uppercase tracking-widest">{error}</span>
          </div>
        ) : cameraIds.length === 0 ? (
          <div className="p-8 bg-white/5 rounded-2xl text-center border border-dashed border-white/10 flex flex-col items-center">
            <Eye className="w-8 h-8 text-slate-700 mb-3" />
            <p className="text-[10px] text-slate-600 uppercase tracking-widest font-bold">Scanning for streams...</p>
          </div>
        ) : (
          cameraIds.map(cid => {
            const stats = telemetry![cid];
            return (
              <div 
                key={cid}
                className="p-4 bg-white/2 border border-white/5 rounded-2xl hover:bg-white/5 hover:border-yellow-400/10 transition-all duration-300 group/item relative overflow-hidden"
              >
                {/* Status Glow */}
                <div className="absolute top-0 right-0 w-16 h-16 bg-yellow-400/5 blur-2xl -mr-8 -mt-8 rounded-full"></div>
                
                <div className="flex items-center justify-between mb-4 relative z-10">
                  <div className="flex items-center space-x-3">
                    <div className="w-10 h-10 rounded-xl bg-[#0f1115] flex items-center justify-center border border-white/10 shadow-lg group-hover/item:border-yellow-400/30 transition-colors">
                       <Eye className="w-5 h-5 text-yellow-400" />
                    </div>
                    <div>
                      <p className="text-xs font-black text-slate-100 uppercase tracking-widest">{cid}</p>
                      <p className="text-[10px] text-slate-500 font-mono tracking-tighter">Processed: {stats.frames_processed?.toLocaleString()}</p>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="flex items-center justify-end space-x-2">
                      <p className="text-base font-mono font-black text-yellow-400 leading-none tracking-tighter">{stats.fps}</p>
                      <span className="text-[10px] font-bold text-slate-600 uppercase">FPS</span>
                    </div>
                    <p className="text-[9px] text-slate-700 uppercase font-black tracking-tighter">Throughput</p>
                  </div>
                </div>
                
                <div className="grid grid-cols-3 gap-3 relative z-10">
                  <div className="bg-black/40 p-2.5 rounded-xl border border-white/5 text-center shadow-inner group-hover/item:border-white/10 transition-colors">
                    <p className="text-sm font-black text-white">{stats.active_tracks}</p>
                    <p className="text-[8px] text-slate-600 uppercase font-bold tracking-tighter">Tracks</p>
                  </div>
                  <div className="bg-black/40 p-2.5 rounded-xl border border-white/5 text-center shadow-inner group-hover/item:border-white/10 transition-colors">
                    <p className="text-sm font-black text-slate-200">{stats.confirmed_tracks}</p>
                    <p className="text-[8px] text-slate-600 uppercase font-bold tracking-tighter">Verified</p>
                  </div>
                  <div className="bg-black/40 p-2.5 rounded-xl border border-white/5 text-center shadow-inner group-hover/item:border-white/10 transition-colors relative overflow-hidden">
                    {stats.accidents_active > 0 && (
                      <div className="absolute inset-0 bg-red-600/20 animate-pulse"></div>
                    )}
                    <p className={`text-sm font-black transition-colors ${stats.accidents_active > 0 ? 'text-red-500' : 'text-slate-500'}`}>
                      {stats.accidents_active}
                    </p>
                    <p className={`text-[8px] uppercase font-bold tracking-tighter transition-colors ${stats.accidents_active > 0 ? 'text-red-500/70' : 'text-slate-700'}`}>
                      Critical
                    </p>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>
      
      <div className="mt-5 pt-4 border-t border-white/5 flex items-center justify-between relative z-10">
        <div className="flex items-center space-x-2">
           <ShieldCheck className="w-3.5 h-3.5 text-green-500/60" />
           <p className="text-[9px] text-slate-600 uppercase tracking-widest font-black">YOLOv8 Engine-V2 Secured</p>
        </div>
        <div className="px-2 py-0.5 bg-white/5 rounded border border-white/5">
          <p className="text-[8px] font-mono text-slate-700 font-bold">NODE_PR_4.2</p>
        </div>
      </div>
    </div>
  );
};
