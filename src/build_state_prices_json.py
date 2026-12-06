"""Build data/dashboard/state_prices.json for the dashboard's Energy cost simulator (Step 171).

Reads data/processed/state_electricity_prices.csv, which Notebook 04 parsed from EIA's Electric Power Annual
(https://www.eia.gov/electricity/annual/secrev-map.php; data for 2025, released 2026-10-21): average retail price
of electricity by state and sector, in cents per kWh. Keeps the 50 states and DC.
"""
import csv, json
from pathlib import Path

root = Path(__file__).resolve().parent.parent
rows = []
with open(root / "data/processed/state_electricity_prices.csv", newline="") as f:
    for r in csv.DictReader(f):
        rows.append({"state": r["state"], "state_name": r["state_name"],
                     "industrial_cents_kwh": float(r["industrial_cents_kwh"]),
                     "commercial_cents_kwh": float(r["commercial_cents_kwh"]),
                     "data_year": int(r["energy_data_year"])})
rows.sort(key=lambda r: r["state_name"])
meta = [{"label": "build_state_prices_json.py", "value": Path(__file__).read_text(), "type": "code", "lang": "python"},
        {"label": "Input", "value": "state_electricity_prices.csv (EIA Electric Power Annual, data for 2025)"}]
out = root / "data/dashboard/state_prices.json"
out.write_text(json.dumps({"rows": rows, "meta": meta}, indent=1))
print(len(rows), "states;", rows[0], "->", out)
