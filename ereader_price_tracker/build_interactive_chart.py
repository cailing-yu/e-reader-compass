import json
from pathlib import Path

from plotly.offline import get_plotlyjs
from plotly.colors import qualitative

from build_powerbi import DEVICES
from build_powerbi_all import EXTRA_FIELDS, EXTRA_SPECS
from build_price_chart import REFERENCE_TYPES, SYMBOLS, read_rows

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "ereader_interactive.html"

specs = read_rows("device_specs.csv")
device_ids = {
    (spec["Brand"], spec["Model (Storage)"]): spec["device_id"]
    for spec in specs
}
quotes = {row["device_id"]: row for row in read_rows("price_sources.csv")}
rows = read_rows("ereader_powerbi.csv")

if not rows:
    raise SystemExit("ereader_powerbi.csv is empty.")

devices = []
for row in rows:
    key = (row["Brand"], row["Model (Storage)"])
    device_id = device_ids.get(key)
    quote = quotes.get(device_id, {})
    price = float(row["Price (USD)"]) if row["Price (USD)"].strip() else None
    if price is not None and not quote.get("source_url"):
        raise SystemExit(
            f"Missing price source for {key[1]}. "
            "Run python3 build_powerbi_complete.py first."
        )

    method = quote.get("method")
    price_type = (
        "Historical price" if method in {"v13_historical", "historical_retained"}
        else "Automatically collected" if method == "price_history"
        else REFERENCE_TYPES.get(device_id, "Web reference")
    )
    devices.append({
        "row": row,
        "deviceId": device_id,
        "price": price,
        "storage": float(row["Storage (GB)"]),
        "priceType": price_type,
        "source": quote.get("source_url", ""),
        "note": quote.get("note", ""),
        "collected": quote.get("collected_at_utc", ""),
    })

data = json.dumps({
    "devices": devices,
    "columns": [column for column in rows[0] if column != "Library CN"],
    "symbols": {**SYMBOLS, "Historical price": "triangle-down"},
    "palette": qualitative.Plotly + qualitative.Safe,
}, ensure_ascii=False).replace("<", "\\u003c")

page = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>E-Reader Compass</title>
<style>
  body { margin: 24px auto; max-width: 1400px; padding: 0 18px;
         background: #f6f8fa; color: #172532; font: 15px system-ui, sans-serif; }
  h1 { margin-bottom: 12px; }
  h2 { font-size: 19px; }
  .panel { background: white; border: 1px solid #dce3e9;
           border-radius: 10px; padding: 16px; margin-bottom: 16px; }
  #filters { display: flex; flex-wrap: wrap; gap: 16px; align-items: end; }
  fieldset { width: 100%; border: 1px solid #dce3e9; border-radius: 6px; }
  #brands, #shapes { display: flex; flex-wrap: wrap; gap: 8px 18px; }
  .field { display: grid; gap: 5px; }
  input, select, button { font: inherit; }
  input[type=number] { width: 120px; }
  input[type=number], select, button { padding: 5px 8px; }
  #chart { min-height: 460px; }
  #table-scroll { overflow: auto; }
  table { border-collapse: collapse; white-space: nowrap; }
  td, th { padding: 8px 11px; text-align: left; border-bottom: 1px solid #e5e9ee; }
  th { background: #edf2f6; }
  tbody tr:nth-child(even) { background: #f8fafb; }
  #status { margin: 8px 0 0; }

  #kpis { display: grid; gap: 12px; margin-bottom: 16px;
          grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); }
  .kpi { background: white; border: 1px solid #dce3e9;
         border-radius: 10px; padding: 14px 16px; }
  .kpi-label { color: #405366; }
  .kpi-value { display: block; margin: 4px 0;
               font-size: 28px; font-weight: 700; }
  .kpi small { color: #526477; }

  #column-chooser { margin-bottom: 12px; }
  #column-chooser summary { cursor: pointer; width: fit-content; }
  #column-count { color: #526477; margin-left: 4px; }
  .column-actions { display: flex; gap: 8px; margin: 10px 0; }
  #table-column-options {
    box-sizing: border-box;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));
    gap: 8px 14px;
  }
  #table-column-options label { cursor: pointer; }

  .sort-button {
    all: unset;
    cursor: pointer;
    color: inherit;
    font-weight: inherit;
    white-space: nowrap;
  }
  .sort-button:hover { text-decoration: underline; }
  .sort-button:focus-visible { outline: 2px solid #2563eb; outline-offset: 3px; }

  #battery-gauge { width: 100%; height: 112px; }
  #kpi-battery { margin-top: 0; }
  .price-bar-cell {
    min-width: 115px;
    font-variant-numeric: tabular-nums;
    background-image: linear-gradient(
      to right,
      #d8eaf9 0%,
      #d8eaf9 var(--price-bar-width),
      transparent var(--price-bar-width),
      transparent 100%
    );
    background-clip: padding-box;
  }
  #filter-menu {
    margin-bottom: 12px;
    padding: 7px 14px;
    border: 1px solid #b7c4d1;
    border-radius: 6px;
    background: white;
    color: #172532;
    cursor: pointer;
  }
  #filter-menu:hover { background: #edf2f6; }
  #filter-menu:focus-visible {
    outline: 2px solid #2563eb;
    outline-offset: 2px;
  }
  #filter-panel[hidden] { display: none; }

  #filters .budget-filter {
    box-sizing: border-box;
    flex: 0 1 300px;
    width: min(100%, 300px);
    min-width: 0;
  }
  .budget-track {
    position: relative;
    height: 32px;
    --range-low: 0%;
    --range-high: 100%;
  }
  .budget-track::before {
    content: "";
    position: absolute;
    left: 9px;
    right: 9px;
    top: 13px;
    height: 6px;
    border-radius: 4px;
    background: linear-gradient(
      to right,
      #dce3e9 0%, #dce3e9 var(--range-low),
      #2674a6 var(--range-low), #2674a6 var(--range-high),
      #dce3e9 var(--range-high), #dce3e9 100%
    );
  }
  .budget-track input[type=range] {
    appearance: none;
    -webkit-appearance: none;
    position: absolute;
    inset: 0;
    width: 100%;
    height: 32px;
    margin: 0;
    padding: 0;
    background: transparent;
    pointer-events: none;
  }
  .budget-track input[type=range]:focus { z-index: 3; }
  .budget-track input[type=range]::-webkit-slider-thumb {
    appearance: none;
    -webkit-appearance: none;
    width: 18px;
    height: 18px;
    border: 2px solid #2674a6;
    border-radius: 50%;
    background: white;
    cursor: ew-resize;
    pointer-events: auto;
  }
  .budget-track input[type=range]::-moz-range-thumb {
    box-sizing: border-box;
    width: 18px;
    height: 18px;
    border: 2px solid #2674a6;
    border-radius: 50%;
    background: white;
    cursor: ew-resize;
    pointer-events: auto;
  }
  .budget-inputs {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }
  .budget-inputs input[type=number] {
    box-sizing: border-box;
    width: 100%;
  }
  #body tr.device-selectable { cursor: pointer; }
  #body tr.device-highlighted { background-color: #dcecff; }
  #body tr.device-highlighted td:first-child {
    box-shadow: inset 4px 0 #2674a6;
  }
  #body tr.device-selectable:focus-visible {
    outline: 2px solid #2563eb;
    outline-offset: -2px;
  }

  #body tr.device-hovered {
    outline: 2px solid #2674a6;
    outline-offset: -2px;
  }

  #table-scroll {
    max-height: min(360px, 55vh);
    overscroll-behavior: contain;
  }
  #table-scroll th {
    position: sticky;
    top: 0;
    z-index: 1;
  }

  .model-search-controls {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  #model-search {
    box-sizing: border-box;
    width: min(205px, 100%);
    padding: 5px 8px;
  }

  .selection-controls {
    display: flex;
    align-items: center;
    gap: 14px;
    margin: 8px 0 12px;
  }
  #selected-device-count { color: #526477; }
  .device-checkbox-cell { text-align: center; }

  .selection-controls { flex-wrap: wrap; }
  #selected-device-chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .selected-device-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 2px 4px 2px 9px;
    border: 1px solid #b7d4ee;
    border-radius: 999px;
    background: #eaf4ff;
  }
  .selected-device-chip button {
    border: 0;
    border-radius: 50%;
    padding: 1px 6px;
    background: transparent;
    cursor: pointer;
  }
  .selected-device-chip button:hover { background: #cfe4f8; }
  #clear-selected-devices:disabled { opacity: 0.55; }

  .chart-with-size-legend {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 16px;
    align-items: start;
  }
  #marker-size-legend {
    padding: 12px;
    margin-top: 44px;
    border: 1px solid #dce3e9;
    border-radius: 8px;
  }
  #marker-size-examples {
    display: grid;
    gap: 8px;
    margin-top: 10px;
  }
  .marker-size-example {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 36px;
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  .marker-size-slot {
    display: grid;
    place-items: center;
    width: 36px;
    flex: 0 0 36px;
  }
  .marker-size-dot {
    display: block;
    border-radius: 50%;
    background: #536e83;
  }
  @media (max-width: 760px) {
    .chart-with-size-legend { grid-template-columns: minmax(0, 1fr); }
    #marker-size-legend { margin-top: 0; }
    #marker-size-examples { display: flex; flex-wrap: wrap; }
  }

/* Aligned dashboard filter grid */
#filters {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  align-items: start;
  gap: 16px 14px;
}

