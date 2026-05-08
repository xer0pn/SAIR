
import React, { useState } from 'react';
import { Incident, IncidentSeverity } from '../types';
import { AlertTriangle, Clock, MapPin, CheckCircle, ExternalLink, Filter, Search, Calendar } from 'lucide-react';
import { IncidentModal } from '../components/IncidentModal';
import { toast } from 'react-toastify';
import { useIncidents } from '../context/IncidentContext';
import { useAuth } from '../context/AuthContext';
import { useCameras } from '../context/CameraContext';

export const IncidentLog: React.FC = () => {
  const { incidents, resolveIncident, fetchWithFilters, isLoading } = useIncidents();
  const { user } = useAuth();
  const { cameras } = useCameras();
  const getCameraLocation = (cameraId: string) => cameras.find(c => c.id === cameraId)?.location ?? cameraId;
  const [filter, setFilter] = useState<'ALL' | 'ACTIVE' | 'RESOLVED'>('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedIncident, setSelectedIncident] = useState<Incident | null>(null);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  const handleResolve = (id: string) => {
    resolveIncident(id);
    toast.success("Incident marked as resolved.");
  };

  const handleDateFilter = () => {
    const filters: { startDate?: string; endDate?: string; status?: string } = {};
    if (startDate) filters.startDate = startDate;
    if (endDate) filters.endDate = endDate;
    if (filter !== 'ALL') filters.status = filter.toLowerCase();
    fetchWithFilters(filters);
    toast.info("Filtering incidents by date range...");
  };

  const clearDateFilter = () => {
    setStartDate('');
    setEndDate('');
    fetchWithFilters({});
    toast.info("Filters cleared");
  };

  const getSeverityBadge = (severity: IncidentSeverity) => {
    const colors = {
      [IncidentSeverity.LOW]: 'bg-slate-500/10 text-slate-400 border-slate-500/20',
      [IncidentSeverity.MEDIUM]: 'bg-yellow-500/10 text-yellow-400 border-yellow-500/20 shadow-[0_0_10px_rgba(234,179,8,0.1)]',
      [IncidentSeverity.HIGH]: 'bg-orange-500/10 text-orange-400 border-orange-500/20 shadow-[0_0_10px_rgba(249,115,22,0.1)]',
      [IncidentSeverity.CRITICAL]: 'bg-red-500/10 text-red-400 border-red-500/20 shadow-[0_0_10px_rgba(239,68,68,0.2)]',
    };
    return (
      <span className={`px-2.5 py-1 rounded-md text-[10px] font-bold uppercase border tracking-wider ${colors[severity]} backdrop-blur-sm`}>
        {severity}
      </span>
    );
  };

  const filteredIncidents = incidents.filter(i => {
    if (filter === 'ACTIVE' && i.resolved) return false;
    if (filter === 'RESOLVED' && !i.resolved) return false;
    if (searchQuery) {
      const q = searchQuery.toLowerCase();
      const location = getCameraLocation(i.cameraId).toLowerCase();
      return i.type.toLowerCase().includes(q) || location.includes(q) || i.id.includes(q);
    }
    return true;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row justify-end items-center gap-4">
        <div className="flex items-center gap-4 flex-wrap">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by type, location, ID..."
              className="bg-white/5 border border-white/10 rounded-xl pl-10 pr-4 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-yellow-400/50"
            />
          </div>
          <div className="flex bg-white/5 p-1 rounded-xl border border-white/10 backdrop-blur-md">
            {(['ALL', 'ACTIVE', 'RESOLVED'] as const).map((f) => (
              <button
                key={f}
                onClick={() => setFilter(f)}
                className={`px-4 py-1.5 text-xs font-bold rounded-lg transition-all ${filter === f ? 'bg-yellow-400 text-black shadow-lg shadow-yellow-400/30' : 'text-slate-400 hover:text-white hover:bg-white/5'
                  }`}
              >
                {f.charAt(0) + f.slice(1).toLowerCase()}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Date Range Filter */}
      <div className="flex flex-wrap items-center gap-3 p-4 glass-panel rounded-xl">
        <Calendar className="w-5 h-5 text-yellow-400" />
        <span className="text-sm text-slate-300 font-medium">Date Range:</span>
        <input
          type="date"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          className="bg-white/5 border border-white/10 rounded-lg px-3 py-1.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-yellow-400/50"
        />
        <span className="text-slate-500">to</span>
        <input
          type="date"
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
          className="bg-white/5 border border-white/10 rounded-lg px-3 py-1.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-yellow-400/50"
        />
        <button
          onClick={handleDateFilter}
          disabled={isLoading}
          className="px-4 py-1.5 bg-yellow-400 text-black text-xs font-bold rounded-lg hover:bg-yellow-300 transition-all shadow-lg shadow-yellow-400/30 disabled:opacity-50"
        >
          {isLoading ? 'Loading...' : 'Apply Filter'}
        </button>
        {(startDate || endDate) && (
          <button
            onClick={clearDateFilter}
            className="px-3 py-1.5 text-slate-400 hover:text-white text-xs font-medium transition-all"
          >
            Clear
          </button>
        )}
      </div>

      <div className="glass-panel rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-white/5 bg-white/5 text-xs text-slate-400 uppercase tracking-wider">
                <th className="px-6 py-5 font-bold">Severity</th>
                <th className="px-6 py-5 font-bold">Type / ID</th>
                <th className="px-6 py-5 font-bold">Location</th>
                <th className="px-6 py-5 font-bold">Time</th>
                <th className="px-6 py-5 font-bold">Status</th>
                <th className="px-6 py-5 font-bold text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {filteredIncidents.map((incident) => (
                <tr
                  key={incident.id}
                  className="hover:bg-white/5 transition-colors group cursor-pointer"
                  onClick={() => setSelectedIncident(incident)}
                >
                  <td className="px-6 py-4 whitespace-nowrap">
                    {getSeverityBadge(incident.severity)}
                  </td>
                  <td className="px-6 py-4">
                    <div className="flex items-center">
                      <div>
                        <p className="text-sm font-bold text-slate-100">{incident.type}</p>
                        <p className="text-[10px] text-slate-500 font-mono">ID: {incident.id}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-6 py-4">
                    <div className="flex items-center text-sm text-slate-300">
                      <MapPin className="w-4 h-4 mr-2 text-slate-500" />
                      {getCameraLocation(incident.cameraId)}
                    </div>
                  </td>
                  <td className="px-6 py-4">
                    <div className="flex items-center text-sm text-slate-400">
                      <Clock className="w-4 h-4 mr-2 text-slate-600" />
                      {new Date(incident.timestamp).toLocaleTimeString()}
                    </div>
                  </td>
                  <td className="px-6 py-4">
                    {incident.resolved ? (
                      <span className="flex items-center text-xs font-bold text-green-400 bg-green-500/10 px-2 py-1 rounded-full w-fit border border-green-500/10">
                        <CheckCircle className="w-3.5 h-3.5 mr-1.5" /> Resolved
                      </span>
                    ) : (
                      <span className="flex items-center text-xs font-bold text-red-400 bg-red-500/10 px-2 py-1 rounded-full w-fit border border-red-500/10 animate-pulse">
                        <AlertTriangle className="w-3.5 h-3.5 mr-1.5" /> Active
                      </span>
                    )}
                  </td>
                  <td className="px-6 py-4 text-right">
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedIncident(incident);
                      }}
                      className="text-yellow-400 hover:text-black p-2 hover:bg-yellow-400 rounded-lg transition-all shadow-none hover:shadow-lg hover:shadow-yellow-400/30"
                    >
                      <ExternalLink className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))}

              {filteredIncidents.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-6 py-16 text-center text-slate-500">
                    <div className="flex flex-col items-center">
                      <div className="w-16 h-16 bg-white/5 rounded-full flex items-center justify-center mb-4">
                        <Filter className="w-8 h-8 opacity-40" />
                      </div>
                      <p>No incidents found matching current filter.</p>
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {selectedIncident && (
        <IncidentModal
          incident={selectedIncident}
          userRole={user?.role}
          onClose={() => setSelectedIncident(null)}
          onResolve={handleResolve}
        />
      )}
    </div>
  );
};
