# 🌧 Rain Alert Bot

A lightweight Telegram bot that monitors the weather forecast for your location and sends you a personalised alert when rain is expected — before it's too late to bring in the garden furniture.

Built with Python, powered by the [Open-Meteo](https://open-meteo.com/) API (which uses MeteoSwiss ICON-CH data for Switzerland), and deployed as a systemd service on a Linux container.

**Rain is the default — and currently the only — alert type.** Everything the bot ships with is tuned for precipitation: two rain thresholds, rain message templates, and a "did you cover the furniture?" workflow. Other conditions (heat, frost) are not implemented yet.

> ### ⚠️ Read this before you configure a location
>
> **Forecasts work anywhere in the world. The postcode shortcut does not — it is Switzerland-only, and outside Switzerland it fails *silently*.**
>
> The bot resolves postcodes through Open-Meteo's geocoding search, which matches place *names* rather than true postal codes, and the lookup filters results to Switzerland. In practice that means:
>
> | You enter | What the bot actually uses |
> |---|---|
> | `8001` from Zürich 🇨🇭 | Zürich — correct |
> | `8001` from Cape Town 🇿🇦 | **Zürich** — the Swiss filter wins |
> | `10115` from Berlin 🇩🇪 | **New York, USA** — no Swiss match, so it takes the first global hit |
>
> No error is raised in any of these cases. The bot starts up and cheerfully reports the wrong town.
>
> **If you are outside Switzerland, do not set `POSTAL_CODE`. Set `LATITUDE` and `LONGITUDE` instead** (see [Setting your location](#setting-your-location)). Coordinates are used exactly as given and work worldwide.

> **Note:** This project was built with the assistance of [Claude](https://claude.ai) by Anthropic. It started as a personal automation project and grew into something worth sharing.

---

## Features

- **Swiss postal code support** — inside Switzerland, enter your postcode and coordinates are resolved automatically. Elsewhere, set coordinates directly — see the warning above
- **Works worldwide by coordinates** — forecast accuracy is highest in and around Switzerland (MeteoSwiss ICON-CH), and falls back to the global ICON model everywhere else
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

The bot needs one of two things. **Which one you should use depends on where you are.**

### 🇨🇭 In Switzerland — postcode is fine

```dotenv
POSTAL_CODE=8001
```

The bot geocodes it at startup, filters the results to Switzerland, and logs the town it resolved to. Check that line on first run:

```
Resolved postal code 8001 to Zurich, Zurich (lat=47.3667, lon=8.5500)
```

### 🌍 Everywhere else — use coordinates

```dotenv
# POSTAL_CODE=          # leave this unset or commented out
LATITUDE=52.5200
LONGITUDE=13.4050
```

Coordinates are used verbatim, so this works anywhere in the world. Get yours by right-clicking your location in [Google Maps](https://maps.google.com), or from [latlong.net](https://www.latlong.net/).

**Why not postcode?** Open-Meteo's geocoding endpoint searches place *names*, not postal codes, and this bot filters its results to Switzerland. Outside Switzerland that combination silently returns the wrong place rather than an error — `10115` (Berlin) resolves to New York, and `8001` resolves to Zürich no matter which country you meant. Coordinates avoid the problem entirely.

**Whichever you use, check the startup log line.** It always names the place the bot actually settled on, and it is the fastest way to catch a wrong location before you rely on the alerts.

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

The bot uses [Open-Meteo](https://open-meteo.com/) with the `icon_seamless` model, which blends the MeteoSwiss ICON-CH high-resolution regional forecast with the global ICON model. This provides excellent accuracy for Switzerland and surrounding areas, and usable global coverage everywhere else via the global ICON model — forecasts are returned for any coordinates on Earth, just at lower resolution outside the ICON-CH domain.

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
- `POSTAL_CODE` **if you are in Switzerland**, otherwise `LATITUDE` + `LONGITUDE` — see [Setting your location](#setting-your-location)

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
