import React, { useState } from 'react';
import { Bell, Eye, Shield, Save, Volume2, Cpu } from 'lucide-react';
import { toast } from 'react-toastify';

export const Settings: React.FC = () => {
  const [settings, setSettings] = useState({
    notifications: true,
    soundAlerts: true,
    aiSensitivity: 85,
    autoArchive: false,
    darkMode: true
  });

  const handleSave = () => {
    toast.success("System configurations saved successfully", {
      position: "bottom-right",
      theme: "dark"
    });
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div>
        <h2 className="text-2xl font-bold text-white tracking-wide">System Configuration</h2>
        <p className="text-slate-400 text-sm">Manage AI parameters and alert preferences</p>
      </div>

      <div className="grid grid-cols-1 gap-6">
        
        {/* AI Configuration */}
        <div className="glass-panel rounded-2xl p-8 relative overflow-hidden">
          <div className="absolute top-0 right-0 w-32 h-32 bg-yellow-500/10 rounded-full blur-3xl -mr-10 -mt-10 pointer-events-none"></div>
          
          <div className="flex items-center mb-8 relative z-10">
            <div className="p-3 bg-gradient-to-br from-yellow-500/20 to-yellow-600/5 rounded-xl mr-5 border border-yellow-500/20 shadow-lg shadow-yellow-500/10">
              <Cpu className="w-8 h-8 text-yellow-400" />
            </div>
            <div>
              <h3 className="text-xl font-bold text-white">AI Detection Parameters</h3>
              <p className="text-sm text-slate-400">Configure YOLOv8 confidence thresholds and sensitivity</p>
            </div>
          </div>
          
          <div className="space-y-8 relative z-10">
            <div>
              <div className="flex justify-between mb-4">
                <label className="text-sm font-bold text-slate-300">Confidence Threshold</label>
                <span className="text-sm font-mono text-yellow-400 bg-yellow-500/10 px-2 py-1 rounded border border-yellow-500/20">{settings.aiSensitivity}%</span>
              </div>
              <div className="relative h-2 bg-slate-700/50 rounded-full overflow-hidden">
                 <div className="absolute top-0 left-0 h-full bg-yellow-400 rounded-full shadow-[0_0_10px_#facc15]" style={{width: `${settings.aiSensitivity}%`}}></div>
                 <input 
                  type="range" 
                  min="50" 
                  max="99" 
                  value={settings.aiSensitivity}
                  onChange={(e) => setSettings({...settings, aiSensitivity: parseInt(e.target.value)})}
                  className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                />
              </div>
              <p className="text-xs text-slate-500 mt-3 flex items-center">
                 <span className="w-1.5 h-1.5 rounded-full bg-yellow-500 mr-2"></span>
                 Lower values increase sensitivity but may cause false positives in rain/snow conditions.
              </p>
            </div>
          </div>
        </div>

        {/* Notifications */}
        <div className="glass-panel rounded-2xl p-8">
          <div className="flex items-center mb-8">
             <div className="p-3 bg-gradient-to-br from-slate-500/20 to-slate-600/5 rounded-xl mr-5 border border-slate-500/20 shadow-lg shadow-slate-500/10">
              <Bell className="w-8 h-8 text-slate-200" />
            </div>
            <div>
              <h3 className="text-xl font-bold text-white">Alerts & Notifications</h3>
              <p className="text-sm text-slate-400">Manage how you receive incident updates</p>
            </div>
          </div>

          <div className="space-y-4">
            <div className="flex items-center justify-between p-4 bg-white/5 rounded-xl border border-white/5 hover:bg-white/10 transition-colors">
              <div className="flex items-center">
                <Shield className="w-5 h-5 text-slate-400 mr-4" />
                <div>
                  <p className="text-sm font-bold text-white">Push Notifications</p>
                  <p className="text-xs text-slate-500">Browser alerts for critical incidents</p>
                </div>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input type="checkbox" checked={settings.notifications} onChange={() => setSettings(s => ({...s, notifications: !s.notifications}))} className="sr-only peer" />
                <div className="w-12 h-7 bg-slate-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[4px] after:left-[4px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-yellow-400 shadow-inner"></div>
              </label>
            </div>

            <div className="flex items-center justify-between p-4 bg-white/5 rounded-xl border border-white/5 hover:bg-white/10 transition-colors">
              <div className="flex items-center">
                <Volume2 className="w-5 h-5 text-slate-400 mr-4" />
                <div>
                  <p className="text-sm font-bold text-white">Sound Alerts</p>
                  <p className="text-xs text-slate-500">Play alarm sound on high severity events</p>
                </div>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input type="checkbox" checked={settings.soundAlerts} onChange={() => setSettings(s => ({...s, soundAlerts: !s.soundAlerts}))} className="sr-only peer" />
                <div className="w-12 h-7 bg-slate-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[4px] after:left-[4px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-yellow-400 shadow-inner"></div>
              </label>
            </div>
          </div>
        </div>
      </div>

      <div className="flex justify-end pt-4">
        <button 
          onClick={handleSave}
          className="flex items-center px-8 py-3 bg-gradient-to-r from-yellow-500 to-yellow-400 hover:from-yellow-400 hover:to-yellow-300 text-black font-bold rounded-xl transition-all shadow-lg shadow-yellow-500/30 transform hover:-translate-y-0.5 border border-yellow-400/20"
        >
          <Save className="w-5 h-5 mr-2" />
          Save Configurations
        </button>
      </div>
    </div>
  );
};