#!/usr/bin/env python3
"""Order Sentry sweep — the 10-minute $0 AI-order pipeline, generalized.

Sweeps a free remote-jobs JSON feed, filters by your keywords, diffs against
a seen-ids file so each role surfaces exactly once, and writes today's new
leads to leads/YYYY-MM-DD.json. Cache fallback keeps a flaky network from
killing the morning run. No API key, no subscription: $0/month.

Usage:
  python3 sweep.py                      # defaults: remoteok feed, LLM/AI keywords
  python3 sweep.py --keywords "llm,rag" --out ./leads
  CRON:  0 9 * * *  cd /path && python3 order-sentry/sweep.py >> sweep.log 2>&1
"""
import json, os, sys, time, urllib.request, argparse, datetime, pathlib

HERE = pathlib.Path(__file__).resolve().parent
CACHE = HERE / "cache.json"
DEFAULT_KW = ["llm", "large language model", "mlops", "prompt engineer", "rag",
              "generative ai", "ai agent", "machine learning engineer",
              "inference", "fine-tun", "embedding"]
FEEDS = {
    "remoteok": "https://remoteok.com/json",
}

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (OrderSentry)"})
    try:
        data = urllib.request.urlopen(req, timeout=30).read()
        CACHE.write_bytes(data)
        return json.loads(data)
    except Exception:
        if CACHE.exists() and time.time() - CACHE.stat().st_mtime < 12 * 3600:
            print("[cache fallback] feed slow — using fresh local cache", file=sys.stderr)
            return json.loads(CACHE.read_bytes())
        raise SystemExit("feed fetch failed and no fresh cache")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--feed", default="remoteok", choices=sorted(FEEDS))
    ap.add_argument("--keywords", default=",".join(DEFAULT_KW))
    ap.add_argument("--out", default=str(HERE / "leads"))
    a = ap.parse_args()
    kws = [k.strip() for k in a.keywords.split(",") if k.strip()]
    rows = fetch(FEEDS[a.feed])
    rows = rows.get("jobs", rows) if isinstance(rows, dict) else rows
    seen_f = HERE / "seen_ids.json"
    seen = set(json.loads(seen_f.read_text())) if seen_f.exists() else set()
    new = []
    for j in rows:
        text = " ".join([str(j.get("title", "")), str(j.get("description", ""))]).lower()
        hit = [k for k in kws if k in text]
        jid = str(j.get("id") or j.get("idhash") or j.get("title"))
        if hit and jid not in seen:
            lo, hi = j.get("salary_min"), j.get("salary_max")
            salary = None
            if lo or hi:
                salary = (str(lo) if lo else "0") + ("-" + str(hi) if hi else "")
            new.append({"id": jid, "title": j.get("position") or j.get("title"),
                       "company": j.get("company"), "location": j.get("location"),
                       "url": j.get("apply_url") or j.get("url"),
                       "salary": salary, "keywords": hit})
            seen.add(jid)
    seen_f.write_text(json.dumps(sorted(seen)))
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    today = out / f"{datetime.date.today():%Y-%m-%d}.json"
    # merge with today's existing file so intra-day re-runs don't wipe earlier leads
    existing = json.loads(today.read_text()) if today.exists() else []
    have = {l.get("id") for l in existing}
    today.write_text(json.dumps(existing + [l for l in new if l.get("id") not in have], indent=1))
    print(f"SWEEP {datetime.date.today():%Y-%m-%d}: feed={a.feed} rows={len(rows)} new={len(new)} -> {today}")

if __name__ == "__main__":
    main()
