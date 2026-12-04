#!/usr/bin/env python3
"""
Animated GitHub Profile SVG Card Renderer for subbu957.

Generates 12 responsive, GitHub-safe animated SVG cards under profile/cards/
using real GitHub GraphQL/REST/calendar data, Pillow (avatar embedding),
and FontTools (font metrics & WOFF subsetting).

Supports:
  - GITHUB_TOKEN environment variable for GraphQL API (optional; falls back cleanly)
  - STATIC=1 environment variable or --static CLI flag to strip animations
  - @media (prefers-reduced-motion: reduce) inside every animated SVG
  - Zero JavaScript in any generated SVG
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import io
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape
import xml.etree.ElementTree as ET

import requests
from PIL import Image, ImageOps
from fontTools import subset as ft_subset
from fontTools.ttLib import TTFont

# ---------------------------------------------------------------------------
# Paths & Constants
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
ICONS_PATH = BASE_DIR / "icons.json"
CARDS_DIR = BASE_DIR / "cards"
CACHE_DIR = BASE_DIR / ".cache"
FONTS_DIR = CACHE_DIR / "fonts"

CANVAS_WIDTH = 880

# Warm Charcoal & Editorial Accent Palette (No purple or cyan neon)
PALETTE = {
    "bg": "#0F1012",
    "surface": "#15171B",
    "surface_alt": "#1A1D22",
    "surface_elevated": "#1E2228",
    "border": "#26292E",
    "border_soft": "#2E3238",
    "text": "#F3EEE6",
    "muted": "#A29C94",
    "tangerine": "#FF8A3D",
    "butter": "#FFD45C",
    "sage": "#8FD694",
    "blush": "#FF9EB1",
}

LANGUAGE_COLORS = {
    "Python": "#FFD45C",
    "JavaScript": "#FF8A3D",
    "HTML": "#FF9EB1",
    "CSS": "#8FD694",
    "TypeScript": "#FFD45C",
    "Jupyter Notebook": "#FF8A3D",
    "Shell": "#8FD694",
    "Dockerfile": "#A29C94",
    "Batchfile": "#A29C94",
}

HEATMAP_COLORS = [
    "#191C21",  # Level 0
    "#4C2A17",  # Level 1
    "#8E4820",  # Level 2
    "#D46B2B",  # Level 3
    "#FF8A3D",  # Level 4
]

FONT_CSS_URL = (
    "https://fonts.googleapis.com/css2?"
    "family=Bricolage+Grotesque:wght@400;600;700&"
    "family=Fragment+Mono&display=swap"
)

# ---------------------------------------------------------------------------
# Personal & Portfolio Profile Data (Authoritative from user specification)
# ---------------------------------------------------------------------------

PROFILE = {
    "full_name": "Bhattaram Venkata Sai Subrahmanyam",
    "short_name": "Subrahmanyam Bhattaram",
    "username": os.environ.get("GITHUB_USERNAME", "subbu957").strip() or "subbu957",
    "github_url": "https://github.com/subbu957",
    "role": "Full-Stack Developer | AI Engineer",
    "college": "Narayana Engineering College",
    "degree": "B.Tech – Artificial Intelligence and Machine Learning",
    "graduation_year": "2027",
    "location": "Nellore, Andhra Pradesh, India",
    "email": "subbubhattaram@gmail.com",
    "linkedin_url": "https://linkedin.com/in/subrhamanyam-bhattaram-658656303",
    "linkedin_handle": "in/subrhamanyam-bhattaram-658656303",
    "portfolio_url": "https://subrhamanyam-portfolio.vercel.app",
    "portfolio_host": "subrhamanyam-portfolio.vercel.app",
    "typewriter_roles": [
        "Full-Stack Developer",
        "AI Engineer",
        "Machine Learning Enthusiast",
        "Generative AI Developer",
    ],
}

INTERNSHIPS = [
    {
        "company": "Codec Technologies",
        "role": "Python Developer Intern",
        "focus": "Python development and practical programming.",
        "accent": PALETTE["butter"],
    },
    {
        "company": "Codveda Technologies",
        "role": "Machine Learning Intern",
        "focus": "Machine Learning, data preprocessing and ML implementation.",
        "accent": PALETTE["sage"],
    },
]

SKILL_GROUPS = [
    {
        "title": "Programming",
        "accent": PALETTE["butter"],
        "skills": [
            ("Python", "python"),
            ("JavaScript", "javascript"),
            ("HTML5", "html5"),
            ("CSS3", "css3"),
        ],
    },
    {
        "title": "AI & Machine Learning",
        "accent": PALETTE["tangerine"],
        "skills": [
            ("Artificial Intelligence", "ai"),
            ("Machine Learning", "ml"),
            ("Generative AI", "genai"),
            ("Large Language Models", "llm"),
            ("Prompt Engineering", "prompt"),
            ("Agentic AI", "agentic"),
        ],
    },
    {
        "title": "Development & Tooling",
        "accent": PALETTE["sage"],
        "skills": [
            ("Responsive Web Dev", "responsive"),
            ("Frontend Development", "frontend"),
            ("Web Applications", "webapp"),
            ("APIs", "api"),
            ("Databases", "database"),
            ("Git", "git"),
            ("GitHub", "github"),
        ],
    },
]

FEATURED_PROJECTS = [
    {
        "name": "AI Email Management Agent",
        "description": (
            "An intelligent AI-powered email management system designed to "
            "automate email workflows and improve productivity."
        ),
        "technologies": ["Python", "Generative AI", "APIs", "Agentic AI"],
        "repo_name": None,
        "accent": PALETTE["tangerine"],
        "tag": "Agentic AI",
    },
    {
        "name": "Advanced Multi-Scale Vision Transformer for Thyroid Cancer Diagnosis",
        "description": (
            "A deep learning research project using ultrasound images for "
            "thyroid cancer classification."
        ),
        "technologies": ["Python", "Deep Learning", "Vision Transformers", "Neural Architecture Search"],
        "repo_name": None,
        "accent": PALETTE["blush"],
        "tag": "Deep Learning Research",
    },
    {
        "name": "Student SGPA and CGPA Calculator",
        "description": (
            "A responsive web application that calculates semester GPA and "
            "cumulative GPA."
        ),
        "technologies": ["HTML5", "CSS3", "JavaScript"],
        "repo_name": "b.tech-student-calculator-",
        "accent": PALETTE["sage"],
        "tag": "Web App",
    },
    {
        "name": "Handwritten Digit Recognition",
        "description": (
            "A machine learning application that recognizes handwritten "
            "numerical digits."
        ),
        "technologies": ["Python", "Machine Learning", "Image Processing"],
        "repo_name": None,
        "accent": PALETTE["butter"],
        "tag": "Computer Vision",
    },
]

CODING_PLATFORMS = [
    {"key": "leetcode", "name": "LeetCode", "env": "LEETCODE_USERNAME", "accent": PALETTE["butter"]},
    {"key": "codechef", "name": "CodeChef", "env": "CODECHEF_USERNAME", "accent": PALETTE["tangerine"]},
    {"key": "geeksforgeeks", "name": "GeeksforGeeks", "env": "GFG_USERNAME", "accent": PALETTE["sage"]},
    {"key": "hackerrank", "name": "HackerRank", "env": "HACKERRANK_USERNAME", "accent": PALETTE["blush"]},
]


# ---------------------------------------------------------------------------
# XML & Formatting Helpers
# ---------------------------------------------------------------------------

def esc(value: Any) -> str:
    """Escape text safely for SVG/XML attributes and text nodes."""
    return xml_escape(str(value), {"'": "&apos;", '"': "&quot;"})


def load_icons() -> dict[str, Any]:
    """Load vector SVG icon definitions from profile/icons.json."""
    if not ICONS_PATH.exists():
        return {}
    with ICONS_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def render_icon(
    icons: dict[str, Any],
    name: str,
    x: float,
    y: float,
    size: float = 18.0,
    color: str | None = None,
    extra_cls: str = "",
) -> str:
    """Render an icon from icons.json positioned at (x, y) scaled to size."""
    icon = icons.get(name)
    if not icon:
        return ""
    scale = size / 24.0
    col = color or icon.get("color", PALETTE["text"])
    cls_attr = f' class="{esc(extra_cls)}"' if extra_cls else ""
    parts = [f'<g transform="translate({x:.2f},{y:.2f}) scale({scale:.4f})" color="{esc(col)}"{cls_attr}>']
    for p in icon.get("paths", []):
        attrs = [f'd="{esc(p["d"])}"']
        for k_json, k_svg in [
            ("fill", "fill"),
            ("stroke", "stroke"),
            ("strokeWidth", "stroke-width"),
            ("strokeLinecap", "stroke-linecap"),
            ("strokeLinejoin", "stroke-linejoin"),
            ("opacity", "opacity"),
        ]:
            if k_json in p:
                attrs.append(f'{k_svg}="{esc(p[k_json])}"')
        parts.append(f'  <path {" ".join(attrs)} />')
    parts.append("</g>")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Font Management & Exact Text Measurement (FontTools)
# ---------------------------------------------------------------------------

class FontManager:
    """Downloads, caches, subsets, and measures Bricolage Grotesque & Fragment Mono."""

    FONT_SPECS = {
        ("Bricolage Grotesque", 400): "bricolage-400.ttf",
        ("Bricolage Grotesque", 600): "bricolage-600.ttf",
        ("Bricolage Grotesque", 700): "bricolage-700.ttf",
        ("Fragment Mono", 400): "fragment-mono-400.ttf",
    }

    def __init__(self) -> None:
        FONTS_DIR.mkdir(parents=True, exist_ok=True)
        self.font_bytes: dict[tuple[str, int], bytes] = {}
        self.ttfonts: dict[tuple[str, int], TTFont] = {}
        self._ensure_fonts()

    def _ensure_fonts(self) -> None:
        missing = [
            spec for spec, fname in self.FONT_SPECS.items()
            if not (FONTS_DIR / fname).exists()
        ]
        if missing:
            try:
                css = requests.get(FONT_CSS_URL, timeout=15).text
                matches = re.findall(
                    r"font-family:\s*'([^']+)';[^}]*?font-weight:\s*(\d+);[^}]*?url\(([^)]+)\)",
                    css,
                    re.S,
                )
                for fam, w_str, url in matches:
                    spec = (fam, int(w_str))
                    if spec in self.FONT_SPECS:
                        resp = requests.get(url, timeout=20)
                        if resp.status_code == 200 and len(resp.content) > 1000:
                            (FONTS_DIR / self.FONT_SPECS[spec]).write_bytes(resp.content)
            except Exception as exc:
                print(f"[warn] Font download skipped ({exc}); using cached/fallback fonts.", file=sys.stderr)

        for spec, fname in self.FONT_SPECS.items():
            path = FONTS_DIR / fname
            if path.exists():
                data = path.read_bytes()
                self.font_bytes[spec] = data
                self.ttfonts[spec] = TTFont(io.BytesIO(data))

    def measure(self, text: str, family: str = "Bricolage Grotesque", weight: int = 400, size: float = 14.0) -> float:
        """Return accurate rendered pixel width using TTFont glyph advances."""
        spec = (family, weight)
        if spec not in self.ttfonts:
            # Reasonable fallback if font file unavailable offline
            factor = 0.60 if family == "Fragment Mono" else (0.56 if weight >= 600 else 0.52)
            return len(text) * size * factor

        font = self.ttfonts[spec]
        cmap = font.getBestCmap() or {}
        hmtx = font["hmtx"]
        upm = font["head"].unitsPerEm or 1000
        space_adv = hmtx[cmap[32]][0] if 32 in cmap else upm * 0.3

        total = 0.0
        for ch in text:
            code = ord(ch)
            glyph = cmap.get(code)
            if glyph and glyph in hmtx.metrics:
                total += hmtx.metrics[glyph][0]
            else:
                total += space_adv
        return (total / upm) * size

    def wrap_text(
        self,
        text: str,
        max_width: float,
        family: str = "Bricolage Grotesque",
        weight: int = 400,
        size: float = 14.0,
        max_lines: int | None = None,
    ) -> list[str]:
        """Word-wrap text to fit cleanly within max_width pixels."""
        words = text.split()
        if not words:
            return []
        lines: list[str] = []
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if self.measure(candidate, family, weight, size) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)

        if max_lines is not None and len(lines) > max_lines:
            lines = lines[:max_lines]
            last = lines[-1]
            while last and self.measure(last + "...", family, weight, size) > max_width:
                last = last[:-1].rstrip()
            lines[-1] = (last + "...") if last else "..."
        return lines

    def fit_text(
        self,
        text: str,
        max_width: float,
        family: str = "Bricolage Grotesque",
        weight: int = 400,
        size: float = 14.0,
    ) -> str:
        """Truncate single-line text with ellipsis only if it exceeds max_width."""
        if self.measure(text, family, weight, size) <= max_width:
            return text
        trimmed = text
        while trimmed and self.measure(trimmed + "...", family, weight, size) > max_width:
            trimmed = trimmed[:-1].rstrip()
        return (trimmed + "...") if trimmed else "..."

    def build_font_face_css(self, used_text: str) -> str:
        """Subset fonts to used glyphs as base64 WOFF @font-face declarations."""
        if not self.font_bytes:
            return ""

        chars = "".join(sorted(set(used_text + "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 .,:;-—·•/|()[]@#%&+!?'\"")))
        css_blocks: list[str] = []
        for (fam, weight), raw in self.font_bytes.items():
            try:
                opts = ft_subset.Options()
                opts.flavor = "woff"
                opts.desubroutinize = True
                opts.hinting = False
                font = ft_subset.load_font(io.BytesIO(raw), opts)
                subsetter = ft_subset.Subsetter(opts)
                subsetter.populate(text=chars)
                subsetter.subset(font)
                buf = io.BytesIO()
                font.save(buf)
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                css_blocks.append(
                    f"@font-face {{ font-family: '{fam}'; font-style: normal; font-weight: {weight}; "
                    f"src: url('data:font/woff;base64,{b64}') format('woff'); }}"
                )
            except Exception as exc:
                print(f"[warn] Font subsetting failed for {fam} {weight}: {exc}", file=sys.stderr)
        return "\n".join(css_blocks)


# ---------------------------------------------------------------------------
# Real GitHub Data Fetching & Streak Computation
# ---------------------------------------------------------------------------

def _http_get(url: str, headers: dict[str, str] | None = None, timeout: int = 12) -> requests.Response | None:
    try:
        resp = requests.get(url, headers=headers or {}, timeout=timeout)
        return resp
    except Exception:
        return None


def fetch_avatar_data_uri(avatar_url: str | None) -> str | None:
    """Fetch GitHub avatar, resize with Pillow to 180x180 PNG, return data URI."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached_png = CACHE_DIR / "avatar.png"

    raw_bytes: bytes | None = None
    if avatar_url:
        resp = _http_get(avatar_url, timeout=15)
        if resp is not None and resp.status_code == 200 and len(resp.content) > 200:
            raw_bytes = resp.content

    if raw_bytes is not None:
        try:
            img = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
            img = ImageOps.fit(img, (180, 180), method=Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.save(out, format="PNG", optimize=True)
            png_bytes = out.getvalue()
            cached_png.write_bytes(png_bytes)
            return "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
        except Exception as exc:
            print(f"[warn] Pillow avatar processing failed: {exc}", file=sys.stderr)

    if cached_png.exists():
        return "data:image/png;base64," + base64.b64encode(cached_png.read_bytes()).decode("ascii")
    return None


def parse_public_contributions_html(html: str) -> tuple[int | None, list[dict[str, Any]]]:
    """Parse github.com/users/<user>/contributions HTML for exact daily dates, levels & counts."""
    total_match = re.search(r"([\d,]+)\s+contributions", html)
    total_count = int(total_match.group(1).replace(",", "")) if total_match else None

    # Map component id -> count from tooltip tags
    tooltip_counts: dict[str, int] = {}
    for cid, tip_text in re.findall(r'for="([^"]+)"[^>]*>([^<]+)<', html):
        if "No contributions" in tip_text:
            tooltip_counts[cid] = 0
        else:
            num_m = re.match(r"([\d,]+)\s+contribution", tip_text.strip())
            if num_m:
                tooltip_counts[cid] = int(num_m.group(1).replace(",", ""))

    # Extract each td cell containing data-date and data-level
    cells: list[dict[str, Any]] = []
    for tag in re.findall(r"<td\b[^>]*data-date=[^>]*>", html):
        date_m = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        level_m = re.search(r'data-level="(\d)"', tag)
        id_m = re.search(r'id="([^"]+)"', tag)
        if not date_m:
            continue
        date_str = date_m.group(1)
        level = int(level_m.group(1)) if level_m else 0
        cid = id_m.group(1) if id_m else ""
        count = tooltip_counts.get(cid, 0 if level == 0 else level)
        cells.append({"date": date_str, "level": level, "count": count})

    cells.sort(key=lambda c: c["date"])
    if total_count is None and cells:
        total_count = sum(c["count"] for c in cells)
    return total_count, cells


def compute_streaks(days: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute current streak, longest streak, and total contributions from sorted daily records."""
    if not days:
        return {
            "available": False,
            "total": None,
            "current": None,
            "current_start": None,
            "current_end": None,
            "longest": None,
            "longest_start": None,
            "longest_end": None,
            "window_start": None,
            "window_end": None,
        }

    total = sum(d["count"] for d in days)
    longest = 0
    longest_start = None
    longest_end = None

    run = 0
    run_start = None
    for d in days:
        if d["count"] > 0:
            if run == 0:
                run_start = d["date"]
            run += 1
            if run >= longest:
                longest = run
                longest_start = run_start
                longest_end = d["date"]
        else:
            run = 0
            run_start = None

    # Current streak: if today (last cell) has 0, check yesterday (allow active day in progress)
    idx = len(days) - 1
    if idx >= 0 and days[idx]["count"] == 0 and idx - 1 >= 0 and days[idx - 1]["count"] > 0:
        idx -= 1

    current = 0
    current_end = None
    current_start = None
    if idx >= 0 and days[idx]["count"] > 0:
        current_end = days[idx]["date"]
        while idx >= 0 and days[idx]["count"] > 0:
            current_start = days[idx]["date"]
            current += 1
            idx -= 1

    return {
        "available": True,
        "total": total,
        "current": current,
        "current_start": current_start,
        "current_end": current_end,
        "longest": longest,
        "longest_start": longest_start,
        "longest_end": longest_end,
        "window_start": days[0]["date"],
        "window_end": days[-1]["date"],
    }


def fetch_github_data(username: str) -> dict[str, Any]:
    """
    Fetch real GitHub profile, repository, language, contribution, activity,
    and achievement data. Uses GraphQL when GITHUB_TOKEN is set, with full
    public REST + HTML fallback, and local cache fallback if offline.
    """
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / "github_data.json"
    token = os.environ.get("GITHUB_TOKEN", "").strip()

    headers = {"User-Agent": "subbu957-profile-renderer"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    data: dict[str, Any] = {
        "username": username,
        "source": "unavailable",
        "fetched_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "user": {
            "avatar_url": None,
            "public_repos": None,
            "followers": None,
            "following": None,
            "created_at": None,
        },
        "repos": {},
        "total_stars": None,
        "languages": [],
        "contributions": {
            "total": None,
            "days": [],
            "commits": None,
            "prs": None,
            "issues": None,
        },
        "streaks": compute_streaks([]),
        "events": [],
        "achievements": [],
        "achievements_checked": False,
    }

    got_live = False

    # 1. Try GraphQL API if GITHUB_TOKEN is available
    if token:
        gql_query = """
        query($login: String!) {
          user(login: $login) {
            name
            avatarUrl(size: 240)
            createdAt
            followers { totalCount }
            following { totalCount }
            repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: UPDATED_AT, direction: DESC}) {
              totalCount
              nodes {
                name
                url
                stargazerCount
                forkCount
                updatedAt
                primaryLanguage { name }
                languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
                  edges { size node { name } }
                }
              }
            }
            contributionsCollection {
              totalCommitContributions
              totalPullRequestContributions
              totalIssueContributions
              contributionCalendar {
                totalContributions
                weeks {
                  contributionDays {
                    date
                    contributionCount
                    contributionLevel
                  }
                }
              }
            }
          }
        }
        """
        try:
            resp = requests.post(
                "https://api.github.com/graphql",
                json={"query": gql_query, "variables": {"login": username}},
                headers=headers,
                timeout=15,
            )
            if resp.status_code == 200:
                payload = resp.json()
                u = (payload.get("data") or {}).get("user")
                if u:
                    got_live = True
                    data["source"] = "graphql"
                    data["user"] = {
                        "avatar_url": u.get("avatarUrl"),
                        "public_repos": (u.get("repositories") or {}).get("totalCount"),
                        "followers": (u.get("followers") or {}).get("totalCount"),
                        "following": (u.get("following") or {}).get("totalCount"),
                        "created_at": u.get("createdAt"),
                    }
                    lang_bytes: dict[str, int] = {}
                    total_stars = 0
                    for node in (u.get("repositories") or {}).get("nodes", []):
                        stars = int(node.get("stargazerCount") or 0)
                        total_stars += stars
                        data["repos"][node["name"]] = {
                            "name": node["name"],
                            "url": node["url"],
                            "stars": stars,
                            "forks": int(node.get("forkCount") or 0),
                            "language": (node.get("primaryLanguage") or {}).get("name"),
                            "updated_at": node.get("updatedAt"),
                        }
                        for edge in (node.get("languages") or {}).get("edges", []):
                            lname = edge["node"]["name"]
                            lang_bytes[lname] = lang_bytes.get(lname, 0) + int(edge["size"])

                    data["total_stars"] = total_stars
                    data["languages"] = _summarize_languages(lang_bytes)

                    cc = u.get("contributionsCollection") or {}
                    cal = cc.get("contributionCalendar") or {}
                    level_map = {
                        "NONE": 0,
                        "FIRST_QUARTILE": 1,
                        "SECOND_QUARTILE": 2,
                        "THIRD_QUARTILE": 3,
                        "FOURTH_QUARTILE": 4,
                    }
                    days: list[dict[str, Any]] = []
                    for wk in cal.get("weeks", []):
                        for day in wk.get("contributionDays", []):
                            days.append({
                                "date": day["date"],
                                "count": int(day["contributionCount"]),
                                "level": level_map.get(day["contributionLevel"], 0),
                            })
                    days.sort(key=lambda d: d["date"])
                    data["contributions"] = {
                        "total": cal.get("totalContributions"),
                        "days": days,
                        "commits": cc.get("totalCommitContributions"),
                        "prs": cc.get("totalPullRequestContributions"),
                        "issues": cc.get("totalIssueContributions"),
                    }
                    data["streaks"] = compute_streaks(days)
        except Exception as exc:
            print(f"[warn] GraphQL fetch failed: {exc}", file=sys.stderr)

    # 2. Public REST API fallback if GraphQL didn't populate user/repos
    if not got_live:
        u_resp = _http_get(f"https://api.github.com/users/{username}", headers=headers)
        if u_resp is not None and u_resp.status_code == 200:
            got_live = True
            data["source"] = "rest"
            u_json = u_resp.json()
            data["user"] = {
                "avatar_url": u_json.get("avatar_url"),
                "public_repos": u_json.get("public_repos"),
                "followers": u_json.get("followers"),
                "following": u_json.get("following"),
                "created_at": u_json.get("created_at"),
            }

        r_resp = _http_get(
            f"https://api.github.com/users/{username}/repos?per_page=100&sort=updated",
            headers=headers,
        )
        if r_resp is not None and r_resp.status_code == 200 and isinstance(r_resp.json(), list):
            got_live = True
            repos_json = r_resp.json()
            lang_bytes = {}
            total_stars = 0
            for rp in repos_json:
                if rp.get("fork"):
                    continue
                stars = int(rp.get("stargazers_count") or 0)
                total_stars += stars
                data["repos"][rp["name"]] = {
                    "name": rp["name"],
                    "url": rp["html_url"],
                    "stars": stars,
                    "forks": int(rp.get("forks_count") or 0),
                    "language": rp.get("language"),
                    "updated_at": rp.get("updated_at"),
                }
                l_resp = _http_get(rp["languages_url"], headers=headers, timeout=8)
                if l_resp is not None and l_resp.status_code == 200 and isinstance(l_resp.json(), dict):
                    for lname, sz in l_resp.json().items():
                        lang_bytes[lname] = lang_bytes.get(lname, 0) + int(sz)
            data["total_stars"] = total_stars
            data["languages"] = _summarize_languages(lang_bytes)

        c_resp = _http_get(f"https://github.com/users/{username}/contributions", headers={"User-Agent": "Mozilla/5.0"})
        if c_resp is not None and c_resp.status_code == 200:
            total_c, days = parse_public_contributions_html(c_resp.text)
            if days:
                got_live = True
                data["contributions"]["total"] = total_c
                data["contributions"]["days"] = days
                data["streaks"] = compute_streaks(days)

    # 3. Public events (used in both GraphQL and REST modes for recent activity timeline)
    ev_resp = _http_get(f"https://api.github.com/users/{username}/events/public?per_page=20", headers=headers)
    if ev_resp is not None and ev_resp.status_code == 200 and isinstance(ev_resp.json(), list):
        events: list[dict[str, str]] = []
        for ev in ev_resp.json():
            etype = ev.get("type", "Activity")
            repo_full = (ev.get("repo") or {}).get("name", "")
            created = ev.get("created_at", "")
            summary = _format_event_summary(ev)
            events.append({
                "type": etype,
                "repo": repo_full,
                "date": created,
                "summary": summary,
            })
        data["events"] = events[:6]

    # 4. Public achievements check on profile HTML
    p_resp = _http_get(f"https://github.com/{username}", headers={"User-Agent": "Mozilla/5.0"})
    if p_resp is not None and p_resp.status_code == 200:
        data["achievements_checked"] = True
        badges = re.findall(r'alt="Achievement:\s*([^"]+)"', p_resp.text)
        # Preserve order while deduplicating
        seen = set()
        unique_badges = []
        for b in badges:
            if b not in seen:
                seen.add(b)
                unique_badges.append(b)
        data["achievements"] = unique_badges

    # Save or restore cache
    if got_live:
        data["avatar_data_uri"] = fetch_avatar_data_uri(data["user"].get("avatar_url"))
        try:
            cache_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass
        return data

    if cache_file.exists():
        print("[info] Using cached GitHub data (offline/API fallback).", file=sys.stderr)
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
        cached["source"] = "cache"
        if not cached.get("avatar_data_uri"):
            cached["avatar_data_uri"] = fetch_avatar_data_uri(None)
        return cached

    data["avatar_data_uri"] = fetch_avatar_data_uri(None)
    return data


def _summarize_languages(lang_bytes: dict[str, int]) -> list[dict[str, Any]]:
    total = sum(lang_bytes.values())
    if total <= 0:
        return []
    ordered = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    result = []
    for name, val in ordered[:5]:
        pct = (val / total) * 100.0
        result.append({
            "name": name,
            "bytes": val,
            "pct": round(pct, 1),
            "color": LANGUAGE_COLORS.get(name, PALETTE["muted"]),
        })
    return result


def _format_event_summary(ev: dict[str, Any]) -> str:
    etype = ev.get("type", "")
    payload = ev.get("payload") or {}
    if etype == "PushEvent":
        n = payload.get("size") or len(payload.get("commits") or [])
        branch = (payload.get("ref") or "").replace("refs/heads/", "")
        if n:
            return f"Pushed {n} commit{'s' if n != 1 else ''}" + (f" to {branch}" if branch else "")
        return f"Pushed commits" + (f" to {branch}" if branch else "")
    if etype == "WatchEvent":
        return "Starred repository"
    if etype == "CreateEvent":
        ref_type = payload.get("ref_type", "repository")
        return f"Created {ref_type}"
    if etype == "PullRequestEvent":
        action = payload.get("action", "updated")
        return f"{action.capitalize()} pull request"
    if etype == "IssuesEvent":
        action = payload.get("action", "updated")
        return f"{action.capitalize()} issue"
    if etype == "ForkEvent":
        return "Forked repository"
    return etype.replace("Event", "")


def format_date_short(iso_str: str | None) -> str:
    if not iso_str:
        return "—"
    try:
        d = dt.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return d.strftime("%b %d, %Y")
    except Exception:
        return iso_str[:10]


def format_month_day(date_str: str | None) -> str:
    if not date_str:
        return "—"
    try:
        d = dt.date.fromisoformat(date_str[:10])
        return d.strftime("%b %d")
    except Exception:
        return date_str


# ---------------------------------------------------------------------------
# SVG Document Shell & Shared Components
# ---------------------------------------------------------------------------

def wrap_svg(
    width: int,
    height: int,
    body: str,
    css: str,
    used_text: str,
    fonts: FontManager,
    static: bool,
    title: str,
    defs_extra: str = "",
) -> str:
    """Assemble a self-contained, XML-valid, GitHub-safe SVG document."""
    font_css = fonts.build_font_face_css(used_text)
    reduced_motion_css = (
        ""
        if static
        else """
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation: none !important;
    transition: none !important;
  }
  .rm-show { opacity: 1 !important; clip-path: none !important; transform: none !important; }
  .rm-hide { opacity: 0 !important; }
}"""
    )

    full_css = f"""
{font_css}
.font-sans {{ font-family: 'Bricolage Grotesque', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }}
.font-mono {{ font-family: 'Fragment Mono', ui-monospace, SFMono-Regular, Menlo, monospace; }}
text {{ fill: {PALETTE['text']}; }}
{'' if static else css}
{reduced_motion_css}
""".strip()

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">
  <title>{esc(title)}</title>
  <defs>
    <linearGradient id="warm-grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{PALETTE['tangerine']}" />
      <stop offset="35%" stop-color="{PALETTE['butter']}" />
      <stop offset="70%" stop-color="{PALETTE['sage']}" />
      <stop offset="100%" stop-color="{PALETTE['blush']}" />
    </linearGradient>
    <linearGradient id="card-sheen" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.03" />
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.0" />
    </linearGradient>
    {defs_extra}
  </defs>
  <style>{full_css}</style>
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="16" fill="{PALETTE['bg']}" stroke="{PALETTE['border']}" />
  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="15" fill="url(#card-sheen)" pointer-events="none" />
  {body}
</svg>
"""


