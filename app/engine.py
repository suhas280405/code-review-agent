# app/engine.py
import time
import uuid
import ast
from typing import Dict, Any, List, Optional
from app.registry import get_node

# In-memory run store expected by main.py (but engine itself only returns results)
def run_graph_sync(graph: Dict[str, Any], initial_state: Dict[str, Any], max_iter: int = 10, log_each_step: bool = True) -> Dict[str, Any]:
    """
    Execute the graph synchronously.
    Graph format (simple):
      {
        "start_node": "extract_functions",
        "edges": {
           "extract_functions": "check_complexity",
           "check_complexity": "detect_issues",
           "detect_issues": "suggest_improvements",
           "suggest_improvements": "calculate_quality_score",
           "calculate_quality_score": [
               {"if": "state.get('quality_score',0) < state.get('config',{}).get('target',80)", "to": "apply_suggestions_simulation"},
               {"else": "finish"}
           ]
        },
        "config": { ... }  # optional
      }
    """
    state = dict(initial_state)  # copy
    state.setdefault("run_id", str(uuid.uuid4()))
    state.setdefault("start_time", time.time())
    state.setdefault("logs", [])
    state.setdefault("status", "running")
    # attach graph config into state config for nodes to use
    state.setdefault("config", {})
    state["config"].update(graph.get("config", {}))

    edges = graph.get("edges", {})
    current = graph.get("start_node")
    iter_count = 0

    while current is not None:
        iter_count += 1
        if iter_count > max_iter:
            state["status"] = "failed"
            state["logs"].append(f"max_iter ({max_iter}) exceeded; terminating.")
            break

        state["logs"].append(f"START_NODE: {current}")
        try:
            node_fn = get_node(current)
        except KeyError:
            state["logs"].append(f"Node '{current}' not found. Stopping.")
            state["status"] = "failed"
            break

        try:
            state = node_fn(state)
            state["logs"].append(f"COMPLETED_NODE: {current}")
        except Exception as e:
            state["logs"].append(f"EXCEPTION in {current}: {e}")
            state["status"] = "failed"
            break

        # decide next node
        nxt = edges.get(current)
        if nxt is None:
            # no outgoing edge -> finish
            state["logs"].append(f"No outgoing edge from {current}. Finishing.")
            state["status"] = "done"
            current = None
            break

        # support: nxt can be a string, or a list of conditional mappings
        if isinstance(nxt, str):
            if nxt == "finish":
                state["status"] = "done"
                current = None
            else:
                current = nxt
            continue

        if isinstance(nxt, list):
            # each item either {"if": "<python expr>", "to": node} or {"else": "node"}
            chosen = None
            for item in nxt:
                if "if" in item:
                    # evaluate condition in a restricted context
                    cond = item["if"]
                    try:
                            # evaluate condition with a restricted AST-based evaluator
                            def _safe_eval_condition(expr: str, state: Dict[str, Any]) -> bool:
                                """Evaluate a boolean expression string referencing `state` in a restricted AST subset.

                                Returns False if parsing/evaluation fails or disallowed nodes are present.
                                """
                                try:
                                    parsed = ast.parse(expr, mode="eval")
                                except Exception:
                                    return False
                                # whitelist node types
                                allowed = (
                                    ast.Expression, ast.BoolOp, ast.BinOp, ast.UnaryOp,
                                    ast.Compare, ast.Name, ast.Load, ast.Constant,
                                    ast.Attribute, ast.Subscript, ast.Index, ast.List,
                                    ast.Tuple, ast.Dict, ast.And, ast.Or, ast.Not,
                                    ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
                                    ast.Is, ast.IsNot, ast.In, ast.NotIn
                                )
                                for node in ast.walk(parsed):
                                    if isinstance(node, ast.Call):
                                        return False
                                    if not isinstance(node, allowed):
                                        return False
                                try:
                                    return bool(eval(compile(parsed, "<cond>", "eval"), {"__builtins__": {}}, {"state": state}))
                                except Exception:
                                    return False

                            cond_value = _safe_eval_condition(cond, state)
                    except Exception:
                        cond_value = False
                    if cond_value:
                        chosen = item.get("to")
                        break
                elif "else" in item:
                    chosen = item.get("else")
            if chosen == "finish" or chosen is None:
                state["status"] = "done"
                current = None
            else:
                current = chosen
            continue

        # fallback
        state["logs"].append(f"Invalid edge definition from {current}; stopping.")
        state["status"] = "failed"
        current = None

    state["end_time"] = time.time()
    if state.get("status") not in ("done","failed"):
        state["status"] = "done"
    return state
