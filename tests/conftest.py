"""Shared test setup.

Jarvis is a Windows desktop app, but its core (the Claude tool loop, the tool registry,
memory, to-dos, documents and file safety checks) is plain Python. These tests run that
core on any OS, with Claude and the network replaced by fakes, and keep every file they
write inside a temporary folder.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config  # noqa: E402
import tools  # noqa: E402
from tools import briefing, extras  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    """Point memory, to-dos and saved documents at a temp folder."""
    monkeypatch.setattr(extras, "MEMORY_FILE", tmp_path / "memory.json")
    monkeypatch.setattr(briefing, "TODO_FILE", tmp_path / "todos.json")
    monkeypatch.setattr(config, "NOTES_DIR", tmp_path / "notes")
    monkeypatch.setattr(config, "ABOUT_FILE", tmp_path / "about_me.txt")
    return tmp_path


@pytest.fixture
def permission(monkeypatch):
    """Answer the ALLOW / DENY prompt automatically and record what was asked."""
    asked = []

    def set_answer(answer):
        def handler(question):
            asked.append(question)
            return answer
        monkeypatch.setattr(tools, "permission_handler", handler)
        return asked

    return set_answer
