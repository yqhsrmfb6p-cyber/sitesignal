# SITESIGNAL | Step 149 — National Early-Warning Watch List
#
# Step 147's watch list, extended from VA/GA/OR/TX to every state, and checked
# against the national forecast (Step 148). Each county gets a count of CURRENT
# public, dated signals that the history-based model can't learn yet:
#   1. Data center construction in the last 12 months
#        VA/GA/OR/TX: state permits and TX building registrations (not Comptroller)
#        other states: a new EPA air-permit record for a data center (dated in or
#        after the last 12 months; crypto excluded)
#   2. Texas Comptroller data center registration in the last 12 months
#   3. Proposed power plant named for / owned by a data center developer (EIA-860 2025)
#   4. Large proposed independent (IPP) gas plant, 300 MW+ in the county
#   5. Incentive deal for a data center in the last 24 months: Texas city/county agreements (Step 151)
#      and Indiana state tax-exemption contracts (Step 152)
# Watch list = counties with 2+ signals, or 1 signal and a national rank below 100.
# Known gap: EIA still lists Connecticut's old counties, which no longer match the
# 2023 Census planning regions, so CT power plants are not matched.

import os
import re
import numpy as np
import pandas as pd
from pathlib import Path

project_root = Path.home() / "data-center-predictor"
processed = project_root / "data/processed"
AS_OF = pd.Timestamp(os.environ.get("SITESIGNAL_AS_OF", "2026-11-30"))   # monthly refresh sets this
YEAR_AGO = AS_OF - pd.DateOffset(months=12)

master = pd.read_csv(processed / "master_county_transmission.csv", dtype={"county_fips": str})
forecast = pd.read_csv(processed / "forecast_2026_12_national.csv", dtype={"county_fips": str})
events = pd.read_csv(processed / "datacenter_events_4state.csv", dtype={"county_fips": str}, parse_dates=["event_date"])
events["is_crypto"] = events["is_crypto"].astype(str).str.lower().eq("true")
epa = pd.read_csv(processed / "epa_datacenter_air_inventory.csv", dtype={"county_fips": str})
CRYPTO = r"CORE SCIENTIFIC|CRYPTO|BITCOIN|JOULE CAPITAL|MINING|RIOT|MARATHON|CLEANSPARK|BITDEER|COMPUTE NORTH|HUT 8|TERAWULF"
# Step 160: crypto sites converted to AI/HPC are NOT excluded from their conversion date on (sourced list)
_conv = pd.read_csv(project_root / "data/raw/crypto_ai_conversions.csv", comment="#", dtype=str)
def crypto_mask(df, name_col="facility_name", date_col="epa_first_record"):
    n = df[name_col].fillna("").str.upper()
    d = pd.to_datetime(df[date_col], errors="coerce")
    m = n.str.contains(CRYPTO)
    for _, c in _conv.iterrows():
        m &= ~(n.str.contains(c["pattern"]) & (d >= pd.Timestamp(c["ai_from"])))
    return m

FOUR = ["VA", "GA", "OR", "TX"]
comp = pd.read_csv(project_root / "data/raw/state_permits/tx_comptroller_qualifying_data_centers.csv", dtype=str)
gen = pd.read_excel(project_root / "data/raw/eia860_2025/3_1_Generator_Y2025.xlsx", sheet_name="Proposed", header=1)

def key(state, county):
    c = str(county).lower().replace(" county", "").replace(" parish", "").replace("city of ", "").strip()
    return f"{state}|{re.sub(r'[^a-z]', '', c)}"
master["key"] = [key(s, n) for s, n in zip(master["state"], master["county_name"])]
fips_of = master.drop_duplicates("key").set_index("key")["county_fips"]

signals = []
# 1. recent construction records
# Comptroller rows also sit in the events table; count them only as signal 2
rec = events[(events["event_date"] > YEAR_AGO) & (events["event_date"] <= AS_OF) & ~events["is_crypto"]
             & (events["source"] != "TX Comptroller")]
for f, g in rec.groupby("county_fips"):
    signals.append((f, "construction", f"{len(g)} data center construction record(s) in the last 12 months, e.g. {g.iloc[-1]['company']}"))
