from decimal import Decimal

import build_powerbi as base

UNKNOWN = "Unknown"

# Each row contains one exact hardware configuration.
# Blank numeric fields mean the value was unavailable or not applicable.
EXTRA_FIELDS = [
    "device_id", "Brand", "Model (Storage)", "Screen Size (in)",
    "Storage (GB)", "Weight (g)", "B&W PPI", "Color PPI",
    "Battery (mAh)", "Frontlight", "Waterproof", "Colors",
    "OS Type", "Stylus", "Library NA", "Library CN", "Push Methods",
]

EXTRA_SPECS = [
    (
        "kindle-paperwhite-2024-16gb", "Kindle", "Paperwhite 2024 (16GB)",
        7, 16, 211, 300, "", "", "Yes", "IPX8",
        "Black, Raspberry, Jade", "Kindle OS", UNKNOWN,
        "Libby to Kindle (US)", UNKNOWN, "Send to Kindle",
    ),
    (
        "boox-note-air6-c-64gb", "Onyx BOOX", "Note Air6 C (64GB)",
        10.3, 64, 440, 300, 150, 3700, "Yes", UNKNOWN,
        UNKNOWN, "Android 16", "Yes",
        UNKNOWN, UNKNOWN, UNKNOWN,
    ),
    (
        "pocketbook-verse-pro-azure-16gb", "PocketBook", "Verse Pro Azure (16GB)",
        6, 16, 186, 300, "", 1500, "Yes", "IPX8",
        "Azure", "Linux", UNKNOWN,
        UNKNOWN, UNKNOWN, "Send-to-PocketBook, Dropbox",
    ),
    (
        "remarkable-paper-pro-64gb", "reMarkable", "Paper Pro (64GB)",
        11.8, 64, 525, "", 229, 5030, "Yes", UNKNOWN,
        UNKNOWN, "reMarkable OS", "Yes (Marker)",
        UNKNOWN, UNKNOWN, "USB web interface, cloud integrations",
    ),
    (
        "ireader-a6-8gb", "iReader", "A6 (8GB)",
        6, 8, 166, 300, "", 1500, "Yes", UNKNOWN,
        "Space Gray, Star Blue", UNKNOWN, UNKNOWN,
        UNKNOWN, UNKNOWN, "Computer file import, phone file transfer",
    ),
    (
        "readmoo-mooink-pro-2-103-128gb", "Readmoo", "mooInk Pro 2 10.3 (128GB)",
        10.3, 128, 260, "", "", "", "No", UNKNOWN,
        "White", UNKNOWN, "Yes (EMR)",
        UNKNOWN, UNKNOWN, UNKNOWN,
    ),
    (
        "kobo-libra-colour-32gb", "Kobo", "Libra Colour (32GB)",
        7, 32, 199.5, 300, 150, 2050, "Yes", "IPX8",
        "Black, White", "Kobo firmware", "Yes (optional Kobo Stylus 2)",
        "Built-in OverDrive (supported regions)", UNKNOWN,
        "USB, Google Drive, Dropbox",
    ),
    (
        "hisense-a9-128gb", "Hisense", "A9 (128GB)",
        6.1, 128, 183, 300, "", 4000, "Yes", UNKNOWN,
        UNKNOWN, "Android 11", UNKNOWN,
        UNKNOWN, UNKNOWN, UNKNOWN,
    ),
    (
        "meebook-m7-32gb", "Meebook", "M7 (32GB)",
        6.8, 32, 235, 300, "", 2900, "Yes", UNKNOWN,
        "Gray", "Android 11", UNKNOWN,
        UNKNOWN, UNKNOWN, UNKNOWN,
    ),
]

SPECS_URL = {
    "kindle-paperwhite-2024-16gb":
        "https://www.digitaltrends.com/phones/amazon-kindle-paperwhite-2024-review/",
    "boox-note-air6-c-64gb":
        "https://shop.boox.com/products/noteair6c",
    "pocketbook-verse-pro-azure-16gb":
        "https://pp.pocketbook.de/en/verse-pro-azure",
    "remarkable-paper-pro-64gb":
        "https://support.remarkable.com/articles/Knowledge/About-reMarkable-Paper-Pro",
    "ireader-a6-8gb":
        "https://www.ithome.com/0/418/113.htm",
    "readmoo-mooink-pro-2-103-128gb":
        "https://www.mooink.com.hk/products/103-mooink-pro-2-white",
    "kobo-libra-colour-32gb":
        "https://ereader.kobo.com/en-ww/collections/ereaders-with-kobo-stylus-compatibility/products/kobo-libra-colour",
    "hisense-a9-128gb":
        "https://www.gizmochina.com/2025/01/18/HISENSE-A9-RE-RELEASE/",
    "meebook-m7-32gb":
        "https://levaplus.com/products/meebook-e-reader-m7",
}

