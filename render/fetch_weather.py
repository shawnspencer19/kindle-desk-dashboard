"""Open-Meteo Weather + Air Quality fetcher with offline cache fallback."""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AQI_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

WMO_MAP: dict[int, tuple[str, str]] = {
    0: ("Clear Sky", "sun"),
    1: ("Mainly Clear", "sun"),
    2: ("Partly Cloudy", "partly_cloudy"),
    3: ("Overcast", "cloud"),
    45: ("Fog", "fog"),
    48: ("Rime Fog", "fog"),
    51: ("Light Drizzle", "drizzle"),
    53: ("Drizzle", "drizzle"),
    55: ("Dense Drizzle", "drizzle"),
    56: ("Freezing Drizzle", "drizzle"),
    57: ("Freezing Drizzle", "drizzle"),
    61: ("Light Rain", "rain"),
    63: ("Moderate Rain", "rain"),
    65: ("Heavy Rain", "rain"),
    66: ("Freezing Rain", "rain"),
    67: ("Heavy Frz Rain", "rain"),
    71: ("Light Snow", "snow"),
    73: ("Moderate Snow", "snow"),
    75: ("Heavy Snow", "snow"),
    77: ("Snow Grains", "snow"),
    80: ("Light Showers", "rain"),
    81: ("Rain Showers", "rain"),
    82: ("Heavy Showers", "rain"),
    85: ("Snow Showers", "snow"),
    86: ("Heavy Snow Shwr", "snow"),
    95: ("Thunderstorm", "storm"),
    96: ("T-Storm & Hail", "storm"),
    99: ("Severe T-Storm", "storm"),
}


def map_wmo(code: int, is_day: int = 1) -> tuple[str, str]:
    """Map WMO weather code to (label, icon_key)."""
    label, icon = WMO_MAP.get(int(code), ("Cloudy", "cloud"))
    if icon == "sun" and int(is_day) == 0:
        return (label, "moon")
    return (label, icon)


def classify_us_aqi(aqi: int | float | None) -> str:
    """Return concise US AQI category label."""
    if aqi is None:
        return "N/A"
    val = float(aqi)
    if val <= 50:
        return "GOOD"
    if val <= 100:
        return "MODERATE"
    if val <= 150:
        return "SENSITIVE"
    if val <= 200:
        return "UNHEALTHY"
    if val <= 300:
        return "VERY UNHEALTHY"
    return "HAZARDOUS"


def _get_json(url: str, params: dict[str, Any], timeout: int = 15, retries: int = 2) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, params=params, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.0 * (attempt + 1))
    assert last_err is not None
    raise last_err


def _hhmm(iso_str: str | None) -> str:
    if not iso_str or "T" not in iso_str:
        return "--:--"
    return iso_str.split("T", 1)[1][:5]


