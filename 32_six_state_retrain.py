# SITESIGNAL | Step 172 — Does training on Indiana and Ohio labels help the model?
#
# The model (Model A + HV, logistic regression, C=0.3) is trained on VA/GA/OR/TX permit labels.
# Its blind spot is rural megacampuses. Indiana (IEDC contracts) and Ohio (TCA approvals plus
# sites under the statewide Amazon/Meta/Google deals) have dated, county-located project records,
# including several rural megacampuses. This step adds them as training labels and asks whether the
# model ranks HELD-OUT states better. A state is never scored by a model that trained on it.
#
# Label caveat (decided before running): IN/OH labels are incentive approvals, not construction
# starts, and the file does not mark new sites vs expansions. Two label versions are tested:
#   all   = every dated IN/OH approval (the labels the Step 153 and 159 tests used)
#   clean = without records that sourced checks show are not new data center sites:
#           Ohio River Partners (crypto, Step 166), DX Hammond Opco (construction began Aug 2018,
#           before its 2019 record, Step 166), AEP / Progressive Insurance / Kroger (enterprise sites
#           that could not be verified, Step 166), and projects under $50M (Digital Egg x2,
#           Terra Industry; Step 153 found small projects behave differently).
# Decision rule (fixed in advance): switch models only if the six-state model improves the
# held-out tests for BOTH label versions, and then only after every IN/OH record is verified.
#
# Same features and code as Notebooks 26/29 (Steps 153/159), run 2026-12-06.

import sys
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.neighbors import BallTree
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

project_root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "data-center-predictor"
processed = project_root / "data/processed"
EARTH_KM = 6371.0088
FOUR = {"VA", "GA", "OR", "TX"}
CRYPTO = r"CORE SCIENTIFIC|CRYPTO|BITCOIN|JOULE CAPITAL|MINING|RIOT|MARATHON|CLEANSPARK|BITDEER|COMPUTE NORTH|HUT 8|TERAWULF"
_conv = pd.read_csv(project_root / "data/raw/crypto_ai_conversions.csv", comment="#", dtype=str)
def crypto_mask(df, name_col="facility_name", date_col="epa_first_record"):
    n = df[name_col].fillna("").str.upper()
    d = pd.to_datetime(df[date_col], errors="coerce")
    m = n.str.contains(CRYPTO)
    for _, c in _conv.iterrows():
        m &= ~(n.str.contains(c["pattern"]) & (d >= pd.Timestamp(c["ai_from"])))
    return m

master = pd.read_csv(processed / "master_county_transmission.csv", dtype={"county_fips": str})
train4 = pd.read_csv(processed / "training_table_4state.csv", dtype={"county_fips": str})
train4 = train4[train4["window_fully_observed"]].copy()
train4 = train4.merge(master[["county_fips", "hv_substations_within_50km"]], on="county_fips", how="left", suffixes=("", "_m")) \
    if "hv_substations_within_50km" not in train4 else train4
ev4 = pd.read_csv(processed / "datacenter_events_4state.csv", dtype={"county_fips": str}, parse_dates=["event_date"])
ev4["is_crypto"] = ev4["is_crypto"].astype(str).str.lower().eq("true")
epa = pd.read_csv(processed / "epa_datacenter_air_inventory.csv", dtype={"county_fips": str})
pop_panel = pd.read_csv(processed / "county_year_population_neighbors.csv", dtype={"county_fips": str})
pop_cols = ["log_population", "population", "pop_density_sqmi", "pop_growth_5yr_pct", "population_within_100km"]

# ---- national site list (as Notebooks 26/29) ----
sites4 = ev4[ev4["event_type"].isin(["new_site_permit", "existing_before_records"]) & ~ev4["is_crypto"]]
sites4 = sites4[["county_fips", "event_date"]].assign(source="state records")
e = epa[~epa["state"].isin(FOUR) & epa["county_fips"].notna()].copy()
e = e[~crypto_mask(e)]
first = pd.to_datetime(e["epa_first_record"], errors="coerce")
undated = first.isna() | e["migrated_pre_2015"].astype(str).str.lower().eq("true")
e["event_date"] = pd.to_datetime(np.where(undated, pd.Timestamp("2000-01-01"), first - pd.DateOffset(months=13)))
sites_epa = e[["county_fips", "event_date"]].assign(source="EPA (approximate)")
SITES_BASE = pd.concat([sites4, sites_epa], ignore_index=True)

rad = np.radians(master[["latitude", "longitude"]].to_numpy())
tree = BallTree(rad, metric="haversine")
within = {r: tree.query_radius(rad, r=r / EARTH_KM) for r in (50, 100)}
row_of = pd.Series(range(len(master)), index=master["county_fips"])

def site_features(sites, date):
    s = sites[sites["event_date"] <= date]
    counts = np.bincount(s["county_fips"].map(row_of).dropna().astype(int), minlength=len(master))
    f = pd.DataFrame({"county_fips": master["county_fips"], "prior_permitted_sites": counts})
    for r in (50, 100):
        f[f"neighbor_sites_within_{r}km"] = np.array([counts[i].sum() for i in within[r]]) - counts
    return f

FEATURES = ["log_population", "population_within_100km", "pop_density_sqmi", "pop_growth_5yr_pct",
            "prior_permitted_sites", "neighbor_sites_within_50km", "neighbor_sites_within_100km",
            "hv_substations_within_50km"]
LOGGED = ["population_within_100km", "pop_density_sqmi", "prior_permitted_sites",
          "neighbor_sites_within_50km", "neighbor_sites_within_100km", "hv_substations_within_50km"]
def prep(df):
    X = df[FEATURES].copy()
    X[LOGGED] = np.log1p(X[LOGGED].clip(lower=0))
    return X
