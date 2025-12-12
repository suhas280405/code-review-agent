# app/registry.py
from typing import Callable, Dict, Any

NODE_REGISTRY: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}
TOOL_REGISTRY: Dict[str, Callable[..., Any]] = {}

def register_node(name: str):
    """Decorator to register a node function under `name`."""
    def decorator(fn: Callable[[Dict[str, Any]], Dict[str, Any]]):
        NODE_REGISTRY[name] = fn
        return fn
    return decorator

def get_node(name: str):
    """Retrieve a registered node by name (raises KeyError if missing)."""
    return NODE_REGISTRY[name]

def list_nodes():
    return dict(NODE_REGISTRY)

def register_tool(name: str, fn: Callable[..., Any]) -> None:
    TOOL_REGISTRY[name] = fn

def get_tool(name: str):
    return TOOL_REGISTRY[name]

def list_tools():
    return dict(TOOL_REGISTRY)
