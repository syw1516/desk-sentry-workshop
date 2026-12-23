# Desk Sentry Workshop — your $0/day AI-order pipeline in 10 minutes

Turn a free remote-jobs feed into a morning briefing of genuinely new
LLM/AI orders. Built as an [OpenClaw](https://openclaw.ai) skill; the sweep
script also runs standalone (plain Python, no framework needed).

**Cost: $0/month.** One free JSON feed, no API keys, local cache fallback.

## 10-minute setup

```bash
# 1. the script (standalone, no dependencies)
git clone https://github.com/syw1516/desk-sentry-workshop
cd desk-sentry-workshop/order-sentry
python3 sweep.py            # first sweep: writes leads/2026-12-23.json

# 2. daily at 09:00
crontab -e
0 9 * * * cd ~/desk-sentry-workshop/order-sentry && python3 sweep.py >> sweep.log 2>&1

# 3. (optional) let OpenClaw do the reading + triage
#    point OpenClaw at SKILL.md — it sweeps, filters, and reports for you.
```

## What you get each morning

```
SWEEP 2026-12-23: feed=remoteok rows=98 new=4 -> leads/2026-12-23.json
```
plus a one-line-per-lead briefing, 4-gate filtered (free / reachable / match / worth it).

## Files

| file | job |
|---|---|
| `sweep.py` | feed → keywords → dedupe → `leads/<date>.json` (cache fallback) |
| `SKILL.md` | OpenClaw skill: triage procedure + 4-gate filter + rules |
| `jira_bridge.py` | optional: file passing leads as `[NEW LEAD]` Jira issues |

## Make it yours

- `--keywords "llm,rag,agent"` — your own signals
- add a feed to `FEEDS` in `sweep.py` (any public JSON list of jobs)
- `--out` redirects where the daily leads land

*Part of the OpenClaw community challenge (#openclawchallenge), round 2 —
the workshop track: steal this, it's yours.*
