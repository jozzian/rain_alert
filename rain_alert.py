#!/usr/bin/env python3
"""
rain_alert.py — Rain forecast alert bot via Telegram.

Fetches hourly precipitation data from Open-Meteo (MeteoSwiss ICON-CH model
for Switzerland) and sends Telegram alerts when rain is expected.

Location is resolved automatically from a Swiss postal code.
Alert messages are fully customisable via template files in the templates/ folder.

Two alert types:
  - 12h warning  (default threshold 50%, cooldown 12h)
  - 2h imminent  (default threshold 75%, cooldown  1h)

Telegram bot commands:
  /help     — overview of all commands
  /update   — current rain forecast for the next 12h
  /status   — bot status, last check, covered item status
  /covered  — confirms outdoor item is covered, suppresses alerts for N hours
  /off      — pause automatic alerts until /on
  /on       — resume automatic alerts
"""

import json
import logging
import os
import sys
import threading
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from string import Template

import requests
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID", "")

# Location — provide either POSTAL_CODE (Switzerland) or LATITUDE+LONGITUDE
POSTAL_CODE = os.getenv("POSTAL_CODE", "")
LATITUDE    = os.getenv("LATITUDE", "")
LONGITUDE   = os.getenv("LONGITUDE", "")

# 12h warning
PRECIP_THRESHOLD_12H = float(os.getenv("PRECIP_THRESHOLD",     "50"))
ALERT_COOLDOWN_12H   = float(os.getenv("ALERT_COOLDOWN_HOURS", "12"))
FORECAST_HOURS_12H   = int(os.getenv("FORECAST_HOURS",         "12"))

# 2h imminent warning
PRECIP_THRESHOLD_2H  = float(os.getenv("PRECIP_THRESHOLD_2H",  "75"))
ALERT_COOLDOWN_2H    = float(os.getenv("ALERT_COOLDOWN_2H",    "1"))
FORECAST_HOURS_2H    = int(os.getenv("FORECAST_HOURS_2H",      "2"))

# Minimum gap in seconds between the two alerts firing in the same run
ALERT_MIN_GAP_SEC    = int(os.getenv("ALERT_MIN_GAP_SECONDS",  "300"))

# Covered item settings
COVERED_HOURS        = float(os.getenv("COVERED_HOURS",  "6"))
COVERED_ITEM         = os.getenv("COVERED_ITEM",         "the outdoor sofa")

# Message personalisation
GREETING             = os.getenv("GREETING",  "love")
SIGN_OFF             = os.getenv("SIGN_OFF",  "I love you ❤️")

# Template directory
TEMPLATES_DIR        = Path(os.getenv("TEMPLATES_DIR", "templates"))

STATE_FILE           = Path(os.getenv("STATE_FILE", "/var/lib/rain_alert/state.json"))
CHECK_INTERVAL       = int(os.getenv("CHECK_INTERVAL_SECONDS", "1800"))

OPEN_METEO_FORECAST_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude={lat}&longitude={lon}"
    "&hourly=precipitation_probability,precipitation"
    "&forecast_days=2"
    "&timezone=Europe%2FZurich"
    "&models=icon_seamless"
)

OPEN_METEO_GEOCODING_URL = (
    "https://geocoding-api.open-meteo.com/v1/search"
    "?name={postcode}&count=5&language=en&format=json"
)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Location resolution
# ---------------------------------------------------------------------------

_resolved_lat: float | None = None
_resolved_lon: float | None = None
_resolved_name: str = "your location"


def is_valid_swiss_postcode(value: str) -> bool:
    """
    True if `value` looks like a Swiss PLZ: exactly four digits, 1000-9999.

    This is a format check, not a lookup against the real PLZ register, so a
    well-formed but nonexistent code still reaches the geocoder -- which is
    fine, because the geocoder is what rejects it.
    """
    value = value.strip()
    return len(value) == 4 and value.isdigit() and 1000 <= int(value) <= 9999


