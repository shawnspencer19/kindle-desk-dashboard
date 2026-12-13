"""Fetch public GitHub contribution heatmap cells for monochrome e-ink rendering."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import requests

CONTRIB_URL = "https://github.com/users/{username}/contributions"


def parse_github_contributions(html: str, weeks: int = 18) -> dict[str, Any]:
    """Extract total count and last `weeks` * 7 cells from GitHub contributions HTML."""
    cells = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html)
    # Sort chronologically by date
    cells.sort(key=lambda pair: pair[0])

    total_match = re.search(r'([\d,]+)\s+contributions?\s+in the last year', html, re.IGNORECASE)
    if total_match:
        total_year = int(total_match.group(1).replace(",", ""))
    else:
        total_year = sum(1 for _, lvl in cells if int(lvl) > 0)

    # Pad/slice to full 7-row columns (most recent `weeks` weeks)
    needed = weeks * 7
    recent = cells[-needed:] if len(cells) >= needed else cells
    columns: list[list[int]] = []
    for i in range(0, len(recent), 7):
        col = [int(lvl) for _, lvl in recent[i : i + 7]]
        if len(col) == 7:
            columns.append(col)

    return {
        "total_year": total_year,
        "columns": columns,
        "weeks": len(columns),
    }


def fetch_github_contributions(
    username: str,
    cache_path: Path | None = None,
    offline: bool = False,
    weeks: int = 18,
) -> dict[str, Any]:
    """Fetch GitHub contribution grid with cache fallback."""
    if not username or offline:
        if cache_path and cache_path.exists():
            try:
                return json.loads(cache_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"total_year": 0, "columns": [], "weeks": 0}

    try:
        resp = requests.get(
            CONTRIB_URL.format(username=username),
            timeout=15,
            headers={"User-Agent": "kindle-desk-dashboard/1.0"},
        )
        resp.raise_for_status()
        parsed = parse_github_contributions(resp.text, weeks=weeks)
        if cache_path:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(parsed, indent=2) + "\n", encoding="utf-8")
        return parsed
    except Exception:
        if cache_path and cache_path.exists():
            try:
                return json.loads(cache_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"total_year": 0, "columns": [], "weeks": 0}
