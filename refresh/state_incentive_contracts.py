# SITESIGNAL | Step 152 — State data center incentive contracts outside Texas (Indiana; Illinois added in Step 158)
#
# Survey of statewide data center tax-break records (Dec 2026):
#   Virginia  — VEDP signs an MOU per data center, but only statewide totals are published.
#   Georgia   — Revenue publishes each county's investment THRESHOLD, not the projects.
#   Ohio      — Tax Credit Authority approvals (18 companies); the exemption was frozen
#               in 2026, so it no longer produces new signals.
#   Indiana   — IEDC transparency portal lists every data center sales-tax-exemption
#               contract (fund type DATA) with recipient, county, contract date and
#               expected investment — often code-named LLCs. -> used here.
# This step: (1) lead time from each Indiana contract to the county's first EPA
# air-permit record for a data center, (2) the model's national rank for each county.
# Caveat: several EPA "first record" dates are 2026-11-23 (a batch entry), so lead times are rough.
# The watch list (s149) reads the file as part of signal 5 (incentive deal).

import os
import re
import numpy as np
import pandas as pd
from pathlib import Path

project_root = Path.home() / "data-center-predictor"
processed = project_root / "data/processed"
AS_OF = pd.Timestamp(os.environ.get("SITESIGNAL_AS_OF", "2026-11-30"))   # monthly refresh sets this

sdir = project_root / "data/raw/state_incentives"
files = [("IN", sdir / "in_iedc_data_center_contracts.csv"),
         ("IL", sdir / "il_dceo_data_center_certificates.csv"),   # Step 158
         ("OH", sdir / "oh_tca_data_center_exemptions.csv"),      # Step 159
         ("OH", sdir / "oh_statewide_agreement_sites.csv"),       # Step 159b: sites under the Amazon/Meta/Google statewide deals
         ("WI", sdir / "wi_wedc_data_center_certifications.csv"),  # Step 162: WEDC data center sales tax certifications
         ("LA", sdir / "la_fastlane_data_center_notifications.csv"),  # Step 163: LED FastLane advance notifications
         ("LA", sdir / "la_led_data_center_exemption_announcements.csv"),  # Step 164: LED releases naming the Act 730 data center exemption
         ("IA", sdir / "ia_ieda_data_center_approvals.csv")]  # Step 174: IEDA HQJ approvals of local data center tax exemptions
parts = []
for st, p in files:
    if p.exists():
        d = pd.read_csv(p, comment="#", parse_dates=["contract_date"])
        if "state" not in d:
            d["state"] = st
        parts.append(d)
inc = pd.concat(parts, ignore_index=True)
master = pd.read_csv(processed / "master_county_transmission.csv", dtype={"county_fips": str})
epa = pd.read_csv(processed / "epa_datacenter_air_inventory.csv", dtype={"county_fips": str})
national = pd.read_csv(processed / "forecast_2026_12_national.csv", dtype={"county_fips": str})

def norm(c):
    return re.sub(r"[^a-z]", "", str(c).lower().replace(" county", "").replace(" parish", "").replace("saint", "st"))
fips_of = dict(zip(master["state"] + "|" + master["county_name"].map(norm), master["county_fips"]))
inc["county_fips"] = (inc["state"] + "|" + inc["county"].map(norm)).map(fips_of)

epa = epa[epa["state"].isin(set(inc["state"]))].copy()
epa["date"] = pd.to_datetime(epa["epa_first_record"], errors="coerce")
def timing(r):
    if pd.isna(r["contract_date"]):
        return pd.Series({"first_epa_after": pd.NaT, "lead_months": np.nan, "timing": "contract pending"})
    e = epa[epa["county_fips"] == r["county_fips"]]["date"].dropna()
    before = e[e <= r["contract_date"]]
    after = e[e > r["contract_date"]]
    lead = (after.min() - r["contract_date"]).days / 30.4 if len(after) else np.nan
    if len(after):
        status = "came BEFORE the air permit"
    elif len(before):
        status = "air permit already on file"
    else:
        status = "no air permit yet"
    return pd.Series({"first_epa_after": after.min() if len(after) else pd.NaT,
                      "lead_months": round(lead, 1) if lead == lead else np.nan, "timing": status})
inc = pd.concat([inc, inc.apply(timing, axis=1)], axis=1)
inc = inc.merge(national[["county_fips", "rank", "chance_24mo"]].rename(columns={"rank": "us_rank_now"}),
                on="county_fips", how="left")
inc["chance_pct_now"] = (inc["chance_24mo"] * 100).round(1)
# live = signed in the last 24 months, pending, or a large ($100M+) contract with no air permit on file yet
inc["recent"] = (inc["contract_date"].isna() | (inc["contract_date"] > AS_OF - pd.DateOffset(months=24))
                 | ((inc["timing"] == "no air permit yet") & (inc["expected_investment_usd"] >= 1e8)
                    & (inc["contract_date"] > AS_OF - pd.DateOffset(months=36))))

out = inc[["contract_date", "state", "county", "county_fips", "recipient", "city", "contract_status",
           "expected_investment_usd", "timing", "first_epa_after", "lead_months", "us_rank_now",
           "chance_pct_now", "recent"]].sort_values("contract_date")
out.to_csv(processed / "state_dc_incentive_contracts.csv", index=False)

print("SITESIGNAL | Step 152/158 — State data center incentive contracts (Indiana IEDC, Illinois DCEO, Ohio TCA + statewide-deal sites, Wisconsin WEDC, Louisiana FastLane + LED releases)")
print("-" * 45)
print("By state:", out["state"].value_counts().to_dict())
print(f"Contracts: {len(out)} in {out['county_fips'].nunique()} counties | unmatched counties: {int(out['county_fips'].isna().sum())}")
print("Timing vs EPA air-permit records:", out["timing"].value_counts().to_dict())
led = out[out["timing"] == "came BEFORE the air permit"]
if len(led):
    print(f"Median lead time before the first EPA air permit: {led['lead_months'].median():.0f} months")
show = out.assign(investment_musd=(out["expected_investment_usd"] / 1e6).round(0)).drop(
    columns=["county_fips", "expected_investment_usd", "chance_pct_now"])
display(show.set_index("contract_date"))
print(f"\nLive signal (last 24 months, pending, or large and not yet permitted): {int(out['recent'].sum())} contracts, "
      f"{out[out['recent']]['county'].nunique()} counties")
print("\nSaved data/processed/state_dc_incentive_contracts.csv", out.shape)
print("\nStep 152 — State incentive contracts: COMPLETE")
