
import React, { useState } from 'react';
import { TrafficCone, AlertCircle, CheckCircle, Play, Square, Circle, Loader2, Zap } from 'lucide-react';
import { Signal, SignalStatus, SignalMode } from '../types';
import { useSignals } from '../context/SignalContext';
import { toast } from 'react-toastify';
import { useNavigate } from 'react-router-dom';

interface SignalControlPanelProps {
  onBatchOperation?: (action: string, count: number) => void;
}

export const SignalControlPanel: React.FC<SignalControlPanelProps> = ({ onBatchOperation }) => {
  const { signals, setSignalStatus, setAllSignalsStatus, setAllSignalsAuto } = useSignals();
  const navigate = useNavigate();
  const [isProcessing, setIsProcessing] = useState(false);
  const [processingAction, setProcessingAction] = useState<string | null>(null);

  const manualSignalsCount = signals.filter(s => s.mode === SignalMode.MANUAL).length;
  const autoSignalsCount = signals.filter(s => s.mode === SignalMode.AUTO).length;

  const handleSetAllStatus = async (status: SignalStatus) => {
    setIsProcessing(true);
    setProcessingAction(status);
    try {
      const result = await setAllSignalsStatus(status);
      if (result.count > 0) {
        toast.success(
          <div className="flex flex-col">
            <span className="font-bold text-white">Emergency Override Activated</span>
            <span className="text-sm text-slate-300">{result.count} signals set to {status}</span>
          </div>
        );
        onBatchOperation?.(`all_${status.toLowerCase()}`, result.count);
      }
    } catch (error) {
      toast.error('Failed to set all signals');
    } finally {
      setIsProcessing(false);
      setProcessingAction(null);
    }
  };

  const handleExitAllManual = async () => {
    setIsProcessing(true);
    setProcessingAction('auto');
    try {
      const result = await setAllSignalsAuto();
      if (result.count > 0) {
        toast.success(
          <div className="flex flex-col">
            <span className="font-bold text-white">All Signals Returned to AUTO</span>
            <span className="text-sm text-slate-300">{result.count} signals now in automatic mode</span>
          </div>
        );
        onBatchOperation?.('all_auto', result.count);
      }
    } catch (error) {
      toast.error('Failed to exit manual mode');
    } finally {
      setIsProcessing(false);
      setProcessingAction(null);
    }
  };

  const handleSignalClick = async (signal: Signal) => {
    if (signal.mode === SignalMode.MANUAL) {
      await setSignalStatus(signal.id, signal.status, SignalMode.AUTO);
    } else {
      navigate('/map');
    }
  };

  const getStatusColor = (status: SignalStatus) => {
    switch (status) {
      case SignalStatus.GREEN: return 'bg-green-500 shadow-[0_0_15px_rgba(34,197,94,0.5)]';
      case SignalStatus.YELLOW: return 'bg-yellow-500 shadow-[0_0_15px_rgba(234,179,8,0.5)]';
      case SignalStatus.RED: return 'bg-red-500 shadow-[0_0_15px_rgba(239,68,68,0.5)]';
      default: return 'bg-slate-600';
    }
  };

  const getStatusBg = (status: SignalStatus) => {
    switch (status) {
      case SignalStatus.GREEN: return 'bg-green-500/10 border-green-500/20';
      case SignalStatus.YELLOW: return 'bg-yellow-500/10 border-yellow-500/20';
      case SignalStatus.RED: return 'bg-red-500/10 border-red-500/20';
      default: return 'bg-white/5 border-white/10';
    }
  };

  return (
    <div className="glass-panel rounded-3xl p-8 flex flex-col relative overflow-hidden">
      <div className="absolute inset-0 bg-gradient-to-tr from-yellow-500/5 via-transparent to-transparent pointer-events-none"></div>

      <div className="flex items-center justify-between mb-6 relative z-10">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-yellow-500/20 flex items-center justify-center">
            <TrafficCone className="w-5 h-5 text-yellow-400" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-white tracking-tight">Signal Control</h3>
            <p className="text-xs text-slate-500 uppercase tracking-wider">
              {signals.length} signals • {manualSignalsCount} manual
            </p>
          </div>
        </div>
        {manualSignalsCount > 0 && (
          <span className="px-2 py-1 bg-orange-500/20 text-orange-400 text-xs font-bold rounded-full border border-orange-500/30">
            {manualSignalsCount} MANUAL
          </span>
        )}
      </div>

      <div className="flex-1 relative z-10 mb-6">
        <div className="grid grid-cols-2 gap-3 max-h-40 overflow-y-auto">
          {signals.length > 0 ? signals.slice(0, 6).map((signal) => (
            <button
              key={signal.id}
              onClick={() => handleSignalClick(signal)}
              className={`p-3 rounded-xl border transition-all group text-left ${getStatusBg(signal.status)} hover:border-yellow-500/30`}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <div className={`w-3 h-3 rounded-full ${getStatusColor(signal.status)}`} />
                  <span className="text-xs font-bold text-white truncate max-w-16">{signal.name}</span>
                </div>
                {signal.mode === SignalMode.MANUAL && (
                  <Zap className="w-3 h-3 text-orange-400" />
                )}
              </div>
              <p className="text-[10px] text-slate-500 mt-1 truncate">{signal.location}</p>
            </button>
          )) : (
            <div className="col-span-2 flex flex-col items-center justify-center py-6 text-slate-500">
              <TrafficCone className="w-8 h-8 opacity-20 mb-2" />
              <p className="text-xs">No signals configured</p>
            </div>
          )}
        </div>
        {signals.length > 6 && (
          <button
            onClick={() => navigate('/map')}
            className="w-full mt-2 text-xs text-yellow-400 hover:text-yellow-300 font-medium"
          >
            View all {signals.length} signals →
          </button>
        )}
      </div>

      <div className="border-t border-white/5 pt-5 relative z-10">
        <p className="text-[10px] font-bold text-slate-500 uppercase tracking-widest mb-3">Emergency Controls</p>
        
        <div className="grid grid-cols-2 gap-3 mb-3">
          <button
            onClick={() => handleSetAllStatus(SignalStatus.RED)}
            disabled={isProcessing}
            className={`py-3 px-4 rounded-xl font-bold text-xs transition-all flex items-center justify-center gap-2 ${
              processingAction === 'RED'
                ? 'bg-red-600 text-white'
                : 'bg-red-500/20 hover:bg-red-500/30 text-red-400 border border-red-500/30'
            } disabled:opacity-50`}
          >
            {processingAction === 'RED' ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Square className="w-4 h-4" />
            )}
            ALL RED
          </button>
          <button
            onClick={() => handleSetAllStatus(SignalStatus.GREEN)}
            disabled={isProcessing}
            className={`py-3 px-4 rounded-xl font-bold text-xs transition-all flex items-center justify-center gap-2 ${
              processingAction === 'GREEN'
                ? 'bg-green-600 text-white'
                : 'bg-green-500/20 hover:bg-green-500/30 text-green-400 border border-green-500/30'
            } disabled:opacity-50`}
          >
            {processingAction === 'GREEN' ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Play className="w-4 h-4" />
            )}
            ALL GREEN
          </button>
        </div>

        <button
          onClick={handleExitAllManual}
          disabled={isProcessing || manualSignalsCount === 0}
          className="w-full py-3 px-4 bg-yellow-400 hover:bg-yellow-300 disabled:bg-slate-600 disabled:text-slate-400 text-black rounded-xl font-bold text-xs transition-all flex items-center justify-center gap-2 shadow-lg shadow-yellow-400/20 disabled:shadow-none"
        >
          {processingAction === 'auto' ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <CheckCircle className="w-4 h-4" />
          )}
          EXIT ALL MANUAL ({manualSignalsCount})
        </button>
      </div>

      <div className="mt-4 p-3 bg-blue-500/10 border border-blue-500/20 rounded-xl relative z-10">
        <div className="flex items-start gap-2">
          <AlertCircle className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
          <p className="text-[10px] text-blue-300/80 leading-relaxed">
            Emergency controls override all signals. Click "Exit All Manual" to restore automatic cycling.
          </p>
        </div>
      </div>
    </div>
  );
};
