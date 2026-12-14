# SiteSignal — Methodology

Code & Caviar Research Lab · as of Dec 13, 2026

## Summary

SiteSignal ranks all 3,144 U.S. counties by their chance of a new data center starting construction in the next 24 months, using only public data. It has two parts: a model that finds the next site in established markets well, and a watch list of dated public records that catches rural megacampuses the model misses.

- **The model** is a logistic regression on a few county features: population (size, density, growth, and people within 100 km), past and nearby data center sites, and high-voltage substations within 50 km. On data it never trained on, it scores an AUC of 0.83 in Texas and 0.91 across the 38 states with EPA permit records.
- **Its blind spot** is rural and exurban megacampuses. Their share of new sites rose from about 1 in 10 (2013–16) to about 1 in 4 (2022–23), and county-level grid and land features did not fix it.
- **The watch list** covers that gap with dated public signals: state and local incentive records, construction records, and power plants proposed for data centers. Today it holds 114 counties, 99 of them outside the model's top 100.
- **The evidence for the watch list is suggestive, not proven.** In checked cases, 75% of state incentive records were followed by a new site within 24 months, and two of those sites ranked outside the model's state top 10. A fair head-to-head test needs complete outcomes, so predictions are now frozen and scored as their windows close (first final result: December 2029).

What it can't do: predict a parcel, a company or a date, or see private deals before any public record exists.

## The question

The target is: will at least one new data center site start construction in this county within 24 months of the prediction date? Each prediction uses only information that was public on that date.

- **County, not parcel.** Counties are the smallest unit with complete public data nationwide (Census FIPS codes, 2023 boundaries). A parcel-level answer would need land, zoning and utility data that isn't public everywhere.
- **24 months.** That's roughly the gap between the first public record of a project (an incentive deal, a permit, a rezoning) and visible construction.
- **New site, not expansion.** A new building on an existing campus is an expansion and doesn't count. Crypto-mining facilities are excluded unless they converted to AI or cloud use, counted from the conversion date.
- **Ranking first, probability second.** The percentages run low during the current boom, because the model learned from a slower past. Read the order of counties more than the numbers.

## Data sources

Every input is public and free. Features describe the county; labels and signals record dated events.

