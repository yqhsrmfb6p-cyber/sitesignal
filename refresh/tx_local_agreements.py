# SITESIGNAL | Step 151b — Local incentive agreements as an early signal (offline)
#
# Do Texas city/county incentive agreements for data centers come BEFORE
# construction records, and do they flag counties the model ranks low?
#   1. Pick out data center agreements (named company or "data center" in the summary).
#   2. Lead time: months from the agreement to the county's first data center
#      construction record (TDLR registration) after it.
#   3. Live signal: agreements in the last 24 months -> new watch-list signal (Step 149).

import os
import re
import numpy as np
import pandas as pd
from pathlib import Path

project_root = Path.home() / "data-center-predictor"
processed = project_root / "data/processed"
raw = project_root / "data/raw/tx_local_agreements"
AS_OF = pd.Timestamp(os.environ.get("SITESIGNAL_AS_OF", "2026-11-30"))   # monthly refresh sets this
RECENT = AS_OF - pd.DateOffset(months=24)   # lead time is ~14 months, so 24 keeps deals not yet built

def pick(name):
    full, test = raw / f"{name}.csv", raw / f"{name}_TESTSUBSET.csv"
    return full if full.exists() else test
ch380 = pd.read_csv(pick("ch380_agreements"), dtype=str).fillna("")
ch312 = pd.read_csv(pick("ch312_abatements"), dtype=str).fillna("")
master = pd.read_csv(processed / "master_county_transmission.csv", dtype={"county_fips": str})
events = pd.read_csv(processed / "datacenter_events_tx.csv", dtype={"county_fips": str}, parse_dates=["event_date"])
national = pd.read_csv(processed / "forecast_2026_12_national.csv", dtype={"county_fips": str})
backtest = pd.read_csv(processed / "signal_backtest_4state.csv", dtype={"county_fips": str}, parse_dates=["prediction_date"])

tx = master[master["state"] == "TX"].copy()
tx["cname"] = tx["county_name"].str.replace(" County", "", regex=False).str.lower()
fips_of = tx.set_index("cname")["county_fips"]
CITY_COUNTY = {"round rock": "williamson", "sulphur springs": "hopkins", "dallas": "dallas", "irving": "dallas",
               "fort worth": "tarrant", "san antonio": "bexar", "plano": "collin", "allen": "collin",
               "abilene": "taylor", "amarillo": "potter", "houston": "harris", "hutto": "williamson"}

DC = (r"DATA ?CENT|DATACENT|DATA CAMPUS|HYPERSCALE|SERVER FARM|DIGITAL REALTY|VANTAGE DATA|STACK INFRA|\(STACK\)|"
      r"CYRUSONE|\bQTS\b|QT SOUTH|COMPASS DATA|EDGED|SKYBOX DATA|SABEY|COLOGIX|EQUINIX|COREWEAVE|SWITCH, LTD|LANCIUM|"
      r"CRUSOE|AMAZON DATA|MICROSOFT|GOOGLE|META PLATFORMS|FACEBOOK|POWERED SHELL|BITCOIN|CRYPTO")
NOT_DC = r"SKYBOX SUITES|PER NEW JOB"   # stadium suites; Microsoft's Irving office (job grants)
CRYPTO = r"BITCOIN|CRYPTO|MINING|RIOT|MARATHON|CORE SCIENTIFIC"

# ---- 1. Chapter 380/381 agreements ------------------------------------------------
a = ch380.copy()
text = (a["entity_nm"] + " " + a.get("ent_assumed_nm", "") + " " + a["agmt_smry"]).str.upper()
a = a[text.str.contains(DC) & ~text.str.contains(NOT_DC)].copy()
a["date"] = pd.to_datetime(a["eff_dt"], errors="coerce")
upd = pd.to_datetime(a["lst_upd_ts"].str[:10], errors="coerce")
a.loc[a["date"] > upd, "date"] = upd            # e.g. Amazon Grand Prairie typed as 2041
def county_of(r):
    if r["govt_type"] == "County":
        return r["govt_name"].lower()
    if r["cnty1_nm"]:
        return r["cnty1_nm"].lower()
    return CITY_COUNTY.get(r["govt_name"].lower())
a["county"] = a.apply(county_of, axis=1)
a["registry"] = "Ch. 380/381"
a = a.rename(columns={"entity_nm": "company", "agmt_smry": "summary", "govt_name": "government"})

