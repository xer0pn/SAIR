import React, { useState } from 'react';
import { Camera, CameraStatus } from '../types';
import { Maximize2, MoreVertical, Activity, Trash2 } from 'lucide-react';
import { useCameras } from '../context/CameraContext';
import { toast } from 'react-toastify';
import { useAuth } from '../context/AuthContext';

interface VideoFeedProps {
  camera: Camera;
}

export const VideoFeed: React.FC<VideoFeedProps> = ({ camera }) => {
  const [isHovered, setIsHovered] = useState(false);
  const { deleteCamera } = useCameras();
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  const handleDelete = async (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();

    if (window.confirm(`Are you sure you want to disconnect camera "${camera.name}"?`)) {
      const success = await deleteCamera(camera.id);
      if (success) {
        toast.success("Camera disconnected");
      } else {
        toast.error("Failed to disconnect camera");
      }
    }
  };

  // Status color mapper
  const getStatusColor = (status: CameraStatus) => {
    switch (status) {
      case CameraStatus.ONLINE: return 'text-green-400';
      case CameraStatus.OFFLINE: return 'text-red-400';
      case CameraStatus.MAINTENANCE: return 'text-slate-400';
    }
  };

  return (
    <div
      className="glass-card rounded-2xl overflow-hidden shadow-2xl group aspect-video relative ring-1 ring-white/5"
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      {/* Screen reflection/gloss effect */}
      <div className="absolute inset-0 bg-gradient-to-tr from-white/5 via-transparent to-black/20 pointer-events-none z-10"></div>

      {/* Video Feed Proxy for RTSP, direct path for HTTP */}
      <img
        src={
          camera.status === CameraStatus.ONLINE
            ? (camera.feedUrl.startsWith('rtsp://')
              ? `/api/cameras/${camera.id}/stream`
              : camera.feedUrl)
            : ''
        }
        alt={camera.name}
        className={`w-full h-full object-cover transition-all duration-500 ${camera.status !== CameraStatus.ONLINE ? 'opacity-20 grayscale' : 'opacity-90 group-hover:opacity-100 group-hover:scale-105'}`}
      />

      {/* Offline/Maintenance Overlay */}
      {camera.status !== CameraStatus.ONLINE && (
        <div className="absolute inset-0 flex flex-col items-center justify-center z-0">
          <Activity className={`w-12 h-12 mb-2 ${getStatusColor(camera.status)} opacity-50 drop-shadow-[0_0_10px_rgba(0,0,0,0.8)]`} />
          <span className="text-slate-300 font-mono uppercase tracking-widest text-sm drop-shadow-md bg-black/40 px-3 py-1 rounded border border-white/10">{camera.status}</span>
        </div>
      )}

      {/* Header Overlay */}
      <div className="absolute top-0 left-0 right-0 p-4 flex justify-between items-start bg-gradient-to-b from-black/80 to-transparent z-20">
        <div>
          <h3 className="text-white font-bold text-sm drop-shadow-md tracking-wide">{camera.name}</h3>
          <p className="text-slate-300 text-[10px] uppercase tracking-wider drop-shadow-md opacity-80">{camera.location}</p>
        </div>
        <div className={`px-2 py-0.5 rounded text-[10px] font-bold bg-black/40 backdrop-blur-md border border-white/10 uppercase ${getStatusColor(camera.status)} shadow-lg`}>
          {camera.status === CameraStatus.ONLINE ? '● LIVE' : '● ' + camera.status}
        </div>
      </div>

      {/* Detection annotations are rendered in the MJPEG stream */}

      {/* Controls Overlay */}
      <div className={`absolute bottom-0 left-0 right-0 p-4 flex justify-between items-center bg-gradient-to-t from-black/90 to-transparent transition-all duration-300 z-20 ${isHovered ? 'translate-y-0' : 'translate-y-full'}`}>
        <div className="text-[10px] text-slate-400 font-mono bg-black/30 px-2 py-1 rounded border border-white/5">
          FPS: 30 | BITRATE: 4096Kbps
        </div>
        <div className="flex space-x-2">
          {isAdmin && (
            <button
              className="p-2 hover:bg-red-500/40 rounded-full text-white transition-colors backdrop-blur-sm"
              onClick={handleDelete}
              title="Delete Camera"
            >
              <Trash2 className="w-4 h-4 text-red-400 group-hover:text-white" />
            </button>
          )}
          <button className="p-2 hover:bg-white/20 rounded-full text-white transition-colors backdrop-blur-sm">
            <Maximize2 className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
};