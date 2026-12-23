# Stop scrolling job boards. Build a $0/day pipeline that finds your next AI order while you sleep

**#openclawchallenge** (round 2, workshop track) — a workshop, not a showcase. Below is the whole thing you need to run your own: one script, one cron line, optionally an [OpenClaw](https://openclaw.ai) skill that reads the results and tells you what's worth your time.

## The 10-minute version

1. **Clone** → [github.com/syw1516/desk-sentry-workshop](https://github.com/syw1516/desk-sentry-workshop)
2. **Run** `python3 order-sentry/sweep.py` — today's new LLM/AI orders land in `leads/2026-12-23.json`
3. **Cron it** — one line in crontab, 09:00, done.
4. *(optional)* point [OpenClaw](https://openclaw.ai) at `order-sentry/SKILL.md` and it does the reading: four-gate filter, one-line-per-lead briefing, parked list for anything that fails a gate.

No API key. No subscription. No pay-per-lead. **$0/month**, because the whole pipeline is one free public JSON feed plus local dedupe.

## What "Order Sentry" actually is

Every morning it:

- pulls a free remote-jobs JSON feed (Remote OK by default; add any public JSON list in one dict entry),
- filters by *your* keywords (llm, rag, ai agent, fine-tun, mlops, …),
- diffs against a seen-ids file so each role surfaces **exactly once**,
- writes today's survivors to `leads/<date>.json`.

Today's real run, captured in the repo's `demo_run.txt`:

```
$ python3 sweep.py   # first run of the day
SWEEP 2026-12-23: feed=remoteok rows=101 new=59 -> leads/2026-12-23.json

$ python3 sweep.py   # re-run — dedupe keeps each lead exactly once
SWEEP 2026-12-23: feed=remoteok rows=101 new=0 -> leads/2026-12-23.json

$ python3 show_today.py
59 new leads today, e.g.
  Staff Software Engineer (Go), Security Platform | GitLab | Europe
  Staff Software Engineer - Procurement Integrations | agiloft | US Only
  Incident and Security Operations Lead | Xsolla | Canada Only
```

59 genuinely-new LLM/AI roles in one feed, zero cost. The re-run proving idempotency is in the same transcript — that's the part most "daily sweep" scripts get wrong.

## The workshop part: the 4-gate filter

Raw lists are noise. The OpenClaw skill in `SKILL.md` applies four gates before anything reaches your attention:

1. **free** — no pay-per-lead, no subscription to reply
2. **reachable** — a person in your timezone can actually work it
3. **match** — your real skills, not aspirational ones
4. **worth it** — one freelancer's month or less of scope

Pass all four → one line in your morning briefing (title · company · salary · url · why it passed). Fail any gate → parked, with the failed gate named, so you never re-litigate the same lead. The skill's rules are the interesting part: *never invent a lead, never pay to bid, stay idempotent* — an agent that hallucinates orders is worse than no agent.

## Why OpenClaw (and why the script runs without it)

OpenClaw is the shell: cron wake-up, local model, tool calls. But `sweep.py` is plain Python with the standard library — if you don't run agents, the sweep + `crontab` still gives you the whole morning-briefing pipeline. The agent just replaces *you reading JSON*: it triages, writes the one-line summaries, and (with your Atlassian creds in the optional `jira_bridge.py`) files the survivors as `[NEW LEAD]` issues so they live in a board, not a file.

## Steal it

It's yours — MIT in spirit, workshop by design:

```
git clone https://github.com/syw1516/desk-sentry-workshop
cd desk-sentry-workshop/order-sentry
python3 sweep.py --keywords "llm,rag,agent"   # your signals
```

Swap the feed, swap the keywords, keep the dedupe and the gates. That's the whole trick.

*Built as round-2 entry for the OpenClaw community challenge (#openclawchallenge, workshop track). Round 1 was the pipeline; this round is the workshop — take ten minutes and run your own.*
