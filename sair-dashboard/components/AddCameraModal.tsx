import React, { useState, useRef, useEffect, useCallback } from 'react';
import { X, Save, MapPin, Video, Globe, Link as LinkIcon, AlertCircle, CheckCircle2, Loader2, ChevronRight, Layers, Trash2, Undo2, Plus } from 'lucide-react';
import { Camera, CameraStatus } from '../types';
import { toast } from 'react-toastify';
import { validateStreamUrl, saveCameraLanes, getCameraSnapshotUrl, LaneConfig } from '../services/api';

interface AddCameraModalProps {
  onClose: () => void;
  onSave: (camera: Camera) => void;
}

const LANE_COLORS = [
  '#3b82f6', // blue
  '#f59e0b', // amber
  '#10b981', // green
  '#ef4444', // red
  '#8b5cf6', // purple
  '#ec4899', // pink
];

interface DrawingLane {
  points: [number, number][];
  color: string;
  name: string;
  closed: boolean;
}

export const AddCameraModal: React.FC<AddCameraModalProps> = ({ onClose, onSave }) => {
  const [step, setStep] = useState<1 | 2>(1);

  // Step 1 state
  const [name, setName] = useState('');
  const [location, setLocation] = useState('');
  const [lat, setLat] = useState('');
  const [lng, setLng] = useState('');
  const [feedUrl, setFeedUrl] = useState('');
  const [isValidating, setIsValidating] = useState(false);
  const [validationResult, setValidationResult] = useState<{ valid: boolean; message: string } | null>(null);
  const [savedCamera, setSavedCamera] = useState<Camera | null>(null);

  // Step 2 state
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [snapshotLoaded, setSnapshotLoaded] = useState(false);
  const [snapshotError, setSnapshotError] = useState(false);
  const [snapshotImg, setSnapshotImg] = useState<HTMLImageElement | null>(null);
  const [lanes, setLanes] = useState<DrawingLane[]>([]);
  const [activeLaneIdx, setActiveLaneIdx] = useState(0);
  const [isSavingLanes, setIsSavingLanes] = useState(false);
  const [canvasSize, setCanvasSize] = useState({ w: 800, h: 450 });

  // ─── Step 1 handlers ─────────────────────────────────────────────────────

  const handleValidate = async () => {
    if (!feedUrl) return;
    setIsValidating(true);
    setValidationResult(null);
    try {
      const result = await validateStreamUrl(feedUrl);
      setValidationResult({ valid: result.valid, message: result.message });
      if (result.valid) toast.success('Stream is valid and accessible');
      else toast.error(`Stream validation failed: ${result.message}`);
    } catch {
      setValidationResult({ valid: false, message: 'Failed to reach validation service' });
      toast.error('Validation service error');
    } finally {
      setIsValidating(false);
    }
  };

  const handleStep1Submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name || !location || !lat || !lng || !feedUrl) {
      toast.error('All fields are required');
      return;
    }
    const newCamera: Camera = {
      id: `CAM-${Math.floor(Math.random() * 10000)}`,
      name,
      location,
      status: CameraStatus.ONLINE,
      coordinates: { lat: parseFloat(lat), lng: parseFloat(lng) },
      feedUrl,
    };
    setSavedCamera(newCamera);
    onSave(newCamera);
    setStep(2);
  };

  // ─── Step 2: load snapshot ────────────────────────────────────────────────

  useEffect(() => {
    if (step !== 2 || !savedCamera) return;

    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      setSnapshotImg(img);
      setSnapshotLoaded(true);
      // Init first lane
      setLanes([{ points: [], color: LANE_COLORS[0], name: 'Lane 1', closed: false }]);
    };
    img.onerror = () => setSnapshotError(true);
    img.src = `${getCameraSnapshotUrl(savedCamera.id)}?t=${Date.now()}`;
  }, [step, savedCamera]);

  // ─── Canvas draw ──────────────────────────────────────────────────────────

  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d')!;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Draw snapshot background
    if (snapshotImg) {
      ctx.drawImage(snapshotImg, 0, 0, canvas.width, canvas.height);
    } else {
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }

    // Draw each lane
    lanes.forEach((lane, lIdx) => {
      if (lane.points.length === 0) return;
      const isActive = lIdx === activeLaneIdx;
      const color = lane.color;

      ctx.save();

      // Fill closed polygon
      if (lane.closed && lane.points.length >= 3) {
        ctx.beginPath();
        ctx.moveTo(lane.points[0][0], lane.points[0][1]);
        lane.points.slice(1).forEach(([x, y]) => ctx.lineTo(x, y));
        ctx.closePath();
        ctx.fillStyle = color + '40'; // 25% alpha
        ctx.fill();
        ctx.strokeStyle = color;
        ctx.lineWidth = isActive ? 2.5 : 1.5;
        ctx.stroke();

        // Lane name label in centroid
        const cx = lane.points.reduce((s, p) => s + p[0], 0) / lane.points.length;
        const cy = lane.points.reduce((s, p) => s + p[1], 0) / lane.points.length;
        ctx.font = 'bold 14px sans-serif';
        ctx.fillStyle = '#fff';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(lane.name, cx, cy);
      } else {
        // Draw open polyline
        ctx.beginPath();
        ctx.moveTo(lane.points[0][0], lane.points[0][1]);
        lane.points.slice(1).forEach(([x, y]) => ctx.lineTo(x, y));
        ctx.strokeStyle = color;
        ctx.lineWidth = isActive ? 2.5 : 1.5;
        ctx.setLineDash([6, 3]);
        ctx.stroke();
        ctx.setLineDash([]);
      }

      // Draw points as dots
      lane.points.forEach(([x, y], pIdx) => {
        ctx.beginPath();
        ctx.arc(x, y, isActive ? 6 : 4, 0, Math.PI * 2);
        ctx.fillStyle = pIdx === 0 ? '#fff' : color;
        ctx.fill();
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        ctx.stroke();
      });

      ctx.restore();
    });
  }, [lanes, activeLaneIdx, snapshotImg]);

  useEffect(() => { draw(); }, [draw]);

  useEffect(() => {
    if (!snapshotImg) return;
    const ratio = snapshotImg.naturalWidth / snapshotImg.naturalHeight;
    const maxW = Math.min(snapshotImg.naturalWidth, 860);
    setCanvasSize({ w: maxW, h: Math.round(maxW / ratio) });
  }, [snapshotImg]);

  // ─── Canvas click: add point ──────────────────────────────────────────────

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    const x = Math.round((e.clientX - rect.left) * scaleX);
    const y = Math.round((e.clientY - rect.top) * scaleY);

    setLanes(prev => {
      const updated = [...prev];
      const lane = { ...updated[activeLaneIdx] };
      if (lane.closed) return prev; // lane already done

      // Double-click or click near first point → close polygon
      const firstPt = lane.points[0];
      const isNearFirst = firstPt && lane.points.length >= 3 &&
        Math.hypot(x - firstPt[0], y - firstPt[1]) < 15;

      if (isNearFirst) {
        lane.closed = true;
      } else {
        lane.points = [...lane.points, [x, y]];
      }
      updated[activeLaneIdx] = lane;
      return updated;
    });
  };

  const handleCanvasDblClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    e.preventDefault();
    setLanes(prev => {
      const updated = [...prev];
      const lane = { ...updated[activeLaneIdx] };
      if (lane.points.length >= 3) lane.closed = true;
      updated[activeLaneIdx] = lane;
      return updated;
    });
  };

  // ─── Lane controls ────────────────────────────────────────────────────────

  const addLane = () => {
    const idx = lanes.length;
    if (idx >= LANE_COLORS.length) { toast.warn('Maximum 6 lanes'); return; }
    const newLane: DrawingLane = {
      points: [],
      color: LANE_COLORS[idx],
      name: `Lane ${idx + 1}`,
      closed: false,
    };
    setLanes(prev => [...prev, newLane]);
    setActiveLaneIdx(idx);
  };

  const removeLane = (idx: number) => {
    setLanes(prev => {
      const updated = prev.filter((_, i) => i !== idx).map((l, i) => ({ ...l, name: `Lane ${i + 1}` }));
      return updated;
    });
    setActiveLaneIdx(prev => Math.max(0, prev > idx ? prev - 1 : prev));
  };

  const undoPoint = () => {
    setLanes(prev => {
      const updated = [...prev];
      const lane = { ...updated[activeLaneIdx] };
      if (lane.closed) { lane.closed = false; }
      else { lane.points = lane.points.slice(0, -1); }
      updated[activeLaneIdx] = lane;
      return updated;
    });
  };

  // ─── Save lanes ───────────────────────────────────────────────────────────

  const handleSaveLanes = async () => {
    if (!savedCamera) return;
    const closedLanes = lanes.filter(l => l.closed && l.points.length >= 3);
    if (closedLanes.length === 0) { toast.warn('Draw at least one lane first'); return; }

    setIsSavingLanes(true);
    try {
      const payload: LaneConfig[] = closedLanes.map((l, i) => ({
        lane_index: i,
        name: l.name,
        color: l.color,
        points: l.points,
      }));
      await saveCameraLanes(savedCamera.id, payload);
      toast.success(`${closedLanes.length} lane(s) saved`);
      onClose();
    } catch {
      toast.error('Failed to save lanes');
    } finally {
      setIsSavingLanes(false);
    }
  };

  // ─── Render ───────────────────────────────────────────────────────────────

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div className={`glass-card rounded-3xl p-8 relative ring-1 ring-white/10 shadow-2xl ${step === 2 ? 'w-full max-w-5xl' : 'w-full max-w-lg'}`}>

        {/* Header */}
        <div className="flex justify-between items-center mb-6">
          <div>
            <h2 className="text-xl font-bold text-white">
              {step === 1 ? 'Connect New Camera' : 'Configure Lanes'}
            </h2>
            <p className="text-slate-400 text-xs mt-1">
              {step === 1
                ? 'Step 1 of 2 — Camera details'
                : 'Step 2 of 2 — Click on the frame to draw lane boundaries'}
            </p>
          </div>
          <div className="flex items-center gap-3">
            {/* Step indicators */}
            <div className="flex gap-1.5">
              <div className={`w-2 h-2 rounded-full ${step === 1 ? 'bg-yellow-400' : 'bg-yellow-400/40'}`} />
              <div className={`w-2 h-2 rounded-full ${step === 2 ? 'bg-yellow-400' : 'bg-white/20'}`} />
            </div>
            <button onClick={onClose} className="p-2 hover:bg-white/10 rounded-full transition-colors text-slate-400 hover:text-white">
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* ── STEP 1 ── */}
        {step === 1 && (
          <form onSubmit={handleStep1Submit} className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div className="space-y-2">
                <label className="text-xs font-bold text-slate-400 uppercase">Camera Name</label>
                <div className="relative">
                  <Video className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input type="text" value={name} onChange={e => setName(e.target.value)}
                    className="w-full bg-black/40 border border-white/10 rounded-xl py-3 pl-10 pr-4 text-sm text-white focus:ring-2 focus:ring-yellow-400/50 outline-none transition-all"
                    placeholder="e.g. King Fahd Rd - Unit 04" />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-xs font-bold text-slate-400 uppercase">Location</label>
                <div className="relative">
                  <MapPin className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input type="text" value={location} onChange={e => setLocation(e.target.value)}
                    className="w-full bg-black/40 border border-white/10 rounded-xl py-3 pl-10 pr-4 text-sm text-white focus:ring-2 focus:ring-yellow-400/50 outline-none transition-all"
                    placeholder="e.g. Near Kingdom Centre" />
                </div>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-5">
              <div className="space-y-2">
                <label className="text-xs font-bold text-slate-400 uppercase">Latitude</label>
                <div className="relative">
                  <Globe className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input type="number" step="any" value={lat} onChange={e => setLat(e.target.value)}
                    className="w-full bg-black/40 border border-white/10 rounded-xl py-3 pl-10 pr-4 text-sm text-white focus:ring-2 focus:ring-yellow-400/50 outline-none transition-all"
                    placeholder="24.7136" />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-xs font-bold text-slate-400 uppercase">Longitude</label>
                <div className="relative">
                  <Globe className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input type="number" step="any" value={lng} onChange={e => setLng(e.target.value)}
                    className="w-full bg-black/40 border border-white/10 rounded-xl py-3 pl-10 pr-4 text-sm text-white focus:ring-2 focus:ring-yellow-400/50 outline-none transition-all"
                    placeholder="46.6753" />
                </div>
              </div>
            </div>
            <div className="space-y-2">
              <label className="text-xs font-bold text-slate-400 uppercase">Stream URL (HTTP or RTSP)</label>
              <div className="flex gap-2">
                <div className="relative flex-1">
                  <LinkIcon className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input type="text" value={feedUrl}
                    onChange={e => { setFeedUrl(e.target.value); setValidationResult(null); }}
                    className={`w-full bg-black/40 border rounded-xl py-3 pl-10 pr-4 text-sm text-white focus:ring-2 outline-none transition-all ${validationResult
                      ? (validationResult.valid ? 'border-green-500/50 focus:ring-green-400/50' : 'border-red-500/50 focus:ring-red-400/50')
                      : 'border-white/10 focus:ring-yellow-400/50'}`}
                    placeholder="rtsp://admin:pass@ip:554/stream" />
                </div>
                <button type="button" onClick={handleValidate} disabled={isValidating || !feedUrl}
                  className="px-4 bg-white/5 hover:bg-white/10 text-white rounded-xl text-xs font-bold border border-white/10 transition-all disabled:opacity-50 flex items-center gap-2">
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
            <button type="submit"
              className="w-full mt-4 bg-yellow-400 hover:bg-yellow-300 text-black font-bold py-4 rounded-xl transition-all shadow-lg shadow-yellow-400/20 flex items-center justify-center gap-2 group">
              Next — Configure Lanes
              <ChevronRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
            </button>
          </form>
        )}

        {/* ── STEP 2 ── */}
        {step === 2 && (
          <div className="flex gap-6">
            {/* Canvas */}
            <div className="flex-1 min-w-0">
              <div className="relative rounded-xl overflow-hidden border border-white/10 bg-slate-900">
                {!snapshotLoaded && !snapshotError && (
                  <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 text-slate-400">
                    <Loader2 className="w-8 h-8 animate-spin" />
                    <span className="text-sm">Loading camera frame…</span>
                  </div>
                )}
                {snapshotError && (
                  <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 text-slate-500">
                    <AlertCircle className="w-8 h-8" />
                    <span className="text-sm">Could not load frame — stream may be offline</span>
                    <span className="text-xs">You can still draw lanes manually on the blank canvas</span>
                  </div>
                )}
                <canvas
                  ref={canvasRef}
                  width={canvasSize.w}
                  height={canvasSize.h}
                  onClick={handleCanvasClick}
                  onDoubleClick={handleCanvasDblClick}
                  className="w-full cursor-crosshair"
                  style={{ display: 'block' }}
                />
              </div>
              <p className="text-slate-500 text-xs mt-2">
                Click to add points • Double-click or click near first point to close a lane
              </p>
            </div>

            {/* Controls sidebar */}
            <div className="w-56 flex-shrink-0 flex flex-col gap-4">
              {/* Lane list */}
              <div className="space-y-2">
                <p className="text-xs font-bold text-slate-400 uppercase flex items-center gap-1.5">
                  <Layers className="w-3.5 h-3.5" /> Lanes
                </p>
                {lanes.map((lane, idx) => (
                  <button key={idx} onClick={() => !lane.closed && setActiveLaneIdx(idx)}
                    className={`w-full flex items-center gap-2 px-3 py-2.5 rounded-xl text-sm transition-all border ${activeLaneIdx === idx
                      ? 'border-white/20 bg-white/10 text-white'
                      : 'border-white/5 bg-white/5 text-slate-400 hover:bg-white/8'}`}>
                    <span className="w-3 h-3 rounded-full flex-shrink-0" style={{ background: lane.color }} />
                    <span className="flex-1 text-left truncate">{lane.name}</span>
                    {lane.closed && <CheckCircle2 className="w-3.5 h-3.5 text-green-400 flex-shrink-0" />}
                    <button onClick={e => { e.stopPropagation(); removeLane(idx); }}
                      className="p-0.5 hover:text-red-400 transition-colors text-slate-600">
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </button>
                ))}
                <button onClick={addLane}
                  className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-xs text-slate-400 border border-dashed border-white/10 hover:border-white/20 hover:text-white transition-all">
                  <Plus className="w-3.5 h-3.5" /> Add Lane
                </button>
              </div>

              {/* Actions */}
              <div className="space-y-2 mt-auto">
                <button onClick={undoPoint}
                  className="w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl text-sm text-slate-300 border border-white/10 hover:bg-white/10 transition-all">
                  <Undo2 className="w-4 h-4" /> Undo
                </button>
                <button onClick={handleSaveLanes} disabled={isSavingLanes}
                  className="w-full flex items-center justify-center gap-2 px-3 py-3 rounded-xl text-sm font-bold bg-yellow-400 hover:bg-yellow-300 text-black transition-all disabled:opacity-50">
                  {isSavingLanes ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                  Save Lanes
                </button>
                <button onClick={onClose}
                  className="w-full px-3 py-2 rounded-xl text-xs text-slate-500 hover:text-slate-300 transition-colors text-center">
                  Skip for now
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
