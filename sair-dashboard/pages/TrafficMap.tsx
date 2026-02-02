
import React, { useState } from 'react';
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet';
import { CameraStatus } from '../types';
import { useNavigate } from 'react-router-dom';
import L from 'leaflet';
import { Video, MapPin, Plus } from 'lucide-react';
import { useCameras } from '../context/CameraContext';
import { AddCameraModal } from '../components/AddCameraModal';

// Coordinates for Riyadh Center
const RIYADH_CENTER = [24.7136, 46.6753];

// Custom Marker Icon Generator
const createCustomIcon = (status: CameraStatus) => {
  let colorClass = '';
  switch (status) {
    case CameraStatus.ONLINE: colorClass = 'text-yellow-400 border-yellow-400 bg-black'; break;
    case CameraStatus.OFFLINE: colorClass = 'text-red-500 border-red-500 bg-red-900/20'; break;
    case CameraStatus.MAINTENANCE: colorClass = 'text-orange-400 border-orange-400 bg-orange-900/20'; break;
    default: colorClass = 'text-slate-400 border-slate-400';
  }

  // We use L.divIcon to render HTML as the marker
  return L.divIcon({
    className: 'custom-marker',
    html: `
      <div class="w-8 h-8 rounded-full border-2 flex items-center justify-center shadow-lg ${colorClass} backdrop-blur-sm transition-transform hover:scale-125">
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m22 8-6 4 6 4V8Z"/><rect x="2" y="6" width="14" height="12" rx="2" ry="2"/></svg>
      </div>
      ${status === CameraStatus.ONLINE ? '<span class="absolute top-0 right-0 -mt-1 -mr-1 flex h-3 w-3"><span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-yellow-400 opacity-75"></span><span class="relative inline-flex rounded-full h-3 w-3 bg-yellow-400"></span></span>' : ''}
    `,
    iconSize: [32, 32],
    iconAnchor: [16, 16],
    popupAnchor: [0, -20]
  });
};

export const TrafficMap: React.FC = () => {
  const navigate = useNavigate();
  const { cameras, addCamera } = useCameras();
  const [isModalOpen, setIsModalOpen] = useState(false);

  return (
    <div className="flex flex-col h-full space-y-6">
      {/* Header Section with Button */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-wide">Traffic Map</h2>
          <p className="text-slate-400 text-sm">Real-time geospatial monitoring of Riyadh Zone</p>
        </div>

        <button
          onClick={() => setIsModalOpen(true)}
          className="flex items-center px-6 py-3 bg-yellow-400 hover:bg-yellow-300 text-black font-bold rounded-xl transition-all shadow-[0_0_20px_rgba(250,204,21,0.3)] hover:shadow-[0_0_30px_rgba(250,204,21,0.5)] transform hover:-translate-y-0.5"
        >
          <Plus className="w-5 h-5 mr-2" />
          Add Camera
        </button>
      </div>

      {/* Map Container */}
      <div className="flex-1 w-full rounded-3xl overflow-hidden glass-panel relative border border-white/10 shadow-2xl">
        <MapContainer
          center={RIYADH_CENTER as L.LatLngExpression}
          zoom={12}
          scrollWheelZoom={true}
          className="h-full w-full bg-[#050505]"
          zoomControl={false}
        >
          {/* Dark Matter Tiles for Glossy Black Look */}
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'
            url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          />

          {cameras.map((cam) => (
            <Marker
              key={cam.id}
              position={[cam.coordinates.lat, cam.coordinates.lng]}
              icon={createCustomIcon(cam.status)}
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
        </MapContainer>

        {/* Map Overlay Controls */}
        <div className="absolute top-4 right-4 z-[400] bg-black/80 backdrop-blur-md p-4 rounded-xl border border-white/10 shadow-xl">
          <h4 className="text-xs font-bold text-white mb-3 uppercase tracking-wider">Map Legend</h4>
          <div className="space-y-2">
            <div className="flex items-center text-xs text-slate-300">
              <div className="w-3 h-3 rounded-full bg-yellow-400 border border-black mr-2 shadow-[0_0_5px_rgba(250,204,21,0.5)]"></div>
              Active Camera
            </div>
            <div className="flex items-center text-xs text-slate-300">
              <div className="w-3 h-3 rounded-full bg-red-500 border border-black mr-2"></div>
              Offline / Error
            </div>
            <div className="flex items-center text-xs text-slate-300">
              <div className="w-3 h-3 rounded-full bg-orange-400 border border-black mr-2"></div>
              Maintenance
            </div>
          </div>
        </div>
      </div>

      {/* Modal moved outside map container (controlled via state) */}
      {isModalOpen && (
        <AddCameraModal
          onClose={() => setIsModalOpen(false)}
          onSave={addCamera}
        />
      )}
    </div>
  );
};
