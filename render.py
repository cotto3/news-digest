#!/usr/bin/env python3
"""Render a news digest from JSON data + HTML template, then send via Resend."""

import argparse
import html as htmllib
import json
import os
import re
import subprocess
import sys
from datetime import date
from string import Template
from urllib.parse import urlsplit

INK, BODY, MUTED, RULE = "#1c1a17", "#33302b", "#7a7368", "#ddd5c7"
SERIF = "Georgia,'Times New Roman',serif"
SANS = "-apple-system,'Helvetica Neue',Arial,sans-serif"
DEV_SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"
MONO = "ui-monospace,'SF Mono',Menlo,Consolas,monospace"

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

# Style profiles. "news" is the original newspaper look for the daily digests.
# The two news weeklies share its markup and have their own typography and color.
PROFILES = {
    "news": {
        "name": "news", "page_bg": "#efe9df", "card_bg": "#fbf8f3", "ink": INK,
        "body": BODY, "muted": MUTED, "rule": RULE, "footer_rule": INK, "box_bg": "#f3ede3",
        "head_font": SERIF, "body_font": SERIF, "label_font": SANS,
        "brief_label": "In Brief", "body_size": 16, "summary_size": 17,
    },
    "dev": {
        "name": "dev", "page_bg": "#f4f4f5", "card_bg": "#ffffff", "ink": "#18181b",
        "body": "#3f3f46", "muted": "#71717a", "rule": "#e4e4e7", "footer_rule": "#e4e4e7",
        "box_bg": "#fafafa", "head_font": DEV_SANS, "body_font": DEV_SANS,
        "label_font": DEV_SANS, "brief_label": "TL;DR", "body_size": 15, "summary_size": 15.5,
    },
}
NEWS = PROFILES["news"]
DEV = PROFILES["dev"]
PROFILES.update({
    "global": {
        **NEWS,
        "name": "global", "page_bg": "#e4ebf2", "card_bg": "#f8fafc", "ink": "#172840",
        "body": "#2c4058", "muted": "#4c617b", "rule": "#c5d3e2", "footer_rule": "#c5d3e2",
        "box_bg": "#edf3fa", "summary_size": 18, "body_size": 17, "side_padding": 38,
        "masthead_bg": "#142842", "masthead_align": "center", "masthead_padding": "36px 32px 40px",
        "masthead_ink": "#ffffff", "masthead_label": "#afcbea", "masthead_date": "#d6e5f5",
        "masthead_size": 40, "masthead_weight": 700, "masthead_border": "border-bottom:3px solid #8caecc;",
        "section_margin": "35px 0 19px", "headline_size": 23, "headline_decoration": "underline",
    },
    "nyc": {
        **NEWS,
        "name": "nyc", "page_bg": "#eee8d8", "card_bg": "#fff9ec", "ink": "#222f24",
        "body": "#333b2e", "muted": "#535e4e", "rule": "#d5dbc9", "footer_rule": "#98ad92",
        "box_bg": "#eaf0e2", "head_font": DEV_SANS, "body_font": DEV_SANS, "label_font": DEV_SANS,
        "summary_size": 16, "body_size": 15, "side_padding": 28,
        "masthead_bg": "#fff9ec", "masthead_align": "left", "masthead_padding": "28px 28px 21px",
        "masthead_ink": "#213c2a", "masthead_label": "#2f5d3a", "masthead_date": "#535e4e",
        "masthead_size": 38, "masthead_weight": 800, "masthead_border": "border-top:5px solid #2f5d3a;",
        "section_bar": True, "section_margin": "19px 0 15px",
        "headline_size": 20, "headline_decoration": "underline",
    },
})
STYLES = {
    "agentic-weekly": "dev", "indie-saas-weekly": "dev",
    "global-weekly": "global", "nyc-weekly": "nyc",
}


def profile_for(template_name: str) -> dict:
    return PROFILES[STYLES.get(template_name, "news")]


def load_template(template_name: str) -> str:
    template_dir = os.path.join(os.path.dirname(__file__), "templates")
    path = os.path.join(template_dir, f"{template_name}.html")
    with open(path) as f:
        return f.read()


def _esc(text) -> str:
    """Escape model-written text. It comes from web content, so it is never trusted as HTML."""
    return htmllib.escape(text if isinstance(text, str) else str(text), quote=False)


def _is_dev(profile) -> bool:
    return profile["name"] == "dev"


_CODE_RE = re.compile(r"`([^`\n]+)`")


