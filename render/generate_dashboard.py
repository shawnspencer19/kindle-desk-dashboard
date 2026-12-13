"""Render the Swiss-editorial Kindle e-ink dashboard PNG via Playwright + Pillow."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader
from PIL import Image
from playwright.sync_api import sync_playwright

try:
    from render.fetch_github import fetch_github_contributions
    from render.fetch_weather import fetch_weather
    from render.icons import get_icon_svg
except ImportError:
    from fetch_github import fetch_github_contributions  # type: ignore[no-redef]
    from fetch_weather import fetch_weather  # type: ignore[no-redef]
    from icons import get_icon_svg  # type: ignore[no-redef]

REPO_ROOT = Path(__file__).resolve().parent.parent
RENDER_DIR = Path(__file__).resolve().parent


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def compute_year_progress(now_local: datetime) -> dict[str, Any]:
    """Compute 52-week year progress grid (2 rows x 26) and days remaining."""
    year = now_local.year
    day_of_year = now_local.timetuple().tm_yday
    end_of_year = date(year, 12, 31)
    total_days = end_of_year.timetuple().tm_yday
    days_left = max(0, total_days - day_of_year)

    # Map day_of_year cleanly into 1..52 weeks
    current_week = min(52, max(1, (day_of_year - 1) // 7 + 1))
    weeks_list: list[dict[str, Any]] = []
    for w in range(1, 53):
        if w < current_week:
            state = "done"
        elif w == current_week:
            state = "current"
        else:
            state = "future"
        weeks_list.append({"week": w, "state": state})

    pct = int(round((day_of_year / total_days) * 100))
    return {
        "year": year,
        "current_week": current_week,
        "days_left": days_left,
        "year_pct": pct,
        "rows": [weeks_list[:26], weeks_list[26:]],
    }


def compute_day_progress(
    now_local: datetime,
    start_hour: int = 7,
    end_hour: int = 23,
) -> dict[str, Any]:
    """Compute waking-day progress percentage clamped cleanly to [0, 100]."""
    start_mins = start_hour * 60
    end_mins = max(start_mins + 60, end_hour * 60)
    cur_mins = now_local.hour * 60 + now_local.minute
    raw_pct = ((cur_mins - start_mins) / (end_mins - start_mins)) * 100.0
    pct = max(0, min(100, int(round(raw_pct))))
    return {
        "start_label": f"{start_hour:02d}:00",
        "end_label": f"{end_hour:02d}:00",
        "pct": pct,
    }


def select_schedule_window(
    blocks: list[dict[str, Any]],
    current_hhmm: str,
    max_rows: int = 7,
) -> tuple[list[dict[str, Any]], str]:
    """Select up to `max_rows` schedule blocks centered around the current time."""
    if not blocks:
        return ([], "0 BLOCKS")

    normalized: list[dict[str, Any]] = []
    next_assigned = False
    done_count = 0
    first_active_idx = len(blocks) - 1

    for idx, b in enumerate(blocks):
        status = str(b.get("status", "planned")).lower()
        is_done = status == "done"
        if is_done:
            done_count += 1
        slot = str(b.get("hour_slot", "00:00"))
        is_next = False
        if not is_done and not next_assigned and slot >= current_hhmm:
            is_next = True
            next_assigned = True
            first_active_idx = idx
        normalized.append(
            {
                "hour_slot": slot,
                "title": str(b.get("title", "")),
                "category": str(b.get("category", "")).upper(),
                "notes": str(b.get("notes", "")),
                "is_done": is_done,
                "is_next": is_next,
            }
        )

    if not next_assigned:
        for idx, item in enumerate(normalized):
            if not item["is_done"]:
                item["is_next"] = True
                first_active_idx = idx
                next_assigned = True
                break

    total = len(normalized)
    if total <= max_rows:
        window = normalized
    else:
        start = max(0, min(first_active_idx - 1, total - max_rows))
        window = normalized[start : start + max_rows]

    summary = f"{done_count}/{total} DONE"
    return (window, summary)


def select_study_card(
    flashcards_data: dict[str, Any],
    now_local: datetime,
    rotation_hours: int = 1,
    card_index: int | None = None,
) -> dict[str, Any]:
    """Pick 1 flashcard (rotating by hour) or fallback to a daily quote."""
    cards = flashcards_data.get("flashcards") or []
    if cards:
        if card_index is not None:
            idx = card_index % len(cards)
        else:
            epoch_hours = int(now_local.timestamp() // (max(1, rotation_hours) * 3600))
            idx = epoch_hours % len(cards)
        card = cards[idx]
        return {
            "mode": "flashcard",
            "deck": str(card.get("deck", "STUDY")).upper(),
            "index_label": f"{idx + 1:02d} / {len(cards):02d}",
            "question": str(card.get("question", "")),
            "answer": str(card.get("answer", "")),
        }

    quotes = flashcards_data.get("quotes") or [
        {"quote": "Simplicity is prerequisite for reliability.", "author": "Edsger W. Dijkstra"}
    ]
    q_idx = now_local.timetuple().tm_yday % len(quotes)
    q = quotes[q_idx]
    return {
        "mode": "quote",
        "quote": str(q.get("quote", "")),
        "author": str(q.get("author", "")),
    }


def quantize_to_eink_grayscale(
    src_png: Path,
    preview_out: Path,
    kindle_out: Path,
    rotate_deg: int = 90,
    grayscale_levels: int = 16,
) -> None:
    """Convert raw Chromium screenshot into crisp 8-bit grayscale and rotated Kindle PNG."""
    with Image.open(src_png) as img:
        gray = img.convert("L")
        if 2 <= grayscale_levels < 256:
            step = 255.0 / (grayscale_levels - 1)
            lut = [min(255, int(round(round(v / step) * step))) for v in range(256)]
            gray = gray.point(lut, mode="L")

        preview_out.parent.mkdir(parents=True, exist_ok=True)
        gray.save(preview_out, format="PNG", optimize=True)

        if rotate_deg % 360 != 0:
            rotated = gray.rotate(rotate_deg, expand=True)
        else:
            rotated = gray
        rotated.save(kindle_out, format="PNG", optimize=True)


def _launch_chromium(pw: Any):
    """Launch bundled Playwright Chromium, falling back to system Chrome/Edge locally."""
    try:
        return pw.chromium.launch()
    except Exception:
        for ch in ("chrome", "msedge"):
            try:
                return pw.chromium.launch(channel=ch)
            except Exception:
                continue
        raise


def render_dashboard(
    config_path: Path = REPO_ROOT / "config.json",
    data_dir: Path = REPO_ROOT / "data",
    output_dir: Path = REPO_ROOT / "output",
    offline: bool = False,
    card_index: int | None = None,
    override_hour: int | None = None,
) -> dict[str, Any]:
    """Generate both landscape preview and native PW3 rotated dashboard PNGs."""
    cfg = load_json(config_path)
    device = cfg["device"]
    loc = cfg["location"]
    day_win = cfg.get("day_window", {})
    gh_cfg = cfg.get("github", {})

    tz = timezone(timedelta(hours=5, minutes=30))
    now = datetime.now(tz)
    if override_hour is not None:
        now = now.replace(hour=override_hour, minute=0, second=0, microsecond=0)

    output_dir.mkdir(parents=True, exist_ok=True)
    weather = fetch_weather(loc, cache_path=output_dir / "weather_cache.json", offline=offline)
    tasks_data = load_json(data_dir / "tasks.json")
    flashcards_data = load_json(data_dir / "flashcards.json")

    gh_username = str(gh_cfg.get("username", "")).strip()
    gh_mode = str(gh_cfg.get("widget_mode", "auto")).lower()
    github_data = fetch_github_contributions(
        gh_username,
        cache_path=output_dir / "github_cache.json",
        offline=offline,
        weeks=18,
    )
    use_github = (
        gh_mode == "github" and bool(github_data.get("columns"))
    ) or (
        gh_mode == "auto" and github_data.get("total_year", 0) > 0 and bool(github_data.get("columns"))
    )

    year_progress = compute_year_progress(now)
    day_progress = compute_day_progress(
        now,
        start_hour=int(day_win.get("start_hour", 7)),
        end_hour=int(day_win.get("end_hour", 23)),
    )

    schedule_items, schedule_summary = select_schedule_window(
        tasks_data.get("schedule_blocks", []),
        current_hhmm=now.strftime("%H:%M"),
        max_rows=7,
    )
    backlog_items = [
        b for b in tasks_data.get("backlog_items", []) if str(b.get("status", "")).lower() != "done"
    ][:2]

    study_card = select_study_card(
        flashcards_data,
        now_local=now,
        rotation_hours=int(cfg.get("flashcard", {}).get("rotation_hours", 1)),
        card_index=card_index,
    )

    styles_css = (RENDER_DIR / "styles.css").read_text(encoding="utf-8")
    env = Environment(loader=FileSystemLoader(str(RENDER_DIR)), autoescape=True)
    template = env.get_template("template.html")
    html = template.render(
        styles_css=styles_css,
        weekday_short=now.strftime("%a").upper(),
        date_banner=now.strftime("%d %B %Y").upper(),
        city_upper=str(loc["city"]).upper(),
        updated_time=now.strftime("%H:%M"),
        location_coords=f"{loc['latitude']:.2f}N, {loc['longitude']:.2f}E",
        weather=weather,
        icon_svg=get_icon_svg,
        day_progress=day_progress,
        pulse_mode="github" if use_github else "year_progress",
        year_progress=year_progress,
        github_data=github_data,
        github_username=gh_username.upper(),
        schedule_items=schedule_items,
        schedule_summary=schedule_summary,
        backlog_items=backlog_items,
        study_card=study_card,
    )

    html_path = output_dir / "_render.html"
    raw_png = output_dir / "_raw_chromium.png"
    preview_png = output_dir / "preview_landscape.png"
    kindle_png = output_dir / "dashboard.png"
    html_path.write_text(html, encoding="utf-8")

    canvas_w = int(device.get("canvas_width", 1448))
    canvas_h = int(device.get("canvas_height", 1072))

    with sync_playwright() as pw:
        browser = _launch_chromium(pw)
        try:
            page = browser.new_page(viewport={"width": canvas_w, "height": canvas_h}, device_scale_factor=1)
            page.goto(html_path.resolve().as_uri(), wait_until="load")
            page.screenshot(path=str(raw_png), full_page=False)
        finally:
            browser.close()

    quantize_to_eink_grayscale(
        raw_png,
        preview_out=preview_png,
        kindle_out=kindle_png,
        rotate_deg=int(device.get("rotate_deg", 90)),
        grayscale_levels=int(device.get("grayscale_levels", 16)),
    )

    sha256 = hashlib.sha256(kindle_png.read_bytes()).hexdigest()[:16]
    meta = {
        "generated_at": now.isoformat(timespec="seconds"),
        "sha256": sha256,
        "stale_weather": bool(weather.get("stale", False)),
        "pulse_mode": "github" if use_github else "year_progress",
        "kindle_size": [int(device.get("native_width", 1072)), int(device.get("native_height", 1448))],
        "landscape_size": [canvas_w, canvas_h],
    }
    (output_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    (output_dir / "index.html").write_text(
        f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>Kindle Desk Dashboard</title></head>
<body style="font-family:sans-serif;background:#111;color:#eee;padding:24px;text-align:center;">
  <h2>Kindle Paperwhite 7th Gen Desk Dashboard</h2>
  <p>Updated: {meta["generated_at"]} | PNG SHA: <code>{sha256}</code> | <a href="dashboard.png" style="color:#7dd3fc;">Raw Kindle PNG (1072&times;1448)</a></p>
  <img src="preview_landscape.png" alt="Dashboard Preview" style="max-width:95vw;border:2px solid #444;background:#fff;" />
</body>
</html>
""",
        encoding="utf-8",
    )

    for tmp in (html_path, raw_png):
        if tmp.exists():
            tmp.unlink()

    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Kindle Desk Dashboard PNGs.")
    parser.add_argument("--config", type=Path, default=REPO_ROOT / "config.json")
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT / "output")
    parser.add_argument("--offline", action="store_true", help="Use cached/stub weather instead of calling Open-Meteo")
    parser.add_argument("--card-index", type=int, default=None, help="Force specific flashcard index")
    parser.add_argument("--hour", type=int, default=None, help="Override IST hour (0-23) for schedule preview")
    args = parser.parse_args()

    meta = render_dashboard(
        config_path=args.config,
        data_dir=args.data_dir,
        output_dir=args.output_dir,
        offline=args.offline,
        card_index=args.card_index,
        override_hour=args.hour,
    )
    print(f"Rendered dashboard: {meta}")


if __name__ == "__main__":
    main()
