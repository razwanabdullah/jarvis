"""Memory, to-dos, documents, weather parsing and the safety prompts on risky actions."""
from tools import briefing, control, extras, work


# ── Memory ─────────────────────────────────────────────────────────────────
def test_remember_and_forget():
    extras.remember("My manager is Hasan")
    extras.remember("I prefer tea")
    assert [m["fact"] for m in extras.load_memory()] == ["My manager is Hasan", "I prefer tea"]
    assert extras.forget("hasan") == "Forgot 1 item(s)."
    assert [m["fact"] for m in extras.load_memory()] == ["I prefer tea"]
    assert extras.forget("coffee") == "I had nothing matching that."


def test_corrupt_memory_file_is_ignored():
    extras.MEMORY_FILE.write_text("{not json")
    assert extras.load_memory() == []


# ── To-dos ─────────────────────────────────────────────────────────────────
def test_todo_lifecycle():
    assert briefing.list_todos() == "Your to-do list is empty."
    briefing.add_todo("Send the sprint report")
    briefing.add_todo("Book dentist")
    assert briefing.complete_todo("sprint") == "Done: Send the sprint report"
    assert briefing.list_todos() == ["Book dentist"]
    assert "couldn't find" in briefing.complete_todo("sprint")


# ── Weather (network mocked) ───────────────────────────────────────────────
class FakeResp:
    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data


def test_weather_summary(monkeypatch):
    def fake_get(url, params, timeout):
        if "geocoding" in url:
            return FakeResp({"results": [{"name": "Dhaka", "country": "Bangladesh",
                                          "latitude": 23.8, "longitude": 90.4}]})
        return FakeResp({
            "current": {"temperature_2m": 24, "apparent_temperature": 26,
                        "relative_humidity_2m": 70, "weather_code": 2},
            "daily": {"temperature_2m_max": [28], "temperature_2m_min": [19],
                      "precipitation_probability_max": [10]}})
    monkeypatch.setattr(briefing.requests, "get", fake_get)
    w = briefing.get_weather("Dhaka")
    assert w["now"] == "24°C, feels like 26°C, partly cloudy"
    assert w["today_high_low"] == "28°C / 19°C"


def test_weather_unknown_city(monkeypatch):
    monkeypatch.setattr(briefing.requests, "get", lambda *a, **k: FakeResp({}))
    assert "couldn't find" in briefing.get_weather("Atlantis")


# ── Documents ──────────────────────────────────────────────────────────────
def test_read_text_document(tmp_path):
    f = tmp_path / "notes.md"
    f.write_text("Quarterly risks: vendor delay.")
    assert work.read_document(str(f)) == "Quarterly risks: vendor delay."


def test_read_document_truncates_long_files(tmp_path):
    f = tmp_path / "long.txt"
    f.write_text("a" * 200)
    out = work.read_document(str(f), max_chars=50)
    assert out.startswith("a" * 50) and "document has 200 characters" in out


def test_read_document_errors(tmp_path):
    assert work.read_document(str(tmp_path / "missing.txt")).startswith("File not found")
    (tmp_path / "pic.png").write_bytes(b"\x89PNG")
    assert "can't read .png" in work.read_document(str(tmp_path / "pic.png"))


def test_docx_round_trip(monkeypatch):
    import config
    monkeypatch.setattr("tools.pc.open_file", lambda p: None)
    msg = work.save_document("Office note: Q3/Q4", "# Summary\n\nAll on track.")
    path = msg.removeprefix("Saved to ").strip()
    assert path.endswith(".docx") and str(config.NOTES_DIR) in path
    text = work.read_document(path)
    assert "Summary" in text and "All on track." in text


def test_safe_file_names():
    assert work._safe_name('Q3: "plan" / v2?') == "Q3 plan  v2"
    assert work._safe_name("???") == "Note"


# ── Safety: risky actions need permission ──────────────────────────────────
def test_delete_denied_keeps_the_file(tmp_path, permission):
    f = tmp_path / "budget.xlsx"
    f.write_text("data")
    asked = permission(False)
    assert control.manage_files("delete", str(f)) == "The user said no."
    assert f.exists() and "Recycle Bin" in asked[0]


def test_command_denied_never_runs(tmp_path, permission):
    marker = tmp_path / "ran"
    permission(False)
    assert control.run_command(f"touch {marker}", "test") == "The user said no."
    assert not marker.exists()


def test_copy_never_overwrites(tmp_path):
    src, dst = tmp_path / "a.txt", tmp_path / "b.txt"
    src.write_text("new")
    dst.write_text("old")
    assert "didn't overwrite" in control.manage_files("copy", str(src), str(dst))
    assert dst.read_text() == "old"


def test_rename_and_move(tmp_path):
    src = tmp_path / "draft.txt"
    src.write_text("x")
    control.manage_files("rename", str(src), "final.txt")
    assert (tmp_path / "final.txt").exists() and not src.exists()
    (tmp_path / "archive").mkdir()
    control.manage_files("move", str(tmp_path / "final.txt"), str(tmp_path / "archive"))
    assert (tmp_path / "archive" / "final.txt").exists()