def resolve_location() -> tuple[float, float, str]:
    """
    Resolve coordinates from POSTAL_CODE or fall back to LATITUDE/LONGITUDE.
    Returns (lat, lon, place_name).

    This bot is Switzerland-only by design: POSTAL_CODE must be a Swiss PLZ
    and must geocode to a Swiss place, or resolution fails loudly.
    """
    global _resolved_lat, _resolved_lon, _resolved_name

    if _resolved_lat is not None:
        return _resolved_lat, _resolved_lon, _resolved_name

    # Option 1: postal code lookup (Swiss postcodes only)
    if POSTAL_CODE:
        if not is_valid_swiss_postcode(POSTAL_CODE):
            raise ValueError(
                f"POSTAL_CODE={POSTAL_CODE!r} is not a Swiss postcode. "
                "This bot only supports Switzerland: a Swiss PLZ is four "
                "digits (1000-9999). If you are outside Switzerland, this "
                "bot is not built for your location."
            )

        log.info("Resolving coordinates for postal code: %s", POSTAL_CODE)
        try:
            url  = OPEN_METEO_GEOCODING_URL.format(postcode=POSTAL_CODE)
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            results = resp.json().get("results", [])

            # Switzerland only. Do NOT fall back to non-Swiss results: the
            # geocoder matches place NAMES, not postal codes, so a code with
            # no Swiss match happily returns a foreign town (10115 -> New
            # York). Falling back would silently forecast the wrong place.
            ch_results = [r for r in results if r.get("country_code") == "CH"]

            if not ch_results:
                raise ValueError(
                    f"Postal code {POSTAL_CODE} did not match any Swiss "
                    "location. Check the code; this bot only supports "
                    "Switzerland."
                )

            if ch_results:
                best        = ch_results[0]
                lat         = float(best["latitude"])
                lon         = float(best["longitude"])
                name        = best.get("name", POSTAL_CODE)
                admin       = best.get("admin1", "")
                place_name  = f"{name}, {admin}" if admin else name

                _resolved_lat  = lat
                _resolved_lon  = lon
                _resolved_name = place_name

                log.info(
                    "Resolved postal code %s to %s (lat=%.4f, lon=%.4f)",
                    POSTAL_CODE, place_name, lat, lon,
                )
                return lat, lon, place_name
        except requests.RequestException as exc:
            # Transient network problem, not a bad postcode -- fall through
            # to explicit coordinates if the operator configured them.
            log.error("Geocoding request failed: %s", exc)

    # Option 2: explicit coordinates
    if LATITUDE and LONGITUDE:
        lat = float(LATITUDE)
        lon = float(LONGITUDE)
        _resolved_lat  = lat
        _resolved_lon  = lon
        _resolved_name = f"{lat:.4f}, {lon:.4f}"
        log.info("Using explicit coordinates: lat=%.4f lon=%.4f", lat, lon)
        return lat, lon, _resolved_name

    raise ValueError(
        "No location configured. Set POSTAL_CODE (a Swiss postcode) "
        "or LATITUDE + LONGITUDE in your .env file. This bot supports "
        "Switzerland only."
    )


# ---------------------------------------------------------------------------
# Template loading
# ---------------------------------------------------------------------------

