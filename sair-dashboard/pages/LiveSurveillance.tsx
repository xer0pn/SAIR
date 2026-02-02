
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
  const { cameras, addCamera } = useCameras();

  const filteredCameras = cameras.filter(cam =>
    cam.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    cam.location.toLowerCase().includes(searchTerm.toLowerCase())
  );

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
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-black/40 backdrop-blur-xl p-4 rounded-2xl border border-white/10 shadow-lg">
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
        <div className="flex items-center space-x-3">
          <button className="flex items-center space-x-2 px-4 py-2.5 bg-white/5 text-slate-300 rounded-xl text-sm border border-white/5 hover:bg-white/10 hover:text-white transition-all hover:border-white/20">
            <Filter className="w-4 h-4" />
            <span>Filter</span>
          </button>

          <div className="flex bg-white/5 p-1 rounded-xl border border-white/5">
            <button className="p-2 bg-yellow-400 text-black rounded-lg shadow-lg shadow-yellow-400/20">
              <Grid className="w-4 h-4" />
            </button>
            <button className="p-2 text-slate-400 hover:text-white rounded-lg transition-colors">
              <List className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Grid */}
      <div className="flex-1 overflow-y-auto min-h-0 custom-scrollbar pr-2">
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6 pb-6">
          {filteredCameras.map((camera) => (
            <Link
              to={`/cameras/${camera.id}`}
              key={camera.id}
              className="block outline-none focus:ring-2 focus:ring-yellow-400 rounded-2xl"
            >
              <VideoFeed camera={camera} />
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
