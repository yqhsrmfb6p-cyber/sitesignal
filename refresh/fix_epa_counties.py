"""Fill county FIPS for EPA data center records that EPA lists as 'Undetermined' (Step 159b).
Run after rebuilding data/processed/epa_datacenter_air_inventory.csv (Notebook 09):
    python3 refresh/fix_epa_counties.py
Reports any records still missing a county so they can be added to data/raw/epa_county_fixes.csv."""
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parent.parent
p = ROOT / "data/processed/epa_datacenter_air_inventory.csv"
e = pd.read_csv(p, dtype=str)
fx = pd.read_csv(ROOT / "data/raw/epa_county_fixes.csv", comment="#", dtype=str)
m = dict(zip(fx["epa_air_id"], fx["county_fips"]))
miss = e["county_fips"].isna()
e.loc[miss, "county_fips"] = e.loc[miss, "epa_air_id"].map(m)
e.to_csv(p, index=False)
still = e[e["county_fips"].isna()]
print(f"Filled {int(miss.sum() - len(still))} of {int(miss.sum())} records with no county.")
if len(still):
    print("STILL MISSING (add to data/raw/epa_county_fixes.csv):")
    print(still[["epa_air_id", "facility_name", "street_address", "city", "state"]].to_string(index=False))
