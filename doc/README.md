# SAIR Documentation

This folder contains comprehensive documentation about the SAIR system architecture, engine, and dashboard.

## Quick Navigation

### For Understanding the Overall System
**→ Start here:** [1_architecture_overview.md](1_architecture_overview.md)
- High-level system design
- Three-tier architecture (Engine, API, UI)
- Data flow diagrams
- Abstraction layers
- Extension points

### For Understanding How the Engine Works
**→ Read next:** [2_engine_deep_dive.md](2_engine_deep_dive.md)
- What the engine does
- Initialization and main loop
- Frame processing pipeline (7 steps)
- How accidents are detected
- State management
- Performance characteristics
- Configuration tuning

### For Understanding the Dashboard
**→ Read next:** [3_dashboard_architecture.md](3_dashboard_architecture.md)
- Dashboard backend (FastAPI server)
- Database schema (SQLite)
- All API endpoints (REST + WebSocket)
- Frontend structure (React)
- Data flow in the UI
- Deployment modes

### For Understanding Engine ↔ Dashboard Communication
**→ Read last:** [4_engine_dashboard_integration.md](4_engine_dashboard_integration.md)
- Complete accident alert flow (step-by-step timeline)
- Data flow from detection to display
- Communication methods (same-process vs distributed)
- Real-time updates
- Frame streaming
- Deployment scenarios
- Debugging integration issues

---

## 30-Second Overview

**SAIR** is an accident detection system with two main parts:

### Part 1: Detection Engine (Python)
```
Video → YOLO → Track → Detect Stationary → Alert
```
Runs continuously, processes 20-30 frames/second, detects accidents

### Part 2: Dashboard (FastAPI + React)
```
Engine → API → Browser
    ↓        ↓
  SQLite   WebSocket → Real-time alerts & incident history
```
Displays live status, incident logs, streams video frames

**They communicate**: Engine sends HTTP POST when accident detected → Dashboard broadcasts via WebSocket → Browser shows alert instantly

---

## How to Use These Docs

### I want to...