# Reference quotes are kept separate from locally collected price history.
# A matching USD snapshot in price_history.csv takes precedence.
REFERENCE_QUOTES = {
    "kindle-paperwhite-2024-16gb": (
        "129.99",
        "https://www.bestbuy.com/site/searchpage.jsp?id=pcat17071&st=kindle+paperwhite+e-reader",
        "Best Buy US; black 16GB listing",
    ),
    "boox-note-air6-c-64gb": (
        "579.99",
        "https://shop.boox.com/collections/all",
        "BOOX US store listing; US Standard Bundle reference",
    ),
    "remarkable-paper-pro-64gb": (
        "629.00",
        "https://remarkable.com/en-US/products/remarkable-paper/pro",
        "US starting price; Marker included",
    ),
    "kobo-libra-colour-32gb": (
        "229.99",
        "https://ereader.kobo.com/en-us/products/kobo-libra-colour?variant=42141684727862",
        "Previously checked US promotional price",
    ),
    "meebook-m7-32gb": (
        "199.00",
        "https://levaplus.com/products/meebook-e-reader-m7",
        "LevaPlus USD listing; shipping excluded",
    ),
}

MISSING_PRICE_NOTES = {
    "pocketbook-verse-pro-azure-16gb": "US listing checked; out of stock",
    "ireader-a6-8gb": "Historical China-market price only",
    "readmoo-mooink-pro-2-103-128gb": "Hong Kong and Taiwan listings checked",
    "hisense-a9-128gb": "Comparable configuration and condition not verified",
}


def main():
    for values in EXTRA_SPECS:
        spec = dict(zip(EXTRA_FIELDS, values, strict=True))
        device_id = spec["device_id"]
        screen = spec["Screen Size (in)"]
        spec["Size Segment"] = (
            "Pocket" if screen < 7 else "Standard" if screen < 10 else "Productivity"
        )
        spec["spec_source"] = SPECS_URL[device_id]
        spec["csv_model"] = f'{spec["Brand"]} {spec["Model (Storage)"]}'
        quote = REFERENCE_QUOTES.get(device_id)
        spec["price_source"] = quote[1] if quote else ""
        base.DEVICES.append(spec)

    latest = base.latest_prices()
    output_rows = []
    audit_rows = []

    for spec in base.DEVICES:
        device_id = spec["device_id"]
        collected = latest.get(device_id)
        reference = REFERENCE_QUOTES.get(device_id)
        price = source = note = observed_at = ""
        method = "missing"

        if collected:
            observed_at = collected[0].isoformat()
            price = f"{collected[1]:.2f}"
            source = spec["price_source"]
            method = "price_history"
        elif reference:
            amount, source, note = reference
            price = f"{Decimal(amount):.2f}"
            method = "web_reference"
        else:
            note = MISSING_PRICE_NOTES.get(device_id, "No matching USD snapshot")

        output_rows.append({**spec, "Price (USD)": price})
        audit_rows.append({
            "device_id": device_id,
            "price_usd": price,
            "method": method,
            "source_url": source,
            "collected_at_utc": observed_at,
            "note": note,
        })

    base.write_csv("device_specs.csv", [
        "device_id", "csv_model", "price_source", "spec_source",
        *base.SPEC_FIELDS,
    ], base.DEVICES)
    base.write_csv("ereader_powerbi.csv", base.DISPLAY, output_rows)
    base.write_csv("price_sources.csv", [
        "device_id", "price_usd", "method", "source_url",
        "collected_at_utc", "note",
    ], audit_rows)

    priced = sum(bool(row["Price (USD)"]) for row in output_rows)
    brands = len({row["Brand"] for row in output_rows})
    print(f"Created ereader_powerbi.csv: {len(output_rows)} devices, "
          f"{brands} brands, {len(base.DISPLAY)} columns.")
    print(f"{priced} devices have USD prices and can appear on the chart.")
    print("Open price_sources.csv to review quote sources and missing prices.")


if __name__ == "__main__":
    main()
