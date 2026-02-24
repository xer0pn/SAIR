
import React, { useState } from 'react';
import { Bell, AlertTriangle, AlertCircle, CheckCircle, Clock, RefreshCw, Filter, X, Check, Trash2, Monitor, Wifi, WifiOff, Cpu, Database, Zap } from 'lucide-react';
import { useAlerts } from '../context/AlertContext';
import { SystemAlert } from '../types';
import { createTestMalfunctionAlert } from '../services/api';
import { toast } from 'react-toastify';

const getRelativeTime = (timestamp: string): string => {
  const now = new Date().getTime();
  const then = new Date(timestamp).getTime();
  const diffMs = now - then;
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return 'Just now';
  if (diffMins < 60) return `${diffMins}m ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  return `${diffDays}d ago`;
};

const getAlertTypeIcon = (type: string) => {
  switch (type) {
    case 'camera_offline':
    case 'camera_stream_error':
      return <WifiOff className="w-5 h-5" />;
    case 'signal_failure':
      return <Zap className="w-5 h-5" />;
    case 'ai_detection_error':
      return <Cpu className="w-5 h-5" />;
    case 'database_error':
      return <Database className="w-5 h-5" />;
    case 'server_warning':
      return <Monitor className="w-5 h-5" />;
    default:
      return <AlertCircle className="w-5 h-5" />;
  }
};

const getAlertTypeLabel = (type: string): string => {
  switch (type) {
    case 'camera_offline':
      return 'Camera Offline';
    case 'camera_stream_error':
      return 'Stream Error';
    case 'signal_failure':
      return 'Signal Failure';
    case 'ai_detection_error':
      return 'AI Detection Error';
    case 'database_error':
      return 'Database Error';
    case 'server_warning':
      return 'Server Warning';
    default:
      return type.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
  }
};

export const SystemAlerts: React.FC = () => {
  const { alerts, summary, isLoading, refreshAlerts, acknowledgeAlert, resolveAlert, deleteAlert } = useAlerts();
  const [filter, setFilter] = useState<'ALL' | 'active' | 'acknowledged' | 'resolved'>('ALL');
  const [severityFilter, setSeverityFilter] = useState<'ALL' | 'critical' | 'warning' | 'info'>('ALL');
  const [isTestingMalfunction, setIsTestingMalfunction] = useState(false);

  const handleTestMalfunction = async () => {
    try {
      setIsTestingMalfunction(true);
      await createTestMalfunctionAlert();
      toast.success('Test malfunction alert created');
      refreshAlerts();
    } catch (error) {
      toast.error('Failed to create test malfunction alert');
    } finally {
      setIsTestingMalfunction(false);
    }
  };

  const handleAcknowledge = async (id: number) => {
    try {
      await acknowledgeAlert(id);
      toast.success('Alert acknowledged');
    } catch (error) {
      toast.error('Failed to acknowledge alert');
    }
  };

  const handleResolve = async (id: number) => {
    try {
      await resolveAlert(id);
      toast.success('Alert resolved');
    } catch (error) {
      toast.error('Failed to resolve alert');
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await deleteAlert(id);
      toast.success('Alert deleted');
    } catch (error) {
      toast.error('Failed to delete alert');
    }
  };

  const filteredAlerts = alerts.filter(a => {
    if (filter !== 'ALL' && a.status !== filter) return false;
    if (severityFilter !== 'ALL' && a.severity !== severityFilter) return false;
    return true;
  });

  const getSeverityStyles = (severity: string) => {
    switch (severity) {
      case 'critical':
        return 'bg-red-500/10 text-red-400 border-red-500/30 shadow-[0_0_15px_rgba(239,68,68,0.15)]';
      case 'warning':
        return 'bg-orange-500/10 text-orange-400 border-orange-500/30';
      case 'info':
        return 'bg-blue-500/10 text-blue-400 border-blue-500/30';
      default:
        return 'bg-slate-500/10 text-slate-400 border-slate-500/30';
    }
  };

  const getStatusStyles = (status: string) => {
    switch (status) {
      case 'active':
        return 'bg-red-500/10 text-red-400 border-red-500/20';
      case 'acknowledged':
        return 'bg-yellow-500/10 text-yellow-400 border-yellow-500/20';
      case 'resolved':
        return 'bg-green-500/10 text-green-400 border-green-500/20';
      default:
        return 'bg-slate-500/10 text-slate-400 border-slate-500/20';
    }
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      {/* Header */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">System Alerts</h1>
          <p className="text-xs text-slate-500 mt-1 uppercase tracking-wider">Centralized monitoring dashboard for system issues</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={handleTestMalfunction}
            disabled={isTestingMalfunction}
            className="flex items-center gap-2 px-4 py-2 bg-red-500/10 hover:bg-red-500/20 border border-red-500/20 rounded-xl text-red-400 hover:text-red-300 transition-all disabled:opacity-50"
          >
            <AlertTriangle className={`w-4 h-4 ${isTestingMalfunction ? 'animate-pulse' : ''}`} />
            <span className="text-sm font-medium">Test Malfunction</span>
          </button>
          <button
            onClick={() => refreshAlerts()}
            disabled={isLoading}
            className="flex items-center gap-2 px-4 py-2 bg-white/5 hover:bg-white/10 border border-white/10 rounded-xl text-slate-300 hover:text-white transition-all disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
            <span className="text-sm font-medium">Refresh</span>
          </button>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="glass-panel rounded-2xl p-5 border border-white/5">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-500 uppercase tracking-wider">Total</p>
              <p className="text-3xl font-bold text-white mt-1">{summary.total}</p>
            </div>
            <div className="w-12 h-12 rounded-xl bg-slate-500/10 flex items-center justify-center">
              <Bell className="w-6 h-6 text-slate-400" />
            </div>
          </div>
        </div>
        <div className="glass-panel rounded-2xl p-5 border border-red-500/10">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-500 uppercase tracking-wider">Critical</p>
              <p className="text-3xl font-bold text-red-400 mt-1">{summary.critical}</p>
            </div>
            <div className="w-12 h-12 rounded-xl bg-red-500/10 flex items-center justify-center">
              <AlertTriangle className="w-6 h-6 text-red-400" />
            </div>
          </div>
        </div>
        <div className="glass-panel rounded-2xl p-5 border border-orange-500/10">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-500 uppercase tracking-wider">Warnings</p>
              <p className="text-3xl font-bold text-orange-400 mt-1">{summary.warning}</p>
            </div>
            <div className="w-12 h-12 rounded-xl bg-orange-500/10 flex items-center justify-center">
              <AlertCircle className="w-6 h-6 text-orange-400" />
            </div>
          </div>
        </div>
        <div className="glass-panel rounded-2xl p-5 border border-yellow-500/10">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-500 uppercase tracking-wider">Acknowledged</p>
              <p className="text-3xl font-bold text-yellow-400 mt-1">{summary.acknowledged}</p>
            </div>
            <div className="w-12 h-12 rounded-xl bg-yellow-500/10 flex items-center justify-center">
              <CheckCircle className="w-6 h-6 text-yellow-400" />
            </div>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-4">
        <div className="flex bg-white/5 p-1 rounded-xl border border-white/10 backdrop-blur-md">
          {(['ALL', 'active', 'acknowledged', 'resolved'] as const).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-4 py-1.5 text-xs font-bold rounded-lg transition-all ${filter === f ? 'bg-yellow-400 text-black shadow-lg shadow-yellow-400/30' : 'text-slate-400 hover:text-white hover:bg-white/5'}`}
            >
              {f.charAt(0).toUpperCase() + f.slice(1)}
            </button>
          ))}
        </div>
        <div className="flex bg-white/5 p-1 rounded-xl border border-white/10 backdrop-blur-md">
          {(['ALL', 'critical', 'warning', 'info'] as const).map((s) => (
            <button
              key={s}
              onClick={() => setSeverityFilter(s)}
              className={`px-4 py-1.5 text-xs font-bold rounded-lg transition-all ${severityFilter === s ? 'bg-yellow-400 text-black shadow-lg shadow-yellow-400/30' : 'text-slate-400 hover:text-white hover:bg-white/5'}`}
            >
              {s.charAt(0).toUpperCase() + s.slice(1)}
            </button>
          ))}
        </div>
      </div>

      {/* Alerts List */}
      <div className="glass-panel rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          {filteredAlerts.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-16 text-slate-500">
              <div className="w-16 h-16 bg-green-500/10 rounded-full flex items-center justify-center mb-4">
                <CheckCircle className="w-8 h-8 text-green-400" />
              </div>
              <p className="text-sm font-medium">No system alerts</p>
              <p className="text-xs text-slate-600 mt-1">All systems operational</p>
            </div>
          ) : (
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-white/5 bg-white/5 text-xs text-slate-400 uppercase tracking-wider">
                  <th className="px-6 py-5 font-bold">Severity</th>
                  <th className="px-6 py-5 font-bold">Type / Source</th>
                  <th className="px-6 py-5 font-bold">Message</th>
                  <th className="px-6 py-5 font-bold">Time</th>
                  <th className="px-6 py-5 font-bold">Status</th>
                  <th className="px-6 py-5 font-bold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {filteredAlerts.map((alert) => (
                  <tr
                    key={alert.id}
                    className="hover:bg-white/5 transition-colors group"
                  >
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={`px-2.5 py-1 rounded-md text-[10px] font-bold uppercase border tracking-wider ${getSeverityStyles(alert.severity)}`}>
                        {alert.severity}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-3">
                        <div className={`p-2 rounded-lg ${getSeverityStyles(alert.severity)}`}>
                          {getAlertTypeIcon(alert.alert_type)}
                        </div>
                        <div>
                          <p className="text-sm font-bold text-slate-100">{getAlertTypeLabel(alert.alert_type)}</p>
                          <p className="text-[10px] text-slate-500">{alert.source_name || alert.source_id || 'System'}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <p className="text-sm text-slate-300 max-w-md">{alert.message}</p>
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex items-center text-sm text-slate-400">
                        <Clock className="w-4 h-4 mr-2 text-slate-600" />
                        {getRelativeTime(alert.timestamp)}
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <span className={`px-2.5 py-1 rounded-full text-[10px] font-bold uppercase border ${getStatusStyles(alert.status)}`}>
                        {alert.status}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-right">
                      <div className="flex items-center justify-end gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
                        {alert.status === 'active' && (
                          <button
                            onClick={() => handleAcknowledge(alert.id)}
                            className="p-2 text-yellow-400 hover:bg-yellow-400/10 rounded-lg transition-colors"
                            title="Acknowledge"
                          >
                            <Check className="w-4 h-4" />
                          </button>
                        )}
                        {alert.status !== 'resolved' && (
                          <button
                            onClick={() => handleResolve(alert.id)}
                            className="p-2 text-green-400 hover:bg-green-400/10 rounded-lg transition-colors"
                            title="Resolve"
                          >
                            <CheckCircle className="w-4 h-4" />
                          </button>
                        )}
                        <button
                          onClick={() => handleDelete(alert.id)}
                          className="p-2 text-red-400 hover:bg-red-400/10 rounded-lg transition-colors"
                          title="Delete"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
};
