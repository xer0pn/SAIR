
import React, { useState, useEffect } from 'react';
import { Activity, AlertTriangle, Car, Video, CheckCircle, MoreHorizontal, ArrowRight, PlusCircle, Loader2 } from 'lucide-react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { StatCard } from '../components/StatCard';
import { EmergencyPanel } from '../components/EmergencyPanel';
import { SignalControlPanel } from '../components/SignalControlPanel';
import { useNavigate } from 'react-router-dom';
import { useCameras } from '../context/CameraContext';
import { useIncidents } from '../context/IncidentContext';
import { useSignals } from '../context/SignalContext';
import { getHourlyTraffic, getAnalytics, TrafficData, createTestIncident } from '../services/api';
import { TrafficCone } from 'lucide-react';
import { EmergencyDispatch } from '../types';
import { toast } from 'react-toastify';

export const Dashboard: React.FC = () => {
  const navigate = useNavigate();
  const { cameras } = useCameras();
  const { incidents, activeIncidentsCount, emergencyDispatches, addEmergencyDispatch, refreshIncidents } = useIncidents();
  const { signals } = useSignals();

  const [trafficData, setTrafficData] = useState<TrafficData[]>([]);
  const [vehicleCount, setVehicleCount] = useState<number | string>('—');
  const [systemHealth, setSystemHealth] = useState<string>('—');
  const [isCreatingIncident, setIsCreatingIncident] = useState(false);

  const onlineCameras = cameras.filter(c => c.status === 'Online').length;
  const operationalSignals = signals.length; // Assume all listed are operational for now, or filter by status if needed
  // Get recent 5 incidents
  const recentIncidents = [...incidents].sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()).slice(0, 5);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [traffic, analytics] = await Promise.all([
          getHourlyTraffic(),
          getAnalytics()
        ]);

        setTrafficData(traffic);

        // Calculate total vehicles from traffic data
        const totalVehicles = traffic.reduce((sum, t) => sum + (t.vehicles || 0), 0);
        setVehicleCount(totalVehicles > 0 ? totalVehicles.toLocaleString() : '—');

        // Calculate system health based on online cameras
        if (analytics.totalCameras > 0) {
          const health = Math.round((analytics.onlineCameras / analytics.totalCameras) * 100);
          setSystemHealth(`${health}%`);
        }
      } catch (error) {
        console.error('Failed to fetch dashboard data:', error);
      }
    };

    fetchData();
    // Refresh every 30 seconds
    const interval = setInterval(fetchData, 30000);
    return () => clearInterval(interval);
  }, []);

  const handleCreateTestIncident = async () => {
    setIsCreatingIncident(true);
    try {
      const result = await createTestIncident();
      toast.success(`Test incident created! ID: ${result.incident_id}`);
      refreshIncidents();
    } catch (error) {
      toast.error('Failed to create test incident');
      console.error(error);
    } finally {
      setIsCreatingIncident(false);
    }
  };

  // Fallback traffic data for chart when no real data
  const chartData = trafficData.length > 0 ? trafficData : [
    { time: '—', vehicles: 0, avgSpeed: 0 }
  ];

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-6">
        <StatCard
          label="Active Incidents"
          value={activeIncidentsCount}
          icon={AlertTriangle}
          color="text-red-500"
        />
        <StatCard
          label="Active Cameras"
          value={`${onlineCameras}/${cameras.length}`}
          icon={Video}
          color="text-yellow-400"
        />
        <StatCard
          label="Vehicles Detected"
          value={vehicleCount}
          icon={Car}
          color="text-slate-200"
        />
        <StatCard
          label="Signals Operational"
          value={operationalSignals}
          icon={TrafficCone}
          color="text-yellow-500"
        />
        <StatCard
          label="System Health"
          value={systemHealth}
          icon={Activity}
          color="text-green-500"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 h-[500px]">
        {/* Traffic Chart */}
        <div className="glass-panel lg:col-span-2 rounded-3xl p-8 flex flex-col relative overflow-hidden group">
          {/* Subtle background gradient */}
          <div className="absolute inset-0 bg-gradient-to-tr from-transparent via-white/1 to-white/2 pointer-events-none"></div>

          <div className="flex justify-between items-center mb-8 relative z-10">
            <div>
              <h3 className="text-xl font-bold text-white tracking-tight">Traffic Volume</h3>
              <p className="text-xs text-slate-500 mt-1 uppercase tracking-wider">Vehicles per hour • Live</p>
            </div>
            <button className="p-2 bg-white/5 rounded-lg border border-white/10 hover:bg-white/10 transition-colors">
              <MoreHorizontal className="w-5 h-5 text-slate-400" />
            </button>
          </div>

          <div className="flex-1 w-full min-h-0 relative z-10">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
                <defs>
                  <linearGradient id="colorVehicles" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#facc15" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#facc15" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.03)" vertical={false} />
                <XAxis
                  dataKey="time"
                  stroke="#64748b"
                  fontSize={11}
                  tickLine={false}
                  axisLine={false}
                  dy={10}
                  tickFormatter={(time) => {
                    try {
                      return new Date(time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
                    } catch (e) {
                      return time;
                    }
                  }}
                />
                <YAxis stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} dx={-10} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f1115',
                    border: '1px solid rgba(255,255,255,0.1)',
                    color: '#f8fafc',
                    borderRadius: '12px',
                    boxShadow: '0 10px 40px rgba(0,0,0,0.5)'
                  }}
                  itemStyle={{ color: '#facc15', fontWeight: 'bold' }}
                  cursor={{ stroke: 'rgba(250, 204, 21, 0.3)', strokeWidth: 1, strokeDasharray: '5 5' }}
                  labelFormatter={(label) => {
                    try {
                      return new Date(label).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
                    } catch (e) {
                      return label;
                    }
                  }}
                />
                <Area type="monotone" dataKey="vehicles" stroke="#facc15" strokeWidth={3} fillOpacity={1} fill="url(#colorVehicles)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Recent Incidents (Mini) */}
        <div className="glass-panel rounded-3xl p-8 flex flex-col relative overflow-hidden">
          <div className="flex items-center justify-between mb-8 relative z-10">
            <div>
              <h3 className="text-xl font-bold text-white tracking-tight">Incidents</h3>
              <p className="text-xs text-slate-500 mt-1 uppercase tracking-wider">Real-time feed</p>
            </div>
            <div className="flex items-center gap-3">
              <button
                onClick={handleCreateTestIncident}
                disabled={isCreatingIncident}
                className="flex items-center gap-1.5 text-xs text-green-400 font-bold uppercase tracking-wider hover:text-green-300 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {isCreatingIncident ? (
                  <Loader2 className="w-3 h-3 animate-spin" />
                ) : (
                  <PlusCircle className="w-3 h-3" />
                )}
                Test
              </button>
              <button
                onClick={() => navigate('/incidents')}
                className="text-xs text-yellow-400 font-bold uppercase tracking-wider hover:text-yellow-300 transition-colors flex items-center group/btn"
              >
                View All
                <ArrowRight className="w-3 h-3 ml-1 group-hover/btn:translate-x-1 transition-transform" />
              </button>
            </div>
          </div>

          <div className="space-y-4 flex-1 overflow-y-auto pr-2 custom-scrollbar relative z-10">
            {recentIncidents.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-full text-slate-500">
                <AlertTriangle className="w-12 h-12 opacity-20 mb-4" />
                <p className="text-sm">No incidents detected</p>
              </div>
            ) : (
              recentIncidents.map((incident) => (
                <div
                  key={incident.id}
                  className="group p-4 bg-white/5 hover:bg-white/10 rounded-2xl border border-white/5 transition-all duration-300 cursor-pointer relative overflow-hidden"
                  onClick={() => navigate('/incidents')}
                >
                  <div className="flex items-start">
                    <div className={`mt-1.5 w-2 h-2 rounded-full mr-4 shrink-0 ${incident.resolved ? 'bg-green-500' : 'bg-red-500 animate-pulse shadow-[0_0_8px_#ef4444]'}`}></div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between w-full mb-1">
                        <p className="text-sm font-bold text-slate-100 truncate group-hover:text-yellow-400 transition-colors">{incident.type}</p>
                        <span className="text-[10px] text-slate-500 font-mono">{new Date(incident.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                      </div>
                      <p className="text-xs text-slate-400 line-clamp-2 leading-relaxed mb-3">{incident.description}</p>
                      <div className="flex items-center justify-between">
                        <span className="text-[10px] bg-black/40 px-2 py-1 rounded text-slate-400 border border-white/5">{incident.cameraLocation}</span>
                        {incident.resolved ? (
                          <CheckCircle className="w-4 h-4 text-green-500/50" />
                        ) : (
                          <span className="text-[10px] font-bold text-black bg-yellow-400 px-3 py-1 rounded-full">ACTION REQ.</span>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="lg:col-span-1">
          <EmergencyPanel 
            dispatches={emergencyDispatches}
            onNewDispatch={(dispatch: EmergencyDispatch) => addEmergencyDispatch(dispatch)}
          />
        </div>
        <div className="lg:col-span-1">
          <SignalControlPanel />
        </div>
      </div>
    </div>
  );
};
