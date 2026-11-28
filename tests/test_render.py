"""Tests for render.py — focused on the sources-rendering change."""

import json
import os
import sys
import unittest
from html.parser import HTMLParser

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import render  # noqa: E402


class RenderSourcesConsultedTests(unittest.TestCase):
    def test_list_of_dicts_renders_as_linked_dot_separated_html(self):
        sources = [
            {"name": "BBC", "url": "https://www.bbc.com/news"},
            {"name": "DW", "url": "https://www.dw.com/en/top-stories/s-9097"},
        ]
        html = render.render_sources_consulted(sources)

        self.assertIn('href="https://www.bbc.com/news"', html)
        self.assertIn(">BBC</a>", html)
        self.assertIn('href="https://www.dw.com/en/top-stories/s-9097"', html)
        self.assertIn(">DW</a>", html)
        self.assertIn("&middot;", html)

    def test_empty_list_returns_empty_string(self):
        self.assertEqual(render.render_sources_consulted([]), "")

    def test_legacy_string_passes_through_unchanged(self):
        legacy = "Wikipedia Current Events, BBC, DW, Al Jazeera"
        self.assertEqual(render.render_sources_consulted(legacy), legacy)

    def test_stringified_json_list_is_parsed_and_rendered_as_links(self):
        # Regression: the research agent sometimes serializes sources_consulted
        # as a JSON string instead of a list. It used to leak literal brackets
        # into the email footer; now it should parse and render like a list.
        stringified = json.dumps([
            {"name": "BBC", "url": "https://www.bbc.com/news"},
            {"name": "CNN", "url": "https://www.cnn.com/world"},
        ])
        html = render.render_sources_consulted(stringified)

        self.assertIn('href="https://www.bbc.com/news"', html)
        self.assertIn(">BBC</a>", html)
        self.assertIn('href="https://www.cnn.com/world"', html)
        self.assertNotIn("[", html)
        self.assertNotIn("{", html)

    def test_list_of_plain_strings_renders_as_spans_without_crashing(self):
        html = render.render_sources_consulted(["BBC", "CNN", "DW"])
        self.assertIn(">BBC</span>", html)
        self.assertIn(">CNN</span>", html)
        self.assertIn("&middot;", html)
        self.assertNotIn("<a ", html)

    def test_malformed_items_fall_back_to_plain_text(self):
        sources = [
            {"name": "BBC", "url": "https://www.bbc.com/news"},
            {"missing": "url_key"},
            "CNN",
        ]
        html = render.render_sources_consulted(sources)
        self.assertIn(">BBC</a>", html)
        self.assertIn(">CNN</span>", html)
        self.assertNotIn("missing", html)


class RenderStoriesSourcesRemovedTests(unittest.TestCase):
    def test_per_story_source_links_not_rendered(self):
        stories = [
            {
                "section": "Middle East & Africa",
                "headline": "Test Story",
                "bullets": ["bullet one", "bullet two"],
                "sources": [
                    {"name": "BBC", "url": "https://www.bbc.com/news"},
                    {"name": "DW", "url": "https://www.dw.com/"},
                ],
            }
        ]
        html = render.render_stories(stories)

        self.assertNotIn('href="https://www.bbc.com/news"', html)
        self.assertNotIn(">BBC</a>", html)
        self.assertNotIn("<a ", html)

    def test_framing_watch_still_rendered(self):
        stories = [
            {
                "section": "Test",
                "headline": "Test",
                "bullets": ["bullet"],
                "framing_watch": "RT emphasizes X; BBC focuses on Y",
            }
        ]
        html = render.render_stories(stories)
        self.assertIn("Framing Watch", html)
        self.assertIn("RT emphasizes X", html)


class RenderEndToEndTests(unittest.TestCase):
    def test_sources_consulted_list_appears_linked_in_footer(self):
        data = {
            "title": "Test Digest",
            "date_range": "Jan 1 2026",
            "summary": ["point one"],
            "stories": [
                {
                    "section": "Foo",
                    "headline": "Bar",
                    "bullets": ["baz"],
                }
            ],
            "sources_consulted": [
                {"name": "BBC", "url": "https://www.bbc.com/news"},
                {"name": "RT", "url": "https://www.rt.com/"},
            ],
        }
        html = render.render("global-weekly", data)

        self.assertIn("Sources consulted", html)
        self.assertIn('href="https://www.bbc.com/news"', html)
        self.assertIn('href="https://www.rt.com/"', html)


