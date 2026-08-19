---
type: Guideline
title: Rain-Alert Discovery
description: What the rain-alert bot actually is and does, verified against the source, and where that contradicts the improvement plan's original assumptions.
timestamp: 2026-08-19T00:00:00Z
resource: rain_alert.py
tags: [discovery, milestone-0, rain-alert]
---

# Rain-Alert Discovery

Milestone 0 output for the Rain-Alert Initiative
([rain-alert-improvement-plan.md](./rain-alert-improvement-plan.md)).

Every claim here was verified by reading `rain_alert.py` directly, not
inferred from the README or the plan. Where a finding contradicts the
plan's original guess, that is called out explicitly — later milestones
must build against this document, not the plan's assumptions.

Cross-session working state lives in [PROGRESS.md](./PROGRESS.md); this
file is the settled discovery record.

## Provenance of the code

The initiative began pointed at
`https://github.com/jozzian/weather_warning_swiss_meteo/`. That was a red
herring, now resolved:

- **`main` on that repo is an untouched `create-next-app` scaffold** —
  `package.json` name `"simple-saas"`, Next.js 16 / React 19. Confirmed by
  reading the repo directly, not assumed. It contains no bot code and never
  did.
- **The real code never lived in git at all.** The human supplied it by
  dropping local files into `/workspaces/app`: `rain_alert_v5.py`,
  `README.md`, `env.example`, and three template files. This is the last
  surviving version — no older versions and no repo history exist.
- **Decision (2026-08-19, human):** this code **replaces the scaffold** in
  `weather_warning_swiss_meteo`. The Next.js boilerplate is discarded, not
  merged with.

**Consequence for Milestone 1:** there is no git history to scan for
secrets, because the bot code was never committed anywhere. M1's
`gitleaks --log-opts="--all"` sweep has nothing to sweep on the bot side.
What still applies from M1: scanning the *scaffold's* existing history
before it is overwritten, the manual Issues/PR/wiki check, and the
preventive work (`.gitignore`, `.env.example`, pre-commit hook).

## Stack

Single-file Python 3, no framework. Two third-party dependencies only —
`requests` and `python-dotenv` (confirmed by grepping imports, and by the
module importing cleanly against exactly those two).

**Contradicts the plan:** Milestones 3 and 8 name `zod` and
`eslint.config.mjs`. Those are JavaScript tools, carried over from the
scaffold-repo misidentification. **They do not apply.** Equivalent Python
tooling must be chosen when those milestones are reached; that choice is
not yet made.

## Weather data source

**Open-Meteo**, no API key required.

| | |
| --- | --- |
| Forecast | `https://api.open-meteo.com/v1/forecast` |
| Geocoding | `https://geocoding-api.open-meteo.com/v1/search` |
| Model | `icon_seamless` |
| Hourly fields | `precipitation_probability`, `precipitation` |
| Window | `forecast_days=2`, `timezone=Europe/Zurich` |

**Consequence for Milestone 1:** only the Telegram bot token needs rotation
handling. There is no weather API key to rotate — the plan assumed there
might be.

**Rate limit: still unconfirmed.** The API returns **no rate-limit
response headers** (verified: `curl -D -` shows none). The documentation
host `open-meteo.com` is not on the firewall allowlist — only
`api.open-meteo.com` and `geocoding-api.open-meteo.com` are — so the
documented figure could not be retrieved from inside devbox.

For scale, the current default of one check per 30 minutes is ~48 calls
per day, plus one geocoding call at startup and one per `/update`. Even a
1-minute interval would be ~1,440/day. M4's `/set_interval` lower bound is
therefore very unlikely to be constrained by a hard quota, but that should
be confirmed against the published limit rather than assumed — allowlist
`open-meteo.com` if the real number is wanted.

## Check mechanism

An **in-process scheduler thread**, not cron and not a systemd timer:

```
while True:
    run_check()
    time.sleep(CHECK_INTERVAL)
```

deployed as a systemd *service*. A second daemon thread (`poll_commands`)
handles Telegram commands concurrently.

**Contradicts the plan twice:**

1. The interval is **not hardcoded**. It is `CHECK_INTERVAL_SECONDS`,
   defaulting to `1800` (30 minutes) — not the ~20 minutes the plan
   guessed. Milestone 4's `/set_interval` is therefore a command surface
   over an existing setting, not the removal of a hardcoded constant.
2. The bot is **not naively level-triggered.** See below.

## Alerting logic — root cause of the over-notification

