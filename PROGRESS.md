# PROGRESS

Cross-session state for the Rain-Alert Initiative
(`rain-alert-improvement-plan.md`). Read this first in any new session
before resuming work — it reflects what actually happened, not the plan's
original guesses.

**Status as of 2026-08-19: M0 complete (signed off). M1 scan complete and
clean; M1's push half is blocked on a host credential.** The repo now
exists locally with one commit; the scaffold's history is preserved on the
local branch `archive/nextjs-scaffold`. **Nothing has been pushed.**

---

## Done

- [x] Firewall: `github.com` and `raw.githubusercontent.com` added and
      confirmed reachable (`git ls-remote` succeeded).
- [x] Open Question 1 (workspace layout) resolved: **no** `agent-toolkit`
      sibling clone, **no** session-start hook. Its rule/convention files
      get pulled via WebFetch on demand instead of a local checkout.
- [x] Checked `weather_warning_swiss_meteo` on GitHub directly — confirmed
      `main` is genuinely still an untouched `create-next-app` scaffold
      (`package.json` name: `"simple-saas"`, Next.js 16/React 19). No bot
      code there. This was a red herring — the real code was never in that
      repo; see below.
- [x] Human provided the actual bot code by dropping local files into
      `/workspaces/app` (last surviving version, no older versions or repo
      history available). Files as originally dropped:
      `rain_alert_v5.py`, `README.md`, `env.example`, `12h_warning.txt`,
      `2h_warning.txt`, `covered_confirm.txt`.
- [x] Reconstructed what was missing (README/requirements referenced these
      but they weren't provided — human confirmed nothing else exists):
  - `requirements.txt` — `requests`, `python-dotenv` (only 2 third-party
    imports in the code, confirmed via grep).
  - `rain_alert.service` — systemd unit matching the README's documented
    `/opt/rain_alert` deployment. **Deviates from the README slightly**:
    added a dedicated `rain_alert` user + `ProtectSystem=strict` hardening
    that the README's literal steps don't create — needs covering in
    Milestone 7's self-hosting doc (create the user, or drop the
    hardening).
- [x] Renamed `rain_alert_v5.py` → `rain_alert.py` and `env.example` →
      `.env.example` to match what the README/service file reference.
- [x] Moved the 3 template files into `templates/` (where the code actually
      looks for them via `TEMPLATES_DIR`).
- [x] **Fixed a real bug**: the template files used `{placeholder}` syntax,
      but the code loads them via Python's `string.Template`, which only
      substitutes `$placeholder`. Converted all three to `$`-style.
      Verified by actually running the substitution logic (not just
      inspection) — confirmed no unfilled placeholders remain. This bug was
      previously masked because the files lived at repo root instead of
      `templates/`, so the code was silently falling back to its correct
      built-in `$`-style defaults.
- [x] Syntax-checked `rain_alert.py` (`ast.parse`) — clean.
- [x] **devbox Python tooling blocker resolved** (human's separate
      devbox-agent session landed it). Verified in-container:
      `python3 -m pip` = pip 23.0.1, `ensurepip` present, `python3 -m venv`
      succeeds. No `uv`/`uvx`/`pipx` — plain venv + pip is the path.
- [x] Created project venv at `.venv/` and installed from PyPI (reachable,
      `pypi.org` already in `base.txt`): `requests` 2.34.2,
      `python-dotenv` 1.2.3 (runtime, per `requirements.txt`) and `pytest`
      9.1.1 (dev, for M3-M5 tests).
- [x] **`rain_alert.py` now imports cleanly with real dependencies** — the
      first verification stronger than `ast.parse`, previously impossible.
      Use `./.venv/bin/python` and `./.venv/bin/pytest` for all runs.

## Key findings vs. the plan's original assumptions (plan needs no further
edits for these — noting here for the eventual `DISCOVERY.md`)

- **Weather source**: Open-Meteo (`api.open-meteo.com` +
  `geocoding-api.open-meteo.com`), `icon_seamless` model. No API key —
  simplifies Milestone 1 (only the Telegram bot token needs rotation
  handling, not a weather API key).
- **Check mechanism**: in-process Python scheduler thread
  (`while True: run_check(); sleep(CHECK_INTERVAL)`), deployed as a
  **systemd service** — not cron. Already configurable via
  `CHECK_INTERVAL_SECONDS` env var (default 1800s/30min, not ~20min as the
  plan guessed).
- **Over-notification root cause — CONFIRMED (human, 2026-08-19): hourly.**
  An earlier revision of this file claimed M5's level-triggered premise was
  wrong because cooldown dedup exists. **That was wrong.** `cooldown_active()`
  measures only time since last send — a rate limiter, not edge detection.
  `ALERT_COOLDOWN_2H` defaults to 1h, so the imminent alert re-fires every
  hour for the whole rain event. The 12h tier (12h cooldown) is not
  involved. The 30-min check interval is not the driver. Design gap: no
  acknowledgment exists that is distinct from `/covered`. Full detail and
  proposed direction in `DISCOVERY.md`.
- **No hot/cold scenarios exist yet** — only two rain tiers (12h advance,
  2h imminent). Milestone 3/4's scenario engine is genuinely greenfield,
  not a refactor of existing scenario logic.
- **No separate "confidence" field exists** — `precipitation_probability`
  is used directly as both signal and threshold. Milestone 3 needs to
  confirm whether Open-Meteo exposes a distinct confidence figure at all,
  or drop that field from the schema.
