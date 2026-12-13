# Kindle E-Ink Desk Dashboard (PW3 · Landscape)

Serverless, zero-cost e-ink desk dashboard built for **Kindle Paperwhite 7th Gen (PW3, `1072 × 1448`, fw `5.16.2.1.1`)** in **landscape** orientation.

- **Weather & Air Quality:** Live temp, feels-like, humidity, wind, sunrise/sunset, US AQI + PM2.5, 10-hour forecast strip, and 3-day outlook via Open-Meteo (no API key required).
- **Today's Schedule & Queue:** Time-windowed daily schedule blocks + Personal Backlog strip, editable via `data/tasks.json` or synced read-only from AGY Personal OS (`scripts/sync_personal_os.py`).
- **Study Flashcard / Daily Principle:** Rotates SM-2 flashcards from `data/flashcards.json` (with curated quote fallback).
- **Zero-Server Hosting:** GitHub Actions renders `output/dashboard.png` every 30 minutes and publishes to GitHub Pages.
- **PW3 TLS Fix Included:** `scripts/fetch_kindle_binaries.py` bundles a 32-bit ARMv7 static `curl` + `cacert.pem` so fw `5.16.2.1.1` fetches modern HTTPS directly.

See [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md) for full jailbreak, GitHub Pages, and USB install steps.