**Confirmed by the human (2026-08-19): the bot sent alerts _hourly_, and it
kept going because the alert was never acknowledged.**

The bot **is** level-triggered, as Milestone 5 originally assumed. An
earlier revision of this document claimed otherwise on the grounds that
cooldown logic exists; that was wrong, and the reasoning is worth keeping
so it isn't repeated: `cooldown_active()` measures only *time since the
last send*. It carries no memory of whether the underlying condition
changed. A cooldown is a rate limiter, not edge detection.

**The exact mechanism:**

- `ALERT_COOLDOWN_2H` defaults to **1 hour**.
- `find_rain_hours(forecast, FORECAST_HOURS_2H=2, PRECIP_THRESHOLD_2H=75)`
  tests a **sliding** 2-hour window on every check.
- So while any of the next two hourly slots stays at or above 75%
  probability, the imminent alert re-fires **once per hour, indefinitely**,
  for the whole duration of the rain event. A six-hour spell of rain
  produces roughly six imminent alerts.
- The 12h tier cannot contribute to this: its cooldown is 12 hours, so it
  fires at most once per event. **The hourly spam is entirely the 2h
  tier.**
- The 30-minute `CHECK_INTERVAL` is *not* the driver — the 1-hour cooldown
  is the binding constraint. Changing the check interval will not fix this.

**The design gap, in one line: there is no way to say "I've seen this".**

The only things that stop the repeat are `/covered` (suppresses 6 hours),
`/off` (suppresses until `/on`), or the rain passing. `/covered` means
specifically "the outdoor item is now covered" — it is a statement about
the world, not an acknowledgment. A user who reads the alert and is not at
home, or who has decided to do nothing, has no honest way to silence it.
`/off` is the only alternative and is too blunt: it disables *all* alerting
with no automatic re-arm, so using it as an acknowledgment risks silently
missing the next event entirely.

**Direction for Milestone 5** (not yet decided — for the human to confirm
when M5 is reached):

1. Make the imminent alert **edge-triggered**: fire on the transition into
   the alerting condition, not on every cooldown expiry. Re-arm when the
   condition clears.
2. Add an **acknowledgment** distinct from `/covered` — something that
   means "seen, stop telling me about *this* event" and re-arms
   automatically for the next distinct event.
3. Keep a **deliberate re-nag as opt-in, not the default**, since the
   hourly repeat was plainly intentional design (a 1-hour cooldown is not
   an accident) — the intent was to catch a user who missed the first
   message. Preserve that capability while defaulting to quiet.

The distinction that matters for the fix: what counts as "the same event"
versus a new one. That definition is the substance of M5 and is not settled
here.

## Bot commands — Milestone 4 is partly a refactor

Six commands already exist and are handled in `handle_command`:

| Command | Behaviour |
| --- | --- |
| `/help` | Overview of all commands |
| `/update` | Current rain forecast for the next 12h |
| `/status` | Last check, alert cooldowns, covered-item status |
| `/covered` | Marks the outdoor item covered; suppresses alerts for `COVERED_HOURS` |
| `/off` | Pauses automatic alerts |
| `/on` | Resumes automatic alerts |

**Contradicts the plan:** Milestone 4 reads as greenfield. It is not — it
extends a real command surface, and its new commands must not clash with
these six. Specifically:

- There is **no postcode-change command today**. `POSTAL_CODE` is
  environment-only, resolved once at startup by `resolve_location()`. M4's
  postcode command is genuinely new, and M4's instruction to "name it
  consistently with whatever's already deployed" has no existing name to
  match — the naming is a free choice.
- `/update` already means "fetch me the forecast now". M4's proposed
  `/update_text` is close enough to invite confusion and should be renamed.

## Scenario model

**Genuinely greenfield.** Only two fixed rain tiers exist (12h advance, 2h
imminent). There is no scenario abstraction, and no hot/cold scenarios of
any kind. Milestone 3/4's scenario engine is new construction, not a
refactor.

Two schema assumptions in Milestone 3 need resolving against reality:

- **No distinct "confidence" field exists — now verified against the live
  API (2026-08-19).** `precipitation_probability` is used directly as both
  the signal and the threshold, and it is the only probabilistic quantity
  the standard forecast endpoint offers. Requesting `hourly=confidence`
  is rejected outright. **Decision for M3: drop the separate `confidence`
  field from the schema, or define it explicitly as an alias of
  `precipitation_probability`.** Do not invent a third quantity.

  **Trap worth knowing:** the API's variable grammar accepts a `_spread`
  suffix (`precipitation_spread`), and the standard forecast endpoint
  returns **HTTP 200 with an all-`null` series** for it, with
  `hourly_units` reporting `"undefined"`. It fails silently rather than
  erroring, so wiring a confidence field to `*_spread` would look correct
  and quietly yield nulls forever. Real ensemble spread lives on
  `ensemble-api.open-meteo.com`, which is **not** on the firewall
  allowlist (verified blocked) and would mean a different model set and a
  much heavier response.