#filters > fieldset:has(#brands) {
  grid-column: 1 / -1;
  order: 0;
  box-sizing: border-box;
  margin: 0;
  padding: 8px 12px 10px;
}

#filters > .budget-filter {
  order: 10;
  grid-column: span 2;
  width: 100%;
  margin: 0;
  padding: 5px 12px 10px;
}

#filters > .field:has(#model-search) {
  order: 20;
  grid-column: span 2;
}

#filters > .field:has(#price-type-filter) {
  order: 30;
  grid-column: span 2;
}

#filters > .field:has(#front) { order: 40; }
#filters > .field:has(#water) { order: 50; }
#filters > .field:has(#spec-size-segment) { order: 60; }
#filters > .field:has(#spec-bw-ppi) { order: 70; }
#filters > .field:has(#spec-color-ppi) { order: 80; }

#filters .field {
  min-width: 0;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  line-height: 20px;
}

#filters legend {
  font-size: 14px;
  font-weight: 600;
  padding: 0 4px;
}

#filters select,
#filters input[type="number"],
#filters input[type="search"],
#filters button {
  box-sizing: border-box;
  min-width: 0;
  height: 38px;
  border: 1px solid #bfcbd6;
  border-radius: 6px;
  background-color: #fff;
  color: #172532;
  font: 14px system-ui, sans-serif;
}

#filters select,
#filters input[type="number"],
#filters input[type="search"] {
  width: 100%;
  padding: 0 9px;
}

#filters button { padding: 0 10px; cursor: pointer; }
#filters button:hover { background-color: #edf3f8; }

#filters .model-search-controls {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 8px;
}

#filters > #reset {
  order: 90;
  align-self: end;
  justify-self: stretch;
  background-color: #f1f5f9;
}

@media (max-width: 1050px) {
  #filters { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  #filters > .budget-filter,
  #filters > .field:has(#model-search),
  #filters > .field:has(#price-type-filter) { grid-column: span 1; }
  #filters .model-search-controls { grid-template-columns: minmax(0, 1fr); }
}

@media (max-width: 640px) {
  #filters { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  #filters > .budget-filter,
  #filters > .field:has(#model-search),
  #filters > .field:has(#price-type-filter) { grid-column: 1 / -1; }
  #filters .model-search-controls {
    grid-template-columns: minmax(0, 1fr) auto;
  }
}

/* Align search with Color PPI and Reset filters */
#filters > .field:has(#price-type-filter) { order: 20; }
#filters > .field:has(#model-search) { order: 30; }

@media (min-width: 1051px) {
  #filters > .field:has(#model-search) {
    grid-column: 5 / 7;
  }

  #filters .model-search-controls {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px;
  }

  #filters > .field:has(#spec-color-ppi) {
    grid-column: 5;
  }

  #filters > #reset {
    grid-column: 6;
  }
}

/* Compact and even filter rows */
#filters {
  row-gap: 8px;
}

#filters > .field:has(#price-type-filter),
#filters > .field:has(#model-search) {
  grid-template-rows: 20px auto;
  row-gap: 5px;
}

#filters #price-type-filter,
#filters #model-search,
#filters #clear-model-search,
#filters > #reset {
  box-sizing: border-box;
  height: 38px;
  margin: 0;
}

@media (min-width: 1051px) {
  #filters > .field:has(#price-type-filter),
  #filters > .field:has(#model-search) {
    align-self: end;
  }

  #filters .model-search-controls {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    column-gap: 14px;
    align-items: stretch;
  }

  #filters #clear-model-search,
  #filters > #reset {
    width: 100%;
    justify-self: stretch;
  }
}

/* Compact KPI cards */
#kpis {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 10px;
}

#kpis .kpi {
  box-sizing: border-box;
  flex: 0 1 145px;
  max-width: 100%;
  min-width: 0;
  padding: 7px 10px;
}

#kpis .kpi:has(#battery-gauge) {
  flex-basis: 188px;
}

#kpis .kpi-label {
  display: block;
  font-size: 12px;
  line-height: 1.25;
}

#kpis .kpi-value {
  margin: 3px 0;
  font-size: 21px;
  line-height: 1.15;
}

#kpis .kpi small {
  display: block;
  font-size: 10px;
  line-height: 1.25;
}

#battery-gauge {
  height: 68px;
}

/* Equal-height KPI cards with inline battery gauge */
#kpis {
  align-items: stretch;
}

#kpis .kpi {
  display: grid;
  grid-template-rows: auto auto auto;
  align-content: center;
  min-height: 80px;
}

#kpis .kpi:has(#battery-gauge) {
  flex-basis: 230px;
  grid-template-columns: minmax(0, 1fr) 96px;
  grid-template-areas:
    "title gauge"
    "value gauge"
    "sample gauge";
  column-gap: 8px;
}

#kpis .kpi:has(#battery-gauge) > .kpi-label { grid-area: title; }
#kpi-battery { grid-area: value; white-space: nowrap; }
#kpi-battery-n { grid-area: sample; }

#battery-gauge {
  grid-area: gauge;
  align-self: center;
  width: 96px;
  height: 58px;
  min-width: 0;
}

/* Tight KPI cards without explanatory captions */
#kpis {
  gap: 8px;
  margin-bottom: 8px;
}
#kpis .kpi {
  min-height: 64px;
  padding: 5px 10px;
  grid-template-rows: auto auto;
  row-gap: 3px;
}
#kpis .kpi-value {
  margin: 0;
}
#kpis .kpi:has(#battery-gauge) {
  grid-template-areas:
    "title gauge"
    "value gauge";
}
#battery-gauge {
  height: 50px;
}

