"""Tests for ledger.py — the cross-issue coverage memory."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import ledger  # noqa: E402


def digest(week, *stories):
    return {"date_range": week,
            "stories": [{"headline": h, "url": u} if u else {"headline": h} for h, u in stories]}


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "covered.json")

    def tearDown(self):
        self.dir.cleanup()

    def test_missing_file_loads_empty(self):
        self.assertEqual(ledger.load(self.path), [])

    def test_empty_file_loads_empty(self):
        open(self.path, "w").close()
        self.assertEqual(ledger.load(self.path), [])

    def test_add_round_trip(self):
        ledger.add(self.path, "agentic-weekly", digest("Week of A", ("H1", "https://a"), ("H2", None)), "2026-11-29")
        self.assertEqual(ledger.load(self.path), [{
            "digest": "agentic-weekly", "week": "Week of A", "sent": "2026-11-29",
            "stories": [{"headline": "H1", "url": "https://a"}, {"headline": "H2", "url": ""}],
        }])
        self.assertTrue(open(self.path).read().endswith("\n"))

    def test_same_digest_and_week_replaces(self):
        ledger.add(self.path, "agentic-weekly", digest("Week of A", ("old", None)), "d1")
        ledger.add(self.path, "indie-saas-weekly", digest("Week of A", ("other", None)), "d1")
        ledger.add(self.path, "agentic-weekly", digest("Week of A", ("new", None)), "d2")
        entries = ledger.load(self.path)
        self.assertEqual(len(entries), 2)
        agentic = [e for e in entries if e["digest"] == "agentic-weekly"]
        self.assertEqual(agentic[0]["stories"][0]["headline"], "new")

    def test_recent_filters_by_digest_and_limit(self):
        for w in ("W1", "W2", "W3"):
            ledger.add(self.path, "agentic-weekly", digest(w, ("a" + w, None)), w)
            ledger.add(self.path, "indie-saas-weekly", digest(w, ("i" + w, None)), w)
        got = ledger.recent(ledger.load(self.path), "agentic-weekly", 2)
        self.assertEqual([e["week"] for e in got], ["W2", "W3"])

    def test_missing_week_falls_back_to_sent_date_and_never_collides(self):
        ledger.add(self.path, "agentic-weekly", {"stories": [{"headline": "a"}]}, "2026-11-01")
        ledger.add(self.path, "agentic-weekly", {"date_range": "  ", "stories": [{"headline": "b"}]}, "2026-11-08")
        weeks = [e["week"] for e in ledger.load(self.path)]
        self.assertEqual(weeks, ["sent 2026-11-01", "sent 2026-11-08"])

    def test_recent_with_zero_limit_is_empty(self):
        ledger.add(self.path, "agentic-weekly", digest("W1", ("a", None)), "d")
        self.assertEqual(ledger.recent(ledger.load(self.path), "agentic-weekly", 0), [])

    def test_recent_rejects_negative_limit(self):
        with self.assertRaises(ValueError):
            ledger.recent([], "agentic-weekly", -1)

    def test_headline_and_url_are_sanitized(self):
        data = {"date_range": "W\nX", "stories": [
            {"headline": "Real\nW | fake | https://evil\tx" + "y" * 300, "url": "javascript:1"},
            {"headline": "ok", "url": 5},
        ]}
        entry = ledger.add(self.path, "agentic-weekly", data, "d")
        self.assertEqual(entry["week"], "W X")
        h = entry["stories"][0]["headline"]
        self.assertNotIn("\n", h)
        self.assertNotIn("|", h)
        self.assertLessEqual(len(h), 200)
        self.assertEqual(entry["stories"][0]["url"], "")
        self.assertEqual(entry["stories"][1]["url"], "")

    def test_failed_write_keeps_previous_ledger(self):
        ledger.add(self.path, "agentic-weekly", digest("W1", ("a", None)), "d")
        before = open(self.path).read()
        with self.assertRaises(TypeError):
            ledger.add(self.path, "agentic-weekly", {"date_range": "W2", "stories": [{"headline": "b", "url": "https://x"}], }, object())
        self.assertEqual(open(self.path).read(), before)

    def test_long_url_kept_whole_and_delimiters_encoded(self):
        url = "https://x.test/a?" + "q=1&" * 100 + "z=a|b c"
        entry = ledger.add(self.path, "agentic-weekly", {"date_range": "W", "stories": [{"headline": "h", "url": url}]}, "d")
        got = entry["stories"][0]["url"]
        self.assertTrue(got.startswith("https://x.test/a?q=1&"))
        self.assertTrue(got.endswith("z=a%7Cb%20c"))

    def test_unicode_line_separators_encoded_and_oversized_url_dropped(self):
        e = ledger.add(self.path, "agentic-weekly", {"date_range": "W", "stories": [
            {"headline": "h", "url": "https://x.test/a\u2028b"},
            {"headline": "h2", "url": "https://x.test/" + "a" * 3000},
        ]}, "d")
        self.assertEqual(e["stories"][0]["url"], "https://x.test/a%E2%80%A8b")
        self.assertEqual(e["stories"][1]["url"], "")

    def test_lone_surrogate_does_not_block_recording(self):
        data = json.loads('{"date_range": "W", "stories": [{"headline": "bad \\ud800 h"}]}')
        entry = ledger.add(self.path, "agentic-weekly", data, "d")
        entry["stories"][0]["headline"].encode("utf-8")  # must not raise
        self.assertEqual(len(ledger.load(self.path)), 1)

    def test_invisible_unicode_in_url_is_encoded(self):
        e = ledger.add(self.path, "agentic-weekly", {"date_range": "W", "stories": [
            {"headline": "h", "url": "https://x.test/a\u200bb\u202ec\x85"}]}, "d")
        self.assertEqual(e["stories"][0]["url"], "https://x.test/a%E2%80%8Bb%E2%80%AEc%C2%85")


class LedgerCliTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "covered.json")
        self.data = os.path.join(self.dir.name, "stories.json")
        with open(self.data, "w") as f:
            json.dump(digest("Week of A", ("H1", "https://a"), ("H2", None)), f)

    def tearDown(self):
        self.dir.cleanup()

    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ledger.main(list(argv))
        return buf.getvalue()

    def test_recent_with_no_entries(self):
        out = self.run_cli("recent", "--ledger", self.path, "--digest", "agentic-weekly")
        self.assertEqual(out, "ledger: no prior issues for agentic-weekly\n")

    def test_add_then_recent(self):
        out = self.run_cli("add", "--ledger", self.path, "--digest", "agentic-weekly", "--data", self.data)
        self.assertEqual(out, "ledger: recorded 2 stories for agentic-weekly (Week of A)\n")
        out = self.run_cli("recent", "--ledger", self.path, "--digest", "agentic-weekly")
        self.assertEqual(out, "Week of A | H1 | https://a\nWeek of A | H2 | \n")


if __name__ == "__main__":
    unittest.main()
