#!/usr/bin/env python3
"""Build the static profile SVGs: hero banner and project bento cards (dark + light)."""

from __future__ import annotations

import html
import xml.etree.ElementTree as ET
from pathlib import Path

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

THEMES = {
    "dark": {
        "outer": "#111822",
        "outer_border": "#223042",
        "recessed": "#090D13",
        "recessed_border": "#1B2636",
        "ink": "#E6EDF3",
        "body": "#94A3B8",
        "muted": "#64748B",
        "accent": "#38BDF8",
        "accent_pill": "#0C2538",
        "accent_pill_border": "#174666",
        "verified": "#10B981",
        "verified_pill": "#08291F",
        "verified_pill_border": "#11523D",
    },
    "light": {
        "outer": "#F8FAFC",
        "outer_border": "#CBD5E1",
        "recessed": "#FFFFFF",
        "recessed_border": "#DCE4EE",
        "ink": "#0F172A",
        "body": "#475569",
        "muted": "#64748B",
        "accent": "#0284C7",
        "accent_pill": "#E0F2FE",
        "accent_pill_border": "#BAE6FD",
        "verified": "#059669",
        "verified_pill": "#DCFCE7",
        "verified_pill_border": "#A7F3D0",
    },
}

NARROW = set("iljtI.,:;'|!()[]{}")
WIDE = set("mwMW@%")
MEDIUM = set("frt-")


def text_width(text: str, size: float, mono: bool = False, bold: bool = False) -> float:
    """Approximate rendered width so pills can be sized without measuring in a browser."""
    if mono:
        return len(text) * size * 0.6
    total = 0.0
    for ch in text:
        if ch in NARROW:
            width = 0.28
        elif ch in WIDE:
            width = 0.86
        elif ch in MEDIUM:
            width = 0.38
        elif ch == "&":
            width = 0.67
        elif ch.isupper():
            width = 0.68
        elif ch.isdigit():
            width = 0.556
        elif ch == " ":
            width = 0.278
        else:
            width = 0.53
        total += width
    return total * size * (1.06 if bold else 1.0)


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def esc_attr(value: str) -> str:
    return html.escape(value, quote=False)


def text(x, y, content, size, fill, family=SANS, weight=None, anchor=None, extra="") -> str:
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
    if extra:
        attrs.append(extra)
    return f'<text {" ".join(attrs)}>{esc(content)}</text>'


def icon(kind: str, color: str) -> str:
    """Vector glyph drawn inside the 32x32 icon tile at the card's top-left corner."""
    base = (
        f'fill="none" stroke="{color}" stroke-width="1.6" '
        'stroke-linecap="round" stroke-linejoin="round"'
    )
    glyphs = {
        "shield": (
            f'<path {base} d="M16 6.5 L24.5 9.8 V16.2 C24.5 21 20.8 24.6 16 26 '
            f'C11.2 24.6 7.5 21 7.5 16.2 V9.8 Z"/>'
            f'<path {base} d="M12.4 16.2 L15.1 18.9 L19.9 13.7"/>'
        ),
        "globe": (
            f'<circle {base} cx="16" cy="16" r="9"/>'
            f'<path {base} d="M7 16 H25"/>'
            f'<path {base} d="M16 7 C19.2 9.6 19.2 22.4 16 25 C12.8 22.4 12.8 9.6 16 7 Z"/>'
        ),
        "key": (
            f'<circle {base} cx="11.5" cy="16" r="4.5"/>'
            f'<path {base} d="M16 16 H25.5"/>'
            f'<path {base} d="M21.5 16 V20"/>'
            f'<path {base} d="M25.5 16 V19"/>'
        ),
        "server": (
            f'<rect {base} x="7.5" y="8.5" width="17" height="6.5" rx="2"/>'
            f'<rect {base} x="7.5" y="17" width="17" height="6.5" rx="2"/>'
            f'<circle cx="11.3" cy="11.75" r="0.9" fill="{color}"/>'
            f'<circle cx="11.3" cy="20.25" r="0.9" fill="{color}"/>'
            f'<path {base} d="M15.5 11.75 H21"/>'
            f'<path {base} d="M15.5 20.25 H21"/>'
        ),
        "document": (
            f'<path {base} d="M10 7.5 H19 L22.5 11 V24.5 H10 Z"/>'
            f'<path {base} d="M19 7.5 V11 H22.5"/>'
            f'<path {base} d="M13 15 H19.5"/>'
            f'<path {base} d="M13 18.5 H19.5"/>'
            f'<path {base} d="M13 22 H17"/>'
        ),
        "terminal": (
            f'<rect {base} x="7" y="8.5" width="18" height="15" rx="2.5"/>'
            f'<path {base} d="M11 13.8 L14.2 16.4 L11 19"/>'
            f'<path {base} d="M16.4 19 H20.5"/>'
        ),
    }
    return f'<g transform="translate(18 16)">{glyphs[kind]}</g>'


