# outputs/

This folder stores optional run records.

When you tick **"Save results to outputs/"** in the dashboard sidebar, each
analysis is written here as a timestamped JSON file, e.g.:

```
ramla_result_20260709_142530.json
```

Each file contains the location used, the AI/computer-vision result, the
weather data, the final decision, and the cleaning simulation outcome — handy
for demos, reports, or debugging.

> These generated files are ignored by git (see `.gitignore`); only this
> README is tracked so the folder always exists.