# 1a. records added by the monthly refresh (data/processed/live_events_monthly.csv)
mpath = processed / "live_events_monthly.csv"
if mpath.exists():
    mev = pd.read_csv(mpath, dtype={"county_fips": str}, parse_dates=["event_date"])
    mev = mev[(mev["event_date"] > YEAR_AGO) & (mev["event_date"] <= AS_OF) & mev["county_fips"].notna()
              & ~mev["company"].fillna("").str.upper().str.contains(CRYPTO)]
    for f, g in mev.groupby("county_fips"):
        g = g.sort_values("event_date")
        signals.append((f, "construction", f"{len(g)} new record(s) from the monthly refresh, e.g. {g.iloc[-1]['company']} "
                                           f"({g.iloc[-1]['source']}, {g.iloc[-1]['event_date']:%b %Y})"))
# 1b. other states: new EPA air-permit records
epa["date"] = pd.to_datetime(epa["epa_first_record"], errors="coerce")
# Step 167: drop sourced non-site records (data/raw/epa_record_exclusions.csv) and any record dated after the data cut-off
_excl = pd.read_csv(project_root / "data/raw/epa_record_exclusions.csv", comment="#", dtype=str)
_bad = epa["epa_air_id"].isin(_excl["epa_air_id"]) | (epa["date"] > AS_OF)
if _bad.any():
    print("EPA records left out of the signals (excluded or dated after the cut-off):",
          "; ".join(epa.loc[_bad, "facility_name"] + " (" + epa.loc[_bad, "state"] + ", " + epa.loc[_bad, "epa_first_record"].astype(str) + ")"))
epa = epa[~_bad]
ne = epa[~epa["state"].isin(FOUR) & epa["county_fips"].notna() & (epa["date"] > YEAR_AGO)
         & ~crypto_mask(epa)]
for f, g in ne.groupby("county_fips"):
    g = g.sort_values("date")
    signals.append((f, "construction", f"{len(g)} new EPA air permit record(s) for a data center since {YEAR_AGO:%b %Y}, e.g. {g.iloc[-1]['facility_name'].title()} ({g.iloc[-1]['date']:%b %Y})"))
# 1c. Texas local incentive agreements for data centers (Step 151), last 24 months
loc_path = processed / "tx_local_dc_agreements.csv"
if loc_path.exists():
    loc = pd.read_csv(loc_path, dtype={"county_fips": str}, parse_dates=["date"])
    loc = loc[(loc["date"] > AS_OF - pd.DateOffset(months=24)) & ~loc["is_crypto"].astype(str).str.lower().eq("true")
              & loc["county_fips"].notna()]
    for f, g in loc.groupby("county_fips"):
        g = g.sort_values("date")
        signals.append((f, "local_incentive", f"{len(g)} city/county incentive agreement(s) for a data center, e.g. {g.iloc[-1]['company']} with {g.iloc[-1]['government']} ({g.iloc[-1]['date']:%b %Y})"))
# 1d. State data center incentive contracts outside Texas (Step 152: Indiana IEDC)
def money(v):
    if pd.isna(v):
        return "investment not published"
    return f"${v / 1e9:,.1f}B" if v >= 1e9 else f"${v / 1e6:,.0f}M"
st_path = processed / "state_dc_incentive_contracts.csv"
if st_path.exists():
    st = pd.read_csv(st_path, dtype={"county_fips": str}, parse_dates=["contract_date"])
    st = st[st["recent"].astype(str).str.lower().eq("true") & st["county_fips"].notna()]
    for f, g in st.groupby("county_fips"):
        r = g.sort_values("contract_date").iloc[-1]
        when = f"{r['contract_date']:%b %Y}" if pd.notna(r["contract_date"]) else "pending"
        signals.append((f, "local_incentive", f"{len(g)} state incentive filing(s) for a data center, e.g. {r['recipient']} "
                                              f"({money(r['expected_investment_usd'])}{'' if pd.isna(r['expected_investment_usd']) else ' expected'}, {when})"))
