"""The web demo (docs/demo) must only show tools Jarvis really has, with real argument names."""
import json
import re
from pathlib import Path

from tools import TOOLS

DEMO = Path(__file__).resolve().parents[1] / "docs" / "demo" / "index.html"


def test_demo_uses_real_tools():
    html = DEMO.read_text(encoding="utf-8")
    scenarios = json.loads(re.search(r'id="scenarios">(.*?)</script>', html, re.S).group(1))
    schemas = {t["name"]: t["input_schema"] for t in TOOLS}
    for sc in scenarios:
        for call in sc["tools"]:
            assert call["name"] in schemas, call["name"]
            assert set(call["args"]) <= set(schemas[call["name"]]["properties"]), call["name"]
            assert set(schemas[call["name"]]["required"]) <= set(call["args"]), call["name"]