def build_weather_payload(
    forecast_json: dict[str, Any],
    aqi_json: dict[str, Any],
    now_local: datetime | None = None,
) -> dict[str, Any]:
    """Transform raw Open-Meteo Forecast + Air Quality responses into template context."""
    ist_tz = timezone(timedelta(hours=5, minutes=30))
    now = now_local or datetime.now(ist_tz)

    cur = forecast_json.get("current", {})
    aqi_cur = aqi_json.get("current", {})
    daily = forecast_json.get("daily", {})
    hourly = forecast_json.get("hourly", {})

    cur_code = int(cur.get("weather_code", 0))
    is_day = int(cur.get("is_day", 1))
    cur_label, cur_icon = map_wmo(cur_code, is_day=is_day)

    aqi_val = aqi_cur.get("us_aqi")
    aqi_int = int(round(aqi_val)) if aqi_val is not None else None
    pm25_val = aqi_cur.get("pm2_5")
    pm25_int = int(round(pm25_val)) if pm25_val is not None else None

    sunrises = daily.get("sunrise", [])
    sunsets = daily.get("sunset", [])

    current_block = {
        "temp": int(round(float(cur.get("temperature_2m", 0)))),
        "feels_like": int(round(float(cur.get("apparent_temperature", 0)))),
        "humidity": int(round(float(cur.get("relative_humidity_2m", 0)))),
        "wind_kmh": int(round(float(cur.get("wind_speed_10m", 0)))),
        "condition": cur_label,
        "icon": cur_icon,
        "aqi": aqi_int,
        "aqi_label": classify_us_aqi(aqi_int),
        "pm25": pm25_int,
        "sunrise": _hhmm(sunrises[0] if sunrises else None),
        "sunset": _hhmm(sunsets[0] if sunsets else None),
    }

    # Build 5 upcoming 2-hour slots starting from next rounded 2h or +1h mark
    h_times = hourly.get("time", [])
    h_temps = hourly.get("temperature_2m", [])
    h_codes = hourly.get("weather_code", [])
    h_rains = hourly.get("precipitation_probability", [])

    now_hour_key = now.strftime("%Y-%m-%dT%H:00")
    start_idx = 0
    for idx, t_str in enumerate(h_times):
        if t_str > now_hour_key:
            start_idx = idx
            break

    hourly_strip: list[dict[str, Any]] = []
    for offset in range(0, 10, 2):
        idx = start_idx + offset
        if idx >= len(h_times):
            break
        t_str = h_times[idx]
        hh = int(t_str.split("T", 1)[1][:2]) if "T" in t_str else 12
        slot_is_day = 1 if 6 <= hh < 18 else 0
        _, h_icon = map_wmo(int(h_codes[idx]), is_day=slot_is_day)
        rain_pct = int(round(float(h_rains[idx] or 0))) if idx < len(h_rains) else 0
        hourly_strip.append(
            {
                "time_label": f"{hh:02d}:00",
                "temp": int(round(float(h_temps[idx]))),
                "icon": h_icon,
                "rain_pct": rain_pct,
            }
        )
        if len(hourly_strip) == 5:
            break

    # Build 3-day outlook (skip today index 0 if 4 days returned, or take 1..3)
    d_dates = daily.get("time", [])
    d_codes = daily.get("weather_code", [])
    d_mins = daily.get("temperature_2m_min", [])
    d_maxs = daily.get("temperature_2m_max", [])
    d_rains = daily.get("precipitation_probability_max", [])

    slice_start = 1 if len(d_dates) >= 4 else 0
    slice_end = min(slice_start + 3, len(d_dates))

    raw_days: list[dict[str, Any]] = []
    for i in range(slice_start, slice_end):
        dt = datetime.strptime(d_dates[i], "%Y-%m-%d")
        day_label = "TOMORROW" if i == 1 else dt.strftime("%a %d").upper()
        _, d_icon = map_wmo(int(d_codes[i]), is_day=1)
        raw_days.append(
            {
                "day_label": day_label,
                "icon": d_icon,
                "min_temp": int(round(float(d_mins[i]))),
                "max_temp": int(round(float(d_maxs[i]))),
                "rain_pct": int(round(float(d_rains[i] or 0))) if i < len(d_rains) else 0,
            }
        )

    if raw_days:
        global_min = min(d["min_temp"] for d in raw_days)
        global_max = max(d["max_temp"] for d in raw_days)
        span = max(1, global_max - global_min)
        for d in raw_days:
            left = round(((d["min_temp"] - global_min) / span) * 100, 1)
            width = max(12.0, round(((d["max_temp"] - d["min_temp"]) / span) * 100, 1))
            if left + width > 100.0:
                left = max(0.0, 100.0 - width)
            d["bar_left_pct"] = left
            d["bar_width_pct"] = width

    return {
        "stale": False,
        "fetched_at": now.isoformat(timespec="seconds"),
        "current": current_block,
        "hourly_strip": hourly_strip,
        "daily_outlook": raw_days,
    }


def _offline_fallback(cache_path: Path | None) -> dict[str, Any]:
    if cache_path and cache_path.exists():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            cached["stale"] = True
            return cached
        except Exception:
            pass
    return {
        "stale": True,
        "fetched_at": "",
        "current": {
            "temp": 26,
            "feels_like": 26,
            "humidity": 50,
            "wind_kmh": 8,
            "condition": "Offline Cache",
            "icon": "partly_cloudy",
            "aqi": None,
            "aqi_label": "N/A",
            "pm25": None,
            "sunrise": "06:38",
            "sunset": "17:44",
        },
        "hourly_strip": [],
        "daily_outlook": [],
    }


def fetch_weather(
    location_cfg: dict[str, Any],
    cache_path: Path | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """Fetch live weather + AQI from Open-Meteo, caching and falling back safely."""
    if offline:
        return _offline_fallback(cache_path)

    lat = location_cfg["latitude"]
    lon = location_cfg["longitude"]
    tz = location_cfg.get("timezone", "Asia/Kolkata")

    try:
        forecast = _get_json(
            FORECAST_URL,
            {
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day",
                "hourly": "temperature_2m,weather_code,precipitation_probability",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,precipitation_probability_max",
                "timezone": tz,
                "forecast_days": 4,
            },
        )
        aqi = _get_json(
            AQI_URL,
            {
                "latitude": lat,
                "longitude": lon,
                "current": "us_aqi,pm2_5,pm10",
                "timezone": tz,
            },
        )
        payload = build_weather_payload(forecast, aqi)
        if cache_path:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return payload
    except Exception:
        return _offline_fallback(cache_path)
