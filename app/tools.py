# app/tools.py
import ast
from typing import Any, Dict, List, Tuple, Optional

# -- AST Parsing & Extraction -------------------------------------------------

def parse_python_code(code: str) -> Optional[ast.AST]:
    """Parse Python code into an AST. Returns None if parse fails."""
    try:
        return ast.parse(code)
    except SyntaxError:
        return None

def extract_function_metadata(code: str) -> List[Dict[str, Any]]:
    """
    Return metadata list for each function in `code`.
    Each entry: {name, lineno, end_lineno, args (list), src (str)}
    """
    tree = parse_python_code(code)
    if tree is None:
        return []

    lines = code.splitlines()
    result = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            start = getattr(node, "lineno", None)
            end = getattr(node, "end_lineno", None)
            if start is not None and end is not None:
                # end_lineno is inclusive per ast
                src = "\n".join(lines[start - 1:end])
            else:
                # fallback: try ast.get_source_segment
                try:
                    src = ast.get_source_segment(code, node) or ""
                except Exception:
                    src = ""
            args = [a.arg for a in node.args.args]
            result.append({
                "name": node.name,
                "lineno": start,
                "end_lineno": end,
                "args": args,
                "src": src,
                "node": node  # NOTE: nodes are not JSON-serializable; remove before storing to persistent state
            })
    return result

# -- Metrics ---------------------------------------------------------------

def compute_cyclomatic_complexity(func_node: ast.FunctionDef) -> int:
    """
    Heuristic cyclomatic count:
    base 1 + counts of branching nodes.
    """
    count = 0
    for node in ast.walk(func_node):
        if isinstance(node, (ast.If, ast.For, ast.While, ast.With, ast.Try, ast.AsyncFor, ast.AsyncWith)):
            count += 1
        elif isinstance(node, ast.BoolOp):
            # BoolOp with n values increases complexity by n-1
            count += max(0, len(node.values) - 1)
        elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            count += 1
    return 1 + count

def compute_nesting_depth(func_node: ast.FunctionDef) -> int:
    """Return maximum nesting depth of control structures inside function."""
    max_depth = 0
    def visit(node, depth):
        nonlocal max_depth
        max_depth = max(max_depth, depth)
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.AsyncFor, ast.AsyncWith)):
                visit(child, depth + 1)
            else:
                visit(child, depth)
    visit(func_node, 0)
    return max_depth

def get_function_length(func_meta: Dict[str, Any]) -> int:
    """Compute number of lines in the function using lineno & end_lineno if present."""
    start = func_meta.get("lineno")
    end = func_meta.get("end_lineno")
    if start is None or end is None:
        src = func_meta.get("src", "")
        return len(src.splitlines())
    return max(0, end - start + 1)

# -- Simple detectors -------------------------------------------------------

def has_docstring(func_node: ast.FunctionDef) -> bool:
    return ast.get_docstring(func_node) is not None

def count_parameters(func_meta: Dict[str, Any]) -> int:
    return len(func_meta.get("args", []))

def contains_todo_comments(src: str) -> bool:
    for line in src.splitlines():
        if "TODO" in line or "FIXME" in line:
            return True
    return False

def has_long_lines(src: str, max_len: int = 120) -> bool:
    for line in src.splitlines():
        if len(line) > max_len:
            return True
    return False

# -- Scoring helpers -------------------------------------------------------

ISSUE_WEIGHTS = {
    "long_function": 10,
    "high_complexity": 15,
    "missing_docstring": 3,
    "many_parameters": 5,
    "deep_nesting": 8,
    "todo_comment": 2,
    "long_line": 4
}

def compute_penalty(issues_by_fn: Dict[str, List[str]], complexities: Dict[str, int]) -> int:
    """
    Sum penalty given issues and complexities. Return total penalty (non-negative).
    """
    total = 0
    for fn_key, issues in issues_by_fn.items():
        # sum issue weights
        for iss in issues:
            total += ISSUE_WEIGHTS.get(iss, 5)
        # apply complexity penalty only if the function has detected issues
        # and the specific 'high_complexity' issue is NOT already present
        if issues and "high_complexity" not in issues:
            comp = complexities.get(fn_key, 1)
            total += max(0, comp - 3) * 2
    return total

def normalize_score(raw_score: int) -> int:
    if raw_score < 0:
        return 0
    if raw_score > 100:
        return 100
    return raw_score

# In app/tools.py (add these helpers)

import re

def contains_eval_exec(src: str) -> bool:
    # naive detection for eval/exec usage
    return bool(re.search(r"\b(eval|exec)\s*\(", src))

def contains_sql_concat(src: str) -> bool:
    # naive: detect string concatenation building queries or %-formatting with variables
    patterns = [
        r"\+ *[A-Za-z_][A-Za-z0-9_]*",           # "... " + var
        r"%\s*[" r"'\"]?%?[sdf]"                 # "%s" formatting (less reliable)
    ]
    return any(re.search(p, src) for p in patterns)

def has_broad_except(src: str) -> bool:
    return bool(re.search(r"except\s+Exception\s*:", src)) or bool(re.search(r"except\s*:", src))

def has_global_mutable(src: str) -> bool:
    # detect top-level = {} or [] simple heuristic (avoid false positives)
    return bool(re.search(r"^[A-Z0-9_]+\s*=\s*(\{\}|list\(\)|\[\])", src, flags=re.MULTILINE))


# Register commonly used helpers into the tool registry for discoverability
try:
    from app import registry as _reg
    _reg.register_tool("parse_python_code", parse_python_code)
    _reg.register_tool("extract_function_metadata", extract_function_metadata)
    _reg.register_tool("compute_cyclomatic_complexity", compute_cyclomatic_complexity)
    _reg.register_tool("compute_nesting_depth", compute_nesting_depth)
    _reg.register_tool("get_function_length", get_function_length)
    _reg.register_tool("has_docstring", has_docstring)
    _reg.register_tool("count_parameters", count_parameters)
    _reg.register_tool("contains_todo_comments", contains_todo_comments)
    _reg.register_tool("has_long_lines", has_long_lines)
except Exception:
    # avoid import-time hard failures (useful for tests or partial imports)
    pass
