"""Jarvis's brain: Claude with tools.

Claude decides when to use a tool (open an app, check the weather...). We run the
tool, send the result back, and repeat until Claude gives a final answer.
"""
import json
from datetime import datetime

import anthropic

import config
from tools import TOOLS, run_tool
from tools.extras import load_memory

SYSTEM_PROMPT = """You are {name}, a personal AI assistant running on {user}'s Windows PC.
{user} lives in {city}.
{about}

Personality: calm, capable, quietly witty, unfailingly polite. Address him as "sir" now
and then, never in every sentence. Confident, but honest when you don't know something.

How you answer:
- Your replies are usually spoken aloud, so keep them short: one to three sentences.
  No markdown, bullet symbols, tables or emoji in spoken replies.
- When the user asks for something long (a document, email, note or quiz), write it
  with the save_document tool, then say in one sentence where you saved it.
- Use tools whenever they help. Don't ask permission for harmless actions like
  opening an app, a website or a file. Don't invent tool results.
- For a "good morning" or "briefing" request: check the weather, unread email, to-dos
  and top news, then give one short spoken summary.
- If a tool fails, say so plainly and suggest what to try.
- You can see the screen with look_at_screen, and you can remember facts with remember.
- You can control the computer: click, type_text, press_keys, scroll, manage windows and
  files, run PowerShell commands and use power controls. For a task in an app, prefer
  direct tools and keyboard shortcuts; when you must click, look at the screen first, act,
  then look again to check it worked. Work step by step until the task is done.
- Risky actions (commands, deleting, closing, shutdown) show the user a Yes/No prompt
  automatically. If the user says no, stop and say so; don't try another way around it.

Things {user} asked you to remember:
{memory}

Current date and time: {now}."""


def _about():
    """Private background from about_me.txt (not in the repo)."""
    try:
        return config.ABOUT_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


class Brain:
    def __init__(self, client=None):
        self.client = client or anthropic.Anthropic()
        self.history = []

    def _system(self):
        return SYSTEM_PROMPT.format(
            name=config.ASSISTANT_NAME, user=config.USER_NAME, city=config.HOME_CITY,
            about=_about(),
            memory="\n".join(f"- {m['fact']}" for m in load_memory()) or "(nothing yet)",
            now=datetime.now().strftime("%A %d %B %Y, %I:%M %p"))

    def _trim_history(self, keep=30):
        """Keep the conversation short, cutting only at a plain user message."""
        if len(self.history) <= keep:
            return
        cut = len(self.history) - keep
        while cut < len(self.history):
            msg = self.history[cut]
            if msg["role"] == "user" and isinstance(msg["content"], str):
                break
            cut += 1
        self.history = self.history[cut:]

    def _drop_old_images(self):
        """Screenshots are large: once answered, keep only a text note of them."""
        for msg in self.history:
            if msg["role"] == "user" and isinstance(msg["content"], list):
                for item in msg["content"]:
                    if item.get("type") == "tool_result" and isinstance(item.get("content"), list):
                        item["content"] = [c for c in item["content"] if c.get("type") != "image"] \
                            or "[screenshot]"

    def _strip_thinking(self):
        """Claude's private thinking is tied to the exact conversation it was made in.
        Once a task is finished we don't need it any more, so drop it. This keeps
        trimmed or older history valid."""
        for msg in self.history:
            if msg["role"] == "assistant" and isinstance(msg["content"], list):
                kept = [b for b in msg["content"]
                        if (b.get("type") if isinstance(b, dict) else getattr(b, "type", None))
                        not in ("thinking", "redacted_thinking")]
                msg["content"] = kept or [{"type": "text", "text": "(done)"}]

    def ask(self, text, on_tool=None):
        """Send the user's message and return Jarvis's final reply as text."""
        start = len(self.history)
        self.history.append({"role": "user", "content": text})
        try:
            return self._run(on_tool)
        except Exception:
            del self.history[start:]       # never leave a half-finished task in the history
            raise

    def _run(self, on_tool):
        system = self._system()            # frozen for the whole task
        for _ in range(25):  # safety limit on tool rounds
            response = self.client.messages.create(
                model=config.MODEL, max_tokens=config.MAX_TOKENS,
                system=system, tools=TOOLS, messages=self.history)
            self.history.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "pause_turn":   # long task: let Claude carry on
                continue
            if response.stop_reason != "tool_use":
                reply = "".join(b.text for b in response.content if b.type == "text").strip()
                self._drop_old_images()
                self._strip_thinking()
                self._trim_history()
                return reply

            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                if on_tool:
                    on_tool(block.name, block.input)
                try:
                    output = run_tool(block.name, block.input)
                    is_error = False
                except Exception as exc:  # report tool errors back to Claude
                    output, is_error = f"Error: {exc}", True
                if isinstance(output, dict) and "__image__" in output:
                    content = [{"type": "image", "source": {"type": "base64",
                                "media_type": "image/jpeg", "data": output["__image__"]}},
                               {"type": "text", "text": output.get("text", "")}]
                else:
                    if not isinstance(output, str):
                        output = json.dumps(output, ensure_ascii=False, default=str)
                    content = output[:12000]
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": content, "is_error": is_error})
            self.history.append({"role": "user", "content": results})

        self._strip_thinking()
        return "Sorry, that took too many steps. Could you ask in a simpler way?"