- Postcode validation today is just "geocode it, filter to `country_code ==
  'CH'`" — not validated against a real PLZ dataset before the API call, as
  Milestone 3 wants.
- The bot already supports multi-recipient Telegram (`TELEGRAM_CHAT_ID`
  comma-separated) — contradicts the Initiative framing's "sole recipient"
  line slightly; not a blocker, just noted.

## Blocked

*Nothing is currently blocked on tooling or network.*

- ~~devbox has no working Python package tooling.~~ **RESOLVED** — `pip` +
  `venv` are in the image; `.venv/` is set up.
- ~~Open-Meteo and Telegram not on the firewall allowlist.~~ **RESOLVED
  2026-08-19** — human added `api.open-meteo.com`,
  `geocoding-api.open-meteo.com`, `api.telegram.org`. Verified live from
  inside the container, with a control test confirming the firewall still
  enforces (`example.com`/`wikipedia.org` blocked, `registry.npmjs.org`
  allowed).
  - Note: `devbox firewall add` printed `permission denied ... docker.sock`
    and "no running container -- change takes effect next start". **That
    message was misleading** — the rules were live without a restart. The
    host user lacks docker-socket access, so devbox couldn't detect the
    running container. Fix on host: `sudo usermod -aG docker $USER`, then
    re-login, so future adds report accurately.
  - Still NOT allowlisted: `open-meteo.com` (docs) and
    `ensemble-api.open-meteo.com` (both verified blocked).
- `rain_alert.py` still has **no dry-run / `--help` path**: `main()` returns
  1 without both Telegram vars, then enters `while True:` with a background
  poller thread. Cannot be exercised end-to-end in-container without real
  credentials. Add a `--dry-run`/`--once` flag in Milestone 8 — testability,
  not polish.

## Still open / not yet decided

- ~~Repo relationship~~ **ANSWERED (2026-08-19, human): this code replaces
  the scaffold in `weather_warning_swiss_meteo`.** Recorded in
  `DISCOVERY.md`. Still to do: `/workspaces/app` is not a git repo yet, and
  pushing needs a `github.com` entry in
  `~/.devbox/credentials/<project>.json` on the host (`gh` is not installed
  in this image; `git` 2.39.5 is).
- Open Question 2 (repo split, Milestone 2) — not yet addressed, correctly
  deferred per the plan.
- ~~`DISCOVERY.md` not yet written~~ **WRITTEN (2026-08-19)** with OKF
  frontmatter (`type: Guideline`, spec fetched from agent-toolkit via
  WebFetch). **Awaiting human confirmation — that is M0's definition of
  done.**
- GitHub credential (`github.com` entry in
  `~/.devbox/credentials/<project>.json`) not yet added — not needed until
  a push/PR/force-push is actually required (Milestone 1 possibly,
  Milestone 9 definitely).

## Next action (start here)

**Waiting on the human to push.** Everything is staged for it; see
`SECURITY-AUDIT.md` for the M1 result.

Local state: `main` = one commit (`Initial commit: rain-alert bot ...`),
remote `origin` configured, scaffold history preserved on
`archive/nextjs-scaffold` (upstream deliberately unset so a stray `git push`
from it cannot hit `main`).

Push is **not possible from inside the container**: `/etc/devbox/credentials.json`
is `{"credentials":[]}` and `api.github.com/user` returns 401. Either the
human adds a `github.com` credential on the host and restarts, or the human
runs the push from the host. `gh` is not installed here.

The push replaces the remote's `main` with unrelated history, so it needs
`--force`. Recommended order: push `archive/nextjs-scaffold` FIRST (so the
scaffold survives on the remote), then force-push `main`. Open PR #2 should
be closed — it targets a `main` that will no longer exist.

**After the push, remaining M1 items:**
- Enable GitHub push protection / secret scanning in repo settings (flagged,
  deliberately not enabled automatically).
- Decide on the two privacy notes in `SECURITY-AUDIT.md` (personal email in
  scaffold commits -- see SECURITY-AUDIT.md "Residual exposure"). The
  `.env.example` location values were removed on 2026-08-19 by rewriting
  this repo's two commits.

Then **Milestone 2** (repo structure / OKF docs), which also resolves Open
Question 2 (repo split).

## File state right now (`/workspaces/app`, git repo on branch `main`)

```
rain_alert.py          (renamed from rain_alert_v5.py)
README.md              (as provided, unmodified)
requirements.txt       (reconstructed)
rain_alert.service     (reconstructed)
.env.example           (renamed from env.example)
templates/
  12h_warning.txt      (moved + fixed: {ph} -> $ph)
  2h_warning.txt       (moved + fixed: {ph} -> $ph)
  covered_confirm.txt  (moved + fixed: {ph} -> $ph)
rain-alert-improvement-plan.md   (updated per earlier decisions)
PROGRESS.md            (this file)
DISCOVERY.md           (M0 deliverable, OKF frontmatter)
SECURITY-AUDIT.md      (NEW: M1 deliverable, scan report)
.gitignore             (NEW)
.secrets.baseline      (NEW: clean)
requirements-dev.txt   (NEW: pytest, detect-secrets)
scripts/               (NEW: pre-commit, install-hooks.sh)
.venv/                 (NEW: requests, python-dotenv, pytest — not to be
                        committed; needs a .gitignore entry once this
                        becomes a git repo, alongside the .env* rules
                        Milestone 1 calls for)
```
