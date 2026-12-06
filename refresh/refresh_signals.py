"""SiteSignal monthly signal refresh (Step 157).

Run from anywhere:   python3 refresh/refresh_signals.py [YYYY-MM-DD]
Needs only pandas, numpy and openpyxl (runs on the Mac or in the cloud).

What it does (the frozen forecast is NOT touched):
  0. Merges new monthly records in data/raw/monthly/<run date>/*.csv into
     data/processed/live_events_monthly.csv (de-duplicated).
  1. Reruns the Texas incentive-deal analysis, the Indiana contract analysis and the
     national watch list with the run date as "as of".
  2. Compares with the previous run and writes reports/refresh_<date>.md
     (new counties, new signals, counties that dropped off).
  3. Writes refresh/out/live_signals.json and refresh/out/watchlist.json for the dashboard.
"""
import json, os, shutil, sys, tempfile
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RUN = pd.Timestamp(sys.argv[1]) if len(sys.argv) > 1 else pd.Timestamp.today().normalize()
os.environ["SITESIGNAL_AS_OF"] = RUN.strftime("%Y-%m-%d")
proc = ROOT / "data/processed"
hist = ROOT / "data/refresh_history"
(ROOT / "reports").mkdir(exist_ok=True)
(ROOT / "refresh/out").mkdir(parents=True, exist_ok=True)

# scripts use Path.home() / "data-center-predictor"; point HOME at a folder that links to ROOT
tmp_home = Path(tempfile.mkdtemp())
(tmp_home / "data-center-predictor").symlink_to(ROOT)
os.environ["HOME"] = str(tmp_home)

# ---- 0. monthly records -----------------------------------------------------------------
COLS = ["state", "county_name", "county_fips", "company", "event_date", "event_type", "source", "url"]
mdir = ROOT / "data/raw/monthly" / RUN.strftime("%Y-%m-%d")
mfile = proc / "live_events_monthly.csv"
old = pd.read_csv(mfile, dtype={"county_fips": str}) if mfile.exists() else pd.DataFrame(columns=COLS)
new = [pd.read_csv(f, dtype={"county_fips": str}) for f in sorted(mdir.glob("*.csv"))] if mdir.exists() else []
added = 0
if new:
    new = pd.concat(new, ignore_index=True).reindex(columns=COLS)
    new["county_fips"] = new["county_fips"].str.zfill(5)
    allm = pd.concat([old, new], ignore_index=True).drop_duplicates(["county_fips", "company", "event_date"])
    added = len(allm) - len(old)
    allm.to_csv(mfile, index=False)
print(f"Monthly records: {added} new (folder {mdir.relative_to(ROOT)} {'found' if mdir.exists() else 'not found'})")

# ---- keep the previous outputs for comparison -------------------------------------------
prev_sig = proc / "live_signals_all_counties.csv"
prev = pd.read_csv(prev_sig, dtype={"county_fips": str}) if prev_sig.exists() else None
if prev is not None:
    d = hist / pd.Timestamp(prev_sig.stat().st_mtime, unit="s").strftime("%Y-%m-%d")
    d.mkdir(parents=True, exist_ok=True)
    for f in ["live_signals_all_counties.csv", "early_warning_watchlist_national.csv"]:
        if (proc / f).exists():
            shutil.copy2(proc / f, d / f)

# ---- 1. rerun the signal steps -------------------------------------------------------------
ns = {"display": lambda *a, **k: None, "__name__": "__refresh__"}
for script in ["tx_local_agreements.py", "state_incentive_contracts.py", "watch_list.py"]:
    print(f"\n=== {script} ===")
    exec(compile((ROOT / "refresh" / script).read_text(), script, "exec"), dict(ns))

# ---- 2. what changed ------------------------------------------------------------------------
cur = pd.read_csv(prev_sig, dtype={"county_fips": str})
watch = pd.read_csv(proc / "early_warning_watchlist_national.csv", dtype={"county_fips": str})
lines = [f"# SiteSignal monthly refresh — {RUN:%Y-%m-%d}", "",
         f"- Counties with a live signal: **{len(cur)}** (watch list: {len(watch)}, of which "
         f"{int((watch['rank'] > 100).sum())} rank below 100)",
         f"- New monthly records merged: {added}", ""]
if prev is not None:
    p = prev.set_index("county_fips")
    c = cur.set_index("county_fips")
    appeared = c.loc[c.index.difference(p.index)].sort_values("rank")
    dropped = p.loc[p.index.difference(c.index)].sort_values("rank")
    both = c.index.intersection(p.index)
    gained = [(f, set(c.at[f, "signals"].split(", ")) - set(p.at[f, "signals"].split(", "))) for f in both]
    gained = [(f, g) for f, g in gained if g]
    lines += ["## New counties with a live signal", ""]
    lines += [f"- **{r.county_name}, {r.state}** (U.S. rank {r.rank}): {r.signals} — {str(r.evidence)[:300]}"
              for r in appeared.itertuples()] or ["- none"]
    lines += ["", "## Counties that gained a signal", ""]
    lines += [f"- {c.at[f, 'county_name']}, {c.at[f, 'state']} (rank {c.at[f, 'rank']}): +{', '.join(sorted(g))}"
              for f, g in gained] or ["- none"]
    lines += ["", "## Counties whose signals expired", ""]
    lines += [f"- {r.county_name}, {r.state} (rank {r.rank}): {r.signals}" for r in dropped.itertuples()] or ["- none"]
else:
    lines += ["(First run: nothing to compare with.)"]
rep = ROOT / "reports" / f"refresh_{RUN:%Y-%m-%d}.md"
rep.write_text("\n".join(lines) + "\n")
print("\n" + "\n".join(lines[:6]))
print(f"\nReport: {rep.relative_to(ROOT)}")

# ---- 3. dashboard files ------------------------------------------------------------------------
def dump(df, name, label):
    rows = df.replace({np.nan: None}).to_dict("records")
    meta = [{"label": "Run", "value": f"monthly refresh {RUN:%Y-%m-%d} (as of {RUN:%Y-%m-%d})"}, {"label": "Source", "value": label}]
    (ROOT / "refresh/out" / name).write_text(json.dumps({"rows": rows, "meta": meta}))
dump(cur, "live_signals.json", "live_signals_all_counties.csv")
dump(watch[["county_fips", "county_name", "state", "rank", "chance_pct", "signal_count", "signals", "evidence",
            "prior_permitted_sites", "history_source"]], "watchlist.json", "early_warning_watchlist_national.csv")
print("Dashboard files: refresh/out/live_signals.json, refresh/out/watchlist.json")
shutil.rmtree(tmp_home, ignore_errors=True)
