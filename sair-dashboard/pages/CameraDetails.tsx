
import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Activity, Layers, Cpu, CpuIcon, Shield, ShieldAlert, ShieldCheck } from 'lucide-react';
import { AreaChart, Area, Tooltip, ResponsiveContainer, XAxis } from 'recharts';
import { CameraStatus } from '../types';
import { useCameras } from '../context/CameraContext';
import { useIncidents } from '../context/IncidentContext';
import { getHourlyTraffic, TrafficData, getCameraSnapshotUrl, setCameraProcessing, getLaneStatuses, updateLaneStatus, LaneStatus } from '../services/api';
import { LaneCalibrationModal } from '../components/LaneCalibrationModal';
import { useAuth } from '../context/AuthContext';
import { toast } from 'react-toastify';

export const CameraDetails: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { cameras, setCameras, updateCamera } = useCameras();
  const { getIncidentsByCamera } = useIncidents();
  const { user } = useAuth();

  const camera = cameras.find(c => c.id === id);
  const [activeTab, setActiveTab] = useState<'OVERVIEW' | 'HISTORY'>('OVERVIEW');
  const [trafficData, setTrafficData] = useState<TrafficData[]>([]);
  const [laneStatuses, setLaneStatuses] = useState<LaneStatus[]>([]);
  const [showLaneModal, setShowLaneModal] = useState(false);
  const [processingLoading, setProcessingLoading] = useState(false);
  const [lanesLoading, setLanesLoading] = useState(true);

  const isAdmin = (user as any)?.role === 'admin' || (user as any)?.user_metadata?.role === 'admin';

  const handleToggleProcessing = async () => {
    if (!camera) return;
    const newState = !camera.processing_enabled;
    setProcessingLoading(true);
    try {
      await setCameraProcessing(camera.id, newState);
      // Update local state directly so button flips immediately
      setCameras(prev => prev.map(c => c.id === camera.id ? { ...c, processing_enabled: newState } : c));
      toast.success(`Processing ${newState ? 'started' : 'stopped'} for ${camera.name}`);
    } catch {
      toast.error('Failed to update processing state');
    } finally {
      setProcessingLoading(false);
    }
  };

  const handleUpdateLane = async (lane: number, status: string) => {
    if (!camera) return;
    try {
      await updateLaneStatus(camera.id, lane, status);
      setLaneStatuses(prev => prev.map(l => l.lane === lane ? { ...l, status: status as any } : l));
      toast.success(`Lane ${lane + 1} set to ${status}`);
    } catch (err) {
      toast.error('Failed to update lane status');
    }
  };

  useEffect(() => {
    if (camera) {
      setLanesLoading(true);
      getLaneStatuses(camera.id)
        .then(data => setLaneStatuses(data))
        .catch(err => console.error('Failed to fetch lane statuses:', err))
        .finally(() => setLanesLoading(false));
      getHourlyTraffic(camera.id)
        .then(data => setTrafficData(data))
        .catch(err => console.error('Failed to fetch traffic data:', err));
    }
  }, [camera]);

  if (!camera) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-slate-500">
        <h2 className="text-xl font-bold text-white mb-2">Camera Not Found</h2>
        <button onClick={() => navigate('/surveillance')} className="text-yellow-400 hover:underline">Return to Surveillance</button>
      </div>
    );
  }

  // Filter incidents for this camera using Context
  const cameraIncidents = getIncidentsByCamera(camera.id);

  // Fallback traffic data for chart
  const chartData = trafficData.length > 0 ? trafficData : [
    { time: '—', vehicles: 0, avgSpeed: 0 }
  ];

  return (
    <>
    <div className="space-y-6 animate-in fade-in duration-500">
      {/* Header / Nav */}
      <div className="flex items-center space-x-4">
        <button
          onClick={() => navigate(-1)}
          className="p-2 rounded-full bg-white/5 hover:bg-white/10 text-slate-400 hover:text-white transition-colors border border-white/5"
        >
          <ArrowLeft className="w-5 h-5" />
        </button>
        <div>
          <h1 className="text-2xl font-bold text-white tracking-wide">{camera.name}</h1>
          <div className="flex items-center space-x-2 text-xs font-mono mt-1">
            <span className="text-slate-400 uppercase tracking-widest">{camera.location}</span>
            <span className="text-slate-600">•</span>
            <span className={`px-2 py-0.5 rounded ${camera.status === CameraStatus.ONLINE ? 'bg-green-500/10 text-green-400 border border-green-500/20' : 'bg-red-500/10 text-red-400'}`}>
              {camera.status}
            </span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        {/* Main Feed Section */}
        <div className="lg:col-span-2 space-y-6">
          {/* Live Feed Container */}
          <div className="glass-card rounded-3xl overflow-hidden relative aspect-video border border-white/10 shadow-2xl group">
            <div className="absolute inset-0 bg-black/50 flex items-center justify-center z-0">
              <Activity className="w-10 h-10 text-slate-700 animate-pulse" />
            </div>
            <img
              src={
                camera.status === CameraStatus.ONLINE
                  ? (camera.feedUrl.startsWith('rtsp://')
                    ? `/api/cameras/${camera.id}/stream`
                    : camera.feedUrl)
                  : ''
              }
              alt="Live Feed"
              className="relative z-10 w-full h-full object-cover opacity-90 group-hover:opacity-100 transition-opacity"
            />

            {/* Feed Overlay */}
            <div className="absolute top-4 left-4 z-20 flex items-center space-x-2">
              <div className="px-2 py-1 bg-red-600 text-white text-[10px] font-bold rounded animate-pulse">LIVE</div>
              <div className="px-2 py-1 bg-black/60 backdrop-blur border border-white/10 text-white text-[10px] font-mono rounded">REC • 1080p</div>
            </div>
            <div className="absolute bottom-4 right-4 z-20 text-[10px] text-slate-300 font-mono bg-black/60 px-2 py-1 rounded backdrop-blur border border-white/10">
              {new Date().toLocaleTimeString()}
            </div>
          </div>

          {/* Traffic Graph */}
          <div className="glass-panel rounded-2xl p-6 h-64 w-full">
            <h3 className="text-sm font-bold text-white mb-4 uppercase tracking-widest flex items-center">
              <span className="w-1.5 h-4 bg-yellow-400 rounded-full mr-2"></span>
              Traffic Density (24h)
            </h3>
            <div className="w-full h-full pb-6">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <defs>
                    <linearGradient id="goldGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#facc15" stopOpacity={0.2} />
                      <stop offset="95%" stopColor="#facc15" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <XAxis
                    dataKey="time"
                    stroke="#64748b"
                    fontSize={10}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(time) => {
                      try {
                        return new Date(time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
                      } catch (e) {
                        return time;
                      }
                    }}
                  />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#111', border: '1px solid #333', borderRadius: '8px', color: '#fff' }}
                    itemStyle={{ color: '#facc15' }}
                    labelFormatter={(label) => {
                      try {
                        return new Date(label).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
                      } catch (e) {
                        return label;
                      }
                    }}
                  />
                  <Area type="monotone" dataKey="vehicles" stroke="#facc15" strokeWidth={2} fill="url(#goldGradient)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* Sidebar Info / History */}
        <div className="glass-panel rounded-3xl p-6 flex flex-col" style={{ minHeight: '500px' }}>
          <div className="flex space-x-2 mb-6 p-1 bg-white/5 rounded-xl border border-white/5">
            <button
              onClick={() => setActiveTab('OVERVIEW')}
              className={`flex-1 py-2 text-xs font-bold uppercase tracking-wider rounded-lg transition-all ${activeTab === 'OVERVIEW' ? 'bg-yellow-400 text-black shadow-lg' : 'text-slate-400 hover:text-white'}`}
            >
              Overview
            </button>
            <button
              onClick={() => setActiveTab('HISTORY')}
              className={`flex-1 py-2 text-xs font-bold uppercase tracking-wider rounded-lg transition-all ${activeTab === 'HISTORY' ? 'bg-yellow-400 text-black shadow-lg' : 'text-slate-400 hover:text-white'}`}
            >
              Incident Log
            </button>
          </div>

          <div className="flex-1 overflow-y-auto pr-2 custom-scrollbar">
            {activeTab === 'OVERVIEW' ? (
              <div className="space-y-6">
                <div className="space-y-4">
                  <h4 className="text-xs font-bold text-slate-500 uppercase">Camera Info</h4>
                  <div className="p-4 bg-white/5 rounded-xl border border-white/5 space-y-3">
                    <div className="flex justify-between text-sm">
                      <span className="text-slate-400">Camera ID</span>
                      <span className="text-white font-mono">{camera.id}</span>
                    </div>
                    <div className="flex justify-between text-sm">
                      <span className="text-slate-400">Location</span>
                      <span className="text-white font-mono">{camera.location}</span>
                    </div>
                    <div className="flex justify-between text-sm">
                      <span className="text-slate-400">Coordinates</span>
                      <span className="text-white font-mono text-xs">{camera.coordinates.lat.toFixed(4)}, {camera.coordinates.lng.toFixed(4)}</span>
                    </div>
                    <div className="flex justify-between text-sm">
                      <span className="text-slate-400">Status</span>
                      <span className={`font-mono ${camera.status === CameraStatus.ONLINE ? 'text-green-400' : 'text-red-400'}`}>{camera.status}</span>
                    </div>
                  </div>
                </div>

                <div className="space-y-4">
                  <h4 className="text-xs font-bold text-slate-500 uppercase">Stream Info</h4>
                  <div className="flex items-center p-3 bg-white/5 rounded-xl border border-white/5">
                    <Activity className="w-5 h-5 text-yellow-400 mr-3" />
                    <div className="min-w-0">
                      <p className="text-sm font-bold text-white">Stream URL</p>
                      <p className="text-xs text-slate-400 truncate">{camera.feedUrl || 'Not configured'}</p>
                    </div>
                  </div>
                </div>

                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <h4 className="text-xs font-bold text-slate-500 uppercase">Lane Status Center</h4>
                    <Shield className="w-3 h-3 text-slate-600" />
                  </div>
                  <div className="space-y-2">
                    {lanesLoading ? (
                      <div className="animate-pulse flex space-x-2">
                        {[1, 2, 3].map(i => <div key={i} className="h-10 flex-1 bg-white/5 rounded-lg" />)}
                      </div>
                    ) : laneStatuses.length > 0 ? (
                      <div className="grid grid-cols-1 gap-2">
                        {laneStatuses.map((lane) => (
                          <div key={lane.id} className={`flex items-center justify-between p-3 rounded-xl border transition-all ${
                            lane.status === 'blocked' ? 'bg-red-500/10 border-red-500/20' : 'bg-green-500/10 border-green-500/20'
                          }`}>
                            <div className="flex items-center gap-2">
                              {lane.status === 'blocked' ? (
                                <ShieldAlert className="w-4 h-4 text-red-500" />
                              ) : (
                                <ShieldCheck className="w-4 h-4 text-green-500" />
                              )}
                              <div>
                                <p className="text-xs font-bold text-white uppercase">Lane {lane.lane + 1}</p>
                                <p className={`text-[10px] ${lane.status === 'blocked' ? 'text-red-400' : 'text-green-400'}`}>
                                  {lane.status === 'blocked' ? `BLOCKED since ${new Date(lane.blocked_since!).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}` : 'CLEAR / NORMAL'}
                                </p>
                              </div>
                            </div>
                            {isAdmin && (
                              <button
                                onClick={() => handleUpdateLane(lane.lane, lane.status === 'blocked' ? 'normal' : 'blocked')}
                                className="px-2 py-1 bg-white/5 hover:bg-white/10 rounded-md text-[10px] font-bold text-slate-400 hover:text-white transition-all border border-white/10"
                              >
                                TOGGLE
                              </button>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="p-4 bg-white/5 rounded-xl border border-dashed border-white/10 text-center">
                        <p className="text-[10px] text-slate-500 italic">No real-time lane tracking data</p>
                      </div>
                    )}
                  </div>
                </div>

                <div className="space-y-4">
                  <h4 className="text-xs font-bold text-slate-500 uppercase">Lane Configuration</h4>
                  <button
                    onClick={() => setShowLaneModal(true)}
                    className="w-full flex items-center justify-center gap-2 px-4 py-3 bg-yellow-400/10 hover:bg-yellow-400/20 border border-yellow-400/30 hover:border-yellow-400/60 text-yellow-400 font-bold text-sm rounded-xl transition-all"
                  >
                    <Layers className="w-4 h-4" />
                    Configure Lanes
                  </button>
                </div>

                {isAdmin && (
                  <div className="space-y-4">
                    <h4 className="text-xs font-bold text-slate-500 uppercase">Detection Processing</h4>
                    <button
                      onClick={handleToggleProcessing}
                      disabled={processingLoading}
                      className={`w-full flex items-center justify-center gap-2 px-4 py-3 font-bold text-sm rounded-xl transition-all disabled:opacity-50 disabled:cursor-not-allowed border ${
                        camera.processing_enabled
                          ? 'bg-red-500/10 hover:bg-red-500/20 border-red-500/30 hover:border-red-500/60 text-red-400'
                          : 'bg-green-500/10 hover:bg-green-500/20 border-green-500/30 hover:border-green-500/60 text-green-400'
                      }`}
                    >
                      <Cpu className="w-4 h-4" />
                      {processingLoading ? 'Updating...' : camera.processing_enabled ? 'Stop Processing' : 'Start Processing'}
                    </button>
                    <p className="text-[10px] text-slate-500 text-center">
                      {camera.processing_enabled ? 'AI detection is running for this camera' : 'AI detection is off for this camera'}
                    </p>
                  </div>
                )}
              </div>
            ) : (
              <div className="space-y-4">
                {cameraIncidents.length === 0 ? (
                  <div className="text-center py-10 text-slate-500">
                    <p>No incidents recorded for this camera.</p>
                  </div>
                ) : (
                  cameraIncidents.map(inc => (
                    <div key={inc.id} className="p-4 bg-white/5 hover:bg-white/10 rounded-xl border border-white/5 transition-colors cursor-pointer group">
                      <div className="flex justify-between items-start mb-2">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${inc.severity === 'CRITICAL' ? 'bg-red-500/20 text-red-400' : 'bg-yellow-500/20 text-yellow-400'}`}>
                          {inc.severity}
                        </span>
                        <span className="text-[10px] text-slate-500 font-mono">{new Date(inc.timestamp).toLocaleDateString()}</span>
                      </div>
                      <h5 className="text-sm font-bold text-white mb-1 group-hover:text-yellow-400 transition-colors">{inc.type}</h5>
                      <p className="text-xs text-slate-400 line-clamp-2">{inc.description}</p>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
    {showLaneModal && (
      <LaneCalibrationModal
        cameraId={camera.id}
        snapshotUrl={getCameraSnapshotUrl(camera.id)}
        onClose={() => setShowLaneModal(false)}
      />
    )}
    </>
  );
};
