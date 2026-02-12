import React, { useState } from 'react';
import { X, TrafficCone, MapPin, Cpu, Clock } from 'lucide-react';

interface AddSignalModalProps {
    onClose: () => void;
    onSave: (signal: any) => Promise<boolean>;
}

export const AddSignalModal: React.FC<AddSignalModalProps> = ({ onClose, onSave }) => {
    const [formData, setFormData] = useState({
        id: `SIG-${Math.floor(1000 + Math.random() * 9000)}`,
        name: '',
        location: '',
        lat: 24.7136,
        lng: 46.6753,
        esp32Url: '',
        greenDuration: 30,
        yellowDuration: 5,
        redDuration: 30
    });

    const [loading, setLoading] = useState(false);

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setLoading(true);
        const success = await onSave({
            id: formData.id,
            name: formData.name,
            location: formData.location,
            coordinates: { lat: formData.lat, lng: formData.lng },
            esp32Url: formData.esp32Url,
            greenDuration: formData.greenDuration,
            yellowDuration: formData.yellowDuration,
            redDuration: formData.redDuration
        });
        setLoading(false);
        if (success) onClose();
    };

    return (
        <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
            <div className="bg-[#0a0a0a] border border-white/10 w-full max-w-lg rounded-3xl overflow-hidden shadow-2xl animate-in fade-in zoom-in duration-300">
                <div className="p-6 border-b border-white/5 flex justify-between items-center bg-gradient-to-r from-yellow-400/10 to-transparent">
                    <div className="flex items-center space-x-3">
                        <div className="bg-yellow-400 p-2 rounded-xl">
                            <TrafficCone className="w-5 h-5 text-black" />
                        </div>
                        <div>
                            <h3 className="text-xl font-bold text-white">Add Traffic Signal</h3>
                            <p className="text-xs text-slate-400">Deploy a new independent controller</p>
                        </div>
                    </div>
                    <button onClick={onClose} className="p-2 hover:bg-white/5 rounded-full text-slate-400 transition-colors">
                        <X className="w-6 h-6" />
                    </button>
                </div>

                <form onSubmit={handleSubmit} className="p-6 space-y-4">
                    <div className="grid grid-cols-2 gap-4">
                        <div className="space-y-2">
                            <label className="text-xs font-bold text-slate-400 uppercase tracking-wider">Signal ID</label>
                            <input
                                type="text"
                                value={formData.id}
                                readOnly
                                className="w-full bg-white/5 border border-white/10 rounded-xl px-4 py-3 text-slate-500 cursor-not-allowed outline-none"
                            />
                        </div>
                        <div className="space-y-2">
                            <label className="text-xs font-bold text-slate-400 uppercase tracking-wider">Signal Name</label>
                            <input
                                type="text"
                                required
                                placeholder="e.g. Signal Alpha"
                                value={formData.name}
                                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                                className="w-full bg-white/5 border border-white/10 rounded-xl px-4 py-3 text-white focus:border-yellow-400 outline-none transition-colors"
                            />
                        </div>
                    </div>

                    <div className="space-y-2">
                        <label className="text-xs font-bold text-slate-400 uppercase tracking-wider">Location Description</label>
                        <div className="relative">
                            <MapPin className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                            <input
                                type="text"
                                required
                                placeholder="e.g. Main St Corner"
                                value={formData.location}
                                onChange={(e) => setFormData({ ...formData, location: e.target.value })}
                                className="w-full bg-white/5 border border-white/10 rounded-xl pl-12 pr-4 py-3 text-white focus:border-yellow-400 outline-none transition-colors"
                            />
                        </div>
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                        <div className="space-y-2">
                            <label className="text-xs font-bold text-slate-400 uppercase tracking-wider">Latitude</label>
                            <input
                                type="number"
                                step="any"
                                required
                                value={formData.lat}
                                onChange={(e) => setFormData({ ...formData, lat: parseFloat(e.target.value) })}
                                className="w-full bg-white/5 border border-white/10 rounded-xl px-4 py-3 text-white focus:border-yellow-400 outline-none transition-colors"
                            />
                        </div>
                        <div className="space-y-2">
                            <label className="text-xs font-bold text-slate-400 uppercase tracking-wider">Longitude</label>
                            <input
                                type="number"
                                step="any"
                                required
                                value={formData.lng}
                                onChange={(e) => setFormData({ ...formData, lng: parseFloat(e.target.value) })}
                                className="w-full bg-white/5 border border-white/10 rounded-xl px-4 py-3 text-white focus:border-yellow-400 outline-none transition-colors"
                            />
                        </div>
                    </div>

                    <div className="space-y-2">
                        <label className="text-xs font-bold text-slate-400 uppercase tracking-wider">ESP32 Controller URL</label>
                        <div className="relative">
                            <Cpu className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                            <input
                                type="text"
                                placeholder="http://192.168.1.101"
                                value={formData.esp32Url}
                                onChange={(e) => setFormData({ ...formData, esp32Url: e.target.value })}
                                className="w-full bg-white/5 border border-white/10 rounded-xl pl-12 pr-4 py-3 text-white focus:border-yellow-400 outline-none transition-colors"
                            />
                        </div>
                    </div>

                    <div className="grid grid-cols-3 gap-3 bg-white/5 p-4 rounded-2xl border border-white/5">
                        <div className="space-y-2">
                            <label className="text-[10px] font-bold text-green-400 uppercase">Green (s)</label>
                            <input
                                type="number"
                                required
                                value={formData.greenDuration}
                                onChange={(e) => setFormData({ ...formData, greenDuration: parseInt(e.target.value) })}
                                className="w-full bg-black/40 border border-white/10 rounded-lg px-2 py-2 text-white outline-none"
                            />
                        </div>
                        <div className="space-y-2">
                            <label className="text-[10px] font-bold text-yellow-400 uppercase">Yellow (s)</label>
                            <input
                                type="number"
                                required
                                value={formData.yellowDuration}
                                onChange={(e) => setFormData({ ...formData, yellowDuration: parseInt(e.target.value) })}
                                className="w-full bg-black/40 border border-white/10 rounded-lg px-2 py-2 text-white outline-none"
                            />
                        </div>
                        <div className="space-y-2">
                            <label className="text-[10px] font-bold text-red-400 uppercase">Red (s)</label>
                            <input
                                type="number"
                                required
                                value={formData.redDuration}
                                onChange={(e) => setFormData({ ...formData, redDuration: parseInt(e.target.value) })}
                                className="w-full bg-black/40 border border-white/10 rounded-lg px-2 py-2 text-white outline-none"
                            />
                        </div>
                    </div>

                    <div className="flex space-x-3 pt-4">
                        <button
                            type="button"
                            onClick={onClose}
                            className="flex-1 px-6 py-3 bg-white/5 hover:bg-white/10 text-white font-bold rounded-xl transition-all"
                        >
                            Cancel
                        </button>
                        <button
                            type="submit"
                            disabled={loading}
                            className="flex-1 px-6 py-3 bg-yellow-400 hover:bg-yellow-300 disabled:opacity-50 disabled:cursor-not-allowed text-black font-bold rounded-xl transition-all shadow-[0_0_20px_rgba(250,204,21,0.3)]"
                        >
                            {loading ? 'Adding...' : 'Add Signal'}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
};
