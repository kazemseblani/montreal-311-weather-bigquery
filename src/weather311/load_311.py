"""Load the Montréal 311 requests CSV into BigQuery (raw layer).

Keeps only the columns the models need (street addresses are dropped), then
loads them as text. Typing and cleaning happen later, in dbt.

Run `python -m weather311.load_311 --dry-run` to test without any cloud account.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import tempfile
from pathlib import Path

DATASET = "raw_311"
TABLE = "requetes311"
DEFAULT_CSV = Path("data/raw/requetes311.csv")

# Source columns to keep, in this order. Address columns are deliberately absent.
KEEP_COLUMNS = [
    "ID_UNIQUE",
    "NATURE",
    "ACTI_NOM",
    "ARRONDISSEMENT",
    "UNITE_RESP_PARENT",
    "PROVENANCE_ORIGINALE",
    "DDS_DATE_CREATION",
    "DERNIER_STATUT",
    "DATE_DERNIER_STATUT",
]


def column_indexes(header: list[str], keep: list[str] = KEEP_COLUMNS) -> list[int]:
    """Positions of the kept columns in the source header, in `keep` order."""
    missing = [column for column in keep if column not in header]
    if missing:
        raise ValueError(f"Source file is missing columns: {', '.join(missing)}")
    return [header.index(column) for column in keep]


def trim_csv(source: Path, target: Path, keep: list[str] = KEEP_COLUMNS) -> int:
    """Write a copy of `source` with only the `keep` columns. Returns the data row count."""
    with source.open(newline="", encoding="utf-8-sig") as src, \
            target.open("w", newline="", encoding="utf-8") as dst:
        reader = csv.reader(src)
        header = next(reader, None)
        if header is None:
            raise ValueError("Source file is empty")
        indexes = column_indexes(header, keep)
        writer = csv.writer(dst)
        writer.writerow(keep)
        count = 0
        for row in reader:
            writer.writerow([row[i] if i < len(row) else "" for i in indexes])
            count += 1
    return count


def load_csv(client, table_id: str, path: Path) -> None:
    """Replace the table with the file's contents (a batch load job, not DML)."""
    from google.cloud import bigquery

    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.CSV,
        skip_leading_rows=1,
        schema=[bigquery.SchemaField(column, "STRING") for column in KEEP_COLUMNS],
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        allow_quoted_newlines=True,
        encoding="UTF-8",
    )
    with path.open("rb") as handle:
        client.load_table_from_file(handle, table_id, job_config=job_config).result()


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="Path to requetes311.csv")
    parser.add_argument("--project", default=os.environ.get("GCP_PROJECT_ID"), help="GCP project ID")
    parser.add_argument("--dry-run", action="store_true", help="Trim the file and report, without touching BigQuery")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    if not args.csv.exists():
        print(f"CSV not found: {args.csv}")
        return 1

    client = None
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

    with tempfile.TemporaryDirectory() as folder:
        trimmed = Path(folder) / "requetes311_trimmed.csv"
        rows = trim_csv(args.csv, trimmed)
        print(f"Kept {len(KEEP_COLUMNS)} columns for {rows:,} rows ({trimmed.stat().st_size / 1_048_576:.0f} MB)")

        if args.dry_run:
            return 0

        client.create_dataset(bigquery.Dataset(f"{args.project}.{DATASET}"), exists_ok=True)
        table_id = f"{args.project}.{DATASET}.{TABLE}"
        print(f"Uploading to {table_id} (this can take a few minutes)")
        load_csv(client, table_id, trimmed)
        print(f"Loaded {client.get_table(table_id).num_rows:,} rows into {table_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())