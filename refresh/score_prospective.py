# SITESIGNAL | Step 167 — Score the frozen prediction logs as their windows close
#
# One outcome rule for every county, whatever its rank or signals:
#   a NEW data center site (not an expansion, not crypto mining) whose construction start falls
#   inside the log's 24-month window, from any of
#   1. state records already collected (VA DEQ, GA EPD, OR DEQ, TX TABS/Comptroller): event_type new_site_permit
#   2. EPA air inventory for all other states: first record minus 13 months (the measured median lag),
#      same rule the model uses for history
#   3. data/prospective/outcomes_log.csv: construction starts found by the fixed monthly searches
#      in MONTHLY_REFRESH.md (recorded for ANY county, with a source)
# A log is FINAL once today >= window_end + 13 months (time for EPA to catch up); before that it is INTERIM.
#
#     python refresh/score_prospective.py

import hashlib
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

project_root = Path(__file__).resolve().parent.parent   # Step 173: was Path.home() / "data-center-predictor", which a fresh scheduled-run shell lacks
processed = project_root / "data/processed"
pdir = project_root / "data/prospective"
TODAY = pd.Timestamp(date.today())
FOUR = {"VA", "GA", "OR", "TX"}
CRYPTO = r"CORE SCIENTIFIC|CRYPTO|BITCOIN|JOULE CAPITAL|MINING|RIOT|MARATHON|CLEANSPARK|BITDEER|COMPUTE NORTH|HUT 8|TERAWULF|MARA "

manifest = json.loads((pdir / "MANIFEST.json").read_text())

# ---- outcomes (same rule for all counties) --------------------------------------
conv = pd.read_csv(project_root / "data/raw/crypto_ai_conversions.csv", comment="#", dtype=str)
def crypto_mask(names, dates):
    n = names.fillna("").str.upper()
    m = n.str.contains(CRYPTO)
    for _, c in conv.iterrows():
        m &= ~(n.str.contains(c["pattern"]) & (dates >= pd.Timestamp(c["ai_from"])))
    return m

ev = pd.read_csv(processed / "datacenter_events_4state.csv", dtype={"county_fips": str}, parse_dates=["event_date"])
ev = ev[(ev["event_type"] == "new_site_permit") & ~ev["is_crypto"].astype(str).str.lower().eq("true")]
o_state = ev[["county_fips", "event_date"]].assign(source=ev["source"].astype(str), site=ev["company"].astype(str))

epa = pd.read_csv(processed / "epa_datacenter_air_inventory.csv", dtype={"county_fips": str})
epa = epa[~epa["state"].isin(FOUR) & epa["county_fips"].notna()].copy()
epa["first"] = pd.to_datetime(epa["epa_first_record"], errors="coerce")
epa = epa[epa["first"].notna() & ~epa["migrated_pre_2015"].astype(str).str.lower().eq("true")]
epa = epa[~crypto_mask(epa["facility_name"], epa["first"])]
excl = pd.read_csv(project_root / "data/raw/epa_record_exclusions.csv", comment="#", dtype=str)
epa = epa[~epa["epa_air_id"].isin(excl["epa_air_id"]) & (epa["first"] <= TODAY)]   # sourced exclusions; no future-dated records
o_epa = pd.DataFrame({"county_fips": epa["county_fips"], "event_date": epa["first"] - pd.DateOffset(months=13),
                      "source": "EPA first record " + epa["first"].dt.strftime("%Y-%m-%d") + " minus 13 months",
                      "site": epa["facility_name"]})

man_path = pdir / "outcomes_log.csv"
man = pd.read_csv(man_path, comment="#", dtype={"county_fips": str}, parse_dates=["construction_start"])
man = man[man["new_site"].astype(str).str.lower().eq("yes") & ~man["is_crypto"].astype(str).str.lower().eq("yes")]
o_man = man[["county_fips"]].assign(event_date=man["construction_start"],
                                    source="manual: " + man["source_url"].astype(str), site=man["site_name"])

