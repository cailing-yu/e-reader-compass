"""Run read-only SQL checks against the packaged dashboard CSVs."""

import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SNAPSHOTS = {
    "device_specs": {
        "device_id": "device_id",
        "brand": "Brand",
        "model": "Model (Storage)",
    },
    "price_sources": {
        "device_id": "device_id",
        "price": "price_usd",
        "method": "method",
        "source_url": "source_url",
    },
    "dashboard": {
        "brand": "Brand",
        "model": "Model (Storage)",
        "price": "Price (USD)",
    },
}


def load_snapshots(connection):
    for table, columns in SNAPSHOTS.items():
        filename = "ereader_powerbi" if table == "dashboard" else table
        schema = ", ".join(f"{column} TEXT" for column in columns)
        placeholders = ", ".join("?" for column in columns)
        connection.execute(f"CREATE TABLE {table} ({schema})")
        with (ROOT / f"{filename}.csv").open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            missing = set(columns.values()) - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{filename}.csv is missing columns: {', '.join(sorted(missing))}")
            connection.executemany(
                f"INSERT INTO {table} VALUES ({placeholders})",
                (tuple(row[field].strip() or None for field in columns.values()) for row in reader),
            )


def main():
    with sqlite3.connect(":memory:") as connection:
        load_snapshots(connection)
        connection.executescript((ROOT / "validate_data.sql").read_text(encoding="utf-8"))
        issues = connection.execute(
            "SELECT * FROM validation_issues ORDER BY issue, record"
        ).fetchall()
        retained = connection.execute(
            "SELECT * FROM retained_dashboard_prices ORDER BY brand, model"
        ).fetchall()

    print(f"Validation issues: {len(issues)}")
    for issue, record in issues:
        print(f"  {issue}: {record}")

    print(f"Historical retained prices displayed in the dashboard: {len(retained)}")
    for device_id, brand, model, price in retained:
        print(f"  {brand} {model} | ${price} | {device_id}")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