def fit(df):
    m = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=3000))
    return m.fit(prep(df), df["target"])

# ---- IN/OH incentive records ----
inc_all = pd.read_csv(processed / "state_dc_incentive_contracts.csv", dtype={"county_fips": str}, parse_dates=["contract_date"])
inc_all = inc_all[inc_all["state"].isin(["IN", "OH"]) & inc_all["contract_date"].notna()].copy()
NOT_NEW = r"Ohio River Partners|DX Hammond|^AEP$|Progressive Insurance|^Kroger$|Digital Egg|Terra Industry"
dropped = inc_all[inc_all["recipient"].str.contains(NOT_NEW, regex=True)]
VERSIONS = {"all": inc_all, "clean": inc_all[~inc_all.index.isin(dropped.index)]}
YEARS = {"IN": range(2018, 2025), "OH": range(2013, 2025)}

def state_rows(inc, states, swap):
    """County-year rows for `states`; IN/OH history in `swap` uses pre-2015 EPA sites + approvals."""
    swap_fips = set(master.loc[master["state"].isin(swap), "county_fips"])
    keep_epa = sites_epa[sites_epa["county_fips"].isin(swap_fips) & (sites_epa["event_date"] == pd.Timestamp("2000-01-01"))]
    appr = inc[inc["state"].isin(swap)][["county_fips", "contract_date"]].rename(columns={"contract_date": "event_date"}).assign(source="approval")
    sites = pd.concat([SITES_BASE[~SITES_BASE["county_fips"].isin(swap_fips)], keep_epa, appr], ignore_index=True)
    rows = []
    for st in states:
        for Y in YEARS[st]:
            d = pd.Timestamp(f"{Y}-12-31")
            nxt = inc[(inc["state"] == st) & (inc["contract_date"] > d) & (inc["contract_date"] <= d + pd.DateOffset(months=24))]
            f = site_features(sites, d).merge(master[["county_fips", "county_name", "state", "hv_substations_within_50km"]], on="county_fips")
            f = f[f["state"] == st].copy()
            f["prediction_date"] = d.strftime("%Y-%m-%d")
            f["target"] = f["county_fips"].isin(nxt["county_fips"]).astype(int)
            rows.append(f)
    return pd.concat(rows).merge(pop_panel[["county_fips", "prediction_date"] + pop_cols], on=["county_fips", "prediction_date"])

t4 = train4.rename(columns={"target_new_datacenter_24mo": "target"})

def score(model, test):
    p = model.predict_proba(prep(test))[:, 1]
    y = test["target"].to_numpy()
    rural = (test["pop_density_sqmi"] < 150).to_numpy()
    nm = (test["prior_permitted_sites"] == 0).to_numpy()
    sub = lambda m: roc_auc_score(y[m], p[m]) if len(set(y[m])) == 2 else np.nan
    return {"AUC": roc_auc_score(y, p), "avg_precision": average_precision_score(y, p),
            "rural_AUC": sub(rural), "new_market_AUC": sub(nm),
            "positives": int(y.sum()), "rural_positives": int(y[rural].sum()), "county_years": len(y)}

results = []
# 0. Reproduce the published single-state tests (swap only the tested state, as Notebooks 26/29 did)
m4 = fit(t4)
for st in ["IN", "OH"]:
    test = state_rows(VERSIONS["all"], [st], [st])
    results.append({"experiment": f"reproduce {st} test", "held_out": st, "labels": "all", "train": "VA/GA/OR/TX", **score(m4, test)})

for v, inc in VERSIONS.items():
    rows = state_rows(inc, ["IN", "OH"], ["IN", "OH"])
    IN, OH = rows[rows["state"] == "IN"], rows[rows["state"] == "OH"]
    # 1. Indiana held out: add Ohio to training?
    results.append({"experiment": "Indiana held out", "held_out": "IN", "labels": v, "train": "VA/GA/OR/TX", **score(m4, IN)})
    results.append({"experiment": "Indiana held out", "held_out": "IN", "labels": v, "train": "VA/GA/OR/TX + OH", **score(fit(pd.concat([t4, OH])), IN)})
    # 2. Ohio held out: add Indiana?
    results.append({"experiment": "Ohio held out", "held_out": "OH", "labels": v, "train": "VA/GA/OR/TX", **score(m4, OH)})
    results.append({"experiment": "Ohio held out", "held_out": "OH", "labels": v, "train": "VA/GA/OR/TX + IN", **score(fit(pd.concat([t4, IN])), OH)})
    # 3. Texas held out (rural megacampuses there): add IN + OH to VA/GA/OR?
    tx = t4[t4["state"] == "TX"]; base3 = t4[t4["state"] != "TX"]
    results.append({"experiment": "Texas held out", "held_out": "TX", "labels": v, "train": "VA/GA/OR", **score(fit(base3), tx)})
    results.append({"experiment": "Texas held out", "held_out": "TX", "labels": v, "train": "VA/GA/OR + IN + OH", **score(fit(pd.concat([base3, IN, OH])), tx)})

res = pd.DataFrame(results)
for c in ["AUC", "avg_precision", "rural_AUC", "new_market_AUC"]:
    res[c] = res[c].round(3)
out = Path(sys.argv[2]) if len(sys.argv) > 2 else project_root / "data/processed/six_state_retrain_test.csv"
res.to_csv(out, index=False)
pd.set_option("display.width", 250)
print("SITESIGNAL | Step 172 — six-state retrain test")
print("Left out of the 'clean' labels:", "; ".join(dropped["recipient"] + " (" + dropped["state"] + " " + dropped["contract_date"].dt.strftime("%Y-%m-%d") + ")"))
print(res.to_string(index=False))
print("Saved", out)