| Source | What it gives | Used for |
| --- | --- | --- |
| [Census 2023 Gazetteer](https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2023_Gazetteer/) and TIGER/Line counties | 3,144 counties, land area, reference points | Geography |
| Census county population estimates | Population by county and year | Feature (point-in-time) |
| [IM3 Data Center Atlas](https://github.com/IMMM-SFA/datacenter-atlas) | 1,848 existing facilities, located to counties | Current site counts where permit history is thin |
| [EIA-860](https://www.eia.gov/electricity/data/eia860/) (2013–2025) | Power plants, including proposed ones | Signals (data-center-linked plants, large gas plants) |
| HIFLD transmission lines and substations | High-voltage grid near each county | Feature (HV substations within 50 km) |
| VA DEQ, GA EPD, OR DEQ air permits | Dated backup-generator permits for data centers | Labels in four states |
| TX TDLR TABS, TX Comptroller | Building registrations; data center tax registrations; local incentive deals | Labels and signals in Texas |
| EPA ICIS-Air | 605 data center air facilities in 43 states | Labels and signals elsewhere (approximate dates) |
| State incentive records: IN IEDC, IL DCEO, OH Tax Credit Authority, WI WEDC, LA FastLane and LED, IA IEDA | Dated data center tax-exemption deals by county | Signals; incentive backtest |

State electricity prices from EIA (2025) feed the dashboard's energy cost simulator but are not in the model.

## Labels: where data centers actually started

There is no national list of data center construction starts, so the labels were rebuilt from state permit and registration records. Four states have complete, dated records; the rest rely on EPA's air-permit inventory.

| State | Source of the label | County-years | New-site county-years | Counties with a new site |
| --- | --- | ---: | ---: | ---: |
| Virginia | DEQ air permits for data center backup generators | 2,660 | 82 | 15 |
| Georgia | EPD air permits, SIC 7374–7379 | 3,180 | 32 | 9 |
| Oregon | DEQ air permits, by operator | 720 | 27 | 4 |
| Texas | TDLR TABS building registrations + Comptroller data center list | 2,032 | 93 | 34 |

- **Why permits.** Large data centers need permits for their diesel backup generators before they run. The first permit at a new site is a dated, sized record of a new campus.
- **Texas** has no generator-permit list, so labels come from building registrations ($10M+, new construction) and the Comptroller's tax-exemption list. A Comptroller record counts only when it is not the same company's site as an earlier registration, and only when its county can be found with a source. 17 records whose county could not be found are excluded and listed by name.
- **EPA's inventory** (605 facilities, 43 states) covers the other states. Its first-record dates lag the true permit by a median of 13 months, so dates are shifted back 13 months, and labels there are treated as approximate.
- **Code names.** Texas projects registered under code names (Project Ernst, Pasca, Llano and 55 others) were matched by fingerprint: size, developer and wording.

## Model and validation

A plain logistic regression beat every more complex option tried, and it ranks counties well in states it never saw. Each row of the training table is a county-year; features are computed only from data public before that year.

- **Features (Model A + grid):** population, density, growth, people within 100 km, prior permitted data center sites, new sites in the last 24 months, sites in neighboring counties within 100 km, and high-voltage substations within 50 km.
- **Trained on** the four states with complete labels (VA, GA, OR, TX), with no class weights.
- **Tried and dropped:** gradient-boosted trees overfit with so few positives. Detailed grid and generation features added little once city size and data center history were in. Proposed power plants did not improve 2015–2022 forecasts as inputs.

| Test | What is held out | AUC | Note |
| --- | --- | ---: | --- |
| Time split | Train through 2014, test 2015–2022 (VA/GA/OR/TX) | 0.877 | 90 of 175 new sites in the top N |
| New state | Train VA/GA/OR, test Texas | 0.831 | 48 of 93 new sites in the top N |
| National | Four-state model, scored on EPA-record states 2015–2022 | 0.910 | New-market AUC 0.822; labels approximate |
| Ohio | Scored on Ohio incentive-record outcomes | 0.84 | |
| Indiana | Scored on Indiana incentive-record outcomes | 0.69 | 0.85 for $100M+ projects |

AUC is the chance that a county which got a new site ranks above one that didn't (0.5 is random). "New-market" counts only counties with no data center before. The model is weakest there, which leads to the next section.

## Where the model fails: rural megacampuses

The model misses large campuses built in rural counties near extra-high-voltage (345 kV+) lines, and that kind of site is growing fast. Examples it ranked low: Shackelford and Haskell in Texas; Boone, Morgan and Decatur in Indiana.

| Prediction years | New-site county-years | Share in rural counties near 345 kV+ lines | Rate there | Rate elsewhere |
| --- | ---: | ---: | ---: | ---: |
| 2013–16 | 28 | 10.7% | 0.40% | 3.05% |
| 2017–19 | 35 | 17.1% | 0.64% | 3.58% |
| 2020–21 | 54 | 18.5% | 1.62% | 8.03% |
| 2022–23 | 68 | 27.9% | 3.11% | 8.84% |

The rate in those rural counties rose about 8×, against about 3× elsewhere. Rural is defined as fewer than 150 people per square mile; "near" means 345 kV+ line within 50 km.

**Features tried to fix it (Step 154):** km of 345 kV+ line within 50 km, a 345 kV+ substation within 25 km, a rural × high-voltage term, an exurban term, county land area, and recency weighting. They were chosen on four-state data (train 2013–2019, test 2020–2023) and checked on Indiana, which was never used to choose.

- The best gain was +0.014 AUC on four states, within noise (±0.015), and it lost ground on Indiana.
- The rural × high-voltage coefficient came out **negative** in both early and recent years: the pattern is too new for the history to teach it.
- Hundreds of rural counties sit near 345 kV+ lines. Which one gets a campus turns on specific land, utility and incentive deals that county-level features can't see.

**Decision:** keep the current model, and cover this segment with dated public records of those deals: the watch list.

**More labels didn't fix it either (Step 172).** Indiana and Ohio incentive approvals were added as training labels (60 positive county-years, including rural megacampuses), and each state was scored only by a model that hadn't trained on it. Texas got worse: AUC fell from 0.848 to 0.814, and from 0.66 to 0.56 in rural counties; a county-level bootstrap puts both drops below zero. Indiana's small gain (+0.009) was within noise. The likely reason: 85% of the new positives are non-rural, mostly suburban Columbus, so the model leaned harder on population and turned its high-voltage substation weight negative. The model stays as it is (`32_six_state_retrain.py`, `data/processed/six_state_retrain_test.csv`).

## Signals and the watch list

The watch list flags counties where a dated public record says a data center project is under way or being prepared, whatever the model's rank. As of 2026-12-13, 141 counties have a live signal and 114 are on the list; 99 of those rank below 100 nationally.

| Signal | Source | Counts for |
| --- | --- | --- |
| Construction | State permits and TX registrations (new site or expansion); elsewhere, new EPA air-permit records | 12 months |
| Tax registration | Texas Comptroller data center lists | 12 months |
| Local incentive | Texas Ch. 380/381 agreements and Ch. 312 abatements; state incentive records in IN, IL, OH, WI, LA, IA | While the project is pending |
| Data-center-linked power | EIA-860 proposed plants by data center developers, 50 MW+ in the county | While proposed |
| Large gas plant | EIA-860 proposed independent-producer gas plants, 300 MW+ | While proposed |

**Rule:** a county is listed with two or more signals, or one signal plus a national rank below 100. Signals are not weighted: the list is for a person to review, not a probability.

**Why it stays separate from the model.** In a four-state backtest (Step 150, 2020–2023), adding the signals as model inputs did not help: AUC moved from 0.840 to 0.844 and average precision fell from 0.53 to 0.43. Among counties the model ranked below 25, a signal raised the new-site rate from 2.7% to 12.2%, but only 5 of 64 such sites had one. Most rural surprises still arrive with no earlier public record, which is why incentive records were added next.

## Testing the incentive signal

State incentive records are a strong signal, but a near-term one: they usually appear 0–4 months before construction starts, not two years ahead. They were tested in two passes on Illinois, Indiana, Ohio and Wisconsin, every county at Dec 31 of 2016–2023 (2,832 county-years).

**Pass 1: EPA outcomes (Step 165).** A county-year has the signal if a state data center incentive record is dated in the prior 24 months. The outcome is a new EPA data center record within the next 24 months.

| Group | New site within 24 months |
| --- | ---: |
| With an incentive signal | 27.5% (11 of 40) |
| Without | 0.8% (21 of 2,792) |
| Model's top picks, same number per state-year | 32.5% (13 of 40) |

All 11 signal hits were already in the model's state top 10 (Columbus-area Ohio and Chicago), and AUC was 0.941 with or without the signal.

**Pass 2: checking the misses by hand (Step 166).** EPA has no record of many real sites, so the 29 signal county-years with no EPA match were checked against company and state announcements, trade press, and the Cleanview and Baxtel trackers. Each verdict has a source.

- 7 were new sites started within the window; 6 had no new site; 2 were crypto and excluded; 14 could not be verified.
- Confirmed hit rate: 18 of 38, between 47% and 84% depending on the unverified cases, and 75% of those that could be checked.
- Two confirmed hits were outside the model's state top 10: **Erie County OH** (Aligned, rank 79, ground broken about 4 months after the incentive) and **Clark County IN** (Meta Jeffersonville, rank 12). No source ties the Clark record's holder, Blocke LLC, to Meta, so that link is unconfirmed.

**What this does not show.** Only counties with a signal were checked by hand, so comparing the model and the signal on these labels would favor the signal. A fair test needs the same outcome rule for every county, which is what the prospective test does.

## Prospective test

Predictions are now frozen each month and scored later against one outcome rule for every county, so the model and the watch list can be compared fairly. The first log is as of 2026-11-30; its window ends 2028-11-30 and its result becomes final on 2029-12-30.

1. **Freeze.** `refresh/freeze_prediction_log.py` writes one row per county (3,144): model rank and chance, each live signal and its evidence, and group flags. Its SHA-256 goes into `data/prospective/MANIFEST.json` with the hashes of its inputs. A log is never overwritten, and the scorer refuses a log whose hash has changed.
2. **Record outcomes.** A new data center site (not an expansion, not crypto) whose construction starts in the window. Sources: state new-site records in VA, GA, OR and TX; EPA first records minus 13 months elsewhere; and four fixed monthly web searches plus the Data Center Dynamics construction list, logged in `outcomes_log.csv` before anyone looks up the county's rank or signals.
3. **Score.** `refresh/score_prospective.py` reports, for each group, how many counties got a new site and what share of all new sites the group caught, plus AUC for the model alone and for "signal first, then model". Results are INTERIM until 13 months after the window closes, to allow for EPA's lag.

| Group in the first log | Counties |
| --- | ---: |
| Model top 100 | 100 |
| Any live signal | 137 |
| Watch list | 112 |
| Incentive signal | 35 |

**Status at 2026-12-06:** no new sites in the window yet. The December searches found two construction starts (Digi Power X in Shelby County AL and Fluidstack in Wythe County VA), but both began before 2026-11-30, so they don't count.

## Data rules and limitations

No record is dropped, merged or placed in a county without checking what it is; every such decision has a source, and every exclusion is listed by name in the file that makes it.

**Rules**

- **Crypto mining** is excluded from labels and signals (flagged by owner or occupant). A site that converts to AI or cloud use counts from the conversion date (`crypto_ai_conversions.csv`).
- **County fixes** need a source. Example: the Degas (Meta) Wisconsin certification was moved from Chippewa to Dodge County, with the source recorded in the file.
- **Bad records** go into a named exclusion file with the reason. Example: EPA's "1 AAA WINDSOR TEST SITE" (a test record dated 2028) had put Oliver County ND on the watch list; it is now excluded, and future-dated EPA records are dropped.
- **Unplaceable records** stay out. 17 Texas Comptroller records whose county couldn't be found are excluded by name, and retried when news or filings name a location.
- **Investment figures** use the first phase announced, not the full buildout (Hut 8 West Feliciana: $10B, not $96.72B), and are left blank when not published.

**Limitations**

- Outside VA, GA, OR and TX, labels come from EPA, whose coverage varies widely by state (against the atlas: TX 0.06, OH 0.27, IL 0.86, CO 1.41). Recent activity is undercounted there.
- Probabilities run low during the current boom because the model learned from a slower past; use the ranking.
- Rural megacampuses often appear in no public record before construction (59 of 64 low-ranked new sites in Step 150).
- Oregon's state permit records stop in Nov 2024 (DEQ changed portals, and the state paused data center permits until July 2027). Since Step 171, Oregon, Washington and Iowa get dated construction records by hand each month (Ecology approval orders, local filings, reported starts), but only as signals, not as model labels.
- Connecticut power plants don't match the 2023 Census planning regions, so CT power signals are missing.
- Texas TABS owner-name search is partial, so some Texas registrations under owner names are missed.

## Reproducing the work

Everything runs on Python 3.12 with pandas, numpy, scikit-learn, geopandas and openpyxl. Notebooks sit at the project root and run in order; the monthly refresh runs from `refresh/` without notebooks.

| Notebooks | What they do |
| --- | --- |
| 01–06 | County geography, data center atlas, electricity prices, power plants, spatial features |
| 07–10, 15, 19 | Labels: Virginia, EPA inventory, Georgia and Oregon, Texas, Texas code names |
| 11–14 | Transmission and population features; grid against population |
| 16–17 | Tree model and proposed-power test (both dropped) |
| 18, 21 | Four-state and national forecasts |
| 20, 22–25 | Watch list, signal backtest, Texas local deals, state incentive records |
| 26–27, 29 | Indiana and Ohio checks; megacampus features |
| 28, 30 | Frozen-snapshot scoring; audit fixes (reruns the main steps offline) |
| 31 | Incentive signal backtest |

**Monthly refresh** (`refresh/MONTHLY_REFRESH.md`): `refresh_signals.py` pulls new state and Texas records and rebuilds the watch list with `watch_list.py`, `tx_local_agreements.py` and `state_incentive_contracts.py`. Then `freeze_prediction_log.py <as-of date>` freezes the month's predictions and `score_prospective.py` scores every open log.

**Frozen outputs:** `data/snapshots/2026-12-03-v2/` (the version to score, with a SHA-256 manifest) and `data/prospective/` (prediction logs, manifest, outcomes log, scores). Outputs replaced by a fix are kept in `data/refresh_history/`.