class RenderDailyBriefTests(unittest.TestCase):
    def _load_example(self):
        path = os.path.join(
            os.path.dirname(__file__), "..", "examples", "daily-brief.json"
        )
        with open(path) as f:
            return json.load(f)

    def test_example_fixture_renders_all_sections(self):
        data = self._load_example()
        html = render.render("daily-brief", data)

        self.assertIn("Daily Brief", html)
        self.assertIn("Team standup", html)
        self.assertIn("Renew passport", html)
        self.assertIn("Park Slope, Brooklyn", html)
        self.assertIn("morning-routine (active)", html)
        self.assertIn("Lattice wiki (read-only)", html)

    def test_plain_string_sources_render_without_links(self):
        data = self._load_example()
        html = render.render("daily-brief", data)

        self.assertIn(">Apple Calendar</span>", html)
        self.assertNotIn("<a ", html)


class RenderAccentTests(unittest.TestCase):
    DATA = {"title": "T", "date_range": "D", "summary": ["s"],
            "stories": [{"section": "S", "headline": "H", "bullets": ["b"]}],
            "sources_consulted": []}

    def test_each_known_template_uses_its_accent(self):
        for name, accent in render.ACCENTS.items():
            with self.subTest(name=name):
                self.assertIn(accent, render.render(name, self.DATA))

    def test_all_trigger_templates_have_accents(self):
        for name in ("iran-daily", "global-weekly", "nyc-weekly",
                     "agentic-weekly", "indie-saas-weekly", "daily-brief"):
            self.assertIn(name, render.ACCENTS)

    def test_unknown_template_falls_back_to_default_accent(self):
        html = render.render("no-such-digest", self.DATA)
        self.assertIn(render.DEFAULT_ACCENT, html)
        self.assertNotIn("$accent", html)


class RenderEditorialStyleTests(unittest.TestCase):
    def test_email_is_light_only_and_table_based(self):
        html = render.render("global-weekly", RenderAccentTests.DATA)
        self.assertIn('name="color-scheme" content="light only"', html)
        self.assertIn('role="presentation"', html)
        self.assertIn("Morningtide", html)

    def test_framing_watch_uses_accent_rule_not_yellow_box(self):
        stories = [{"section": "S", "headline": "H", "bullets": ["b"],
                    "framing_watch": "RT emphasizes X"}]
        html = render.render_stories(stories, accent="#123456")
        self.assertNotIn("#fef9e7", html)
        self.assertIn("border-left:2px solid #123456", html)
        self.assertIn("RT emphasizes X", html)

    def test_stories_are_not_boxed_cards(self):
        html = render.render_stories([{"section": "S", "headline": "H", "bullets": ["b"]}])
        self.assertNotIn("border-radius", html)
        self.assertIn("Georgia", html)

    def test_extra_sections_are_table_rows_with_accent(self):
        html = render.render_extra_sections({"what_to_watch": ["x"]}, accent="#123456")
        self.assertTrue(html.startswith("<tr>"))
        self.assertIn("border-top:3px solid #123456", html)


class SendEmailTests(unittest.TestCase):
    def _run(self, env, returncode=0):
        from unittest import mock
        done = mock.Mock(returncode=returncode, stdout='{"id":"x"}', stderr="boom")
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(render.subprocess, "run", return_value=done) as run, \
                mock.patch("sys.stdout"), mock.patch("sys.stderr"):
            render.send_email("<p>hi</p>", "Subj")
        return json.loads(run.call_args.args[0][-1])

    def test_missing_api_key_exits(self):
        with self.assertRaises(SystemExit):
            self._run({})

    def test_comma_separated_recipients_are_split_and_trimmed(self):
        payload = self._run({"RESEND_API_KEY": "k", "DIGEST_TO_EMAIL": "a@x.com, b@y.com"})
        self.assertEqual(payload["to"], ["a@x.com", "b@y.com"])
        self.assertEqual(payload["from"], "digest@morningtide.news")
        self.assertEqual(payload["subject"], "Subj")

    def test_curl_failure_exits(self):
        with self.assertRaises(SystemExit):
            self._run({"RESEND_API_KEY": "k"}, returncode=7)