def section_header(
    kicker: str,
    title: str,
    right_pill: str,
    y: float = 28.0,
    accent: str = PALETTE["tangerine"],
    static: bool = False,
) -> tuple[str, str]:
    """Render a consistent editorial header bar inside a card and return (svg, text_used)."""
    pulse_cls = "" if static else ' class="pulse-dot"'
    pill_w = max(120, len(right_pill) * 6.8 + 24)
    pill_x = CANVAS_WIDTH - 28 - pill_w
    svg = f"""
  <g>
    <circle cx="34" cy="{y + 6:.1f}" r="4" fill="{accent}"{pulse_cls} />
    <text x="46" y="{y + 10:.1f}" class="font-mono" font-size="11" fill="{accent}" letter-spacing="1.4">{esc(kicker)}</text>
    <text x="28" y="{y + 34:.1f}" class="font-sans" font-size="21" font-weight="700" fill="{PALETTE['text']}">{esc(title)}</text>
    <rect x="{pill_x:.1f}" y="{y - 2:.1f}" width="{pill_w:.1f}" height="24" rx="12" fill="{PALETTE['surface_alt']}" stroke="{PALETTE['border']}" />
    <text x="{pill_x + pill_w / 2:.1f}" y="{y + 14:.1f}" text-anchor="middle" class="font-mono" font-size="10.5" fill="{PALETTE['muted']}">{esc(right_pill)}</text>
    <line x1="28" y1="{y + 48:.1f}" x2="{CANVAS_WIDTH - 28}" y2="{y + 48:.1f}" stroke="{PALETTE['border']}" />
  </g>"""
    return svg, kicker + title + right_pill


