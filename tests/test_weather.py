from datetime import date

import pytest

from weather311.weather import ARCHIVE_URL, build_params, fetch_daily, parse_daily, plan_date_range

TODAY = date(2026, 12, 30)            # the archive end date is therefore 2026-12-25
ARCHIVE_END = date(2026, 12, 25)
DEFAULT_START = date(2022, 1, 1)


def sample_payload():
    return {
        "daily": {
            "time": ["2026-01-01", "2026-01-02"],
            "temperature_2m_max": [-3.1, 0.4],
            "temperature_2m_min": [-9.8, -5.0],
            "precipitation_sum": [4.2, 0.0],
            "rain_sum": [0.0, 0.0],
            "snowfall_sum": [3.0, None],
        }
    }


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


# ---- plan_date_range: the incremental-load logic ----

def test_first_load_starts_at_the_default_start_date():
    assert plan_date_range(None, TODAY, DEFAULT_START) == (DEFAULT_START, ARCHIVE_END)


def test_incremental_load_starts_the_day_after_the_latest_loaded_date():
    assert plan_date_range(date(2026, 12, 20), TODAY, DEFAULT_START) == (date(2026, 12, 21), ARCHIVE_END)


def test_nothing_to_load_when_already_up_to_date():
    assert plan_date_range(ARCHIVE_END, TODAY, DEFAULT_START) is None


def test_nothing_to_load_when_latest_is_beyond_the_archive_window():
    assert plan_date_range(date(2026, 12, 28), TODAY, DEFAULT_START) is None


def test_nothing_to_load_when_default_start_is_in_the_future():
    assert plan_date_range(None, TODAY, date(2027, 1, 1)) is None


# ---- parse_daily ----

def test_parse_daily_returns_one_row_per_day_and_keeps_missing_values_as_none():
    assert parse_daily(sample_payload()) == [
        {"weather_date": "2026-01-01", "temp_max_c": -3.1, "temp_min_c": -9.8,
         "precipitation_mm": 4.2, "rain_mm": 0.0, "snowfall_cm": 3.0},
        {"weather_date": "2026-01-02", "temp_max_c": 0.4, "temp_min_c": -5.0,
         "precipitation_mm": 0.0, "rain_mm": 0.0, "snowfall_cm": None},
    ]


def test_parse_daily_rejects_a_response_without_daily_data():
    with pytest.raises(ValueError, match="no daily data"):
        parse_daily({"error": True})


def test_parse_daily_rejects_arrays_of_different_lengths():
    payload = sample_payload()
    payload["daily"]["rain_sum"] = [0.0]
    with pytest.raises(ValueError, match="Length mismatch"):
        parse_daily(payload)


# ---- build_params and fetch_daily ----

def test_build_params_requests_all_daily_variables_with_a_timezone():
    params = build_params(45.5, -73.5, date(2026, 1, 1), date(2026, 1, 31), "America/Toronto")
    assert params["start_date"] == "2026-01-01"
    assert params["end_date"] == "2026-01-31"
    assert params["timezone"] == "America/Toronto"
    assert "snowfall_sum" in params["daily"].split(",")


def test_fetch_daily_calls_the_archive_api_and_parses_the_rows():
    calls = []

    def fake_get(url, params, timeout):
        calls.append((url, params))
        return FakeResponse(sample_payload())

    rows = fetch_daily({"latitude": 45.5}, http_get=fake_get)
    assert calls == [(ARCHIVE_URL, {"latitude": 45.5})]
    assert len(rows) == 2