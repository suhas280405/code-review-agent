# app/main.py
from fastapi import FastAPI, HTTPException
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel
from typing import Dict, Any, Optional
import uuid
import json
import re
import app.nodes
from app.engine import run_graph_sync

# Create FastAPI app with a concise description and only Swagger docs (no Redoc)
app = FastAPI(
    title="CodeReview Mini-Agent",
    description="Minimal workflow engine API — create and run simple graphs for code review demos.",
    docs_url="/docs",
    redoc_url=None,
)

# In-memory stores (simple)
GRAPHS: Dict[str, Dict[str, Any]] = {}
RUNS: Dict[str, Dict[str, Any]] = {}

class GraphCreateRequest(BaseModel):
    start_node: str
    edges: Dict[str, Any]
    config: Optional[Dict[str, Any]] = None

    class Config:
        schema_extra = {
            "example": {
                "start_node": "extract_functions",
                "edges": {
                    "extract_functions": "check_complexity",
                    "check_complexity": "detect_issues",
                    "detect_issues": "suggest_improvements",
                    "suggest_improvements": "calculate_quality_score",
                    "calculate_quality_score": [
                        {
                            "if": "state.get('quality_score',0) < state.get('config',{}).get('target',80)",
                            "to": "apply_suggestions_simulation"
                        },
                        {"else": "finish"}
                    ]
                },
                "config": {"target": 80}
            }
        }

class RunRequest(BaseModel):
    graph_id: str
    initial_state: Dict[str, Any]
    max_iter: Optional[int] = 10

    class Config:
        schema_extra = {
            "example": {
                "graph_id": "<paste-graph-id-here>",
                "initial_state": {
                    "files": {"sample.py": "def foo():\n    return 1"}
                },
                "max_iter": 10
            }
        }

@app.post("/graph/create")
def create_graph(req: GraphCreateRequest):
    """Create a new graph definition and return a `graph_id`.

    Example payload: {"start_node": "extract_functions", "edges": {...}, "config": {...}}
    """
    gid = str(uuid.uuid4())
    graph = {"start_node": req.start_node, "edges": req.edges, "config": req.config or {}}
    GRAPHS[gid] = graph
    return {"graph_id": gid, "graph": graph}

@app.post("/graph/run")
def run_graph(req: RunRequest):
    graph = GRAPHS.get(req.graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graph not found")
    run_state = run_graph_sync(graph, req.initial_state, max_iter=req.max_iter)
    rid = run_state.get("run_id") or str(uuid.uuid4())
    RUNS[rid] = run_state
    return {"run_id": rid, "state": run_state}

@app.get("/graph/state/{run_id}")
def get_run_state(run_id: str):
    run = RUNS.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@app.get("/graph/{graph_id}")
def get_graph(graph_id: str):
    """Return graph definition if known (used by clients to validate stored IDs)."""
    graph = GRAPHS.get(graph_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="Graph not found")
    return {"graph_id": graph_id, "graph": graph}


@app.get("/graphs")
def list_graphs():
    """List stored graphs (id + brief definition)."""
    return {"graphs": [{"graph_id": gid, "start_node": g.get("start_node"), "config": g.get("config", {})} for gid, g in GRAPHS.items()]}


@app.get("/runs")
def list_runs():
    """List recent runs (id + status)."""
    return {"runs": [{"run_id": rid, "status": r.get("status"), "start_time": r.get("start_time") } for rid, r in RUNS.items()]}


@app.get("/tools")
def list_tools():
    """List registered tools (names)."""
    try:
        from app import registry as _reg
        return {"tools": list(_reg.list_tools().keys())}
    except Exception:
        return {"tools": []}


# --- Minimal OpenAPI / Swagger customization ---------------------------------
def _pruned_openapi():
    """Generate a pruned OpenAPI schema including only the core graph endpoints.

    This produces a cleaner Swagger UI focused on the demo surface: create, run, and
    inspect graph runs. It strips unrelated paths and prunes component schemas to
    only those referenced by the remaining paths.
    """
    if app.openapi_schema:
        return app.openapi_schema
    # generate full schema first
    full = get_openapi(title=app.title, version="1.0.0", description=app.description, routes=app.routes)
    allowed = {"/graph/create", "/graph/run", "/graph/state/{run_id}", "/graph/{graph_id}", "/graphs", "/runs", "/tools"}
    paths = {k: v for k, v in full.get("paths", {}).items() if k in allowed}

    # find referenced component schema names from remaining paths
    used = set(re.findall(r"#/components/schemas/([A-Za-z0-9_]+)", json.dumps(paths)))
    components = full.get("components", {}) or {}
    schemas = components.get("schemas", {})

    # ensure common FastAPI validation schemas are preserved
    mandatory = {n for n in ("HTTPValidationError", "ValidationError") if n in schemas}
    used |= mandatory

    # iteratively include schemas referenced by included schemas (resolve nested $ref)
    pruned_schemas = {}
    pending = set(used)
    while pending:
        name = pending.pop()
        if name in pruned_schemas:
            continue
        if name in schemas:
            pruned_schemas[name] = schemas[name]
            # find additional refs inside this schema
            more = set(re.findall(r"#/components/schemas/([A-Za-z0-9_]+)", json.dumps(schemas[name])))
            for m in more:
                if m not in pruned_schemas:
                    pending.add(m)

    pruned = {
        "openapi": full.get("openapi", "3.0.0"),
        "info": full.get("info", {}),
        "paths": paths,
        "components": {"schemas": pruned_schemas} if pruned_schemas else {},
    }
    app.openapi_schema = pruned
    return app.openapi_schema


# replace the default OpenAPI generator with the pruned one
app.openapi = _pruned_openapi
