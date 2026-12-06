# SITESIGNAL | Step 167 — Freeze a prospective prediction log
#
# Writes one row per county with what we predicted on AS_OF: the model's national rank and
# chance, every live signal, and watch-list membership. The file is never edited after this:
# score_prospective.py checks its SHA-256 against data/prospective/MANIFEST.json.
#
# Run after the monthly refresh has rebuilt the signals:
#     python refresh/freeze_prediction_log.py 2026-11-30
# (AS_OF = the data cut-off of that refresh, a month end.)

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

project_root = Path(__file__).resolve().parent.parent   # Step 173: was Path.home() / "data-center-predictor", which a fresh scheduled-run shell lacks
processed = project_root / "data/processed"
out_dir = project_root / "data/prospective"
out_dir.mkdir(parents=True, exist_ok=True)

AS_OF = pd.Timestamp(sys.argv[1] if len(sys.argv) > 1 else "2026-11-30")
WINDOW_END = AS_OF + pd.DateOffset(months=24)
log_path = out_dir / f"prediction_log_{AS_OF:%Y-%m-%d}.csv"
manifest_path = out_dir / "MANIFEST.json"
if log_path.exists():
    sys.exit(f"{log_path.name} already exists. Logs are never overwritten; pick a new as-of date.")


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


inputs = {
    "forecast": processed / "forecast_2026_12_national.csv",
    "live_signals": processed / "live_signals_all_counties.csv",
    "watch_list": processed / "early_warning_watchlist_national.csv",
}
fc = pd.read_csv(inputs["forecast"], dtype={"county_fips": str})
sig = pd.read_csv(inputs["live_signals"], dtype={"county_fips": str})
wl = pd.read_csv(inputs["watch_list"], dtype={"county_fips": str})

log = fc[["county_fips", "county_name", "state", "rank", "chance_24mo",
          "prior_permitted_sites", "new_sites_last_24mo"]].rename(
    columns={"rank": "model_rank", "chance_24mo": "model_chance_24mo"})
log = log.merge(sig[["county_fips", "signals", "signal_count", "evidence"]], on="county_fips", how="left")
log["signals"] = log["signals"].fillna("")
log["signal_count"] = log["signal_count"].fillna(0).astype(int)
log["evidence"] = log["evidence"].fillna("")
log["any_signal"] = log["signal_count"] > 0
# 'local_incentive' covers Texas local deals and the state incentive records (IN, IL, OH, WI, LA)
log["incentive_signal"] = log["signals"].str.contains("local_incentive")
log["on_watch_list"] = log["county_fips"].isin(wl["county_fips"])
log["model_top100"] = log["model_rank"] <= 100
log["model_top300"] = log["model_rank"] <= 300
log.insert(0, "window_end", WINDOW_END.strftime("%Y-%m-%d"))
log.insert(0, "as_of", AS_OF.strftime("%Y-%m-%d"))
assert log["county_fips"].is_unique and len(log) == len(fc)
log.sort_values("model_rank").to_csv(log_path, index=False)

manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"logs": {}}
manifest["logs"][log_path.name] = {
    "as_of": AS_OF.strftime("%Y-%m-%d"),
    "window_end": WINDOW_END.strftime("%Y-%m-%d"),
    "frozen_on": date.today().isoformat(),
    "sha256": sha256(log_path),
    "inputs_sha256": {k: sha256(v) for k, v in inputs.items()},
    "counties": len(log),
}
manifest_path.write_text(json.dumps(manifest, indent=1))

print(f"Froze {log_path.name}: {len(log):,} counties, window {AS_OF:%Y-%m-%d} to {WINDOW_END:%Y-%m-%d}")
print(f"  model top 100: {int(log['model_top100'].sum())} | any signal: {int(log['any_signal'].sum())} | "
      f"incentive signal: {int(log['incentive_signal'].sum())} | watch list: {int(log['on_watch_list'].sum())}")
print(f"  sha256 {manifest['logs'][log_path.name]['sha256'][:16]}… recorded in MANIFEST.json")
