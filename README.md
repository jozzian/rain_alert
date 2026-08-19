# 🌧 Rain Alert Bot

A lightweight Telegram bot that monitors the weather forecast for your location in **Switzerland** and sends you a personalised alert when rain is expected — before it's too late to bring in the garden furniture.

Built with Python, powered by the [Open-Meteo](https://open-meteo.com/) API (which uses MeteoSwiss ICON-CH data for Switzerland), and deployed as a systemd service on a Linux container.

**Rain is the default — and currently the only — alert type.** Everything the bot ships with is tuned for precipitation: two rain thresholds, rain message templates, and a "did you cover the furniture?" workflow. Other conditions (heat, frost) are not implemented yet.

> ### 🇨🇭 Switzerland only
>
> This bot is built for Switzerland and nothing else. That is a deliberate scope choice, not a limitation waiting to be fixed:
>
> - `POSTAL_CODE` accepts a **Swiss PLZ** (four digits, 1000–9999). Anything else is rejected at startup with a clear error.
> - A postcode that doesn't resolve to a Swiss place is rejected too, rather than falling back to a foreign match.
> - Forecasts use MeteoSwiss **ICON-CH**, the high-resolution model covering Switzerland.
>
> If you're outside Switzerland, this bot isn't for you — you'd want to swap the geocoding and the forecast model for something local. You're very welcome to fork it.

> **Note:** This project was built with the assistance of [Claude](https://claude.ai) by Anthropic. It started as a personal automation project and grew into something worth sharing.

---

## Features

- **Swiss postal code support** — enter your PLZ and coordinates are resolved automatically, no manual lookup needed
- **Fails loudly, not silently** — a non-Swiss or unresolvable postcode stops the bot at startup with a clear message, rather than quietly forecasting the wrong place
- **Two-tier alerting** — a 12-hour advance warning and an imminent 2-hour warning with separate thresholds and cooldowns
- **Fully customisable messages** — edit the template files in `templates/` to write your own alert text with any tone you like
- **Duplicate prevention** — alerts respect configurable cooldown windows; a minimum gap between the two alert types prevents message flooding
- **Multi-recipient** — send alerts to multiple Telegram chat IDs (e.g. you and a partner)
- **Interactive bot commands** — check the forecast, pause alerts, and confirm actions directly from Telegram
- **Covered item tracking** — send `/covered` to confirm an outdoor item is protected; all warnings are suppressed for a configurable period and then automatically reset
- **Minimal footprint** — ~17 MB RAM, no database, two Python dependencies

---

## Minimum system requirements

| Resource | Minimum | Recommended |
|---|---|---|
| CPU | 1 core | 1 core |
| RAM | 64 MB | 128 MB |
| Disk | 512 MB | 1 GB |
| Python | 3.10+ | 3.12 |
| OS | Any Linux (Debian/Ubuntu recommended) | Ubuntu 22.04 LTS |
| Network | Outbound HTTPS (ports 443) | — |

The bot has been tested on a **Proxmox LXC container** with Ubuntu 22.04, 1 core, and 512 MB RAM. It uses approximately 17 MB RAM at idle.

---

## How it works

The script runs as a long-lived process with two concurrent threads:

1. **Scheduler** — fetches the hourly forecast every 30 minutes and fires alerts if thresholds are met
2. **Command listener** — long-polls the Telegram Bot API for incoming commands and responds in real time

Location is resolved **once at startup** — from `POSTAL_CODE` via the Open-Meteo geocoding API, or directly from `LATITUDE`/`LONGITUDE`. It is then cached for the life of the process, so **changing your location requires editing `.env` and restarting the bot**. State (last alert timestamps, pause status, covered status) is persisted in a small JSON file so it survives restarts.

---

## Setting your location

### Swiss postcode (recommended)

```dotenv
POSTAL_CODE=8001
```

The bot geocodes it at startup, keeps only Swiss results, and logs the town it settled on. **Check that line on first run** — it is the fastest way to confirm the bot is watching the right place:

```
Resolved postal code 8001 to Zurich, Zurich (lat=47.3667, lon=8.5500)
```

If the postcode isn't a valid Swiss PLZ, or doesn't match a Swiss place, the bot stops immediately and tells you why. It will not guess.

### Explicit coordinates (optional)

For a spot the postcode centroid doesn't represent well — a valley, a hillside, somewhere between two towns:

```dotenv
# POSTAL_CODE=          # leave unset when using coordinates
LATITUDE=47.3769
LONGITUDE=8.5417
```

Coordinates are used exactly as given. They're intended for fine-tuning a Swiss location, not for running the bot elsewhere: the forecast model is MeteoSwiss ICON-CH, so accuracy degrades as you move away from Switzerland.

Get coordinates by right-clicking your spot in [Google Maps](https://maps.google.com).

> **Planned:** changing location from Telegram without restarting the bot. Not implemented yet.

---

## Alert types

| Alert | Default threshold | Window | Cooldown |
|---|---|---|---|
| Advance warning | 50% precipitation probability | Next 12 hours | 12 hours |
| Imminent warning | 75% precipitation probability | Next 2 hours | 1 hour |

If both alerts would fire in the same check cycle, a configurable minimum gap (default 5 minutes) is enforced between them to avoid flooding.

---

## Customising alert messages

All alert text lives in the `templates/` directory. Edit these files freely — no code changes needed.

| File | When it's sent |
|---|---|
| `templates/12h_warning.txt` | Rain detected in the next 12 hours |
| `templates/2h_warning.txt` | Rain imminent within the next 2 hours |
| `templates/covered_confirm.txt` | Sent to all recipients when /covered is used |

### Available placeholders

**`12h_warning.txt`**
| Placeholder | Example value |
|---|---|
| `$greeting` | love |
| `$covered_item` | the outdoor sofa |
| `$sign_off` | I love you ❤️ |
| `$first_time` | 18:00 |
| `$first_prob` | 98 |
| `$first_mm` | 0.9 |
| `$peak_line` | 📈 Heaviest rain: around 19:00 (100% chance, ~0.8 mm) |
| `$total_line` | 💦 Total expected: ~7.9 mm |

**`2h_warning.txt`**
| Placeholder | Example value |
|---|---|
| `$greeting` | love |
| `$covered_item` | the outdoor sofa |
| `$sign_off` | I love you ❤️ |
| `$first_time` | 18:00 |
| `$first_prob` | 95 |
| `$total_line` | 💦 Expected rainfall: ~1.2 mm |

**`covered_confirm.txt`**
| Placeholder | Example value |
|---|---|
| `$covered_item` | the outdoor sofa |
| `$sender` | Julian |
| `$until_time` | 22:00 |

---

## Bot commands

| Command | Description |
|---|---|
| `/update` | Current rain forecast for the next 12 hours |
| `/status` | Bot status: location, last check time, alert cooldowns, covered item |
| `/covered` | Confirms the outdoor item is covered — suppresses all warnings for 6 hours |
| `/off` | Pause all automatic alerts until `/on` is sent |
| `/on` | Resume automatic alerts |
| `/help` | Show all commands with descriptions |

---

## Weather data

The bot uses [Open-Meteo](https://open-meteo.com/) with the `icon_seamless` model, which blends the MeteoSwiss ICON-CH high-resolution regional forecast with the global ICON model. ICON-CH is the high-resolution model that makes this bot worth running in Switzerland; the global model is what the blend falls back to beyond its domain, which is one reason the bot restricts itself to Swiss locations.

**No API key is required.**

---

## Setup

### 1. Create a Telegram bot

1. Open Telegram and message [@BotFather](https://t.me/BotFather)
2. Send `/newbot` and follow the prompts
3. Copy the **bot token**
4. Start a conversation with your new bot and send any message
5. Visit `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` to find your **chat ID**

### 2. Clone the repository

```bash
git clone https://github.com/jozzian/rain_alert.git
cd rain_alert
```

### 3. Create a virtual environment and install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Configure your environment

```bash
cp .env.example .env
nano .env
```

Set at minimum:
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`
- `POSTAL_CODE` — your Swiss PLZ (or `LATITUDE` + `LONGITUDE`); see [Setting your location](#setting-your-location)

### 5. Customise your messages (optional)

Edit the files in `templates/` to personalise the alert text. Use the placeholder reference above.

### 6. Run manually to test

```bash
python rain_alert.py
```

---

## Deployment on a Proxmox LXC container

This is the recommended deployment target — a lightweight Ubuntu 22.04 LXC container running on Proxmox.

### Create the LXC container

In the Proxmox web UI, create a new container with:
- **Template:** Ubuntu 22.04
- **CPU:** 1 core
- **Memory:** 512 MB (bot uses ~17 MB at idle)
- **Disk:** 4 GB
- **Network:** DHCP
- **Features:** `nesting=1`

### Install and configure

```bash
apt update && apt install -y python3 python3-pip python3-venv

mkdir -p /opt/rain_alert/templates /var/lib/rain_alert
python3 -m venv /opt/rain_alert/venv

# Copy files
cp rain_alert.py requirements.txt /opt/rain_alert/
cp .env /opt/rain_alert/.env
cp templates/* /opt/rain_alert/templates/

/opt/rain_alert/venv/bin/pip install -r /opt/rain_alert/requirements.txt
```

### Install as a systemd service

```bash
cp rain_alert.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable rain_alert
systemctl start rain_alert
```

Check status and logs:
```bash
systemctl status rain_alert
journalctl -u rain_alert -f
```

---

## Project structure

```
rain_alert/
├── rain_alert.py          # Main script
├── requirements.txt       # Python dependencies
├── .env.example           # Configuration template
├── rain_alert.service     # systemd service file
├── templates/
│   ├── 12h_warning.txt    # Advance warning message template
│   ├── 2h_warning.txt     # Imminent warning message template
│   └── covered_confirm.txt # Covered confirmation message template
└── README.md
```

---

## Licence

MIT — do whatever you like with it.

---

## Acknowledgements

- Weather data by [Open-Meteo](https://open-meteo.com/) — open-source, no API key required
- MeteoSwiss ICON-CH model for high-resolution Swiss forecasts
- Built with the assistance of [Claude](https://claude.ai) by [Anthropic](https://anthropic.com)
