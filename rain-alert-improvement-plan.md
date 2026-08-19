---
type: Guideline
title: Rain-Alert Configurability & Multi-Channel Notification Upgrade
description: Initiative definition and milestone breakdown for improving the rain-alert bot, for a Claude Code agent to execute inside devbox.
timestamp: 2026-08-19
---

# Rain-Alert Initiative (for Claude Code, running in devbox)

Repo: https://github.com/jozzian/weather_warning_swiss_meteo/
Sandbox: https://github.com/jozzian/devbox
Process standard: https://github.com/jozzian/agent-toolkit (written against **v0.3.0** — if agent-toolkit has moved on, check its CHANGELOG.md for rule changes before treating this doc as current)

> Note on the frontmatter above: OKF's `type` enum (`Component | Flow |
> Screen | Convention | Guideline | Index`) has no `Initiative` value, even
> though `prototyping-system.md` rule 11 makes Initiative a first-class
> planning unit. `Guideline` is the closest fit, used here as a judgment
> call — worth deciding for real in agent-toolkit if this doc shape recurs.

## Standard being followed — reference, not restated

Per `prototyping-system.md` rule 4 (single source of truth per fact), this
doc does not restate agent-toolkit's conventions. Read these directly before
starting:
- `rules/prototyping-system.md` — all 12 rules, especially 2, 3, 4, 6, 7, 9,
  11, 12 (cited by number below, not re-explained).
- `conventions/okf.md` — frontmatter spec and doc conventions for every new
  doc file this initiative produces.
- `conventions/repo-structure.md` — multi-repo convention (see open
  question below on whether/how it applies here).
- `conventions/release-process.md` — VERSION + CHANGELOG + tag process.
- `skills/design-pipeline/SKILL.md` — **not applicable to this initiative**
  unless a web dashboard UI gets scoped in later. This work is bot commands,
  not screens/flows — skip Stages 1-5. Revisit if that changes.

## Standing rules — apply to every milestone below, not just where restated

- **Rule 2 (propose vs. execute):** if a change is checkable before the
  human sees it (a test exists and runs), execute directly and show the
  verification. If it can't be checked first (no test, no network access to
  verify against), propose it — describe the change — before executing.
- **Rule 6:** every milestone's own output names what's still open, stubbed,
  or unverified. Don't let "done" read as more complete than it is.
- **Rule 12:** before every commit, review what's actually staged
  (`git status`, `git diff --cached`) for secrets, stray build/debug files,
  and anything that doesn't belong — every commit, not just Milestone 1.
- **Rule 5:** don't hardcode things like "12/12 tests passing" in prose docs
  — state the command that produces the number, or timestamp the claim.
- Maintain `PROGRESS.md` at the app repo root: one checkbox per deliverable
  below, updated as you go — this is the actual cross-session state, not
  memory.

---

## Open question 1 — Workspace layout — RESOLVED (2026-08-19)

agent-toolkit's session-start hook (`claude-config/session-start-repo-check.sh`)
auto-discovers sibling git repos under a workspace root and expects
`agent-toolkit` cloned alongside your product repo(s), with `.claude/`
living at that workspace root — not inside any one product repo. devbox
scopes its container to a single bind-mounted project directory
(`/workspaces/app`), and no sibling clone exists.

**Decision:** don't restructure devbox's mount to a workspace root, and
don't clone `agent-toolkit` locally at all. The session-start hook simply
won't run — accepted. Rule/convention files (`rules/prototyping-system.md`,
`conventions/okf.md`, etc.) get fetched individually via WebFetch from
`raw.githubusercontent.com` whenever a milestone needs to cite one, rather
than kept as a local checkout. Requires `raw.githubusercontent.com` on the
firewall allowlist (see Milestone 0).

## Open question 2 — Repo split (resolve during Milestone 2, not before)

`repo-structure.md`: design-system and multi-app/backend splits only apply
"if genuinely separate concerns exist." This is one small service (reportedly
a Python app plus bot command handling — unconfirmed until Milestone 0 reads
the actual repo) — my recommendation is **don't split yet**:
keep one app repo, OKF-format the docs as a subfolder within it, and revisit
only if a second app or backend genuinely emerges (the convention's own
stated trigger). Milestone 2 records this as an explicit decision either
way, per rule 7 — not left as a default nobody chose.

---

## Initiative framing (Stage 0 fields, per design-pipeline skill)

**Required fields:**
- **Initiative name:** Rain-Alert Configurability & Multi-Channel
  Notification Upgrade
- **Current situation:** a Telegram bot ("rain-alert," CT101 in the
  home-lab setup) is apparently running and sending Swiss weather alerts on
  a hardcoded ~20-minute check interval, but the linked GitHub repo
  currently contains only an unmodified `create-next-app` scaffold — the
  real implementation's location and stack are unconfirmed. The repo is now
  public with an unaudited history.
- **Problem or opportunity:** scenario definitions, message text, postcode,
  and check interval are all currently hardcoded/unconfigurable; the bot
  reportedly over-notifies; the system is single-channel (Telegram only);
  docs don't reflect reality; a leaked-credential risk exists on a
  now-public repo that's never been scanned.
- **Target users:** the repo owner, as sole operator and sole recipient of
  alerts.
- **Scope & boundaries:**
  - **In:** scenario config engine (hot/rain/cold) with operator + threshold
    + confidence ("chance"), `/scenario`, `/update_text`, Swiss-only
    postcode command, configurable check-interval command, fixing
    over-notification — **every one of these config options exposed as a
    Telegram bot command**, Telegram setup docs, full security audit of the
    now-public repo, OKF-based docs restructure, self-hosting guide
    (Proxmox/CT101 stays the deployment target, not migrated), general
    code-quality pass.
  - **Out (this iteration):** Signal support (deferred entirely — see
    Milestone 6; decided 2026-08-19, Telegram-only for now), full multi-repo
    split (deferred to Open Question 2's outcome), design-pipeline Stages
    1-5 (no UI screens in scope), a web dashboard, any notification channel
    beyond Telegram.
- **MVP specification:** the operator can define/edit hot/rain/cold
  scenarios and their message text, restrict the postcode to Switzerland,
  control how often the bot checks the forecast, and stop receiving
  repeat/duplicate alerts for a condition that hasn't changed — all via bot
  commands, without hand-editing config on the server.

**Filled in as they become real (not fabricated now):** expected impact,
evidence, known dependencies, acceptance criteria, success metrics, risks —
left open per rule 6, not guessed.

---

## Milestone 0 — Discovery & Workspace Setup

The bot runs on the human's own Proxmox server (CT101), and it's staying
there — no migration, no request for live-server access. Everything M0
needs to confirm lives in the repo's actual code, not on the deployment
host. The real blocker so far has been devbox network access, not repo
clarity:

- `github.com` and `raw.githubusercontent.com` were not on the firewall
  allowlist and nothing had been cloned — resolved by the human running
  `devbox firewall add github.com` and `devbox firewall add
  raw.githubusercontent.com` on the host.

**Deliverables**
- Clone `weather_warning_swiss_meteo` and read it directly. Confirm/refute:
  is `main` still just the create-next-app scaffold, or (per the human,
  reportedly Python) something else entirely? Get the actual stack right
  before Milestones 3/8 lock in stack-specific tooling (`zod`,
  `eslint.config.mjs`) that may not apply.
- Identify the actual weather data source in use from the code itself
  (determines which domain needs firewall allowlisting later — don't
  guess, don't ask the human, read it).
- Identify the actual current check-interval mechanism (cron, systemd
  timer, in-process scheduler) from the code and confirm it really is
  ~20 min and really is level-triggered (fires every poll while the
  condition holds) — this is the root of the "sent a lot" complaint and
  needs confirming, not assuming.
- Open Question 1 (workspace layout) is resolved — see above: no sibling
  clone, no session-start hook, `agent-toolkit` files fetched on demand via
  WebFetch.
- `DISCOVERY.md` (OKF frontmatter, `type: Guideline`) recording all of the
  above.

**Non-scope:** no code changes yet. No access to or changes on the live
Proxmox/CT101 deployment — it stays exactly where it is.

**Open questions to carry forward:** anything M0 couldn't confirm gets
listed explicitly, not silently assumed in later milestones.

**Definition of done:** human confirms `DISCOVERY.md` before any code
changes begin.

---

## Milestone 1 — Security: Public-Repo Credential Audit

**Deliverables**
- Full git-history secret scan (`gitleaks detect --source . --log-opts="--all"`
  or equivalent), plus a manual check of GitHub Issues/PR comments/wiki —
  secrets pasted into an issue don't show up in a code scan.
- Anything found: rotate/revoke at the source first (regenerate the
  Telegram token via @BotFather, rotate any weather/geocoding API key) —
  purging git history without rotating does nothing, since the repo was
  already public.
- If history rewrite is needed: `git filter-repo` + force-push, with a
  clear note that anyone with a prior clone still has the old secret.
- Prevention: `.gitignore` for `.env*`, a committed `.env.example` with
  placeholders only, a pre-commit secret-scan hook — this is what makes
  rule 12 enforceable going forward, not just a one-time cleanup.
- Flag (don't silently enable) GitHub push protection / secret scanning in
  repo settings for the human to turn on.

**Non-scope:** feature work. This milestone is cleanup only.

**Definition of done:** scan report committed even if clean; any real
findings confirmed rotated by the human; `.env.example`/`.gitignore`/hook in
place.

---

## Milestone 2 — Repo Structure & Documentation (OKF)

**Deliverables**
- Resolve Open Question 2 (repo split) explicitly — record the decision and
  its reasoning in a doc, per rule 7, whichever way it goes.
- Restructure docs to OKF: kebab-case filenames, required frontmatter
  (`type`, `title`, `description`, `timestamp`), one concept per file,
  `index.md` per catalog directory.
- Replace the current create-next-app boilerplate `README.md` with one that
  actually describes rain-alert (per rule 8: README is for humans, separate
  from agent instructions).
- Set up `AGENTS.md`: devbox already seeds a sandbox-specific one — **don't
  replace it**, append a pointer to `agent-toolkit/rules/prototyping-system.md`
  within it (rule 4 + rule 8: reference, don't restate; agent-instructions
  file, not duplicated).
- Add `VERSION` (starts at `0.0.0` or similar until first real release) and
  `CHANGELOG.md` per `release-process.md`, `[Unreleased]` section holding
  everything until Milestone 9 completes, at which point cut `v0.1.0`.
- If the session-start hook applies (per Open Question 1's resolution),
  install it and confirm it actually reports repo state on a fresh session.

**Non-scope:** no application/bot-logic changes.

**Definition of done:** OKF quality checklist (from `okf.md`) passes on
every new doc; human has signed off on the repo-split decision.

---

## Milestone 3 — Scenario & Config Data Model

"Chance" is confirmed as **forecast confidence threshold** — the schema
below is locked in, not a draft to re-confirm:

```jsonc
{
  "scenarios": [
    {
      "id": "rain",
      "label": "Rain warning",
      "metric": "precipitation_probability",
      "operator": ">=",                  // one of: <, <=, >, >=, ==
      "threshold": 60,
      "confidence_threshold": 70,        // "chance": only fire if the
                                          // forecast's own confidence >= this %
      "message_template": "Rain expected today ({value}%). Bring an umbrella."
    },
    {
      "id": "hot",
      "metric": "temperature_max_c",
      "operator": ">=",
      "threshold": 30,
      "confidence_threshold": null,      // confirm during M3: does the
                                          // weather source expose a
                                          // confidence figure for temp too?
      "message_template": "Hot day ahead: {value}°C expected."
    },
    {
      "id": "cold",
      "metric": "temperature_min_c",
      "operator": "<=",
      "threshold": 0,
      "confidence_threshold": null,
      "message_template": "Cold snap: {value}°C expected."
    }
  ]
}
```

Per rule 9, `hot`/`rain`/`cold` (and their `metric` values) are a **closed,
audited list** — extend it deliberately in one place when a new scenario
type is added, not by improvising a fourth type ad hoc in a command handler.

**Deliverables**
- Schema validating the structure above, using whatever fits the actual
  stack confirmed in Milestone 0 (e.g. `pydantic` if Python, `zod` if
  TypeScript — don't assume TypeScript; the human's best guess is Python
  but Milestone 0's repo read is the source of truth).
- File-based config persistence (a database is overkill for a single-
  instance LXC deployment unless the human wants one — don't introduce one
  silently).
- Postcode: 4-digit numeric, validated against actual Swiss PLZ
  ranges/dataset, not just a regex — reject non-Swiss codes with a clear
  bot reply, not a silent failure.
- Unit tests: valid/invalid postcodes, valid/invalid operators, boundary
  conditions on thresholds and confidence.

**Non-scope:** command handlers themselves (Milestone 4), notification
frequency logic (Milestone 5).

**Test strategy (devbox-safe):** pure logic/validation, no network needed —
runs under the default firewall, no blockers expected (rule 2: fully
checkable, execute directly).

**Definition of done:** schema tests passing, config round-trips
(write → read → matches) verified in a test.

---

## Milestone 4 — Bot Commands

**Deliverables**
- `/scenario` — define/list/edit a scenario against the Milestone 3 schema.
- `/update_text` — update `message_template` for an existing scenario.
- Postcode-change command (name it consistently with whatever's already
  deployed, per Milestone 0's findings — don't invent a naming convention
  that clashes with the real bot).
- A check-interval command (e.g. `/set_interval 30m`), replacing the
  currently-hardcoded ~20 min. Needs a minimum bound confirmed against the
  actual weather API's rate limit (from Milestone 0) so the operator can't
  accidentally set an interval that gets the bot rate-limited or banned.
- Input validation on every command with helpful bot replies, not stack
  traces.
- Command-handler unit tests against a **mocked** Telegram client — no real
  network call, runs inside devbox without needing `api.telegram.org`
  allowlisted.

**Non-scope:** the actual notification-frequency fix (that's the alerting
logic in Milestone 5, not the command surface here — `/set_interval` just
changes how often the bot *checks*, not how often it *notifies*, which are
being deliberately separated).

**Test strategy (devbox-safe):** mocked-client tests execute directly. One
real end-to-end send needs `api.telegram.org` allowlisted plus a bot token
via the credential proxy — ask for both explicitly if you want that,
optional/nice-to-have, not blocking (rule 2: this specific check can't be
verified inside devbox, so propose rather than attempt silently).

**Definition of done:** all commands pass against the mocked client;
validation covers Swiss-postcode, operator, and interval-bound edge cases.

---

## Milestone 5 — Alert Frequency & Over-Notification Fix

This is the "messages are sent a lot" problem. Root cause per Milestone 0's
confirmation is likely: the bot is **level-triggered** — it re-notifies on
every check cycle while a condition continues to hold, rather than only on
the transition into/out of matching. Confirm that's actually the cause
before building the fix (rule 2 — verify, don't assume).

**Open questions — resolve with the human before implementing:**
- Default notify mode: **edge-triggered** (notify once when a scenario
  starts matching, once when it stops, silent while unchanged) is the
  recommended default — confirm before building.
- Should there also be a periodic "still active" reminder (e.g. once daily
  while a rain warning remains true), or is pure edge-triggering enough?
- Is this setting global, or configurable per scenario (a user might want
  edge-triggered rain warnings but every-check hot-day reminders)?

**Deliverables (pending the above)**
- Extend the Milestone 3 schema with a `notify_mode` field
  (`"edge" | "every_check" | "cooldown"`) and, if `cooldown` is wanted, a
  `cooldown_minutes` field.
- State tracking: last-known match state per scenario, persisted so a
  restart doesn't cause a false "just started matching" re-fire.
- Tests covering: state transition fires a notification, unchanged state
  doesn't, a restart with prior state loaded doesn't spuriously re-fire.

**Non-scope:** UI/dashboard for viewing notification history — out of
scope per the Initiative's stated boundaries.

**Test strategy (devbox-safe):** state-machine logic, no network needed —
fully testable inside devbox.

**Definition of done:** human confirms the chosen notify mode matches
actual desired behavior, not just what's easiest to build.

---

## Milestone 6 — Telegram Setup Docs

**Decided 2026-08-19: Telegram-only for this iteration.** Signal support
(docs or implementation) is fully deferred, not just "depth TBD" — revisit
as a future initiative if it comes up again. Don't build the
`NotificationChannel` abstraction speculatively for a second channel that
isn't being added right now (would violate the no-hypothetical-abstraction
guidance) — a single Telegram-only send path is fine.

**Deliverables**
- `docs/setup-telegram.md` (OKF frontmatter): draft the standard public
  @BotFather flow (`/newbot` → username → token → `/setcommands`), then
  flag it for the human to correct with the actual project-specific details
  (bot username, webhook vs. polling) — that history isn't recoverable from
  the repo.

**Non-scope:** Signal, or any other notification channel.

**Definition of done:** Telegram doc matches what's actually deployed
(human-verified).

---

## Milestone 7 — Self-Hosting Guide

**Deliverables**
- `docs/self-hosting.md` (OKF frontmatter): prerequisites, required env
  vars (referencing `.env.example` from Milestone 1), how to run standalone,
  and the Proxmox-LXC deployment as a worked example — genericized
  (`<lxc-ip>`, `<router-ip>`) rather than your real home-lab values.
- Note every external dependency: weather API key, Telegram bot token,
  Swiss postcode dataset source.

**Definition of done:** someone with no context could go from clone to
running instance using only this doc.

---

## Milestone 8 — General Code Quality Pass

**Deliverables**
- Read-through for type-safety gaps, unhandled promise rejections, missing
  validation on the weather-API response itself (don't trust it blindly),
  and leftover create-next-app scaffold that's no longer needed.
- Lint/format using whatever's already configured in the repo (confirmed in
  Milestone 0 — e.g. `ruff`/`flake8` if Python, `eslint.config.mjs` if not)
  — don't introduce a second toolchain.
- `CODE_REVIEW.md` (OKF frontmatter) summarizing fixes made vs. findings
  flagged for the human — don't silently make architecturally significant
  calls.

**Definition of done:** lint passes clean; nothing behavior-changing landed
without a `PROGRESS.md`/`CHANGELOG.md` entry.

---

## Milestone 9 — Test Strategy Recap & Deployment Handoff

devbox can't reach the home LAN or (by default) Telegram's API — full
end-to-end verification can't happen entirely inside the sandbox. Make that
explicit rather than pretending otherwise.

**Deliverables**
- `docs/testing.md` (OKF frontmatter), two tiers:
  1. **Inside devbox (automated, every change):** everything from
     Milestones 3-5 — schema/postcode/interval validation, mocked command
     handlers, notification state-machine tests.
  2. **Outside devbox (manual, pre-deploy):** a checklist run against the
     real deployment (wherever Milestone 0 found it) — real commands, a real
     scenario firing once, confirming the notify-mode fix actually reduces
     message volume as intended.
- A rollback note: how to revert on the real deployment if something
  misbehaves — matters more here since Milestone 0 may have found the
  current deployment isn't git-based at all.
- Cut `v0.1.0` per `release-process.md` once this milestone's checklist is
  confirmed by the human.

**Definition of done:** human has run the manual checklist once and
confirmed it matches automated test expectations; `v0.1.0` tagged.

---

## Quick reference: when you're blocked in devbox

| You need... | You can't do it yourself. Ask the human to run: |
|---|---|
| A new domain reachable (Telegram, weather API, geocoding) | `devbox firewall add <domain>` |
| A whole tool's domain set | `devbox firewall enable <preset>` |
| To check what's currently allowed | `devbox firewall list` (they run it, share output with you) |
| A real credential for a live test | confirm it's registered in the host-side credential proxy config — you'll never see the raw value either way |
