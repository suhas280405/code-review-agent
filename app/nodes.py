# app/nodes.py
from typing import Dict, Any, List
from app.registry import register_node
from app import tools  # import the tools module

# Note: nodes receive a `state` dict and must return it (modified).
# Keep nodes deterministic and avoid side-effects (I/O) inside nodes.

@register_node("extract_functions")
def extract_functions(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Expect state['files'] to be a dict of filename -> code string.
    Sets state['functions'] to a list of function metadata (without AST nodes).
    """
    files = state.get("files", {})
    functions = []
    for fname, code in files.items():
        metas = tools.extract_function_metadata(code)
        for m in metas:
            # remove AST node before storing for JSON-safety
            node = m.pop("node", None)
            # attach file context
            m["file"] = fname
            functions.append(m)
    state["functions"] = functions
    return state

@register_node("check_complexity")
def check_complexity(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compute complexity per function and store in state['complexities'] dict keyed by file::name.
    """
    complexities = {}
    for fn in state.get("functions", []):
        node = None
        # We don't have AST node stored; re-parse function source to get node if available
        src = fn.get("src", "")
        parsed = tools.parse_python_code(src)
        # find first FunctionDef inside parsed AST
        func_node = None
        if parsed:
            for n in parsed.body:
                if isinstance(n, (ast.FunctionDef,)):
                    func_node = n
                    break
            # If parsing the snippet fails or yields no FunctionDef, fallback to scanning whole-file AST
        # Instead, easier: attempt to compute complexity by parsing original file content (if available)
        # BUT here we use a heuristic: parse the whole file (if stored) in state['files']
        full_code = state.get("files", {}).get(fn.get("file"), "")
        tree = tools.parse_python_code(full_code)
        func_node = None
        if tree:
            # find the function by lineno/name
            for n in tree.body:
                # top-level only; fallback to AST.walk
                pass
            # robust search:
            for n in tools.extract_function_metadata(full_code):
                if n.get("name") == fn.get("name"):
                    # re-parse to get AST node
                    parsed_full = tools.parse_python_code(full_code)
                    # find AST node by lineno
                    if parsed_full:
                        for a in ast.walk(parsed_full):
                            if isinstance(a, ast.FunctionDef) and getattr(a, "lineno", None) == n.get("lineno"):
                                func_node = a
                                break
                    break
        # If func_node found, compute complexity using AST; else fallback to heuristic from src length
        if func_node:
            complexity = tools.compute_cyclomatic_complexity(func_node)
        else:
            # fallback: estimate complexity from number of branching keywords in src
            complexity = 1 + sum(src.count(k) for k in ("if ", "for ", "while ", "try ", " and ", " or "))
        key = f"{fn.get('file')}::{fn.get('name')}"
        complexities[key] = complexity
    state["complexities"] = complexities
    return state

import ast  # local import for nodes using ast

@register_node("detect_issues")
def detect_issues(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Apply rule-based checks and populate state['issues'] with a dict:
    { "file::func": [issue_label, ...], ... }
    """
    issues = {}
    comp_threshold = state.get("config", {}).get("complexity_threshold", 8)
    for fn in state.get("functions", []):
        key = f"{fn.get('file')}::{fn.get('name')}"
        fn_issues: List[str] = []
        # length
        length = tools.get_function_length(fn)
        if length > state.get("config", {}).get("long_function_threshold", 80):
            fn_issues.append("long_function")
        # complexity
        comp = state.get("complexities", {}).get(key, 1)
        if comp > comp_threshold:
            fn_issues.append("high_complexity")
        # docstring
        # We don't have AST node here robustly; attempt to reparse full file and inspect
        full_code = state.get("files", {}).get(fn.get("file"), "")
        parsed = tools.parse_python_code(full_code)
        has_doc = False
        if parsed:
            for node in ast.walk(parsed):
                if isinstance(node, ast.FunctionDef) and getattr(node, "lineno", None) == fn.get("lineno"):
                    has_doc = tools.has_docstring(node)
                    break
        if not has_doc:
            fn_issues.append("missing_docstring")
        # many params
        if tools.count_parameters(fn) > state.get("config", {}).get("many_params_threshold", 5):
            fn_issues.append("many_parameters")
        # deep nesting
        deep = False
        if parsed:
            for node in ast.walk(parsed):
                if isinstance(node, ast.FunctionDef) and getattr(node, "lineno", None) == fn.get("lineno"):
                    if tools.compute_nesting_depth(node) > state.get("config", {}).get("nesting_threshold", 3):
                        deep = True
                    break
        if deep:
            fn_issues.append("deep_nesting")
        # TODO/FIXME
        if tools.contains_todo_comments(fn.get("src", "")):
            fn_issues.append("todo_comment")
        # long lines
        if tools.has_long_lines(fn.get("src", ""), max_len=state.get("config", {}).get("line_length", 120)):
            fn_issues.append("long_line")

        issues[key] = fn_issues
    state["issues"] = issues
    return state

@register_node("suggest_improvements")
def suggest_improvements(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Map detected issues to human-friendly suggestions. Stores structured suggestions in state['suggestions'].
    """
    mapping = {
        "long_function": {
            "message": "Split into smaller functions (aim < 50 LOC).",
            "severity": "Medium"
        },
        "high_complexity": {
            "message": "Reduce branching: extract helpers, use early returns.",
            "severity": "High"
        },
        "missing_docstring": {
            "message": "Add a docstring describing purpose, args, returns.",
            "severity": "Low"
        },
        "many_parameters": {
            "message": "Group parameters into a dataclass or config object.",
            "severity": "Medium"
        },
        "deep_nesting": {
            "message": "Flatten nesting (early returns or helper functions).",
            "severity": "Medium"
        },
        "todo_comment": {
            "message": "Resolve TODO/FIXME or track as issue in tracker.",
            "severity": "Low"
        },
        "long_line": {
            "message": "Wrap long lines to <= configured line length.",
            "severity": "Low"
        }
    }
    suggestions = {}
    for key, issues in state.get("issues", {}).items():
        items = []
        for iss in issues:
            info = mapping.get(iss, {"message": "Manual review recommended", "severity": "Low"})
            items.append({
                "issue": iss,
                "message": info["message"],
                "severity": info["severity"],
                "confidence": 0.8
            })
        suggestions[key] = items
    state["suggestions"] = suggestions
    return state

@register_node("calculate_quality_score")
def calculate_quality_score(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compute a quality_score in [0,100] from detected issues + complexities.
    """
    penalties = tools.compute_penalty(state.get("issues", {}), state.get("complexities", {}))
    score = 100 - penalties
    score = tools.normalize_score(score)
    state["quality_score"] = score
    return state

@register_node("apply_suggestions_simulation")
def apply_suggestions_simulation(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    For demo: simulate applying one suggestion per function per iteration by popping one issue.
    Useful to show loop progress without real code edits.
    """
    changed = False
    issues = state.get("issues", {})
    for key in list(issues.keys()):
        if issues[key]:
            issues[key] = issues[key][1:]  # remove first issue (simulate fix)
            changed = True
    state["issues"] = issues
    return state