/* Compact spacing above the scatter chart */
#kpis {
  margin-bottom: 4px;
}

section[aria-label="Price and storage chart"] {
  padding-top: 6px;
}

#marker-size-legend {
  margin-top: 26px;
}

@media (max-width: 760px) {
  #marker-size-legend { margin-top: 0; }
}

/* Shorter scatter chart */
#chart {
  height: 350px;
  min-height: 0;
}

/* Shared sidebar for chart legends */
.chart-with-size-legend {
  grid-template-columns: minmax(0, 1fr) 174px;
  gap: 10px;
}
#marker-size-legend {
  box-sizing: border-box;
  min-width: 0;
  margin-top: 26px;
  padding: 9px;
}
#sidebar-brand-list {
  display: grid;
  gap: 2px;
  max-height: 145px;
  overflow-y: auto;
  margin: 5px 0 10px;
  padding: 2px;
  border-bottom: 1px solid #dce3e9;
}
.sidebar-brand-button {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  padding: 4px 5px;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: #172532;
  text-align: left;
  font: 13px system-ui, sans-serif;
  cursor: pointer;
}
.sidebar-brand-button:hover { background: #edf3f8; }
.sidebar-brand-button:focus-visible { outline: 2px solid #2674a6; }
.sidebar-brand-button[aria-pressed="false"] .sidebar-brand-swatch { opacity: 0.25; }
.sidebar-brand-button[aria-pressed="false"] .sidebar-brand-name { color: #5a6c7a; }
.sidebar-brand-swatch {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex: 0 0 9px;
}
#marker-size-mode {
  box-sizing: border-box;
  width: 100%;
  font-size: 12px;
}
@media (max-width: 760px) {
  .chart-with-size-legend { grid-template-columns: minmax(0, 1fr); }
  #marker-size-legend { width: 100%; margin-top: 0; }
  #sidebar-brand-list {
    grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
    max-height: none;
  }
}

/* Two-column brand legend */
.chart-with-size-legend {
  grid-template-columns: minmax(0, 1fr) 210px;
}

#sidebar-brand-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 2px 5px;
  max-height: none;
  overflow: visible;
  margin: 5px 0 10px;
  padding: 2px 0 8px;
}

.sidebar-brand-button {
  gap: 5px;
  padding: 4px 3px;
  font-size: 12px;
  white-space: nowrap;
}

@media (max-width: 760px) {
  .chart-with-size-legend { grid-template-columns: minmax(0, 1fr); }
  #sidebar-brand-list { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

/* Compact column picker beside Only selected */
.selection-controls {
  align-items: center;
  gap: 8px 12px;
}

.selection-controls #column-chooser {
  position: relative;
  margin: 0;
}

.selection-controls #column-chooser summary {
  box-sizing: border-box;
  padding: 5px 9px;
  border: 1px solid #ccd6df;
  border-radius: 6px;
  background: #fff;
  font-size: 13px;
  white-space: nowrap;
}

.selection-controls #column-chooser[open] summary {
  background: #edf3f8;
}

.selection-controls #column-count {
  font-size: 12px;
}

.column-popover {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  z-index: 10;
  box-sizing: border-box;
  width: min(410px, calc(100vw - 48px));
  padding: 10px;
  border: 1px solid #ccd6df;
  border-radius: 8px;
  background: white;
  box-shadow: 0 6px 18px rgba(23, 37, 50, 0.12);
}

.column-popover .column-actions {
  margin: 0 0 8px;
}

.column-popover #table-column-options {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  margin: 0;
  font-size: 13px;
}

.column-popover #table-column-options label {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: start;
  gap: 3px;
}

@media (max-width: 640px) {
  .selection-controls #column-chooser { position: static; }
  .selection-controls { position: relative; }
  .column-popover { left: 0; top: 100%; }
}

/* Fixed storage-value scale with chart-local caption */
.scatter-main { min-width: 0; }
.scatter-caption {
  margin: 0;
  padding: 0 8px 2px;
  color: #526477;
  text-align: center;
  line-height: 1.25;
}

/* Clickable Storage per dollar legend */
.storage-tier-button {
  width: 100%;
  padding: 2px 4px;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  color: #172532;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.storage-tier-button:hover { background: #edf3f8; }
.storage-tier-button[aria-pressed="true"] {
  background: #e5f1fb;
  border-color: #a8c9e6;
}
.storage-tier-button:focus-visible {
  outline: 2px solid #2674a6;
  outline-offset: 1px;
}

/* Storage-per-dollar ranges and counts */
.storage-tier-button {
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr) auto;
  gap: 5px;
  white-space: normal;
}
.storage-tier-label {
  display: grid;
  gap: 2px;
  line-height: 1.2;
}
.storage-tier-label strong { font-size: 12px; }
.storage-tier-label small { font-size: 10px; color: #526477; }
.storage-tier-count {
  min-width: 18px;
  padding: 2px 4px;
  border-radius: 10px;
  background: #edf2f6;
  text-align: center;
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

#active-storage-tier {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin: 2px 0 4px 8px;
  padding: 3px 4px 3px 9px;
  border: 1px solid #b7d4ee;
  border-radius: 999px;
  background: #eaf4ff;
  color: #172532;
  font-size: 12px;
}
#active-storage-tier[hidden] { display: none; }
#clear-storage-tier {
  border: 0;
  border-radius: 50%;
  padding: 1px 6px;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
}
#clear-storage-tier:hover { background: #cfe4f8; }
#clear-storage-tier:focus-visible { outline: 2px solid #2674a6; }
</style>
<script>__PLOTLY__</script>
</head>
<body>
<h1>E-Reader Compass</h1>

<button type="button" id="filter-menu" aria-controls="filter-panel"
        aria-expanded="true">Menu ▾</button>

<section class="panel" id="filter-panel" aria-label="Device filters">
  <form id="filters">
    <fieldset>
      <legend>Brand</legend>
      <div id="brands"></div>
    </fieldset>
    <fieldset class="budget-filter">
      <legend>Budget range (USD)</legend>
      <div id="budget-track" class="budget-track">
        <input id="budget-low-slider" type="range" aria-label="Minimum budget">
        <input id="budget-high-slider" type="range" aria-label="Maximum budget">
      </div>
      <div class="budget-inputs">
        <label class="field">Min
          <input id="min" type="number" min="0" step="0.01" placeholder="No minimum">
        </label>
        <label class="field">Max
          <input id="max" type="number" min="0" step="0.01" placeholder="No maximum">
        </label>
      </div>
    </fieldset>
    <label class="field">Frontlight <select id="front"></select></label>
    <label class="field">Waterproof <select id="water"></select></label>
    <label class="field">Price Type
      <select id="price-type-filter">
        <option value="">All devices</option>
        <option value="exclude-historical">Exclude historical prices</option>
        <option value="verified">Verified non-historical prices</option>
        <option value="automatic">Automatically collected only</option>
      </select>
    </label>
    <div class="field">
      <label for="model-search">Search model</label>
      <div class="model-search-controls">
        <input id="model-search" type="search" placeholder="e.g. Kobo Libra"
               autocomplete="off" spellcheck="false">
        <button type="button" id="clear-model-search">Clear search</button>
      </div>
    </div>
    <label class="field">Screen Size Segment
      <select id="spec-size-segment"></select>
    </label>
    <label class="field">Black &amp; White PPI
      <select id="spec-bw-ppi"></select>
    </label>
    <label class="field">Color PPI
      <select id="spec-color-ppi"></select>
    </label>
    <button type="button" id="reset">Reset filters</button>
  </form>
  <p id="status" aria-live="polite"></p>
