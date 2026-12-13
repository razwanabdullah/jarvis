"""Tool registry. Each tool is a plain Python function plus a description for Claude."""

TOOLS = []          # tool definitions sent to Claude
_FUNCTIONS = {}     # name -> python function


def tool(description, **params):
    """Register a function as a tool.

    params: name=(json_type, description) for required parameters,
            name=(json_type, description, False) for optional ones.
    """
    def wrap(fn):
        properties, required = {}, []
        for pname, spec in params.items():
            ptype, pdesc = spec[0], spec[1]
            optional = len(spec) > 2 and spec[2] is False
            properties[pname] = {"type": ptype, "description": pdesc}
            if not optional:
                required.append(pname)
        TOOLS.append({"name": fn.__name__, "description": description,
                      "input_schema": {"type": "object", "properties": properties,
                                       "required": required}})
        _FUNCTIONS[fn.__name__] = fn
        return fn
    return wrap


def _console_permission(question):
    answer = input(f"\n{question}\nAllow? [y/N] ").strip().lower()
    return answer in ("y", "yes")


# Replaced by the app (Yes/No popup). Every risky tool calls this first.
permission_handler = _console_permission


def ask_permission(question):
    return bool(permission_handler(question))


def run_tool(name, args):
    if name not in _FUNCTIONS:
        raise ValueError(f"Unknown tool {name}")
    return _FUNCTIONS[name](**(args or {}))


# Import the tool modules so they register themselves.
from tools import pc, briefing, work, extras, control  # noqa: E402,F401
