# Paired county-level bootstrap of the AUC change (Step 172). Resamples whole counties (all their years together).
import runpy, sys, numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
ns = runpy.run_path(str(__import__("pathlib").Path(__file__).with_name("32_six_state_retrain.py")), run_name="boot")
fit, prep, t4, state_rows, VERSIONS = ns["fit"], ns["prep"], ns["t4"], ns["state_rows"], ns["VERSIONS"]
rng = np.random.default_rng(172)
def boot(test, pa, pb, mask=None, n=1000):
    d = test.assign(pa=pa, pb=pb)
    if mask is not None: d = d[mask]
    groups = {f: g for f, g in d.groupby("county_fips")}; keys = np.array(list(groups))
    deltas = []
    for _ in range(n):
        s = pd.concat([groups[k] for k in rng.choice(keys, len(keys))])
        if s["target"].nunique() < 2: continue
        deltas.append(roc_auc_score(s["target"], s["pb"]) - roc_auc_score(s["target"], s["pa"]))
    q = np.percentile(deltas, [2.5, 50, 97.5]); return f"{q[1]:+.3f} [{q[0]:+.3f}, {q[2]:+.3f}]"
out = []
for v, inc in VERSIONS.items():
    rows = state_rows(inc, ["IN", "OH"], ["IN", "OH"]); IN, OH = rows[rows.state == "IN"], rows[rows.state == "OH"]
    tx = t4[t4.state == "TX"]; base3 = t4[t4.state != "TX"]
    pa = fit(base3).predict_proba(prep(tx))[:, 1]; pb = fit(pd.concat([base3, IN, OH])).predict_proba(prep(tx))[:, 1]
    out.append((v, "Texas, all counties", boot(tx, pa, pb)))
    out.append((v, "Texas, rural counties", boot(tx, pa, pb, (tx.pop_density_sqmi < 150).to_numpy())))
    m4 = fit(t4)
    pa = m4.predict_proba(prep(IN))[:, 1]; pb = fit(pd.concat([t4, OH])).predict_proba(prep(IN))[:, 1]
    out.append((v, "Indiana, all counties", boot(IN, pa, pb)))
for r in out: print(*r, sep=" | ")
