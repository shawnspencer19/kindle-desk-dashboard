"""Automated tests for weather parsing, Personal OS read-only sync, PNG output, and Kindle LF endings."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image

from render.fetch_github import parse_github_contributions
from render.fetch_weather import build_weather_payload, classify_us_aqi, map_wmo
from render.generate_dashboard import (
    compute_day_progress,
    compute_year_progress,
    render_dashboard,
    select_schedule_window,
    select_study_card,
)
from scripts.fetch_kindle_binaries import verify_armv7_elf
from scripts.sync_personal_os import export_personal_os

REPO_ROOT = Path(__file__).resolve().parent.parent
IST = timezone(timedelta(hours=5, minutes=30))


def test_wmo_and_aqi_mapping():
    assert map_wmo(0, is_day=1) == ("Clear Sky", "sun")
    assert map_wmo(0, is_day=0) == ("Clear Sky", "moon")
    assert map_wmo(95, is_day=1) == ("Thunderstorm", "storm")
    assert classify_us_aqi(35) == "GOOD"
    assert classify_us_aqi(82) == "MODERATE"
    assert classify_us_aqi(165) == "UNHEALTHY"
    assert classify_us_aqi(None) == "N/A"


def test_build_weather_payload():
    forecast = {
        "current": {
            "temperature_2m": 24.4,
            "apparent_temperature": 25.1,
            "relative_humidity_2m": 58,
            "weather_code": 2,
            "wind_speed_10m": 11.3,
            "is_day": 1,
        },
        "hourly": {
            "time": [f"2026-12-14T{h:02d}:00" for h in range(24)],
            "temperature_2m": [20 + (h % 10) for h in range(24)],
            "weather_code": [1] * 24,
            "precipitation_probability": [10] * 24,
        },
        "daily": {
            "time": ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"],
            "weather_code": [1, 2, 61, 0],
            "temperature_2m_min": [16, 15, 17, 14],
            "temperature_2m_max": [28, 29, 26, 30],
            "sunrise": ["2026-12-14T06:38"] * 4,
            "sunset": ["2026-12-14T17:44"] * 4,
            "precipitation_probability_max": [5, 10, 60, 0],
        },
    }
    aqi = {"current": {"us_aqi": 74, "pm2_5": 22.8, "pm10": 41.0}}
    now = datetime(2026, 12, 14, 9, 15, tzinfo=IST)
    payload = build_weather_payload(forecast, aqi, now_local=now)

    assert payload["current"]["temp"] == 24
    assert payload["current"]["aqi"] == 74
    assert payload["current"]["aqi_label"] == "MODERATE"
    assert len(payload["hourly_strip"]) == 5
    assert payload["hourly_strip"][0]["time_label"] == "10:00"
    assert len(payload["daily_outlook"]) == 3
    assert payload["daily_outlook"][0]["day_label"] == "TOMORROW"


def test_sync_personal_os_readonly_fixture(tmp_path: Path):
    db_path = tmp_path / "fixture.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE schedule_blocks (
            id INTEGER PRIMARY KEY, plan_date TEXT, hour_slot TEXT,
            title TEXT, category TEXT, status TEXT, notes TEXT, updated_at TEXT
        );
        CREATE TABLE backlog_items (
            id INTEGER PRIMARY KEY, kind TEXT, title TEXT,
            status TEXT, time_bucket TEXT, notes TEXT, created_at TEXT
        );
        CREATE TABLE flashcards (
            id INTEGER PRIMARY KEY, deck TEXT, question TEXT, answer TEXT,
            interval_days INTEGER, ease_factor REAL, reps INTEGER,
            next_review_date TEXT, last_reviewed_at TEXT, created_at TEXT
        );
        CREATE TABLE finance_txns (id INTEGER PRIMARY KEY, amount_inr REAL);
        INSERT INTO schedule_blocks VALUES (1,'2026-12-14','09:00','Morning Walk','health','done','','');
        INSERT INTO schedule_blocks VALUES (2,'2026-12-14','10:30','Deep Work','focus','planned','Ship PR','');
        INSERT INTO backlog_items VALUES (1,'game','Skip Done','done','30m','','');
        INSERT INTO backlog_items VALUES (2,'book','Read DDIA','queued','30m','','');
        INSERT INTO flashcards VALUES (1,'Sci-ML','What is LoRA?','Low-rank adapters for fine-tuning.',0,2.5,0,'2026-12-14',NULL,'');
        INSERT INTO finance_txns VALUES (1, 99999);
        """
    )
    conn.commit()
    conn.close()

    out_dir = tmp_path / "data"
    out_dir.mkdir()
    (out_dir / "flashcards.json").write_text(
        json.dumps({"quotes": [{"quote": "Keep it simple", "author": "Test"}]}),
        encoding="utf-8",
    )

    summary = export_personal_os(db_path, out_dir, target_date="2026-12-14")
    assert summary["schedule_count"] == 2
    assert summary["backlog_count"] == 1
    assert summary["flashcard_count"] == 1

    tasks = json.loads((out_dir / "tasks.json").read_text(encoding="utf-8"))
    assert len(tasks["schedule_blocks"]) == 2
    assert tasks["backlog_items"][0]["title"] == "Read DDIA"
    assert "99999" not in json.dumps(tasks)

    fc = json.loads((out_dir / "flashcards.json").read_text(encoding="utf-8"))
    assert fc["flashcards"][0]["deck"] == "Sci-ML"
    assert len(fc["quotes"]) == 1