HERO_PILLS = [
    "Authenticode & GPG",
    "Cloudflare Workers",
    "Go & Python CLI",
    "Partner @sakocat",
]

HERO_READOUT = [
    ("accent", "$", " win-sign-helper sign dist/app.exe --verify"),
    ("verified", "[ok]", " Authenticode SHA-256 · RFC 3161 TSA"),
    ("verified", "[ok]", " GPG armor · 5C6D 3E65 DFCD 885B"),
    ("accent", "[ok]", " Anycast RTT · HKG 14ms · NRT 31ms"),
]

CARDS = [
    {
        "slug": "win-sign-helper",
        "title": "win-sign-helper",
        "badge": "v0.3.0",
        "icon": "shield",
        "desc": (
            "Authenticode local, Certum cloud, and remote HTTP",
            "signing helper with GPG manifests and hash cache.",
        ),
        "lang_color": "#3572A5",
        "meta": "Python · Authenticode & GPG · CLI / GUI",
    },
    {
        "slug": "cloudflare-ip-scanner",
        "title": "Cloudflare_IP_Scanner",
        "badge": "v1.0.0",
        "icon": "globe",
        "desc": (
            "Multithreaded Cloudflare Anycast IP latency and",
            "CF-RAY colo scanner with signed Windows builds.",
        ),
        "lang_color": "#3572A5",
        "meta": "Python · Anycast Networking · Signed Release",
    },
    {
        "slug": "passless",
        "title": "passless",
        "badge": "Workers KV",
        "icon": "key",
        "desc": (
            "Single-user serverless password and TOTP vault on",
            "Cloudflare Workers using WebCrypto AES-256-GCM.",
        ),
        "lang_color": "#F1E05A",
        "meta": "JavaScript · Cloudflare Workers · WebCrypto",
    },
    {
        "slug": "cdn-control-panel",
        "title": "cdn-control-panel",
        "badge": "Go + Gin",
        "icon": "server",
        "desc": (
            "Lightweight multi-node CDN web management panel",
            "for origin routing, TLS certificates, and vhosts.",
        ),
        "lang_color": "#00ADD8",
        "meta": "Go · Gin · Multi-node CDN",
    },
    {
        "slug": "wechatpay-bill-utils",
        "title": "wechatpay-bill-utils",
        "badge": "CLI",
        "icon": "document",
        "desc": (
            "Batch archive decryption, directory flattening, and",
            "deduplicated CSV merging for WeChat Pay bills.",
        ),
        "lang_color": "#3572A5",
        "meta": "Python · CLI · CSV Processing",
    },
    {
        "slug": "del-gitlab-repos",
        "title": "del-gitlab-repos",
        "badge": "TUI & CLI",
        "icon": "terminal",
        "desc": (
            "Interactive curses selector and non-interactive CLI",
            "for searching and batch-deleting GitLab projects.",
        ),
        "lang_color": "#3572A5",
        "meta": "Python · curses TUI · GitLab API",
    },
]


