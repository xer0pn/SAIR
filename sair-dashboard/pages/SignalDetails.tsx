import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, TrafficCone, Zap, Clock, Save, Trash2, Cpu, MapPin, AlertTriangle } from 'lucide-react';
import { useSignals } from '../context/SignalContext';
import { SignalStatus, SignalMode } from '../types';

export const SignalDetails: React.FC = () => {
    const { id } = useParams<{ id: string }>();
    const navigate = useNavigate();
    const { signals, updateSignal, setSignalStatus, deleteSignal } = useSignals();
    const [signal, setSignal] = useState(signals.find(s => s.id === id));
    const [isSaving, setIsSaving] = useState(false);

    // Editable settings
    const [name, setName] = useState('');
    const [esp32Url, setEsp32Url] = useState('');
    const [green, setGreen] = useState(30);
    const [yellow, setYellow] = useState(5);
    const [red, setRed] = useState(30);
    const [schedule, setSchedule] = useState<[string, string, SignalStatus][]>([]);

    // Keep live status/mode in sync with context changes
    useEffect(() => {
        const currentSignal = signals.find(s => s.id === id);
        if (currentSignal) {
            setSignal(currentSignal);
        }
    }, [signals, id]);

    // Initialize form values only when the signal ID changes (page load)
    useEffect(() => {
        const currentSignal = signals.find(s => s.id === id);
        if (currentSignal) {
            setName(currentSignal.name);
            setEsp32Url(currentSignal.esp32Url || '');
            setGreen(currentSignal.greenDuration);
            setYellow(currentSignal.yellowDuration);
            setRed(currentSignal.redDuration);
            setSchedule(currentSignal.schedule || []);
        }
    }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

    if (!signal) {
        return (
            <div className="flex flex-col items-center justify-center h-full text-slate-400">
                <TrafficCone className="w-16 h-16 mb-4 opacity-20" />
                <p>Signal not found</p>
                <button onClick={() => navigate('/map')} className="mt-4 text-yellow-400 hover:underline">Return to Map</button>
            </div>
        );
    }

    const handleManualOverride = async (status: SignalStatus) => {
        await setSignalStatus(signal.id, status, SignalMode.MANUAL);
    };

    const handleReturnToAuto = async () => {
        await setSignalStatus(signal.id, signal.status, SignalMode.AUTO);
    };

    const handleSaveSettings = async () => {
        setIsSaving(true);
        await updateSignal(signal.id, {
            name,
            esp32Url,
            greenDuration: green,
            yellowDuration: yellow,
            redDuration: red,
            schedule
        });
        setIsSaving(false);
    };

    const handleAddScheduleRule = () => {
        setSchedule([...schedule, ["08:00", "09:00", SignalStatus.RED]]);
    };

    const handleRemoveScheduleRule = (index: number) => {
        setSchedule(schedule.filter((_, i) => i !== index));
    };

    const handleUpdateScheduleRule = (index: number, fieldIndex: number, value: any) => {
        const newSchedule = [...schedule];
        newSchedule[index][fieldIndex] = value;
        setSchedule(newSchedule);
    };

    const handleDelete = async () => {
        if (window.confirm('Are you sure you want to delete this signal? This will disconnect the controller.')) {
            if (await deleteSignal(signal.id)) {
                navigate('/map');
            }
        }
    };

    return (
        <div className="space-y-6 max-w-5xl mx-auto">
            {/* Header */}
            <div className="flex items-center justify-between">
                <div className="flex items-center space-x-4">
                    <button onClick={() => navigate('/map')} className="p-3 bg-white/5 hover:bg-white/10 rounded-2xl text-slate-400 transition-all">
                        <ArrowLeft className="w-5 h-5" />
                    </button>
                    <div>
                        <div className="flex items-center space-x-2">
                            <span className="text-xs font-bold text-yellow-400 uppercase tracking-widest bg-yellow-400/10 px-2 py-0.5 rounded-md">Signal Controller</span>
                            <span className="text-xs font-mono text-slate-500">{signal.id}</span>
                        </div>
                        <h1 className="text-3xl font-black text-white tracking-tight">{signal.name}</h1>
                    </div>
                </div>

                <button
                    onClick={handleDelete}
                    className="p-3 bg-red-500/10 hover:bg-red-500/20 text-red-500 rounded-2xl transition-all border border-red-500/20"
                >
                    <Trash2 className="w-5 h-5" />
                </button>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Left Column: Live Status & Overrides */}
                <div className="lg:col-span-1 space-y-6">
                    <div className="glass-panel p-6 rounded-3xl border border-white/10 relative overflow-hidden group">
                        <div className="absolute top-0 right-0 p-4">
                            <div className={`flex items-center space-x-1.5 px-3 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider ${signal.mode === 'AUTO' ? 'bg-blue-500/20 text-blue-400' : 'bg-red-500/20 text-red-400'}`}>
                                <Zap className="w-3 h-3" />
                                {signal.mode}
                            </div>
                        </div>

                        <div className="flex flex-col items-center py-8">
                            <div className="bg-[#151515] p-4 rounded-full border-4 border-[#222] shadow-2xl mb-6">
                                <div className="flex flex-col space-y-3 p-3 bg-black rounded-3xl border border-white/5 shadow-inner">
                                    <div className={`w-12 h-12 rounded-full border-4 border-black/50 ${signal.status === 'RED' ? 'bg-red-500 shadow-[0_0_30px_rgba(239,68,68,0.6)]' : 'bg-red-900/20'}`}></div>
                                    <div className={`w-12 h-12 rounded-full border-4 border-black/50 ${signal.status === 'YELLOW' ? 'bg-yellow-500 shadow-[0_0_30px_rgba(234,179,8,0.6)]' : 'bg-yellow-900/20'}`}></div>
                                    <div className={`w-12 h-12 rounded-full border-4 border-black/50 ${signal.status === 'GREEN' ? 'bg-green-500 shadow-[0_0_30px_rgba(34,197,94,0.6)]' : 'bg-green-900/20'}`}></div>
                                </div>
                            </div>
                            <h2 className={`text-2xl font-black ${signal.status === 'GREEN' ? 'text-green-400' : signal.status === 'YELLOW' ? 'text-yellow-400' : 'text-red-400'}`}>
                                {signal.status} PHASE
                            </h2>
                            <p className="text-slate-500 text-sm mt-1">{signal.location}</p>
                        </div>

                        <div className="space-y-3">
                            <label className="text-[10px] font-bold text-slate-500 uppercase tracking-widest pl-1">Manual Override Control</label>
                            <div className="grid grid-cols-3 gap-2">
                                <button
                                    onClick={() => handleManualOverride(SignalStatus.RED)}
                                    className={`py-3 rounded-xl font-bold text-xs transition-all border ${signal.status === 'RED' && signal.mode === 'MANUAL' ? 'bg-red-500 text-white border-red-500 shadow-lg' : 'bg-white/5 text-slate-400 border-white/10 hover:bg-white/10'}`}
                                >
                                    RED
                                </button>
                                <button
                                    onClick={() => handleManualOverride(SignalStatus.YELLOW)}
                                    className={`py-3 rounded-xl font-bold text-xs transition-all border ${signal.status === 'YELLOW' && signal.mode === 'MANUAL' ? 'bg-yellow-500 text-black border-yellow-500 shadow-lg' : 'bg-white/5 text-slate-400 border-white/10 hover:bg-white/10'}`}
                                >
                                    YELLOW
                                </button>
                                <button
                                    onClick={() => handleManualOverride(SignalStatus.GREEN)}
                                    className={`py-3 rounded-xl font-bold text-xs transition-all border ${signal.status === 'GREEN' && signal.mode === 'MANUAL' ? 'bg-green-500 text-white border-green-500 shadow-lg' : 'bg-white/5 text-slate-400 border-white/10 hover:bg-white/10'}`}
                                >
                                    GREEN
                                </button>
                            </div>

                            {signal.mode === 'MANUAL' && (
                                <button
                                    onClick={handleReturnToAuto}
                                    className="w-full py-4 mt-2 bg-yellow-400 hover:bg-yellow-300 text-black font-black text-sm rounded-xl transition-all shadow-[0_0_20px_rgba(250,204,21,0.2)]"
                                >
                                    RESUME AUTO CYCLE
                                </button>
                            )}
                        </div>
                    </div>

                    <div className="bg-red-500/10 border border-red-500/20 rounded-3xl p-5 flex items-start space-x-4">
                        <AlertTriangle className="w-6 h-6 text-red-500 shrink-0 mt-1" />
                        <div>
                            <h4 className="text-red-500 font-bold text-sm">Emergency Protocol</h4>
                            <p className="text-[10px] text-red-400/80 leading-relaxed mt-1">Manual overrides are permanent and bypass detection logic until returned to AUTO mode. Use with extreme caution during peak hours.</p>
                        </div>
                    </div>
                </div>

                {/* Right Column: Configuration & Hardware */}
                <div className="lg:col-span-2 space-y-6">
                    <div className="glass-panel p-8 rounded-3xl border border-white/10">
                        <div className="flex items-center space-x-3 mb-8">
                            <div className="bg-white/10 p-2 rounded-xl text-slate-400">
                                <Clock className="w-5 h-5" />
                            </div>
                            <div>
                                <h3 className="text-xl font-bold text-white">Logic Timing Cycles</h3>
                                <p className="text-xs text-slate-400">Configure phase durations for AUTO mode</p>
                            </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
                            <div className="space-y-3">
                                <div className="flex justify-between items-center px-1">
                                    <label className="text-xs font-bold text-green-400 uppercase">Green Phase</label>
                                    <span className="text-xs font-mono text-slate-400">{green}s</span>
                                </div>
                                <input
                                    type="range" min="5" max="120" step="1"
                                    value={green} onChange={(e) => setGreen(parseInt(e.target.value))}
                                    className="w-full accent-green-500 h-1.5 bg-white/5 rounded-lg appearance-none cursor-pointer"
                                />
                            </div>
                            <div className="space-y-3">
                                <div className="flex justify-between items-center px-1">
                                    <label className="text-xs font-bold text-yellow-400 uppercase">Yellow Phase</label>
                                    <span className="text-xs font-mono text-slate-400">{yellow}s</span>
                                </div>
                                <input
                                    type="range" min="2" max="15" step="1"
                                    value={yellow} onChange={(e) => setYellow(parseInt(e.target.value))}
                                    className="w-full accent-yellow-500 h-1.5 bg-white/5 rounded-lg appearance-none cursor-pointer"
                                />
                            </div>
                            <div className="space-y-3">
                                <div className="flex justify-between items-center px-1">
                                    <label className="text-xs font-bold text-red-400 uppercase">Red Phase</label>
                                    <span className="text-xs font-mono text-slate-400">{red}s</span>
                                </div>
                                <input
                                    type="range" min="5" max="120" step="1"
                                    value={red} onChange={(e) => setRed(parseInt(e.target.value))}
                                    className="w-full accent-red-500 h-1.5 bg-white/5 rounded-lg appearance-none cursor-pointer"
                                />
                            </div>
                        </div>

                        <hr className="border-white/5 my-8" />

                        {/* Scheduled Override Rules */}
                        <div className="space-y-6 mb-8">
                            <div className="flex items-center justify-between">
                                <div className="flex items-center space-x-3">
                                    <div className="bg-white/10 p-2 rounded-xl text-slate-400">
                                        <Clock className="w-5 h-5" />
                                    </div>
                                    <div>
                                        <h3 className="text-xl font-bold text-white">Time-based Schedules</h3>
                                        <p className="text-xs text-slate-400">Set automatic status overrides for specific hours</p>
                                    </div>
                                </div>
                                <button
                                    onClick={handleAddScheduleRule}
                                    className="px-4 py-2 bg-white/5 hover:bg-white/10 text-white rounded-xl text-xs font-bold transition-all border border-white/10"
                                >
                                    + ADD RULE
                                </button>
                            </div>

                            <div className="space-y-3">
                                {schedule.map((rule, idx) => (
                                    <div key={idx} className="flex items-center space-x-4 bg-white/5 p-4 rounded-2xl border border-white/5 group relative">
                                        <div className="grid grid-cols-3 gap-4 flex-1">
                                            <div className="space-y-1">
                                                <label className="text-[10px] font-bold text-slate-500 uppercase tracking-widest pl-1">Start Time</label>
                                                <input
                                                    type="time"
                                                    value={rule[0]}
                                                    onChange={(e) => handleUpdateScheduleRule(idx, 0, e.target.value)}
                                                    className="w-full bg-black/40 border border-white/10 rounded-xl px-3 py-2 text-white text-sm outline-none focus:border-yellow-400 transition-all"
                                                />
                                            </div>
                                            <div className="space-y-1">
                                                <label className="text-[10px] font-bold text-slate-500 uppercase tracking-widest pl-1">End Time</label>
                                                <input
                                                    type="time"
                                                    value={rule[1]}
                                                    onChange={(e) => handleUpdateScheduleRule(idx, 1, e.target.value)}
                                                    className="w-full bg-black/40 border border-white/10 rounded-xl px-3 py-2 text-white text-sm outline-none focus:border-yellow-400 transition-all"
                                                />
                                            </div>
                                            <div className="space-y-1">
                                                <label className="text-[10px] font-bold text-slate-500 uppercase tracking-widest pl-1">Target Status</label>
                                                <select
                                                    value={rule[2]}
                                                    onChange={(e) => handleUpdateScheduleRule(idx, 2, e.target.value as SignalStatus)}
                                                    className="w-full bg-black/40 border border-white/10 rounded-xl px-3 py-2 text-white text-sm outline-none focus:border-yellow-400 transition-all appearance-none"
                                                >
                                                    <option value={SignalStatus.RED}>RED</option>
                                                    <option value={SignalStatus.YELLOW}>YELLOW</option>
                                                    <option value={SignalStatus.GREEN}>GREEN</option>
                                                </select>
                                            </div>
                                        </div>
                                        <button
                                            onClick={() => handleRemoveScheduleRule(idx)}
                                            className="p-2 text-slate-500 hover:text-red-500 transition-all"
                                        >
                                            <Trash2 className="w-4 h-4" />
                                        </button>
                                    </div>
                                ))}
                                {schedule.length === 0 && (
                                    <div className="text-center py-6 border-2 border-dashed border-white/5 rounded-2xl">
                                        <p className="text-xs text-slate-500">No scheduled rules defined. Signal will follow AUTO cycles.</p>
                                    </div>
                                )}
                            </div>
                        </div>

                        <hr className="border-white/5 my-8" />

                        <div className="flex items-center space-x-3 mb-6">
                            <div className="bg-white/10 p-2 rounded-xl text-slate-400">
                                <Cpu className="w-5 h-5" />
                            </div>
                            <div>
                                <h3 className="text-xl font-bold text-white">Hardware Integration</h3>
                                <p className="text-xs text-slate-400">Controller networking properties</p>
                            </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                            <div className="space-y-2">
                                <label className="text-xs font-bold text-slate-500 uppercase tracking-wider">Signal Name</label>
                                <div className="relative">
                                    <TrafficCone className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                                    <input
                                        type="text"
                                        value={name}
                                        onChange={(e) => setName(e.target.value)}
                                        className="w-full bg-white/5 border border-white/10 rounded-2xl pl-12 pr-4 py-4 text-white focus:border-yellow-400 outline-none transition-all"
                                    />
                                </div>
                            </div>
                            <div className="space-y-2">
                                <label className="text-xs font-bold text-slate-500 uppercase tracking-wider">ESP32 Device URL</label>
                                <div className="relative">
                                    <Cpu className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                                    <input
                                        type="text"
                                        placeholder="http://192.168.x.x"
                                        value={esp32Url}
                                        onChange={(e) => setEsp32Url(e.target.value)}
                                        className="w-full bg-white/5 border border-white/10 rounded-2xl pl-12 pr-4 py-4 text-white font-mono text-sm focus:border-yellow-400 outline-none transition-all"
                                    />
                                </div>
                            </div>
                        </div>

                        <div className="mt-10 flex justify-end">
                            <button
                                onClick={handleSaveSettings}
                                disabled={isSaving}
                                className="flex items-center px-10 py-4 bg-yellow-400 hover:bg-yellow-300 disabled:opacity-50 text-black font-black rounded-2xl transition-all shadow-[0_0_30px_rgba(250,204,21,0.2)]"
                            >
                                <Save className="w-5 h-5 mr-3" />
                                {isSaving ? 'SAVING...' : 'APPLY CONFIGURATION'}
                            </button>
                        </div>
                    </div>

                    <div className="p-8 bg-blue-500/5 border border-blue-500/10 rounded-3xl flex items-center justify-between">
                        <div className="flex items-center space-x-4">
                            <div className="p-3 bg-blue-500/20 rounded-2xl">
                                <MapPin className="w-6 h-6 text-blue-400" />
                            </div>
                            <div>
                                <h4 className="text-white font-bold">Geospatial Coordinates</h4>
                                <p className="text-xs text-slate-400 font-mono">{signal.coordinates.lat.toFixed(6)}, {signal.coordinates.lng.toFixed(6)}</p>
                            </div>
                        </div>
                        <p className="text-[10px] text-blue-400/50 uppercase font-black tracking-widest">Riyadh Zone 01</p>
                    </div>
                </div>
            </div>
        </div>
    );
};
