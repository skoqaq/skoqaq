#!/usr/bin/env python3
"""Render the live profile telemetry SVGs (dark + light) from the GitHub GraphQL API."""

from __future__ import annotations

import argparse
import html
import json
import os
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

API_URL = "https://api.github.com/graphql"

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(privacy: PUBLIC, isFork: false, first: 50) {
      totalCount
      nodes {
        name
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalIssueContributions
      restrictedContributionsCount
    }
  }
}
"""

THEMES = {
    "dark": {
        "outer": "#111822",
        "outer_border": "#223042",
        "ink": "#E6EDF3",
        "body": "#94A3B8",
        "muted": "#64748B",
        "accent": "#38BDF8",
        "verified": "#10B981",
    },
    "light": {
        "outer": "#F8FAFC",
        "outer_border": "#CBD5E1",
        "ink": "#0F172A",
        "body": "#475569",
        "muted": "#64748B",
        "accent": "#0284C7",
        "verified": "#059669",
    },
}

FALLBACK = {
    "commits": 386,
    "pull_requests": 42,
    "reviews": 19,
    "repositories": 23,
    "stars": 61,
    "languages": [
        ("Python", "#3572A5", 48.2),
        ("Go", "#00ADD8", 21.4),
        ("JavaScript", "#F1E05A", 15.6),
        ("Shell", "#89E051", 8.3),
        ("PHP", "#4F5D95", 6.5),
    ],
}

FINGERPRINT = "GPG 6898 8B8A D982 3406 8A2F D9B1 5C6D 3E65 DFCD 885B"
INFRASTRUCTURE = "Debian · Nginx · Docker · Cloudflare · Windows SDK · Actions"


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def esc_attr(value: str) -> str:
    return html.escape(value, quote=False)


def text(x, y, content, size, fill, family=SANS, weight=None, anchor=None, style=None) -> str:
    attrs = [
        f'x="{x}"',
        f'y="{y}"',
        f'font-size="{size}"',
        f'font-family="{esc_attr(family)}"',
        f'fill="{fill}"',
    ]
    if weight:
        attrs.append(f'font-weight="{weight}"')
    if anchor:
        attrs.append(f'text-anchor="{anchor}"')
    if style:
        attrs.append(f'style="{esc_attr(style)}"')
    return f'<text {" ".join(attrs)}>{esc(content)}</text>'


def fetch(login: str, token: str):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode("utf-8")
    request = urllib.request.Request(
        API_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.github+json",
            "User-Agent": "skoqaq-profile-telemetry",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload["data"]["user"]


ASSET_REPOS = {
    "skoqaq",
    "sakocat",
    "sko_assets",
    "profile-assets",
    "misc-archive",
    "tsec-clienterr",
    "nginx_error_page",
}


def collect(user: dict, login: str) -> dict:
    repositories = user.get("repositories") or {}
    sizes: dict[str, int] = {}
    colors: dict[str, str] = {}
    stars = 0

    for repo in repositories.get("nodes") or []:
        stars += repo.get("stargazerCount") or 0
        rname = (repo.get("name") or "").lower()
        if rname == login.lower() or rname in ASSET_REPOS:
            continue  # skip profile and static asset/template repositories for code language breakdown
        edges = (repo.get("languages") or {}).get("edges") or []
        for edge in edges:
            node = edge.get("node") or {}
            name = node.get("name")
            if not name:
                continue
            sizes[name] = sizes.get(name, 0) + (edge.get("size") or 0)
            colors.setdefault(name, node.get("color"))

    languages = normalize_languages(sizes, colors)
    contributions = user.get("contributionsCollection") or {}
    commits = contributions.get("totalCommitContributions") or 0
    # restricted contributions are private commits the token is allowed to see
    commits += contributions.get("restrictedContributionsCount") or 0

    return {
        "commits": commits,
        "pull_requests": contributions.get("totalPullRequestContributions") or 0,
        "reviews": contributions.get("totalPullRequestReviewContributions") or 0,
        "issues": contributions.get("totalIssueContributions") or 0,
        "repositories": repositories.get("totalCount") or 0,
        "stars": stars,
        "languages": languages,
    }


def normalize_languages(sizes: dict, colors: dict, limit: int = 5) -> list:
    ranked = sorted(sizes.items(), key=lambda item: item[1], reverse=True)[:limit]
    total = sum(size for _, size in ranked)
    if not ranked or total <= 0:
        return list(FALLBACK["languages"])

    shares = []
    for name, size in ranked:
        shares.append([name, colors.get(name) or "#94A3B8", round(size * 100.0 / total, 1)])
    drift = round(100.0 - sum(share[2] for share in shares), 1)
    shares[0][2] = round(shares[0][2] + drift, 1)
    return [(name, color, share) for name, color, share in shares]


def render(stats: dict, theme: str) -> str:
    t = THEMES[theme]
    languages = stats["languages"]

    metrics = [
        ("Commits", stats["commits"]),
        ("Pull requests", stats["pull_requests"]),
        ("Code reviews", stats["reviews"]),
        ("Repositories", stats["repositories"]),
    ]

    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 186" width="880" '
        'height="186" role="img" aria-label="Live profile activity and language telemetry">',
        "<defs>",
        '<clipPath id="language-bar"><rect x="472" y="54" width="386" height="10" rx="5"/></clipPath>',
        "</defs>",
        f'<rect x="0.5" y="0.5" width="429" height="185" rx="12" fill="{t["outer"]}" '
        f'stroke="{t["outer_border"]}"/>',
        f'<rect x="450.5" y="0.5" width="429" height="185" rx="12" fill="{t["outer"]}" '
        f'stroke="{t["outer_border"]}"/>',
        # left panel
        text(22, 34, "Activity & verification", 13.5, t["ink"], weight=600),
        text(408, 34, "Rolling 12 months", 11, t["muted"], family=MONO, anchor="end"),
    ]

    for index, (label, value) in enumerate(metrics):
        x = round(22 + index * 96.5, 2)
        out.append(text(x, 66, label, 11, t["body"]))
        out.append(
            text(
                x,
                98,
                f"{value:,}",
                23,
                t["ink"],
                weight=700,
                style="font-variant-numeric: tabular-nums",
            )
        )

    out += [
        f'<line x1="22" y1="126" x2="408" y2="126" stroke="{t["outer_border"]}"/>',
        f'<g transform="translate(22 145)" fill="none" stroke="{t["verified"]}" '
        'stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M6 1 L11 2.8 V7.2 C11 10.2 8.9 12.2 6 13 C3.1 12.2 1 10.2 1 7.2 V2.8 Z"/>'
        '<path d="M3.8 7 L5.6 8.8 L8.4 5.4"/></g>',
        text(40, 156, FINGERPRINT, 11, t["body"], family=MONO),
        # right panel
        text(472, 34, "Languages & platform", 13.5, t["ink"], weight=600),
        text(858, 34, "Public sources", 11, t["muted"], family=MONO, anchor="end"),
    ]

    offset = 0.0
    for name, color, share in languages:
        width = round(386 * share / 100.0, 2)
        out.append(
            f'<rect x="{round(472 + offset, 2)}" y="54" width="{width}" height="10" '
            f'fill="{esc_attr(color)}" clip-path="url(#language-bar)"/>'
        )
        offset += width

    for index, (name, color, share) in enumerate(languages):
        column = 472 + (index % 3) * 129
        baseline = 86 + (index // 3) * 18
        out.append(f'<circle cx="{column + 4}" cy="{baseline - 4}" r="3.5" fill="{esc_attr(color)}"/>')
        out.append(
            f'<text x="{column + 14}" y="{baseline}" font-size="11.5" '
            f'font-family="{esc_attr(SANS)}" fill="{t["ink"]}">{esc(name)}'
            f'<tspan fill="{t["muted"]}"> {share:.1f}%</tspan></text>'
        )

    out += [
        f'<line x1="472" y1="126" x2="858" y2="126" stroke="{t["outer_border"]}"/>',
        text(472, 156, INFRASTRUCTURE, 11.5, t["body"]),
        "</svg>",
    ]
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user", default="skoqaq")
    parser.add_argument("--out-dir", default="dist")
    args = parser.parse_args()

    stats = None
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        try:
            stats = collect(fetch(args.user, token), args.user)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError) as error:
            print(f"telemetry: falling back to defaults ({error})")
    else:
        print("telemetry: no GITHUB_TOKEN or GH_TOKEN, falling back to defaults")

    if stats is None:
        stats = dict(FALLBACK)
    else:
        print(
            f"telemetry: {args.user} commits={stats['commits']} prs={stats['pull_requests']} "
            f"reviews={stats['reviews']} issues={stats['issues']} "
            f"repos={stats['repositories']} stars={stats['stars']}"
        )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        svg = render(stats, theme)
        ET.fromstring(svg)
        path = out_dir / f"telemetry-{theme}.svg"
        path.write_text(svg, encoding="utf-8", newline="\n")
        print(f"telemetry: wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
