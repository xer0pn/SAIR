import React, { useState, useEffect } from 'react';
import { Bell, Eye, Shield, Save, Volume2, Cpu, VolumeX, BellOff, CheckCircle, XCircle, Video } from 'lucide-react';
import { toast } from 'react-toastify';
import {
  getSettings,
  saveSettings,
  requestNotificationPermission,
  getNotificationPermissionStatus,
  testSound,
  testNotification
} from '../utils/notifications';
import { getUsers, updateUserRole, UserProfile, createCamera } from '../services/api';
import { useAuth } from '../context/AuthContext';

export const Settings: React.FC = () => {
  const [settings, setSettings] = useState({
    notifications: true,
    soundAlerts: true,
    aiSensitivity: 85,
    autoArchive: false,
    darkMode: true
  });
  const [permissionStatus, setPermissionStatus] = useState<'granted' | 'denied' | 'default' | 'unsupported'>('default');

  // User Management State
  const { user } = useAuth();
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [loadingUsers, setLoadingUsers] = useState(false);

  // New Camera Form State
  const [newCameraName, setNewCameraName] = useState('');
  const [newCameraLocation, setNewCameraLocation] = useState('');
  const [newCameraLat, setNewCameraLat] = useState('24.7136'); // Default Riyadh
  const [newCameraLng, setNewCameraLng] = useState('46.6753');
  const [newCameraStreamUrl, setNewCameraStreamUrl] = useState('');
  const [isAddingCamera, setIsAddingCamera] = useState(false);

  useEffect(() => {
    const loadedSettings = getSettings();
    setSettings(loadedSettings);
    setPermissionStatus(getNotificationPermissionStatus());

    if (user?.role === 'admin') {
      fetchUsers();
    }
  }, [user]);

  const fetchUsers = async () => {
    try {
      setLoadingUsers(true);
      const data = await getUsers();
      setUsers(data);
    } catch (error) {
      console.error("Failed to fetch users:", error);
      toast.error("Failed to load user list");
    } finally {
      setLoadingUsers(false);
    }
  };

  const handleRoleChange = async (userId: string, newRole: string) => {
    try {
      await updateUserRole(userId, newRole);
      toast.success(`User role updated to ${newRole}`);
      fetchUsers(); // Refresh the list
    } catch (error) {
      console.error("Failed to update user role:", error);
      toast.error("Failed to update user role");
    }
  };

  const handleAddCamera = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCameraName || !newCameraLocation || !newCameraStreamUrl) {
      toast.error("Please fill all required camera fields");
      return;
    }

    try {
      setIsAddingCamera(true);
      await createCamera({
        name: newCameraName,
        location: newCameraLocation,
        latitude: parseFloat(newCameraLat),
        longitude: parseFloat(newCameraLng),
        stream_url: newCameraStreamUrl
      });
      toast.success("Camera added successfully");

      // Reset form
      setNewCameraName('');
      setNewCameraLocation('');
      setNewCameraStreamUrl('');
      // Leave lat/lng as is for convenience
    } catch (error) {
      console.error("Failed to add camera:", error);
      toast.error("Failed to add camera");
    } finally {
      setIsAddingCamera(false);
    }
  };

  const handleToggleNotifications = async () => {
    const newValue = !settings.notifications;

    if (newValue) {
      const granted = await requestNotificationPermission();
      setPermissionStatus(getNotificationPermissionStatus());

      if (!granted) {
        toast.error("Notification permission denied. Please enable in browser settings.", {
          position: "bottom-right",
          theme: "dark"
        });
        return;
      }
    }

    const newSettings = { ...settings, notifications: newValue };
    setSettings(newSettings);
    saveSettings(newSettings);
  };

  const handleToggleSound = () => {
    const newSettings = { ...settings, soundAlerts: !settings.soundAlerts };
    setSettings(newSettings);
    saveSettings(newSettings);
  };

  const handleSave = () => {
    saveSettings(settings);
    toast.success("System configurations saved successfully", {
      position: "bottom-right",
      theme: "dark"
    });
  };

  const handleTestSound = () => {
    testSound();
    toast.info("Playing test sound...", {
      position: "bottom-right",
      theme: "dark",
      autoClose: 2000
    });
  };

  const handleTestNotification = async () => {
    if (permissionStatus !== 'granted') {
      const granted = await requestNotificationPermission();
      setPermissionStatus(getNotificationPermissionStatus());
      if (!granted) {
        toast.error("Please enable notifications first", {
          position: "bottom-right",
          theme: "dark"
        });
        return;
      }
    }
    testNotification();
    toast.info("Test notification sent!", {
      position: "bottom-right",
      theme: "dark",
      autoClose: 2000
    });
  };

  const getPermissionBadge = () => {
    switch (permissionStatus) {
      case 'granted':
        return (
          <span className="flex items-center gap-1 text-xs text-green-400 bg-green-500/20 px-2 py-0.5 rounded-full border border-green-500/30">
            <CheckCircle className="w-3 h-3" /> Granted
          </span>
        );
      case 'denied':
        return (
          <span className="flex items-center gap-1 text-xs text-red-400 bg-red-500/20 px-2 py-0.5 rounded-full border border-red-500/30">
            <XCircle className="w-3 h-3" /> Blocked
          </span>
        );
      case 'unsupported':
        return (
          <span className="flex items-center gap-1 text-xs text-slate-400 bg-slate-500/20 px-2 py-0.5 rounded-full border border-slate-500/30">
            Unsupported
          </span>
        );
      default:
        return (
          <span className="flex items-center gap-1 text-xs text-yellow-400 bg-yellow-500/20 px-2 py-0.5 rounded-full border border-yellow-500/30">
            Not Requested
          </span>
        );
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8">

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
                <div className="absolute top-0 left-0 h-full bg-yellow-400 rounded-full shadow-[0_0_10px_#facc15]" style={{ width: `${settings.aiSensitivity}%` }}></div>
                <input
                  type="range"
                  min="50"
                  max="99"
                  value={settings.aiSensitivity}
                  onChange={(e) => setSettings({ ...settings, aiSensitivity: parseInt(e.target.value) })}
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
              <p className="text-sm text-slate-400">Traffic officers receive notifications for any road disruption, minor or major</p>
            </div>
          </div>

          <div className="space-y-4">
            <div className="flex items-center justify-between p-4 bg-white/5 rounded-xl border border-white/5 hover:bg-white/10 transition-colors">
              <div className="flex items-center">
                {settings.notifications ? <Bell className="w-5 h-5 text-green-400 mr-4" /> : <BellOff className="w-5 h-5 text-slate-400 mr-4" />}
                <div>
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-bold text-white">Push Notifications</p>
                    {getPermissionBadge()}
                  </div>
                  <p className="text-xs text-slate-500">Browser alerts for all road disruptions</p>
                </div>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input type="checkbox" checked={settings.notifications} onChange={handleToggleNotifications} className="sr-only peer" />
                <div className="w-12 h-7 bg-slate-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[4px] after:left-[4px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-yellow-400 shadow-inner"></div>
              </label>
            </div>

            <div className="flex items-center justify-between p-4 bg-white/5 rounded-xl border border-white/5 hover:bg-white/10 transition-colors">
              <div className="flex items-center">
                {settings.soundAlerts ? <Volume2 className="w-5 h-5 text-green-400 mr-4" /> : <VolumeX className="w-5 h-5 text-slate-400 mr-4" />}
                <div>
                  <p className="text-sm font-bold text-white">Sound Alerts</p>
                  <p className="text-xs text-slate-500">Audio alerts for HIGH and CRITICAL incidents</p>
                </div>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input type="checkbox" checked={settings.soundAlerts} onChange={handleToggleSound} className="sr-only peer" />
                <div className="w-12 h-7 bg-slate-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[4px] after:left-[4px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-yellow-400 shadow-inner"></div>
              </label>
            </div>

            <div className="flex gap-3 mt-4">
              <button
                onClick={handleTestNotification}
                disabled={!settings.notifications}
                className="flex-1 flex items-center justify-center gap-2 px-4 py-3 bg-blue-500/20 hover:bg-blue-500/30 disabled:bg-slate-700/50 disabled:text-slate-500 text-blue-400 disabled:text-slate-500 rounded-xl border border-blue-500/30 disabled:border-slate-600/30 transition-all font-bold text-sm"
              >
                <Bell className="w-4 h-4" />
                Test Notification
              </button>
              <button
                onClick={handleTestSound}
                disabled={!settings.soundAlerts}
                className="flex-1 flex items-center justify-center gap-2 px-4 py-3 bg-orange-500/20 hover:bg-orange-500/30 disabled:bg-slate-700/50 disabled:text-slate-500 text-orange-400 disabled:text-slate-500 rounded-xl border border-orange-500/30 disabled:border-slate-600/30 transition-all font-bold text-sm"
              >
                <Volume2 className="w-4 h-4" />
                Test Sound
              </button>
            </div>

            <div className="p-4 bg-blue-500/10 border border-blue-500/20 rounded-xl mt-4">
              <p className="text-xs text-blue-300/80 leading-relaxed">
                <strong>Notification Levels:</strong><br />
                • <span className="text-blue-400">LOW</span> - Minor disruptions (toast only)<br />
                • <span className="text-yellow-400">MEDIUM</span> - Standard incidents (toast)<br />
                • <span className="text-orange-400">HIGH</span> - Priority incidents (toast + sound)<br />
                • <span className="text-red-400">CRITICAL</span> - Major disruptions (toast + sound + push)
              </p>
            </div>
          </div>
        </div>

        {/* User Management (Admin Only) */}
        {user?.role === 'admin' && (
          <div className="glass-panel rounded-2xl p-8">
            <div className="flex items-center mb-8">
              <div className="p-3 bg-gradient-to-br from-blue-500/20 to-blue-600/5 rounded-xl mr-5 border border-blue-500/20 shadow-lg shadow-blue-500/10">
                <Shield className="w-8 h-8 text-blue-400" />
              </div>
              <div>
                <h3 className="text-xl font-bold text-white">User Management</h3>
                <p className="text-sm text-slate-400">Manage operator and admin access roles</p>
              </div>
            </div>

            <div className="overflow-x-auto">
              {loadingUsers ? (
                <div className="text-center py-4 text-slate-400">Loading users...</div>
              ) : (
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-white/10">
                      <th className="p-3 text-sm font-semibold text-slate-300">Name</th>
                      <th className="p-3 text-sm font-semibold text-slate-300">Email</th>
                      <th className="p-3 text-sm font-semibold text-slate-300">Role</th>
                      <th className="p-3 text-sm font-semibold text-slate-300">Created</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((u) => (
                      <tr key={u.id} className="border-b border-white/5 hover:bg-white/5 transition-colors">
                        <td className="p-3 text-sm text-white">{u.full_name || 'N/A'}</td>
                        <td className="p-3 text-sm text-slate-300">{u.email || 'N/A'}</td>
                        <td className="p-3 text-sm">
                          <select
                            value={u.role}
                            onChange={(e) => handleRoleChange(u.id, e.target.value)}
                            disabled={u.id === user.id} // Prevent admin from demoting themselves here
                            className="bg-slate-800 border border-slate-700 text-white text-sm rounded-lg focus:ring-blue-500 focus:border-blue-500 block w-full p-2 disabled:opacity-50"
                          >
                            <option value="operator">Operator</option>
                            <option value="admin">Admin</option>
                          </select>
                        </td>
                        <td className="p-3 text-sm text-slate-400">
                          {u.created_at ? new Date(u.created_at).toLocaleDateString() : 'Unknown'}
                        </td>
                      </tr>
                    ))}
                    {users.length === 0 && (
                      <tr>
                        <td colSpan={4} className="p-4 text-center text-slate-400">No users found.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        )}

        {/* Camera & Streams Management (Admin Only) */}
        {user?.role === 'admin' && (
          <div className="glass-panel rounded-2xl p-8">
            <div className="flex items-center mb-8">
              <div className="p-3 bg-gradient-to-br from-purple-500/20 to-purple-600/5 rounded-xl mr-5 border border-purple-500/20 shadow-lg shadow-purple-500/10">
                <Video className="w-8 h-8 text-purple-400" />
              </div>
              <div>
                <h3 className="text-xl font-bold text-white">Cameras & Streams</h3>
                <p className="text-sm text-slate-400">Add dynamic camera streams (RTSP or local .mp4)</p>
              </div>
            </div>

            <form onSubmit={handleAddCamera} className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-slate-300 mb-1">Camera Name *</label>
                  <input
                    type="text"
                    required
                    value={newCameraName}
                    onChange={(e) => setNewCameraName(e.target.value)}
                    placeholder="e.g. King Fahd Rd Cam 1"
                    className="bg-white/5 border border-white/10 rounded-lg px-4 py-2 w-full text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-500/50"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-300 mb-1">Location Details *</label>
                  <input
                    type="text"
                    required
                    value={newCameraLocation}
                    onChange={(e) => setNewCameraLocation(e.target.value)}
                    placeholder="e.g. Intersection of Olaya & Tahlia"
                    className="bg-white/5 border border-white/10 rounded-lg px-4 py-2 w-full text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-500/50"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-slate-300 mb-1">Latitude</label>
                  <input
                    type="text"
                    value={newCameraLat}
                    onChange={(e) => setNewCameraLat(e.target.value)}
                    placeholder="24.7136"
                    className="bg-white/5 border border-white/10 rounded-lg px-4 py-2 w-full text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-500/50"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-300 mb-1">Longitude</label>
                  <input
                    type="text"
                    value={newCameraLng}
                    onChange={(e) => setNewCameraLng(e.target.value)}
                    placeholder="46.6753"
                    className="bg-white/5 border border-white/10 rounded-lg px-4 py-2 w-full text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-500/50"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-300 mb-1">Stream URL *</label>
                <input
                  type="text"
                  required
                  value={newCameraStreamUrl}
                  onChange={(e) => setNewCameraStreamUrl(e.target.value)}
                  placeholder="e.g. http://localhost:5173/test_videos/cars7.mp4 or rtsp://..."
                  className="bg-white/5 border border-white/10 rounded-lg px-4 py-2 w-full text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-purple-500/50"
                />
                <p className="text-xs text-slate-500 mt-2">
                  To stream a local test video safely, place the video file in `tests/test_videos/` and use the Vite URL, e.g. `http://localhost:5173/test_videos/file.mp4`.
                </p>
              </div>

              <div className="pt-2">
                <button
                  type="submit"
                  disabled={isAddingCamera}
                  className="w-full flex items-center justify-center px-4 py-3 bg-purple-500 hover:bg-purple-600 disabled:bg-slate-700 text-white font-bold rounded-xl transition-colors shadow-lg shadow-purple-500/30"
                >
                  {isAddingCamera ? 'Adding Camera...' : 'Add Camera Stream'}
                </button>
              </div>
            </form>
          </div>
        )}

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