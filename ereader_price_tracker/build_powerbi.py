import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRICE_CSV = ROOT / "price_history.csv"
BIGME = "https://store.bigme.vip/products/"
UNKNOWN = "Unknown"

DISPLAY = [
    "Brand", "Model (Storage)", "Screen Size (in)", "Price (USD)",
    "Storage (GB)", "Weight (g)", "B&W PPI", "Color PPI",
    "Battery (mAh)", "Frontlight", "Waterproof", "Colors", "OS Type",
    "Stylus", "Library NA", "Library CN", "Push Methods", "Size Segment",
]
SPEC_FIELDS = [field for field in DISPLAY if field != "Price (USD)"]


def device(device_id, csv_model, source, brand, model, screen, storage,
           weight, color_ppi, battery, frontlight, colors, os_type,
           stylus, push_methods):
    segment = "Pocket" if screen < 7 else "Standard" if screen < 10 else "Productivity"
    return {
        "device_id": device_id,
        "csv_model": csv_model,
        "price_source": source,
        "Brand": brand,
        "Model (Storage)": f"{model} ({storage}GB)",
        "Screen Size (in)": screen,
        "Storage (GB)": storage,
        "Weight (g)": weight,
        "B&W PPI": 300,
        "Color PPI": color_ppi,
        "Battery (mAh)": battery,
        "Frontlight": frontlight,
        "Waterproof": UNKNOWN,
        "Colors": colors,
        "OS Type": os_type,
        "Stylus": stylus,
        "Library NA": UNKNOWN,
        "Library CN": UNKNOWN,
        "Push Methods": push_methods,
        "Size Segment": segment,
    }


DEVICES = [
    device(
        "bigme-b751c-s-64gb", "Bigme B751C S",
        BIGME + "bigme-b751c-s-upgraded-7inch-color-ereder-with-android-14-os",
        "Bigme", "B751C S", 7, 64, 220, 150, 3050, "Yes",
        "Black, White", "Android 14", "Yes (capacitive)", UNKNOWN,
    ),
    device(
        "bigme-b6-color-64gb", "Bigme B6 Color 64GB",
        BIGME + "bigme-b6-ai-color-ereader-with-android-14os",
        "Bigme", "B6 Color", 6, 64, 176, 150, 2100, "Yes",
        "Black, White, Green", "Android 14", UNKNOWN, "USB, Wi-Fi",
    ),
    device(
        "bigme-b6-pro-color-256gb", "Bigme B6 Pro",
        BIGME + "bigme-b6-pro-6premium-color-ebook-reader-with-up-to-75fps",
        "Bigme", "B6 Pro Color", 6, 256, 176, 150, 2120, "Yes",
        "Black, White", "Android 14", "Yes", UNKNOWN,
    ),
    device(
        "supernote-nomad-32gb", "Supernote Nomad",
        "https://supernote.com/products/supernote-nomad?country=US",
        "Supernote", "Nomad", 7.8, 32, 266, "", 2700, "No",
        "White, Crystal (transparent)", "Chauvet (Android 11-based)",
        "Yes", "Wi-Fi browser transfer; cloud sync",
    ),
]


def latest_prices():
    ids = {
        (d["csv_model"].casefold(), d["price_source"]): d["device_id"]
        for d in DEVICES
    }
    latest = {}
    skipped = 0
    with PRICE_CSV.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required = {"model", "source", "price", "currency", "collected_at_utc"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("price_history.csv is missing required columns.")

        for row in reader:
            key = (row["model"].strip().casefold(), row["source"].strip())
            device_id = ids.get(key)
            if not device_id or row["currency"].strip().upper() != "USD":
                continue
            try:
                price = Decimal(row["price"])
                timestamp = datetime.fromisoformat(
                    row["collected_at_utc"].strip().replace("Z", "+00:00")
                )
                if not price.is_finite() or price <= 0 or timestamp.tzinfo is None:
                    raise ValueError("Invalid price or timestamp")
            except (InvalidOperation, ValueError, TypeError, AttributeError):
                skipped += 1
                continue
            if device_id not in latest or timestamp >= latest[device_id][0]:
                latest[device_id] = (timestamp, price)

    if skipped:
        print(f"Skipped {skipped} matching rows with invalid prices or timestamps.")
    return latest


def write_csv(filename, fields, rows):
    with (ROOT / filename).open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    try:
        latest = latest_prices()
    except (OSError, ValueError) as error:
        raise SystemExit(f"Could not read price history: {error}") from error

    combined = []
    for spec in DEVICES:
        quote = latest.get(spec["device_id"])
        price = f"{quote[1]:.2f}" if quote else ""
        combined.append({**spec, "Price (USD)": price})
        status = f"USD {price}" if quote else "no matching USD price"
        print(f"{spec['device_id']}: {status}")

    write_csv(
        "device_specs.csv",
        ["device_id", "csv_model", "price_source", *SPEC_FIELDS],
        DEVICES,
    )
    write_csv("ereader_powerbi.csv", DISPLAY, combined)
    print(f"Created ereader_powerbi.csv: {len(combined)} rows, {len(DISPLAY)} columns")


if __name__ == "__main__":
    main()