# ---- 2. Chapter 312 abatements (date = reporting date, an upper bound) -------------
b = ch312.copy()
t2 = (b["Reinvestment Zone Name"] + " " + b["Property Owner(s) Name"]).str.upper()
b = b[t2.str.contains(DC) & ~t2.str.contains(NOT_DC)].copy()
b["date"] = pd.to_datetime(b["Submission Date"], errors="coerce")
cad = b["CAD Name (Reporting Entity)"].str.replace(" CAD", "", regex=False).str.lower().str.strip()
b["county"] = [c if c in fips_of.index else c.split()[0] for c in cad]   # "fort bend" stays; "potter randall" -> potter
b["registry"] = "Ch. 312 (reported date)"
b["agmt_type"] = "New"
b = b.rename(columns={"Property Owner(s) Name": "company", "Reinvestment Zone Name": "summary",
                      "Lead Taxing Unit Name": "government"})

cols = ["registry", "agmt_type", "date", "county", "government", "company", "summary"]
ag = pd.concat([a[cols], b[cols]], ignore_index=True)
ag["county_fips"] = ag["county"].map(fips_of)
ag["is_crypto"] = (ag["company"] + " " + ag["summary"]).str.upper().str.contains(CRYPTO)
# one row per project: earliest date per company and county (amendments repeat the deal)
ag["firm"] = ag["company"].str.upper().str.extract(r"^([A-Z0-9]+)", expand=False)
ag = ag.sort_values("date").drop_duplicates(["firm", "county_fips"]).reset_index(drop=True)

# ---- 3. Lead time to construction records ----------------------------------------
ev = events[~events["is_crypto"].astype(str).str.lower().eq("true")
            & events["event_type"].isin(["new_site", "expansion"])
            & (events["source"] != "TX Comptroller")]
def timing(r):
    e = ev[ev["county_fips"] == r["county_fips"]]["event_date"]
    before = e[(e <= r["date"]) & (e > r["date"] - pd.DateOffset(months=12))]
    after = e[(e > r["date"]) & (e <= r["date"] + pd.DateOffset(months=36))]
    lead = (after.min() - r["date"]).days / 30.4 if len(after) else np.nan
    if len(before):
        status = "construction already under way"
    elif len(after):
        status = "came BEFORE construction"
    elif r["date"] + pd.DateOffset(months=36) > AS_OF:
        status = "too recent to tell"
    else:
        status = "no construction record followed"
    return pd.Series({"lead_months": round(lead, 1) if lead == lead else np.nan, "timing": status})
ag = pd.concat([ag, ag.apply(timing, axis=1)], axis=1)

# model rank at the Dec 31 before the agreement (backtest years) and today
bt = backtest[["county_fips", "prediction_date", "rank"]]
def rank_then(r):
    d = pd.Timestamp(year=r["date"].year - 1, month=12, day=31)
    m = bt[(bt["county_fips"] == r["county_fips"]) & (bt["prediction_date"] == d)]
    return m["rank"].iloc[0] if len(m) else np.nan
ag["model_rank_then_tx"] = ag.apply(rank_then, axis=1)
ag = ag.merge(national[["county_fips", "county_name", "rank"]].rename(columns={"rank": "us_rank_now"}),
              on="county_fips", how="left")
ag["recent"] = ag["date"] > RECENT

out = ag[["date", "county_name", "county_fips", "government", "company", "registry", "is_crypto", "timing",
          "lead_months", "model_rank_then_tx", "us_rank_now", "recent", "summary"]]
out.to_csv(processed / "tx_local_dc_agreements.csv", index=False)

dc = out[~out["is_crypto"]]
print("SITESIGNAL | Step 151 — Texas local incentive agreements")
print("-" * 45)
print("Source:", pick("ch380_agreements").name, "+", pick("ch312_abatements").name)
print(f"Data center agreements (one per project): {len(dc)} (+{int(out['is_crypto'].sum())} crypto, excluded)")
print("Timing vs construction records:", dc["timing"].value_counts().to_dict())
came_first = dc[dc["timing"] == "came BEFORE construction"]
if len(came_first):
    print(f"Median lead time when the agreement came first: {came_first['lead_months'].median():.0f} months")
display(dc.drop(columns=["county_fips", "summary", "is_crypto", "recent"]).set_index("date"))
print(f"\nLive signal — agreements since {RECENT:%b %Y}: {int(dc['recent'].sum())}")
display(dc[dc["recent"]][["county_name", "company", "us_rank_now", "summary"]])
print("\nSaved data/processed/tx_local_dc_agreements.csv", out.shape)
print("\nStep 151 — Local incentive agreements: COMPLETE")
