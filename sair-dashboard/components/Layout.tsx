import React, { useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { LayoutDashboard, Video, AlertTriangle, Map, Menu, Bell, User, Settings, LogOut, BarChart3, Wifi, WifiOff, ChevronRight, Ambulance, Info, Siren, MapPin, Clock, BellRing, AlertCircle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useIncidents } from '../context/IncidentContext';
import { useAlerts } from '../context/AlertContext';
import { IncidentSeverity, EmergencyDispatchStatus, SystemAlert } from '../types';
import { toast } from 'react-toastify';
import { getSeverityToastConfig, playAlertSound, showPushNotification, isNotificationEnabled, isSoundEnabled } from '../utils/notifications';
import { socketService, WebSocketMessage } from '../services/socket';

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

export const Layout: React.FC = () => {
  const location = useLocation();
  const { logout, user } = useAuth();
  const { activeIncidentsCount, isConnected, incidents, emergencyDispatches } = useIncidents();
  const { activeAlertsCount } = useAlerts();
  const navigate = useNavigate();
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const activeIncidents = incidents.filter(i => !i.resolved).slice(0, 5);
  const activeEmergencyDispatches = emergencyDispatches.filter(
    d => d.status !== EmergencyDispatchStatus.COMPLETED
  ).slice(0, 3);

  const getSeverityIcon = (severity: IncidentSeverity) => {
    switch (severity) {
      case IncidentSeverity.LOW: return <Info className="text-blue-400" />;
      case IncidentSeverity.MEDIUM: return <AlertTriangle className="text-yellow-400" />;
      case IncidentSeverity.HIGH: return <AlertTriangle className="text-orange-400" />;
      case IncidentSeverity.CRITICAL: return <Siren className="text-red-400" />;
      default: return <AlertTriangle className="text-yellow-400" />;
    }
  };

  const getSeverityTitle = (severity: IncidentSeverity) => {
    switch (severity) {
      case IncidentSeverity.LOW: return 'Minor Incident Detected';
      case IncidentSeverity.MEDIUM: return 'Incident Detected';
      case IncidentSeverity.HIGH: return 'High Priority Incident';
      case IncidentSeverity.CRITICAL: return 'CRITICAL INCIDENT';
      default: return 'Incident Detected';
    }
  };

  // Show toast for new incidents with severity-based styling
  useEffect(() => {
    const latestIncident = incidents[0];
    if (!latestIncident || latestIncident.resolved) return;

    const incidentTime = new Date(latestIncident.timestamp).getTime();
    const now = Date.now();
    if (now - incidentTime < 5000) {
      if (!isNotificationEnabled()) return;

      const severity = latestIncident.severity || IncidentSeverity.MEDIUM;
      const config = getSeverityToastConfig(severity);
      const toastFn = config.type === 'error' ? toast.error : config.type === 'info' ? toast.info : toast.warn;

      toastFn(
        <div className="flex flex-col">
          <div className="flex items-center gap-2 mb-1">
            {severity === IncidentSeverity.CRITICAL && <Siren className="w-4 h-4 text-red-400 animate-pulse" />}
            <span className={`font-bold ${config.iconColor}`}>{getSeverityTitle(severity)}</span>
          </div>
          <span className="text-sm text-slate-200">{latestIncident.type}</span>
          <span className="text-xs text-slate-400 mt-1">{latestIncident.description}</span>
          <div className="flex items-center gap-3 mt-2 text-xs text-slate-500">
            <span className="flex items-center gap-1"><MapPin className="w-3 h-3" />{latestIncident.cameraLocation}</span>
            <span className="flex items-center gap-1"><Clock className="w-3 h-3" />{getRelativeTime(latestIncident.timestamp)}</span>
          </div>
        </div>,
        {
          position: "top-right",
          autoClose: config.autoClose,
          hideProgressBar: false,
          closeOnClick: true,
          pauseOnHover: true,
          draggable: true,
          theme: "dark",
          icon: getSeverityIcon(severity),
          toastId: latestIncident.id,
        }
      );

      if (config.playSound) {
        playAlertSound(severity);
      }

      if (config.pushNotification) {
        showPushNotification(
          `${getSeverityTitle(severity)} - ${latestIncident.type}`,
          `${latestIncident.description} at ${latestIncident.cameraLocation}`,
          { tag: `incident-${latestIncident.id}`, requireInteraction: true }
        );
      }
    }
  }, [incidents]);

  // Show toast for new system alerts (malfunction notifications)
  useEffect(() => {
    const unsubscribe = socketService.onMessage((message: WebSocketMessage) => {
      if (message.type !== 'system_alert' || !message.data) return;
      if (!isNotificationEnabled()) return;

      const alert = message.data as SystemAlert;
      const severity = alert.severity;

      const severityIcon = severity === 'critical'
        ? <AlertTriangle className="w-4 h-4 text-red-400 animate-pulse" />
        : severity === 'warning'
        ? <AlertCircle className="w-4 h-4 text-orange-400" />
        : <Info className="w-4 h-4 text-blue-400" />;

      const toastFn = severity === 'critical' ? toast.error : severity === 'warning' ? toast.warn : toast.info;

      toastFn(
        <div className="flex flex-col">
          <div className="flex items-center gap-2 mb-1">
            {severityIcon}
            <span className={`font-bold ${severity === 'critical' ? 'text-red-400' : severity === 'warning' ? 'text-orange-400' : 'text-blue-400'}`}>
              System Malfunction
            </span>
          </div>
          <span className="text-sm text-slate-200">{alert.alert_type.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}</span>
          <span className="text-xs text-slate-400 mt-1">{alert.message}</span>
          {alert.source_name && (
            <span className="text-xs text-slate-500 mt-1">Source: {alert.source_name}</span>
          )}
        </div>,
        {
          position: "top-right",
          autoClose: severity === 'critical' ? 10000 : severity === 'warning' ? 7000 : 4000,
          hideProgressBar: false,
          closeOnClick: true,
          pauseOnHover: true,
          draggable: true,
          theme: "dark",
          icon: severityIcon,
          toastId: `system-alert-${alert.id}`,
        }
      );

      if ((severity === 'warning' || severity === 'critical') && isSoundEnabled()) {
        playAlertSound(severity === 'critical' ? IncidentSeverity.CRITICAL : IncidentSeverity.HIGH);
      }

      if (severity === 'critical') {
        showPushNotification(
          `SYSTEM MALFUNCTION - ${alert.alert_type.replace(/_/g, ' ').toUpperCase()}`,
          alert.message,
          { tag: `system-alert-${alert.id}`, requireInteraction: true }
        );
      }
    });

    return () => unsubscribe();
  }, []);

  // Show toast for new emergency dispatches
  useEffect(() => {
    const latestDispatch = emergencyDispatches[0];
    if (!latestDispatch) return;

    const dispatchTime = new Date(latestDispatch.timestamp).getTime();
    const now = Date.now();
    if (now - dispatchTime < 5000) {
      toast.error(
        <div className="flex flex-col">
          <div className="flex items-center gap-2 mb-1">
            <Ambulance className="w-4 h-4 text-red-400" />
            <span className="font-bold text-red-400">EMERGENCY DISPATCH</span>
          </div>
          <span className="text-sm text-slate-200">{latestDispatch.dispatchType} dispatched to {latestDispatch.cameraName}</span>
          <span className="text-xs text-slate-400 mt-1">ETA: {latestDispatch.estimatedArrivalMinutes} min • {latestDispatch.location}</span>
        </div>,
        {
          position: "top-right",
          autoClose: 8000,
          hideProgressBar: false,
          closeOnClick: true,
          pauseOnHover: true,
          draggable: true,
          theme: "dark",
          icon: <Ambulance className="text-red-400" />,
          toastId: latestDispatch.id,
        }
      );
    }
  }, [emergencyDispatches]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsNotificationsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const getSeverityColor = (severity: IncidentSeverity) => {
    const colors = {
      [IncidentSeverity.LOW]: 'bg-slate-500/20 text-slate-400 border-slate-500/30',
      [IncidentSeverity.MEDIUM]: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30',
      [IncidentSeverity.HIGH]: 'bg-orange-500/20 text-orange-400 border-orange-500/30',
      [IncidentSeverity.CRITICAL]: 'bg-red-500/20 text-red-400 border-red-500/30',
    };
    return colors[severity] || colors[IncidentSeverity.MEDIUM];
  };

  const navItems = [
    { to: '/', icon: LayoutDashboard, label: 'Dashboard' },
    { to: '/surveillance', icon: Video, label: 'Live Surveillance' },
    { to: '/incidents', icon: AlertTriangle, label: 'Incidents' },
    { to: '/alerts', icon: BellRing, label: 'System Alerts', badge: activeAlertsCount },
    { to: '/map', icon: Map, label: 'Traffic Map' },
    { to: '/analytics', icon: BarChart3, label: 'Analytics' },
    { to: '/settings', icon: Settings, label: 'Settings' },
  ];

  const getPageTitle = () => {
    const item = navItems.find(i => i.to === location.pathname);
    return item ? item.label : 'SAIR System';
  };

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="flex h-screen overflow-hidden bg-[#050505]">
      {/* Subtle background glow */}
      <div className="absolute top-[-10%] left-[-10%] w-[40%] h-[40%] bg-yellow-500/5 rounded-full blur-[150px] pointer-events-none"></div>

      {/* Sidebar */}
      <aside className="relative z-20 w-20 lg:w-64 bg-black/40 backdrop-blur-2xl border-r border-white/5 flex flex-col transition-all duration-300">
        <div className="h-24 flex items-center justify-center lg:justify-start lg:px-8 border-b border-white/5">
          <div className="flex items-center group cursor-pointer" onClick={() => navigate('/')}>
            <div className="relative">
              <img src="/logo.png" alt="SAIR Logo" className="w-10 h-10 object-contain brightness-110 group-hover:scale-110 transition-transform duration-300" />
              <div className="absolute -inset-2 bg-yellow-500/10 rounded-full blur-xl opacity-0 group-hover:opacity-100 transition-opacity"></div>
            </div>
            <div className="hidden lg:block ml-4">
              <h2 className="text-xl font-black tracking-tighter text-white group-hover:text-yellow-400 transition-colors">SAIR</h2>
              <p className="text-[10px] font-bold text-slate-500 uppercase tracking-widest leading-none">Intelligence</p>
            </div>
          </div>
        </div>

        <nav className="flex-1 py-8 px-4 space-y-3 overflow-y-auto">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `
                flex items-center px-4 py-3.5 rounded-xl transition-all duration-300 group relative overflow-hidden
                ${isActive
                  ? 'bg-white/5 text-yellow-400 border border-yellow-500/20 shadow-[0_0_15px_rgba(250,204,21,0.05)]'
                  : 'text-slate-500 hover:text-slate-200 hover:bg-white/5'
                }
              `}
            >
              {({ isActive }) => (
                <>
                  <item.icon className={`w-5 h-5 shrink-0 transition-transform duration-300 ${isActive ? 'scale-110 drop-shadow-[0_0_5px_rgba(250,204,21,0.5)]' : 'group-hover:scale-110'}`} />
                  <span className="hidden lg:block ml-3 font-medium tracking-wide text-sm">{item.label}</span>
                  {item.badge && item.badge > 0 && (
                    <span className="hidden lg:flex ml-auto min-w-5 h-5 px-1.5 bg-red-500 rounded-full items-center justify-center text-[10px] font-bold text-white animate-pulse">
                      {item.badge}
                    </span>
                  )}
                  {item.badge && item.badge > 0 && (
                    <span className="lg:hidden absolute -top-1 -right-1 min-w-5 h-5 px-1.5 bg-red-500 rounded-full flex items-center justify-center text-[10px] font-bold text-white border-2 border-[#050505] animate-pulse">
                      {item.badge}
                    </span>
                  )}
                  {isActive && <div className="absolute right-2 w-1.5 h-1.5 rounded-full bg-yellow-400 shadow-[0_0_10px_#facc15]"></div>}
                </>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="p-6 border-t border-white/5 bg-black/40">
          <div className="flex items-center justify-center lg:justify-start mb-4">
            <div className="w-10 h-10 rounded-full bg-slate-800 flex items-center justify-center border border-white/10 ring-2 ring-transparent group-hover:ring-yellow-500/50 transition-all">
              <User className="w-5 h-5 text-slate-300" />
            </div>
            <div className="hidden lg:block ml-3">
              <p className="text-sm font-bold text-white">{user?.name || 'Officer'}</p>
              <p className="text-xs text-yellow-500/80 font-medium">{user?.role || 'Admin'}</p>
            </div>
          </div>

          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center lg:justify-start px-2 lg:px-4 py-2 text-slate-500 hover:text-white hover:bg-white/5 rounded-lg transition-all"
          >
            <LogOut className="w-4 h-4 lg:mr-3" />
            <span className="hidden lg:inline text-xs font-bold uppercase tracking-wider">Log Out</span>
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="relative z-10 flex-1 flex flex-col h-screen overflow-hidden">
        {/* Header */}
        <header className="h-24 flex items-center justify-between px-8 z-20">
          <div className="flex items-center">
            <button className="lg:hidden mr-4 text-slate-400">
              <Menu className="w-6 h-6" />
            </button>
            <div>
              <h1 className="text-2xl font-bold text-white tracking-tight">{getPageTitle()}</h1>
              <div className="flex items-center gap-3 mt-1">
                <p className="text-xs text-slate-500 font-medium">
                  SYSTEM STATUS: <span className="text-green-400">OPERATIONAL</span>
                </p>
                <span className="text-slate-600">|</span>
                {isConnected ? (
                  <p className="text-xs font-medium flex items-center gap-1.5 text-green-400">
                    <Wifi className="w-3 h-3" /> LIVE
                  </p>
                ) : (
                  <p className="text-xs font-medium flex items-center gap-1.5 text-red-400">
                    <WifiOff className="w-3 h-3" /> OFFLINE
                  </p>
                )}
              </div>
            </div>
          </div>

          <div className="flex items-center space-x-5">
            <div className="relative" ref={dropdownRef}>
              <button
                onClick={() => setIsNotificationsOpen(!isNotificationsOpen)}
                className="relative p-3 bg-white/5 rounded-full hover:bg-white/10 border border-white/5 transition-all group"
                aria-expanded={isNotificationsOpen}
              >
                <Bell className={`w-5 h-5 transition-colors ${isNotificationsOpen ? 'text-yellow-400' : 'text-slate-400 group-hover:text-yellow-400'}`} />
                {activeIncidentsCount > 0 && (
                  <span className="absolute -top-1 -right-1 min-w-5 h-5 px-1.5 bg-red-500 rounded-full flex items-center justify-center text-[10px] font-bold text-white border-2 border-[#050505] animate-pulse">
                    {activeIncidentsCount}
                  </span>
                )}
              </button>

              {isNotificationsOpen && (
                <div className="notification-dropdown absolute right-0 top-full mt-2 w-80 bg-black/90 backdrop-blur-xl rounded-2xl border border-white/10 shadow-2xl z-50 overflow-hidden">
                  <div className="flex items-center justify-between px-4 py-3 border-b border-white/10">
                    <h3 className="text-sm font-bold text-white">Notifications</h3>
                    {(activeIncidentsCount > 0 || activeEmergencyDispatches.length > 0) && (
                      <span className="px-2 py-0.5 bg-red-500/20 text-red-400 text-xs font-bold rounded-full border border-red-500/30">
                        {activeIncidentsCount + activeEmergencyDispatches.length}
                      </span>
                    )}
                  </div>

                  <div className="max-h-80 overflow-y-auto">
                    {activeEmergencyDispatches.length > 0 && (
                      <div className="border-b border-white/10">
                        <div className="px-4 py-2 bg-red-500/5">
                          <span className="text-[10px] font-bold text-red-400 uppercase tracking-wider">Emergency Dispatches</span>
                        </div>
                        {activeEmergencyDispatches.map((dispatch) => (
                          <button
                            key={dispatch.id}
                            onClick={() => {
                              navigate('/');
                              setIsNotificationsOpen(false);
                            }}
                            className="w-full px-4 py-3 flex items-start gap-3 hover:bg-white/5 transition-colors text-left border-b border-white/5 last:border-0"
                          >
                            <div className="mt-0.5 w-2 h-2 rounded-full bg-red-500 animate-pulse" />
                            <div className="flex-1 min-w-0">
                              <div className="flex items-center gap-2 mb-1">
                                <Ambulance className="w-3 h-3 text-red-400" />
                                <span className="text-xs font-bold text-red-400 truncate">{dispatch.dispatchType} Dispatched</span>
                              </div>
                              <div className="flex items-center gap-2 text-[11px] text-slate-500">
                                <span>{dispatch.cameraName}</span>
                                <span>•</span>
                                <span>ETA: {dispatch.estimatedArrivalMinutes}m</span>
                              </div>
                            </div>
                          </button>
                        ))}
                      </div>
                    )}

                    {activeIncidents.length > 0 && (
                      <div>
                        <div className="px-4 py-2 bg-yellow-500/5">
                          <span className="text-[10px] font-bold text-yellow-400 uppercase tracking-wider">Active Incidents</span>
                        </div>
                        {activeIncidents.map((incident) => (
                          <button
                            key={incident.id}
                            onClick={() => {
                              navigate('/incidents');
                              setIsNotificationsOpen(false);
                            }}
                            className="w-full px-4 py-3 flex items-start gap-3 hover:bg-white/5 transition-colors text-left border-b border-white/5 last:border-0"
                          >
                            <div className={`mt-0.5 w-2 h-2 rounded-full ${incident.severity === IncidentSeverity.CRITICAL ? 'bg-red-500' : incident.severity === IncidentSeverity.HIGH ? 'bg-orange-500' : 'bg-yellow-500'}`} />
                            <div className="flex-1 min-w-0">
                              <div className="flex items-center gap-2 mb-1">
                                <span className={`px-1.5 py-0.5 text-[9px] font-bold uppercase rounded border ${getSeverityColor(incident.severity)}`}>
                                  {incident.severity}
                                </span>
                                <span className="text-xs font-medium text-white truncate">{incident.type}</span>
                              </div>
                              <div className="flex items-center gap-2 text-[11px] text-slate-500">
                                <span>{incident.cameraLocation}</span>
                                <span>•</span>
                                <span>{getRelativeTime(incident.timestamp)}</span>
                              </div>
                            </div>
                          </button>
                        ))}
                      </div>
                    )}

                    {activeIncidents.length === 0 && activeEmergencyDispatches.length === 0 && (
                      <div className="px-4 py-8 text-center">
                        <div className="w-12 h-12 bg-green-500/10 rounded-full flex items-center justify-center mx-auto mb-3">
                          <AlertTriangle className="w-6 h-6 text-green-400" />
                        </div>
                        <p className="text-sm text-slate-400">No active incidents</p>
                        <p className="text-xs text-slate-600 mt-1">All systems normal</p>
                      </div>
                    )}
                  </div>

                  {activeIncidents.length > 0 && (
                    <button
                      onClick={() => {
                        navigate('/incidents');
                        setIsNotificationsOpen(false);
                      }}
                      className="w-full px-4 py-3 flex items-center justify-between border-t border-white/10 hover:bg-white/5 transition-colors group"
                    >
                      <span className="text-xs font-medium text-slate-400 group-hover:text-white transition-colors">View All Incidents</span>
                      <ChevronRight className="w-4 h-4 text-slate-500 group-hover:text-yellow-400 transition-colors" />
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Scrollable Page Content */}
        <div className="flex-1 overflow-auto p-4 lg:p-8 relative scroll-smooth">
          <Outlet />
        </div>
      </main>
    </div>
  );
};