**Add a new video source type**
→ [1_architecture_overview.md](1_architecture_overview.md#extension-points) → Extension Points section

**Tune detection sensitivity**
→ [2_engine_deep_dive.md](2_engine_deep_dive.md#configuration-tuning) → Configuration Tuning Guide section

**Fix false accident alerts**
→ [2_engine_deep_dive.md](2_engine_deep_dive.md#common-issues-and-solutions) → Common Issues section

**Add a new REST API endpoint**
→ [3_dashboard_architecture.md](3_dashboard_architecture.md#rest-api-endpoints) → API Endpoints section

**Debug why engine isn't sending incidents to dashboard**
→ [4_engine_dashboard_integration.md](4_engine_dashboard_integration.md#debugging-integration-issues) → Debugging section

**Deploy multiple engines on one dashboard**
→ [4_engine_dashboard_integration.md](4_engine_dashboard_integration.md#deployment-scenarios) → Deployment Scenarios

**Understand why alerts are delayed**
→ [4_engine_dashboard_integration.md](4_engine_dashboard_integration.md#latency) → Latency section

---

## Key Files Reference

### Source Code
```
sair_project/
├── main.py                          Entry point, ties everything together
├── engine/sair_engine.py            Main orchestrator, frame processing loop
├── detection/                       Vehicle detection, tracking, accident detection
├── core/                            Abstractions (video, hardware, database)
├── sair-dashboard/
│   ├── server.py                    FastAPI backend
│   ├── App.tsx                      React main app
│   └── pages/                       Dashboard pages
└── config/config.yaml               Configuration (read by both engine and dashboard)
```

### Documentation
```
doc/
├── README.md (this file)            Quick navigation guide
├── 1_architecture_overview.md       System design and components
├── 2_engine_deep_dive.md            Engine internals and frame processing
├── 3_dashboard_architecture.md      Dashboard backend and frontend
└── 4_engine_dashboard_integration.md How they work together
```

---

## Learning Path

### For Beginners (No prior knowledge)
1. Read [1_architecture_overview.md](1_architecture_overview.md) - gives you the big picture
2. Watch/run the system: `python main.py --source file --file tests/test_videos/cars1.mp4`
3. Open dashboard at http://localhost:8000
4. Watch frames process and see incidents appear in real-time
5. Read [2_engine_deep_dive.md](2_engine_deep_dive.md) - understand what's happening under the hood

### For Developers (Want to modify code)
1. Read [1_architecture_overview.md](1_architecture_overview.md) - understand design patterns
2. Read [2_engine_deep_dive.md](2_engine_deep_dive.md) - understand frame processing pipeline
3. Read [3_dashboard_architecture.md](3_dashboard_architecture.md) - understand API and frontend
4. Read [4_engine_dashboard_integration.md](4_engine_dashboard_integration.md) - understand how they talk
5. Start modifying code based on what you want to change

### For Operators (Want to configure and deploy)
1. Read config section in [2_engine_deep_dive.md](2_engine_deep_dive.md#configuration-effects)
2. Read [4_engine_dashboard_integration.md](4_engine_dashboard_integration.md#deployment-scenarios)
3. Modify [config/config.yaml](../config/config.yaml) to match your needs
4. Refer to [2_engine_deep_dive.md](2_engine_deep_dive.md#configuration-tuning) for tuning guidance

---

## Common Questions Answered

### Q: How does the engine detect accidents?
**A**: Reads frames → YOLO detects vehicles → tracks them across frames → checks if vehicle stayed in same position for >60 seconds → triggers accident alert if true

See [2_engine_deep_dive.md](2_engine_deep_dive.md#step-5-accident-detection) for details

### Q: How fast are accidents reported?
**A**: From detection to browser display: 100-160ms (0.1-0.15 seconds)

See [4_engine_dashboard_integration.md](4_engine_dashboard_integration.md#latency) for breakdown

### Q: Can I use my own video source?
**A**: Yes! Implement `VideoSource` interface and add to factory function

See [1_architecture_overview.md](1_architecture_overview.md#extension-points) for steps

### Q: What if I want to detect a different type of incident?
**A**: Modify `AccidentDetector` to check for your condition instead of "stationary vehicle"

Example: Check for vehicle speed, proximity, lane changes, etc.

### Q: Can I run multiple cameras on one dashboard?
**A**: Yes! Each engine has a `camera_id` in config. Multiple engines send to same dashboard.

See [4_engine_dashboard_integration.md](4_engine_dashboard_integration.md#scenario-3-multiple-engines-one-dashboard) for example

### Q: Why are some vehicles not detected?
**A**: Either confidence threshold too high or YOLO can't see them (occlusion, reflection, etc.)

See [2_engine_deep_dive.md](2_engine_deep_dive.md#common-issues-and-solutions) for solutions

### Q: How do I test without hardware?
**A**: Use test video files with `--source file`, mock hardware with `hardware.output_mode: "mock"`

See [README.md](../README.md) for quick start commands

### Q: Can I run engine and dashboard on different machines?
**A**: Yes! Engine makes HTTP POST to dashboard server URL

See [4_engine_dashboard_integration.md](4_engine_dashboard_integration.md#method-2-http--websocket-distributed) for details

### Q: Where are incidents stored?
**A**: SQLite database at `sair.db` (or Supabase if configured)

See [3_dashboard_architecture.md](3_dashboard_architecture.md#database-schema) for schema

### Q: How do I adjust detection sensitivity?
**A**: Modify `config/config.yaml`:
- Lower `confidence_threshold` to catch more vehicles (but more false positives)
- Lower `stationary_threshold_seconds` to detect accidents faster
- Change tracking algorithm from ByteTrack to Centroid

See [2_engine_deep_dive.md](2_engine_deep_dive.md#configuration-tuning) for guidance

---

## Document Structure

Each documentation file is organized as:

### Part 1: Big Picture
- What is this component?
- How does it fit in the system?
- Key concepts

### Part 2: Architecture
- Component breakdown
- Data structures
- Design patterns

### Part 3: Detailed Explanation
- How it works step-by-step
- Code examples
- Important details

### Part 4: Practical Information
- Configuration
- Debugging
- Common issues
- Performance

---

## Diagrams Guide

Throughout the docs you'll see ASCII diagrams showing:

**Data flow** (top to bottom):
```
Input
  ↓
Processing
  ↓
Output
```

**System components** (boxes and connections):
```
┌─────────────┐
│ Component 1 │
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ Component 2 │
└─────────────┘
```

**Alternatives** (multiple options with "or"):
```
Input → Option A → Output
    ↘         ↗
      Option B
```

**Time sequences**:
```
T=0s: Event 1
T=1s: Event 2
  ↓
T=2s: Result
```

---

## Getting Help

If something is unclear:

1. **Search the docs**: Use Ctrl+F to find keywords
2. **Check the code**: Read the actual implementation - it's well-commented
3. **Run it yourself**: Execute code and add `print()` statements to see what happens
4. **Check config**: See how components are configured in `config/config.yaml`
5. **Read test videos**: Process a test video and watch the console output

---

## Related Documentation

- **User Guide**: [USAGE_GUIDE.md](../USAGE_GUIDE.md) - how to run the system
- **README**: [README.md](../README.md) - quick start
- **CLAUDE.md**: [../CLAUDE.md](../CLAUDE.md) - Claude Code guidelines
- **Config Reference**: [config/config.yaml](../config/config.yaml) - all configuration options

---

## Version History

**Current Version**: 1.0 (January 2025)

### What's Documented
- ✅ SAIR Engine (detection pipeline)
- ✅ Dashboard API (REST + WebSocket)
- ✅ Engine-Dashboard integration
- ✅ Deployment scenarios
- ✅ Configuration and tuning
- ✅ Debugging guides

### Not Yet Documented
- ESP32 firmware details (see `esp32_firmware/` code)
- Advanced lane detection calibration
- Custom YOLO model training
- Supabase integration details

---

## Contributing to Documentation

To improve these docs:

1. Find what's missing or unclear
2. Read the source code to understand it better
3. Write a clear explanation with examples
4. Add to the appropriate section
5. Include code examples or diagrams where helpful

Remember: **The best documentation is one that helps future developers understand the system quickly.**
