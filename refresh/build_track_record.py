"""Build the dashboard's Track record files (Step 169).

Usage: python refresh/build_track_record.py [score date YYYY-MM-DD]
Reads the newest data/prospective/score_*.csv (or the one for the given date), MANIFEST.json,
outcomes_log.csv and data/raw/incentive_outcome_verification_step166.csv.
Writes data/dashboard/track_tests.json, track_prospective.json, track_outcomes.json, track_incentive_check.json.
Each file is {rows, meta}; meta carries this script's own text so the dashboard shows how the rows were made.
"""
import csv, json, sys
import pandas as pd
from pathlib import Path

root = Path(__file__).resolve().parent.parent
out = root / "data/dashboard"
out.mkdir(parents=True, exist_ok=True)
code = Path(__file__).read_text()

def read_csv(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))

def write(name, rows, inputs):
    meta = [{"label": "build_track_record.py", "value": code, "type": "code", "lang": "python"},
            {"label": "Input", "value": ", ".join(inputs)}]
    (out / name).write_text(json.dumps({"rows": rows, "meta": meta}, indent=1))
    print(name, len(rows), "rows")

# 1. Tests on data the model never trained on. Figures are from the step write-ups named in each row
#    (notebook outputs), after the Step 160 audit where it changed them.
tests = [
    {"order": 1, "test": "Time split", "held_out": "Train through 2014, test 2015-2022 (VA, GA, OR, TX)", "auc": 0.877, "population_only_auc": None, "step": "Steps 136-140"},
    {"order": 2, "test": "New state: Texas", "held_out": "Train on VA, GA, OR; test every Texas county", "auc": 0.831, "population_only_auc": None, "step": "Step 160 audit"},
    {"order": 3, "test": "National", "held_out": "Four-state model scored on EPA-record states, 2015-2022 (labels approximate)", "auc": 0.910, "population_only_auc": None, "step": "Step 160 audit"},
    {"order": 4, "test": "Ohio, all projects", "held_out": "Tax Credit Authority approvals, 2013-2024", "auc": 0.837, "population_only_auc": 0.805, "step": "Step 159"},
    {"order": 5, "test": "Ohio, $200M+ projects", "held_out": "Tax Credit Authority approvals, 2013-2024", "auc": 0.892, "population_only_auc": 0.839, "step": "Step 159"},
    {"order": 6, "test": "Indiana, all projects", "held_out": "IEDC tax-exemption contracts, 2018-2024", "auc": 0.690, "population_only_auc": 0.702, "step": "Step 153"},
    {"order": 7, "test": "Indiana, $100M+ projects", "held_out": "IEDC tax-exemption contracts, 2018-2024", "auc": 0.85, "population_only_auc": None, "step": "Step 160 audit"},
]
write("track_tests.json", tests, ["step write-ups: Texas_Labels_Four_State_Findings, Data_Audit_Steps159b-160, Ohio_Incentives_Test_Step159, Indiana_Test_Step153"])

# 2. Prospective test: newest score file plus the log's window from MANIFEST.json.
pdir = root / "data/prospective"
scores = sorted(pdir.glob("score_????-??-??.csv"))
if len(sys.argv) > 1:
    scores = [pdir / f"score_{sys.argv[1]}.csv"]
score_file = scores[-1]
scored_on = score_file.stem.replace("score_", "")
manifest = json.loads((pdir / "MANIFEST.json").read_text())["logs"]
rows = []
for r in read_csv(score_file):
    if r["group"].startswith("AUC"):
        continue  # no AUC until new sites exist
    m = manifest[r["log"]]
    # Same rule as score_prospective.py: FINAL once today >= window_end + 13 months.
    final_from = (pd.Timestamp(m["window_end"]) + pd.DateOffset(months=13)).date()
    rows.append({"log": r["log"], "as_of": m["as_of"], "window_end": m["window_end"], "final_from": final_from.isoformat(),
                 "scored_on": scored_on, "status": r["status"], "group": r["group"],
                 "counties": int(r["counties"]), "new_site": int(r["new_site"]),
                 "hit_rate_pct": float(r["hit_rate_pct"]) if r["hit_rate_pct"] else None,
                 "share_of_all_new_sites_pct": float(r["share_of_all_new_sites_pct"]) if r["share_of_all_new_sites_pct"] else None})
write("track_prospective.json", rows, [score_file.name, "MANIFEST.json"])

# 3. Construction starts found by the fixed monthly searches; counted only if they start inside an open window.
first_as_of = min(m["as_of"] for m in manifest.values())
outs = []
for r in read_csv(pdir / "outcomes_log.csv"):
    counted = r["new_site"] == "yes" and r["is_crypto"] == "no" and r["construction_start"] > first_as_of
    outs.append({"county_fips": r["county_fips"], "county": r["county"], "state": r["state"], "site": r["site_name"],
                 "company": r["company"], "construction_start": r["construction_start"], "recorded_on": r["recorded_on"],
                 "counts": "yes" if counted else "no, started before " + first_as_of if r["new_site"] == "yes" else "no, expansion",
                 "source_url": r["source_url"]})
write("track_outcomes.json", outs, ["outcomes_log.csv"])

# 4. Step 166 hand check of incentive records that EPA had no record for.
labels = {"new_site_started_in_window": "New site started in window", "no_new_site": "No new site",
          "crypto_excluded": "Crypto, excluded", "not_verified": "Could not be verified"}
inc = []
for r in read_csv(root / "data/raw/incentive_outcome_verification_step166.csv"):
    inc.append({"key": r["prediction_date"] + " " + r["state"] + " " + r["county"], "prediction_date": r["prediction_date"],
                "state": r["state"], "county": r["county"], "model_rank_in_state": int(r["model_rank_in_state"]) if r["model_rank_in_state"] else None,
                "signal_record": r["signal_record"], "verdict": labels[r["verdict"]], "construction_start": r["construction_start"],
                "note": r["note"], "source": r["source"]})
write("track_incentive_check.json", inc, ["incentive_outcome_verification_step166.csv"])