</section>

<section id="kpis" aria-label="Filtered device metrics">
  <div class="kpi">
    <span class="kpi-label">Total Devices</span>
    <strong id="kpi-count" class="kpi-value">—</strong>
  </div>
  <div class="kpi">
    <span class="kpi-label">Average Price</span>
    <strong id="kpi-price" class="kpi-value">—</strong>
  </div>
  <div class="kpi">
    <span class="kpi-label">Average Weight</span>
    <strong id="kpi-weight" class="kpi-value">—</strong>
  </div>
  <div class="kpi">
    <span class="kpi-label">Average Battery Capacity</span>
    <div id="battery-gauge" role="img"></div>
    <strong id="kpi-battery" class="kpi-value">—</strong>
  </div>
</section>

<section class="panel" aria-label="Price and storage chart">
  <div class="chart-with-size-legend">
    <div class="scatter-main">
      <div id="active-storage-tier" hidden>
        <span id="active-storage-tier-text" aria-live="polite"></span>
        <button type="button" id="clear-storage-tier"
                aria-label="Clear GB/USD range filter"
                title="Clear GB/USD range filter">×</button>
      </div>
      <div id="chart"></div>
      <p class="scatter-caption"><small id="marker-size-note"></small></p>
    </div>
    <aside id="marker-size-legend" aria-label="Chart legends">
      <strong>Brand</strong>
      <div id="sidebar-brand-list" role="group" aria-label="Highlight a brand"></div>
      <strong>Storage per dollar</strong>
      <div id="marker-size-examples"></div>
    </aside>
  </div>
</section>

<section class="panel">
  <h2>Device comparison</h2>
  <div class="selection-controls">
    <label>
      <input type="checkbox" id="only-selected-devices">
      Only selected
    </label>
  <details id="column-chooser">
    <summary>Table columns <span id="column-count"></span></summary>
    <div class="column-popover">
    <div class="column-actions">
      <button type="button" id="select-all-columns">Select all</button>
      <button type="button" id="clear-all-columns">Clear all</button>
    </div>
    <fieldset id="table-column-options">
      <legend>Columns to display</legend>
    </fieldset>
      </div>
  </details>
    <span id="selected-device-count" aria-live="polite">0 selected</span>
    <div id="selected-device-chips" aria-label="Selected devices"></div>
    <button type="button" id="clear-selected-devices" disabled>Clear selected</button>
    <small id="selection-storage-warning" role="status" hidden>Browser storage is unavailable. Selection may be lost after reopening.</small>
  </div>
  <div id="table-scroll">
    <table><thead id="head"></thead><tbody id="body"></tbody></table>
  </div>
</section>

<script>
const {devices, columns, symbols, palette} = __DATA__;

const unitPriceColumn = "Price per GB (USD/GB)";

function usdPerGB(price, storage) {
  if (!Number.isFinite(price) || price <= 0 ||
      !Number.isFinite(storage) || storage <= 0) return null;
  return price / storage;
}

columns.push(unitPriceColumn);
for (const device of devices) {
  const rate = usdPerGB(device.price, device.storage);
  device.row[unitPriceColumn] = rate === null ? "" : rate.toFixed(2);
}

function storagePerDollar(rate) {
  return Number.isFinite(rate) && rate > 0 ? 1 / rate : null;
}

const maxStoragePerDollar = Math.max(
  Number.EPSILON,
  ...devices.map(device =>
    storagePerDollar(usdPerGB(device.price, device.storage)) ?? 0
  )
);
const $ = id => document.getElementById(id);
const brands = [...new Set(devices.map(d => d.row.Brand))].sort();
const colors = Object.fromEntries(brands.map((brand, i) => [brand, palette[i]]));
const currency = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"});
const glyph = {circle: "●", square: "■", diamond: "◆", "triangle-up": "▲", "triangle-down": "▼"};

function safeText(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[char]);
}

const deviceLinks = {
  "bigme-b751c-s-64gb": ["Official product page", "https://store.bigme.vip/products/bigme-b751c-s-upgraded-7inch-color-ereder-with-android-14-os"],
  "bigme-b6-color-64gb": ["Official product page", "https://store.bigme.vip/products/bigme-b6-ai-color-ereader-with-android-14os"],
  "bigme-b6-pro-color-256gb": ["Official product page", "https://store.bigme.vip/products/bigme-b6-pro-6premium-color-ebook-reader-with-up-to-75fps"],
  "supernote-nomad-32gb": ["Official product page", "https://supernote.com/products/supernote-nomad"],
  "kindle-paperwhite-2024-16gb": ["Official product page", "https://www.amazon.com/dp/B0CFPJYX7P"],
  "boox-note-air6-c-64gb": ["Official product page", "https://shop.boox.com/products/noteair6c"],
  "pocketbook-verse-pro-azure-16gb": ["Official product page", "https://pp.pocketbook.de/en/verse-pro-azure"],
  "remarkable-paper-pro-64gb": ["Official product page", "https://remarkable.com/en-US/products/remarkable-paper/pro"],
  "ireader-a6-8gb": ["Brand website", "https://www.ireader.com/"],
  "readmoo-mooink-pro-2-103-128gb": ["Official product page", "https://www.mooink.com.hk/products/103-mooink-pro-2-white"],
  "kobo-libra-colour-32gb": ["Official product page", "https://ereader.kobo.com/en-us/products/kobo-libra-colour"],
  "hisense-a9-128gb": ["Brand website", "https://www.hisense.com/"],
  "meebook-m7-32gb": ["Retailer product page", "https://levaplus.com/products/meebook-e-reader-m7"],
};

function openDevicePage(event) {
  const deviceId = event.points?.[0]?.customdata?.[5];
  const destination = deviceLinks[deviceId];
  if (destination) {
    window.open(destination[1], "_blank", "noopener,noreferrer");
  }
}

const brandInputs = brands.map(brand => {
  const label = document.createElement("label");
  const input = document.createElement("input");
  input.type = "checkbox";
  input.value = brand;
  input.checked = true;
  label.append(input, document.createTextNode(" " + brand));
  $("brands").append(label);
  return input;
});


function options(id, choices) {
  $("" + id).append(new Option("Any", ""));
  choices.forEach(choice => $(id).append(new Option(choice, choice)));
}

options("front", ["Yes", "No", "Unknown"]);
options("water", ["Rated", "No", "Unknown"]);

function feature(value) {
  const clean = (value || "").trim().toLowerCase();
  if (clean === "yes") return "Yes";
  if (clean === "no") return "No";
  return "Unknown";
}

function waterproof(value) {
  const clean = (value || "").trim();
  if (/^ipx?\d/i.test(clean) || /^yes\b/i.test(clean)) return "Rated";
  return feature(clean);
}

let currentTableRows = [];
const selectionStorageKey = "ereader-compass.selected-devices.v1";

function showSelectionStorageWarning() {
  $("selection-storage-warning").hidden = false;
}

function restoreSelectedDevices() {
  try {
    const saved = JSON.parse(localStorage.getItem(selectionStorageKey) || "[]");
    const availableIds = new Set(devices.map(device => device.deviceId));
    return Array.isArray(saved)
      ? saved.filter(id => typeof id === "string" && availableIds.has(id))
      : [];
  } catch (error) {
    showSelectionStorageWarning();
    return [];
  }
}

const selectedDeviceIds = new Set(restoreSelectedDevices());

function saveSelectedDevices() {
  try {
    if (selectedDeviceIds.size) {
      localStorage.setItem(selectionStorageKey, JSON.stringify([...selectedDeviceIds]));
    } else {
      localStorage.removeItem(selectionStorageKey);
    }
    $("selection-storage-warning").hidden = true;
  } catch (error) {
    showSelectionStorageWarning();
  }
}

