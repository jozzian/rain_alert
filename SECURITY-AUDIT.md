---
type: Guideline
title: Public-Repo Credential Audit
description: Milestone 1 secret-scan results for weather_warning_swiss_meteo and the rain-alert code, plus the preventive controls now in place.
timestamp: 2026-08-19T00:00:00Z
tags: [security, milestone-1, rain-alert]
---

# Public-Repo Credential Audit

Milestone 1 of the Rain-Alert Initiative. Committed even though the result
is clean, per the milestone's definition of done.

**Result: no credentials found on any scanned surface.**

## Scope and why it differs from the plan

The plan assumed a git-history sweep over the bot's own history. **There is
no such history** — the bot code was never committed anywhere (see
[DISCOVERY.md](./DISCOVERY.md)). The audit therefore covers:

1. the full history of the **create-next-app scaffold** currently occupying
   `weather_warning_swiss_meteo`, scanned *before* it is replaced;
2. the **rain-alert working tree** about to become the repo's first commit;
3. the repo's **non-code surfaces** — issues, PR comments, wiki, releases.

## 1. Scaffold git history — clean

Scanned a `--mirror` clone, so **all** refs including pull-request refs, not
just `main`.

| | |
| --- | --- |
| Refs | `main`, `update-homepage-heading`, `refs/pull/2/head`, `refs/pull/2/merge` |
| Commits | 4 |
| Distinct blobs | 23 (19 decodable as text) |

No `.env` file, and no credential-bearing config, was ever committed — the
19 paths are entirely `create-next-app` output.

Two independent scans, both reporting zero findings:

- `detect-secrets scan` (v1.5.0) over every blob in history, extracted to a
  flat directory so that content on deleted or orphaned refs was included.
- A pattern sweep for Telegram bot tokens, AWS access keys, PEM private-key
  blocks, GitHub/Slack/OpenAI/Google keys, JWTs, credentialed connection
  strings, and generic `key|secret|password|token = "..."` assignments.

Reproduce:

```bash
git clone --mirror https://github.com/jozzian/weather_warning_swiss_meteo scaffold.git
# extract every blob, then:
detect-secrets scan .
```

## 2. Rain-alert working tree — clean

`detect-secrets scan` over the tree (excluding `.venv/`) reports zero
findings. `.env.example` contains placeholders only — the bot token is
`123456789:AAxx...`, chat IDs are `111111111,222222222`. No real `.env`
exists in the workspace.

## 3. Non-code surfaces — clean

Checked via the public GitHub API:

| Surface | Result |
| --- | --- |
| Issues (all states) | 2 — #1 "Screen 1" (empty body), #2 the test PR. No secrets. |
| Issue comments | 0 |
| Pull requests | 1 (#2), benign body |
| PR review comments | 0 |
| Releases | 0 |
| Wiki | Disabled (`has_wiki: false`) |
| Forks | 0 |

## Rotation

**None required.** No credential was exposed, so there is nothing to
revoke. For reference, this project has exactly one secret — the Telegram
bot token, rotated via @BotFather. Open-Meteo needs no API key, so there is
no weather credential to manage.

## Preventive controls now in place

- **`.gitignore`** covers `.env` and `.env.*` (re-including `.env.example`),
  `.venv/`, `__pycache__/`, `.pytest_cache/`, runtime `state.json`, logs,
  and `.claude/settings.local.json`.
- **`scripts/pre-commit`**, installed by `scripts/install-hooks.sh`, with
  three independent guards:
  1. refuses any staged `.env` / `.env.*` other than `.env.example`;
  2. runs `detect-secrets-hook` against `.secrets.baseline`;
  3. greps the staged diff for Telegram-token shapes.
- **`.secrets.baseline`** — a clean baseline (zero findings).

Each guard was verified by staging a deliberate violation and confirming
the commit aborted; the token guard was re-verified after being narrowed
(below). To reproduce, stage a file containing a realistic token and
attempt a commit.

## Known limitations — read before trusting this

Per rule 6, stated plainly rather than left implied:

- **The token grep excludes `.env.example` by path.** That file ships a
  placeholder shaped exactly like a real token, which caused a false
  positive on the very first real commit. A genuine token pasted *into
  `.env.example`* would therefore slip past guard 3 and rest on
  `detect-secrets` alone. Treat that file as needing human eyes on review.
- The grep also skips lines containing `xxxx`, `EXAMPLE`, `<TOKEN>`, or
  `YOUR_TOKEN`, so documentation can show a token's shape.
- **`detect-secrets scan --baseline` must never be used in a hook.** It
  rewrites the baseline and always exits 0 — a hook built on it passes
  everything silently. The hook uses `detect-secrets-hook`. This was caught
  only because the hook was tested against a real secret; an untested hook
  here would have been worse than none.
- The hook is bypassable with `--no-verify`, by design.
- Scanning proves no secret was found by *these* detectors. It cannot prove
  none exists.

## Flagged for the human — not enabled automatically

- **GitHub push protection / secret scanning**: enable in repo Settings →
  Code security. Free for public repos. Not toggled here.
- **Personal email in the scaffold's commit history**: the pre-existing
  create-next-app commits were authored under a personal address rather
  than the account's `@users.noreply.github.com` alias. It is deliberately
  not reproduced in this document. This repo's own commits use
  `jozzian@pm.me`, set via a repo-local `git config user.email`. See
  "Residual exposure" below for what can and cannot be undone.
- **Home location removed from `.env.example`** (2026-08-19): the example
  postal code and commented coordinates pointed at a specific residential
  area. Replaced with Zurich city centre, which demonstrates the format
  without identifying anyone.

## Residual exposure — what a rewrite cannot fix

Stated plainly so it is not mistaken for solved:

- **This repo's own history was rewritten** to remove the location values
  before they persisted. They appeared in two commits that were briefly
  public; anyone who cloned in that window still has them. The values were
  a town-level postcode and coordinates, not a credential.
- **The scaffold's commits cannot be fully purged by us.** Force-pushing
  `main` orphans them, but GitHub keeps orphaned commits reachable by SHA,
  and `refs/pull/2/head` pins them permanently. The personal email in their
  author metadata therefore remains retrievable from the public repo no
  matter what is pushed. Removing it requires either deleting the
  repository outright, or asking GitHub Support to purge the orphaned
  objects and PR refs.
- **Recommended going forward**: enable "Keep my email addresses private"
  in GitHub account settings, which makes future commits use the
  `@users.noreply.github.com` alias automatically.