class MainCliTests(unittest.TestCase):
    """The remote triggers call `render.py --template <name> --data <file> --send`."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.data = os.path.join(self.tmp.name, "d.json")
        with open(self.data, "w") as f:
            json.dump({**RenderAccentTests.DATA, "subject": "S"}, f)

    def tearDown(self):
        self.tmp.cleanup()

    def _main(self, *argv):
        from unittest import mock
        with mock.patch.object(sys, "argv", ["render.py", *argv]), \
                mock.patch.object(render, "send_email") as send, \
                mock.patch("builtins.print") as out:
            render.main()
        return send, out

    def test_output_writes_file_and_does_not_send(self):
        path = os.path.join(self.tmp.name, "out.html")
        send, _ = self._main("--template", "iran-daily", "--data", self.data, "--output", path)
        with open(path) as f:
            self.assertIn(render.ACCENTS["iran-daily"], f.read())
        send.assert_not_called()

    def test_send_uses_subject_from_data(self):
        send, _ = self._main("--template", "nyc-weekly", "--data", self.data, "--send")
        self.assertEqual(send.call_args.args[1], "S")

    def test_no_flags_prints_html(self):
        _, out = self._main("--template", "global-weekly", "--data", self.data)
        self.assertIn("Morningtide", out.call_args.args[0])



class HeadlineLinkTests(unittest.TestCase):
    def _story(self, **kw):
        return {"section": "S", "headline": "H", "bullets": [], **kw}

    def test_url_wraps_headline_in_escaped_link(self):
        html = render.render_stories([self._story(url="https://x.test/a?b=1&c=2")])
        self.assertIn('href="https://x.test/a?b=1&amp;c=2"', html)
        self.assertIn(">H</a>", html)

    def test_no_url_keeps_plain_headline(self):
        html = render.render_stories([self._story()])
        self.assertNotIn("<a ", html)

    def test_url_with_lone_surrogate_is_ignored(self):
        html = render.render_stories([self._story(url="https://x.test/\ud800")])
        self.assertNotIn("<a ", html)

    def test_url_without_host_is_ignored(self):
        html = render.render_stories([self._story(url="https://")])
        self.assertNotIn("<a ", html)

    def test_malformed_url_is_ignored_not_raised(self):
        html = render.render_stories([self._story(url="https://[bad")])
        self.assertNotIn("<a ", html)

    def test_non_http_url_is_ignored(self):
        html = render.render_stories([self._story(url="javascript:alert(1)")])
        self.assertNotIn("<a ", html)



ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GOLDEN_DIR = os.path.join(ROOT, "tests", "fixtures", "news_golden")


class NewsGoldenTests(unittest.TestCase):
    """News digests must match their approved HTML."""

    def test_news_digests_match_golden_renders(self):
        names = sorted(f for f in os.listdir(GOLDEN_DIR) if f.endswith(".html"))
        self.assertTrue(names)
        for name in names:
            source, template = name[:-5].split("--")
            data_dir = "tests/fixtures" if source == "news_sample" else "examples"
            with self.subTest(name=name):
                with open(os.path.join(ROOT, data_dir, f"{source}.json")) as f:
                    data = json.load(f)
                with open(os.path.join(GOLDEN_DIR, name)) as f:
                    expected = f.read()
                self.assertEqual(render.render(template, data), expected)


class ProfileTests(unittest.TestCase):
    def test_tech_weeklies_use_dev_profile(self):
        for name in ("agentic-weekly", "indie-saas-weekly"):
            self.assertEqual(render.profile_for(name)["name"], "dev")

    def test_other_digests_use_news_profile(self):
        for name in ("iran-daily", "daily-brief", "nope"):
            self.assertEqual(render.profile_for(name)["name"], "news")

    def test_dev_render_uses_sans_and_tldr(self):
        with open(os.path.join(ROOT, "examples", "agentic-weekly.json")) as f:
            html = render.render("agentic-weekly", json.load(f))
        self.assertIn("TL;DR", html)
        self.assertIn("#ffffff", html)
        self.assertNotIn("Georgia", html)
        self.assertIn("Mar 23, 2026", html)


class WeeklyDesignTests(unittest.TestCase):
    DATA = {
        "title": "News & <Views>",
        "date_range": "Week of 2026-11-22",
        "summary": ["The brief"],
        "stories": [
            {"section": "East & West", "headline": "First <story>",
             "url": "https://example.com/article?a=1&b=2", "bullets": ["The details"],
             "framing_watch": "Why it matters"},
            {"section": "East & West", "headline": "Second story", "bullets": ["Follow-up"]},
            {"section": "The region", "headline": "Third story",
             "url": "https://example.com/region", "bullets": ["Regional update"]},
        ],
        "this_week": ["This week's events"],
        "what_to_watch": ["What's next"],
        "sources_consulted": [{"name": "A source", "url": "https://example.com/sources"}],
    }

    def test_global_weekly_has_a_centered_navy_serif_masthead_and_thin_rules(self):
        html = render.render("global-weekly", self.DATA)
        self.assertIn("text-align:center;background-color:#142842", html)
        self.assertIn(f"font-family:{render.SERIF};font-size:40px", html)
        self.assertIn("border-bottom:1px solid #c5d3e2", html)

    def test_nyc_weekly_has_a_left_aligned_sans_masthead_and_green_section_bars(self):
        html = render.render("nyc-weekly", self.DATA)
        self.assertIn("text-align:left;background-color:#fff9ec", html)
        self.assertIn(f"font-family:{render.DEV_SANS};font-size:38px", html)
        self.assertIn("background-color:#2f5d3a", html)

    def test_weekly_headline_links_are_underlined(self):
        for name in ("global-weekly", "nyc-weekly"):
            with self.subTest(name=name):
                html = render.render(name, self.DATA)
                self.assertRegex(
                    html,
                    r'<h2[^>]*><a href="https://example.com/article\?a=1&amp;b=2" '
                    r'style="[^"]*text-decoration:underline[^"]*">First &lt;story&gt;</a>',
                )

    def test_weekly_designs_preserve_the_text_and_link_order(self):
        class EmailContent(HTMLParser):
            def __init__(self, html):
                super().__init__()
                self.text = []
                self.links = []
                self.feed(html)

            def handle_data(self, data):
                if data.strip():
                    self.text.append(data.strip())

            def handle_starttag(self, tag, attrs):
                if tag == "a":
                    self.links.append(dict(attrs)["href"])

        original = EmailContent(render.render("unknown-digest", self.DATA))
        for name in ("global-weekly", "nyc-weekly"):
            with self.subTest(name=name):
                styled = EmailContent(render.render(name, self.DATA))
                self.assertEqual(styled.text, original.text)
                self.assertEqual(styled.links, original.links)


class DevTransformTests(unittest.TestCase):
    DEV = None

    @classmethod
    def setUpClass(cls):
        cls.DEV = render.PROFILES["dev"]

    def _stories(self, stories):
        return render.render_stories(stories, accent="#5b3a7a", profile=self.DEV)

    def test_code_chips_escape_content(self):
        out = render._code_chips("use `a<b>` now")
        self.assertIn("<code", out)
        self.assertIn("a&lt;b&gt;", out)
        self.assertEqual(render._code_chips("no ticks"), "no ticks")

    def test_unpaired_backtick_left_alone(self):
        self.assertEqual(render._code_chips("it`s"), "it`s")

    def test_format_dates(self):
        self.assertEqual(render._format_dates("Week of 2026-03-23"), "Week of Mar 23, 2026")
        self.assertEqual(render._format_dates("2026-13-40"), "2026-13-40")

    def test_try_this_becomes_callout_after_list(self):
        html = self._stories([{"section": "S", "headline": "H",
                               "bullets": ["x", "Try this: do y"]}])
        self.assertIn("do y", html)
        self.assertNotIn("<li", html.split("</ul>", 1)[1])
        self.assertGreater(html.index("do y"), html.index("</ul>"))
        self.assertIn("Try this", html.split("</ul>", 1)[1])
        self.assertNotIn("Try this: do y", html)

    def test_try_this_variants_match(self):
        for b in ("**Try this:** do y", "try THIS: do y", "Try this — do y"):
            with self.subTest(b=b):
                html = self._stories([{"section": "S", "headline": "H", "bullets": ["x", b]}])
                self.assertGreater(html.index("do y"), html.index("</ul>"))

    def test_try_this_text_is_kept_verbatim(self):
        # Review finding: commands and globs must reach readers exactly as written.
        for bullet, tip in [("Try this: npm test", "npm test"),
                            ("Try this: *.md first", "*.md first"),
                            ("Try this: **/*.md", "**/*.md"),
                            ("**Try this:** run it", "run it"),
                            ("**Try this**: run it", "run it")]:
            with self.subTest(bullet=bullet):
                self.assertEqual(render._split_try_this([bullet]), ([], [tip]))

    def test_try_this_needs_a_separator(self):
        self.assertEqual(render._split_try_this(["Try this out"]), (["Try this out"], []))

    def test_no_try_this_no_callout(self):
        html = self._stories([{"section": "S", "headline": "H", "bullets": ["x"]}])
        self.assertNotIn("Try this", html)

    def test_all_try_this_story_has_no_empty_list(self):
        html = self._stories([{"section": "S", "headline": "H", "bullets": ["Try this: z"]}])
        self.assertNotIn("<ul", html)
        self.assertIn("z", html)

    def test_sections_numbered_in_order(self):
        html = self._stories([
            {"section": "A", "headline": "1", "bullets": []},
            {"section": "A", "headline": "2", "bullets": []},
            {"section": "B", "headline": "3", "bullets": []},
        ])
        self.assertIn(">01</span>", html)
        self.assertIn(">02</span>", html)
        self.assertNotIn(">03</span>", html)

    def test_linked_headline_has_arrow(self):
        html = self._stories([{"section": "S", "headline": "H", "url": "https://x.test/a",
                               "bullets": []}])
        self.assertIn("&rarr;", html)

    def test_news_keeps_try_this_as_bullet(self):
        html = render.render_stories([{"section": "S", "headline": "H",
                                       "bullets": ["Try this: do y"]}])
        self.assertIn(">Try this: do y</li>", html)



class EscapingTests(unittest.TestCase):
    """Model-written text comes from web content; it must never render as raw HTML."""

    EVIL = '<a href="https://evil.test">x</a>'

    def _data(self):
        e = self.EVIL
        return {
            "title": e, "date_range": e, "summary": [e],
            "stories": [{"section": e, "headline": e, "bullets": [e, "Try this: " + e],
                         "framing_watch": e}],
            "this_week": [e], "what_to_watch": [e],
            "sources_consulted": [{"name": e, "url": "https://ok.test/a"}],
        }

    def test_no_raw_injected_markup_in_either_profile(self):
        for template in ("global-weekly", "agentic-weekly", "nyc-weekly"):
            with self.subTest(template=template):
                html = render.render(template, self._data())
                self.assertNotIn("evil.test\">", html)
                self.assertNotIn('<a href="https://evil.test"', html)
                self.assertIn("&lt;a href=", html)

    def test_source_url_must_be_linkable(self):
        for url in ("javascript:alert(1)", "https://", "not a url"):
            with self.subTest(url=url):
                html = render.render_sources_consulted([{"name": "N", "url": url}])
                self.assertNotIn("<a ", html)
                self.assertIn(">N</span>", html)

    def test_uppercase_scheme_still_links(self):
        html = render.render_sources_consulted([{"name": "N", "url": "HTTPS://x.test/a"}])
        self.assertIn('href="HTTPS://x.test/a"', html)

    def test_source_url_quote_is_escaped(self):
        html = render.render_sources_consulted(
            [{"name": "N", "url": 'https://x.test/"onmouseover="y'}])
        self.assertNotIn('"onmouseover', html)
        self.assertIn("&quot;onmouseover", html)

    def test_legacy_string_sources_are_escaped(self):
        self.assertEqual(render.render_sources_consulted("A <b> B"), "A &lt;b&gt; B")

    def test_code_chip_escaped_once(self):
        out = render._code_chips("x & `<y>` z")
        self.assertIn("x &amp; <code", out)
        self.assertIn(">&lt;y&gt;</code>", out)
        self.assertNotIn("&amp;lt;", out)

    def test_ampersand_in_news_bullet_escaped(self):
        html = render.render_stories([{"section": "S", "headline": "A & B", "bullets": ["c & d"]}])
        self.assertIn("A &amp; B", html)
        self.assertIn("c &amp; d", html)


if __name__ == "__main__":
    unittest.main()
