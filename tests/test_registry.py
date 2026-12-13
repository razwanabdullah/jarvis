"""The tool definitions sent to Claude must be valid JSON Schema and match the code."""
import inspect

import pytest

import tools
from tools import TOOLS, run_tool

JSON_TYPES = {"string", "integer", "number", "boolean", "object", "array"}


def test_tool_names_are_unique():
    names = [t["name"] for t in TOOLS]
    assert len(names) == len(set(names))


def test_registry_has_all_tools():
    # README promises 32 tools; keep docs and code in step.
    assert len(TOOLS) == 32


@pytest.mark.parametrize("spec", TOOLS, ids=lambda t: t["name"])
def test_schema_is_valid(spec):
    schema = spec["input_schema"]
    assert spec["description"].strip()
    assert schema["type"] == "object"
    for name, prop in schema["properties"].items():
        assert prop["type"] in JSON_TYPES, name
        assert prop["description"].strip(), name
    assert set(schema["required"]) <= set(schema["properties"])


@pytest.mark.parametrize("spec", TOOLS, ids=lambda t: t["name"])
def test_schema_matches_function_signature(spec):
    """Every required parameter exists on the Python function, and every function
    parameter without a default is required in the schema."""
    fn = tools._FUNCTIONS[spec["name"]]
    params = inspect.signature(fn).parameters
    schema = spec["input_schema"]
    for name in schema["properties"]:
        assert name in params, f"{spec['name']}: schema has unknown parameter {name}"
    no_default = {n for n, p in params.items() if p.default is inspect.Parameter.empty}
    assert no_default <= set(schema["required"])


def test_optional_parameter_marker():
    @tools.tool("demo", a=("string", "required"), b=("string", "optional", False))
    def _demo_tool(a, b=None):
        return a, b

    try:
        spec = TOOLS[-1]
        assert spec["name"] == "_demo_tool"
        assert spec["input_schema"]["required"] == ["a"]
        assert run_tool("_demo_tool", {"a": "x"}) == ("x", None)
    finally:
        TOOLS.pop()
        tools._FUNCTIONS.pop("_demo_tool")


def test_unknown_tool_raises():
    with pytest.raises(ValueError):
        run_tool("does_not_exist", {})