def test_schedule_window_and_flashcard_selection():
    blocks = [{"hour_slot": f"{8+i:02d}:00", "title": f"Task {i}", "status": "done" if i < 2 else "planned"} for i in range(9)]
    window, summary = select_schedule_window(blocks, current_hhmm="11:00", max_rows=6)
    assert len(window) == 6
    assert summary == "2/9 DONE"
    assert sum(1 for w in window if w["is_next"]) == 1

    now = datetime(2026, 12, 14, 10, 0, tzinfo=IST)
    card = select_study_card({"flashcards": [], "quotes": [{"quote": "Q1", "author": "A1"}]}, now)
    assert card["mode"] == "quote"


def test_render_dashboard_dimensions_and_grayscale(tmp_path: Path):
    out_dir = tmp_path / "output"
    meta = render_dashboard(
        config_path=REPO_ROOT / "config.json",
        data_dir=REPO_ROOT / "data",
        output_dir=out_dir,
        offline=True,
        card_index=0,
        override_hour=10,
    )
    assert meta["kindle_size"] == [1072, 1448]
    assert meta["landscape_size"] == [1448, 1072]

    preview_path = out_dir / "preview_landscape.png"
    kindle_path = out_dir / "dashboard.png"
    assert preview_path.exists() and kindle_path.exists()

    with Image.open(preview_path) as im:
        assert im.size == (1448, 1072)
        assert im.mode == "L"
        extrema = im.getextrema()
        assert extrema[1] - extrema[0] > 100  # non-blank contrast check

    with Image.open(kindle_path) as im:
        assert im.size == (1072, 1448)
        assert im.mode == "L"


def test_kindle_extension_uses_lf_line_endings():
    ext_root = REPO_ROOT / "kindle" / "extensions" / "desk-dashboard"
    text_files = [
        ext_root / "config.xml",
        ext_root / "menu.json",
        ext_root / "config.env",
        ext_root / "bin" / "dash.sh",
        ext_root / "bin" / "stop.sh",
    ]
    for path in text_files:
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"CRLF detected in {path}"


def test_armv7_elf_header_validator():
    valid_arm32 = b"\x7fELF\x01\x01\x01" + b"\x00" * 11 + b"\x28\x00" + b"\x00" * 10
    invalid_x64 = b"\x7fELF\x02\x01\x01" + b"\x00" * 11 + b"\x3e\x00" + b"\x00" * 10
    assert verify_armv7_elf(valid_arm32) is True
    assert verify_armv7_elf(invalid_x64) is False


def test_year_and_day_progress_and_github_parser():
    now = datetime(2026, 12, 14, 15, 0, tzinfo=IST)
    yp = compute_year_progress(now)
    assert yp["year"] == 2026
    assert 1 <= yp["current_week"] <= 52
    assert yp["days_left"] == 17
    assert len(yp["rows"]) == 2
    assert len(yp["rows"][0]) == 26 and len(yp["rows"][1]) == 26

    dp_mid = compute_day_progress(now, start_hour=7, end_hour=23)
    assert dp_mid["pct"] == 50
    assert compute_day_progress(datetime(2026, 12, 14, 4, 0, tzinfo=IST), 7, 23)["pct"] == 0
    assert compute_day_progress(datetime(2026, 12, 14, 23, 45, tzinfo=IST), 7, 23)["pct"] == 100

    html = "<div>42 contributions in the last year</div>" + "".join(
        f'<td data-date="2026-01-{i+1:02d}" data-level="{i % 5}"></td>' for i in range(14)
    )
    gh = parse_github_contributions(html, weeks=2)
    assert gh["total_year"] == 42
    assert gh["weeks"] == 2
    assert len(gh["columns"][0]) == 7

