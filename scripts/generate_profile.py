#!/usr/bin/env python3
"""Generate dark and light theme SVGs for Vishnu Vikas R N's GitHub profile README."""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

GITHUB_USERNAME = os.environ.get("GITHUB_USERNAME", "vishnu-vikas-5")
LEETCODE_USERNAME = os.environ.get("LEETCODE_USERNAME", "Vishnu_Vikas")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

LANG_COLORS: dict[str, str] = {
    "Python": "#3572A5",
    "JavaScript": "#F1E05A",
    "TypeScript": "#3178C6",
    "Java": "#B07219",
    "C": "#555555",
    "C++": "#F34B7D",
    "Dart": "#00B4AB",
    "Swift": "#F05138",
    "HTML": "#E34C26",
    "CSS": "#563D7C",
    "Jupyter Notebook": "#DA5B0B",
    "Shell": "#89E051",
    "Go": "#00ADD8",
    "Rust": "#DEA584",
}

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0D1117",
        "card_bg": "#0D1117",
        "border": "#30363D",
        "divider": "#21262D",
        "text": "#F0F6FC",
        "muted": "#8B949E",
        "subtle": "#6E7681",
        "accent": "#22D3EE",
        "accent_soft": "#A855F7",
        "accent_light": "#F43F5E",
        "neon_cyan": "#22D3EE",
        "neon_violet": "#A855F7",
        "neon_rose": "#F43F5E",
        "track": "#21262D",
    },
    "light": {
        "bg": "#FFFFFF",
        "card_bg": "#FFFFFF",
        "border": "#D0D7DE",
        "divider": "#E5E7EB",
        "text": "#0F172A",
        "muted": "#475569",
        "subtle": "#64748B",
        "accent": "#0891B2",
        "accent_soft": "#7C3AED",
        "accent_light": "#E11D48",
        "neon_cyan": "#0891B2",
        "neon_violet": "#7C3AED",
        "neon_rose": "#E11D48",
        "track": "#E2E8F0",
    },
}


def http_get_json(url: str, headers: dict[str, str] | None = None) -> Any:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "profile-svg-generator"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_github_stats(username: str) -> dict[str, Any]:
    gh_headers = {"User-Agent": "profile-svg-generator", "Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        gh_headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    user = http_get_json(f"https://api.github.com/users/{username}", gh_headers)
    repos = http_get_json(f"https://api.github.com/users/{username}/repos?per_page=100&type=owner", gh_headers)

    stars = sum(int(r.get("stargazers_count", 0)) for r in repos if not r.get("fork"))

    lang_bytes: dict[str, int] = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        langs_url = repo.get("languages_url")
        if not langs_url:
            continue
        try:
            repo_langs = http_get_json(langs_url, gh_headers)
            for lang, byte_count in repo_langs.items():
                lang_bytes[lang] = lang_bytes.get(lang, 0) + int(byte_count)
        except Exception:
            fallback_lang = repo.get("language")
            if fallback_lang:
                lang_bytes[fallback_lang] = lang_bytes.get(fallback_lang, 0) + max(int(repo.get("size", 1)), 1)

    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)
    top_langs = []
    for lang, b in sorted_langs[:5]:
        pct = round((b / total_bytes) * 100)
        if pct > 0:
            top_langs.append((lang, pct, LANG_COLORS.get(lang, "#8B949E")))
    if not top_langs:
        top_langs = [("Python", 100, LANG_COLORS["Python"])]

    # Fetch 12-month contributions and streak from GitHub contributions calendar
    contributions_12mo = 0
    curr_streak = 0
    longest_streak = 0
    try:
        req = urllib.request.Request(
            f"https://github.com/users/{username}/contributions",
            headers={"User-Agent": "profile-svg-generator"},
        )
        cal_html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8")
        m = re.search(r"([\d,]+)\s+contributions?\s+in the last year", cal_html)
        if m:
            contributions_12mo = int(m.group(1).replace(",", ""))
        days = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d+)"', cal_html)
        days.sort(key=lambda x: x[0])

        running = 0
        for _, lvl in days:
            if int(lvl) > 0:
                running += 1
                longest_streak = max(longest_streak, running)
            else:
                running = 0

        # Current streak: count backwards from today (allow today=0 if yesterday was active)
        if days:
            idx = len(days) - 1
            if int(days[idx][1]) == 0 and idx > 0 and int(days[idx - 1][1]) > 0:
                idx -= 1
            while idx >= 0 and int(days[idx][1]) > 0:
                curr_streak += 1
                idx -= 1
    except Exception:
        pass

    return {
        "repos": int(user.get("public_repos", 0)),
        "stars": stars,
        "followers": int(user.get("followers", 0)),
        "contributions": contributions_12mo,
        "curr_streak": curr_streak,
        "longest_streak": longest_streak,
        "languages": top_langs,
    }