$("only-selected-devices").addEventListener("change", refresh);

function updateSelectionCount() {
  const chips = $("selected-device-chips");
  chips.replaceChildren();

  $("selected-device-count").textContent = `${selectedDeviceIds.size} selected`;
  $("clear-selected-devices").disabled = selectedDeviceIds.size === 0;

  for (const deviceId of selectedDeviceIds) {
    const device = devices.find(item => item.deviceId === deviceId);
    if (!device) continue;

    const name = `${device.row.Brand} ${device.row["Model (Storage)"]}`;
    const chip = document.createElement("span");
    chip.className = "selected-device-chip";

    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "×";
    remove.setAttribute("aria-label", `Remove ${name} from selection`);
    remove.addEventListener("click", () => {
      const index = [...selectedDeviceIds].indexOf(deviceId);
      selectedDeviceIds.delete(deviceId);
      saveSelectedDevices();
      refresh();

      const remaining = chips.querySelectorAll("button");
      const next = remaining[Math.min(index, remaining.length - 1)];
      (next || $("only-selected-devices")).focus({preventScroll: true});
    });

    chip.append(document.createTextNode(name), remove);
    chips.append(chip);
  }
}

$("clear-selected-devices").addEventListener("click", () => {
  selectedDeviceIds.clear();
  saveSelectedDevices();
  refresh();
  $("only-selected-devices").focus({preventScroll: true});
});

let highlightedDeviceId = null;

$("reset").addEventListener("click", () => {
  highlightedDeviceId = null;
}, {capture: true});
let tableSort = {column: null, direction: "ascending"};

const sortableColumns = new Set([
  unitPriceColumn,
  "Price (USD)", "Storage (GB)", "Weight (g)",
  "Screen Size (in)", "Battery (mAh)", "B&W PPI", "Color PPI",
]);

function sortValue(device, column) {
  if (column === unitPriceColumn) return usdPerGB(device.price, device.storage);
  const raw = column === "Price (USD)" ? device.price : device.row[column];
  if (raw == null || String(raw).trim() === "") return null;
  const value = Number(raw);
  return Number.isFinite(value) ? value : null;
}

function sortedTableRows(rows) {
  const {column, direction} = tableSort;
  if (!column) return rows;
  const multiplier = direction === "ascending" ? 1 : -1;

  return [...rows].sort((left, right) => {
    const a = sortValue(left, column);
    const b = sortValue(right, column);
    if (a === null) return b === null ? 0 : 1;
    if (b === null) return -1;
    return (a - b) * multiplier;
  });
}

function changeTableSort(column) {
  const descending = tableSort.column === column &&
    tableSort.direction === "ascending";
  tableSort = {column, direction: descending ? "descending" : "ascending"};
  drawTable(currentTableRows);

  // The table redraws its header, so restore keyboard focus to the same button.
  const buttons = $("head").querySelectorAll(".sort-button");
  const active = [...buttons].find(button => button.dataset.column === column);
  if (active) active.focus();
}

const columnInputs = columns.map(column => {
  const label = document.createElement("label");
  const input = document.createElement("input");
  input.type = "checkbox";
  input.checked = true;
  input.value = column;
  input.addEventListener("change", () => drawTable(currentTableRows));
  label.append(input, document.createTextNode(" " + column));
  $("table-column-options").append(label);
  return input;
});

function setAllColumns(checked) {
  columnInputs.forEach(input => { input.checked = checked; });
  drawTable(currentTableRows);
}

$("select-all-columns").addEventListener("click", () => setAllColumns(true));
$("clear-all-columns").addEventListener("click", () => setAllColumns(false));

function drawTable(filtered) {
  currentTableRows = filtered;
  const visibleColumns = columnInputs.filter(input => input.checked).map(input => input.value);
  $("column-count").textContent = `(${visibleColumns.length} of ${columns.length} shown)`;

  const head = $("head");
  const body = $("body");
  head.replaceChildren();
  body.replaceChildren();

  if (!visibleColumns.length) {
    body.insertRow().insertCell().textContent = "Select a column to display it.";
    return;
  }

  const header = head.insertRow();
  const selectionHeader = document.createElement("th");
  selectionHeader.scope = "col";
  selectionHeader.textContent = "Select";
  header.append(selectionHeader);
  visibleColumns.forEach(column => {
    const th = document.createElement("th");
    th.scope = "col";
    if (sortableColumns.has(column)) {
      const button = document.createElement("button");
      const active = tableSort.column === column;
      const direction = active ? tableSort.direction : "none";
      const arrow = direction === "ascending" ? "▲" :
        direction === "descending" ? "▼" : "↕";
      const nextDirection = direction === "ascending" ? "descending" : "ascending";

      th.setAttribute("aria-sort", direction);
      button.type = "button";
      button.className = "sort-button";
      button.dataset.column = column;
      button.textContent = `${column} ${arrow}`;
      button.setAttribute("aria-label", `Sort ${column} ${nextDirection}`);
      button.addEventListener("click", () => changeTableSort(column));
      th.append(button);
    } else {
      th.textContent = column;
    }
    header.append(th);
  });

  if (!filtered.length) {
    const cell = body.insertRow().insertCell();
    cell.colSpan = visibleColumns.length + 1;
    cell.textContent = "No matching devices.";
    return;
  }

  const maxVisiblePrice = Math.max(
    0,
    ...filtered.map(device => device.price ?? 0)
  );

  sortedTableRows(filtered).forEach(device => {
    const tr = body.insertRow();
    const selectionCell = tr.insertCell();
    selectionCell.className = "device-checkbox-cell";

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.dataset.deviceSelection = device.deviceId || "";
    checkbox.checked = selectedDeviceIds.has(device.deviceId);
    checkbox.disabled = !device.deviceId;
    checkbox.setAttribute(
      "aria-label", `Select ${device.row.Brand} ${device.row["Model (Storage)"]}`
    );

    // Keep the checkbox independent of the row's scatter-highlight action.
    checkbox.addEventListener("click", event => event.stopPropagation());
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) {
        selectedDeviceIds.add(device.deviceId);
      } else {
        selectedDeviceIds.delete(device.deviceId);
      }
      saveSelectedDevices();
      refresh();

      // Keep keyboard focus when the table redraws.
      const reopened = [...body.querySelectorAll("input[data-device-selection]")]
        .find(input => input.dataset.deviceSelection === device.deviceId);
      if (reopened) reopened.focus({preventScroll: true});
      else $("only-selected-devices").focus({preventScroll: true});
    });

    selectionCell.append(checkbox);

    if (device.price !== null && device.deviceId) {
      tr.classList.add("device-selectable");
      tr.tabIndex = 0;
      tr.classList.toggle("device-highlighted", highlightedDeviceId === device.deviceId);
      tr.dataset.deviceId = device.deviceId;

      function toggleHighlight() {
        highlightedDeviceId = highlightedDeviceId === device.deviceId
          ? null : device.deviceId;
        refresh();
      }

      tr.addEventListener("click", event => {
        if (!event.target.closest("a, button")) toggleHighlight();
      });

      tr.addEventListener("keydown", event => {
        if (event.target !== tr || !["Enter", " "].includes(event.key)) return;
        event.preventDefault();
        toggleHighlight();
        const row = [...body.rows].find(
          candidate => candidate.dataset.deviceId === device.deviceId
        );
        row?.focus({preventScroll: true});
      });
    }
    visibleColumns.forEach(column => {
      const value = column === "Price (USD)" && device.price !== null
        ? currency.format(device.price)
        : column === "Storage (GB)" ? device.storage.toFixed(0)
        : device.row[column] || "—";
      const cell = tr.insertCell();
      cell.textContent = value;
      if (column === "Price (USD)" && device.priceType === "Historical price") {
        cell.append(document.createTextNode(" · Historical"));
      }
      if (column === "Price (USD)" && device.price !== null && maxVisiblePrice > 0) {
        cell.classList.add("price-bar-cell");
        cell.style.setProperty(
          "--price-bar-width",
          `${100 * device.price / maxVisiblePrice}%`
        );
      }
    });
  });
}

