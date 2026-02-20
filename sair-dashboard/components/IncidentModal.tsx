import React from 'react';
import { Incident, IncidentSeverity } from '../types';
import { X, CheckCircle, Clock, MapPin, Video, FileText, Download, Share2 } from 'lucide-react';

interface IncidentModalProps {
  incident: Incident;
  onClose: () => void;
  onResolve: (id: string) => void;
}

export const IncidentModal: React.FC<IncidentModalProps> = ({ incident, onClose, onResolve }) => {
  if (!incident) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/90 backdrop-blur-sm animate-in fade-in duration-300">
      <div className="glass-card w-full max-w-3xl rounded-3xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh] ring-1 ring-white/10 relative">

        {/* Header */}
        <div className="flex justify-between items-start p-8 border-b border-white/5 relative z-10 bg-black/20">
          <div>
            <div className="flex items-center space-x-4 mb-2">
              <h2 className="text-3xl font-bold text-white tracking-tight">{incident.type}</h2>
              <span className={`px-3 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider border backdrop-blur-md ${incident.severity === IncidentSeverity.CRITICAL ? 'bg-red-500/10 text-red-500 border-red-500/20' :
                incident.severity === IncidentSeverity.HIGH ? 'bg-orange-500/10 text-orange-500 border-orange-500/20' :
                  'bg-yellow-400/10 text-yellow-400 border-yellow-400/20'
                }`}>
                {incident.severity}
              </span>
            </div>
            <p className="text-slate-400 text-xs font-mono uppercase tracking-widest">CASE ID: <span className="text-white">{incident.id}</span></p>
          </div>
          <button onClick={onClose} className="p-3 bg-white/5 hover:bg-white/10 rounded-full text-slate-400 hover:text-white transition-colors border border-white/5">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-8 space-y-8 scroll-smooth bg-[#0a0a0a]">

          {/* Snapshot Area */}
          <div className="aspect-video w-full bg-black rounded-2xl overflow-hidden relative group border border-white/10 shadow-2xl">
            <img src={incident.thumbnailUrl} alt="Evidence" className="w-full h-full object-cover opacity-80" />

          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="p-5 bg-white/5 rounded-2xl border border-white/5">
              <div className="flex items-center text-slate-500 mb-2">
                <Clock className="w-4 h-4 mr-2" />
                <span className="text-[10px] font-bold uppercase tracking-widest">Timestamp</span>
              </div>
              <p className="text-white font-mono text-sm">{new Date(incident.timestamp).toLocaleString()}</p>
            </div>
            <div className="p-5 bg-white/5 rounded-2xl border border-white/5">
              <div className="flex items-center text-slate-500 mb-2">
                <MapPin className="w-4 h-4 mr-2" />
                <span className="text-[10px] font-bold uppercase tracking-widest">Location</span>
              </div>
              <p className="text-white text-sm font-medium">{incident.cameraLocation}</p>
              <p className="text-slate-500 text-xs font-mono mt-1">{incident.latitude.toFixed(4)}, {incident.longitude.toFixed(4)}</p>
            </div>
          </div>

        </div>

        {/* Footer Actions */}
        <div className="p-6 border-t border-white/5 bg-black/40 flex justify-between items-center backdrop-blur-md">
          <div className="flex space-x-3">
            <button className="p-2.5 text-slate-400 hover:text-white bg-white/5 hover:bg-white/10 rounded-xl transition-colors" title="Export Evidence">
              <Download className="w-5 h-5" />
            </button>
            <button className="p-2.5 text-slate-400 hover:text-white bg-white/5 hover:bg-white/10 rounded-xl transition-colors" title="Share Incident">
              <Share2 className="w-5 h-5" />
            </button>
          </div>

          <div className="flex space-x-4">
            <button
              onClick={onClose}
              className="px-6 py-3 text-slate-300 hover:text-white font-medium text-sm transition-colors"
            >
              Cancel
            </button>
            {!incident.resolved && (
              <button
                onClick={() => {
                  onResolve(incident.id);
                  onClose();
                }}
                className="px-8 py-3 bg-white text-black hover:bg-slate-200 rounded-xl text-sm font-bold transition-all shadow-lg flex items-center"
              >
                <CheckCircle className="w-4 h-4 mr-2" />
                Mark Resolved
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};