def _code_chips(text: str) -> str:
    """Escape text, then turn `backtick` spans into monospace chips (dev profile only)."""
    return _CODE_RE.sub(
        lambda m: (f'<code style="font-family:{MONO};font-size:0.88em;background:#f4f4f5;'
                   f'border:1px solid #e4e4e7;border-radius:4px;padding:1px 5px;color:#18181b">'
                   f'{m.group(1)}</code>'),
        _esc(text))


_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


def _format_dates(text: str) -> str:
    """Rewrite ISO dates as 'Mar 23, 2026'; leave invalid ones alone."""
    def fmt(m):
        try:
            d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return m.group(0)
        return f"{d:%b} {d.day}, {d.year}"
    return _DATE_RE.sub(fmt, text) if isinstance(text, str) else text


def _tint(hex_colour: str, alpha: float = 0.07) -> str:
    """Blend a #rrggbb colour onto white — email clients lack reliable rgba()."""
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    mix = lambda c: round(255 - (255 - c) * alpha)  # noqa: E731
    return f"#{mix(r):02x}{mix(g):02x}{mix(b):02x}"


# Strip only the label and a paired **bold** wrapper; the tip itself stays
# verbatim so commands and globs ("npm test", "*.md") survive.
_TRY_RE = re.compile(
    r"^\s*(?:\*\*try this\s*[:—–-]\s*\*\*|\*\*try this\*\*\s*[:—–-]"
    r"|try this\s*[:—–-])\s*",
    re.IGNORECASE)


def _split_try_this(bullets):
    """Separate 'Try this:' bullets from the rest; returns (others, tips)."""
    others, tips = [], []
    for b in bullets:
        m = _TRY_RE.match(b) if isinstance(b, str) else None
        if m:
            tips.append(b[m.end():])
        else:
            others.append(b)
    return others, tips


def _label(text, accent, margin="0 0 12px", profile=NEWS):
    return (f'<p style="margin:{margin};font-family:{profile["label_font"]};font-size:11px;font-weight:700;'
            f'letter-spacing:2px;text-transform:uppercase;color:{accent}">{text}</p>\n')


def _list(items, size=16, profile=NEWS):
    items = [_code_chips(i) if _is_dev(profile) else _esc(i) for i in items]
    html = (f'<ul style="margin:0;padding-left:20px;font-family:{profile["body_font"]};'
            f'color:{profile["body"]}">\n')
    for item in items:
        html += f'<li style="margin:0 0 8px;font-size:{size}px;line-height:1.55">{item}</li>\n'
    return html + "</ul>\n"


def _linkable(url) -> bool:
    """Only well-formed http(s) URLs that encode as UTF-8 become links."""
    if not (isinstance(url, str) and url.lower().startswith(("http://", "https://"))):
        return False
    try:
        url.encode("utf-8")
    except UnicodeEncodeError:  # lone surrogate from model-written JSON
        return False
    try:
        return bool(urlsplit(url).hostname)
    except ValueError:  # e.g. unbalanced IPv6 brackets
        return False


def render_masthead(title, date_range, accent=DEFAULT_ACCENT, profile=NEWS) -> str:
    if "masthead_bg" in profile:
        return (f'<tr><td style="padding:{profile["masthead_padding"]};text-align:{profile["masthead_align"]};'
                f'background-color:{profile["masthead_bg"]};{profile["masthead_border"]}">\n'
                f'  <p style="margin:0 0 12px;font-family:{profile["label_font"]};font-size:11px;font-weight:700;'
                f'letter-spacing:3px;text-transform:uppercase;color:{profile["masthead_label"]}">Morningtide</p>\n'
                f'  <h1 style="margin:0;font-family:{profile["head_font"]};font-size:{profile["masthead_size"]}px;'
                f'line-height:1.1;letter-spacing:-0.8px;font-weight:{profile["masthead_weight"]};'
                f'color:{profile["masthead_ink"]}">{title}</h1>\n'
                f'  <p style="margin:11px 0 0;font-family:{profile["body_font"]};font-size:14px;'
                f'line-height:1.4;color:{profile["masthead_date"]}">{date_range}</p>\n'
                f'</td></tr>\n')
    if not _is_dev(profile):
        return (f'<tr><td style="padding:36px 40px 0;text-align:center">\n'
                f'  <p style="margin:0 0 14px;font-family:{SANS};font-size:11px;font-weight:600;letter-spacing:3px;text-transform:uppercase;color:{accent}">Morningtide</p>\n'
                f'  <h1 style="margin:0;font-family:{SERIF};font-size:34px;line-height:1.15;font-weight:700;letter-spacing:-0.5px;color:{INK}">{title}</h1>\n'
                f'  <p style="margin:10px 0 0;font-family:{SERIF};font-size:15px;font-style:italic;color:{MUTED}">{date_range}</p>\n'
                f'  <div style="margin:26px 0 0;border-top:3px solid {INK};height:3px;border-bottom:1px solid {INK};font-size:0;line-height:0">&nbsp;</div>\n'
                f'</td></tr>\n')
    f = profile["label_font"]
    return (f'<tr><td style="padding:32px 40px 0">\n'
            f'  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>\n'
            f'    <td style="font-family:{f};font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;color:{accent}">Morningtide</td>\n'
            f'    <td align="right" style="font-family:{f};font-size:12px;color:{profile["muted"]}">{_format_dates(date_range)}</td>\n'
            f'  </tr></table>\n'
            f'  <h1 style="margin:14px 0 0;font-family:{profile["head_font"]};font-size:28px;line-height:1.2;font-weight:800;letter-spacing:-0.5px;color:{profile["ink"]}">{title}</h1>\n'
            f'  <div style="margin:22px 0 0;border-top:1px solid {profile["rule"]};font-size:0;line-height:0">&nbsp;</div>\n'
            f'</td></tr>\n')


