
import React, { useState } from 'react';
import { MapContainer, TileLayer, Marker, Popup, useMap, useMapEvents } from 'react-leaflet';
import { CameraStatus, SignalStatus, SignalMode } from '../types';
import { useNavigate } from 'react-router-dom';
import L from 'leaflet';
import { Video, MapPin } from 'lucide-react';
import { useCameras } from '../context/CameraContext';
import { useSignals } from '../context/SignalContext';
import { AddCameraModal } from '../components/AddCameraModal';
import { AddSignalModal } from '../components/AddSignalModal';
import { TrafficCone, Zap, MousePointer2, Loader2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

// Coordinates for Riyadh Center (SAIR Intersection)
const RIYADH_CENTER = [24.737165, 46.667519];

// Custom Marker Icon Generator
const createCustomIcon = (status: CameraStatus, name: string) => {
  let colorClass = '';
  switch (status) {
    case CameraStatus.ONLINE: colorClass = 'text-yellow-400 border-yellow-400 bg-black'; break;
    case CameraStatus.OFFLINE: colorClass = 'text-red-500 border-red-500 bg-red-900/20'; break;
    case CameraStatus.MAINTENANCE: colorClass = 'text-slate-400 border-slate-400 bg-slate-800/40'; break;
    default: colorClass = 'text-slate-400 border-slate-400';
  }

  const labelMatch = name.match(/Camera \d+/i);
  const label = labelMatch ? labelMatch[0].toUpperCase().replace('CAMERA ', 'CAM ') : name.substring(0, 8);

  return L.divIcon({
    className: 'custom-marker',
    html: `
      <div class="flex flex-col items-center group">
        <div class="w-9 h-9 rounded-full border-2 flex items-center justify-center shadow-lg ${colorClass} backdrop-blur-sm transition-all duration-300 group-hover:scale-110 group-hover:shadow-yellow-400/20">
          <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m22 8-6 4 6 4V8Z"/><rect x="2" y="6" width="14" height="12" rx="2" ry="2"/></svg>
        </div>
        <div class="mt-1 px-2 py-0.5 bg-black/90 backdrop-blur-md border border-white/10 rounded flex items-center justify-center shadow-2xl opacity-90 group-hover:opacity-100 group-hover:border-yellow-400/30 transition-all">
          <span class="text-[9px] font-black text-white tracking-tighter whitespace-nowrap">${label}</span>
        </div>
        ${status === CameraStatus.ONLINE ? '<span class="absolute top-0 right-1/2 translate-x-5 -mt-1 flex h-3.5 w-3.5"><span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-yellow-400 opacity-75"></span><span class="relative inline-flex rounded-full h-3.5 w-3.5 bg-yellow-400 border border-black/50"></span></span>' : ''}
      </div>
    `,
    iconSize: [60, 60],
    iconAnchor: [30, 20],
    popupAnchor: [0, -25]
  });
};

// Signal Marker Icon Generator
const createSignalIcon = (status: string) => {
  let colorClass = '';
  switch (status) {
    case 'GREEN': colorClass = 'text-green-500 border-green-500 bg-green-900/20'; break;
    case 'YELLOW': colorClass = 'text-yellow-500 border-yellow-500 bg-yellow-900/20'; break;
    case 'RED': colorClass = 'text-red-500 border-red-500 bg-red-900/20'; break;
    default: colorClass = 'text-slate-400 border-slate-400';
  }

  return L.divIcon({
    className: 'custom-marker',
    html: `
      <div class="w-8 h-8 rounded-full border-2 flex items-center justify-center shadow-lg ${colorClass} backdrop-blur-sm transition-transform hover:scale-125">
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="2" width="14" height="20" rx="2" ry="2"/><circle cx="12" cy="7" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="12" cy="17" r="2"/></svg>
      </div>
      <span class="absolute top-0 right-0 -mt-1 -mr-1 flex h-3 w-3">
        <span class="animate-ping absolute inline-flex h-full w-full rounded-full ${status === 'GREEN' ? 'bg-green-400' : status === 'YELLOW' ? 'bg-yellow-400' : 'bg-red-400'} opacity-75"></span>
        <span class="relative inline-flex rounded-full h-3 w-3 ${status === 'GREEN' ? 'bg-green-400' : status === 'YELLOW' ? 'bg-yellow-400' : 'bg-red-400'}"></span>
      </span>
    `,
    iconSize: [32, 32],
    iconAnchor: [16, 16],
    popupAnchor: [0, -20]
  });
};

// ─── Module-level Leaflet helpers ────────────────────────────────────────────
// Defined OUTSIDE TrafficMap so React never treats them as new component types
// on re-render, which would cause unmount→remount and trigger map-position resets.

const ResetView: React.FC = () => {
  const map = useMap();
  React.useEffect(() => {
    map.setView(RIYADH_CENTER as L.LatLngExpression, 16);
  }, [map]);
  return null;
};

interface MapEventsHandlerProps {
  onMouseMove: (coords: { lat: number; lng: number } | null) => void;
}
const MapEventsHandler: React.FC<MapEventsHandlerProps> = ({ onMouseMove }) => {
  useMapEvents({
    mousemove: (e) => onMouseMove(e.latlng),
    mouseout: () => onMouseMove(null),
  });
  return null;
};

interface FitBoundsButtonProps {
  points: L.LatLngExpression[];
}
const FitBoundsButton: React.FC<FitBoundsButtonProps> = ({ points }) => {
  const map = useMap();
  const handleFitBounds = () => {
    if (points.length > 0) {
      map.fitBounds(L.latLngBounds(points), { padding: [50, 50] });
    }
  };
  return (
    <button
      onClick={handleFitBounds}
      className="absolute bottom-24 right-4 z-[401] bg-black/80 backdrop-blur-md p-3 rounded-xl border border-white/10 shadow-xl text-yellow-400 hover:text-yellow-300 transition-colors"
      title="Fit All to View"
    >
      <MapPin className="w-5 h-5" />
    </button>
  );
};
// ─────────────────────────────────────────────────────────────────────────────

export const TrafficMap: React.FC = () => {
  const navigate = useNavigate();
  const { cameras, addCamera } = useCameras();
  const { signals, addSignal, setSignalStatus } = useSignals();
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [isCameraModalOpen, setIsCameraModalOpen] = useState(false);
  const [isSignalModalOpen, setIsSignalModalOpen] = useState(false);
  const [mouseCoords, setMouseCoords] = useState<{ lat: number, lng: number } | null>(null);
  const [controllingSignal, setControllingSignal] = useState<string | null>(null);

  const handleQuickSignalControl = async (signalId: string, status: SignalStatus, mode: SignalMode) => {
    setControllingSignal(signalId);
    try {
      await setSignalStatus(signalId, status, mode);
    } finally {
      setTimeout(() => setControllingSignal(null), 500);
    }
  };

  const allPoints: L.LatLngExpression[] = [
    ...cameras.map(c => [c.coordinates.lat, c.coordinates.lng] as L.LatLngExpression),
    ...signals.map(s => [s.coordinates.lat, s.coordinates.lng] as L.LatLngExpression),
  ];

  return (
    <div className="flex flex-col h-full space-y-6">
      {/* Header Section with Button */}
      <div className="flex flex-col sm:flex-row justify-end items-center gap-4">
        {isAdmin && (
          <div className="flex space-x-3">
            <button
              onClick={() => setIsCameraModalOpen(true)}
              className="flex items-center px-6 py-3 bg-white/5 hover:bg-white/10 text-white font-bold rounded-xl border border-white/10 transition-all transform hover:-translate-y-0.5"
            >
              <Video className="w-5 h-5 mr-2" />
              Add Camera
            </button>

            <button
              onClick={() => setIsSignalModalOpen(true)}
              className="flex items-center px-6 py-3 bg-yellow-400 hover:bg-yellow-300 text-black font-bold rounded-xl transition-all shadow-[0_0_20px_rgba(250,204,21,0.3)] hover:shadow-[0_0_30px_rgba(250,204,21,0.5)] transform hover:-translate-y-0.5"
            >
              <TrafficCone className="w-5 h-5 mr-2" />
              Add Signal
            </button>
          </div>
        )}
      </div>

      {/* Map Container */}
      <div className="flex-1 w-full rounded-3xl overflow-hidden glass-panel relative border border-white/10 shadow-2xl">
        <MapContainer
          center={RIYADH_CENTER as L.LatLngExpression}
          zoom={16}
          scrollWheelZoom={true}
          className="h-full w-full bg-[#050505]"
          zoomControl={false}
        >
          <ResetView />
          <MapEventsHandler onMouseMove={setMouseCoords} />
          <FitBoundsButton points={allPoints} />
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'
            url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          />

          {cameras.map((cam) => (
            <Marker
              key={cam.id}
              position={[cam.coordinates.lat, cam.coordinates.lng]}
              icon={createCustomIcon(cam.status, cam.name)}
            >
              <Popup className="glass-popup">
                <div className="min-w-[200px]">
                  <h3 className="text-sm font-bold text-white mb-1">{cam.name}</h3>
                  <p className="text-xs text-slate-400 flex items-center mb-2">
                    <MapPin className="w-3 h-3 mr-1" /> {cam.location}
                  </p>

                  <div className="aspect-video bg-black rounded overflow-hidden mb-3 relative border border-white/10">
                    <img
                      src={
                        cam.status === CameraStatus.ONLINE
                          ? (cam.feedUrl.startsWith('rtsp://')
                            ? `/api/cameras/${cam.id}/stream`
                            : cam.feedUrl)
                          : ''
                      }
                      className="w-full h-full object-cover opacity-80"
                      alt="Preview"
                    />
                    <div className="absolute top-1 right-1 px-1.5 py-0.5 bg-red-600 text-white text-[8px] font-bold rounded">LIVE</div>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded ${cam.status === CameraStatus.ONLINE ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'}`}>
                      {cam.status}
                    </span>
                    <button
                      onClick={() => navigate(`/cameras/${cam.id}`)}
                      className="text-[10px] font-bold bg-yellow-400 text-black px-3 py-1.5 rounded hover:bg-yellow-300 transition-colors"
                    >
                      Full Feed
                    </button>
                  </div>
                </div>
              </Popup>
            </Marker>
          ))}

          {signals.map((sig) => (
            <Marker
              key={sig.id}
              position={[sig.coordinates.lat, sig.coordinates.lng]}
              icon={createSignalIcon(sig.status)}
            >
              <Popup className="glass-popup">
                <div className="min-w-[220px]">
                  <div className="flex items-center justify-between mb-1">
                    <div className="flex items-center space-x-2">
                      <TrafficCone className="w-4 h-4 text-yellow-400" />
                      <h3 className="text-sm font-bold text-white uppercase tracking-wider">{sig.name}</h3>
                    </div>
                    {sig.mode === 'MANUAL' && (
                      <span className="px-1.5 py-0.5 text-[8px] font-bold bg-orange-500/20 text-orange-400 rounded border border-orange-500/30">
                        MANUAL
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-400 flex items-center mb-3">
                    <MapPin className="w-3 h-3 mr-1" /> {sig.location}
                  </p>

                  <div className="grid grid-cols-2 gap-2 mb-3">
                    <div className="bg-black/40 rounded-lg p-2 border border-white/5">
                      <p className="text-[8px] text-slate-500 uppercase font-bold mb-1">Status</p>
                      <div className="flex items-center">
                        <div className={`w-2 h-2 rounded-full mr-1.5 ${sig.status === 'GREEN' ? 'bg-green-500' : sig.status === 'YELLOW' ? 'bg-yellow-500' : 'bg-red-500'}`}></div>
                        <span className={`text-[10px] font-bold ${sig.status === 'GREEN' ? 'text-green-400' : sig.status === 'YELLOW' ? 'text-yellow-400' : 'text-red-400'}`}>{sig.status}</span>
                      </div>
                    </div>
                    <div className="bg-black/40 rounded-lg p-2 border border-white/5">
                      <p className="text-[8px] text-slate-500 uppercase font-bold mb-1">Mode</p>
                      <div className="flex items-center">
                        <Zap className={`w-2 h-2 mr-1.5 ${sig.mode === 'AUTO' ? 'text-yellow-400' : 'text-slate-400'}`} />
                        <span className="text-[10px] font-bold text-white">{sig.mode}</span>
                      </div>
                    </div>
                  </div>

                  <div className="mb-3">
                    <p className="text-[8px] text-slate-500 uppercase font-bold mb-2">Quick Control</p>
                    <div className="grid grid-cols-4 gap-1">
                      <button
                        onClick={() => handleQuickSignalControl(sig.id, SignalStatus.RED, SignalMode.MANUAL)}
                        disabled={controllingSignal === sig.id}
                        className={`py-1.5 rounded text-[9px] font-bold transition-all ${sig.status === 'RED' && sig.mode === 'MANUAL' ? 'bg-red-500 text-white' : 'bg-red-500/20 text-red-400 hover:bg-red-500/30'} disabled:opacity-50`}
                      >
                        {controllingSignal === sig.id ? <Loader2 className="w-3 h-3 animate-spin mx-auto" /> : 'RED'}
                      </button>
                      <button
                        onClick={() => handleQuickSignalControl(sig.id, SignalStatus.YELLOW, SignalMode.MANUAL)}
                        disabled={controllingSignal === sig.id}
                        className={`py-1.5 rounded text-[9px] font-bold transition-all ${sig.status === 'YELLOW' && sig.mode === 'MANUAL' ? 'bg-yellow-500 text-black' : 'bg-yellow-500/20 text-yellow-400 hover:bg-yellow-500/30'} disabled:opacity-50`}
                      >
                        {controllingSignal === sig.id ? <Loader2 className="w-3 h-3 animate-spin mx-auto" /> : 'YEL'}
                      </button>
                      <button
                        onClick={() => handleQuickSignalControl(sig.id, SignalStatus.GREEN, SignalMode.MANUAL)}
                        disabled={controllingSignal === sig.id}
                        className={`py-1.5 rounded text-[9px] font-bold transition-all ${sig.status === 'GREEN' && sig.mode === 'MANUAL' ? 'bg-green-500 text-white' : 'bg-green-500/20 text-green-400 hover:bg-green-500/30'} disabled:opacity-50`}
                      >
                        {controllingSignal === sig.id ? <Loader2 className="w-3 h-3 animate-spin mx-auto" /> : 'GRN'}
                      </button>
                      <button
                        onClick={() => handleQuickSignalControl(sig.id, sig.status, SignalMode.AUTO)}
                        disabled={controllingSignal === sig.id || sig.mode === 'AUTO'}
                        className={`py-1.5 rounded text-[9px] font-bold transition-all ${sig.mode === 'AUTO' ? 'bg-blue-500 text-white' : 'bg-blue-500/20 text-blue-400 hover:bg-blue-500/30'} disabled:opacity-50`}
                      >
                        AUTO
                      </button>
                    </div>
                  </div>

                  <button
                    onClick={() => navigate(`/signals/${sig.id}`)}
                    className="w-full text-[10px] font-bold bg-yellow-400 hover:bg-yellow-300 text-black py-2 rounded-lg transition-colors shadow-lg"
                  >
                    Manage Signal & Logic
                  </button>
                </div>
              </Popup>
            </Marker>
          ))}
        </MapContainer>

        {/* Map Overlay Controls */}
        <div className="absolute top-4 right-4 z-[400] bg-black/80 backdrop-blur-md p-4 rounded-xl border border-white/10 shadow-xl w-48">
          <h4 className="text-xs font-bold text-white mb-3 uppercase tracking-wider border-b border-white/10 pb-2">Cameras</h4>
          <div className="space-y-2 mb-4">
            <div className="flex items-center text-[10px] text-slate-300">
              <div className="w-2.5 h-2.5 rounded-full bg-yellow-400 border border-black mr-2 shadow-[0_0_5px_rgba(250,204,21,0.5)]"></div>
              Active Camera
            </div>
            <div className="flex items-center text-[10px] text-slate-300">
              <div className="w-2.5 h-2.5 rounded-full bg-red-500 border border-black mr-2"></div>
              Offline / Error
            </div>
            <div className="flex items-center text-[10px] text-slate-300">
              <div className="w-2.5 h-2.5 rounded-full bg-slate-400 border border-black mr-2"></div>
              Maintenance
            </div>
          </div>

          <h4 className="text-xs font-bold text-white mb-3 uppercase tracking-wider border-b border-white/10 pb-2">Traffic Signals</h4>
          <div className="space-y-2">
            <div className="flex items-center text-[10px] text-slate-300">
              <div className="w-2.5 h-2.5 rounded-full bg-green-500 border border-black mr-2 shadow-[0_0_5px_rgba(34,197,94,0.5)]"></div>
              Signal Green
            </div>
            <div className="flex items-center text-[10px] text-slate-300">
              <div className="w-2.5 h-2.5 rounded-full bg-yellow-500 border border-black mr-2 shadow-[0_0_5px_rgba(234,179,8,0.5)]"></div>
              Signal Yellow
            </div>
            <div className="flex items-center text-[10px] text-slate-300">
              <div className="w-2.5 h-2.5 rounded-full bg-red-500 border border-black mr-2 shadow-[0_0_5px_rgba(239,68,68,0.5)]"></div>
              Signal Red
            </div>
          </div>
        </div>

        {/* Real-time Coordinate Overlay */}
        <div className="absolute bottom-4 left-4 z-[401]">
          {mouseCoords ? (
            <div className="bg-black/80 backdrop-blur-md border border-white/10 px-4 py-2.5 rounded-xl shadow-2xl flex items-center space-x-3 transition-all animate-in fade-in slide-in-from-bottom-2">
              <div className="bg-yellow-400/20 p-2 rounded-lg">
                <MousePointer2 className="w-4 h-4 text-yellow-400" />
              </div>
              <div className="flex space-x-5">
                <div className="flex flex-col">
                  <span className="text-[9px] text-slate-500 uppercase font-bold tracking-wider leading-none mb-1">Lat</span>
                  <span className="text-xs text-white font-mono font-bold">{mouseCoords.lat.toFixed(6)}</span>
                </div>
                <div className="w-px h-8 bg-white/10" />
                <div className="flex flex-col">
                  <span className="text-[9px] text-slate-500 uppercase font-bold tracking-wider leading-none mb-1">Lng</span>
                  <span className="text-xs text-white font-mono font-bold">{mouseCoords.lng.toFixed(6)}</span>
                </div>
              </div>
            </div>
          ) : (
            <div className="bg-black/40 backdrop-blur-md border border-white/10 px-3 py-1.5 rounded-lg text-[10px] text-slate-400 font-medium">
              Hover over map to view coordinates
            </div>
          )}
        </div>
      </div>

      {isCameraModalOpen && (
        <AddCameraModal
          onClose={() => setIsCameraModalOpen(false)}
          onSave={addCamera}
        />
      )}

      {isSignalModalOpen && (
        <AddSignalModal
          onClose={() => setIsSignalModalOpen(false)}
          onSave={addSignal}
        />
      )}
    </div>
  );
};
