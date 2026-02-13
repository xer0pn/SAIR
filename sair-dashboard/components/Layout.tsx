
import React, { useEffect } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { LayoutDashboard, Video, AlertTriangle, Map, Menu, Bell, User, Settings, LogOut, BarChart3, Wifi, WifiOff } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useIncidents } from '../context/IncidentContext';
import { toast } from 'react-toastify';

export const Layout: React.FC = () => {
  const location = useLocation();
  const { logout, user } = useAuth();
  const { activeIncidentsCount, isConnected, incidents } = useIncidents();
  const navigate = useNavigate();

  // Show toast for new incidents
  useEffect(() => {
    const latestIncident = incidents[0];
    if (!latestIncident || latestIncident.resolved) return;

    const incidentTime = new Date(latestIncident.timestamp).getTime();
    const now = Date.now();
    if (now - incidentTime < 5000) {
      toast.warn(
        <div className="flex flex-col">
          <span className="font-bold text-yellow-400">New Incident Detected!</span>
          <span className="text-sm text-slate-200">{latestIncident.type} - {latestIncident.description}</span>
        </div>,
        {
          position: "top-right",
          autoClose: 5000,
          hideProgressBar: false,
          closeOnClick: true,
          pauseOnHover: true,
          draggable: true,
          theme: "dark",
          icon: <AlertTriangle className="text-yellow-400" />,
          toastId: latestIncident.id,
        }
      );
    }
  }, [incidents]);

  const navItems = [
    { to: '/', icon: LayoutDashboard, label: 'Dashboard' },
    { to: '/surveillance', icon: Video, label: 'Live Surveillance' },
    { to: '/incidents', icon: AlertTriangle, label: 'Incidents' },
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
            <button className="relative p-3 bg-white/5 rounded-full hover:bg-white/10 border border-white/5 transition-all group">
              <Bell className="w-5 h-5 text-slate-400 group-hover:text-yellow-400 transition-colors" />
              {activeIncidentsCount > 0 && (
                <span className="absolute -top-1 -right-1 min-w-5 h-5 px-1.5 bg-red-500 rounded-full flex items-center justify-center text-[10px] font-bold text-white border-2 border-[#050505]">
                  {activeIncidentsCount}
                </span>
              )}
            </button>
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