def _render_story_dev(story, accent, profile, number):
    """Body of one story in the dev profile. number is set on a section's first story."""
    html = ""
    if number is not None:
        html += (f'<p style="margin:36px 0 18px;padding:0 0 10px;border-bottom:1px solid {profile["rule"]};'
                 f'font-family:{profile["label_font"]};font-size:13px;font-weight:700;letter-spacing:0.3px;'
                 f'color:{profile["ink"]}"><span style="font-family:{MONO};font-weight:600;color:{accent};'
                 f'margin-right:10px">{number:02d}</span>{_esc(story.get("section", ""))}</p>\n')
    else:
        html += '<div style="height:14px;font-size:0;line-height:0">&nbsp;</div>\n'

    headline = _code_chips(story["headline"])
    url = story.get("url")
    if _linkable(url):
        headline = (f'<a href="{htmllib.escape(url, quote=True)}" style="color:{profile["ink"]};'
                    f'text-decoration:none">{headline}&nbsp;<span style="color:{accent}">&rarr;</span></a>')
    html += (f'<h2 style="margin:0 0 10px;font-family:{profile["head_font"]};font-size:18px;line-height:1.35;'
             f'font-weight:700;color:{profile["ink"]}">{headline}</h2>\n')

    bullets, tips = _split_try_this(story.get("bullets", []))
    if bullets:
        html += _list(bullets, size=profile["body_size"], profile=profile)
    for tip in tips:
        html += (f'<div style="margin:12px 0 6px;padding:12px 16px;background:{_tint(accent)};'
                 f'border-left:3px solid {accent};border-radius:0 6px 6px 0">'
                 f'<span style="font-family:{profile["label_font"]};font-size:10px;font-weight:700;'
                 f'letter-spacing:1.5px;text-transform:uppercase;color:{accent}">Try this</span><br>'
                 f'<span style="font-family:{profile["body_font"]};font-size:14.5px;line-height:1.55;'
                 f'color:{profile["body"]}">{_code_chips(tip)}</span></div>\n')

    framing = story.get("framing_watch")
    if framing:
        html += (f'<div style="margin:14px 0 8px;padding:2px 0 2px 16px;border-left:2px solid {accent}">'
                 f'<span style="font-family:{profile["label_font"]};font-size:10px;font-weight:700;'
                 f'letter-spacing:1.5px;text-transform:uppercase;color:{accent}">Framing Watch</span><br>'
                 f'<span style="font-family:{profile["body_font"]};font-size:14px;line-height:1.55;'
                 f'color:{profile["muted"]}">{_code_chips(framing)}</span></div>\n')

    return html + '<div style="height:10px;font-size:0;line-height:0">&nbsp;</div>\n'


