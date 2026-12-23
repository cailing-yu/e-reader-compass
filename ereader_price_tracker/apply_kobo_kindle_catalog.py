"""Merge the Kobo/Kindle catalog into existing dashboard CSVs by device_id."""
import csv
import sys
from pathlib import Path

CATALOG = Path(__file__).with_name("Kobo_Kindle_US_Catalog.csv")
ROOT = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else Path.cwd()

def read(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)

def write(path, fields, rows):
    temp = path.with_suffix(".csv.tmp")
    with temp.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)

def index(rows):
    result = {row["device_id"]: row for row in rows}
    if len(result) != len(rows):
        raise SystemExit("Duplicate device IDs found. No files updated.")
    return result

def main():
    specs_path = ROOT / "device_specs.csv"
    prices_path = ROOT / "price_sources.csv"
    specs_fields, spec_rows = read(specs_path)
    price_fields, price_rows = read(prices_path)
    _, catalog_rows = read(CATALOG)
    specs, prices, catalog = map(index, (spec_rows, price_rows, catalog_rows))
    display = [key for key in specs_fields
               if key not in {"device_id", "csv_model", "price_source", "spec_source"}]
    display.insert(display.index("Screen Size (in)") + 1, "Price (USD)")
    for key in ("stock_status", "quote_basis", "checked_date", "official_check_url"):
        if key not in price_fields:
            price_fields.append(key)
    for ident, row in catalog.items():
        old = prices.get(ident, {})
        preserve = row["quote_basis"] == "retained_previous"
        if preserve and old.get("price_usd"):
            price = old["price_usd"]
            source = old.get("source_url", "")
            method = "historical_retained"
            timestamp = old.get("collected_at_utc", "")
        else:
            price = row["Price (USD)"]
            source = row["price_source"]
            method = row["method"]
            timestamp = row["collected_at_utc"]
        specs[ident] = {
            **specs.get(ident, {}),
            **{key: row.get(key, "") for key in specs_fields},
        }
        prices[ident] = {
            **old, "device_id": ident, "price_usd": price, "method": method,
            "source_url": source, "collected_at_utc": timestamp,
            "note": row["note"], "stock_status": row["stock_status"],
            "quote_basis": row["quote_basis"], "checked_date": row["checked_date"],
            "official_check_url": row["official_check_url"],
        }

    output = [
        {**spec, "Price (USD)": prices.get(ident, {}).get("price_usd", "")}
        for ident, spec in specs.items()
    ]
    write(specs_path, specs_fields, specs.values())
    write(prices_path, price_fields, prices.values())
    write(ROOT / "ereader_powerbi.csv", display, output)
    chart = ROOT / "build_interactive_chart.py"
    if chart.exists():
        text = chart.read_text(encoding="utf-8")
        revised = text.replace(
            'method === "v13_historical"',
            '["v13_historical", "historical_retained"].includes(method)',
        )
        if revised != text:
            compile(revised, str(chart), "exec")
            chart.write_text(revised, encoding="utf-8")
    print(f"Updated {len(catalog)} Kobo/Kindle configurations; {len(output)} total devices.")

if __name__ == "__main__":
    main()
