#!/usr/bin/env python3
"""Render a news digest from JSON data + HTML template, then send via Resend."""

import argparse
import html as htmllib
import json
import os
import subprocess
import sys
from datetime import date
from string import Template
from urllib.parse import urlsplit

INK, BODY, MUTED, RULE = "#1c1a17", "#33302b", "#7a7368", "#ddd5c7"
SERIF = "Georgia,'Times New Roman',serif"
SANS = "-apple-system,'Helvetica Neue',Arial,sans-serif"

# Per-digest accent colour, keyed by --template name. Every digest shares
# templates/base.html; unknown names fall back to ink.
ACCENTS = {
    "iran-daily": "#8b2a1f",
    "global-weekly": "#1f3a5f",
    "nyc-weekly": "#2f5d3a",
    "agentic-weekly": "#5b3a7a",
    "indie-saas-weekly": "#a4521f",
    "daily-brief": "#8a6a1f",
}
DEFAULT_ACCENT = INK


def load_template(template_name: str) -> str:
    template_dir = os.path.join(os.path.dirname(__file__), "templates")
    path = os.path.join(template_dir, f"{template_name}.html")
    with open(path) as f:
        return f.read()


def _label(text, accent, margin="0 0 12px"):
    return (f'<p style="margin:{margin};font-family:{SANS};font-size:11px;font-weight:700;'
            f'letter-spacing:2px;text-transform:uppercase;color:{accent}">{text}</p>\n')


def _list(items, size=16):
    html = f'<ul style="margin:0;padding-left:20px;font-family:{SERIF};color:{BODY}">\n'
    for item in items:
        html += f'<li style="margin:0 0 8px;font-size:{size}px;line-height:1.55">{item}</li>\n'
    return html + "</ul>\n"


def _linkable(url) -> bool:
    """Only well-formed http(s) URLs that encode as UTF-8 become links."""
    if not (isinstance(url, str) and url.startswith(("http://", "https://"))):
        return False
    try:
        url.encode("utf-8")
    except UnicodeEncodeError:  # lone surrogate from model-written JSON
        return False
    try:
        return bool(urlsplit(url).hostname)
    except ValueError:  # e.g. unbalanced IPv6 brackets
        return False


def render_stories(stories: list[dict], accent=DEFAULT_ACCENT) -> str:
    html = ""
    current_section = None
    for story in stories:
        section = story.get("section", "")
        if section != current_section:
            current_section = section
            html += (f'<p style="margin:36px 0 22px;padding:0 0 8px;border-bottom:1px solid {RULE};'
                     f'font-family:{SANS};font-size:11px;font-weight:700;letter-spacing:2px;'
                     f'text-transform:uppercase;color:{accent}">{section}</p>\n')
        else:
            html += f'<div style="margin:6px 0 24px;width:48px;border-top:1px solid {RULE};font-size:0;line-height:0">&nbsp;</div>\n'

        headline = story["headline"]
        url = story.get("url")
        if _linkable(url):
            headline = (f'<a href="{htmllib.escape(url, quote=True)}" '
                        f'style="color:{INK};text-decoration:none">{headline}</a>')
        html += (f'<h2 style="margin:0 0 12px;font-family:{SERIF};font-size:21px;line-height:1.3;'
                 f'font-weight:700;color:{INK}">{headline}</h2>\n')
        html += _list(story.get("bullets", []))

        framing = story.get("framing_watch")
        if framing:
            html += (f'<div style="margin:14px 0 8px;padding:2px 0 2px 16px;border-left:2px solid {accent}">'
                     f'<span style="font-family:{SANS};font-size:10px;font-weight:700;letter-spacing:1.5px;'
                     f'text-transform:uppercase;color:{accent}">Framing Watch</span><br>'
                     f'<span style="font-family:{SERIF};font-size:14.5px;font-style:italic;line-height:1.55;'
                     f'color:{MUTED}">{framing}</span></div>\n')

        html += '<div style="height:12px;font-size:0;line-height:0">&nbsp;</div>\n'

    return html