def render_stories(stories: list[dict], accent=DEFAULT_ACCENT, profile=NEWS) -> str:
    html = ""
    current_section = None
    section_count = 0
    for story in stories:
        section = story.get("section", "")
        new_section = section != current_section
        if new_section:
            current_section = section
            section_count += 1

        if _is_dev(profile):
            html += _render_story_dev(story, accent, profile, section_count if new_section else None)
            continue

        if new_section:
            section_style = f'padding:0 0 8px;border-bottom:1px solid {profile["rule"]};'
            section_color = accent
            if profile.get("section_bar"):
                section_style = f'padding:8px 11px;background-color:{accent};'
                section_color = "#ffffff"
            html += (f'<p style="margin:{profile.get("section_margin", "36px 0 22px")};{section_style}'
                     f'font-family:{profile["label_font"]};font-size:11px;font-weight:700;letter-spacing:2px;'
                     f'text-transform:uppercase;color:{section_color}">{_esc(section)}</p>\n')
        else:
            html += (f'<div style="margin:6px 0 24px;width:48px;border-top:1px solid {profile["rule"]};'
                     'font-size:0;line-height:0">&nbsp;</div>\n')

        headline = _esc(story["headline"])
        url = story.get("url")
        if _linkable(url):
            decoration = profile.get("headline_decoration", "none")
            headline = (f'<a href="{htmllib.escape(url, quote=True)}" '
                        f'style="color:{profile["ink"]};text-decoration:{decoration}">{headline}</a>')
        html += (f'<h2 style="margin:0 0 12px;font-family:{profile["head_font"]};'
                 f'font-size:{profile.get("headline_size", 21)}px;line-height:1.3;'
                 f'font-weight:700;color:{profile["ink"]}">{headline}</h2>\n')
        html += _list(story.get("bullets", []), size=profile["body_size"], profile=profile)

        framing = story.get("framing_watch")
        if framing:
            html += (f'<div style="margin:14px 0 8px;padding:2px 0 2px 16px;border-left:2px solid {accent}">'
                     f'<span style="font-family:{profile["label_font"]};font-size:10px;font-weight:700;letter-spacing:1.5px;'
                     f'text-transform:uppercase;color:{accent}">Framing Watch</span><br>'
                     f'<span style="font-family:{profile["body_font"]};font-size:14.5px;font-style:italic;line-height:1.55;'
                     f'color:{profile["muted"]}">{_esc(framing)}</span></div>\n')

        html += '<div style="height:12px;font-size:0;line-height:0">&nbsp;</div>\n'

    return html


def render_sources_consulted(sources, profile=NEWS) -> str:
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
            return _esc(sources)
    if not sources:
        return ""
    muted, rule = profile["muted"], profile["rule"]
    parts = []
    for s in sources:
        if isinstance(s, dict) and "name" in s and "url" in s:
            if _linkable(s["url"]):
                parts.append(f'<a href="{htmllib.escape(s["url"], quote=True)}" style="color:{muted};'
                             f'text-decoration:underline;text-decoration-color:{rule}">{_esc(s["name"])}</a>')
            else:
                parts.append(f'<span style="color:{muted}">{_esc(s["name"])}</span>')
        elif isinstance(s, str):
            parts.append(f'<span style="color:{muted}">{_esc(s)}</span>')
    return " &middot; ".join(parts)


def render_summary(summary: list[str], accent=DEFAULT_ACCENT, profile=NEWS) -> str:
    return _list(summary, size=profile["summary_size"], profile=profile)


def render_extra_sections(data: dict, accent=DEFAULT_ACCENT, profile=NEWS) -> str:
    html = ""
    for key in ("this_week", "what_to_watch"):
        section = data.get(key)
        if not section:
            continue
        title = "This Week in NYC" if key == "this_week" else "What to Watch"
        size = 15 if not _is_dev(profile) else 14.5
        html += (f'<tr><td style="padding:8px {profile.get("side_padding", 40)}px 28px">'
                 f'<div style="background:{profile["box_bg"]};'
                 f'border-top:3px solid {accent};padding:20px 24px 12px">\n'
                 + _label(title, accent, profile=profile) + _list(section, size=size, profile=profile)
                 + '</div></td></tr>\n')
    return html


def render(template_name: str, data: dict) -> str:
    accent = ACCENTS.get(template_name, DEFAULT_ACCENT)
    profile = profile_for(template_name)
    title = _esc(data.get("title", "News Digest"))
    date_range = _esc(data.get("date_range", str(date.today())))
    t = Template(load_template("base"))
    return t.safe_substitute(
        masthead=render_masthead(title, date_range, accent, profile),
        summary=render_summary(data.get("summary", []), accent, profile),
        stories=render_stories(data.get("stories", []), accent, profile),
        extra_sections=render_extra_sections(data, accent, profile),
        sources_consulted=render_sources_consulted(data.get("sources_consulted", ""), profile),
        accent=accent,
        page_bg=profile["page_bg"], card_bg=profile["card_bg"], ink=profile["ink"],
        muted=profile["muted"], footer_rule=profile["footer_rule"],
        label_font=profile["label_font"], body_font=profile["body_font"],
        brief_label=profile["brief_label"], side_padding=profile.get("side_padding", 40),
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
