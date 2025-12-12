# CodeReview Mini-Agent (Minimal Workflow Engine)

A small, self-contained workflow/graph engine that demonstrates:
- simple node-based workflows (Python functions as nodes)
- a tool registry and helper analyzers in `app/tools.py`
- FastAPI endpoints to create/run/inspect graphs

This repository is intentionally minimal and focused on clarity and correctness — great for demos and teaching.

## Requirements
- Python 3.10+
- Recommended packages (install with pip):

```powershell
pip install fastapi uvicorn requests
```

(Optionally install dev/test packages if you add tests.)

## Quick start (development)
1. Start the API server:

```powershell
uvicorn app.main:app --reload
```

2. Open the Swagger UI (minimal view):

- http://127.0.0.1:8000/docs

3. Use the API via Swagger "Try it out" or curl. Example:

```powershell
# create a graph
curl -X POST "http://127.0.0.1:8000/graph/create" -H "Content-Type: application/json" -d "{\"start_node\":\"extract_functions\",\"edges\":{\"extract_functions\":\"check_complexity\"},\"config\":{}}"

# run the graph (replace <GRAPH_ID> with returned id)
curl -X POST "http://127.0.0.1:8000/graph/run" -H "Content-Type: application/json" -d "{\"graph_id\":\"<GRAPH_ID>\",\"initial_state\":{\"files\":{\"sample.py\":\"def foo():\\n    return 1\"}},\"max_iter\":10}"
```

## Demo runner
A convenience script `scripts/run_demo.py` is provided that will:
- create a graph (and save/validate a `graph_id.txt`)
- run the graph against a sample file

Usage:

```powershell
python scripts/run_demo.py sample_inputs/sample_easy.py
python scripts/run_demo.py sample_inputs/sample_medium.py
python scripts/run_demo.py sample_inputs/sample_tough.py
```

## API Endpoints (minimal set shown in Swagger)
- `POST /graph/create` — create a new graph (returns `graph_id`). Example request body is pre-filled in Swagger.
- `POST /graph/run` — run a stored graph with an `initial_state` (returns `run_id` and `state`).
- `GET /graph/state/{run_id}` — fetch current/final state for a run.
- `GET /graph/{graph_id}` — fetch a stored graph definition.
- `GET /graphs` — list stored graphs.
- `GET /runs` — list runs (id + status).
- `GET /tools` — list registered tool names.

## Samples
Sample input files are in `sample_inputs/`:
- `sample_easy.py` — trivial clean function (score ~100)
- `sample_medium.py` — moderate complexity
- `sample_tough.py` — intentionally complex to trigger detectors

## Notes & Troubleshooting
- If a `POST /graph/run` returns `404 Graph not found`, delete `graph_id.txt` (in the repo root) and re-run the demo, or call `POST /graph/create` and use the returned `graph_id`.
- If Swagger shows unresolved `$ref` errors, restart the server and refresh `/docs`. The app prunes OpenAPI to show only key endpoints — the server must be restarted after edits.
- To debug analyzer output, run `python scripts/run_demo.py <sample>` and inspect the printed `complexities`, `issues`, `suggestions`, and `quality_score`.

## Next improvements (ideas)
- Persist graphs/runs to SQLite (move `app/store.py` to implement persistence).
- Add websocket streaming of logs during long runs.
- Add unit tests for detection and scoring rules (pytest).
- Provide a small web UI that consumes the `/graph/run` and `/graph/state` endpoints.

If you want, I can:
- add example response bodies to the OpenAPI so Swagger "Try it out" shows example responses,
- add tests for scoring,
- implement persistence in `app/store.py`.

Pick the next task and I'll implement it.