# 2. Comptroller registrations
comp["date"] = pd.to_datetime(comp["effective_date"])
comp["county_fips"] = [fips_of.get(key("TX", c)) if isinstance(c, str) else None for c in comp["county"]]
cr = comp[(comp["date"] > YEAR_AGO) & comp["county_fips"].notna()]
for f, g in cr.groupby("county_fips"):
    signals.append((f, "tax_registration", f"{len(g)} Texas Comptroller data center registration(s), e.g. {g.iloc[-1]['data_center']}"))
# 3 and 4. proposed power
gen["key"] = [key(s, c) for s, c in zip(gen["State"], gen["County"])]
gen["county_fips"] = gen["key"].map(fips_of)
gen["mw"] = pd.to_numeric(gen["Nameplate Capacity (MW)"], errors="coerce").fillna(0)
DC_POWER = r"FERMI|INTERSECT|PACIFICO\b|CRUSOE|LANCIUM|VANTAGE|GALAXY|STARGATE|DATA CENTER|COREWEAVE|POOLSIDE|META |GOOGLE|AMAZON|MICROSOFT|ORACLE"
txt = (gen["Plant Name"].astype(str) + " " + gen["Utility Name"].astype(str)).str.upper()
dcp = gen[txt.str.contains(DC_POWER) & gen["county_fips"].notna()]
for f, g in dcp.groupby("county_fips"):
    if g["mw"].sum() < 50:   # skip tiny namesakes (e.g. "Pacifico Power" rooftop solar in CA)
        continue
    top = g.groupby("Plant Name")["mw"].sum().sort_values(ascending=False)
    signals.append((f, "dc_power", f"{g['mw'].sum():,.0f} MW proposed by data center-linked developers ({top.index[0]})"))
ipp_gas = gen[(gen["Energy Source 1"] == "NG") & (gen["Sector Name"].astype(str).str.startswith("IPP")) & gen["county_fips"].notna()]
big = ipp_gas.groupby("county_fips").agg(mw=("mw", "sum"), plant=("Plant Name", "first"))
for f, r in big[big["mw"] >= 300].iterrows():
    signals.append((f, "ipp_gas", f"{r['mw']:,.0f} MW of proposed independent gas generation ({r['plant']})"))

sig = pd.DataFrame(signals, columns=["county_fips", "signal", "detail"])
per = sig.groupby("county_fips").agg(signal_count=("signal", "nunique"),
                                     signals=("signal", lambda s: ", ".join(sorted(set(s)))),
                                     evidence=("detail", lambda d: " | ".join(d))).reset_index()
watch = forecast.merge(per, on="county_fips", how="inner")
watch["chance_pct"] = (watch["chance_24mo"] * 100).round(1)
# every county with at least one live signal (used by the dashboard's "Where next" view);
# the watch list below keeps only the early-warning cases
all_sig = watch.sort_values(["signal_count", "chance_pct"], ascending=[False, False])[
    ["county_fips", "county_name", "state", "rank", "chance_pct", "signal_count", "signals", "evidence"]]
all_sig.to_csv(processed / "live_signals_all_counties.csv", index=False)
watch = watch[(watch["signal_count"] >= 2) | (watch["rank"] > 100)]
watch = watch.sort_values(["signal_count", "chance_pct"], ascending=[False, False])
out = watch[["county_fips", "county_name", "state", "rank", "chance_pct", "signal_count", "signals", "evidence",
             "prior_permitted_sites", "history_source"]]
out.to_csv(processed / "early_warning_watchlist_national.csv", index=False)

print("SITESIGNAL | Step 149 — National Early-Warning Watch List")
print("-" * 45)
print("Signals found:", sig["signal"].value_counts().to_dict())
print("Counties on the watch list:", len(out), "| ranked below 100 nationally:", int((out["rank"] > 100).sum()))
print("By state:", out["state"].value_counts().to_dict())
display(out.drop(columns=["county_fips", "evidence", "history_source"]).head(30).set_index("county_name"))
print("\nCounties with any live signal:", len(all_sig), "| in the model's top 100:", int((all_sig["rank"] <= 100).sum()))
print("Saved data/processed/early_warning_watchlist_national.csv", out.shape, "and live_signals_all_counties.csv", all_sig.shape)
print("\nStep 149 — National watch list: COMPLETE")