# ---------------------------------------------------------------------------
# Card 1: header.svg
# ---------------------------------------------------------------------------

def render_header(data: dict[str, Any], icons: dict[str, Any], fonts: FontManager, static: bool) -> str:
    h = 282
    text_pool = [
        PROFILE["full_name"],
        f"@{PROFILE['username']}",
        "AI & Full-Stack Builder",
        PROFILE["location"],
        f"{PROFILE['college']} · B.Tech AI & ML ({PROFILE['graduation_year']})",
        "Public Repos",
        "Followers",
        "Stars Earned",
        "Yearly Contribs",
    ] + PROFILE["typewriter_roles"]

    # Avatar or monogram fallback
    avatar_uri = data.get("avatar_data_uri")
    cx, cy, r = 114, 141, 66
    if avatar_uri:
        avatar_el = f'<image href="{avatar_uri}" x="{cx - r}" y="{cy - r}" width="{r * 2}" height="{r * 2}" clip-path="url(#avatar-clip)" preserveAspectRatio="xMidYMid slice" />'
    else:
        avatar_el = (
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{PALETTE["surface_elevated"]}" />'
            f'<text x="{cx}" y="{cy + 12}" text-anchor="middle" class="font-sans" font-size="34" font-weight="700" fill="{PALETTE["tangerine"]}">BS</text>'
        )
        text_pool.append("BS")

    # Ring animation (CSS transform rotation around center)
    ring_cls = "" if static else ' class="spin-ring"'
    halo_cls = "" if static else ' class="pulse-halo"'

    # Typewriter roles
    tw_x = 248
    tw_y = 123
    roles = PROFILE["typewriter_roles"]
    if static:
        static_line = " · ".join(roles)
        static_line = fonts.fit_text(static_line, 600, "Fragment Mono", 400, 12.5)
        text_pool.append(static_line)
        typewriter_svg = (
            f'<text x="{tw_x}" y="{tw_y}" class="font-mono" font-size="12.5" fill="{PALETTE["butter"]}">{esc(static_line)}</text>'
        )
        tw_css = ""
    else:
        # 4 sequential CSS clip-path typewriter layers + synchronized cursor
        # Using Fragment Mono 14.5px -> exact monospace character widths
        role_blocks = []
        tw_css_parts = []
        for idx, role in enumerate(roles):
            n_chars = len(role)
            w_px = fonts.measure(role, "Fragment Mono", 400, 14.5)
            start_pct = idx * 25
            type_end = start_pct + 9
            hold_end = start_pct + 20
            erase_end = start_pct + 24
            anim_name = f"tw-{idx}"
            cur_anim = f"cur-{idx}"

            role_cls = f"tw-role tw-r{idx}" + (" rm-show" if idx == 0 else " rm-hide")
            role_blocks.append(
                f'<text x="{tw_x}" y="{tw_y}" class="font-mono {role_cls}" font-size="14.5" fill="{PALETTE["butter"]}">{esc(role)}</text>'
            )
            role_blocks.append(
                f'<rect x="{tw_x + 2:.1f}" y="{tw_y - 13}" width="2" height="16" rx="1" fill="{PALETTE["tangerine"]}" class="tw-cursor tw-c{idx}" />'
            )

            tw_css_parts.append(f"""
.tw-r{idx} {{
  opacity: {'1' if idx == 0 else '0'};
  animation: {anim_name} 16s steps({n_chars}, end) infinite;
}}
.tw-c{idx} {{
  opacity: 0;
  animation: {cur_anim} 16s steps({n_chars}, end) infinite;
}}
@keyframes {anim_name} {{
  0% {{ opacity: 0; clip-path: inset(0 100% 0 0); }}
  {start_pct}.01% {{ opacity: 1; clip-path: inset(0 100% 0 0); }}
  {type_end}% {{ opacity: 1; clip-path: inset(0 0% 0 0); }}
  {hold_end}% {{ opacity: 1; clip-path: inset(0 0% 0 0); }}
  {erase_end}% {{ opacity: 1; clip-path: inset(0 100% 0 0); }}
  {erase_end + 0.5}% {{ opacity: 0; clip-path: inset(0 100% 0 0); }}
  100% {{ opacity: 0; clip-path: inset(0 100% 0 0); }}
}}
@keyframes {cur_anim} {{
  0%, {start_pct}% {{ opacity: 0; transform: translateX(0px); }}
  {start_pct}.1% {{ opacity: 1; transform: translateX(0px); }}
  {type_end}% {{ opacity: 1; transform: translateX({w_px:.1f}px); }}
  {hold_end}% {{ opacity: 1; transform: translateX({w_px:.1f}px); }}
  {erase_end}% {{ opacity: 1; transform: translateX(0px); }}
  {erase_end + 0.5}%, 100% {{ opacity: 0; transform: translateX(0px); }}
}}""")
        typewriter_svg = "\n".join(role_blocks)
        tw_css = "\n".join(tw_css_parts)

    # Stats from live GitHub data (label cleanly if unavailable)
    u = data.get("user") or {}
    repos_val = str(u["public_repos"]) if u.get("public_repos") is not None else "N/A"
    followers_val = str(u["followers"]) if u.get("followers") is not None else "N/A"
    stars_val = str(data["total_stars"]) if data.get("total_stars") is not None else "N/A"
    contribs_val = str(data["contributions"]["total"]) if data.get("contributions", {}).get("total") is not None else "N/A"

    stat_cards = [
        ("Public Repos", repos_val, "repo", PALETTE["tangerine"]),
        ("Followers", followers_val, "users", PALETTE["sage"]),
        ("Stars Earned", stars_val, "star", PALETTE["butter"]),
        ("Yearly Contribs", contribs_val, "commit", PALETTE["blush"]),
    ]

    stat_svgs = []
    sx0 = 228
    sw = 146
    sgap = 12
    for i, (label, val, icon_key, accent) in enumerate(stat_cards):
        sx = sx0 + i * (sw + sgap)
        sy = 194
        text_pool.extend([label, val])
        stat_svgs.append(f"""
  <g>
    <rect x="{sx}" y="{sy}" width="{sw}" height="58" rx="10" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <rect x="{sx}" y="{sy}" width="3" height="58" rx="1.5" fill="{accent}" />
    {render_icon(icons, icon_key, sx + 14, sy + 12, 16, accent)}
    <text x="{sx + 38}" y="{sy + 25}" class="font-sans" font-size="18" font-weight="700" fill="{PALETTE['text']}">{esc(val)}</text>
    <text x="{sx + 14}" y="{sy + 45}" class="font-mono" font-size="10.5" fill="{PALETTE['muted']}">{esc(label)}</text>
  </g>""")

    loc_text = PROFILE["location"]
    edu_text = f"{PROFILE['college']} · B.Tech AI & ML ({PROFILE['graduation_year']})"
    name_fit = fonts.fit_text(PROFILE["full_name"], 615, "Bricolage Grotesque", 700, 26)
    text_pool.append(name_fit)

    defs_extra = f"""
    <clipPath id="avatar-clip">
      <circle cx="{cx}" cy="{cy}" r="{r}" />
    </clipPath>
    <linearGradient id="ring-grad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{PALETTE['tangerine']}" />
      <stop offset="35%" stop-color="{PALETTE['butter']}" />
      <stop offset="70%" stop-color="{PALETTE['sage']}" />
      <stop offset="100%" stop-color="{PALETTE['blush']}" />
    </linearGradient>
    <radialGradient id="top-glow" cx="15%" cy="20%" r="60%">
      <stop offset="0%" stop-color="{PALETTE['tangerine']}" stop-opacity="0.12" />
      <stop offset="100%" stop-color="{PALETTE['bg']}" stop-opacity="0" />
    </radialGradient>"""

    css = f"""
.spin-ring {{ transform-origin: {cx}px {cy}px; animation: spinRing 9s linear infinite; }}
.pulse-halo {{ transform-origin: {cx}px {cy}px; animation: pulseHalo 3.6s ease-in-out infinite; }}
.status-dot {{ animation: blinkDot 2.2s ease-in-out infinite; }}
@keyframes spinRing {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
@keyframes pulseHalo {{ 0%, 100% {{ opacity: 0.28; transform: scale(1); }} 50% {{ opacity: 0.65; transform: scale(1.04); }} }}
@keyframes blinkDot {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
{tw_css}
"""

    dot_cls = "" if static else ' class="status-dot"'
    body = f"""
  <rect x="1" y="1" width="{CANVAS_WIDTH - 2}" height="{h - 2}" rx="15" fill="url(#top-glow)" />
  <circle cx="{cx}" cy="{cy}" r="{r + 11}" fill="none" stroke="{PALETTE['tangerine']}" stroke-width="1" stroke-dasharray="4 6" opacity="0.38"{halo_cls} />
  <circle cx="{cx}" cy="{cy}" r="{r + 5}" fill="none" stroke="url(#ring-grad)" stroke-width="3.2" stroke-linecap="round" stroke-dasharray="330 90"{ring_cls} />
  {avatar_el}
  <circle cx="{cx + 48}" cy="{cy + 48}" r="9" fill="{PALETTE['bg']}" />
  <circle cx="{cx + 48}" cy="{cy + 48}" r="5.5" fill="{PALETTE['sage']}"{dot_cls} />

  <rect x="228" y="30" width="94" height="24" rx="12" fill="{PALETTE['surface_alt']}" stroke="{PALETTE['border']}" />
  <text x="275" y="46" text-anchor="middle" class="font-mono" font-size="11" fill="{PALETTE['tangerine']}">@subbu957</text>
  <rect x="330" y="30" width="186" height="24" rx="12" fill="{PALETTE['surface_alt']}" stroke="{PALETTE['border']}" />
  <circle cx="344" cy="42" r="3.5" fill="{PALETTE['sage']}"{dot_cls} />
  <text x="355" y="46" class="font-mono" font-size="10.5" fill="{PALETTE['muted']}">AI &amp; Full-Stack Builder</text>

  <text x="228" y="88" class="font-sans" font-size="26" font-weight="700" fill="{PALETTE['text']}">{esc(name_fit)}</text>

  <rect x="228" y="102" width="622" height="32" rx="8" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
  <text x="237" y="123" class="font-mono" font-size="14" fill="{PALETTE['tangerine']}">&gt;</text>
  {typewriter_svg}

  {render_icon(icons, "location", 228, 148, 15, PALETTE["blush"])}
  <text x="249" y="160" class="font-sans" font-size="13" fill="{PALETTE['muted']}">{esc(loc_text)}</text>
  {render_icon(icons, "school", 228, 169, 15, PALETTE["sage"])}
  <text x="249" y="181" class="font-sans" font-size="13" fill="{PALETTE['text']}">{esc(edu_text)}</text>

  {''.join(stat_svgs)}
"""
    return wrap_svg(CANVAS_WIDTH, h, body, css, "".join(text_pool), fonts, static, "Profile Header — Bhattaram Venkata Sai Subrahmanyam", defs_extra)


