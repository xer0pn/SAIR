# Coding Conventions

**Analysis Date:** 2026-01-26

## Python Naming Patterns

**Files:**
- Lowercase with underscores: `vehicle_detector.py`, `accident_detector.py`, `lane_detector.py`
- Module files match class names when single class per file

**Functions:**
- Snake_case: `load_config()`, `get_incidents()`, `process_frame()`
- Private methods prefixed with underscore: `_load_model()`, `_init_db()`, `_annotate_frame()`
- Descriptive, verb-first: `detect_vehicles()`, `create_tracker()`, `log_incident()`

**Variables:**
- Snake_case for all variables: `vehicle_detector`, `lane_status`, `frame_count`
- Constants in UPPER_CASE: `VEHICLE_CLASSES`, `PROJECT_ROOT`, `DATABASE_PATH`
- Boolean with `is_` or `has_` prefix: `is_opened()`, `has_accident`, `is_stationary`

**Classes:**
- PascalCase: `VehicleDetector`, `AccidentDetector`, `LaneCalibrator`, `SAIREngine`
- Abstract base classes prefixed with descriptive names: `Database`, `VideoSource`, `HardwareOutput`
- Data classes using `@dataclass` decorator: `Detection`, `AccidentEvent`, `TrackedVehicle`

## TypeScript/React Naming Patterns

**Files:**
- Components: PascalCase.tsx: `Dashboard.tsx`, `StatCard.tsx`, `AddCameraModal.tsx`
- Context: PascalCase.tsx: `AuthContext.tsx`, `IncidentContext.tsx`
- Services/Utils: camelCase.ts: `api.ts`
- Config: camelCase.ts: `vite.config.ts`

**React Components:**
- PascalCase function component names: `export const Dashboard: React.FC`
- Props interfaces ending in `Props`: `StatCardProps`, `LayoutProps`
- Context type interfaces ending in `Type`: `AuthContextType`
- Use explicit `React.FC` generic type

**Variables:**
- camelCase for all variables and hooks: `trafficData`, `isAuthenticated`, `setIncidents`
- Prefix state variables with noun: `incidents`, `activeIncidentsCount`
- Use `is`/`has` for booleans: `isAuthenticated`, `hasError`

## Code Style

**Formatting:**
- Python: No explicit formatter configured, follows PEP 8
- TypeScript: Tailwind CSS for styling, inline className attributes
- Import sorting: External imports first, then internal imports
- Line length: No strict enforcement observed, varies 80-120 characters

**Python Docstrings:**
- Use triple-quoted docstrings for all functions and classes
- Format: Brief description, then Args/Returns/Raises sections
- Example from `main.py`:
```python
def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)
```

**TypeScript Comments:**
- Use JSDoc-style comments for complex logic
- Inline comments for non-obvious implementations
- No strict formatting beyond readability

## Import Organization

**Python Order:**
1. Built-in modules: `os`, `sys`, `threading`, `time`
2. Third-party packages: `yaml`, `cv2`, `numpy`, `fastapi`
3. Local project imports: `from core.video_source import`
4. Relative imports avoided, absolute imports used instead

Example from `main.py`:
```python
import argparse
import os
import sys
import threading
import yaml

from core.video_source import create_video_source
from core.hardware_output import create_hardware_output
from core.database import create_database
from engine.sair_engine import SAIREngine
```

**TypeScript Order:**
1. Built-in/React modules: `React`, `react-router-dom`
2. Third-party UI: `lucide-react`, `recharts`
3. Local components: `../components/`
4. Local services: `../services/`
5. Context imports: `../context/`

Example from `Dashboard.tsx`:
```typescript
import React, { useState, useEffect } from 'react';
import { Activity, AlertTriangle, Car, Video } from 'lucide-react';
import { AreaChart, Area, XAxis } from 'recharts';
import { StatCard } from '../components/StatCard';
import { useNavigate } from 'react-router-dom';
import { useCameras } from '../context/CameraContext';
import { getHourlyTraffic } from '../services/api';
```

**Path Aliases:**
- TypeScript: `@/*` configured in `tsconfig.json` to resolve to root directory
- Python: Project root added to sys.path in `main.py` at line 14-15

## Error Handling

**Python Patterns:**
- Try-except blocks with specific exception types
- Return None or empty list on error instead of raising exceptions
- Print error messages with component prefix: `print(f"[VehicleDetector] Error loading model: {e}")`
- Example from `vehicle_detector.py`:
```python
def _load_model(self) -> None:
    """Load YOLO model."""
    try:
        from ultralytics import YOLO
        self.model = YOLO(f"{self.model_name}.pt")
        print(f"[VehicleDetector] Loaded {self.model_name} model")
    except ImportError:
        print("[VehicleDetector] ultralytics not installed. Run: pip install ultralytics")
        raise
    except Exception as e:
        print(f"[VehicleDetector] Error loading model: {e}")
        raise
```

- Database operations catch exceptions and return False or None:
```python
def log_incident(self, incident: Dict[str, Any]) -> Optional[int]:
    try:
        # ... operation
        return incident_id
    except Exception as e:
        print(f"[SQLiteDB] Error logging incident: {e}")
        return None
```

**TypeScript Patterns:**
- Console.error for logging: `console.error('Failed to fetch dashboard data:', error);`
- Try-catch in async/await: Used in `Dashboard.tsx` fetchData function
- Silent failures in some cases with fallback UI states
- Example from `Dashboard.tsx`:
```typescript
useEffect(() => {
  const fetchData = async () => {
    try {
      const [traffic, analytics] = await Promise.all([
        getHourlyTraffic(),
        getAnalytics()
      ]);
      setTrafficData(traffic);
    } catch (error) {
      console.error('Failed to fetch dashboard data:', error);
    }
  };
  fetchData();
}, []);
```

