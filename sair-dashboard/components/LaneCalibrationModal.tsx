import React, { useState, useRef, useEffect, useCallback } from 'react';
import { X, Save, Layers, Trash2, Undo2, Plus, CheckCircle2, AlertCircle, Loader2, Pencil, RotateCcw } from 'lucide-react';
import { toast } from 'react-toastify';
import { saveCameraLanes, getCameraLanes, LaneConfig } from '../services/api';

interface LaneCalibrationModalProps {
  cameraId: string;
  snapshotUrl: string;
  onClose: () => void;
}

const LANE_COLORS = ['#3b82f6', '#f59e0b', '#10b981', '#ef4444', '#8b5cf6', '#ec4899'];

interface DrawingLane {
  points: [number, number][];
  color: string;
  name: string;
  closed: boolean;
}

export const LaneCalibrationModal: React.FC<LaneCalibrationModalProps> = ({ cameraId, snapshotUrl, onClose }) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [snapshotImg, setSnapshotImg] = useState<HTMLImageElement | null>(null);
  const [snapshotError, setSnapshotError] = useState(false);
  const [lanes, setLanes] = useState<DrawingLane[]>([]);
  const [activeLaneIdx, setActiveLaneIdx] = useState(0);
  const [canvasSize, setCanvasSize] = useState({ w: 860, h: 484 });
  const [isSaving, setIsSaving] = useState(false);
  const [isLoading, setIsLoading] = useState(true);

  // Load snapshot + existing lane configs
  useEffect(() => {
    let canvasW = 860, canvasH = 484;

    const loadLanes = (w: number, h: number) => {
      getCameraLanes(cameraId).then(existing => {
        if (existing.length > 0) {
          setLanes(existing.map(l => {
            const rawPts = l.points as [number, number][];
            // Detect normalized (0-1) vs legacy pixel coords
            const isNormalized = rawPts.every(([x, y]) => x <= 1.0 && y <= 1.0);
            const pts: [number, number][] = isNormalized
              ? rawPts.map(([x, y]) => [Math.round(x * w), Math.round(y * h)])
              : rawPts; // legacy pixel coords — use as-is
            return { points: pts, color: l.color, name: l.name, closed: true };
          }));
        } else {
          setLanes([{ points: [], color: LANE_COLORS[0], name: 'Lane 1', closed: false }]);
        }
      }).catch(() => {
        setLanes([{ points: [], color: LANE_COLORS[0], name: 'Lane 1', closed: false }]);
      });
    };

    // Load snapshot
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      setSnapshotImg(img);
      const ratio = img.naturalWidth / img.naturalHeight;
      canvasW = Math.min(img.naturalWidth, 860);
      canvasH = Math.round(canvasW / ratio);
      setCanvasSize({ w: canvasW, h: canvasH });
      setIsLoading(false);
      loadLanes(canvasW, canvasH);
    };
    img.onerror = () => {
      setSnapshotError(true);
      setIsLoading(false);
      loadLanes(canvasW, canvasH);
    };
    img.src = `${snapshotUrl}?t=${Date.now()}`;
  }, [cameraId, snapshotUrl]);

  // Draw canvas
  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d')!;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (snapshotImg) {
      ctx.drawImage(snapshotImg, 0, 0, canvas.width, canvas.height);
    } else {
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }

    lanes.forEach((lane, lIdx) => {
      if (lane.points.length === 0) return;
      const isActive = lIdx === activeLaneIdx;

      ctx.save();
      if (lane.closed && lane.points.length >= 3) {
        ctx.beginPath();
        ctx.moveTo(lane.points[0][0], lane.points[0][1]);
        lane.points.slice(1).forEach(([x, y]) => ctx.lineTo(x, y));
        ctx.closePath();
        ctx.fillStyle = lane.color + '40';
        ctx.fill();
        ctx.strokeStyle = lane.color;
        ctx.lineWidth = isActive ? 2.5 : 1.5;
        ctx.stroke();

        const cx = lane.points.reduce((s, p) => s + p[0], 0) / lane.points.length;
        const cy = lane.points.reduce((s, p) => s + p[1], 0) / lane.points.length;
        ctx.font = 'bold 14px sans-serif';
        ctx.fillStyle = '#fff';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(lane.name, cx, cy);
      } else {
        ctx.beginPath();
        ctx.moveTo(lane.points[0][0], lane.points[0][1]);
        lane.points.slice(1).forEach(([x, y]) => ctx.lineTo(x, y));
        ctx.strokeStyle = lane.color;
        ctx.lineWidth = isActive ? 2.5 : 1.5;
        ctx.setLineDash([6, 3]);
        ctx.stroke();
        ctx.setLineDash([]);
      }

      lane.points.forEach(([x, y], pIdx) => {
        ctx.beginPath();
        ctx.arc(x, y, isActive ? 6 : 4, 0, Math.PI * 2);
        ctx.fillStyle = pIdx === 0 ? '#fff' : lane.color;
        ctx.fill();
        ctx.strokeStyle = lane.color;
        ctx.lineWidth = 2;
        ctx.stroke();
      });
      ctx.restore();
    });
  }, [lanes, activeLaneIdx, snapshotImg]);

  useEffect(() => { draw(); }, [draw]);

  const REQUIRED_POINTS = 4;

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const x = Math.round((e.clientX - rect.left) * (canvas.width / rect.width));
    const y = Math.round((e.clientY - rect.top) * (canvas.height / rect.height));

    setLanes(prev => {
      const updated = [...prev];
      const lane = { ...updated[activeLaneIdx] };
      if (lane.closed) return prev;
      const newPoints = [...lane.points, [x, y]] as [number, number][];
      if (newPoints.length >= REQUIRED_POINTS) {
        lane.points = newPoints.slice(0, REQUIRED_POINTS);
        lane.closed = true;
      } else {
        lane.points = newPoints;
      }
      updated[activeLaneIdx] = lane;
      return updated;
    });
  };

  const handleDblClick = (e: React.MouseEvent) => {
    e.preventDefault();
  };

  const addLane = () => {
    if (lanes.length >= LANE_COLORS.length) { toast.warn('Maximum 6 lanes'); return; }
    const idx = lanes.length;
    setLanes(prev => [...prev, { points: [], color: LANE_COLORS[idx], name: `Lane ${idx + 1}`, closed: false }]);
    setActiveLaneIdx(idx);
  };

  const removeLane = (idx: number) => {
    if (lanes.length === 1) {
      // Reset instead of removing the last lane
      setLanes([{ points: [], color: LANE_COLORS[0], name: 'Lane 1', closed: false }]);
      setActiveLaneIdx(0);
      return;
    }
    setLanes(prev => prev.filter((_, i) => i !== idx).map((l, i) => ({ ...l, color: LANE_COLORS[i], name: `Lane ${i + 1}` })));
    setActiveLaneIdx(prev => Math.max(0, prev >= idx ? prev - 1 : prev));
  };

  const redrawLane = (idx: number) => {
    setLanes(prev => {
      const updated = [...prev];
      updated[idx] = { ...updated[idx], points: [], closed: false };
      return updated;
    });
    setActiveLaneIdx(idx);
  };

  const clearAll = () => {
    setLanes([{ points: [], color: LANE_COLORS[0], name: 'Lane 1', closed: false }]);
    setActiveLaneIdx(0);
  };

  const undoPoint = () => {
    setLanes(prev => {
      const updated = [...prev];
      const lane = { ...updated[activeLaneIdx] };
      if (lane.closed) lane.closed = false;
      else lane.points = lane.points.slice(0, -1);
      updated[activeLaneIdx] = lane;
      return updated;
    });
  };

  const handleSave = async () => {
    const closedLanes = lanes.filter(l => l.closed && l.points.length === 4);
    if (closedLanes.length === 0) { toast.warn('Click 4 points to define at least one lane'); return; }
    setIsSaving(true);
    try {
      // Normalize points to 0-1 range relative to canvas so they work at any frame resolution
      const cw = canvasSize.w, ch = canvasSize.h;
      const payload: LaneConfig[] = closedLanes.map((l, i) => ({
        lane_index: i,
        name: l.name,
        color: l.color,
        points: l.points.map(([x, y]) => [
          parseFloat((x / cw).toFixed(5)),
          parseFloat((y / ch).toFixed(5)),
        ]) as [number, number][],
      }));
      await saveCameraLanes(cameraId, payload);
      toast.success(`${closedLanes.length} lane(s) saved`);
      onClose();
    } catch {
      toast.error('Failed to save lanes');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="glass-card w-full max-w-5xl rounded-3xl p-8 relative ring-1 ring-white/10 shadow-2xl">
        <div className="flex justify-between items-center mb-6">
          <div>
            <h2 className="text-xl font-bold text-white">Configure Lanes</h2>
            <p className="text-slate-400 text-xs mt-1">Click 4 corners to define a lane polygon • Auto-closes after 4 points</p>
          </div>
          <button onClick={onClose} className="p-2 hover:bg-white/10 rounded-full transition-colors text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex gap-6">
          {/* Canvas */}
          <div className="flex-1 min-w-0">
            <div className="relative rounded-xl overflow-hidden border border-white/10 bg-slate-900">
              {isLoading && (
                <div className="absolute inset-0 flex items-center justify-center gap-3 text-slate-400">
                  <Loader2 className="w-8 h-8 animate-spin" />
                  <span className="text-sm">Loading frame…</span>
                </div>
              )}
              {snapshotError && !isLoading && (
                <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-slate-500">
                  <AlertCircle className="w-8 h-8" />
                  <span className="text-sm">Stream offline — draw on blank canvas</span>
                </div>
              )}
              <canvas
                ref={canvasRef}
                width={canvasSize.w}
                height={canvasSize.h}
                onClick={handleCanvasClick}
                onDoubleClick={handleDblClick}
                className="w-full cursor-crosshair block"
              />
            </div>
          </div>

          {/* Sidebar */}
          <div className="w-56 flex-shrink-0 flex flex-col gap-4">
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <p className="text-xs font-bold text-slate-400 uppercase flex items-center gap-1.5">
                  <Layers className="w-3.5 h-3.5" /> Lanes
                </p>
                <button onClick={clearAll} title="Clear all lanes and start over"
                  className="flex items-center gap-1 px-2 py-1 rounded-lg text-[10px] text-slate-500 hover:text-red-400 border border-white/5 hover:border-red-500/30 transition-all">
                  <RotateCcw className="w-3 h-3" /> Reset
                </button>
              </div>
              {lanes.map((lane, idx) => (
                <div key={idx}
                  className={`w-full flex items-center gap-2 px-3 py-2.5 rounded-xl text-sm transition-all border cursor-pointer ${activeLaneIdx === idx ? 'border-white/20 bg-white/10 text-white' : 'border-white/5 bg-white/5 text-slate-400 hover:bg-white/8'}`}
                  onClick={() => setActiveLaneIdx(idx)}>
                  <span className="w-3 h-3 rounded-full flex-shrink-0" style={{ background: lane.color }} />
                  <span className="flex-1 text-left truncate">{lane.name}</span>
                  {lane.closed ? (
                    <button onClick={e => { e.stopPropagation(); redrawLane(idx); }}
                      title="Redraw this lane"
                      className="p-0.5 hover:text-yellow-400 transition-colors text-green-400">
                      <Pencil className="w-3 h-3" />
                    </button>
                  ) : (
                    <span className="text-[9px] text-slate-500 font-mono">drawing</span>
                  )}
                  <button onClick={e => { e.stopPropagation(); removeLane(idx); }}
                    className="p-0.5 hover:text-red-400 transition-colors text-slate-600">
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              ))}
              <button onClick={addLane}
                className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-xs text-slate-400 border border-dashed border-white/10 hover:border-white/20 hover:text-white transition-all">
                <Plus className="w-3.5 h-3.5" /> Add Lane
              </button>
            </div>

            <div className="space-y-2 mt-auto">
              <button onClick={undoPoint}
                className="w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl text-sm text-slate-300 border border-white/10 hover:bg-white/10 transition-all">
                <Undo2 className="w-4 h-4" /> Undo
              </button>
              <button onClick={handleSave} disabled={isSaving}
                className="w-full flex items-center justify-center gap-2 px-3 py-3 rounded-xl text-sm font-bold bg-yellow-400 hover:bg-yellow-300 text-black transition-all disabled:opacity-50">
                {isSaving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                Save Lanes
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
