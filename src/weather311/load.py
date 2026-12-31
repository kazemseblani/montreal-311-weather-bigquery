"""Incrementally load daily Montréal weather from Open-Meteo into BigQuery.

Run `python -m weather311.load --dry-run` to test without any cloud account.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime, timezone

from weather311.weather import build_params, fetch_daily, plan_date_range

MONTREAL_LATITUDE, MONTREAL_LONGITUDE = 45.5017, -73.5673
TIMEZONE = "America/Toronto"
DEFAULT_START = date(2022, 1, 1)   # align with the first 311 request date you load
DATASET = "weather_311"
TABLE = "weather_daily"


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=os.environ.get("GCP_PROJECT_ID"), help="GCP project ID")
    parser.add_argument("--start-date", type=date.fromisoformat, default=DEFAULT_START)
    parser.add_argument("--dry-run", action="store_true", help="Fetch and print, without touching BigQuery")
    parser.add_argument("--partition", action="store_true",
                        help="Partition by weather_date (not for the sandbox, which expires old partitions)")
    return parser.parse_args(argv)


def latest_loaded_date(client, table_id: str) -> date | None:
    """Most recent weather_date already loaded, or None if the table is missing or empty."""
    from google.api_core.exceptions import NotFound
    try:
        rows = list(client.query(f"SELECT MAX(weather_date) AS latest FROM `{table_id}`").result())
    except NotFound:
        return None
    return rows[0].latest


def load_rows(client, table_id: str, rows: list[dict], partition: bool) -> None:
    """Append rows with a batch load job (all-or-nothing, and not a DML statement)."""
    from google.cloud import bigquery

    loaded_at = datetime.now(timezone.utc).isoformat()
    payload = [{**row, "loaded_at": loaded_at} for row in rows]
    schema = [
        bigquery.SchemaField("weather_date", "DATE", mode="REQUIRED"),
        bigquery.SchemaField("temp_max_c", "FLOAT"),
        bigquery.SchemaField("temp_min_c", "FLOAT"),
        bigquery.SchemaField("precipitation_mm", "FLOAT"),
        bigquery.SchemaField("rain_mm", "FLOAT"),
        bigquery.SchemaField("snowfall_cm", "FLOAT"),
        bigquery.SchemaField("loaded_at", "TIMESTAMP"),
    ]
    job_config = bigquery.LoadJobConfig(
        schema=schema,
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
    )
    if partition:
        job_config.time_partitioning = bigquery.TimePartitioning(
            type_=bigquery.TimePartitioningType.DAY, field="weather_date"
        )
    client.load_table_from_json(payload, table_id, job_config=job_config).result()


def main(argv=None) -> int:
    args = parse_args(argv)
    client, table_id, latest = None, None, None

    if not args.dry_run:
        if not args.project:
            print("Set --project or the GCP_PROJECT_ID environment variable.")
            return 1
        try:
            from google.cloud import bigquery
        except ImportError:
            print('BigQuery client not installed. Run: pip install -e ".[gcp]"')
            return 1
        client = bigquery.Client(project=args.project)
        client.create_dataset(bigquery.Dataset(f"{args.project}.{DATASET}"), exists_ok=True)
        table_id = f"{args.project}.{DATASET}.{TABLE}"
        latest = latest_loaded_date(client, table_id)

    window = plan_date_range(latest, date.today(), args.start_date)
    if window is None:
        print("Nothing to load: weather is up to date.")
        return 0

    start, end = window
    print(f"Fetching weather from {start} to {end}")
    rows = fetch_daily(build_params(MONTREAL_LATITUDE, MONTREAL_LONGITUDE, start, end, TIMEZONE))
    print(f"Fetched {len(rows)} days")

    if args.dry_run:
        for row in rows[:5]:
            print(row)
        return 0

    load_rows(client, table_id, rows, args.partition)
    print(f"Loaded {len(rows)} rows into {table_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())