def build_hero(name: str) -> str:
    t = THEMES[name]

    status_label = "GPG 0xDFCD885B · Verified commits"
    status_w = round(text_width(status_label, 11, mono=True) + 33.5, 1)
    status_center = round((59.5 + 36 + status_w - 10) / 2, 2)

    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 226" width="880" '
        'height="226" role="img" aria-label="kiracat (@skoqaq) release signing and edge '
        'telemetry banner">',
        "<style>",
        "@keyframes led { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }",
        ".led { animation: led 3s ease-in-out infinite; }",
        "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }",
        "</style>",
        f'<rect x="0.5" y="0.5" width="879" height="225" rx="14" fill="{t["outer"]}" '
        f'stroke="{t["outer_border"]}"/>',
        # status pill
        f'<rect x="36" y="26" width="{status_w}" height="22" rx="11" '
        f'fill="{t["verified_pill"]}" stroke="{t["verified_pill_border"]}"/>',
        f'<circle class="led" cx="48" cy="37" r="3.5" fill="{t["verified"]}"/>',
        text(status_center, 41, status_label, 11, t["body"], family=MONO, anchor="middle"),
        # identity lockup
        text(36, 92, "kiracat", 30, t["ink"], weight=700),
        text(150, 92, "@skoqaq", 16, t["body"], family=MONO),
        text(36, 120, "Release-signing pipelines, Cloudflare edge services,", 14, t["body"]),
        text(36, 140, "and network diagnostic tools in Python, Go, and JavaScript.", 14, t["body"]),
    ]

    x = 36.0
    for label in HERO_PILLS:
        width = round(text_width(label, 11.5) + 14, 1)
        out.append(
            f'<rect x="{x}" y="166" width="{width}" height="22" rx="11" '
            f'fill="{t["accent_pill"]}" stroke="{t["accent_pill_border"]}"/>'
        )
        out.append(
            text(round(x + width / 2, 2), 181, label, 11.5, t["accent"], anchor="middle")
        )
        x = round(x + width + 5, 2)

    # recessed terminal card
    out += [
        f'<rect x="512.5" y="24.5" width="335" height="177" rx="10" fill="{t["recessed"]}" '
        f'stroke="{t["recessed_border"]}"/>',
        f'<line x1="512.5" y1="53" x2="847.5" y2="53" stroke="{t["recessed_border"]}"/>',
        text(523, 43, "release-verify", 11.5, t["body"], family=MONO),
        f'<g transform="translate(826 31)" fill="none" stroke="{t["verified"]}" '
        'stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M6 1.2 L11 3 V7.4 C11 10.4 8.9 12.4 6 13.2 C3.1 12.4 1 10.4 1 7.4 V3 Z"/>'
        '<path d="M3.8 7.2 L5.6 9 L8.4 5.6"/></g>',
    ]

    for index, (tone, marker, rest) in enumerate(HERO_READOUT):
        y = 86 + index * 28
        out.append(
            f'<text x="523" y="{y}" font-size="12" font-family="{esc_attr(MONO)}" '
            f'fill="{t["ink"]}" xml:space="preserve">'
            f'<tspan fill="{t[tone]}">{esc(marker)}</tspan>{esc(rest)}</text>'
        )

    out.append("</svg>")
    return "\n".join(out) + "\n"


def build_card(card: dict, name: str) -> str:
    t = THEMES[name]

    badge_w = round(text_width(card["badge"], 11) + 18, 1)
    badge_x = round(414 - badge_w, 1)

    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 432 138" width="432" '
        f'height="138" role="img" aria-label="{esc(card["title"])} project card">',
        f'<rect x="0.5" y="0.5" width="431" height="137" rx="12" fill="{t["outer"]}" '
        f'stroke="{t["outer_border"]}"/>',
        f'<rect x="18" y="16" width="32" height="32" rx="9" fill="{t["accent_pill"]}" '
        f'stroke="{t["accent_pill_border"]}"/>',
        icon(card["icon"], t["accent"]),
        text(62, 37, card["title"], 15.5, t["ink"], weight=700),
        f'<rect x="{badge_x}" y="21" width="{badge_w}" height="21" rx="10.5" '
        f'fill="{t["accent_pill"]}" stroke="{t["accent_pill_border"]}"/>',
        text(round(badge_x + badge_w / 2, 2), 35.5, card["badge"], 11, t["accent"], anchor="middle"),
        text(18, 68, card["desc"][0], 12.5, t["body"]),
        text(18, 86, card["desc"][1], 12.5, t["body"]),
        f'<line x1="18" y1="104" x2="414" y2="104" stroke="{t["outer_border"]}"/>',
        f'<circle cx="23" cy="119.5" r="4" fill="{card["lang_color"]}"/>',
        text(34, 123, card["meta"], 11.5, t["body"]),
        "</svg>",
    ]
    return "\n".join(out) + "\n"


def write(path: Path, content: str) -> None:
    ET.fromstring(content)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    print(f"wrote {path}")


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    assets = root / "assets"

    for name in ("dark", "light"):
        write(assets / f"hero-{name}.svg", build_hero(name))
        for card in CARDS:
            write(assets / "cards" / f'{card["slug"]}-{name}.svg', build_card(card, name))


if __name__ == "__main__":
    main()