## Logging

**Framework:** Console/print statements with component prefixes

**Python Patterns:**
- Component prefix in brackets: `[SAIR]`, `[VehicleDetector]`, `[SQLiteDB]`
- Info messages for major events: `print("[SAIR] Loading config from: {args.config}")`
- Error messages with context: `print(f"[VehicleDetector] Error: {e}")`
- Frame frequency limiting to avoid spam: `if self.frame_count % 100 == 0`
- Example from `sair_engine.py`:
```python
print("[SAIR] Lane calibration complete: {calibrated_boundaries}")
if self.frame_count % 100 == 0:
    print(f"[Stream] Error uploading frame: {e}")
```

**TypeScript Patterns:**
- console.error for errors
- No general logging for normal operations
- toast notifications for user-facing errors (react-toastify)

## Comments

**When to Comment:**
- Complex algorithms: Lane detection edge cases, ByteTrack integration
- Non-obvious configuration: Why specific thresholds are used
- State transitions: Calibration mode changes, tracker resets
- Not for obvious code: Self-documenting code preferred

**Docstrings (Python):**
- All public methods and classes have docstrings
- Format: Brief description, Args section, Returns section
- Example from `detection/accident_detector.py`:
```python
def check(
    self,
    vehicles: List[TrackedVehicle]
) -> List[AccidentEvent]:
    """Check for accidents among tracked vehicles.

    Args:
        vehicles: List of tracked vehicles with lane assignments

    Returns:
        List of AccidentEvent objects for detected accidents
    """
```

**JSDoc/TSDoc (TypeScript):**
- Interface definitions documented: `interface StatCardProps { ... }`
- Complex hooks documented with purpose
- Return types always specified

## Function Design

**Size:** Functions stay under 50 lines in most cases, longer in orchestration methods

**Parameters:**
- Use type hints in Python: `def detect(self, frame: np.ndarray) -> List[Detection]:`
- Use interfaces in TypeScript: `interface StatCardProps { ... }`
- Dataclasses for related parameters instead of individual args
- Example configuration pattern in `SAIREngine.__init__`:
```python
def __init__(
    self,
    video_source: VideoSource,
    hardware_output: HardwareOutput,
    database: Database,
    config: Dict[str, Any]
):
```

**Return Values:**
- Tuple returns for multiple values: `Tuple[np.ndarray, List[Detection]]`
- Optional types for nullable returns: `Optional[int]`, `Optional[Dict[str, Any]]`
- List/Dict for collections instead of None for empty results
- Custom dataclasses for complex returns: `AccidentEvent`, `Detection`

## Module Design

**Exports:**
- Python: Imports handled at module level, factory functions expose interfaces
- TypeScript: Default exports for single component, named exports for utilities
- Example from `core/video_source.py`:
```python
def create_video_source(config: dict) -> VideoSource:
    """Factory function to create appropriate video source."""
    source_type = config.get('source', 'webcam')
    # ... returns appropriate implementation
```

**Barrel Files:**
- Not used in this codebase
- Imports are explicit and granular

## Abstraction Patterns

**Factory Functions:**
- Create appropriate implementation based on config
- Return abstract base class type
- Examples: `create_video_source()`, `create_hardware_output()`, `create_database()`, `create_tracker()`

**Abstract Base Classes:**
- Python: Use ABC and @abstractmethod
- Define interface that implementations follow
- Examples: `Database`, `VideoSource`, `HardwareOutput`, `VehicleTracker`

**Dataclasses:**
- Used for immutable data transfer: `Detection`, `AccidentEvent`, `TrackedVehicle`
- Include properties for computed values:
```python
@dataclass
class Detection:
    bbox: Tuple[int, int, int, int]
    confidence: float

    @property
    def center(self) -> Tuple[int, int]:
        """Get center point of bounding box."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)
```

**Dependency Injection:**
- Engine receives dependencies as constructor parameters
- Allows testing and swapping implementations
- Example from `SAIREngine`:
```python
def __init__(
    self,
    video_source: VideoSource,
    hardware_output: HardwareOutput,
    database: Database,
    config: Dict[str, Any]
):
    self.source = video_source
    self.output = hardware_output
    self.db = database
```

## Configuration Management

**YAML Configuration:**
- Centralized in `config/config.yaml`
- Hierarchical structure: detection, video, tracking, lanes, hardware, database, dashboard
- No hardcoded values in detection pipeline
- Factory functions read config and instantiate components

**Environment Variables:**
- Used for secrets: database credentials, API keys
- Not committed to repository
- Example from `vite.config.ts`:
```typescript
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', '');
  return {
    define: {
      'process.env.GEMINI_API_KEY': JSON.stringify(env.GEMINI_API_KEY)
    }
  };
});
```

## Type Hints and Typing

**Python:**
- All function signatures include type hints
- Return types always specified
- Use typing module generics: `List`, `Dict`, `Optional`, `Tuple`
- Example:
```python
def detect(self, frame: np.ndarray) -> List[Detection]:
    """Detect vehicles in a frame."""
```

**TypeScript:**
- All React components typed as `React.FC`
- Props interfaces explicitly defined
- Return types for all functions
- Generics for collections: `useState<Incident[]>`, `List<Dict>`

## Testing Patterns

**Python:**
- No formal test framework configured
- Manual testing with test videos in `tests/test_videos/`
- Command-line flags for debugging: `--no-display`, `--source file`, `--threshold`

**TypeScript:**
- No test framework configured
- Browser testing via dev server on http://localhost:3000

---

*Convention analysis: 2026-01-26*