function clearHoveredRow() {
  const previous = $("body").querySelector("tr.device-hovered");
  if (previous) previous.classList.remove("device-hovered");
}

function scrollComparisonRowIntoView(row) {
  const container = $("table-scroll");
  if (container.scrollHeight <= container.clientHeight) return;

  const containerRect = container.getBoundingClientRect();
  const rowRect = row.getBoundingClientRect();
  const viewportTop = containerRect.top + container.clientTop;
  const viewportBottom = viewportTop + container.clientHeight;
  const headerHeight = $("head").getBoundingClientRect().height;
  const visibleTop = viewportTop + headerHeight + 4;
  const visibleBottom = viewportBottom - 4;

  // Move only the table's vertical scroll position, and only as far as needed.
  if (rowRect.top < visibleTop) {
    container.scrollTop += rowRect.top - visibleTop;
  } else if (rowRect.bottom > visibleBottom) {
    container.scrollTop += rowRect.bottom - visibleBottom;
  }
}

function highlightHoveredRow(event) {
  clearHoveredRow();

  const deviceId = event.points?.[0]?.customdata?.[5];
  if (!deviceId) return;

  const row = [...$("body").rows].find(
    candidate => candidate.dataset.deviceId === deviceId
  );
  if (row) {
    row.classList.add("device-hovered");
    scrollComparisonRowIntoView(row);
  }
}

function readMarkerPpi(raw) {
  const value = Number(raw);
  return Number.isFinite(value) && value > 0 ? value : null;
}

const bwPpiByDeviceId = new Map(
  devices.map(device => [device.deviceId, readMarkerPpi(device.row["B&W PPI"])])
);

const maxMarkerPpi = Math.max(
  1, ...[...bwPpiByDeviceId.values()].map(value => value ?? 0)
);

function markerSizeSettings() {
  return {
    mode: "storage",
    max: maxStoragePerDollar,
    unit: "GB/USD",
    note: "Larger markers = more storage per dollar (GB/USD).",
    format: new Intl.NumberFormat("en-US", {maximumSignificantDigits: 3}),
  };
}

function markerDiameter(value, maximum) {
  return value === null ? 8 : 34 * Math.sqrt(value / maximum);
}

let selectedStorageTier = null;

function storageTierFor(device) {
  const rate = storagePerDollar(usdPerGB(device.price, device.storage));
  if (rate === null) return null;

  const quarter = maxStoragePerDollar * 0.25;
  const half = maxStoragePerDollar * 0.50;
  return rate <= quarter ? 0.25 : rate <= half ? 0.50 : 1;
}

function matchesStorageTier(device) {
  return selectedStorageTier === null ||
    storageTierFor(device) === selectedStorageTier;
}

function updateStorageTierCounts(rows) {
  const counts = new Map([[0.25, 0], [0.50, 0], [1, 0]]);
  for (const device of rows) {
    const tier = storageTierFor(device);
    if (tier !== null) counts.set(tier, counts.get(tier) + 1);
  }

  for (const badge of $("marker-size-examples").querySelectorAll("[data-tier-count]")) {
    const number = counts.get(Number(badge.dataset.tierCount)) || 0;
    badge.textContent = String(number);
    badge.setAttribute("aria-label", `${number} matching devices`);
  }
}

function updateStorageTierButtons() {
  let activeButton = null;
  for (const button of $("marker-size-examples").querySelectorAll("[data-storage-tier]")) {
    const active = Number(button.dataset.storageTier) === selectedStorageTier;
    button.setAttribute("aria-pressed", String(active));
    if (active) activeButton = button;
  }

  $("active-storage-tier").hidden = activeButton === null;
  $("active-storage-tier-text").textContent = activeButton
    ? `GB/USD: ${activeButton.title}`
    : "";
}

$("clear-storage-tier").addEventListener("click", () => {
  const previous = $("marker-size-examples").querySelector(
    '[data-storage-tier][aria-pressed="true"]'
  );
  selectedStorageTier = null;
  updateStorageTierButtons();
  refresh();
  previous?.focus({preventScroll: true});
});

$("reset").addEventListener("click", () => {
  selectedStorageTier = null;
  updateStorageTierButtons();
}, {capture: true});

function buildMarkerSizeLegend() {
  const settings = markerSizeSettings();
  const examples = $("marker-size-examples");
  examples.replaceChildren();
  $("marker-size-note").textContent = settings.note;

  for (const fraction of [0.25, 0.50, 1]) {
    const value = settings.max * fraction;
    const row = document.createElement("button");
    row.type = "button";
    row.className = "marker-size-example storage-tier-button";
    row.dataset.storageTier = String(fraction);
    row.setAttribute("aria-pressed", String(selectedStorageTier === fraction));

    const quarter = settings.format.format(settings.max * 0.25);
    const half = settings.format.format(settings.max * 0.50);
    const rangeText = fraction === 0.25 ? `At most ${quarter} GB/USD`
      : fraction === 0.50 ? `Above ${quarter} and up to ${half} GB/USD`
      : `Above ${half} GB/USD`;

    row.title = rangeText;
    row.setAttribute("aria-label", `Filter devices: ${rangeText}`);
    row.addEventListener("click", () => {
      selectedStorageTier = selectedStorageTier === fraction ? null : fraction;
      updateStorageTierButtons();
      refresh();
    });

    const slot = document.createElement("span");
    slot.className = "marker-size-slot";
    const dot = document.createElement("span");
    dot.className = "marker-size-dot";
    dot.setAttribute("aria-hidden", "true");
    const diameter = `${markerDiameter(value, settings.max)}px`;
    dot.style.width = diameter;
    dot.style.height = diameter;
    slot.append(dot);

    const label = document.createElement("span");
    label.className = "storage-tier-label";

    const name = document.createElement("strong");
    name.textContent = fraction === 0.25 ? "Small" : fraction === 0.50 ? "Medium" : "Large";

    const range = document.createElement("small");
    range.textContent = fraction === 0.25 ? `≤ ${quarter} GB/USD`
      : fraction === 0.50 ? `> ${quarter}–≤ ${half} GB/USD`
      : `> ${half} GB/USD`;

    const badge = document.createElement("span");
    badge.className = "storage-tier-count";
    badge.dataset.tierCount = String(fraction);
    badge.textContent = "0";

    label.append(name, range);
    row.append(slot, label, badge);
    examples.append(row);
  }
}

buildMarkerSizeLegend();

const sidebarBrandButtons = new Map();

for (const brand of brands) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "sidebar-brand-button";
  button.setAttribute("aria-pressed", "true");

  const swatch = document.createElement("span");
  swatch.className = "sidebar-brand-swatch";
  swatch.style.backgroundColor = colors[brand];
  swatch.setAttribute("aria-hidden", "true");

  const name = document.createElement("span");
  name.className = "sidebar-brand-name";
  name.textContent = brand;
  button.append(swatch, name);

  button.addEventListener("click", () => {
    const selected = brandInputs.filter(input => input.checked);
    const restoreAll = selected.length === 1 && selected[0].value === brand;

    brandInputs.forEach(input => {
      input.checked = restoreAll || input.value === brand;
    });
    refresh();
  });

  $("sidebar-brand-list").append(button);
  sidebarBrandButtons.set(brand, button);
}