def render_sources_consulted(sources) -> str:
    """Render sources_consulted as dot-separated linked HTML.

    Expected shape is a list of {"name", "url"} dicts. The research agent
    occasionally serializes the list as a JSON string instead — try to
    recover by parsing. Items that aren't {name,url} dicts fall back to a
    plain-text span so the footer never surfaces raw brackets or braces.
    """
    if isinstance(sources, str):
        try:
            sources = json.loads(sources)
        except (json.JSONDecodeError, ValueError):
            return sources
    if not sources:
        return ""
    parts = []
    for s in sources:
        if isinstance(s, dict) and "name" in s and "url" in s:
            parts.append(f'<a href="{s["url"]}" style="color:{MUTED};text-decoration:underline;'
                         f'text-decoration-color:{RULE}">{s["name"]}</a>')
        elif isinstance(s, str):
            parts.append(f'<span style="color:{MUTED}">{s}</span>')
    return " &middot; ".join(parts)


def render_summary(summary: list[str], accent=DEFAULT_ACCENT) -> str:
    return _list(summary, size=17)


def render_extra_sections(data: dict, accent=DEFAULT_ACCENT) -> str:
    html = ""
    for key in ("this_week", "what_to_watch"):
        section = data.get(key)
        if not section:
            continue
        title = "This Week in NYC" if key == "this_week" else "What to Watch"
        html += (f'<tr><td style="padding:8px 40px 28px"><div style="background:#f3ede3;'
                 f'border-top:3px solid {accent};padding:20px 24px 12px">\n'
                 + _label(title, accent) + _list(section, size=15) + '</div></td></tr>\n')
    return html


def render(template_name: str, data: dict) -> str:
    accent = ACCENTS.get(template_name, DEFAULT_ACCENT)
    template_str = load_template("base")
    t = Template(template_str)
    return t.safe_substitute(
        title=data.get("title", "News Digest"),
        date_range=data.get("date_range", str(date.today())),
        summary=render_summary(data.get("summary", []), accent),
        stories=render_stories(data.get("stories", []), accent),
        extra_sections=render_extra_sections(data, accent),
        sources_consulted=render_sources_consulted(data.get("sources_consulted", "")),
        accent=accent,
    )


def send_email(html: str, subject: str):
    api_key = os.environ.get("RESEND_API_KEY")
    if not api_key:
        print("ERROR: RESEND_API_KEY not set", file=sys.stderr)
        sys.exit(1)

    to_email = os.environ.get("DIGEST_TO_EMAIL", "cotto3@icloud.com")
    to_list = [e.strip() for e in to_email.split(",")]
    from_email = os.environ.get("DIGEST_FROM_EMAIL", "digest@morningtide.news")

    payload = json.dumps({
        "from": from_email,
        "to": to_list,
        "subject": subject,
        "html": html,
    })

    result = subprocess.run(
        [
            "curl", "-s", "-X", "POST", "https://api.resend.com/emails",
            "-H", f"Authorization: Bearer {api_key}",
            "-H", "Content-Type: application/json",
            "-d", payload,
        ],
        capture_output=True, text=True,
    )
    print(result.stdout)
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Render and send a news digest email")
    parser.add_argument("--template", required=True, help="Template name (e.g., global-weekly)")
    parser.add_argument("--data", required=True, help="Path to JSON data file")
    parser.add_argument("--send", action="store_true", help="Send the email via Resend")
    parser.add_argument("--output", help="Write rendered HTML to this file (for preview)")
    args = parser.parse_args()

    with open(args.data) as f:
        data = json.load(f)

    html = render(args.template, data)

    if args.output:
        with open(args.output, "w") as f:
            f.write(html)
        print(f"Written to {args.output}")

    if args.send:
        subject = data.get("subject", f"News Digest — {date.today()}")
        send_email(html, subject)

    if not args.output and not args.send:
        print(html)


if __name__ == "__main__":  # pragma: no cover
    main()