# ---------------------------------------------------------------------------
# Card 2: about.svg (Animated Chat-Style Interface)
# ---------------------------------------------------------------------------

def render_about(icons: dict[str, Any], fonts: FontManager, static: bool) -> str:
    h = 486
    text_pool = ["ABOUT ME", "subbu957@nellore — about.chat", "interactive session"]

    messages = [
        {
            "sender": "prompt",
            "text": "Who are you and what are you studying?",
            "accent": PALETTE["tangerine"],
        },
        {
            "sender": "reply",
            "lines": [
                "I'm Bhattaram Venkata Sai Subrahmanyam — an aspiring Full-Stack Developer & AI Engineer.",
                "Pursuing B.Tech in Artificial Intelligence & Machine Learning at Narayana Engineering College (Class of 2027).",
            ],
            "accent": PALETTE["butter"],
        },
        {
            "sender": "prompt",
            "text": "What domains and internships have shaped your experience?",
            "accent": PALETTE["tangerine"],
        },
        {
            "sender": "reply",
            "lines": [
                "• Codec Technologies — Python Developer Intern: Python development and practical programming.",
                "• Codveda Technologies — Machine Learning Intern: Machine Learning, data preprocessing & ML implementation.",
                "Focused on Generative AI, Large Language Models, Agentic AI workflows, APIs, and responsive web apps.",
            ],
            "accent": PALETTE["sage"],
        },
        {
            "sender": "prompt",
            "text": "What is your engineering goal?",
            "accent": PALETTE["tangerine"],
        },
        {
            "sender": "reply",
            "lines": [
                "To architect intelligent, production-grade AI agents and clean full-stack applications that turn research into everyday impact.",
            ],
            "accent": PALETTE["blush"],
        },
    ]

    y = 70
    bubbles_svg = []
    css_parts = [
        ".typing-dot { animation: typingBounce 1.4s ease-in-out infinite; }",
        ".td-2 { animation-delay: 0.2s; }",
        ".td-3 { animation-delay: 0.4s; }",
        "@keyframes typingBounce { 0%, 60%, 100% { opacity: 0.35; transform: translateY(0px); } 30% { opacity: 1; transform: translateY(-2px); } }",
    ]

    for idx, msg in enumerate(messages):
        delay = idx * 0.25
        anim_cls = "" if static else f' class="chat-msg rm-show" style="animation-delay: {delay:.2f}s"'
        if msg["sender"] == "prompt":
            tw = fonts.measure(msg["text"], "Bricolage Grotesque", 600, 13)
            bw = min(560, tw + 34)
            bx = CANVAS_WIDTH - 28 - bw
            bh = 34
            text_pool.append(msg["text"])
            bubbles_svg.append(f"""
  <g{anim_cls}>
    <rect x="{bx:.1f}" y="{y}" width="{bw:.1f}" height="{bh}" rx="12" fill="#231B16" stroke="{PALETTE['tangerine']}" stroke-opacity="0.55" />
    <text x="{bx + 16:.1f}" y="{y + 21.5}" class="font-sans" font-size="13" font-weight="600" fill="{PALETTE['text']}">{esc(msg['text'])}</text>
  </g>""")
            y += bh + 10
        else:
            wrapped: list[str] = []
            for raw_line in msg["lines"]:
                wrapped.extend(fonts.wrap_text(raw_line, 748, "Bricolage Grotesque", 400, 12.8))
            bh = 20 + len(wrapped) * 19
            bx = 28
            bw = 788
            text_lines_svg = []
            for li, line in enumerate(wrapped):
                text_pool.append(line)
                text_lines_svg.append(
                    f'<text x="{bx + 20}" y="{y + 22 + li * 19}" class="font-sans" font-size="12.8" fill="{PALETTE["text"]}">{esc(line)}</text>'
                )
            bubbles_svg.append(f"""
  <g{anim_cls}>
    <rect x="{bx}" y="{y}" width="{bw}" height="{bh}" rx="12" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <rect x="{bx}" y="{y + 8}" width="3" height="{bh - 16}" rx="1.5" fill="{msg['accent']}" />
    {''.join(text_lines_svg)}
  </g>""")
            y += bh + 12

    if not static:
        css_parts.append(
            ".chat-msg { opacity: 0; animation: chatIn 0.6s ease-out forwards; }\n"
            "@keyframes chatIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0px); } }"
        )

    dot_cls1 = "" if static else ' class="typing-dot"'
    dot_cls2 = "" if static else ' class="typing-dot td-2"'
    dot_cls3 = "" if static else ' class="typing-dot td-3"'
    h = y + 46

    # Chat chrome header
    body = f"""
  <rect x="1" y="1" width="{CANVAS_WIDTH - 2}" height="48" rx="15" fill="{PALETTE['surface']}" />
  <rect x="1" y="34" width="{CANVAS_WIDTH - 2}" height="16" fill="{PALETTE['surface']}" />
  <line x1="1" y1="50" x2="{CANVAS_WIDTH - 1}" y2="50" stroke="{PALETTE['border']}" />
  <circle cx="32" cy="25" r="5.5" fill="{PALETTE['blush']}" />
  <circle cx="50" cy="25" r="5.5" fill="{PALETTE['butter']}" />
  <circle cx="68" cy="25" r="5.5" fill="{PALETTE['sage']}" />
  <text x="90" y="29" class="font-mono" font-size="12" fill="{PALETTE['text']}">subbu957@nellore — about.chat</text>
  <rect x="704" y="13" width="148" height="24" rx="12" fill="{PALETTE['surface_alt']}" stroke="{PALETTE['border']}" />
  <circle cx="718" cy="25" r="3.5" fill="{PALETTE['sage']}" />
  <text x="729" y="29" class="font-mono" font-size="10.5" fill="{PALETTE['muted']}">interactive session</text>

  {''.join(bubbles_svg)}

  <rect x="28" y="{h - 44}" width="84" height="24" rx="12" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
  <circle cx="54" cy="{h - 32}" r="3" fill="{PALETTE['tangerine']}"{dot_cls1} />
  <circle cx="69" cy="{h - 32}" r="3" fill="{PALETTE['butter']}"{dot_cls2} />
  <circle cx="84" cy="{h - 32}" r="3" fill="{PALETTE['sage']}"{dot_cls3} />
"""
    return wrap_svg(CANVAS_WIDTH, h, body, "\n".join(css_parts), "".join(text_pool), fonts, static, "About Me — Chat Interface")