function updateSidebarBrands(highlightedBrands) {
  for (const [brand, button] of sidebarBrandButtons) {
    button.setAttribute("aria-pressed", String(highlightedBrands.has(brand)));
  }
}

function drawChart(plotted, highlightedBrands) {
  updateSidebarBrands(highlightedBrands);
  const traces = brands.flatMap(brand => {
    const group = plotted.filter(device => device.row.Brand === brand);
    if (!group.length) return [];
    return [{
      type: "scatter",
      mode: "markers",
      name: brand,
      x: group.map(device => device.storage),
      y: group.map(device => device.price),
      marker: {
        color: colors[brand],
        opacity: group.map(device => {
          if (highlightedDeviceId !== null) {
            return device.deviceId === highlightedDeviceId ? 1 : 0.14;
          }
          return highlightedBrands.has(brand) ? 1 : 0.18;
        }),
        size: 13,
        symbol: group.map(device => symbols[device.priceType]),
      },
      customdata: group.map(device => [
        device.row["Model (Storage)"],
        device.priceType === "Web reference" ? "Web price" : device.priceType,
        device.source, device.note || "—", device.collected || "—",
        device.deviceId,
      ].map(safeText)),
      hovertemplate: "<b>%{customdata[0]}</b>" +
        "<br>Price: $%{y:,.2f} USD<br>Storage: %{x:.0f} GB" +
        "<br>%{customdata[1]}<extra></extra>",
    }];
  });

  for (const trace of traces) {
    const rates = trace.x.map((storage, index) => usdPerGB(trace.y[index], storage));
    trace.text = rates.map(rate => rate === null ? "—" : rate.toFixed(2));
    const settings = markerSizeSettings();
    const markerValues = rates.map((rate, index) =>
      settings.mode === "ppi"
        ? (bwPpiByDeviceId.get(trace.customdata[index][5]) ?? null)
        : storagePerDollar(rate)
    );

    trace.marker.size = markerValues.map(value =>
      markerDiameter(value, settings.max)
    );

    const markerHoverIndex = trace.customdata[0].length;
    trace.customdata = trace.customdata.map((fields, index) => {
      const value = markerValues[index];
      const formatted = value === null
        ? "Not recorded"
        : `${settings.format.format(value)} ${settings.unit}`;
      return [...fields, formatted];
    });

    const markerLabel = settings.mode === "ppi"
      ? "Black &amp; White PPI"
      : "Storage per dollar";
    trace.hovertemplate = trace.hovertemplate.replace(
      "<extra>",
      `<br>${markerLabel}: %{customdata[${markerHoverIndex}]}<extra>`
    );
    trace.hovertemplate = trace.hovertemplate.replace(
      "<extra>",
      "<br>Price per GB (USD/GB): %{text}<extra>"
    );
  }

  Plotly.react("chart", traces, {
    showlegend: false,
    height: $("chart").clientHeight || 350,
    title: {text: "Price by Storage and Brand"},
    xaxis: {title: {text: "Storage (GB)"}, tickformat: ".0f"},
    yaxis: {title: {text: "Price (USD)"}, tickprefix: "$"},
    paper_bgcolor: "white",
    plot_bgcolor: "#f6f8fa",
    margin: {t: 36, r: 25, b: 55, l: 65},
    legend: {itemclick: "toggle", itemdoubleclick: false},
    annotations: plotted.length ? [] : [{
      x: 0.5, y: 0.5, xref: "paper", yref: "paper",
      text: "No matching devices with a USD price", showarrow: false,
    }],
  }, {responsive: true, displaylogo: false}).then(chart => {
    if (!chart.dataset.deviceLinksBound) {
      chart.on("plotly_click", openDevicePage);
      chart.on("plotly_hover", highlightHoveredRow);
      chart.on("plotly_unhover", clearHoveredRow);
      chart.on("plotly_legendclick", event => {
        const brand = event.data[event.curveNumber]?.name;
        if (!brandInputs.some(input => input.value === brand)) return false;

        const selected = brandInputs.filter(input => input.checked);
        const restoreAll = selected.length === 1 && selected[0].value === brand;
        brandInputs.forEach(input => {
          input.checked = restoreAll || input.value === brand;
        });
        requestAnimationFrame(refresh);
        return false;
      });
      chart.dataset.deviceLinksBound = "yes";
    }
  });
}

const batteryValues = devices
  .map(device => Number(device.row["Battery (mAh)"]))
  .filter(value => Number.isFinite(value) && value > 0);

// Round the full dataset's maximum up to the next 1,000 mAh.
const batteryGaugeMax = Math.max(
  1000,
  Math.ceil(Math.max(0, ...batteryValues) / 1000) * 1000
);

function drawBatteryGauge(average) {
  const hasValue = average !== null;
  const ticks = [0, batteryGaugeMax / 2, batteryGaugeMax];

  Plotly.react("battery-gauge", [{
    type: "indicator",
    mode: "gauge",
    value: hasValue ? average : 0,
    gauge: {
      shape: "angular",
      axis: {
        range: [0, batteryGaugeMax],
        tickvals: ticks,
        ticktext: ticks.map(value => value.toLocaleString("en-US")),
        tickfont: {size: 10},
      },
      bar: {color: "#2674a6", thickness: 0.7},
      bgcolor: "#e8eef3",
      borderwidth: 0,
    },
  }], {
    height: 50,
    margin: {t: 4, r: 10, b: 8, l: 10},
    paper_bgcolor: "rgba(0,0,0,0)",
  }, {responsive: true, displayModeBar: false, staticPlot: true});

  // An empty gauge stays neutral. The metric card displays a dash.
  $("battery-gauge").setAttribute(
    "aria-label",
    hasValue ? `Average battery capacity: ${average} mAh` : "No battery data"
  );
}

function drawMetrics(filtered) {
  $("kpi-count").textContent = filtered.length;

  const metricNumber = new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 1,
  });

  function showAverage(id, rawValues, format) {
    const values = rawValues
      .filter(value => value != null && String(value).trim() !== "")
      .map(Number)
      .filter(value => Number.isFinite(value) && value > 0);

    const average = values.length
      ? values.reduce((sum, value) => sum + value, 0) / values.length
      : null;

    $(id).textContent = average === null ? "—" : format(average);

    return average;
  }

  showAverage("kpi-price", filtered.map(d => d.price),
    value => currency.format(value));
  showAverage("kpi-weight", filtered.map(d => d.row["Weight (g)"]),
    value => `${metricNumber.format(value)} g`);
  const averageBattery = showAverage(
    "kpi-battery", filtered.map(d => d.row["Battery (mAh)"]),
    value => `${metricNumber.format(value)} mAh`
  );
  drawBatteryGauge(averageBattery);
}

function matchesPriceType(device) {
  const mode = $("price-type-filter").value;
  if (mode === "exclude-historical") return device.priceType !== "Historical price";
  if (mode === "verified") {
    return device.price !== null && [
      "Automatically collected", "Web reference", "Pre-owned listing"
    ].includes(device.priceType);
  }
  if (mode === "automatic") {
    return device.price !== null && device.priceType === "Automatically collected";
  }
  return true;
}

