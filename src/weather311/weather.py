"""Daily weather ingestion logic (Open-Meteo archive API).

No cloud dependencies, so everything here is easy to unit-test.
"""
from __future__ import annotations

from datetime import date, timedelta

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
ARCHIVE_LAG_DAYS = 5   # daily archive data is about 5 days behind

# API variable name -> column name in our table
DAILY_VARIABLES = {
    "temperature_2m_max": "temp_max_c",
    "temperature_2m_min": "temp_min_c",
    "precipitation_sum": "precipitation_mm",
    "rain_sum": "rain_mm",
    "snowfall_sum": "snowfall_cm",
}


def plan_date_range(
    latest_loaded: date | None,
    today: date,
    default_start: date,
    lag_days: int = ARCHIVE_LAG_DAYS,
) -> tuple[date, date] | None:
    """Return the (start, end) dates still to load, or None when up to date."""
    start = default_start if latest_loaded is None else latest_loaded + timedelta(days=1)
    end = today - timedelta(days=lag_days)
    return (start, end) if start <= end else None


def build_params(latitude: float, longitude: float, start: date, end: date, timezone: str) -> dict:
    """Query parameters for the archive API (timezone is required for daily data)."""
    return {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "daily": ",".join(DAILY_VARIABLES),
        "timezone": timezone,
        "temperature_unit": "celsius",
        "precipitation_unit": "mm",
    }


def parse_daily(payload: dict) -> list[dict]:
    """Turn the API's column-oriented daily arrays into one dict per day."""
    daily = payload.get("daily")
    if not daily or "time" not in daily:
        raise ValueError("Response has no daily data")
    days = daily["time"]
    for api_name in DAILY_VARIABLES:
        if api_name not in daily:
            raise ValueError(f"Response is missing variable {api_name}")
        if len(daily[api_name]) != len(days):
            raise ValueError(f"Length mismatch for {api_name}")
    return [
        {"weather_date": day, **{column: daily[api_name][i] for api_name, column in DAILY_VARIABLES.items()}}
        for i, day in enumerate(days)
    ]


def fetch_daily(params: dict, http_get=None, timeout: int = 30) -> list[dict]:
    """Call the archive API and return parsed rows. `http_get` can be swapped in tests."""
    if http_get is None:
        import requests
        http_get = requests.get
    response = http_get(ARCHIVE_URL, params=params, timeout=timeout)
    response.raise_for_status()
    return parse_daily(response.json())