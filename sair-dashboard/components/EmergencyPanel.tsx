
import React, { useState } from 'react';
import { Ambulance, Clock, MapPin, AlertTriangle, CheckCircle, Navigation, Loader2 } from 'lucide-react';
import { EmergencyDispatch, EmergencyDispatchStatus } from '../types';
import { triggerTestEmergency } from '../services/api';
import { toast } from 'react-toastify';

interface EmergencyPanelProps {
  dispatches: EmergencyDispatch[];
  onNewDispatch: (dispatch: EmergencyDispatch) => void;
}

const getRelativeTime = (timestamp: string): string => {
  const now = new Date().getTime();
  const then = new Date(timestamp).getTime();
  const diffMs = now - then;
  const diffMins = Math.floor(diffMs / 60000);

  if (diffMins < 1) return 'Just now';
  if (diffMins < 60) return `${diffMins}m ago`;
  return `${Math.floor(diffMins / 60)}h ${diffMins % 60}m ago`;
};

const getStatusColor = (status: EmergencyDispatchStatus) => {
  const colors = {
    [EmergencyDispatchStatus.DISPATCHED]: 'bg-red-500/20 text-red-400 border-red-500/30',
    [EmergencyDispatchStatus.EN_ROUTE]: 'bg-orange-500/20 text-orange-400 border-orange-500/30',
    [EmergencyDispatchStatus.ON_SCENE]: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30',
    [EmergencyDispatchStatus.COMPLETED]: 'bg-green-500/20 text-green-400 border-green-500/30',
  };
  return colors[status] || colors[EmergencyDispatchStatus.DISPATCHED];
};

const getStatusIcon = (status: EmergencyDispatchStatus) => {
  if (status === EmergencyDispatchStatus.COMPLETED) return <CheckCircle className="w-3.5 h-3.5" />;
  return <Clock className="w-3.5 h-3.5" />;
};

export const EmergencyPanel: React.FC<EmergencyPanelProps> = ({ dispatches, onNewDispatch }) => {
  const [isTriggering, setIsTriggering] = useState(false);

  const handleTestEmergency = async () => {
    setIsTriggering(true);
    try {
      const result = await triggerTestEmergency();
      if (result.dispatch) {
        onNewDispatch(result.dispatch as EmergencyDispatch);
        toast.error(
          <div className="flex flex-col">
            <span className="font-bold text-red-400">Emergency Dispatch Activated</span>
            <span className="text-sm text-slate-200">Ambulance dispatch {result.dispatch.id} en route</span>
          </div>,
          { icon: '🚨' }
        );
      }
    } catch (error) {
      console.error('Failed to trigger test emergency:', error);
      toast.error('Failed to trigger test emergency');
    } finally {
      setIsTriggering(false);
    }
  };

  const activeDispatches = dispatches.filter(
    d => d.status !== EmergencyDispatchStatus.COMPLETED
  );

  return (
    <div className="glass-panel rounded-3xl p-8 flex flex-col relative overflow-hidden">
      <div className="absolute inset-0 bg-gradient-to-tr from-red-500/5 via-transparent to-transparent pointer-events-none"></div>

      <div className="flex items-center justify-between mb-6 relative z-10">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-red-500/20 flex items-center justify-center">
            <Ambulance className="w-5 h-5 text-red-400" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-white tracking-tight">Emergency Response</h3>
            <p className="text-xs text-slate-500 uppercase tracking-wider">
              {activeDispatches.length > 0 
                ? `${activeDispatches.length} active dispatch${activeDispatches.length > 1 ? 'es' : ''}`
                : 'No active emergencies'
              }
            </p>
          </div>
        </div>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto relative z-10 mb-6 max-h-64">
        {activeDispatches.length > 0 ? (
          activeDispatches.map((dispatch) => (
            <div
              key={dispatch.id}
              className="p-4 bg-white/5 rounded-2xl border border-white/5 hover:border-red-500/20 transition-all group"
            >
              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-lg bg-red-500/20 flex items-center justify-center shrink-0 mt-0.5">
                  <Ambulance className="w-4 h-4 text-red-400" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <span className={`px-2 py-0.5 text-[9px] font-bold uppercase rounded border flex items-center gap-1 ${getStatusColor(dispatch.status as EmergencyDispatchStatus)}`}>
                      {getStatusIcon(dispatch.status as EmergencyDispatchStatus)}
                      {dispatch.status}
                    </span>
                    <span className="text-xs font-bold text-white">{dispatch.dispatchType}</span>
                  </div>
                  <p className="text-xs text-slate-300 font-medium mb-1">
                    {dispatch.incidentType} - {dispatch.cameraName}
                  </p>
                  <div className="flex items-center gap-4 text-[10px] text-slate-500">
                    <span className="flex items-center gap-1">
                      <MapPin className="w-3 h-3" />
                      {dispatch.location}
                    </span>
                    <span className="flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      {getRelativeTime(dispatch.timestamp)}
                    </span>
                    {dispatch.estimatedArrivalMinutes && (
                      <span className="flex items-center gap-1 text-yellow-400 font-medium">
                        <Navigation className="w-3 h-3" />
                        ETA: {dispatch.estimatedArrivalMinutes} min
                      </span>
                    )}
                  </div>
                  {dispatch.notes && (
                    <p className="text-[10px] text-slate-400 mt-2 italic border-l-2 border-yellow-500/30 pl-2">
                      {dispatch.notes}
                    </p>
                  )}
                </div>
              </div>
            </div>
          ))
        ) : (
          <div className="flex flex-col items-center justify-center py-8 text-slate-500">
            <div className="w-14 h-14 bg-green-500/10 rounded-full flex items-center justify-center mb-3">
              <CheckCircle className="w-7 h-7 text-green-400" />
            </div>
            <p className="text-sm font-medium text-slate-400">All Clear</p>
            <p className="text-xs text-slate-600">No active emergency responses</p>
          </div>
        )}
      </div>

      <button
        onClick={handleTestEmergency}
        disabled={isTriggering}
        className="w-full py-3 px-4 bg-gradient-to-r from-red-600 to-orange-600 hover:from-red-500 hover:to-orange-500 disabled:from-red-800 disabled:to-orange-800 text-white rounded-xl font-bold text-sm uppercase tracking-wider transition-all shadow-lg shadow-red-500/20 disabled:shadow-none flex items-center justify-center gap-2 relative z-10"
      >
        {isTriggering ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            Dispatching...
          </>
        ) : (
          <>
            <AlertTriangle className="w-4 h-4" />
            Test Emergency Dispatch
          </>
        )}
      </button>

      <p className="text-[10px] text-slate-600 text-center mt-3 relative z-10">
        Test ambulance dispatch notification for demonstration
      </p>
    </div>
  );
};
