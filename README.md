# SiteSignal

**Which U.S. counties will see a new data center start construction in the next 24 months?**

SiteSignal ranks all 3,144 U.S. counties using only free public data. It has two parts:

- **A forecast model.** A logistic regression on a few county features: population (size, density, growth, people within 100 km), past and nearby data center sites, and high-voltage substations within 50 km. It ranks counties well in established markets.
- **A watch list.** Dated public records showing a project is under way or being prepared: state and local incentive deals, construction permits and registrations, and power plants proposed for data centers. It covers the model's blind spot, which is rural megacampuses.

Full write-up: **[docs/METHODOLOGY.md](docs/METHODOLOGY.md)**: the question, data, labels, model, where it fails, the watch list, the incentive tests and the prospective test.

![SiteSignal dashboard: headline forecast and the "Where next" table, which combines the model's ranking with live signals](docs/dashboard-where-next.png)

*The project dashboard (Dec 2026): headline forecast, and the "Where next" table combining the model's ranking with live public signals.*

## Results so far

| Test | Held out | AUC |
|---|---|---:|
| Time split | Train through 2014, test 2015–2022 (VA, GA, OR, TX) | 0.877 |
| New state | Train VA/GA/OR, test Texas | 0.831 |
| National | Four-state model scored on EPA-record states, 2015–2022 | 0.910 |
| Ohio | Incentive-record outcomes | 0.84 |
| Indiana | Incentive-record outcomes ($100M+ projects) | 0.85 |

- **Where it fails:** rural counties near 345 kV+ lines went from about 1 in 10 new sites (2013–16) to about 1 in 4 (2022–23). Grid and land features didn't fix this (Step 154).
- **Incentive records:** among the cases that could be checked, 75% of counties with a state data center incentive got a new site within 24 months, against 0.8% of counties without one. These records appear close to construction start, so they are a near-term signal (Steps 165–166).
- **Prospective test:** predictions are frozen monthly with a SHA-256 manifest and scored later, using the same outcome rule for every county. The first log is as of 2026-11-30 and becomes final on 2029-12-30 (Step 167).

AUC is the chance that a county which got a new site ranks above one that didn't (0.5 is random).

## Energy cost simulator

The project's private dashboard also has an energy cost simulator. It compares what a data center would pay for electricity in any two states: IT capacity, utilization,
PUE, price growth and planning horizon are inputs, and it shows annual and lifetime cost, the non-IT overhead and the
savings between the two states. Prices are EIA's 2025 average retail rates by state (industrial or commercial), built by
`src/build_state_prices_json.py`; the formulas are those in `src/energy_calculator.py`. It leaves out demand charges,
negotiated large-load contracts, taxes and capital costs.

![Energy cost simulator comparing Virginia and Texas: 100 MW IT load, PUE 1.3, 10 years; Texas costs $368.9M less](docs/energy-cost-simulator.png)

*Default comparison: a 100 MW data center (90% utilization, PUE 1.3, 3% yearly price growth) would pay $368.9M less for electricity over 10 years in Texas than in Virginia, at 2025 industrial rates.*

## What it can't do

It can't predict a parcel, a company or a date. It can't see private deals before any public record exists. Its probabilities run low during the current boom, so use the ranking.

## Data sources

All of these are public and free:

- **Geography and population:** Census 2023 Gazetteer, TIGER/Line counties, county population estimates.
- **Existing sites:** IM3 Data Center Atlas.
- **Power:** EIA-860 (2013–2025) and HIFLD transmission lines and substations.
- **Labels:** state air permits (VA DEQ, GA EPD, OR DEQ), Texas TDLR TABS and the Texas Comptroller, and EPA ICIS-Air for the other states.
- **Incentives:** Texas Ch. 380/381 agreements and Ch. 312 abatements, Indiana IEDC, Illinois DCEO, the Ohio Tax Credit Authority, Wisconsin WEDC, Louisiana FastLane and LED, and Iowa IEDA board approvals.
- **Washington, Oregon, Iowa (signals only):** WA Ecology data center approval orders, local filings and reported construction starts, added by hand each month (Step 171).
- **Electricity prices:** EIA Electric Power Annual, average retail price by state and sector (data for 2025).

The `data/` folder (about 1.5 GB) is not part of the code. Each notebook downloads or reads its own sources; files collected by hand from state portals are in `data/raw/`, and each file names its source in its header.

## Layout

```text
01–31_*.ipynb      Notebooks, run in order (see below)
refresh/           Monthly refresh, prediction-log freezer and scorer
data/raw/          Source files, including hand-collected state records
data/processed/    Training tables, forecasts, watch list
data/snapshots/    Frozen forecasts with SHA-256 manifests (2026-12-03-v2 is the one scored)
data/prospective/  Frozen prediction logs, MANIFEST.json, outcomes log, scores
reports/           Monthly refresh reports
src/               energy_calculator.py (for the planned energy-cost simulator)
```

| Notebooks | What they do |
|---|---|
| 01–06 | County geography, data center atlas, electricity prices, power plants, spatial features |
| 07–10, 15, 19 | Labels: Virginia, EPA inventory, Georgia and Oregon, Texas, Texas code names |
| 11–14 | Transmission and population features; grid against population |
| 16–17 | Tree model and proposed-power test (both dropped) |
| 18, 21 | Four-state and national forecasts |
| 20, 22–25 | Watch list, signal backtest, Texas local deals, state incentive records |
| 26–27, 29 | Indiana and Ohio checks; megacampus features |
| 28, 30 | Frozen-snapshot scoring; audit fixes (reruns the main steps offline) |
| 31 | Incentive signal backtest |
| 32 | Six-state retrain test (Step 172; not adopted) |

## Running it

Requires Python 3.12 with pandas, numpy, scikit-learn, geopandas, matplotlib, plotly, requests, lxml, openpyxl and jupyter.

```bash
cd data-center-predictor
python3.12 -m venv .venv && source .venv/bin/activate
pip install pandas numpy scikit-learn geopandas matplotlib plotly requests lxml openpyxl jupyter
jupyter lab
```

Monthly refresh (procedure in `refresh/MONTHLY_REFRESH.md`):

```bash
python refresh/refresh_signals.py 2026-12-31         # run date (default today): new records, rebuild watch list
python refresh/freeze_prediction_log.py 2026-12-31   # freeze the month's predictions (never overwrites)
python refresh/score_prospective.py                  # score every open log (INTERIM until final)
```

## Data rules

- Crypto mining is excluded. A site converted to AI or cloud use counts from its conversion date.
- No record is dropped, merged or placed in a county without a source for that decision.
- Every exclusion is listed by name in the file that makes it.
- Known gaps: Oregon isn't refreshed (the state paused permits until July 2027); Connecticut power plants don't map to the 2023 planning regions; EPA coverage varies a lot by state.

---
Code & Caviar Research Lab
