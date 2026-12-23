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

## How to interpret prices

Prices are snapshots tied to a model, storage configuration, source, and observation time when available. The dashboard retains historical prices for devices without a comparable current quote. Retailer listings, out-of-stock listings, and converted or secondary-market references can differ from official US retail offers. Check the quote notes before comparing prices as if they represent the same condition, bundle, or market.

**GB/USD** measures storage per dollar. It is one comparison metric alongside display, weight, battery capacity, and other device features.

## License

The original source code written by Cailing Yu for E-Reader Compass is licensed under the [MIT License](LICENSE).

Third-party product specifications, prices, screenshots, images, logos, and other third-party materials are outside this license. They remain subject to the rights and terms of their original sources. See the source URLs and quote notes in `price_sources.csv` for attribution and pricing context.