def fetch_leetcode_stats(username: str) -> dict[str, int]:
    payload = json.dumps(
        {
            "query": (
                "query($u:String!){matchedUser(username:$u){"
                "submitStatsGlobal{acSubmissionNum{difficulty count}} "
                "submissionCalendar}}"
            ),
            "variables": {"u": username},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://leetcode.com/graphql",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Referer": "https://leetcode.com",
            "User-Agent": "profile-svg-generator",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))["data"]["matchedUser"]

    counts = {item["difficulty"]: int(item["count"]) for item in data["submitStatsGlobal"]["acSubmissionNum"]}
    cal = json.loads(data.get("submissionCalendar") or "{}")
    active_dates = {
        dt.datetime.fromtimestamp(int(ts), tz=dt.timezone.utc).date()
        for ts, count in cal.items()
        if int(count) > 0
    }
    today = dt.datetime.now(tz=dt.timezone.utc).date()
    check_day = today if today in active_dates else today - dt.timedelta(days=1)
    streak = 0
    while check_day in active_dates:
        streak += 1
        check_day -= dt.timedelta(days=1)

    return {
        "total": counts.get("All", 0),
        "easy": counts.get("Easy", 0),
        "medium": counts.get("Medium", 0),
        "hard": counts.get("Hard", 0),
        "streak": streak,
        "active_days": len(active_dates),
    }


