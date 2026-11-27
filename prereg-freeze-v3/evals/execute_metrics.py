"""Conservative, reproducible execute classification; unknown syntax is work."""
import ast
import json


def call_name(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return ""
    return ".".join([node.id, *reversed(parts)])


def classify(code):
    try:
        tree = ast.parse(code)
    except (SyntaxError, TypeError, RecursionError):
        return "work"
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    names = [call_name(node.func) for node in calls]
    discovery = {"tools.search", "help", "print"}
    if calls and all(name in discovery for name in names) and any(
            name in ("tools.search", "help") for name in names):
        return "discovery"
    body = [node for node in tree.body if not isinstance(node, (ast.Import, ast.ImportFrom))]
    if len(body) == 1 and isinstance(body[0], ast.Expr):
        outer = body[0].value
        if (isinstance(outer, ast.Call) and isinstance(outer.func, ast.Name)
                and outer.func.id == "print" and len(outer.args) == 1
                and not outer.keywords and isinstance(outer.args[0], ast.Await)):
            inner = outer.args[0].value
            if isinstance(inner, ast.Call) and len(calls) == 2:
                name = call_name(inner.func)
                if name.startswith("tools.") and name != "tools.search":
                    return "probe"
    return "work"


def metrics(trace):
    counts = dict(discovery=0, probe=0, work=0)
    for call in trace:
        if call.get("server") == "codemode" and call.get("tool") == "execute":
            arguments = call.get("arguments") or {}
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except ValueError:
                    arguments = {}
            code = arguments.get("code") if isinstance(arguments, dict) else None
            counts[classify(code)] += 1
    return {f"{key}_executes": value for key, value in counts.items()}
