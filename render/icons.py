"""Crisp monochrome inline SVG icons optimized for 300 PPI e-ink displays."""

from __future__ import annotations

ICONS: dict[str, str] = {
    "sun": """<svg viewBox="0 0 48 48" fill="none" stroke="#000" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <circle cx="24" cy="24" r="9" fill="#000" fill-opacity="0.08"/>
  <path d="M24 5v5M24 38v5M5 24h5M38 24h5M10.6 10.6l3.5 3.5M33.9 33.9l3.5 3.5M37.4 10.6l-3.5 3.5M14.1 33.9l-3.5 3.5"/>
</svg>""",
    "moon": """<svg viewBox="0 0 48 48" fill="none" stroke="#000" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M33.5 30.8A13.5 13.5 0 0 1 17.2 14.5a13.5 13.5 0 1 0 16.3 16.3Z" fill="#000" fill-opacity="0.1"/>
  <path d="M34 11v4M32 13h4"/>
</svg>""",
    "partly_cloudy": """<svg viewBox="0 0 48 48" fill="none" stroke="#000" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <circle cx="18" cy="18" r="6.5"/>
  <path d="M18 6v3M6 18h3M9.5 9.5l2.2 2.2M26.5 9.5l-2.2 2.2"/>
  <path d="M16 37h20a7 7 0 0 0 .9-13.9A9.5 9.5 0 0 0 18.5 21a7.8 7.8 0 0 0-2.5 16Z" fill="#fff"/>
</svg>""",
    "cloud": """<svg viewBox="0 0 48 48" fill="none" stroke="#000" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M14 36h22a8 8 0 0 0 1.2-15.9A10.5 10.5 0 0 0 17 17.5a8.8 8.8 0 0 0-3 18.5Z" fill="#000" fill-opacity="0.06"/>
</svg>""",
    "fog": """<svg viewBox="0 0 48 48" fill="none" stroke="#000" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M14 25h21a6.5 6.5 0 0 0 1-12.9A8.5 8.5 0 0 0 19.5 10a7 7 0 0 0-5.5 15Z"/>
  <path d="M8 31h32M11 37h26"/>
</svg>""",
    "drizzle": """<svg viewBox="0 0 48 48" fill="none" stroke="#000" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M14 29h21a7 7 0 0 0 1-13.9A9.5 9.5 0 0 0 17.5 13 8 8 0 0 0 14 29Z"/>
  <path d="M17 35l-1.5 3M24 35l-1.5 3M31 35l-1.5 3"/>
</svg>""",
    "rain": """<svg viewBox="0 0 48 48" fill="none" stroke="#000" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M14 28h21a7 7 0 0 0 1-13.9A9.5 9.5 0 0 0 17.5 12 8 8 0 0 0 14 28Z"/>
  <path d="M17 34l-3 7M25 34l-3 7M33 34l-3 7"/>
</svg>""",
    "storm": """<svg viewBox="0 0 48 48" fill="none" stroke="#000" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M14 27h21a7 7 0 0 0 1-13.9A9.5 9.5 0 0 0 17.5 11 8 8 0 0 0 14 27Z"/>
  <path d="M25 28l-4 7h6l-3 8" stroke-width="2.8"/>
</svg>""",
    "snow": """<svg viewBox="0 0 48 48" fill="none" stroke="#000" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M14 28h21a7 7 0 0 0 1-13.9A9.5 9.5 0 0 0 17.5 12 8 8 0 0 0 14 28Z"/>
  <circle cx="17" cy="36" r="1.8" fill="#000"/>
  <circle cx="25" cy="39" r="1.8" fill="#000"/>
  <circle cx="32" cy="36" r="1.8" fill="#000"/>
</svg>""",
}


def get_icon_svg(icon_key: str) -> str:
    """Return inline monochrome SVG string for an icon key."""
    return ICONS.get(icon_key, ICONS["cloud"])
