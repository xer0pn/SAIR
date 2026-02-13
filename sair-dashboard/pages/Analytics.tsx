import React, { useState, useEffect } from 'react';
import { BarChart, Bar, AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts';
import { StatCard } from '../components/StatCard';
import { TrendingUp, Clock, AlertOctagon, Car } from 'lucide-react';
import { getAnalytics, getHourlyTraffic, Analytics as AnalyticsType, TrafficData } from '../services/api';
import { useIncidents } from '../context/IncidentContext';

const SEVERITY_COLORS: Record<string, string> = {
  low: '#94a3b8',
  medium: '#facc15',
  high: '#f97316',
  critical: '#ef4444',
};

const TYPE_NAMES: Record<string, string> = {
  accident: 'Accidents',
  stalled_vehicle: 'Stalled',
  traffic_jam: 'Traffic Jam',
  wrong_way: 'Wrong Way',
  pedestrian: 'Pedestrian',
  congestion: 'Congestion',
  breakdown: 'Breakdown',
};

export const Analytics: React.FC = () => {
  const { incidents } = useIncidents();
  const [analytics, setAnalytics] = useState<AnalyticsType | null>(null);
  const [trafficData, setTrafficData] = useState<TrafficData[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [analyticsData, traffic] = await Promise.all([
          getAnalytics(),
          getHourlyTraffic()
        ]);
        setAnalytics(analyticsData);
        setTrafficData(traffic);
      } catch (error) {
        console.error('Failed to fetch analytics:', error);
      } finally {
        setIsLoading(false);
      }
    };

    fetchData();
  }, []);

  // Calculate severity data from incidents
  const severityData = React.useMemo(() => {
    const counts: Record<string, number> = { low: 0, medium: 0, high: 0, critical: 0 };
    incidents.forEach(inc => {
      const sev = inc.severity.toLowerCase();
      if (counts[sev] !== undefined) counts[sev]++;
    });

    return Object.entries(counts).map(([name, value]) => ({
      name: name.charAt(0).toUpperCase() + name.slice(1),
      value,
      color: SEVERITY_COLORS[name] || '#64748b'
    }));
  }, [incidents]);

  // Calculate incident types from incidents
  const incidentTypesData = React.useMemo(() => {
    const counts: Record<string, number> = {};
    incidents.forEach(inc => {
      const type = inc.type || 'Unknown';
      counts[type] = (counts[type] || 0) + 1;
    });

    return Object.entries(counts).map(([name, count]) => ({
      name: TYPE_NAMES[name.toLowerCase().replace(/ /g, '_')] || name,
      count
    }));
  }, [incidents]);

  // Traffic chart data
  const chartTrafficData = React.useMemo(() => {
    if (trafficData.length === 0) {
      // Generate placeholder if no data
      return Array.from({ length: 8 }, (_, i) => ({
        time: `${8 + i}:00`,
        vehicles: 0
      }));
    }
    return trafficData;
  }, [trafficData]);

  return (
    <div className="space-y-6 animate-in fade-in duration-500">

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard
          label="Avg Response Time"
          value={analytics?.avgResponseTime || "—"}
          trend="Live"
          trendUp={true}
          icon={Clock}
          color="text-yellow-400"
        />
        <StatCard
          label="Total Incidents"
          value={analytics?.totalIncidents ?? incidents.length}
          trend={`${analytics?.activeIncidents ?? 0} Active`}
          trendUp={false}
          icon={AlertOctagon}
          color="text-red-400"
        />
        <StatCard
          label="Cameras Online"
          value={`${analytics?.onlineCameras ?? 0}/${analytics?.totalCameras ?? 0}`}
          trend="Live"
          trendUp={true}
          icon={Car}
          color="text-blue-400"
        />
        <StatCard
          label="AI Accuracy"
          value={analytics?.aiAccuracy ? `${analytics.aiAccuracy}%` : "—"}
          trend="Model v2"
          trendUp={true}
          icon={TrendingUp}
          color="text-green-400"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

        {/* Incident Types Chart */}
        <div className="glass-panel p-6 rounded-3xl">
          <h3 className="text-lg font-bold text-white mb-6 uppercase tracking-wider">Incidents by Type</h3>
          <div className="h-64">
            {incidentTypesData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={incidentTypesData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
                  <XAxis
                    dataKey="name"
                    stroke="#64748b"
                    fontSize={10}
                    axisLine={false}
                    tickLine={false}
                    dy={10}
                  />
                  <YAxis stroke="#64748b" fontSize={10} axisLine={false} tickLine={false} />
                  <Tooltip
                    cursor={{ fill: 'rgba(255,255,255,0.05)' }}
                    contentStyle={{ backgroundColor: '#111', border: '1px solid #333', borderRadius: '8px', color: '#fff' }}
                    itemStyle={{ color: '#fff' }}
                  />
                  <Bar dataKey="count" fill="#facc15" radius={[4, 4, 0, 0]} barSize={40} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-slate-500">
                No incident data available
              </div>
            )}
          </div>
        </div>

        {/* Severity Distribution */}
        <div className="glass-panel p-6 rounded-3xl">
          <h3 className="text-lg font-bold text-white mb-6 uppercase tracking-wider">Incident Severity</h3>
          <div className="h-64 flex items-center justify-center">
            {severityData.some(d => d.value > 0) ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={severityData}
                    cx="50%"
                    cy="50%"
                    innerRadius={60}
                    outerRadius={80}
                    paddingAngle={5}
                    dataKey="value"
                  >
                    {severityData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} stroke="rgba(0,0,0,0.2)" strokeWidth={2} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ backgroundColor: '#111', border: '1px solid #333', borderRadius: '8px', color: '#fff' }}
                    itemStyle={{ color: '#fff' }}
                  />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="text-slate-500">No incident data available</div>
            )}
          </div>
          <div className="flex justify-center gap-4 mt-2">
            {severityData.map((entry) => (
              <div key={entry.name} className="flex items-center text-xs text-slate-300">
                <div className="w-2 h-2 rounded-full mr-2" style={{ backgroundColor: entry.color }}></div>
                {entry.name} ({entry.value})
              </div>
            ))}
          </div>
        </div>

        {/* Hourly Traffic */}
        <div className="glass-panel p-6 rounded-3xl lg:col-span-2">
          <h3 className="text-lg font-bold text-white mb-6 uppercase tracking-wider">Hourly Traffic Volume</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartTrafficData}>
                <defs>
                  <linearGradient id="colorVolume" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#facc15" stopOpacity={0.2} />
                    <stop offset="95%" stopColor="#facc15" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
                <XAxis
                  dataKey="time"
                  stroke="#64748b"
                  fontSize={11}
                  axisLine={false}
                  tickLine={false}
                  dy={10}
                  tickFormatter={(time) => {
                    try {
                      return new Date(time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
                    } catch (e) {
                      return time;
                    }
                  }}
                />
                <YAxis stroke="#64748b" fontSize={11} axisLine={false} tickLine={false} />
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
                <Area type="monotone" dataKey="vehicles" stroke="#facc15" strokeWidth={3} fill="url(#colorVolume)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};