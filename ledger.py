#!/usr/bin/env python3
"""Coverage ledger: remembers what each weekly digest already covered.

The remote agent runs `recent` before researching, so it can skip repeats,
and runs `add` after a successful send. The ledger file lives on the orphan
`digest-ledger` branch (see CLAUDE.md), not on main.
"""

import argparse
import json
import os
import re
import sys
import tempfile
from urllib.parse import quote
from datetime import date


def load(path: str) -> list[dict]:
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


MAX_HEADLINE = 200
MAX_URL = 2048


def _clean(text) -> str:
    """Flatten untrusted model/web text to one bounded line.

    `recent` output is fed back into the next agent's context, so a headline
    must not be able to forge extra ledger lines or fields.
    """
    text = str(text or "").encode("utf-8", "replace").decode("utf-8")  # drop lone surrogates
    text = re.sub(r"[\x00-\x1f\x7f\s]+", " ", text).replace("|", "/").strip()
    return text[:MAX_HEADLINE]


def _clean_url(url) -> str:
    if isinstance(url, str) and url.startswith(("http://", "https://")):
        if any("\ud800" <= c <= "\udfff" for c in url):
            return ""
        # Percent-encode anything that could break the one-line, pipe-delimited
        # output: everything but printable ASCII (and `|`) is encoded. Otherwise keep the URL intact
        # so it still matches the source. Oversized URLs are dropped, never cut.
        url = re.sub(r"[^\x21-\x7e]|\|",
                     lambda m: quote(m.group(), safe=""), url)
        return url if len(url) <= MAX_URL else ""
    return ""


def add(path: str, digest: str, data: dict, sent_on: str) -> dict:
    # A blank week would make unrelated issues share one key and overwrite
    # each other, so fall back to the send date.
    week = _clean(data.get("date_range")) or f"sent {sent_on}"
    entry = {
        "digest": digest,
        "week": week,
        "sent": sent_on,
        "stories": [{"headline": _clean(s.get("headline")), "url": _clean_url(s.get("url"))}
                    for s in data.get("stories", []) if isinstance(s, dict)],
    }
    entries = [e for e in load(path) if not (e.get("digest") == digest and e.get("week") == week)]
    entries.append(entry)
    # Write to a sibling temp file and swap it in, so a failed or interrupted
    # write can never leave the shared history truncated.
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(entries, f, indent=2)  # ASCII-escaped: locale- and surrogate-proof
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise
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