def load_template(name: str) -> Template:
    """Load a message template file. Falls back to a built-in default."""
    path = TEMPLATES_DIR / name
    try:
        return Template(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        log.warning("Template %s not found — using built-in default.", name)
        return Template(BUILTIN_TEMPLATES.get(name, "⚠️ Missing template: $name"))


# Built-in fallback templates (used if template files are missing)
BUILTIN_TEMPLATES = {
    "12h_warning.txt": (
        "🌧 <b>Hey $greeting, rain is on the way!</b>\n\n"
        "Rain expected in the next 12 hours. Don't forget your umbrella! ☂️\n\n"
        "Make sure to cover $covered_item! 🛋️\n\n"
        "⏰ <b>First rain:</b> around $first_time ($first_prob% chance, ~$first_mm mm)\n"
        "$peak_line\n$total_line\n\n"
        "Send /covered once it's sorted!\n\n$sign_off"
    ),
    "2h_warning.txt": (
        "⚡ <b>Heads up $greeting — rain is about to start!</b>\n\n"
        "High chance of rain in the next 2 hours (from around $first_time, $first_prob%).\n\n"
        "🛋️ <b>Cover $covered_item now!</b>\n\n"
        "$total_line\n\n$sign_off"
    ),
    "covered_confirm.txt": (
        "✅ <b>Got it — $covered_item is covered!</b>\n\n"
        "🛋️ <b>$sender</b> confirmed it's taken care of.\n\n"
        "All rain warnings paused until <b>$until_time</b>.\n\nThanks! ❤️"
    ),
}


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------

_state_lock = threading.Lock()


def load_state() -> dict:
    try:
        if STATE_FILE.exists():
            with STATE_FILE.open() as f:
                return json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        log.warning("Could not read state file (%s), starting fresh.", exc)
    return {}


def save_state(state: dict) -> None:
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with STATE_FILE.open("w") as f:
            json.dump(state, f, indent=2)
    except OSError as exc:
        log.error("Could not write state file: %s", exc)


def is_paused() -> bool:
    with _state_lock:
        return load_state().get("paused", False)


def set_paused(value: bool) -> None:
    with _state_lock:
        state = load_state()
        state["paused"] = value
        save_state(state)


def is_covered() -> bool:
    with _state_lock:
        state = load_state()
    covered_str = state.get("covered_at")
    if not covered_str:
        return False
    covered_at = datetime.fromisoformat(covered_str)
    return covered_at > datetime.now(timezone.utc) - timedelta(hours=COVERED_HOURS)


def set_covered(covered_by: str = "Someone") -> None:
    with _state_lock:
        state = load_state()
        state["covered_at"] = datetime.now(timezone.utc).isoformat()
        state["covered_by"] = covered_by
        save_state(state)


def cooldown_active(key: str, hours: float) -> bool:
    with _state_lock:
        state = load_state()
    last_str = state.get(key)
    if not last_str:
        return False
    last = datetime.fromisoformat(last_str)
    return last > datetime.now(timezone.utc) - timedelta(hours=hours)


def record_alert(key: str) -> None:
    with _state_lock:
        state = load_state()
        state[key] = datetime.now(timezone.utc).isoformat()
        save_state(state)


def seconds_since_alert(key: str) -> float:
    with _state_lock:
        state = load_state()
    last_str = state.get(key)
    if not last_str:
        return float("inf")
    last = datetime.fromisoformat(last_str)
    return (datetime.now(timezone.utc) - last).total_seconds()


# ---------------------------------------------------------------------------
# Weather fetching
# ---------------------------------------------------------------------------

def fetch_forecast() -> dict:
    lat, lon, _ = resolve_location()
    url = OPEN_METEO_FORECAST_URL.format(lat=lat, lon=lon)
    log.info("Fetching forecast from Open-Meteo ...")
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    data   = resp.json()
    hourly = data.get("hourly", {})
    return {
        "times":       hourly.get("time", []),
        "precip_prob": hourly.get("precipitation_probability", []),
        "precip_mm":   hourly.get("precipitation", []),
    }


def find_rain_hours(forecast: dict, hours: int, threshold: float) -> list:
    now        = datetime.now(timezone.utc).astimezone()
    window_end = now + timedelta(hours=hours)
    rainy      = []

    for time_str, prob, mm in zip(
        forecast["times"], forecast["precip_prob"], forecast["precip_mm"]
    ):
        slot_dt = datetime.fromisoformat(time_str)
        if slot_dt.tzinfo is None:
            slot_dt = slot_dt.replace(tzinfo=now.tzinfo)
        if slot_dt < now:
            continue
        if slot_dt > window_end:
            break
        if prob is not None and prob >= threshold:
            rainy.append({
                "time":     slot_dt,
                "time_str": slot_dt.strftime("%H:%M"),
                "prob":     prob,
                "mm":       mm if mm is not None else 0.0,
            })

    return rainy


def get_forecast_summary(hours: int = 12) -> str:
    try:
        _, _, place_name = resolve_location()
        forecast = fetch_forecast()
        rainy    = find_rain_hours(forecast, hours, 1)

        if not rainy:
            return (
                f"☀️ <b>Weather Update — {place_name}</b>\n\n"
                f"No rain expected in the next {hours} hours. "
                f"Enjoy the nice weather! 😊"
            )

        peak     = max(rainy, key=lambda h: h["prob"])
        total_mm = sum(h["mm"] for h in rainy)
        first    = rainy[0]

        lines = [
            f"🌦 <b>Weather Update — {place_name} — next {hours}h</b>",
            "",
            f"⏰ <b>First rain:</b> around {first['time_str']} ({first['prob']:.0f}%)",
            f"📈 <b>Peak chance:</b> {peak['time_str']} ({peak['prob']:.0f}%)",
        ]
        if total_mm > 0:
            lines.append(f"💦 <b>Total expected:</b> ~{total_mm:.1f} mm")
        lines += ["", f"📊 Affected hours: {len(rainy)}"]
        return "\n".join(lines)

    except Exception as exc:
        return f"⚠️ Error fetching weather data: {exc}"


# ---------------------------------------------------------------------------
# Telegram — sending
# ---------------------------------------------------------------------------

def get_chat_ids() -> list:
    return [cid.strip() for cid in TELEGRAM_CHAT_ID.split(",") if cid.strip()]


def send_telegram(message: str, chat_ids=None) -> bool:
    if not TELEGRAM_BOT_TOKEN:
        log.error("TELEGRAM_BOT_TOKEN not set.")
        return False

    targets = chat_ids or get_chat_ids()
    url     = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    all_ok  = True

    for chat_id in targets:
        payload = {"chat_id": chat_id, "text": message, "parse_mode": "HTML"}
        try:
            resp = requests.post(url, json=payload, timeout=15)
            resp.raise_for_status()
            log.info("Telegram message sent to chat_id=%s.", chat_id)
        except requests.RequestException as exc:
            log.error("Failed to send to chat_id=%s: %s", chat_id, exc)
            all_ok = False

    return all_ok


# ---------------------------------------------------------------------------
# Message builders
# ---------------------------------------------------------------------------

def _peak_line(rainy_hours: list, first: dict) -> str:
    peak = max(rainy_hours, key=lambda h: h["prob"])
    if peak["time_str"] == first["time_str"]:
        return ""
    return (
        f"📈 <b>Heaviest rain:</b> around {peak['time_str']} "
        f"({peak['prob']:.0f}% chance, ~{peak['mm']:.1f} mm)"
    )


def _total_line(rainy_hours: list) -> str:
    total_mm = sum(h["mm"] for h in rainy_hours)
    if total_mm <= 0:
        return ""
    return f"💦 <b>Total expected:</b> ~{total_mm:.1f} mm"


def build_12h_message(rainy_hours: list) -> str:
    first = rainy_hours[0]
    tmpl  = load_template("12h_warning.txt")
    return tmpl.safe_substitute(
        greeting     = GREETING,
        covered_item = COVERED_ITEM,
        sign_off     = SIGN_OFF,
        first_time   = first["time_str"],
        first_prob   = f"{first['prob']:.0f}",
        first_mm     = f"{first['mm']:.1f}",
        peak_line    = _peak_line(rainy_hours, first),
        total_line   = _total_line(rainy_hours),
    )


def build_2h_message(rainy_hours: list) -> str:
    first    = rainy_hours[0]
    total_mm = sum(h["mm"] for h in rainy_hours)
    tmpl     = load_template("2h_warning.txt")
    return tmpl.safe_substitute(
        greeting     = GREETING,
        covered_item = COVERED_ITEM,
        sign_off     = SIGN_OFF,
        first_time   = first["time_str"],
        first_prob   = f"{first['prob']:.0f}",
        total_line   = f"💦 <b>Expected rainfall:</b> ~{total_mm:.1f} mm" if total_mm > 0 else "",
    )


def build_covered_message(sender: str, until_time: str) -> str:
    tmpl = load_template("covered_confirm.txt")
    return tmpl.safe_substitute(
        covered_item = COVERED_ITEM,
        sender       = sender,
        until_time   = until_time,
    )


# ---------------------------------------------------------------------------
# Scheduled check
# ---------------------------------------------------------------------------

def run_check() -> None:
    log.info("Running scheduled rain check ...")

    if is_paused():
        log.info("Alerts are paused — skipping check.")
        return

    if is_covered():
        log.info("Outdoor item is marked as covered — skipping all rain warnings.")
        return

    try:
        forecast = fetch_forecast()
    except requests.RequestException as exc:
        log.error("Failed to fetch forecast: %s", exc)
        return

    sent_12h = False

    # --- 12h warning ---
    if not cooldown_active("last_alert_12h", ALERT_COOLDOWN_12H):
        rainy_12h = find_rain_hours(forecast, FORECAST_HOURS_12H, PRECIP_THRESHOLD_12H)
        if rainy_12h:
            log.info("12h rain detected (%d slots). Sending warning ...", len(rainy_12h))
            if send_telegram(build_12h_message(rainy_12h)):
                record_alert("last_alert_12h")
                sent_12h = True
        else:
            log.info("No 12h rain above threshold.")
    else:
        log.info("12h alert cooldown active — skipping.")

    # Enforce minimum gap before checking imminent warning
    if sent_12h:
        gap  = seconds_since_alert("last_alert_12h")
        wait = int(ALERT_MIN_GAP_SEC - gap)
        if wait > 0:
            log.info("Waiting %ds before 2h check to avoid flooding ...", wait)
            time.sleep(wait)

    # --- 2h imminent warning ---
    if not cooldown_active("last_alert_2h", ALERT_COOLDOWN_2H):
        rainy_2h = find_rain_hours(forecast, FORECAST_HOURS_2H, PRECIP_THRESHOLD_2H)
        if rainy_2h:
            log.info("Imminent rain detected (%d slots). Sending urgent warning ...", len(rainy_2h))
            if send_telegram(build_2h_message(rainy_2h)):
                record_alert("last_alert_2h")
        else:
            log.info("No imminent rain above threshold.")
    else:
        log.info("2h alert cooldown active — skipping.")

    # Record last check time
    with _state_lock:
        state = load_state()
        state["last_check"] = datetime.now(timezone.utc).isoformat()
        save_state(state)


# ---------------------------------------------------------------------------
# Telegram bot command listener
# ---------------------------------------------------------------------------

HELP_TEXT = (
    "🤖 <b>Rain Alert Bot — Commands</b>\n\n"
    "☀️ /update — Current rain forecast for the next 12 hours\n\n"
    "📊 /status — Bot status: last check, alert cooldowns, covered item status\n\n"
    f"🛋️ /covered — Confirms that {COVERED_ITEM} is covered. "
    f"All rain warnings will be suppressed for {int(COVERED_HOURS)} hours "
    "and then automatically reset\n\n"
    "🔕 /off — Pause all automatic alerts until /on is sent\n\n"
    "🔔 /on — Resume all automatic alerts\n\n"
    "❓ /help — Show this overview\n\n"
    "<i>The bot checks the forecast every 30 minutes.\n"
    "12h warning: triggered at ≥50% precipitation probability (max once every 12h)\n"
    "Imminent warning: triggered at ≥75% within the next 2h (max once per hour)</i>"
)


def get_sender_name(msg: dict) -> str:
    user = msg.get("from", {})
    return user.get("first_name") or user.get("username") or "Someone"


def handle_command(text: str, chat_id: str, msg: dict) -> None:
    cmd = text.strip().split()[0].lower().split("@")[0]
    log.info("Received command: %s from chat_id=%s", cmd, chat_id)

    if cmd == "/help":
        send_telegram(HELP_TEXT, [chat_id])

    elif cmd == "/update":
        send_telegram(get_forecast_summary(), [chat_id])

    elif cmd == "/covered":
        sender      = get_sender_name(msg)
        set_covered(covered_by=sender)
        reset_time  = datetime.now(timezone.utc) + timedelta(hours=COVERED_HOURS)
        reset_local = reset_time.astimezone().strftime("%H:%M")
        send_telegram(build_covered_message(sender, reset_local))

    elif cmd == "/status":
        with _state_lock:
            state = load_state()
        paused     = state.get("paused", False)
        last_chk   = state.get("last_check")
        last_12h   = state.get("last_alert_12h")
        last_2h    = state.get("last_alert_2h")
        covered_at = state.get("covered_at")
        covered_by = state.get("covered_by", "Unknown")

        def fmt(iso):
            if not iso:
                return "never"
            dt = datetime.fromisoformat(iso).astimezone()
            return dt.strftime("%d %b %Y %H:%M")

        if covered_at:
            covered_dt = datetime.fromisoformat(covered_at)
            expires_dt = covered_dt + timedelta(hours=COVERED_HOURS)
            if covered_dt > datetime.now(timezone.utc) - timedelta(hours=COVERED_HOURS):
                cover_status = (
                    f"🛋️ Covered by <b>{covered_by}</b> — "
                    f"warnings paused until {expires_dt.astimezone().strftime('%H:%M')}"
                )
            else:
                cover_status = "🛋️ Not covered (cover period expired)"
        else:
            cover_status = "🛋️ Never marked as covered"

        try:
            _, _, place_name = resolve_location()
        except ValueError:
            place_name = "unknown"

        status_text = (
            f"📊 <b>Bot Status</b>\n\n"
            f"📍 <b>Location:</b> {place_name}\n"
            f"{'🔕 Alerts are paused.' if paused else '🔔 Alerts are active.'}\n"
            f"{cover_status}\n\n"
            f"🕐 <b>Last check:</b> {fmt(last_chk)}\n"
            f"🌧 <b>Last 12h warning:</b> {fmt(last_12h)}\n"
            f"⚡ <b>Last imminent warning:</b> {fmt(last_2h)}\n\n"
            f"⏱ Check interval: every {CHECK_INTERVAL // 60} minutes"
        )
        send_telegram(status_text, [chat_id])

    elif cmd == "/off":
        set_paused(True)
        send_telegram(
            "🔕 <b>Alerts paused.</b>\n\n"
            "I won't send any automatic warnings until you send /on.",
            [chat_id]
        )

    elif cmd == "/on":
        set_paused(False)
        send_telegram(
            "🔔 <b>Alerts resumed!</b>\n\n"
            "I'm watching the weather for you again. ☀️",
            [chat_id]
        )

    else:
        send_telegram(
            f"❓ Unknown command: <code>{cmd}</code>\n"
            "Send /help for an overview of all available commands.",
            [chat_id]
        )


def poll_commands() -> None:
    log.info("Starting Telegram command listener ...")
    offset = None
    url    = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"

    while True:
        try:
            params = {"timeout": 30, "allowed_updates": ["message"]}
            if offset is not None:
                params["offset"] = offset

            resp = requests.get(url, params=params, timeout=40)
            resp.raise_for_status()
            updates = resp.json().get("result", [])

            for update in updates:
                offset  = update["update_id"] + 1
                msg     = update.get("message", {})
                text    = msg.get("text", "")
                chat_id = str(msg.get("chat", {}).get("id", ""))

                if text.startswith("/") and chat_id:
                    handle_command(text, chat_id, msg)

        except requests.RequestException as exc:
            log.warning("Polling error: %s — retrying in 10s", exc)
            time.sleep(10)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        log.error("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set.")
        return 1

    # Resolve and validate location at startup
    try:
        lat, lon, place_name = resolve_location()
    except ValueError as exc:
        log.error("Location error: %s", exc)
        return 1

    log.info(
        "Rain Alert Bot starting — %s (lat=%.4f, lon=%.4f) | "
        "12h threshold=%.0f%% | 2h threshold=%.0f%%",
        place_name, lat, lon, PRECIP_THRESHOLD_12H, PRECIP_THRESHOLD_2H,
    )

    # Start command listener in background thread
    t = threading.Thread(target=poll_commands, daemon=True)
    t.start()

    # Scheduler loop
    while True:
        run_check()
        log.info("Next check in %d minutes.", CHECK_INTERVAL // 60)
        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    sys.exit(main())
