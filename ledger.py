#!/usr/bin/env python3
"""Coverage ledger: remembers what each weekly digest already covered.

The remote agent runs `recent` before researching, so it can skip repeats,
and runs `add` after a successful send. The ledger file lives on the orphan
`digest-ledger` branch (see CLAUDE.md), not on main.
"""

import argparse
import json
import os
import sys
from datetime import date


def load(path: str) -> list[dict]:
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return []
    with open(path) as f:
        return json.load(f)


def add(path: str, digest: str, data: dict, sent_on: str) -> dict:
    # A blank week would make unrelated issues share one key and overwrite
    # each other, so fall back to the send date.
    week = str(data.get("date_range") or "").strip() or f"sent {sent_on}"
    entry = {
        "digest": digest,
        "week": week,
        "sent": sent_on,
        "stories": [{"headline": s.get("headline", ""), "url": s.get("url") or ""}
                    for s in data.get("stories", []) if isinstance(s, dict)],
    }
    entries = [e for e in load(path) if not (e.get("digest") == digest and e.get("week") == week)]
    entries.append(entry)
    with open(path, "w") as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return entry


def recent(entries: list[dict], digest: str, limit: int) -> list[dict]:
    if limit < 0:
        raise ValueError("limit must be >= 0")
    if limit == 0:
        return []
    return [e for e in entries if e.get("digest") == digest][-limit:]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Digest coverage ledger")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("add", "recent"):
        p = sub.add_parser(name)
        p.add_argument("--ledger", required=True)
        p.add_argument("--digest", required=True)
        if name == "add":
            p.add_argument("--data", required=True)
        else:
            p.add_argument("--limit", type=int, default=12)
    args = parser.parse_args(argv)

    if args.cmd == "add":
        with open(args.data) as f:
            data = json.load(f)
        entry = add(args.ledger, args.digest, data, date.today().isoformat())
        print(f"ledger: recorded {len(entry['stories'])} stories for {args.digest} ({entry['week']})")
        return

    entries = recent(load(args.ledger), args.digest, args.limit)
    if not entries:
        print(f"ledger: no prior issues for {args.digest}")
        return
    for e in entries:
        for s in e["stories"]:
            print(f"{e['week']} | {s['headline']} | {s['url']}")


if __name__ == "__main__":  # pragma: no cover
    main(sys.argv[1:])
