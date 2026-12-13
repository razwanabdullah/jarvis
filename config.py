"""Jarvis settings. Change these to make Jarvis your own."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Who is who
ASSISTANT_NAME = "Jarvis"
USER_NAME = os.getenv("JARVIS_USER_NAME", "there")
HOME_CITY = os.getenv("JARVIS_CITY", "London")
NEWS_REGION = os.getenv("JARVIS_NEWS_REGION", "US")  # country code for Google News

# The AI brain
MODEL = os.getenv("JARVIS_MODEL", "claude-sonnet-5-5")
MAX_TOKENS = 1024

# Voice
SPEECH_LANGUAGE = "en-US"                 # what you speak
VOICE = os.getenv("JARVIS_VOICE", "en-GB-RyanNeural")  # Microsoft neural voice used for replies
VOICE_RATE = "+5%"
SPEAK_REPLIES = os.getenv("JARVIS_SPEAK", "1") == "1"

# Behaviour
BRIEFING_ON_START = os.getenv("JARVIS_BRIEFING_ON_START", "0") == "1"

# Optional private notes about you (job, interests...), kept out of GitHub
ABOUT_FILE = BASE_DIR / "about_me.txt"

# Where Jarvis keeps its own files
DATA_DIR = BASE_DIR / "data"
NOTES_DIR = Path.home() / "Documents" / "Jarvis"
DATA_DIR.mkdir(exist_ok=True)
