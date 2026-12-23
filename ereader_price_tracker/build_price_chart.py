import csv
from html import escape
from pathlib import Path

import plotly.graph_objects as go

from build_powerbi import DEVICES
from build_powerbi_all import EXTRA_FIELDS, EXTRA_SPECS

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "ereader_price_chart.html"

SYMBOLS = {
    "Automatically collected": "circle",
    "Web reference": "square",
    "Pre-owned listing": "diamond",
    "Historical conversion": "triangle-up",
}

# Specific quote types within the web-reference records.
REFERENCE_TYPES = {
    "hisense-a9-128gb": "Pre-owned listing",
    "ireader-a6-8gb": "Historical conversion",
}


def read_rows(filename):
    with (ROOT / filename).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def main():
    # The display CSV has 18 columns. Recover device IDs from the same
    # definitions used to build it, then join the quote audit by device_id.
    specs = list(DEVICES) + [
        dict(zip(EXTRA_FIELDS, values, strict=True))
        for values in EXTRA_SPECS
    ]
    ids = {
        (spec["Brand"], spec["Model (Storage)"]): spec["device_id"]
        for spec in specs
    }
    quotes = {
        row["device_id"]: row for row in read_rows("price_sources.csv")
    }

    by_brand = {}
    for row in read_rows("ereader_powerbi.csv"):
        if not row["Price (USD)"].strip():
            continue

        brand = row["Brand"]
        model = row["Model (Storage)"]
        device_id = ids.get((brand, model))
        quote = quotes.get(device_id)
        if not quote or not quote["source_url"]:
            raise SystemExit(
                f"Missing price source for {brand} / {model}. "
                "Run python3 build_powerbi_complete.py and try again."
            )

        if quote["method"] == "price_history":
            price_type = "Automatically collected"
        elif quote["method"] == "web_reference":
            price_type = REFERENCE_TYPES.get(device_id, "Web reference")
        else:
            raise SystemExit(f"Unrecognized price source method for {model}.")

        by_brand.setdefault(brand, []).append({
            "model": model,
            "storage": float(row["Storage (GB)"]),
            "price": float(row["Price (USD)"]),
            "type": price_type,
            "source": quote["source_url"],
            "note": quote["note"] or "—",
            "collected": quote["collected_at_utc"] or "—",
        })

    if not by_brand:
        raise SystemExit("No priced devices found in ereader_powerbi.csv.")

    chart = go.Figure()
    for brand, devices in by_brand.items():
        chart.add_trace(go.Scatter(
            name=brand,
            legendgroup=f"brand-{brand}",
            legendgrouptitle_text="Brand" if brand == next(iter(by_brand)) else None,
            mode="markers",
            x=[d["storage"] for d in devices],
            y=[d["price"] for d in devices],
            marker={
                "size": 13,
                "symbol": [SYMBOLS[d["type"]] for d in devices],
            },
            customdata=[
                [escape(d[key]) for key in ("model", "type", "source", "note", "collected")]
                for d in devices
            ],
            hovertemplate=(
                "<b>%{customdata[0]}</b>"
                "<br>Storage: %{x:g} GB"
                "<br>Price: $%{y:,.2f} USD"
                "<br>Price type: %{customdata[1]}"
                "<br>Source: %{customdata[2]}"
                "<br>Note: %{customdata[3]}"
                "<br>Collected at (UTC): %{customdata[4]}"
                "<extra>%{fullData.name}</extra>"
            ),
        ))

    # These gray markers explain shapes in the legend without adding chart points.
    for index, (price_type, symbol) in enumerate(SYMBOLS.items()):
        chart.add_trace(go.Scatter(
            name=price_type,
            legendgroup="price-types",
            legendgrouptitle_text="Price type" if index == 0 else None,
            mode="markers",
            x=[None],
            y=[None],
            marker={"size": 11, "symbol": symbol, "color": "gray"},
            hoverinfo="skip",
            showlegend=True,
        ))

    chart.update_layout(
        title="E-Reader Compass | Price References by Storage and Brand",
        xaxis_title="Storage (GB)",
        yaxis={"title": "Price (USD)", "tickprefix": "$"},
        template="plotly_white",
    )
    chart.write_html(OUTPUT)
    print(f"Saved {OUTPUT.name}: {sum(map(len, by_brand.values()))} devices, "
          f"{len(by_brand)} brands.")


if __name__ == "__main__":
    main()