function searchText(value) {
  return String(value ?? "").normalize("NFKC").toLowerCase();
}

$("clear-model-search").addEventListener("click", () => {
  $("model-search").value = "";
  refresh();
  $("model-search").focus();
});

$("reset").addEventListener("click", () => {
  $("model-search").value = "";
}, {capture: true});

const specMissingPpi = "__missing_ppi__";

function specPpi(raw) {
  const value = Number(raw);
  return Number.isFinite(value) && value > 0 ? value : null;
}

function populateSpecSelect(id, options) {
  const select = $(id);
  select.replaceChildren(new Option("Any", ""));
  for (const [label, value] of options) {
    select.append(new Option(label, value));
  }
}

const availableSizeSegments = [...new Set(
  devices.map(device => device.row["Size Segment"]).filter(Boolean)
)];
const sizeSegmentOrder = ["Pocket", "Standard", "Productivity"];
const orderedSizeSegments = [
  ...sizeSegmentOrder.filter(segment => availableSizeSegments.includes(segment)),
  ...availableSizeSegments.filter(segment => !sizeSegmentOrder.includes(segment)),
];
populateSpecSelect("spec-size-segment",
  orderedSizeSegments.map(segment => [segment, segment])
);

for (const [id, column] of [
  ["spec-bw-ppi", "B&W PPI"],
  ["spec-color-ppi", "Color PPI"],
]) {
  const values = devices.map(device => specPpi(device.row[column]));
  const choices = [...new Set(values.filter(value => value !== null))]
    .sort((a, b) => a - b)
    .map(value => [`${value} PPI`, String(value)]);
  if (values.includes(null)) {
    choices.push(["No recorded value", specMissingPpi]);
  }
  populateSpecSelect(id, choices);
}

function matchesSpecPpi(raw, selected) {
  if (selected === "") return true;
  const value = specPpi(raw);
  return selected === specMissingPpi ? value === null : value === Number(selected);
}

function readSpecFilter() {
  return {
    segment: $("spec-size-segment").value,
    bw: $("spec-bw-ppi").value,
    color: $("spec-color-ppi").value,
  };
}

function matchesRestoredSpecs(device, filter) {
  return (!filter.segment || device.row["Size Segment"] === filter.segment) &&
    matchesSpecPpi(device.row["B&W PPI"], filter.bw) &&
    matchesSpecPpi(device.row["Color PPI"], filter.color);
}

$("reset").addEventListener("click", () => {
  for (const id of [
    "spec-size-segment", "spec-bw-ppi", "spec-color-ppi",
  ]) $(id).value = "";
}, {capture: true});

function refresh() {
  updateStorageTierCounts([]);
  updateSelectionCount();
  syncBudgetSliders();
  const selected = new Set(brandInputs.filter(input => input.checked).map(input => input.value));
  const min = $("min").value === "" ? -Infinity : $("min").valueAsNumber;
  const max = $("max").value === "" ? Infinity : $("max").valueAsNumber;
  const hasBudget = min !== -Infinity || max !== Infinity;
  const front = $("front").value;
  const water = $("water").value;

  if (min > max) {
    $("status").textContent = "Minimum budget must be less than or equal to maximum budget.";
    drawMetrics([]);
    drawTable([]);
    drawChart([], selected);
    return;
  }

  const searchTerms = searchText($("model-search").value)
    .trim().split(/\s+/).filter(Boolean);
  const onlySelected = $("only-selected-devices").checked;
  const restoredSpecFilter = readSpecFilter();
  const matchingBeforeTier = devices.filter(device =>
    matchesRestoredSpecs(device, restoredSpecFilter) &&
    (!onlySelected || selectedDeviceIds.has(device.deviceId)) &&
    searchTerms.every(term =>
      searchText(`${device.row.Brand} ${device.row["Model (Storage)"]}`).includes(term)
    ) &&
    matchesPriceType(device) &&
    (!front || feature(device.row.Frontlight) === front) &&
    (!water || waterproof(device.row.Waterproof) === water) &&
    (!hasBudget || (device.price !== null && device.price >= min && device.price <= max))
  );
  updateStorageTierCounts(
    matchingBeforeTier.filter(device => selected.has(device.row.Brand))
  );
  const matchingOtherFilters = matchingBeforeTier.filter(matchesStorageTier);
  const filtered = matchingOtherFilters.filter(device => selected.has(device.row.Brand));
  const plotted = matchingOtherFilters.filter(device => device.price !== null);
  drawMetrics(filtered);
  if (highlightedDeviceId !== null &&
      !filtered.some(device => device.deviceId === highlightedDeviceId)) {
    highlightedDeviceId = null;
  }
  drawTable(filtered);
  drawChart(plotted, selected);
  const highlighted = plotted.filter(device => selected.has(device.row.Brand)).length;
  $("status").textContent = `${filtered.length} devices in table · ${highlighted} of ${plotted.length} plotted devices highlighted`;
}

$("filter-menu").addEventListener("click", () => {
  const button = $("filter-menu");
  const panel = $("filter-panel");
  panel.hidden = !panel.hidden;
  button.setAttribute("aria-expanded", String(!panel.hidden));
  button.textContent = panel.hidden ? "Menu ▸" : "Menu ▾";
});

$("filters").addEventListener("submit", event => event.preventDefault());
const maxKnownPrice = Math.max(
  0, ...devices.map(device => device.price ?? 0)
);
const budgetCeiling = Math.max(100, Math.ceil(maxKnownPrice / 50) * 50);
const lowSlider = $("budget-low-slider");
const highSlider = $("budget-high-slider");

for (const slider of [lowSlider, highSlider]) {
  slider.min = "0";
  slider.max = String(budgetCeiling);
  slider.step = "0.01";
}

function syncBudgetSliders() {
  const min = $("min").valueAsNumber;
  const max = $("max").valueAsNumber;
  const low = Number.isFinite(min) ? Math.max(0, Math.min(min, budgetCeiling)) : 0;
  const high = Number.isFinite(max)
    ? Math.max(0, Math.min(max, budgetCeiling))
    : budgetCeiling;
  lowSlider.value = String(low);
  highSlider.value = String(high);

  const track = $("budget-track");
  track.style.setProperty("--range-low", `${100 * Math.min(low, high) / budgetCeiling}%`);
  track.style.setProperty("--range-high", `${100 * Math.max(low, high) / budgetCeiling}%`);

  // If the thumbs meet at the upper end, keep the lower thumb accessible.
  lowSlider.style.zIndex = low === high && high === budgetCeiling ? "2" : "1";
  highSlider.style.zIndex = low === high && high === budgetCeiling ? "1" : "2";
}

$("filters").addEventListener("input", event => {
  if (event.target === lowSlider) {
    const low = Math.min(lowSlider.valueAsNumber, highSlider.valueAsNumber);
    $("min").value = low === 0 ? "" : low.toFixed(2);
  } else if (event.target === highSlider) {
    const high = Math.max(highSlider.valueAsNumber, lowSlider.valueAsNumber);
    $("max").value = high === budgetCeiling ? "" : high.toFixed(2);
  }
  refresh();
});
$("reset").addEventListener("click", () => {
  $("price-type-filter").value = "";
  brandInputs.forEach(input => { input.checked = true; });
  ["min", "max", "front", "water"].forEach(id => { $(id).value = ""; });
  refresh();
});

refresh();
</script>
</body>
</html>'''

OUTPUT.write_text(
    page.replace("__DATA__", data).replace("__PLOTLY__", get_plotlyjs()),
    encoding="utf-8",
)
print(f"Saved {OUTPUT.name}: {len(devices)} devices.")
