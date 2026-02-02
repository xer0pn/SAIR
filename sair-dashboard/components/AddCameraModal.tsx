
import React, { useState } from 'react';
import { X, Save, MapPin, Video, Globe, Link as LinkIcon, AlertCircle, CheckCircle2, Loader2 } from 'lucide-react';
import { Camera, CameraStatus } from '../types';
import { toast } from 'react-toastify';
import { validateStreamUrl } from '../services/api';

interface AddCameraModalProps {
  onClose: () => void;
  onSave: (camera: Camera) => void;
}

export const AddCameraModal: React.FC<AddCameraModalProps> = ({ onClose, onSave }) => {
  const [name, setName] = useState('');
  const [location, setLocation] = useState('');
  const [lat, setLat] = useState('');
  const [lng, setLng] = useState('');
  const [feedUrl, setFeedUrl] = useState('');

  const [isValidating, setIsValidating] = useState(false);
  const [validationResult, setValidationResult] = useState<{ valid: boolean; message: string } | null>(null);

  const handleValidate = async () => {
    if (!feedUrl) return;

    setIsValidating(true);
    setValidationResult(null);
    try {
      const result = await validateStreamUrl(feedUrl);
      setValidationResult({ valid: result.valid, message: result.message });
      if (result.valid) {
        toast.success("Stream is valid and accessible");
      } else {
        toast.error(`Stream validation failed: ${result.message}`);
      }
    } catch (error) {
      setValidationResult({ valid: false, message: "Failed to reach validation service" });
      toast.error("Validation service error");
    } finally {
      setIsValidating(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    if (!name || !location || !lat || !lng || !feedUrl) {
      toast.error("All fields are required");
      return;
    }

    const newCamera: Camera = {
      id: `CAM-${Math.floor(Math.random() * 10000)}`,
      name,
      location,
      status: CameraStatus.ONLINE,
      coordinates: {
        lat: parseFloat(lat),
        lng: parseFloat(lng)
      },
      feedUrl: feedUrl
    };

    onSave(newCamera);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="glass-card w-full max-w-lg rounded-3xl p-8 relative ring-1 ring-white/10 shadow-2xl">
        <div className="flex justify-between items-center mb-6">
          <div>
            <h2 className="text-xl font-bold text-white">Connect New Camera</h2>
            <p className="text-slate-400 text-xs mt-1">Add a new unit to the SAIR surveillance network</p>
          </div>
          <button onClick={onClose} className="p-2 hover:bg-white/10 rounded-full transition-colors text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="space-y-2">
              <label className="text-xs font-bold text-slate-400 uppercase">Camera Name</label>
              <div className="relative">
                <Video className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full bg-black/40 border border-white/10 rounded-xl py-3 pl-10 pr-4 text-sm text-white focus:ring-2 focus:ring-yellow-400/50 outline-none transition-all"
                  placeholder="e.g. King Fahd Rd - Unit 04"
                />
              </div>
            </div>

            <div className="space-y-2">
              <label className="text-xs font-bold text-slate-400 uppercase">Location</label>
              <div className="relative">
                <MapPin className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  className="w-full bg-black/40 border border-white/10 rounded-xl py-3 pl-10 pr-4 text-sm text-white focus:ring-2 focus:ring-yellow-400/50 outline-none transition-all"
                  placeholder="e.g. Near Kingdom Centre"
                />
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-5">
            <div className="space-y-2">
              <label className="text-xs font-bold text-slate-400 uppercase">Latitude</label>
              <div className="relative">
                <Globe className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input
                  type="number"
                  step="any"
                  value={lat}
                  onChange={(e) => setLat(e.target.value)}
                  className="w-full bg-black/40 border border-white/10 rounded-xl py-3 pl-10 pr-4 text-sm text-white focus:ring-2 focus:ring-yellow-400/50 outline-none transition-all"
                  placeholder="24.7136"
                />
              </div>
            </div>
            <div className="space-y-2">
              <label className="text-xs font-bold text-slate-400 uppercase">Longitude</label>
              <div className="relative">
                <Globe className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input
                  type="number"
                  step="any"
                  value={lng}
                  onChange={(e) => setLng(e.target.value)}
                  className="w-full bg-black/40 border border-white/10 rounded-xl py-3 pl-10 pr-4 text-sm text-white focus:ring-2 focus:ring-yellow-400/50 outline-none transition-all"
                  placeholder="46.6753"
                />
              </div>
            </div>
          </div>

          <div className="space-y-2">
            <label className="text-xs font-bold text-slate-400 uppercase">Stream URL (HTTP or RTSP)</label>
            <div className="flex gap-2">
              <div className="relative flex-1">
                <LinkIcon className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input
                  type="text"
                  value={feedUrl}
                  onChange={(e) => {
                    setFeedUrl(e.target.value);
                    setValidationResult(null);
                  }}
                  className={`w-full bg-black/40 border rounded-xl py-3 pl-10 pr-4 text-sm text-white focus:ring-2 outline-none transition-all ${validationResult
                      ? (validationResult.valid ? 'border-green-500/50 focus:ring-green-400/50' : 'border-red-500/50 focus:ring-red-400/50')
                      : 'border-white/10 focus:ring-yellow-400/50'
                    }`}
                  placeholder="rtsp://admin:pass@ip:554/stream"
                />
              </div>
              <button
                type="button"
                onClick={handleValidate}
                disabled={isValidating || !feedUrl}
                className="px-4 bg-white/5 hover:bg-white/10 text-white rounded-xl text-xs font-bold border border-white/10 transition-all disabled:opacity-50 flex items-center gap-2"
              >
                {isValidating ? <Loader2 className="w-3 h-3 animate-spin" /> : 'Test'}
              </button>
            </div>
            {validationResult && (
              <div className={`flex items-start gap-2 text-[10px] mt-1 ${validationResult.valid ? 'text-green-400' : 'text-red-400'}`}>
                {validationResult.valid ? <CheckCircle2 className="w-3 h-3 mt-0.5" /> : <AlertCircle className="w-3 h-3 mt-0.5" />}
                <span>{validationResult.message}</span>
              </div>
            )}
          </div>

          <button
            type="submit"
            className="w-full mt-4 bg-yellow-400 hover:bg-yellow-300 text-black font-bold py-4 rounded-xl transition-all shadow-lg shadow-yellow-400/20 flex items-center justify-center gap-2 group"
          >
            <Save className="w-5 h-5 group-hover:scale-110 transition-transform" />
            Connect Camera
          </button>
        </form>
      </div>
    </div>
  );
};