- **Postcode validation — partially addressed 2026-08-19.** It was
  "geocode the string, keep Swiss results, **and fall back to foreign ones
  if there are none**". That fallback was a silent-wrong-location bug: the
  geocoder matches place *names*, not postal codes, so `10115` resolved to
  New York and `8001` resolved to Zurich regardless of intent, with no
  error. Human decision (2026-08-19): **Switzerland-only is the deliberate
  product scope.** The fallback is removed, a PLZ format check (4 digits,
  1000-9999) runs before the request, and both failure modes now raise.
  Covered by `tests/test_location.py`.
  Still open for M3: validation against the real PLZ register. The format
  check accepts well-formed codes that do not exist; the geocoder rejects
  those, so this is low priority.

## Recipients

The bot already supports **multiple** Telegram recipients —
`TELEGRAM_CHAT_ID` is parsed comma-separated by `get_chat_ids()`. This
mildly contradicts the initiative framing's "sole recipient" line. Not a
blocker; noted so later milestones don't design for a single chat ID.

## Reconstructed files — not original, verify before trusting

Two files referenced by the README did not exist and were written from
scratch:

- `requirements.txt` — derived from the only two third-party imports.
- `rain_alert.service` — a systemd unit matching the README's documented
  `/opt/rain_alert` deployment. **It deviates from the README**: it adds a
  dedicated `rain_alert` user and `ProtectSystem=strict` hardening that the
  README's literal steps never create. Milestone 7 must either document
  creating that user or drop the hardening — as written, following the
  README alone yields a unit that will not start.

Three template files were moved into `templates/` (where `TEMPLATES_DIR`
actually looks) and had a **real bug** fixed: they used `{placeholder}`
syntax while the code substitutes them via `string.Template`, which only
honours `$placeholder`. This was masked because the files sat at repo root,
so the loader silently fell back to correct built-in defaults. Fixed and
verified by running the substitution, not by inspection.

## Environment constraints

- Python tooling works: `pip`, `venv`, and a project `.venv/` with
  `requests`, `python-dotenv`, and `pytest` installed. `rain_alert.py`
  imports cleanly against real dependencies.
- **Open-Meteo and Telegram are now allowlisted** (added 2026-08-19):
  `api.open-meteo.com`, `geocoding-api.open-meteo.com`, `api.telegram.org`.
  Verified live from inside the container, with a control test confirming
  the firewall is genuinely still enforcing (`example.com` and
  `www.wikipedia.org` blocked; `registry.npmjs.org` allowed via `base.txt`).
  Not allowlisted: `open-meteo.com` (docs) and
  `ensemble-api.open-meteo.com`.
- Mocked unit tests remain the right default for M3–M5 regardless; the
  allowlist only matters for live contract checks.
- **`rain_alert.py` has no dry-run path.** `main()` returns 1 without both
  Telegram variables, then enters `while True:` immediately. There is no
  `--once` or `--help` flag, so the program cannot be exercised end-to-end
  in-container. Worth adding during Milestone 8 as testability, not polish.

## Carried forward — open, not silently assumed

Per rule 6, these are unresolved as of this document:

1. ~~What "messages are sent a lot" actually looked like.~~ **RESOLVED
   2026-08-19: hourly, from the 2h tier's 1-hour cooldown, unacknowledged.**
   What remains open for M5 is the *definition of a distinct event* and the
   acknowledgment design — see above.
2. ~~Whether Open-Meteo exposes a distinct confidence field.~~
   **RESOLVED 2026-08-19: it does not.** See above.
3. Open-Meteo's rate limit. Still open — no response headers, docs host not
   allowlisted. Low practical risk at any sane interval; confirm before
   fixing Milestone 4's `/set_interval` lower bound.
4. Python replacements for the plan's `zod` / `eslint.config.mjs`.
5. Open Question 2 (repo split) — correctly deferred to Milestone 2.
6. This file is named `DISCOVERY.md` as the plan specifies, which conflicts
   with OKF's kebab-case filename convention. Resolve during Milestone 2's
   doc restructure, along with `PROGRESS.md`.
