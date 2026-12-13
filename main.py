"""Jarvis: a personal voice assistant for Windows, powered by Claude.

Run:  python main.py
Press Enter to talk, or type a message. Type 'quit' to exit.
"""
import ctypes
import os
import platform
import sys

if platform.system() == "Windows":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

from rich.console import Console
from rich.panel import Panel

import config

console = Console()

BANNER = r"""
      ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗
      ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝
      ██║███████║██████╔╝██║   ██║██║███████╗
 ██   ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║
 ╚█████╔╝██║  ██║██║  ██║ ╚████╔╝ ██║███████║
  ╚════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝"""


def main():
    console.print(BANNER, style="bold cyan")
    console.print(f"  Personal assistant for {config.USER_NAME}  ·  brain: {config.MODEL}\n",
                  style="dim")

    if not os.getenv("ANTHROPIC_API_KEY"):
        console.print(Panel("No Anthropic API key found.\n\nCopy [bold].env.example[/] to "
                            "[bold].env[/] and paste your key after ANTHROPIC_API_KEY=",
                            title="Setup needed", border_style="red"))
        sys.exit(1)

    from brain import Brain
    import voice
    from tools import pc

    def say(text):
        console.print(f"[bold cyan]{config.ASSISTANT_NAME}:[/] {text}\n")
        voice.speak(text)

    pc.announce = say  # timers speak when they ring
    brain = Brain()

    def show_tool(name, args):
        nice = ", ".join(f"{k}={v!r}" for k, v in (args or {}).items() if k != "content")
        console.print(f"  [dim]⚙ {name}({nice})[/]")

    def handle(text):
        console.print("[cyan]Thinking...[/]")
        reply = brain.ask(text, on_tool=show_tool)
        say(reply)

    if config.BRIEFING_ON_START:
        handle("Good morning. Give me my briefing.")
    else:
        say(f"Online and ready, {config.USER_NAME}.")

    while True:
        try:
            typed = console.input("[dim]Press Enter to talk, or type › [/]").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if typed.lower() in ("quit", "exit", "q", "bye"):
            say("Goodbye, sir.")
            break
        if typed:
            text = typed
        else:
            console.print("[bold green]🎙  Listening...[/]")
            try:
                text = voice.listen()
            except Exception as exc:
                console.print(f"[red]Microphone problem: {exc}[/]")
                continue
            if not text:
                console.print("[dim]I didn't catch that.[/]\n")
                continue
            console.print(f"[bold]You:[/] {text}")
        try:
            handle(text)
        except Exception as exc:
            console.print(f"[red]Something went wrong: {exc}[/]\n")


if __name__ == "__main__":
    main()
