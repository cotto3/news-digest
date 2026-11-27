# Digest Memory and Headline Links Implementation Plan

> **For the implementing agent:** REQUIRED SUB-SKILL: Use ottopowers-gh:subagent-driven-development to implement this plan.

**Goal:** Let each story headline link to its primary source, and give the weekly agents a coverage ledger so they stop repeating topics week after week.

**Architecture:** `render.py` wraps a headline in an `<a>` when the story has an optional `url`. A new stdlib-only `ledger.py` records each sent digest's headlines and URLs in `covered.json` and prints recent entries for a digest. The ledger file lives on an orphan `digest-ledger` branch, which the remote agent mounts with `git worktree`. Trigger-prompt changes are config and are handled outside this plan.

**Tech Stack:** Python 3 stdlib, `unittest`.

---

### Task 1: Linked headlines

**Status:** complete

**Files:**
- Modify: `render.py` (`render_stories`)
- Test: `tests/test_render.py`

**Step 1: Write the failing tests**

```python
class TestHeadlineLink(unittest.TestCase):
    def test_url_wraps_headline_in_link(self):
        html = render_stories([{"section": "S", "headline": "H", "url": "https://x.test/a?b=1&c=2", "bullets": []}])
        self.assertIn('href="https://x.test/a?b=1&amp;c=2"', html)
        self.assertIn(">H</a>", html)

    def test_no_url_keeps_plain_headline(self):
        html = render_stories([{"section": "S", "headline": "H", "bullets": []}])
        self.assertNotIn("<a ", html)

    def test_non_http_url_is_ignored(self):
        html = render_stories([{"section": "S", "headline": "H", "url": "javascript:alert(1)", "bullets": []}])
        self.assertNotIn("<a ", html)
```

**Step 2:** `python3 -m unittest tests.test_render -v` — expect FAIL on the link tests.

**Step 3: Implement** — in `render_stories`, when `story.get("url")` is a string starting with `http://` or `https://`, render the headline as `<a href="{html.escape(url, quote=True)}" style="color:{INK};text-decoration:none">{headline}</a>`.

**Step 4:** Re-run; expect PASS.

**Step 5:** Commit `feat: link story headlines to their primary source`.

### Task 2: Coverage ledger

**Status:** complete

**Files:**
- Create: `ledger.py`
- Test: `tests/test_ledger.py`

**Behaviour**
- `load(path) -> list[dict]`: a missing or empty file gives `[]`.
- `add(path, digest, data, sent_on) -> None`: appends `{"digest", "week", "sent", "stories": [{"headline", "url"}]}` built from the digest JSON (`week` = `data["date_range"]`). Re-adding the same `digest` and `week` replaces the old entry so a retried run never duplicates. It writes pretty JSON with a trailing newline.
- `recent(entries, digest, limit) -> list[dict]`: the last `limit` entries for that digest, oldest first.
- CLI:
  - `python3 ledger.py add --ledger PATH --digest NAME --data FILE` prints `ledger: recorded N stories for NAME (WEEK)`.
  - `python3 ledger.py recent --ledger PATH --digest NAME [--limit 12]` prints one line per story: `WEEK | HEADLINE | URL`. It prints `ledger: no prior issues for NAME` when there are none.

**Step 1: Write failing tests** covering: missing file, add and load round trip, replace on same week, recent filters by digest and limit, CLI `recent` output format, CLI empty message, CLI `add` message.

**Step 2:** `python3 -m unittest tests.test_ledger -v` — expect ImportError.

**Step 3:** Implement `ledger.py`.

**Step 4:** Run the full suite with `python3 -m unittest discover -s tests -v`; expect PASS.

**Step 5:** Commit `feat: add coverage ledger for weekly digests`.
