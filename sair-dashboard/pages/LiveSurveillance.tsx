
import React, { useState } from 'react';
import { VideoFeed } from '../components/VideoFeed';
import { Search, Filter, Grid, List } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useCameras } from '../context/CameraContext';
import { AddCameraModal } from '../components/AddCameraModal';
import { Plus } from 'lucide-react';
import { toast } from 'react-toastify';

export const LiveSurveillance: React.FC = () => {
  const [searchTerm, setSearchTerm] = useState('');
  const [showAddModal, setShowAddModal] = useState(false);
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [filterStatus, setFilterStatus] = useState<'all' | 'online' | 'offline'>('all');
  const [showFilters, setShowFilters] = useState(false);

  const { cameras, addCamera } = useCameras();

  const filteredCameras = cameras.filter(cam => {
    const matchesSearch = cam.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      cam.location.toLowerCase().includes(searchTerm.toLowerCase());

    const matchesStatus = filterStatus === 'all' ||
      cam.status.toLowerCase() === filterStatus;

    return matchesSearch && matchesStatus;
  });

  const handleAddCamera = async (camera: any) => {
    try {
      await addCamera(camera);
      setShowAddModal(false);
      toast.success("New camera connected and broadcasting");
    } catch (error) {
      toast.error("Failed to connect camera");
    }
  };

  return (
    <div className="h-full flex flex-col space-y-6">
      <div className="flex justify-between items-end">
        <div className="flex flex-col space-y-2">
          <h2 className="text-2xl font-bold text-white tracking-wide">Live Surveillance</h2>
          <p className="text-slate-400 text-sm">Real-time feeds from {cameras.length} active units</p>
        </div>
        <button
          onClick={() => setShowAddModal(true)}
          className="flex items-center gap-2 bg-yellow-400 hover:bg-yellow-300 text-black px-6 py-3 rounded-xl font-bold transition-all shadow-lg shadow-yellow-400/20 group"
        >
          <Plus className="w-5 h-5 group-hover:rotate-90 transition-transform duration-300" />
          <span>Connect Camera</span>
        </button>
      </div>

      {/* Toolbar - Updated to Gold/Black Theme */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-black/40 backdrop-blur-xl p-4 rounded-2xl border border-white/10 shadow-lg relative z-20">
        <div className="relative w-full sm:w-96 group">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-slate-500 group-focus-within:text-yellow-400 transition-colors w-4 h-4" />
          <input
            type="text"
            placeholder="Search cameras by name or location..."
            className="w-full bg-white/5 border border-white/10 text-white text-sm rounded-xl pl-10 pr-4 py-3 focus:ring-2 focus:ring-yellow-400/50 focus:border-yellow-400/50 outline-none transition-all placeholder:text-slate-600"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>
        <div className="flex items-center space-x-3 relative">
          <div className="relative">
            <button
              onClick={() => setShowFilters(!showFilters)}
              className={`flex items-center space-x-2 px-4 py-2.5 rounded-xl text-sm border transition-all ${showFilters || filterStatus !== 'all'
                ? 'bg-yellow-400 text-black border-yellow-400 shadow-lg shadow-yellow-400/20'
                : 'bg-white/5 text-slate-300 border-white/5 hover:bg-white/10 hover:text-white hover:border-white/20'
                }`}
            >
              <Filter className="w-4 h-4" />
              <span>{filterStatus === 'all' ? 'Filter' : filterStatus.charAt(0).toUpperCase() + filterStatus.slice(1)}</span>
            </button>

            {showFilters && (
              <div className="absolute right-0 mt-2 w-48 bg-slate-900 border border-white/10 rounded-xl shadow-2xl z-50 overflow-hidden py-1">
                {(['all', 'online', 'offline'] as const).map((status) => (
                  <button
                    key={status}
                    onClick={() => {
                      setFilterStatus(status);
                      setShowFilters(false);
                    }}
                    className={`w-full text-left px-4 py-2.5 text-sm transition-colors ${filterStatus === status ? 'bg-yellow-400 text-black font-bold' : 'text-slate-300 hover:bg-white/5'
                      }`}
                  >
                    {status.charAt(0).toUpperCase() + status.slice(1)}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="flex bg-white/5 p-1 rounded-xl border border-white/5">
            <button
              onClick={() => setViewMode('grid')}
              className={`p-2 rounded-lg transition-all ${viewMode === 'grid' ? 'bg-yellow-400 text-black shadow-lg shadow-yellow-400/20' : 'text-slate-400 hover:text-white'}`}
            >
              <Grid className="w-4 h-4" />
            </button>
            <button
              onClick={() => setViewMode('list')}
              className={`p-2 rounded-lg transition-all ${viewMode === 'list' ? 'bg-yellow-400 text-black shadow-lg shadow-yellow-400/20' : 'text-slate-400 hover:text-white'}`}
            >
              <List className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto min-h-0 custom-scrollbar pr-2">
        <div className={
          viewMode === 'grid'
            ? "grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6 pb-6"
            : "flex flex-col space-y-4 pb-6"
        }>
          {filteredCameras.map((camera) => (
            <Link
              to={`/cameras/${camera.id}`}
              key={camera.id}
              className={`block outline-none focus:ring-2 focus:ring-yellow-400 rounded-2xl transition-all ${viewMode === 'list' ? 'hover:translate-x-1' : 'hover:scale-[1.02]'
                }`}
            >
              {viewMode === 'grid' ? (
                <VideoFeed camera={camera} />
              ) : (
                <div className="bg-black/40 backdrop-blur-xl border border-white/10 p-4 rounded-2xl flex items-center justify-between hover:bg-black/60 transition-colors group">
                  <div className="flex items-center space-x-4">
                    <div className="w-24 aspect-video rounded-lg overflow-hidden border border-white/10 relative">
                      <img
                        src={camera.status === 'online' ? (camera.feedUrl.startsWith('rtsp://') ? `/api/cameras/${camera.id}/stream` : camera.feedUrl) : ''}
                        className="w-full h-full object-cover opacity-80"
                        alt=""
                      />
                      {camera.status !== 'online' && <div className="absolute inset-0 bg-black/60 flex items-center justify-center"><div className="w-2 h-2 rounded-full bg-red-500 animate-pulse"></div></div>}
                    </div>
                    <div>
                      <h4 className="text-white font-bold group-hover:text-yellow-400 transition-colors">{camera.name}</h4>
                      <p className="text-slate-400 text-xs mt-1 uppercase tracking-wider">{camera.location}</p>
                    </div>
                  </div>

                  <div className="flex items-center space-x-6">
                    <div className="text-right hidden sm:block">
                      <p className="text-slate-500 text-[10px] uppercase font-mono mb-1">Status</p>
                      <div className={`flex items-center justify-end space-x-2 ${camera.status === 'online' ? 'text-green-400' : 'text-red-400'}`}>
                        <div className={`w-1.5 h-1.5 rounded-full ${camera.status === 'online' ? 'bg-green-400 shadow-[0_0_8px_rgba(74,222,128,0.5)]' : 'bg-red-400'}`} />
                        <span className="text-xs font-bold uppercase tracking-tight">{camera.status}</span>
                      </div>
                    </div>

                    <div className="text-right hidden lg:block">
                      <p className="text-slate-500 text-[10px] uppercase font-mono mb-1">ID</p>
                      <p className="text-white text-xs font-mono">{camera.id}</p>
                    </div>
                  </div>
                </div>
              )}
            </Link>
          ))}

          {filteredCameras.length === 0 && (
            <div className="col-span-full flex flex-col items-center justify-center py-32 text-slate-500">
              <div className="w-20 h-20 bg-white/5 rounded-full flex items-center justify-center mb-6">
                <Search className="w-10 h-10 opacity-20" />
              </div>
              <p className="text-lg font-medium">No cameras found matching "{searchTerm}"</p>
              <p className="text-sm mt-2 opacity-60">Try adjusting your search filters</p>
            </div>
          )}
        </div>
      </div>

      {showAddModal && (
        <AddCameraModal
          onClose={() => setShowAddModal(false)}
          onSave={handleAddCamera}
        />
      )}
    </div>
  );
};