# ---------------------------------------------------------------------------
# Card 3: tech-stack.svg
# ---------------------------------------------------------------------------

def render_tech_stack(icons: dict[str, Any], fonts: FontManager, static: bool) -> str:
    h = 416
    hdr_svg, hdr_txt = section_header("CAPABILITIES", "Animated Tech Stack & Skills", "17 Core Skills", static=static)
    text_pool = [hdr_txt]

    col_w = 264
    col_gap = 16
    x0 = 28
    y0 = 96

    cards_svg = []
    for ci, group in enumerate(SKILL_GROUPS):
        cx = x0 + ci * (col_w + col_gap)
        ch = 294
        accent = group["accent"]
        text_pool.append(group["title"])
        cards_svg.append(f"""
  <g>
    <rect x="{cx}" y="{y0}" width="{col_w}" height="{ch}" rx="12" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <rect x="{cx}" y="{y0}" width="{col_w}" height="3" rx="1.5" fill="{accent}" />
    <text x="{cx + 16}" y="{y0 + 28}" class="font-sans" font-size="15" font-weight="700" fill="{PALETTE['text']}">{esc(group['title'])}</text>
    <line x1="{cx + 16}" y1="{y0 + 40}" x2="{cx + col_w - 16}" y2="{y0 + 40}" stroke="{PALETTE['border']}" />""")

        sy = y0 + 52
        for si, (skill_name, icon_key) in enumerate(group["skills"]):
            text_pool.append(skill_name)
            label_fit = fonts.fit_text(skill_name, col_w - 74, "Bricolage Grotesque", 600, 12.5)
            delay = (ci * 0.18) + (si * 0.12)
            dot_cls = "" if static else f' class="skill-pulse" style="animation-delay: {delay:.2f}s"'
            cards_svg.append(f"""
    <rect x="{cx + 14}" y="{sy}" width="{col_w - 28}" height="30" rx="8" fill="{PALETTE['surface_alt']}" stroke="{PALETTE['border']}" />
    {render_icon(icons, icon_key, cx + 24, sy + 6, 17, accent)}
    <text x="{cx + 49}" y="{sy + 19.5}" class="font-sans" font-size="12.5" font-weight="600" fill="{PALETTE['text']}">{esc(label_fit)}</text>
    <circle cx="{cx + col_w - 26}" cy="{sy + 15}" r="2.6" fill="{accent}" opacity="0.75"{dot_cls} />""")
            sy += 34
        cards_svg.append("  </g>")

    css = """
.pulse-dot { animation: pulseDot 2.4s ease-in-out infinite; }
.skill-pulse { animation: skillPulse 2.8s ease-in-out infinite; }
@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
@keyframes skillPulse { 0%, 100% { opacity: 0.35; transform: scale(0.95); } 50% { opacity: 1; transform: scale(1.25); } }
"""
    body = hdr_svg + "\n".join(cards_svg)
    return wrap_svg(CANVAS_WIDTH, h, body, css, "".join(text_pool), fonts, static, "Animated Tech Stack & Skills")


# ---------------------------------------------------------------------------
# Card 4: github-stats.svg
# ---------------------------------------------------------------------------

