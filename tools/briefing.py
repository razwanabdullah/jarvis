"""Daily briefing tools: weather, news, Gmail and a simple to-do list."""
import json
import urllib.parse
from datetime import datetime

import feedparser
import requests

import config
from tools import tool

WEATHER_CODES = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain",
    65: "heavy rain", 71: "light snow", 73: "snow", 75: "heavy snow", 80: "rain showers",
    81: "rain showers", 82: "heavy rain showers", 95: "thunderstorm", 96: "thunderstorm with hail",
    99: "thunderstorm with hail",
}


@tool("Get the current weather and today's forecast for a city (defaults to the user's city).",
      city=("string", "City name", False))
def get_weather(city=None):
    city = city or config.HOME_CITY
    geo = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                       params={"name": city, "count": 1}, timeout=10).json()
    if not geo.get("results"):
        return f"I couldn't find a city called {city}."
    place = geo["results"][0]
    data = requests.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": place["latitude"], "longitude": place["longitude"],
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
        "timezone": "auto", "forecast_days": 1}, timeout=10).json()
    cur, day = data["current"], data["daily"]
    return {
        "city": place["name"], "country": place.get("country"),
        "now": f"{cur['temperature_2m']}°C, feels like {cur['apparent_temperature']}°C, "
               f"{WEATHER_CODES.get(cur['weather_code'], 'mixed')}",
        "humidity_percent": cur["relative_humidity_2m"],
        "today_high_low": f"{day['temperature_2m_max'][0]}°C / {day['temperature_2m_min'][0]}°C",
        "chance_of_rain_percent": day["precipitation_probability_max"][0],
    }


@tool("Get the latest news headlines, either top stories or about a topic.",
      topic=("string", "Optional topic, e.g. 'banking', 'AI', 'cricket'", False))
def get_news(topic=None, limit=6):
    region = config.NEWS_REGION
    params = f"hl=en-{region}&gl={region}&ceid={region}:en"
    if topic:
        url = f"https://news.google.com/rss/search?q={urllib.parse.quote(topic)}&{params}"
    else:
        url = f"https://news.google.com/rss?{params}"
    feed = feedparser.parse(url)
    items = [{"title": e.title, "published": e.get("published", "")} for e in feed.entries[:limit]]
    return items or "I couldn't load the news right now."


# ── Gmail (optional) ─────────────────────────────────────────────────────────
GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def _gmail_service():
    creds_file = config.BASE_DIR / "credentials.json"
    if not creds_file.exists():  # also accept Google's downloaded name, client_secret_....json
        found = sorted(config.BASE_DIR.glob("client_secret*.json"))
        creds_file = found[0] if found else creds_file
    token_file = config.DATA_DIR / "gmail_token.json"
    if not creds_file.exists():
        return None
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), GMAIL_SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(creds_file), GMAIL_SCOPES)
            creds = flow.run_local_server(port=0)
        token_file.write_text(creds.to_json())
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


@tool("Check the user's Gmail for unread messages in the inbox (read-only).",
      max_results=("integer", "How many emails to list (default 5)", False))
def check_email(max_results=5):
    service = _gmail_service()
    if service is None:
        return "Gmail isn't connected yet. See 'Connect Gmail' in the README."
    resp = service.users().messages().list(userId="me", q="is:unread in:inbox newer_than:2d",
                                           maxResults=int(max_results)).execute()
    msgs = resp.get("messages", [])
    out = []
    for m in msgs:
        full = service.users().messages().get(userId="me", id=m["id"], format="metadata",
                                              metadataHeaders=["From", "Subject"]).execute()
        headers = {h["name"]: h["value"] for h in full["payload"]["headers"]}
        out.append({"from": headers.get("From", ""), "subject": headers.get("Subject", ""),
                    "snippet": full.get("snippet", "")[:140]})
    return {"unread_count_shown": len(out), "emails": out} if out else "No unread emails."


# ── To-do list ───────────────────────────────────────────────────────────────
TODO_FILE = config.DATA_DIR / "todos.json"


def _load_todos():
    if TODO_FILE.exists():
        return json.loads(TODO_FILE.read_text(encoding="utf-8"))
    return []


def _save_todos(todos):
    TODO_FILE.write_text(json.dumps(todos, indent=2, ensure_ascii=False), encoding="utf-8")


@tool("Add an item to the user's to-do list.", task=("string", "What needs doing"))
def add_todo(task):
    todos = _load_todos()
    todos.append({"task": task, "done": False, "added": datetime.now().isoformat(timespec="minutes")})
    _save_todos(todos)
    return f"Added: {task}"


@tool("List the user's open to-do items.")
def list_todos():
    open_items = [t["task"] for t in _load_todos() if not t["done"]]
    return open_items or "Your to-do list is empty."


@tool("Mark a to-do item as done.", task=("string", "Words from the task to tick off"))
def complete_todo(task):
    todos = _load_todos()
    for t in todos:
        if not t["done"] and task.lower() in t["task"].lower():
            t["done"] = True
            _save_todos(todos)
            return f"Done: {t['task']}"
    return f"I couldn't find an open task matching '{task}'."
