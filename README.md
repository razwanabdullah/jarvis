# J.A.R.V.I.S.: a personal AI assistant for Windows

[![tests](https://github.com/razwanabdullah/jarvis/actions/workflows/tests.yml/badge.svg)](https://github.com/razwanabdullah/jarvis/actions/workflows/tests.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![Claude API](https://img.shields.io/badge/Claude%20API-tool%20use%20%2B%20vision-d97757)

A voice-controlled desktop assistant powered by Claude. Talk to it ("Hey Jarvis..."), and it can
see your screen, control your PC, run your morning briefing, and write your documents. It all runs
from a sci-fi HUD.

**Live demo:** [razwanabdullah.github.io/jarvis](https://razwanabdullah.github.io/jarvis/). Replays sample conversations in your browser (no AI calls, no install).

![Jarvis HUD](docs/hud.png)

## What it can do

| Area | Examples |
|---|---|
| **Voice** | Say *"Hey Jarvis"* (offline wake word), click the core, or type. Replies in a natural British voice. |
| **Control your PC** | *"Open Excel"*, *"Switch to Chrome"*, *"Type this email for me"*, *"Press Ctrl+S"*, *"Scroll down"*, *"Close Notepad"* |
| **See your screen** | *"What's this error on my screen?"*, *"Click the Submit button"*. It looks, acts, then checks its work. |
| **Files** | *"Find my budget report"*, *"Back up my CV to Documents"*, *"Make a folder called Reports on the Desktop"* |
| **System** | Volume, brightness, media keys, timers, lock/sleep/restart, any PowerShell command |
| **Daily briefing** | *"Good morning"* → weather, unread Gmail, to-dos and top news in one short summary |
| **Work helper** | *"Summarise this PDF"*, *"Draft an office note about..."* (saved as Word), *"Quiz me on project risk management"* |
| **Memory** | *"Remember that my notice period is 30 days"*. It remembers across sessions. |

### Safety first
Anything risky (running a command, deleting or force-quitting, closing windows, shutdown/restart)
shows an **ALLOW / DENY** card first. Deleted files go to the Recycle Bin. Slam the mouse into a
screen corner to stop any mouse/keyboard action instantly.

## Setup (about 5 minutes)

1. Install **Python 3.11+** from [python.org](https://www.python.org/downloads/) and tick
   **"Add python.exe to PATH"** during install.
2. Get an **Anthropic API key** at [platform.claude.com/settings/keys](https://platform.claude.com/settings/keys).
3. Double-click **`setup.bat`**. It installs everything into a private `.venv` folder.
4. Open the **`.env`** file in Notepad and paste your key after `ANTHROPIC_API_KEY=`.
5. Double-click **`run.bat`**. Jarvis opens and greets you.

Prefer a plain terminal? Use `run_console.bat` (press Enter to talk, or type).

### Connect Gmail (optional)
1. In [Google Cloud Console](https://console.cloud.google.com), create a project and enable the **Gmail API**.
2. Create an **OAuth client ID** (type: *Desktop app*), download it, and save it in this folder as `credentials.json`.
3. Ask Jarvis to check your email. A browser window opens once to sign in. Access is **read-only**.

## Settings
Edit `.env`:

| Setting | What it does |
|---|---|
| `JARVIS_MODEL` | `claude-sonnet-5-5` (smartest) or `claude-haiku-5-5` (faster, cheaper) |
| `JARVIS_VOICE` | Any Microsoft neural voice, e.g. `en-GB-RyanNeural`, `en-US-GuyNeural`, `en-GB-SoniaNeural` |
| `JARVIS_CITY` / `JARVIS_NEWS_REGION` | Weather city and news country |
| `JARVIS_BRIEFING_ON_START` | `1` to get your briefing every time Jarvis starts |

To give Jarvis background about you (your job, projects, interests), write a few lines in an
`about_me.txt` file next to `app.py`. It stays on your PC and is never committed.

## How it works

```
 mic ──► wake word (openWakeWord, offline) ──► speech-to-text ──► Claude (tool use)
                                                                     │
        HUD (pywebview) ◄── reply ◄── neural voice (edge-tts) ◄──────┤
                                                                     ▼
            32 tools: apps · windows · mouse/keyboard · files · PowerShell · screen
                      weather · news · Gmail · to-dos · documents · memory
```

Claude decides which tools to call, Jarvis runs them, and the results go back to Claude until the
task is done. Screenshots are sent only when needed and dropped from the history afterwards to
keep costs low.

```
app.py            HUD window and app logic
main.py           Terminal version
brain.py          Claude conversation + tool loop
voice.py          Listening and speaking
wake.py           "Hey Jarvis" wake word
tools/            pc.py · control.py · briefing.py · work.py · extras.py
ui/index.html     The HUD
```

### Design decisions
- **One tool registry.** Each skill is a plain Python function with a `@tool(...)` decorator that
  also builds its JSON schema for Claude, so the code and the schema can't drift apart. Tests check
  every schema against its function signature.
- **Bounded agent loop.** At most 25 tool rounds per request. Tool errors go back to Claude as
  `is_error` results instead of crashing, and a failed request is rolled back so the history is
  never left half-finished.
- **Cost control.** Screenshots are dropped from the history once answered, old turns are trimmed
  only at a clean user message, and tool output is capped at 12,000 characters.
- **Human in the loop.** Commands, deletes, force-quits and power actions all go through one
  `ask_permission` hook (a Yes/No card in the HUD, a prompt in the console).

## Tests
The core runs on any OS, so it is tested on Linux and Windows with Python 3.11 and 3.13 on every
push. Claude and the network are replaced by fakes, so the tests need no API key.

```
pip install -r requirements-dev.txt
pytest
```

They cover the agent loop (tool round trips, error reporting, retries, history trimming), all 32
tool schemas, memory and to-dos, reading and writing documents, weather parsing, and the safety
prompts (a denied delete or command never runs).

## Tech
Python · Anthropic Claude API (tool use, vision) · pywebview · SpeechRecognition · edge-tts ·
openWakeWord · PyAutoGUI · Gmail API · Open-Meteo

## Licence

MIT. See [LICENSE](LICENSE).

## Author
**Razwan Abdullah**
[GitHub](https://github.com/razwanabdullah) · [LinkedIn](https://www.linkedin.com/in/razwan-abdullah/)

*Fan-made personal project. Not affiliated with Marvel.*
