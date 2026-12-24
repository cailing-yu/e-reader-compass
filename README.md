# E-Reader Compass

E-Reader Compass is an interactive comparison dashboard for e-readers. It helps readers narrow down devices by budget and features and compare price, storage, screen size, weight, and battery capacity.

I built the original Power BI report around **35 device configurations**, using pandas to clean and standardize product data. I later rebuilt the dashboard in Plotly, automated USD price collection from Bigme and Supernote product pages in Python, and joined price observations to device specifications. The rebuilt dashboard compares devices across **11 brands**.

![E-Reader Compass dashboard showing price versus storage and a device comparison table](./dashboard-preview.png)


## What the dashboard shows

- A price-versus-storage scatter plot, colored by brand. Larger markers indicate more storage per dollar (GB/USD). The unit-price column shows the inverse metric (USD/GB).
- Filters for brand, budget, model, display characteristics, frontlight, waterproofing, and price type. The chart, summary metrics, and comparison table respond to the filters.
- A sortable comparison table with selectable columns and a shortlist that can be saved in the browser when local storage is available.

## Original Power BI Report

The original Power BI report compared prices and specifications across 35 e-reader configurations, with interactive filters for budget and device features.

![Original E-Reader Compass report built in Power BI](./e-reader-previous%20Power%20BI%20dashboard.jpg)

## Run the Plotly dashboard

From the repository root:

```bash
cd ereader_price_tracker
python3 -m venv .venv-chart
.venv-chart/bin/python -m pip install plotly
.venv-chart/bin/python build_interactive_chart.py
open ereader_interactive.html
```

The dashboard uses the CSV snapshots in the project folder. Opening the HTML does not fetch new prices, and no Power BI account or Windows installation is required.

## Data and workflow

| File | Purpose |
| --- | --- |
| `ereader_powerbi.csv` | Flattened comparison data used by the dashboard. It can also be imported into Power BI. |
| `device_specs.csv` | Standardized device specifications keyed by `device_id`. |
| `price_sources.csv` | Price provenance, including source, quote type, and timestamps where available. |
| `price_history.csv` | Timestamped price observations from the automated collection workflow. |
| `bigme_tracker.py` | Fetches and validates USD prices for the configured Bigme product pages. |
| `build_interactive_chart.py` | Builds the standalone Plotly HTML dashboard. |

The dashboard builder also imports the existing build modules. Keep those modules in the same directory when cloning or sharing the project.

To refresh the Bigme observations and rebuild the data from scratch, run the following from `ereader_price_tracker`. This optional rebuild requires the original `Ereader_Database_Master_V13_Colors.xlsx` workbook, kept in the project root or passed to the merge script as a path. The packaged CSV snapshots are sufficient for the demo above.

```bash
.venv-chart/bin/python -m pip install openpyxl
.venv-chart/bin/python bigme_tracker.py
.venv-chart/bin/python build_powerbi_with_v13.py
.venv-chart/bin/python apply_kobo_kindle_catalog.py
.venv-chart/bin/python build_interactive_chart.py
```

## SQL data validation and troubleshooting

Run the checks from the repository root with Python 3. The runner loads the checked-in CSVs into an in-memory SQLite database and executes [the validation queries](ereader_price_tracker/validate_data.sql).

```bash
python3 ereader_price_tracker/validate_data.py
```

The checks look for blank or duplicate device IDs, ambiguous display keys, unmatched rows, missing price provenance, invalid prices, and price differences between the dashboard and source snapshots. Validation failures exit with status 1. Retained historical prices appear in a separate diagnostic list. The checked-in snapshot reports **0 validation issues** and **10 retained historical prices**.

### Case study: A historical Kobo price passed the non-historical filter

1. **Reproduce.** With the original builder at commit `643aedc`, select Kobo and **Verified non-historical prices**. Kobo Sage (32GB) was still eligible at **$269.00**.
2. **Trace the row.** Join the dashboard and specification rows on brand and model, then join the price source on `device_id`. The SQL result identifies `v13-kobo-sage-32` with `method = 'historical_retained'`. Its source record says the official US store was sold out and the project kept the earlier $269.00 quote.
3. **Find the cause.** The dashboard builder classified only `v13_historical` as historical. The retained Kobo quote fell through to **Web reference**, a category accepted by the non-historical filter.
4. **Fix and verify.** The builder now classifies both methods as **Historical price**. Rebuild the HTML and select **Exclude historical prices** or **Verified non-historical prices** to exclude the Sage quote. Clear the price-type filter to see the device and its historical quote again.

The case uses the checked-in data. The source note describes availability when the quote was checked.

## How to interpret prices

Prices are snapshots tied to a model, storage configuration, source, and observation time when available. The dashboard retains historical prices for devices without a comparable current quote. Retailer listings, out-of-stock listings, and converted or secondary-market references can differ from official US retail offers. Check the quote notes before comparing prices as if they represent the same condition, bundle, or market.

**GB/USD** measures storage per dollar. It is one comparison metric alongside display, weight, battery capacity, and other device features.

## License

The original source code written by Cailing Yu for E-Reader Compass is licensed under the [MIT License](LICENSE).

Third-party product specifications, prices, screenshots, images, logos, and other third-party materials are outside this license. They remain subject to the rights and terms of their original sources. See the source URLs and quote notes in `price_sources.csv` for attribution and pricing context.
