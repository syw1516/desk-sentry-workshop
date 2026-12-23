#!/usr/bin/env python3
import json, datetime
d = json.load(open(f"leads/{datetime.date.today():%Y-%m-%d}.json"))
print(f"{len(d)} new leads today, e.g.")
for l in d[:5]:
    print(" ", l.get("title"), "|", l.get("company"), "|", l.get("location"))
