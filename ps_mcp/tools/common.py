"""
Shared helpers for Plant Simulation MCP tools.
"""

import json
from typing import Any, Iterable, List, Tuple


def ok(**kwargs) -> dict:
    data = {"success": True}
    data.update(kwargs)
    return data


def fail(error: str, **kwargs) -> dict:
    data = {"success": False, "error": error}
    data.update(kwargs)
    return data


def result(data: Any = None, error: str = "", **kwargs) -> dict:
    """
    Return a normalized response shape for new tools.

    Existing tools keep using ok/fail for compatibility. New tools can use this
    helper when a nested data payload is clearer for clients.
    """
    if error:
        response = {"success": False, "error": error}
        response.update(kwargs)
        return response
    response = {"success": True, "data": data if data is not None else {}}
    response.update(kwargs)
    return response


def parse_value(value: Any) -> Any:
    """Convert simple string values from MCP clients to COM-friendly types."""
    if not isinstance(value, str):
        return value

    text = value.strip()
    lower = text.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    if lower in ("none", "null", "void"):
        return None

    try:
        return int(text)
    except ValueError:
        pass

    try:
        return float(text)
    except ValueError:
        return value


def parse_json_or_csv(value: str) -> List[str]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
        if isinstance(parsed, list):
            return [str(item).strip() for item in parsed if str(item).strip()]
    except json.JSONDecodeError:
        pass
    return [part.strip() for part in value.split(",") if part.strip()]


def parse_assignments(value: str) -> List[Tuple[str, Any]]:
    """
    Parse either JSON object or simple "Attr=Value,Other=Value" assignments.
    """
    if not value:
        return []
    try:
        parsed = json.loads(value)
        if isinstance(parsed, dict):
            return [(str(k), parse_value(v)) for k, v in parsed.items()]
    except json.JSONDecodeError:
        pass

    assignments: List[Tuple[str, Any]] = []
    for part in value.split(","):
        if "=" not in part:
            continue
        key, raw = part.split("=", 1)
        key = key.strip()
        if key:
            assignments.append((key, parse_value(raw.strip())))
    return assignments


def simtalk_literal(value: Any) -> str:
    """Render a Python value as a small SimTalk literal."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "void"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'


def method_path_to_ref(method_path: str) -> str:
    if "&" in method_path:
        return method_path
    last_dot = method_path.rfind(".")
    if last_dot >= 0:
        return f"{method_path[:last_dot + 1]}&{method_path[last_dot + 1:]}"
    return f"&{method_path}"


def join_path(parent_path: str, name: str) -> str:
    if not parent_path:
        return f".{name}"
    return f"{parent_path.rstrip('.')}.{name}"


def unique_items(items: Iterable[str]) -> List[str]:
    seen = set()
    result = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
