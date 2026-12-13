"""Read-only sync from AGY Personal OS SQLite database to dashboard JSON files."""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(r"D:\personal-os\data\personal_os.db")
REPO_ROOT = Path(__file__).resolve().parent.parent
IST = timezone(timedelta(hours=5, minutes=30))


def _connect_readonly(db_path: Path) -> sqlite3.Connection:
    if not db_path.exists():
        raise FileNotFoundError(f"Personal OS database not found: {db_path}")
    resolved = db_path.resolve().as_posix()
    conn = sqlite3.connect(f"file:{resolved}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def export_personal_os(
    db_path: Path,
    out_dir: Path,
    target_date: str | None = None,
) -> dict[str, Any]:
    """Export schedule_blocks, backlog_items, and flashcards strictly read-only."""
    today_ist = target_date or datetime.now(IST).strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)

    conn = _connect_readonly(db_path)
    try:
        # Select today's schedule_blocks, falling back to latest plan_date if empty.
        rows = conn.execute(
            """
            SELECT plan_date, hour_slot, title, category, status, notes
            FROM schedule_blocks
            WHERE plan_date = ?
            ORDER BY hour_slot ASC
            """,
            (today_ist,),
        ).fetchall()

        plan_date = today_ist
        if not rows:
            latest = conn.execute(
                "SELECT MAX(plan_date) AS latest_date FROM schedule_blocks"
            ).fetchone()
            if latest and latest["latest_date"]:
                plan_date = str(latest["latest_date"])
                rows = conn.execute(
                    """
                    SELECT plan_date, hour_slot, title, category, status, notes
                    FROM schedule_blocks
                    WHERE plan_date = ?
                    ORDER BY hour_slot ASC
                    """,
                    (plan_date,),
                ).fetchall()

        schedule_blocks = [
            {
                "hour_slot": str(r["hour_slot"] or ""),
                "title": str(r["title"] or ""),
                "category": str(r["category"] or "general"),
                "status": str(r["status"] or "planned"),
                "notes": str(r["notes"] or ""),
            }
            for r in rows
        ]

        backlog_rows = conn.execute(
            """
            SELECT kind, title, status, time_bucket, notes
            FROM backlog_items
            WHERE LOWER(COALESCE(status, '')) != 'done'
            ORDER BY id ASC
            """
        ).fetchall()
        backlog_items = [
            {
                "kind": str(r["kind"] or "task"),
                "title": str(r["title"] or ""),
                "status": str(r["status"] or "queued"),
                "time_bucket": str(r["time_bucket"] or ""),
                "notes": str(r["notes"] or ""),
            }
            for r in backlog_rows
        ]

        flashcard_rows = conn.execute(
            """
            SELECT id, deck, question, answer, next_review_date, reps
            FROM flashcards
            ORDER BY COALESCE(next_review_date, '9999-12-31') ASC, COALESCE(reps, 0) ASC, id ASC
            """
        ).fetchall()
        flashcards = [
            {
                "id": int(r["id"]),
                "deck": str(r["deck"] or "Study"),
                "question": str(r["question"] or ""),
                "answer": str(r["answer"] or ""),
                "next_review_date": str(r["next_review_date"] or ""),
                "reps": int(r["reps"] or 0),
            }
            for r in flashcard_rows
        ]
    finally:
        conn.close()

    tasks_payload = {
        "plan_date": plan_date,
        "synced_at": datetime.now(IST).isoformat(timespec="seconds"),
        "source": "personal_os.db",
        "schedule_blocks": schedule_blocks,
        "backlog_items": backlog_items,
    }
    tasks_path = out_dir / "tasks.json"
    tasks_path.write_text(json.dumps(tasks_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    flashcards_path = out_dir / "flashcards.json"
    existing_quotes: list[dict[str, str]] = []
    if flashcards_path.exists():
        try:
            existing = json.loads(flashcards_path.read_text(encoding="utf-8"))
            if isinstance(existing.get("quotes"), list):
                existing_quotes = existing["quotes"]
        except Exception:
            existing_quotes = []

    flashcards_payload = {
        "synced_at": datetime.now(IST).isoformat(timespec="seconds"),
        "source": "personal_os.db",
        "flashcards": flashcards,
        "quotes": existing_quotes,
    }
    flashcards_path.write_text(
        json.dumps(flashcards_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    return {
        "plan_date": plan_date,
        "schedule_count": len(schedule_blocks),
        "backlog_count": len(backlog_items),
        "flashcard_count": len(flashcards),
    }


def git_push_updates(repo_root: Path, summary: dict[str, Any]) -> None:
    """Stage data/*.json, commit if changed, and push to current remote."""
    subprocess.run(
        ["git", "add", "data/tasks.json", "data/flashcards.json"],
        cwd=repo_root,
        check=True,
    )
    diff = subprocess.run(
        ["git", "diff", "--cached", "--quiet"],
        cwd=repo_root,
        check=False,
    )
    if diff.returncode == 0:
        print("No changes in data/tasks.json or data/flashcards.json; skipping commit.")
        return

    msg = (
        f"Sync Personal OS ({summary['plan_date']}: "
        f"{summary['schedule_count']} blocks, {summary['backlog_count']} queued, "
        f"{summary['flashcard_count']} flashcards)"
    )
    subprocess.run(["git", "commit", "-m", msg], cwd=repo_root, check=True)
    subprocess.run(["git", "push"], cwd=repo_root, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync Personal OS data (read-only) to Kindle dashboard JSON.")
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "data")
    parser.add_argument("--date", type=str, default=None, help="Target plan_date YYYY-MM-DD")
    parser.add_argument("--push", action="store_true", help="Commit and push updated JSON files")
    args = parser.parse_args()

    summary = export_personal_os(args.db_path, args.out_dir, target_date=args.date)
    print(
        f"Synced Personal OS -> plan_date={summary['plan_date']}, "
        f"schedule={summary['schedule_count']}, backlog={summary['backlog_count']}, "
        f"flashcards={summary['flashcard_count']}"
    )
    if args.push:
        git_push_updates(REPO_ROOT, summary)


if __name__ == "__main__":
    main()