def render_github_stats(data: dict[str, Any], icons: dict[str, Any], fonts: FontManager, static: bool) -> str:
    h = 330
    source_tag = f"Source: GitHub {data.get('source', 'API').upper()}"
    hdr_svg, hdr_txt = section_header("ANALYTICS", "GitHub Statistics & Languages", source_tag, accent=PALETTE["butter"], static=static)
    text_pool = [hdr_txt, "Most-Used Languages"]

    u = data.get("user") or {}
    c_total = data.get("contributions", {}).get("total")
    metrics = [
        ("Total Repositories", str(u["public_repos"]) if u.get("public_repos") is not None else "Unavailable", "repo", PALETTE["tangerine"]),
        ("Followers", str(u["followers"]) if u.get("followers") is not None else "Unavailable", "users", PALETTE["sage"]),
        ("Total Stars", str(data["total_stars"]) if data.get("total_stars") is not None else "Unavailable", "star", PALETTE["butter"]),
        ("12-Mo Contributions", str(c_total) if c_total is not None else "Unavailable", "commit", PALETTE["blush"]),
    ]

    tiles = []
    mx0, my0 = 28, 96
    mw, mh, mgap = 188, 96, 14
    for idx, (label, val, icon_key, accent) in enumerate(metrics):
        col, row = idx % 2, idx // 2
        tx = mx0 + col * (mw + mgap)
        ty = my0 + row * (mh + mgap)
        text_pool.extend([label, val])
        val_size = "28" if len(val) <= 6 else "17"
        tiles.append(f"""
  <g>
    <rect x="{tx}" y="{ty}" width="{mw}" height="{mh}" rx="12" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <rect x="{tx + 14}" y="{ty + 14}" width="28" height="28" rx="8" fill="{PALETTE['surface_alt']}" stroke="{PALETTE['border']}" />
    {render_icon(icons, icon_key, tx + 20, ty + 20, 16, accent)}
    <text x="{tx + 14}" y="{ty + 66}" class="font-sans" font-size="{val_size}" font-weight="700" fill="{PALETTE['text']}">{esc(val)}</text>
    <text x="{tx + 14}" y="{ty + 84}" class="font-mono" font-size="10.5" fill="{PALETTE['muted']}">{esc(label)}</text>
  </g>""")

    # Right Language Breakdown Panel
    lx, ly, lw, lh = 434, 96, 418, 206
    langs = data.get("languages") or []
    lang_svg = [f"""
  <g>
    <rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" rx="12" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <text x="{lx + 18}" y="{ly + 28}" class="font-sans" font-size="15" font-weight="700" fill="{PALETTE['text']}">Most-Used Languages</text>
    <text x="{lx + lw - 18}" y="{ly + 28}" text-anchor="end" class="font-mono" font-size="10.5" fill="{PALETTE['muted']}">Across Public Repos</text>"""]

    if langs:
        # Stacked bar
        bar_x, bar_y, bar_w = lx + 18, ly + 42, lw - 36
        lang_svg.append(f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="10" rx="5" fill="{PALETTE["surface_alt"]}" />')
        cur_x = float(bar_x)
        total_pct = sum(l["pct"] for l in langs) or 100.0
        for li, lang in enumerate(langs):
            seg_w = (lang["pct"] / total_pct) * bar_w
            if li == len(langs) - 1:
                seg_w = (bar_x + bar_w) - cur_x
            rx_attr = ' rx="5"' if len(langs) == 1 else ""
            lang_svg.append(f'<rect x="{cur_x:.2f}" y="{bar_y}" width="{max(2.0, seg_w):.2f}" height="10"{rx_attr} fill="{lang["color"]}" />')
            cur_x += seg_w

        # Rows
        ry = ly + 72
        for li, lang in enumerate(langs[:5]):
            text_pool.extend([lang["name"], f"{lang['pct']:.1f}%"])
            fill_w = max(4.0, (lang["pct"] / 100.0) * (lw - 190))
            bar_cls = "" if static else f' class="bar-grow" style="animation-delay: {li * 0.12:.2f}s"'
            lang_svg.append(f"""
    <circle cx="{lx + 24}" cy="{ry + 5}" r="4.5" fill="{lang['color']}" />
    <text x="{lx + 36}" y="{ry + 9}" class="font-sans" font-size="12.5" font-weight="600" fill="{PALETTE['text']}">{esc(lang['name'])}</text>
    <rect x="{lx + 152}" y="{ry + 1}" width="{lw - 216}" height="8" rx="4" fill="{PALETTE['surface_alt']}" />
    <rect x="{lx + 152}" y="{ry + 1}" width="{fill_w:.1f}" height="8" rx="4" fill="{lang['color']}"{bar_cls} />
    <text x="{lx + lw - 18}" y="{ry + 9}" text-anchor="end" class="font-mono" font-size="11" fill="{PALETTE['muted']}">{lang['pct']:.1f}%</text>""")
            ry += 26
    else:
        msg = "Language breakdown unavailable (API offline)"
        text_pool.append(msg)
        lang_svg.append(
            f'<text x="{lx + lw / 2:.1f}" y="{ly + 115}" text-anchor="middle" class="font-mono" font-size="12" fill="{PALETTE["muted"]}">{esc(msg)}</text>'
        )

    lang_svg.append("  </g>")

    css = """
.pulse-dot { animation: pulseDot 2.4s ease-in-out infinite; }
.bar-grow { transform-origin: left center; animation: barGrow 1.1s ease-out both; }
@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
@keyframes barGrow { from { transform: scaleX(0); } to { transform: scaleX(1); } }
"""
    body = hdr_svg + "\n".join(tiles) + "\n".join(lang_svg)
    return wrap_svg(CANVAS_WIDTH, h, body, css, "".join(text_pool), fonts, static, "GitHub Statistics & Most-Used Languages")


# ---------------------------------------------------------------------------
# Card 5: streak.svg
# ---------------------------------------------------------------------------

def render_streak(data: dict[str, Any], icons: dict[str, Any], fonts: FontManager, static: bool) -> str:
    h = 224
    st = data.get("streaks") or {}
    avail = bool(st.get("available"))
    win_label = (
        f"{format_month_day(st.get('window_start'))} – {format_month_day(st.get('window_end'))}"
        if avail else "Unavailable"
    )
    hdr_svg, hdr_txt = section_header("CONSISTENCY", "Contribution Streak", win_label, accent=PALETTE["tangerine"], static=static)
    text_pool = [hdr_txt, "Total Contributions", "Current Streak", "Longest Streak", "days", "day"]

    total_str = str(st["total"]) if avail and st.get("total") is not None else "N/A"
    cur_val = st.get("current") if avail else None
    long_val = st.get("longest") if avail else None

    cur_str = str(cur_val) if cur_val is not None else "N/A"
    long_str = str(long_val) if long_val is not None else "N/A"

    cur_range = (
        f"{format_month_day(st.get('current_start'))} – {format_month_day(st.get('current_end'))}"
        if avail and cur_val and cur_val > 0
        else ("No active streak today" if avail else "Unavailable")
    )
    long_range = (
        f"{format_month_day(st.get('longest_start'))} – {format_month_day(st.get('longest_end'))}"
        if avail and long_val and long_val > 0
        else ("No streak recorded" if avail else "Unavailable")
    )

    col_w = 264
    col_gap = 16
    x0 = 28
    y0 = 96
    ch = 104

    # Progress ring geometry
    ring_r = 31
    circ = 2 * math.pi * ring_r
    cur_ratio = min(1.0, (cur_val / max(1, long_val or 1))) if (avail and cur_val is not None) else 0.0
    cur_dash = circ * max(0.08, cur_ratio) if (avail and cur_val and cur_val > 0) else 0.0
    long_dash = circ * 0.85 if (avail and long_val and long_val > 0) else 0.0

    cards = [
        ("Total Contributions", total_str, win_label, PALETTE["sage"], None, "commit"),
        ("Current Streak", f"{cur_str}d" if cur_val is not None else "N/A", cur_range, PALETTE["tangerine"], cur_dash, "flame"),
        ("Longest Streak", f"{long_str}d" if long_val is not None else "N/A", long_range, PALETTE["butter"], long_dash, "trophy"),
    ]

    cards_svg = []
    for idx, (label, val_txt, sub_txt, accent, dash_len, icon_key) in enumerate(cards):
        cx = x0 + idx * (col_w + col_gap)
        text_pool.extend([label, val_txt, sub_txt])
        if dash_len is not None:
            ring_cx = cx + 52
            ring_cy = y0 + 52
            anim_cls = "" if static else ' class="ring-draw"'
            cards_svg.append(f"""
  <g>
    <rect x="{cx}" y="{y0}" width="{col_w}" height="{ch}" rx="12" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <circle cx="{ring_cx}" cy="{ring_cy}" r="{ring_r}" fill="none" stroke="{PALETTE['surface_alt']}" stroke-width="5" />
    <circle cx="{ring_cx}" cy="{ring_cy}" r="{ring_r}" fill="none" stroke="{accent}" stroke-width="5" stroke-linecap="round"
            stroke-dasharray="{dash_len:.1f} {circ:.1f}" transform="rotate(-90 {ring_cx} {ring_cy})"{anim_cls} />
    {render_icon(icons, icon_key, ring_cx - 8, ring_cy - 22, 16, accent)}
    <text x="{ring_cx}" y="{ring_cy + 14}" text-anchor="middle" class="font-sans" font-size="16" font-weight="700" fill="{PALETTE['text']}">{esc(val_txt)}</text>
    <text x="{cx + 98}" y="{y0 + 44}" class="font-sans" font-size="14" font-weight="700" fill="{PALETTE['text']}">{esc(label)}</text>
    <text x="{cx + 98}" y="{y0 + 66}" class="font-mono" font-size="10.5" fill="{PALETTE['muted']}">{esc(sub_txt)}</text>
  </g>""")
        else:
            cards_svg.append(f"""
  <g>
    <rect x="{cx}" y="{y0}" width="{col_w}" height="{ch}" rx="12" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <rect x="{cx + 16}" y="{y0 + 16}" width="32" height="32" rx="9" fill="{PALETTE['surface_alt']}" stroke="{PALETTE['border']}" />
    {render_icon(icons, icon_key, cx + 24, y0 + 24, 16, accent)}
    <text x="{cx + 60}" y="{y0 + 38}" class="font-sans" font-size="24" font-weight="700" fill="{PALETTE['text']}">{esc(val_txt)}</text>
    <text x="{cx + 16}" y="{y0 + 68}" class="font-sans" font-size="13.5" font-weight="600" fill="{PALETTE['text']}">{esc(label)}</text>
    <text x="{cx + 16}" y="{y0 + 88}" class="font-mono" font-size="10.5" fill="{PALETTE['muted']}">{esc(sub_txt)}</text>
  </g>""")

    css = f"""
.pulse-dot {{ animation: pulseDot 2.4s ease-in-out infinite; }}
.ring-draw {{ animation: ringFade 1.2s ease-out both; }}
@keyframes pulseDot {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
@keyframes ringFade {{ from {{ stroke-dashoffset: {circ:.1f}; }} to {{ stroke-dashoffset: 0; }} }}
"""
    body = hdr_svg + "\n".join(cards_svg)
    return wrap_svg(CANVAS_WIDTH, h, body, css, "".join(text_pool), fonts, static, "Contribution Streak Statistics")


# ---------------------------------------------------------------------------
# Card 6: contributions.svg (Heatmap Calendar)
# ---------------------------------------------------------------------------

def render_contributions(data: dict[str, Any], icons: dict[str, Any], fonts: FontManager, static: bool) -> str:
    h = 248
    days = data.get("contributions", {}).get("days") or []
    total = data.get("contributions", {}).get("total")
    pill = f"{total} contributions" if total is not None else "Unavailable"
    hdr_svg, hdr_txt = section_header("ACTIVITY MAP", "Contribution Calendar", pill, accent=PALETTE["tangerine"], static=static)
    text_pool = [hdr_txt, "Mon", "Wed", "Fri", "Less", "More"]

    if not days:
        msg = "Contribution calendar unavailable (GitHub data could not be reached)"
        text_pool.append(msg)
        body = hdr_svg + f'<text x="{CANVAS_WIDTH / 2}" y="165" text-anchor="middle" class="font-mono" font-size="12" fill="{PALETTE["muted"]}">{esc(msg)}</text>'
        return wrap_svg(CANVAS_WIDTH, h, body, "", "".join(text_pool), fonts, static, "Contribution Calendar")

    # Organize days into week columns starting on Sunday (weekday sun=0 .. sat=6)
    first_dt = dt.date.fromisoformat(days[0]["date"])
    sun_offset = (first_dt.weekday() + 1) % 7
    grid_cells = ([None] * sun_offset) + days
    weeks = [grid_cells[i:i + 7] for i in range(0, len(grid_cells), 7)]
    if len(weeks) > 53:
        weeks = weeks[-53:]

    cell = 11.5
    gap = 3.2
    step = cell + gap
    grid_x0 = 62.0
    grid_y0 = 114.0

    # Weekday labels
    wday_svg = []
    for row_idx, wlabel in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        wday_svg.append(
            f'<text x="52" y="{grid_y0 + row_idx * step + 9:.1f}" text-anchor="end" class="font-mono" font-size="9.5" fill="{PALETTE["muted"]}">{wlabel}</text>'
        )

    # Month labels + cells
    month_svg = []
    cells_svg = []
    last_month = None
    last_label_x = -999.0

    for wi, wk in enumerate(weeks):
        wx = grid_x0 + wi * step
        # Find first valid day in this week to label month transitions
        first_valid = next((d for d in wk if d is not None), None)
        if first_valid:
            m_dt = dt.date.fromisoformat(first_valid["date"])
            m_key = (m_dt.year, m_dt.month)
            if m_key != last_month and (wx - last_label_x) >= 34:
                m_str = m_dt.strftime("%b")
                text_pool.append(m_str)
                month_svg.append(
                    f'<text x="{wx:.1f}" y="{grid_y0 - 8:.1f}" class="font-mono" font-size="10" fill="{PALETTE["muted"]}">{m_str}</text>'
                )
                last_month = m_key
                last_label_x = wx

        delay = (wi % 18) * 0.06
        for di, day in enumerate(wk):
            if day is None:
                continue
            cy = grid_y0 + di * step
            lvl = max(0, min(4, int(day.get("level", 0))))
            fill = HEATMAP_COLORS[lvl]
            cls = ""
            style = ""
            if not static and lvl > 0:
                cls = ' class="cell-pop"'
                style = f' style="animation-delay: {delay:.2f}s"'
            cells_svg.append(
                f'<rect x="{wx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}"{cls}{style}><title>{esc(day["date"])}: {day["count"]} contributions</title></rect>'
            )

    # Legend
    leg_x = CANVAS_WIDTH - 154
    leg_y = h - 24
    legend_svg = [
        f'<text x="{leg_x - 36}" y="{leg_y + 9}" class="font-mono" font-size="10" fill="{PALETTE["muted"]}">Less</text>'
    ]
    for li, col in enumerate(HEATMAP_COLORS):
        legend_svg.append(f'<rect x="{leg_x + li * 15}" y="{leg_y}" width="11" height="11" rx="2.5" fill="{col}" />')
    legend_svg.append(f'<text x="{leg_x + 82}" y="{leg_y + 9}" class="font-mono" font-size="10" fill="{PALETTE["muted"]}">More</text>')

    css = """
.pulse-dot { animation: pulseDot 2.4s ease-in-out infinite; }
.cell-pop { animation: cellPop 3.2s ease-in-out infinite; }
@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
@keyframes cellPop { 0%, 100% { opacity: 0.88; } 50% { opacity: 1; } }
"""
    body = hdr_svg + "\n".join(wday_svg) + "\n".join(month_svg) + "\n".join(cells_svg) + "\n".join(legend_svg)
    return wrap_svg(CANVAS_WIDTH, h, body, css, "".join(text_pool), fonts, static, "GitHub Contribution Calendar")


# ---------------------------------------------------------------------------
# Card 7: activity.svg (Recent GitHub Activity)
# ---------------------------------------------------------------------------

def render_activity(data: dict[str, Any], icons: dict[str, Any], fonts: FontManager, static: bool) -> str:
    events = data.get("events") or []
    rows = events[:5]
    h = max(210, 108 + max(1, len(rows)) * 42)
    hdr_svg, hdr_txt = section_header(
        "TIMELINE",
        "Recent GitHub Activity",
        f"{len(rows)} Recent Events" if rows else "No Public Events",
        accent=PALETTE["sage"],
        static=static,
    )
    text_pool = [hdr_txt]

    if not rows:
        msg = "Recent public GitHub events are currently unavailable."
        text_pool.append(msg)
        body = hdr_svg + f'<text x="{CANVAS_WIDTH / 2}" y="150" text-anchor="middle" class="font-mono" font-size="12" fill="{PALETTE["muted"]}">{esc(msg)}</text>'
        return wrap_svg(CANVAS_WIDTH, h, body, "", "".join(text_pool), fonts, static, "Recent GitHub Activity")

    rail_x = 46
    top_y = 104
    bot_y = top_y + (len(rows) - 1) * 42 + 12
    items_svg = [f'<line x1="{rail_x}" y1="{top_y + 10}" x2="{rail_x}" y2="{bot_y}" stroke="{PALETTE["border_soft"]}" stroke-width="2" />']

    accent_cycle = [PALETTE["sage"], PALETTE["tangerine"], PALETTE["butter"], PALETTE["blush"], PALETTE["sage"]]
    for idx, ev in enumerate(rows):
        ry = top_y + idx * 42
        accent = accent_cycle[idx % len(accent_cycle)]
        repo = ev.get("repo", "")
        summary = ev.get("summary", "GitHub activity")
        date_str = format_date_short(ev.get("date"))
        text_pool.extend([summary, repo, date_str])

        line_txt = fonts.fit_text(f"{summary} · {repo}", 630, "Bricolage Grotesque", 600, 13)
        text_pool.append(line_txt)

        node_cls = "" if static else f' class="act-node" style="animation-delay: {idx * 0.2:.2f}s"'
        items_svg.append(f"""
  <g>
    <circle cx="{rail_x}" cy="{ry + 16}" r="5.5" fill="{PALETTE['bg']}" stroke="{accent}" stroke-width="2.5"{node_cls} />
    <rect x="68" y="{ry}" width="784" height="34" rx="9" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <text x="84" y="{ry + 21}" class="font-sans" font-size="13" font-weight="600" fill="{PALETTE['text']}">{esc(line_txt)}</text>
    <text x="836" y="{ry + 21}" text-anchor="end" class="font-mono" font-size="11" fill="{PALETTE['muted']}">{esc(date_str)}</text>
  </g>""")

    css = """
.pulse-dot { animation: pulseDot 2.4s ease-in-out infinite; }
.act-node { animation: nodePulse 2.6s ease-in-out infinite; }
@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
@keyframes nodePulse { 0%, 100% { stroke-opacity: 0.55; } 50% { stroke-opacity: 1; } }
"""
    body = hdr_svg + "\n".join(items_svg)
    return wrap_svg(CANVAS_WIDTH, h, body, css, "".join(text_pool), fonts, static, "Recent GitHub Activity")


# ---------------------------------------------------------------------------
# Card 8: achievements.svg
# ---------------------------------------------------------------------------

def render_achievements(data: dict[str, Any], icons: dict[str, Any], fonts: FontManager, static: bool) -> str:
    h = 256
    badges = data.get("achievements") or []
    checked = bool(data.get("achievements_checked"))
    pill = f"{len(badges)} Public Badges" if badges else ("0 Public Badges" if checked else "Badges Unavailable")
    hdr_svg, hdr_txt = section_header("RECOGNITION", "Achievements & GitHub Milestones", pill, accent=PALETTE["butter"], static=static)
    text_pool = [hdr_txt]

    u = data.get("user") or {}
    c_total = data.get("contributions", {}).get("total")
    joined = format_date_short(u.get("created_at")) if u.get("created_at") else "Unavailable"

    items_svg = []
    if badges:
        # Render actual verified GitHub achievement badges
        cols = min(4, len(badges))
        cw = (CANVAS_WIDTH - 56 - (cols - 1) * 14) / cols
        for idx, bname in enumerate(badges[:4]):
            bx = 28 + idx * (cw + 14)
            by = 96
            accent = [PALETTE["butter"], PALETTE["tangerine"], PALETTE["sage"], PALETTE["blush"]][idx % 4]
            text_pool.extend([bname, "Verified Badge"])
            b_fit = fonts.fit_text(bname, cw - 24, "Bricolage Grotesque", 700, 14)
            items_svg.append(f"""
  <g>
    <rect x="{bx:.1f}" y="{by}" width="{cw:.1f}" height="104" rx="12" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    {render_icon(icons, "trophy", bx + cw / 2 - 12, by + 18, 24, accent)}
    <text x="{bx + cw / 2:.1f}" y="{by + 66}" text-anchor="middle" class="font-sans" font-size="14" font-weight="700" fill="{PALETTE['text']}">{esc(b_fit)}</text>
    <text x="{bx + cw / 2:.1f}" y="{by + 86}" text-anchor="middle" class="font-mono" font-size="10.5" fill="{accent}">Verified GitHub Badge</text>
  </g>""")
    else:
        # Show verified GitHub milestones honestly + explicit badge availability status
        milestones = [
            ("Member Since", joined, "calendar" if "calendar" in icons else "users", PALETTE["blush"]),
            ("Repositories", f"{u['public_repos']} Public" if u.get("public_repos") is not None else "Unavailable", "repo", PALETTE["tangerine"]),
            ("Stars Earned", f"{data['total_stars']} Stars" if data.get("total_stars") is not None else "Unavailable", "star", PALETTE["butter"]),
            ("Contributions", f"{c_total} / yr" if c_total is not None else "Unavailable", "flame", PALETTE["sage"]),
        ]
        cw = 195
        gap = 14
        for idx, (title, val, icon_key, accent) in enumerate(milestones):
            bx = 28 + idx * (cw + gap)
            by = 96
            text_pool.extend([title, val])
            ring_cls = "" if static else f' class="badge-glow" style="animation-delay: {idx * 0.25:.2f}s"'
            items_svg.append(f"""
  <g>
    <rect x="{bx}" y="{by}" width="{cw}" height="102" rx="12" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <circle cx="{bx + 36}" cy="{by + 36}" r="18" fill="{PALETTE['surface_alt']}" stroke="{accent}" stroke-width="1.6"{ring_cls} />
    {render_icon(icons, icon_key, bx + 27, by + 27, 18, accent)}
    <text x="{bx + 16}" y="{by + 74}" class="font-sans" font-size="16" font-weight="700" fill="{PALETTE['text']}">{esc(val)}</text>
    <text x="{bx + 16}" y="{by + 91}" class="font-mono" font-size="10.5" fill="{PALETTE['muted']}">{esc(title)}</text>
  </g>""")

    status_note = (
        f"GitHub Achievement Badges: {', '.join(badges)}"
        if badges
        else "GitHub Achievement Badges: None publicly unlocked yet (live-verified on github.com/subbu957)"
    )
    text_pool.append(status_note)
    items_svg.append(f"""
  <rect x="28" y="210" width="824" height="28" rx="8" fill="{PALETTE['surface_alt']}" stroke="{PALETTE['border']}" />
  <text x="44" y="228" class="font-mono" font-size="11" fill="{PALETTE['muted']}">{esc(status_note)}</text>""")

    css = """
.pulse-dot { animation: pulseDot 2.4s ease-in-out infinite; }
.badge-glow { animation: badgeGlow 3s ease-in-out infinite; }
@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
@keyframes badgeGlow { 0%, 100% { stroke-opacity: 0.45; } 50% { stroke-opacity: 1; } }
"""
    body = hdr_svg + "\n".join(items_svg)
    return wrap_svg(CANVAS_WIDTH, h, body, css, "".join(text_pool), fonts, static, "GitHub Achievements & Milestones")


# ---------------------------------------------------------------------------
# Card 9: coding-platforms.svg
# ---------------------------------------------------------------------------

def render_coding_platforms(icons: dict[str, Any], fonts: FontManager, static: bool) -> str:
    h = 224
    hdr_svg, hdr_txt = section_header(
        "PROBLEM SOLVING",
        "Competitive Programming",
        "Verified Data Only",
        accent=PALETTE["sage"],
        static=static,
    )
    text_pool = [hdr_txt]

    cw = 195
    gap = 14
    y0 = 96
    cards_svg = []
    for idx, plat in enumerate(CODING_PLATFORMS):
        px = 28 + idx * (cw + gap)
        handle = os.environ.get(plat["env"], "").strip()
        status = f"@{handle} · Stats unavailable" if handle else "Stats unavailable"
        sub = "Handle linked (API off)" if handle else "Handle not linked"
        text_pool.extend([plat["name"], status, sub])
        dot_cls = "" if static else f' class="pulse-dot" style="animation-delay: {idx * 0.2:.2f}s"'
        cards_svg.append(f"""
  <g>
    <rect x="{px}" y="{y0}" width="{cw}" height="104" rx="12" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <rect x="{px}" y="{y0}" width="{cw}" height="3" rx="1.5" fill="{plat['accent']}" />
    <rect x="{px + 14}" y="{y0 + 16}" width="32" height="32" rx="8" fill="{PALETTE['surface_alt']}" stroke="{PALETTE['border']}" />
    {render_icon(icons, plat['key'], px + 21, y0 + 23, 18, plat['accent'])}
    <circle cx="{px + cw - 20}" cy="{y0 + 24}" r="3" fill="{plat['accent']}"{dot_cls} />
    <text x="{px + 14}" y="{y0 + 68}" class="font-sans" font-size="15" font-weight="700" fill="{PALETTE['text']}">{esc(plat['name'])}</text>
    <text x="{px + 14}" y="{y0 + 86}" class="font-mono" font-size="10.5" fill="{PALETTE['muted']}">{esc(status)}</text>
  </g>""")

    css = """
.pulse-dot { animation: pulseDot 2.4s ease-in-out infinite; }
@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
"""
    body = hdr_svg + "\n".join(cards_svg)
    return wrap_svg(CANVAS_WIDTH, h, body, css, "".join(text_pool), fonts, static, "Competitive Programming Platforms")


# ---------------------------------------------------------------------------
# Card 10: projects.svg
# ---------------------------------------------------------------------------

def render_projects(data: dict[str, Any], icons: dict[str, Any], fonts: FontManager, static: bool) -> str:
    h = 508
    hdr_svg, hdr_txt = section_header("PORTFOLIO", "Featured Projects", "4 Selected Projects", accent=PALETTE["tangerine"], static=static)
    text_pool = [hdr_txt]

    repos_map = data.get("repos") or {}
    cw = 404
    ch = 188
    gap = 16
    x0 = 28
    y0 = 96

    cards_svg = []
    for idx, proj in enumerate(FEATURED_PROJECTS):
        col = idx % 2
        row = idx // 2
        px = x0 + col * (cw + gap)
        py = y0 + row * (ch + gap)
        accent = proj["accent"]

        repo_info = repos_map.get(proj["repo_name"]) if proj["repo_name"] else None
        if repo_info:
            status_badge = f"★ {repo_info['stars']} · {repo_info['name']}"
            badge_color = PALETTE["sage"]
        else:
            status_badge = proj["tag"]
            badge_color = PALETTE["muted"]

        title_lines = fonts.wrap_text(proj["name"], cw - 36, "Bricolage Grotesque", 700, 15, max_lines=2)
        desc_lines = fonts.wrap_text(proj["description"], cw - 36, "Bricolage Grotesque", 400, 12.2, max_lines=2)
        text_pool.extend(title_lines + desc_lines + [status_badge] + proj["technologies"])

        title_svg = []
        ty = py + 26
        for tl in title_lines:
            title_svg.append(f'<text x="{px + 18}" y="{ty}" class="font-sans" font-size="15" font-weight="700" fill="{PALETTE["text"]}">{esc(tl)}</text>')
            ty += 19

        desc_y = py + (66 if len(title_lines) == 2 else 52)
        desc_svg = []
        for dl in desc_lines:
            desc_svg.append(f'<text x="{px + 18}" y="{desc_y}" class="font-sans" font-size="12.2" fill="{PALETTE["muted"]}">{esc(dl)}</text>')
            desc_y += 16.5

        # Tech pills (wrap cleanly to a second row if needed so no technology is ever omitted)
        pill_x = float(px + 18)
        pill_y = py + 102
        tech_svg = []
        for tech in proj["technologies"]:
            tw = fonts.measure(tech, "Fragment Mono", 400, 10) + 16
            if pill_x + tw > px + cw - 16:
                pill_x = float(px + 18)
                pill_y += 26
            tech_svg.append(
                f'<rect x="{pill_x:.1f}" y="{pill_y}" width="{tw:.1f}" height="21" rx="6" fill="{PALETTE["surface_alt"]}" stroke="{PALETTE["border"]}" />'
                f'<text x="{pill_x + tw / 2:.1f}" y="{pill_y + 14}" text-anchor="middle" class="font-mono" font-size="10" fill="{PALETTE["text"]}">{esc(tech)}</text>'
            )
            pill_x += tw + 6

        beacon_cls = "" if static else f' class="pulse-dot" style="animation-delay: {idx * 0.3:.2f}s"'
        cards_svg.append(f"""
  <g>
    <rect x="{px}" y="{py}" width="{cw}" height="{ch}" rx="12" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <rect x="{px}" y="{py}" width="4" height="{ch}" rx="2" fill="{accent}" />
    {''.join(title_svg)}
    {''.join(desc_svg)}
    {''.join(tech_svg)}
    <line x1="{px + 18}" y1="{py + 157}" x2="{px + cw - 18}" y2="{py + 157}" stroke="{PALETTE['border']}" />
    <circle cx="{px + 24}" cy="{py + 173}" r="3" fill="{accent}"{beacon_cls} />
    <text x="{px + 34}" y="{py + 176.5}" class="font-mono" font-size="10.5" fill="{badge_color}">{esc(status_badge)}</text>
  </g>""")

    css = """
.pulse-dot { animation: pulseDot 2.4s ease-in-out infinite; }
@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
"""
    body = hdr_svg + "\n".join(cards_svg)
    return wrap_svg(CANVAS_WIDTH, h, body, css, "".join(text_pool), fonts, static, "Featured Projects")


# ---------------------------------------------------------------------------
# Card 11: connect.svg
# ---------------------------------------------------------------------------

def render_connect(icons: dict[str, Any], fonts: FontManager, static: bool) -> str:
    h = 248
    hdr_svg, hdr_txt = section_header("LINKS", "Connect With Me", "Open to Collaborate", accent=PALETTE["blush"], static=static)
    text_pool = [hdr_txt]

    channels = [
        ("GitHub", f"github.com/{PROFILE['username']}", "github", PALETTE["text"]),
        ("LinkedIn", PROFILE["linkedin_handle"], "linkedin", PALETTE["tangerine"]),
        ("Portfolio", PROFILE["portfolio_host"], "webapp", PALETTE["sage"]),
        ("Email", PROFILE["email"], "mail", PALETTE["blush"]),
        ("Coding Platforms", "LeetCode · CodeChef · GFG · HackerRank", "leetcode", PALETTE["butter"]),
    ]

    # Top row: 3 cards (w=264, gap=16), Bottom row: 2 wide cards (w=404, gap=16)
    cards_svg = []
    for idx, (label, val, icon_key, accent) in enumerate(channels):
        if idx < 3:
            cx = 28 + idx * (264 + 16)
            cy = 96
            cw = 264
        else:
            cx = 28 + (idx - 3) * (404 + 16)
            cy = 166
            cw = 404
        ch = 58
        val_fit = fonts.fit_text(val, cw - 72, "Fragment Mono", 400, 11)
        text_pool.extend([label, val_fit])
        dot_cls = "" if static else f' class="pulse-dot" style="animation-delay: {idx * 0.2:.2f}s"'
        cards_svg.append(f"""
  <g>
    <rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="11" fill="{PALETTE['surface']}" stroke="{PALETTE['border']}" />
    <rect x="{cx + 14}" y="{cy + 13}" width="32" height="32" rx="8" fill="{PALETTE['surface_alt']}" stroke="{PALETTE['border']}" />
    {render_icon(icons, icon_key, cx + 21, cy + 20, 18, accent)}
    <text x="{cx + 58}" y="{cy + 25}" class="font-sans" font-size="13.5" font-weight="700" fill="{PALETTE['text']}">{esc(label)}</text>
    <text x="{cx + 58}" y="{cy + 43}" class="font-mono" font-size="11" fill="{PALETTE['muted']}">{esc(val_fit)}</text>
    <circle cx="{cx + cw - 16}" cy="{cy + 18}" r="2.8" fill="{accent}"{dot_cls} />
  </g>""")

    css = """
.pulse-dot { animation: pulseDot 2.4s ease-in-out infinite; }
@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
"""
    body = hdr_svg + "\n".join(cards_svg)
    return wrap_svg(CANVAS_WIDTH, h, body, css, "".join(text_pool), fonts, static, "Connect With Me")


# ---------------------------------------------------------------------------
# Card 12: footer.svg
# ---------------------------------------------------------------------------

def render_footer(fonts: FontManager, static: bool) -> str:
    h = 114
    quote = "Thanks for visiting my GitHub profile — Let's build something intelligent!"
    sub = f"{PROFILE['full_name']} · @{PROFILE['username']} · {PROFILE['location']}"
    text_pool = [quote, sub]

    wave_cls = "" if static else ' class="wave-bar"'
    dot_cls = "" if static else ' class="pulse-dot"'
    body = f"""
  <rect x="28" y="16" width="{CANVAS_WIDTH - 56}" height="3" rx="1.5" fill="url(#warm-grad)"{wave_cls} />
  <circle cx="48" cy="52" r="4.5" fill="{PALETTE['tangerine']}"{dot_cls} />
  <circle cx="{CANVAS_WIDTH - 48}" cy="52" r="4.5" fill="{PALETTE['sage']}"{dot_cls} />
  <text x="{CANVAS_WIDTH / 2}" y="57" text-anchor="middle" class="font-sans" font-size="16" font-weight="700" fill="{PALETTE['text']}">{esc(quote)}</text>
  <text x="{CANVAS_WIDTH / 2}" y="84" text-anchor="middle" class="font-mono" font-size="11" fill="{PALETTE['muted']}">{esc(sub)}</text>
"""
    css = """
.pulse-dot { animation: pulseDot 2.4s ease-in-out infinite; }
.wave-bar { animation: waveGlow 4s ease-in-out infinite; }
@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
@keyframes waveGlow { 0%, 100% { opacity: 0.65; } 50% { opacity: 1; } }
"""
    return wrap_svg(CANVAS_WIDTH, h, body, css, "".join(text_pool), fonts, static, "Profile Footer")


# ---------------------------------------------------------------------------
# Main Entrypoint & Validation
# ---------------------------------------------------------------------------

def render_all(static: bool = False) -> list[Path]:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    icons = load_icons()
    fonts = FontManager()
    data = fetch_github_data(PROFILE["username"])

    cards: dict[str, str] = {
        "header.svg": render_header(data, icons, fonts, static),
        "about.svg": render_about(icons, fonts, static),
        "tech-stack.svg": render_tech_stack(icons, fonts, static),
        "github-stats.svg": render_github_stats(data, icons, fonts, static),
        "streak.svg": render_streak(data, icons, fonts, static),
        "contributions.svg": render_contributions(data, icons, fonts, static),
        "activity.svg": render_activity(data, icons, fonts, static),
        "achievements.svg": render_achievements(data, icons, fonts, static),
        "coding-platforms.svg": render_coding_platforms(icons, fonts, static),
        "projects.svg": render_projects(data, icons, fonts, static),
        "connect.svg": render_connect(icons, fonts, static),
        "footer.svg": render_footer(fonts, static),
    }

    written: list[Path] = []
    for filename, svg_content in cards.items():
        # Validate well-formed XML before writing
        ET.fromstring(svg_content.encode("utf-8"))
        out_path = CARDS_DIR / filename
        out_path.write_text(svg_content, encoding="utf-8")
        written.append(out_path)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Render animated SVG GitHub profile cards.")
    parser.add_argument("--static", action="store_true", help="Disable all animations (equivalent to STATIC=1).")
    args = parser.parse_args()

    static = args.static or os.environ.get("STATIC", "").strip() == "1"
    paths = render_all(static=static)
    mode = "STATIC" if static else "ANIMATED"
    print(f"Generated {len(paths)} SVG cards ({mode} mode) in {CARDS_DIR}:")
    for p in paths:
        print(f"  - {p.name} ({p.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
