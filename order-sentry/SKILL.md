# Order Sentry — OpenClaw skill (v2, workshop edition)

Wake the agent daily, sweep the feed, dedupe, and hand the user a clean
list of genuinely new LLM/AI orders. Zero recurring cost.

## Trigger

- Cron: `0 9 * * *` (local timezone) — or any message like "sweep for new AI orders".

## Procedure

1. Run the sweep:
   `python3 <skill_dir>/sweep.py`  (defaults: remoteok feed, LLM/AI keywords)
2. Read today's file `leads/<date>.json`.
3. For each lead, apply the **4-gate filter** and tag it:
   - gate 1 **free** — no pay-per-lead, no subscription required to reply
   - gate 2 **reachable** — a person in CN/EU/US can actually do the work from their timezone
   - gate 3 **match** — title+description matches the user's skills (llm/rag/agent/mlops)
   - gate 4 **worth it** — scope is one freelancer's month or less
4. Report: one line per lead that passed (title · company · salary · url + why it passed);
   leads that fail a gate go to a `parked` list with the failed gate named.
5. Optional bridge: with Atlassian credentials in `<skill_dir>/../tokens/`,
   `jira_bridge.py diff leads/<date>.json` → file `[NEW LEAD]` issues.

## Rules

- Never invent leads: every line must trace to a sweep id.
- Never pay: skip anything that costs money to bid; park it and say so.
- Idempotent: seen-ids file makes a role surface exactly once.
