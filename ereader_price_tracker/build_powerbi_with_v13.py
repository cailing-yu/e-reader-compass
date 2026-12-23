import re
import sys
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openpyxl import load_workbook

import build_powerbi as base
import build_powerbi_complete as complete

ROOT = Path(__file__).resolve().parent
V13_NAME = "Ereader_Database_Master_V13_Colors.xlsx"

V13_FIELDS = {
    "Brand": "Brand",
    "Screen Size (in)": "Screen Size",
    "Storage (GB)": "Storage (GB)",
    "Weight (g)": "Weight (g)",
    "B&W PPI": "B&W PPI",
    "Color PPI": "Color PPI",
    "Battery (mAh)": "Battery (mAh)",
    "Frontlight": "Has Frontlight_EN",
    "Waterproof": "Waterproof_EN",
    "Colors": "Colors_EN",
    "OS Type": "OS Type_EN",
    "Stylus": "Stylus Support_EN",
    "Library NA": "Library NA_EN",
    "Library CN": "Library CN_EN",
    "Push Methods": "Push Methods_EN",
}

AUDIT_FIELDS = [
    "device_id", "price_usd", "method", "source_url",
    "collected_at_utc", "note",
]

ALIASES = {
    ("supernote", "nomada6x2"): "nomad",
    ("supernote", "a6x2nomad"): "nomad",
    ("readmoo", "mooinkpro2"): "mooinkpro2103",
}

def key_text(value):
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    return re.sub(r"[^a-z0-9\u3400-\u9fff]", "", text)

def identity(brand, model, storage):
    brand_key = key_text(brand)
    if brand_key in {"boox", "onyx", "onyxboox"}:
        brand_key = "boox"

    model = re.sub(r"\s*\(\s*\d+\s*GB\s*\)\s*$", "", str(model), flags=re.I)
    model_key = key_text(model)
    prefixes = ("onyxboox", "boox") if brand_key == "boox" else (brand_key,)
    for prefix in prefixes:
        if model_key.startswith(prefix) and len(model_key) > len(prefix):
            model_key = model_key[len(prefix):]
            break

    model_key = ALIASES.get((brand_key, model_key), model_key)
    return brand_key, model_key, int(storage)

def source_path():
    if len(sys.argv) == 2:
        candidate = Path(sys.argv[1]).expanduser()
        if candidate.is_file():
            return candidate
        raise SystemExit(f"Workbook not found: {candidate}")
    for folder in (ROOT, ROOT.parent):
        candidate = folder / V13_NAME
        if candidate.is_file():
            return candidate
    raise SystemExit(
        f"Could not find {V13_NAME} in {ROOT} or {ROOT.parent}. "
        "Pass its full path as the first argument."
    )

def read_v13(path):
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = book[book.sheetnames[0]]
        rows = sheet.values
        header = [str(x).strip() if x is not None else "" for x in next(rows)]
        required = {"Model", "Price (USD)", *V13_FIELDS.values()}
        if missing := required.difference(header):
            raise SystemExit("V13 is missing columns: " + ", ".join(sorted(missing)))

        output = []
        for values in rows:
            record = dict(zip(header, values))
            if record["Brand"] is None or record["Model"] is None:
                continue
            spec = {
                dest: record[src] if record[src] is not None else ""
                for dest, src in V13_FIELDS.items()
            }
            storage = int(spec["Storage (GB)"])
            model = str(record["Model"]).strip()
            size = float(spec["Screen Size (in)"])
            spec["Model (Storage)"] = f"{model} ({storage}GB)"
            spec["Size Segment"] = (
                "Pocket" if size < 7 else "Standard" if size < 10 else "Productivity"
            )
            spec["spec_source"] = path.name

            try:
                amount = Decimal(str(record["Price (USD)"]))
                old_price = f"{amount:.2f}" if amount.is_finite() and amount > 0 else ""
            except InvalidOperation:
                old_price = ""

            output.append((identity(spec["Brand"], model, storage), spec, old_price))
        return output
    finally:
        book.close()

def main():
    path = source_path()
    historical_rows = read_v13(path)
    complete.report.main()

    # The complete report populates these definitions, including the nine added brands.
    current = {
        identity(spec["Brand"], spec["Model (Storage)"], spec["Storage (GB)"]): dict(spec)
        for spec in base.DEVICES
    }

    import csv
    with (ROOT / "price_sources.csv").open(encoding="utf-8-sig", newline="") as file:
        audit = {row["device_id"]: row for row in csv.DictReader(file)}

    matched = added = 0
    history = []
    known_ids = {spec["device_id"] for spec in current.values()}

    for key, old_spec, old_price in historical_rows:
        if key in current:
            matched += 1
        else:
            device_id = "v13-" + "-".join(map(str, key))
            if device_id in known_ids:
                raise SystemExit(f"Unexpected device ID collision: {device_id}")
            known_ids.add(device_id)
            current[key] = {**old_spec, "device_id": device_id}
            added += 1

        device_id = current[key]["device_id"]
        if old_price:
            history.append({
                "device_id": device_id,
                "model": old_spec["Model (Storage)"],
                "historical_price_usd": old_price,
                "source_file": path.name,
                "snapshot_date": "",
            })
            if not audit.get(device_id, {}).get("price_usd"):
                audit[device_id] = {
                    "device_id": device_id,
                    "price_usd": old_price,
                    "method": "v13_historical",
                    "source_url": path.name,
                    "collected_at_utc": "",
                    "note": "Historical V13 workbook price; snapshot date unknown",
                }

    specs = list(current.values())
    display_rows = [
        {**spec, "Price (USD)": audit.get(spec["device_id"], {}).get("price_usd", "")}
        for spec in specs
    ]
    base.write_csv(
        "device_specs.csv",
        ["device_id", "csv_model", "price_source", "spec_source", *base.SPEC_FIELDS],
        specs,
    )
    base.write_csv("ereader_powerbi.csv", base.DISPLAY, display_rows)
    base.write_csv("price_sources.csv", AUDIT_FIELDS, [
        audit.get(spec["device_id"], {"device_id": spec["device_id"], "method": "missing"})
        for spec in specs
    ])
    base.write_csv("v13_price_history.csv", [
        "device_id", "model", "historical_price_usd", "source_file", "snapshot_date",
    ], history)
    print(f"V13: {len(historical_rows)} rows, {matched} matched, {added} added.")
    print(f"Final comparison table: {len(specs)} unique devices.")

if __name__ == "__main__":
    main()
