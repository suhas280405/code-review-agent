# scripts/run_demo.py (auto-retry + auto-create-graph)
import requests
import json
import os
import sys
import time

API_BASE = "http://127.0.0.1:8000"
GRAPH_ID_FILE = "graph_id.txt"

GRAPH_DEFINITION = {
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
        ],
        "apply_suggestions_simulation": "calculate_quality_score"
    },
    "config": {"target": 80}
}

def create_graph():
    """Create a graph on the server and save graph_id to GRAPH_ID_FILE."""
    print("Creating graph...")
    try:
        r = requests.post(f"{API_BASE}/graph/create", json=GRAPH_DEFINITION, timeout=10)
    except Exception as e:
        print("Failed to connect to server while creating graph:", e)
        sys.exit(1)
    print("Create graph HTTP status:", r.status_code)
    try:
        data = r.json()
    except Exception:
        print("Non-JSON response from /graph/create:\n", r.text)
        sys.exit(1)
    gid = data.get("graph_id")
    if not gid:
        print("Unexpected response from /graph/create:\n", json.dumps(data, indent=2))
        sys.exit(1)
    with open(GRAPH_ID_FILE, "w", encoding="utf-8") as f:
        f.write(gid)
    print("Graph created and saved to", GRAPH_ID_FILE, "->", gid)
    return gid

def load_graph_id():
    """Load graph_id from file or create a new graph if missing."""
    if os.path.exists(GRAPH_ID_FILE):
        try:
            with open(GRAPH_ID_FILE, "r", encoding="utf-8") as f:
                gid = f.read().strip()
                if gid:
                    # validate that the graph still exists on the server
                    try:
                        r = requests.get(f"{API_BASE}/graph/{gid}", timeout=5)
                        if r.status_code == 200:
                            return gid
                        else:
                            print("Stored graph_id not found on server (will recreate).")
                            return create_graph()
                    except Exception:
                        # if validation fails (server down), fall back to returning the gid
                        # so the subsequent run attempt surfaces an error and triggers recreation logic.
                        return gid
        except Exception:
            pass
    return create_graph()

def run_graph_once(graph_id, code_basename, code_str):
    """Run the graph once and return (status_code, response_json_or_text)."""
    payload = {
        "graph_id": graph_id,
        "initial_state": {
            "files": {
                code_basename: code_str
            }
        },
        "max_iter": 10
    }
    try:
        r = requests.post(f"{API_BASE}/graph/run", json=payload, timeout=30)
    except Exception as e:
        return None, f"Request error: {e}"
    # try JSON
    try:
        body = r.json()
    except Exception:
        body = r.text
    return r.status_code, body

def pretty_print_state(state):
    print("\nComplexities:")
    for k, v in state.get("complexities", {}).items():
        print(f"- {k}: {v}")
    # compute penalty locally for debugging
    try:
        from app import tools as _tools
        penalty = _tools.compute_penalty(state.get("issues", {}), state.get("complexities", {}))
        print("\nComputed penalty (debug):", penalty)
    except Exception:
        pass
    print("\nFunctions detected:")
    for fn in state.get("functions", []):
        print(f"- {fn.get('file')}::{fn.get('name')} (lines {fn.get('lineno')}-{fn.get('end_lineno')})")
    print("\nIssues:")
    for fn, iss in state.get("issues", {}).items():
        print(f"- {fn}: {iss}")
    print("\nSuggestions:")
    for fn, sugs in state.get("suggestions", {}).items():
        print(f"- {fn}:")
        for s in sugs:
            print(f"    • {s.get('issue')} → {s.get('message')}  [{s.get('severity')}]")
    print("\nQuality Score:", state.get("quality_score"))
    print("\nExecution Log:")
    for line in state.get("logs", []):
        print("  -", line)

def run_workflow(code_path):
    graph_id = load_graph_id()
    with open(code_path, "r", encoding="utf-8") as f:
        code = f.read()
    code_basename = os.path.basename(code_path)

    print("\nRunning workflow (graph_id =", graph_id, ")...")
    status, resp = run_graph_once(graph_id, code_basename, code)

    # If server couldn't be reached
    if status is None:
        print(resp)
        return

    # If graph not found (in-memory store reset), create graph and retry once
    if status == 404:
        # try to detect the "Graph not found" detail
        if isinstance(resp, dict) and resp.get("detail") == "Graph not found":
            print("Graph not found on server — creating a new graph and retrying...")
            graph_id = create_graph()
            # small pause
            time.sleep(0.3)
            status, resp = run_graph_once(graph_id, code_basename, code)
        else:
            print("Server returned 404:", json.dumps(resp, indent=2) if isinstance(resp, dict) else resp)
            return

    print("HTTP status:", status)
    if status >= 400:
        print("Error response:\n", json.dumps(resp, indent=2) if isinstance(resp, dict) else resp)
        return

    # success path: `resp` should be the run response containing 'state' or run_id/state
    # try to extract state
    state = None
    if isinstance(resp, dict):
        state = resp.get("state") or resp
    else:
        # unexpected non-json but status < 400
        print("Non-JSON response body:\n", resp)
        return

    run_id = resp.get("run_id") or (state.get("run_id") if isinstance(state, dict) else None)
    print("\n===== WORKFLOW RESULT =====\n")
    print("Run ID:", run_id or "<no-run-id>")

    pretty_print_state(state)

if __name__ == "__main__":
    print("Demo for Code-Review Workflow Engine (auto-create graph)")
    # allow passing a sample path as the first CLI arg, else default to sample3
    sample_path = sys.argv[1] if len(sys.argv) > 1 else "sample_inputs/sample3.py"
    if not os.path.exists(sample_path):
        print("Sample file not found:", sample_path)
        sys.exit(1)
    run_workflow(sample_path)
