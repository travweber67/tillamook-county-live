#!/usr/bin/env python3
"""Fail-soft expiry prune for data/community-events.json (Tillamook County Live).

Wired into the fetcher publish script (Dec 11, 2026, Travis approved).
Runs after the fetcher carry, before git add; a prune only produces a
commit on the first run after an entry expires.

Rules (mirroring the renderer's todayStrPT() filter):
- Keep entries dated today (America/Los_Angeles) or later; today is kept
  all day, so pruning can never remove a visible card.
- One entry per event-day, no end-date field in this schema, so per-entry
  filtering is correct. If an end_date field is ever added, the rule
  becomes max(date, end_date) >= today.
- Never prune an entry whose date is missing/unparseable: keep and flag.
- Safety cap: refuse to remove more than 50% of entries in one run (that
  signals a clock/date bug, not real expiry). The Dec 11, 2026 backlog
  prune (87/119) was done by hand so this cap can stay tight.
- Empty result from non-empty input: leave the file untouched.
- Preserve format exactly (key order, entry order, top-level keys,
  1-space indent); verified by round-trip re-serialization, else skip.
- Write only if something was removed (no timestamp churn).
- Any error: leave the file untouched, log, exit 0 (publish proceeds).
  Git history is the rollback; no .bak files in data/ (web-served).

Usage: prune_community_events.py [path]  (default data/community-events.json)
"""
import json
import sys
from datetime import datetime
from zoneinfo import ZoneInfo


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "data/community-events.json"
    try:
        today = datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
        raw = open(path, encoding="utf-8").read()
        data = json.loads(raw)
        events = data.get("events")
        if not isinstance(events, list) or not events:
            print(f"prune: {path} has no events list; untouched")
            return 0
        # Format-preservation proof before touching anything. The live
        # file has no trailing newline; preserve whichever it has.
        suffix = "\n" if raw.endswith("\n") else ""
        if json.dumps(data, indent=1, ensure_ascii=False) + suffix != raw:
            print(f"prune: {path} does not round-trip in 1-space format; untouched")
            return 0
        kept, removed = [], []
        for ev in events:
            d = ev.get("date") if isinstance(ev, dict) else None
            try:
                datetime.strptime(d, "%Y-%m-%d")
                parseable = isinstance(d, str) and len(d) == 10
            except Exception:
                parseable = False
            if not parseable:
                print(f"prune: keeping entry with unparseable date {d!r}: "
                      f"{(ev.get('title') if isinstance(ev, dict) else ev)!r}")
                kept.append(ev)
            elif d >= today:
                kept.append(ev)
            else:
                removed.append(ev)
        if not removed:
            print(f"prune: nothing past {today} in {path} ({len(events)} entries)")
            return 0
        if not kept:
            print(f"prune: would empty {path}; untouched")
            return 0
        if len(removed) * 2 > len(events):
            print(f"prune: refusing to remove {len(removed)}/{len(events)} "
                  f"(>50% cap) from {path}; untouched")
            return 0
        data["events"] = kept
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=1, ensure_ascii=False) + suffix)
        print(f"prune: {path} {len(events)} -> {len(kept)} "
              f"(removed {len(removed)} past {today})")
        return 0
    except Exception as e:  # fail-soft: publish proceeds, file untouched
        print(f"prune: error {e!r}; {path} untouched")
        return 0


if __name__ == "__main__":
    sys.exit(main())