def _points_to_smooth_path(pts: list[tuple[float, float]]) -> str:
    """Convert polyline points into a smooth quadratic Bezier SVG path string."""
    if len(pts) < 2:
        return ""
    parts = [f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"]
    for idx in range(1, len(pts) - 1):
        mx = (pts[idx][0] + pts[idx + 1][0]) * 0.5
        my = (pts[idx][1] + pts[idx + 1][1]) * 0.5
        parts.append(f"Q{pts[idx][0]:.1f},{pts[idx][1]:.1f} {mx:.1f},{my:.1f}")
    parts.append(f"L{pts[-1][0]:.1f},{pts[-1][1]:.1f}")
    return "".join(parts)


def _ribbon_path(upper: list[tuple[float, float]], lower: list[tuple[float, float]]) -> str:
    """Build a closed smooth ribbon path bounded by upper and lower wave curves."""
    top = _points_to_smooth_path(upper)
    rev = list(reversed(lower))
    if len(rev) < 2:
        return top + "Z"
    parts = [top, f"L{rev[0][0]:.1f},{rev[0][1]:.1f}"]
    for idx in range(1, len(rev) - 1):
        mx = (rev[idx][0] + rev[idx + 1][0]) * 0.5
        my = (rev[idx][1] + rev[idx + 1][1]) * 0.5
        parts.append(f"Q{rev[idx][0]:.1f},{rev[idx][1]:.1f} {mx:.1f},{my:.1f}")
    parts.append(f"L{rev[-1][0]:.1f},{rev[-1][1]:.1f}Z")
    return "".join(parts)


def build_wave_ribbons(
    x_start: float,
    x_end: float,
    cy: float,
    frames: int = 36,
    samples: int = 24,
) -> dict[str, Any]:
    """Generate looping SMIL keyframe strings for layered interference wave ribbons."""
    specs = [
        # (amp1, freq1, speed1, phase1, amp2, freq2, speed2, phase2, thickness, y_off)
        (24.0, 2.2, 1, 0.0, 12.0, 4.1, -2, 0.7, 11.0, -8.0),
        (20.0, 2.7, -1, 1.4, 14.0, 3.6, 2, 2.1, 9.5, 4.0),
        (26.0, 1.8, 1, 2.8, 10.0, 4.8, -1, 0.2, 8.0, 12.0),
        (16.0, 3.2, 2, 4.1, 9.0, 5.3, -1, 1.8, 6.5, -16.0),
    ]

    ribbon_frames: list[list[str]] = [[] for _ in specs]
    crest_frames: list[list[str]] = [[] for _ in specs]
    node_specs = [
        (0.42, 0),
        (0.68, 1),
        (0.84, 2),
        (0.55, 3),
    ]
    node_xy: list[tuple[list[str], list[str]]] = [([], []) for _ in node_specs]

    for f in range(frames):
        theta = (2.0 * math.pi * f) / frames
        layer_upper: list[list[tuple[float, float]]] = []
        for s_idx, (a1, f1, sp1, p1, a2, f2, sp2, p2, thick, y_off) in enumerate(specs):
            upper_pts: list[tuple[float, float]] = []
            lower_pts: list[tuple[float, float]] = []
            for k in range(samples + 1):
                u = k / samples
                x = x_start + (x_end - x_start) * u
                # Smooth fade-in envelope on the left edge so waves emerge organically
                env = min(1.0, u * 2.2)
                env = env * env * (3.0 - 2.0 * env)
                w1 = math.sin(u * f1 * math.pi * 2.0 - sp1 * theta + p1)
                w2 = math.cos(u * f2 * math.pi * 2.0 - sp2 * theta + p2)
                y_mid = cy + y_off * env + env * (a1 * w1 + a2 * w2)
                half_t = thick * (0.35 + 0.65 * env) * (0.75 + 0.25 * math.sin(u * 4.0 + theta + s_idx))
                upper_pts.append((x, y_mid - half_t))
                lower_pts.append((x, y_mid + half_t))

            layer_upper.append(upper_pts)
            ribbon_frames[s_idx].append(_ribbon_path(upper_pts, lower_pts))
            crest_frames[s_idx].append(_points_to_smooth_path(upper_pts))

        for n_idx, (u_pos, s_idx) in enumerate(node_specs):
            sample_i = min(samples, max(0, round(u_pos * samples)))
            nx, ny = layer_upper[s_idx][sample_i]
            node_xy[n_idx][0].append(f"{nx:.1f}")
            node_xy[n_idx][1].append(f"{ny:.1f}")

    for s_idx in range(len(specs)):
        ribbon_frames[s_idx].append(ribbon_frames[s_idx][0])
        crest_frames[s_idx].append(crest_frames[s_idx][0])
    for n_idx in range(len(node_specs)):
        node_xy[n_idx][0].append(node_xy[n_idx][0][0])
        node_xy[n_idx][1].append(node_xy[n_idx][1][0])

    return {
        "ribbons": [";".join(r) for r in ribbon_frames],
        "ribbons_init": [r[0] for r in ribbon_frames],
        "crests": [";".join(c) for c in crest_frames],
        "crests_init": [c[0] for c in crest_frames],
        "nodes": [((";".join(xs), xs[0]), (";".join(ys), ys[0])) for xs, ys in node_xy],
    }


def render_hero_svg(theme_name: str) -> str:
    t = THEMES[theme_name]
    waves = build_wave_ribbons(x_start=460, x_end=846, cy=104, frames=36, samples=22)
    is_dark = theme_name == "dark"
    fill_op = ("0.18", "0.16", "0.14", "0.12") if is_dark else ("0.14", "0.12", "0.11", "0.10")
    stroke_op = ("0.95", "0.88", "0.82", "0.75") if is_dark else ("0.88", "0.82", "0.76", "0.70")
    durations = ("11s", "14s", "17s", "9s")
    grad_refs = ("waveGradA", "waveGradB", "waveGradC", "waveGradA")
    node_colors = (t["neon_cyan"], t["neon_rose"], t["neon_violet"], t["neon_cyan"])

    wave_layers = []
    for i in range(4):
        wave_layers.append(f"""    <path d="{waves['ribbons_init'][i]}" fill="url(#{grad_refs[i]})" opacity="{fill_op[i]}">
      <animate attributeName="d" values="{waves['ribbons'][i]}" dur="{durations[i]}" repeatCount="indefinite"/>
    </path>
    <path d="{waves['crests_init'][i]}" stroke="url(#{grad_refs[i]})" stroke-width="{1.85 - i * 0.22:.2f}" stroke-linecap="round" opacity="{stroke_op[i]}">
      <animate attributeName="d" values="{waves['crests'][i]}" dur="{durations[i]}" repeatCount="indefinite"/>
    </path>""")

    node_layers = []
    for n_idx, ((xs_vals, x0), (ys_vals, y0)) in enumerate(waves["nodes"]):
        nc = node_colors[n_idx]
        ndur = durations[n_idx]
        node_layers.append(f"""    <circle cx="{x0}" cy="{y0}" r="7.5" fill="{nc}" opacity="0.18">
      <animate attributeName="cx" values="{xs_vals}" dur="{ndur}" repeatCount="indefinite"/>
      <animate attributeName="cy" values="{ys_vals}" dur="{ndur}" repeatCount="indefinite"/>
      <animate attributeName="r" values="5.5;9.5;5.5" dur="3.2s" repeatCount="indefinite"/>
    </circle>
    <circle cx="{x0}" cy="{y0}" r="2.6" fill="{nc}">
      <animate attributeName="cx" values="{xs_vals}" dur="{ndur}" repeatCount="indefinite"/>
      <animate attributeName="cy" values="{ys_vals}" dur="{ndur}" repeatCount="indefinite"/>
    </circle>""")

    return f"""<svg width="840" height="204" viewBox="0 0 840 204" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Vishnu Vikas R N — Computer Science Student">
  <style>
    .title {{ font: 700 38px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; letter-spacing: -0.02em; }}
    .sub {{ font: 400 17px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
    .meta {{ font: 400 12.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
  </style>
  <defs>
    <clipPath id="heroCardClip">
      <rect x="1" y="1" width="838" height="202" rx="11.5"/>
    </clipPath>
    <linearGradient id="neonBorderGrad" x1="0" y1="0" x2="840" y2="204" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['neon_rose']}" stop-opacity="0.75"/>
      <stop offset="50%" stop-color="{t['neon_violet']}" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="{t['neon_cyan']}" stop-opacity="0.8"/>
    </linearGradient>
    <linearGradient id="accentBarGrad" x1="0" y1="36" x2="0" y2="168" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['neon_rose']}"/>
      <stop offset="50%" stop-color="{t['neon_violet']}"/>
      <stop offset="100%" stop-color="{t['neon_cyan']}"/>
    </linearGradient>
    <linearGradient id="waveGradA" x1="460" y1="40" x2="840" y2="168" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['neon_rose']}" stop-opacity="0"/>
      <stop offset="28%" stop-color="{t['neon_rose']}" stop-opacity="0.95"/>
      <stop offset="65%" stop-color="{t['neon_violet']}" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="{t['neon_cyan']}" stop-opacity="1"/>
    </linearGradient>
    <linearGradient id="waveGradB" x1="460" y1="168" x2="840" y2="36" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['neon_cyan']}" stop-opacity="0"/>
      <stop offset="30%" stop-color="{t['neon_cyan']}" stop-opacity="0.95"/>
      <stop offset="68%" stop-color="{t['neon_violet']}" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="{t['neon_rose']}" stop-opacity="1"/>
    </linearGradient>
    <linearGradient id="waveGradC" x1="460" y1="102" x2="840" y2="102" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['neon_violet']}" stop-opacity="0"/>
      <stop offset="35%" stop-color="{t['neon_violet']}" stop-opacity="0.9"/>
      <stop offset="72%" stop-color="{t['neon_rose']}" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="{t['neon_cyan']}" stop-opacity="0.95"/>
    </linearGradient>
    <radialGradient id="ambientGlow" cx="715" cy="102" r="195" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['neon_violet']}" stop-opacity="{'0.22' if is_dark else '0.12'}"/>
      <stop offset="55%" stop-color="{t['neon_cyan']}" stop-opacity="{'0.10' if is_dark else '0.06'}"/>
      <stop offset="100%" stop-color="{t['card_bg']}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <rect x="0.5" y="0.5" width="839" height="203" rx="12" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <g clip-path="url(#heroCardClip)">
    <rect x="460" y="0" width="380" height="204" fill="url(#ambientGlow)"/>
{chr(10).join(wave_layers)}
{chr(10).join(node_layers)}
    <rect x="0" y="0" width="840" height="2.5" fill="url(#neonBorderGrad)" opacity="0.85">
      <animate attributeName="opacity" values="0.55;0.95;0.55" dur="5s" repeatCount="indefinite"/>
    </rect>
  </g>

  <rect x="22" y="54" width="3.5" height="98" rx="1.75" fill="url(#accentBarGrad)">
    <animate attributeName="opacity" values="0.72;1;0.72" dur="4.2s" repeatCount="indefinite"/>
  </rect>
  <text x="40" y="88" class="title" fill="{t['text']}">Vishnu Vikas R N</text>
  <text x="40" y="122" class="sub" fill="{t['muted']}">Software, AI &amp; Systems Developer</text>
  <text x="40" y="152" class="meta" fill="{t['subtle']}">Computer Science &#183; AI/ML &#183; Quantum Computing &#183; Distributed &amp; Embedded Systems</text>
</svg>
"""


def render_link_card_svg(theme_name: str, label: str, value: str, accent_key: str = "neon_cyan") -> str:
    t = THEMES[theme_name]
    accent_color = t.get(accent_key, t["accent"])
    val_size = "11.5" if len(value) > 22 else "12.5"
    return f"""<svg width="204" height="66" viewBox="0 0 204 66" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{html.escape(label)}: {html.escape(value)}">
  <style>
    .lbl {{ font: 600 9.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; letter-spacing: 0.08em; }}
    .val {{ font: 500 {val_size}px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
  </style>
  <defs>
    <linearGradient id="linkStripe" x1="14" y1="0" x2="190" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['neon_rose']}" stop-opacity="0.75"/>
      <stop offset="50%" stop-color="{t['neon_violet']}" stop-opacity="0.75"/>
      <stop offset="100%" stop-color="{t['neon_cyan']}" stop-opacity="0.75"/>
    </linearGradient>
  </defs>
  <rect x="0.5" y="0.5" width="203" height="65" rx="10" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <rect x="14" y="1" width="176" height="2" rx="1" fill="url(#linkStripe)" opacity="0.65"/>
  <circle cx="19" cy="21.5" r="2.6" fill="{accent_color}">
    <animate attributeName="opacity" values="0.45;1;0.45" dur="3.2s" repeatCount="indefinite"/>
  </circle>
  <text x="28" y="25" class="lbl" fill="{t['subtle']}">{html.escape(label)}</text>
  <text x="14" y="46" class="val" fill="{t['text']}">{html.escape(value)}</text>
  <path d="M180 26L188 18M188 18H182M188 18V24" stroke="{accent_color}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def render_status_svg(theme_name: str, text: str) -> str:
    t = THEMES[theme_name]
    return f"""<svg width="840" height="24" viewBox="0 0 840 24" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{html.escape(text)}">
  <style>
    .st {{ font: 400 13px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
  </style>
  <circle cx="8" cy="12" r="3.5" fill="{t['neon_cyan']}" opacity="0.4">
    <animate attributeName="r" values="3.5;8;3.5" dur="2.6s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.55;0;0.55" dur="2.6s" repeatCount="indefinite"/>
  </circle>
  <circle cx="8" cy="12" r="3.2" fill="{t['neon_cyan']}">
    <animate attributeName="fill" values="{t['neon_cyan']};{t['neon_violet']};{t['neon_rose']};{t['neon_cyan']}" dur="6s" repeatCount="indefinite"/>
  </circle>
  <text x="20" y="16" class="st" fill="{t['muted']}">{html.escape(text)}</text>
</svg>
"""


def render_divider_svg(theme_name: str, title: str) -> str:
    t = THEMES[theme_name]
    line_start = max(110, len(title) * 10 + 28)
    line_end = 836
    mid = (line_start + line_end) / 2
    return f"""<svg width="840" height="36" viewBox="0 0 840 36" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{html.escape(title)}">
  <style>
    .hdr {{ font: 700 17px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
  </style>
  <defs>
    <linearGradient id="divLineGrad" x1="{line_start}" y1="18" x2="{line_end}" y2="18" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['neon_rose']}" stop-opacity="0.65"/>
      <stop offset="50%" stop-color="{t['neon_violet']}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{t['neon_cyan']}" stop-opacity="0.65"/>
    </linearGradient>
  </defs>
  <text x="0" y="23" class="hdr" fill="{t['text']}">{html.escape(title)}</text>
  <line x1="{line_start}" y1="18" x2="{line_end}" y2="18" stroke="url(#divLineGrad)" stroke-width="1.2"/>
  <circle cx="{mid:.1f}" cy="18" r="6.5" fill="{t['neon_violet']}" opacity="0.24">
    <animate attributeName="cx" values="{line_start + 18};{line_end - 18};{line_start + 18}" dur="9s" calcMode="spline" keySplines="0.42 0 0.58 1;0.42 0 0.58 1" repeatCount="indefinite"/>
  </circle>
  <circle cx="{mid:.1f}" cy="18" r="2.8" fill="{t['neon_cyan']}">
    <animate attributeName="cx" values="{line_start + 18};{line_end - 18};{line_start + 18}" dur="9s" calcMode="spline" keySplines="0.42 0 0.58 1;0.42 0 0.58 1" repeatCount="indefinite"/>
    <animate attributeName="fill" values="{t['neon_rose']};{t['neon_violet']};{t['neon_cyan']};{t['neon_violet']};{t['neon_rose']}" dur="9s" repeatCount="indefinite"/>
  </circle>
</svg>
"""


def render_glance_svg(theme_name: str, gh: dict[str, Any], lc: dict[str, int], updated_str: str) -> str:
    t = THEMES[theme_name]
    radius = 44.0
    circumference = 2 * math.pi * radius
    # Visual gauge proportion against a clean 500-problem milestone ring (clamped 12%..95%)
    progress_ratio = min(max(lc["total"] / 500.0, 0.12), 0.95)
    target_offset = circumference * (1.0 - progress_ratio)

    # Multi-segment language bar
    bar_x = 582.0
    bar_y = 66.0
    bar_w = 228.0
    bar_h = 7.0
    total_pct = sum(p for _, p, _ in gh["languages"]) or 100
    bar_segments = []
    cur_x = bar_x
    for idx, (_, pct, color) in enumerate(gh["languages"]):
        seg_w = (bar_w - (cur_x - bar_x)) if idx == len(gh["languages"]) - 1 else (bar_w * pct / total_pct)
        seg_w = max(seg_w, 3.0)
        bar_segments.append(
            f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{color}"/>'
        )
        cur_x += seg_w

    lang_rows = []
    for idx, (lang, pct, color) in enumerate(gh["languages"]):
        ry = 102 + idx * 23
        lang_rows.append(
            f'<circle cx="587" cy="{ry - 4}" r="3.6" fill="{color}"/>'
            f'<text x="600" y="{ry}" class="lang-name" fill="{t["text"]}">{html.escape(lang)}</text>'
            f'<text x="810" y="{ry}" text-anchor="end" class="lang-pct" fill="{t["muted"]}">{pct}%</text>'
        )

    return f"""<svg width="840" height="252" viewBox="0 0 840 252" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GitHub, LeetCode, and Top Languages at a glance">
  <style>
    .col-hdr {{ font: 600 10px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; letter-spacing: 0.09em; }}
    .big-num {{ font: 700 28px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; letter-spacing: -0.02em; }}
    .ring-num {{ font: 700 24px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; letter-spacing: -0.02em; }}
    .stat-lbl {{ font: 400 11.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
    .foot {{ font: 400 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
    .foot-b {{ font: 600 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
    .lc-num {{ font: 600 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
    .lc-lbl {{ font: 400 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
    .lang-name {{ font: 500 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
    .lang-pct {{ font: 400 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
    .updated {{ font: 400 10px -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }}
  </style>
  <defs>
    <clipPath id="langBarClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="3.5"/>
    </clipPath>
    <linearGradient id="ringNeonGrad" x1="314" y1="84" x2="402" y2="172" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['neon_rose']}"/>
      <stop offset="50%" stop-color="{t['neon_violet']}"/>
      <stop offset="100%" stop-color="{t['neon_cyan']}"/>
    </linearGradient>
  </defs>

  <rect x="0.5" y="0.5" width="839" height="251" rx="12" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <line x1="274" y1="26" x2="274" y2="226" stroke="{t['divider']}" stroke-width="1"/>
  <line x1="554" y1="26" x2="554" y2="226" stroke="{t['divider']}" stroke-width="1"/>

  <!-- Column 1: GitHub -->
  <text x="28" y="38" class="col-hdr" fill="{t['subtle']}">GITHUB</text>
  <text x="28" y="84" class="big-num" fill="{t['text']}">{gh['repos']}</text>
  <text x="28" y="102" class="stat-lbl" fill="{t['muted']}">Repositories</text>
  <text x="150" y="84" class="big-num" fill="{t['text']}">{gh['stars']}</text>
  <text x="150" y="102" class="stat-lbl" fill="{t['muted']}">Stars</text>

  <text x="28" y="154" class="big-num" fill="{t['text']}">{gh['followers']}</text>
  <text x="28" y="172" class="stat-lbl" fill="{t['muted']}">Followers</text>
  <text x="150" y="154" class="big-num" fill="{t['text']}">{gh['contributions']}</text>
  <text x="150" y="172" class="stat-lbl" fill="{t['muted']}">Contributions, 12 mo</text>

  <text x="28" y="220" class="foot" fill="{t['muted']}">Streak <tspan class="foot-b" fill="{t['text']}">{gh['curr_streak']}d</tspan> &#183; longest <tspan class="foot-b" fill="{t['text']}">{gh['longest_streak']}d</tspan></text>

  <!-- Column 2: LeetCode -->
  <text x="302" y="38" class="col-hdr" fill="{t['subtle']}">LEETCODE</text>
  <circle cx="358" cy="128" r="{radius}" stroke="{t['track']}" stroke-width="7"/>
  <circle cx="358" cy="128" r="{radius}" stroke="url(#ringNeonGrad)" stroke-width="7" stroke-linecap="round"
    stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{target_offset:.2f}"
    transform="rotate(-90 358 128)">
    <animate attributeName="stroke-dashoffset" from="{circumference:.2f}" to="{target_offset:.2f}" begin="0.05s" dur="1.4s" fill="freeze" calcMode="spline" keySplines="0.22 1 0.36 1"/>
  </circle>
  <circle cx="408" cy="108" r="2.8" fill="{t['neon_rose']}">
    <animate attributeName="opacity" values="0.35;1;0.35" dur="2.6s" repeatCount="indefinite"/>
  </circle>
  <text x="358" y="131" text-anchor="middle" class="ring-num" fill="{t['text']}">{lc['total']}</text>
  <text x="358" y="147" text-anchor="middle" class="stat-lbl" fill="{t['muted']}">solved</text>

  <circle cx="430" cy="103" r="3.2" fill="{t['neon_cyan']}"/>
  <text x="441" y="107" class="lc-num" fill="{t['text']}">{lc['easy']}</text>
  <text x="476" y="107" class="lc-lbl" fill="{t['muted']}">Easy</text>

  <circle cx="430" cy="127" r="3.2" fill="{t['neon_violet']}"/>
  <text x="441" y="131" class="lc-num" fill="{t['text']}">{lc['medium']}</text>
  <text x="476" y="131" class="lc-lbl" fill="{t['muted']}">Medium</text>

  <circle cx="430" cy="151" r="3.2" fill="{t['neon_rose']}"/>
  <text x="441" y="155" class="lc-num" fill="{t['text']}">{lc['hard']}</text>
  <text x="476" y="155" class="lc-lbl" fill="{t['muted']}">Hard</text>

  <text x="302" y="220" class="foot" fill="{t['muted']}">Streak <tspan class="foot-b" fill="{t['text']}">{lc['streak']}d</tspan> &#183; <tspan class="foot-b" fill="{t['text']}">{lc['active_days']}</tspan> active days</text>

  <!-- Column 3: Languages -->
  <text x="582" y="38" class="col-hdr" fill="{t['subtle']}">LANGUAGES, BY REPOSITORY</text>
  <g clip-path="url(#langBarClip)">
    {''.join(bar_segments)}
  </g>
  {''.join(lang_rows)}

  <text x="810" y="232" text-anchor="end" class="updated" fill="{t['subtle']}">updated {html.escape(updated_str)} &#183; GitHub Actions</text>
</svg>
"""


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    gh = fetch_github_stats(GITHUB_USERNAME)
    lc = fetch_leetcode_stats(LEETCODE_USERNAME)
    updated_str = dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    links = [
        ("linkedin", "LINKEDIN", "linkedin.com/in/vishnu-vikas", "neon_cyan"),
        ("github", "GITHUB", "github.com/vishnu-vikas-5", "neon_violet"),
        ("leetcode", "LEETCODE", "leetcode.com/u/Vishnu_Vikas", "neon_rose"),
        ("email", "EMAIL", "dvp.vishnuvikas@gmail.com", "neon_cyan"),
    ]
    dividers = [
        ("glance", "At a glance"),
        ("heatmap", "Submission heatmap"),
        ("skills", "Technical stack"),
        ("projects", "Featured projects"),
    ]

    for theme_name in ("dark", "light"):
        (ASSETS_DIR / f"hero-waves-{theme_name}.svg").write_text(render_hero_svg(theme_name), encoding="utf-8")
        (ASSETS_DIR / f"status-neon-{theme_name}.svg").write_text(
            render_status_svg(
                theme_name,
                "Building software systems across AI, quantum optimization, distributed computing, and embedded IoT.",
            ),
            encoding="utf-8",
        )
        (ASSETS_DIR / f"glance-neon-{theme_name}.svg").write_text(
            render_glance_svg(theme_name, gh, lc, updated_str), encoding="utf-8"
        )
        for slug, label, value, accent_key in links:
            (ASSETS_DIR / f"link-{slug}-neon-{theme_name}.svg").write_text(
                render_link_card_svg(theme_name, label, value, accent_key=accent_key), encoding="utf-8"
            )
        for slug, title in dividers:
            (ASSETS_DIR / f"divider-{slug}-neon-{theme_name}.svg").write_text(
                render_divider_svg(theme_name, title), encoding="utf-8"
            )

    print("Generated SVGs successfully:")
    print("GitHub:", gh)
    print("LeetCode:", lc)


if __name__ == "__main__":
    main()