outcomes = pd.concat([d for d in (o_state, o_epa, o_man) if len(d)], ignore_index=True).dropna(subset=["county_fips", "event_date"])

# ---- score each log -----------------------------------------------------------------
def auc(score, y):
    """Mann-Whitney AUC; higher score = more likely."""
    y = np.asarray(y, bool)
    if y.all() or not y.any():
        return np.nan
    r = pd.Series(score).rank().to_numpy()
    n1 = y.sum()
    return (r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * (~y).sum())

rows, hits_all = [], []
for name, info in sorted(manifest["logs"].items()):
    p = pdir / name
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != info["sha256"]:
        raise SystemExit(f"{name} was changed after it was frozen (sha256 mismatch). Not scoring it.")
    log = pd.read_csv(p, dtype={"county_fips": str})
    start, end = pd.Timestamp(info["as_of"]), pd.Timestamp(info["window_end"])
    status = "FINAL" if TODAY >= end + pd.DateOffset(months=13) else "INTERIM"
    w = outcomes[(outcomes["event_date"] > start) & (outcomes["event_date"] <= end)]
    first = w.sort_values("event_date").groupby("county_fips").first()
    log["outcome"] = log["county_fips"].isin(first.index)
    y = log["outcome"]
    groups = {
        "model top 100": log["model_top100"], "model top 300": log["model_top300"],
        "on watch list": log["on_watch_list"], "any live signal": log["any_signal"],
        "incentive signal": log["incentive_signal"],
        "neither top 300 nor any signal": ~log["model_top300"] & ~log["any_signal"],
        "all counties": pd.Series(True, index=log.index),
    }
    for g, m in groups.items():
        rows.append({"log": name, "status": status, "group": g, "counties": int(m.sum()),
                     "new_site": int((m & y).sum()), "hit_rate_pct": round(100 * (m & y).sum() / max(m.sum(), 1), 1),
                     "share_of_all_new_sites_pct": round(100 * (m & y).sum() / max(y.sum(), 1), 1)})
    rank_score = -log["model_rank"]
    rows.append({"log": name, "status": status, "group": "AUC model rank", "counties": len(log),
                 "new_site": int(y.sum()), "hit_rate_pct": round(auc(rank_score, y), 3) if y.any() else np.nan,
                 "share_of_all_new_sites_pct": np.nan})
    rows.append({"log": name, "status": status, "group": "AUC signal first, then model", "counties": len(log),
                 "new_site": int(y.sum()),
                 "hit_rate_pct": round(auc(rank_score + 1e6 * log["any_signal"], y), 3) if y.any() else np.nan,
                 "share_of_all_new_sites_pct": np.nan})
    h = log[y].merge(first[["event_date", "source", "site"]], left_on="county_fips", right_index=True)
    h["log"] = name
    hits_all.append(h[["log", "county_fips", "county_name", "state", "model_rank", "signals", "on_watch_list",
                       "event_date", "site", "source"]])

res = pd.DataFrame(rows)
hits = pd.concat(hits_all) if hits_all else pd.DataFrame()
res.to_csv(pdir / f"score_{TODAY:%Y-%m-%d}.csv", index=False)
hits.to_csv(pdir / f"score_{TODAY:%Y-%m-%d}_new_sites.csv", index=False)

pd.set_option("display.width", 200)
print(f"Prospective scoring, run {TODAY:%Y-%m-%d}. Outcomes on file: {len(outcomes):,} "
      f"(state records {len(o_state)}, EPA {len(o_epa)}, monthly search log {len(o_man)})")
for name, g in res.groupby("log"):
    print(f"\n{name} — {g['status'].iloc[0]} (AUC rows show AUC in the hit_rate column)")
    print(g.drop(columns=["log", "status"]).rename(columns={"hit_rate_pct": "hit_rate_%_or_AUC"}).to_string(index=False))
if len(hits):
    print("\nNew sites so far:")
    print(hits.sort_values(["log", "model_rank"]).to_string(index=False))
print(f"\nSaved data/prospective/score_{TODAY:%Y-%m-%d}.csv and _new_sites.csv")
