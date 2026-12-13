"""The Claude tool loop, tested with a scripted fake client (no API calls)."""
from types import SimpleNamespace as NS

import pytest

import brain
import tools


def text(t):
    return NS(type="text", text=t)


def tool_use(name, args, id_="tu_1"):
    return NS(type="tool_use", name=name, input=args, id=id_)


def response(*blocks, stop="end_turn"):
    return NS(content=list(blocks), stop_reason=stop)


class FakeClient:
    """Returns scripted responses and records every request."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def echo_tool():
    @tools.tool("Echo text back.", text=("string", "Text"))
    def _echo(text):
        return f"echo: {text}"

    @tools.tool("Always fails.")
    def _boom():
        raise RuntimeError("disk on fire")

    yield
    for name in ("_echo", "_boom"):
        tools._FUNCTIONS.pop(name)
    del tools.TOOLS[-2:]


def test_plain_reply():
    client = FakeClient(response(text("Good evening, sir.")))
    b = brain.Brain(client=client)
    assert b.ask("hello") == "Good evening, sir."
    call = client.calls[0]
    assert call["messages"] == [{"role": "user", "content": "hello"}]
    assert call["tools"] is tools.TOOLS
    assert "Jarvis" in call["system"]


def test_tool_round_trip(echo_tool):
    client = FakeClient(
        response(tool_use("_echo", {"text": "hi"}), stop="tool_use"),
        response(text("Done.")),
    )
    seen = []
    b = brain.Brain(client=client)
    assert b.ask("echo hi", on_tool=lambda n, a: seen.append((n, a))) == "Done."
    assert seen == [("_echo", {"text": "hi"})]
    result = client.calls[1]["messages"][-1]["content"][0]
    assert result == {"type": "tool_result", "tool_use_id": "tu_1",
                      "content": "echo: hi", "is_error": False}


def test_tool_error_is_reported_to_claude(echo_tool):
    client = FakeClient(
        response(tool_use("_boom", {}), stop="tool_use"),
        response(text("That failed.")),
    )
    brain.Brain(client=client).ask("break it")
    result = client.calls[1]["messages"][-1]["content"][0]
    assert result["is_error"] is True
    assert "disk on fire" in result["content"]


def test_long_tool_output_is_capped(echo_tool):
    client = FakeClient(
        response(tool_use("_echo", {"text": "x" * 50000}), stop="tool_use"),
        response(text("ok")),
    )
    brain.Brain(client=client).ask("big")
    assert len(client.calls[1]["messages"][-1]["content"][0]["content"]) == 12000


def test_pause_turn_continues():
    client = FakeClient(response(text("thinking..."), stop="pause_turn"), response(text("Finished.")))
    assert brain.Brain(client=client).ask("long job") == "Finished."
    assert len(client.calls) == 2


def test_failed_request_leaves_history_unchanged():
    client = FakeClient(response(text("first")), ConnectionError("offline"))
    b = brain.Brain(client=client)
    b.ask("one")
    before = list(b.history)
    with pytest.raises(ConnectionError):
        b.ask("two")
    assert b.history == before


def test_gives_up_after_too_many_tool_rounds(echo_tool):
    loop = [response(tool_use("_echo", {"text": "again"}), stop="tool_use")] * 25
    reply = brain.Brain(client=FakeClient(*loop)).ask("loop forever")
    assert "too many steps" in reply


def test_screenshots_are_dropped_after_the_answer():
    b = brain.Brain(client=FakeClient())
    b.history = [{"role": "user", "content": [{
        "type": "tool_result", "tool_use_id": "t",
        "content": [{"type": "image", "source": {}}, {"type": "text", "text": "Screenshot taken"}]}]}]
    b._drop_old_images()
    assert b.history[0]["content"][0]["content"] == [{"type": "text", "text": "Screenshot taken"}]


def test_thinking_blocks_are_stripped():
    b = brain.Brain(client=FakeClient())
    b.history = [{"role": "assistant", "content": [
        NS(type="thinking", thinking="..."), NS(type="text", text="Hi")]}]
    b._strip_thinking()
    assert [blk.type for blk in b.history[0]["content"]] == ["text"]


def test_trim_history_only_cuts_at_a_plain_user_message():
    b = brain.Brain(client=FakeClient())
    b.history = []
    for i in range(20):
        b.history += [
            {"role": "user", "content": f"q{i}"},
            {"role": "assistant", "content": [NS(type="tool_use")]},
            {"role": "user", "content": [{"type": "tool_result"}]},
        ]
    b._trim_history(keep=10)
    assert len(b.history) <= 10
    first = b.history[0]
    assert first["role"] == "user" and isinstance(first["content"], str)


def test_memory_and_about_me_reach_the_system_prompt(isolated_data):
    from tools.extras import remember
    remember("Notice period is 30 days")
    (isolated_data / "about_me.txt").write_text("Works in digital banking.")
    system = brain.Brain(client=FakeClient())._system()
    assert "- Notice period is 30 days" in system
    assert "Works in digital banking." in system
