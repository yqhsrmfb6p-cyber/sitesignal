# SiteSignal — Monthly Signal Refresh Runbook (Step 157)

Purpose: once a month, collect **new** data center records from the public sources below, rebuild the
live signals and early-warning watch list, update the dashboard, and write a short change report.
The **frozen forecast** (`data/snapshots/2026-12-03/`) and the model are **not** changed.

Project folder on the Mac: `~/data-center-predictor/` (connected folder `data-center-predictor`;
in the Mac shell it is `$HOME/mnt/data-center-predictor`).
Dashboard artifact: slug `eabd6f5f-a117-495e-ba7c-caaac8361619`
(https://claude.ai/artifact/VzEEkmimnaVmBfejGP1R9i).

Rules: each source is **best effort** — if one fails (site down, layout changed, blocked), skip it,
note it in the report, and continue. Never delete files. Crypto-mining sites are excluded.

---

## 0. Set up
- `D` = the data cut-off: the **last day of the previous month** (YYYY-MM-DD), not today. A run on 2027-01-05 uses
  D = 2026-12-31. Steps 8 and 11 must use the same D, so a log frozen "as of D" holds only what was known on D
  (Step 173). Create `data/raw/monthly/D/`. Records dated after D still go in this folder; they count from next month.
- "Since last run" = after the newest `event_date` per source in
  `data/processed/live_events_monthly.csv` (if the file does not exist yet, use 2026-11-24).
- County FIPS lookup: `data/processed/master_county_transmission.csv` (columns `state`, `county_name`, `county_fips`).

Every monthly CSV written to `data/raw/monthly/D/` uses exactly these columns:
`state,county_name,county_fips,company,event_date,event_type,source,url`
(`event_type` = `new_site` or `expansion`; `event_date` = YYYY-MM-DD; `county_fips` = 5 digits).

## 1. Virginia — DEQ issued air permits for data centers
- Page: https://www.deq.virginia.gov/news-info/shortcuts/permits/air/issued-air-permits-for-data-centers
- Table columns: Air Site Name | Registration No/App No | Permit Issuance Date | Program Type | City/County | Regional Office.
- Compare with `data/raw/va_deq_datacenter_air_permits.csv` (same columns) by Registration No/App No.
  Append new rows to that file.
- For each new permit issued since last run: `event_type` = `new_site` if the registration base number
  (before the "-") has never appeared before, else `expansion`. "X Co." = X County; otherwise an independent city.
- Write `data/raw/monthly/D/va_deq.csv` (source `VA DEQ issued air permits`).

## 2. Georgia — EPD issued air permits (SIC 7374, 7375, 7376, 7379)
- Search Issued Air Permits on air.gaepd.org, by SIC code. Permit numbers look like `7374-097-0098-S-01-0`;
  the 2nd part is the Georgia county code (FIPS = `13` + that 3-digit code).
- Compare with `data/raw/state_permits/ga_epd_permits_sic737x.txt`
  (pipe-delimited: sic|facility_name|permit_no|issued|docs|permit_type). Append new permits there.
- New facility (new 3rd part of the permit number) = `new_site`; a new S-02-0 etc. = `expansion`;
  Title V renewals and amendments are ignored. Skip crypto (Core Scientific, bitcoin/mining names).
- Write `data/raw/monthly/D/ga_epd.csv` (source `GA EPD issued air permits`).

## 3. Texas — TDLR TABS building registrations
- https://www.tdlr.texas.gov/TABS/Search (built-in browser). The results table is a jQuery DataTable;
  call `jQuery.ajax({type:'POST', url:'/TABS/Search/SearchProjects', data: <DataTable().ajax.params() with filters>})`.
  Filters: `ProjectName` or `FacilityName` contains `data center` / `datacenter`; `length` max 100;
  `order: [{column: 9, dir: 'desc'}]` sorts by cost. The server is slow: run loops in the page and
  store results in a window variable, then read them back.
- Keep Type of Work = New Construction, estimated cost ≥ $10M, registered since last run, not
  hospitals/rehab/fire stations. Also look for code names: large ($40M+) new projects named
  "Project <Word>" with a data center developer or substation/"powered shell" wording (see
  `data/raw/state_permits/tx_tdlr_tabs_codename_additions.txt` for examples).
- Append to `data/raw/state_permits/tx_tdlr_tabs_datacenter_projects.txt` (keep its format) and write
  `data/raw/monthly/D/tx_tabs.csv` (source `TDLR TABS`, event_type `new_site`).

## 4. Texas — Comptroller registered data centers (tax exemption)
- https://comptroller.texas.gov/taxes/data-centers/data-center-lists.php
- Compare by data center name with `data/raw/state_permits/tx_comptroller_qualifying_data_centers.csv`
  (columns: list,data_center,effective_date,owner,occupant,county,county_confidence,county_basis).
  Append new entries; fill `county` by looking up the facility/owner address (set confidence low/medium/high
  and say how in county_basis). The watch list reads this file directly (no monthly CSV needed).

## 5. Texas — local incentive deals (Comptroller)
- Chapter 380/381 agreements: API `https://api.comptroller.texas.gov/open-data/v1/tables/ch380?start=N`
  (100 rows per page; fetch it from inside a comptroller.texas.gov page in the built-in browser).
  In the page, keep only rows whose `entity_nm` + `agmt_smry` mention a data center or a known
  data center company, whose `agmt_nr` is NOT already in `data/raw/tx_local_agreements/ch380_agreements.csv`.
  Append those rows (same columns) to that file.
- Chapter 312 abatements: CSV `https://assets.comptroller.texas.gov/open-data-files/ch312-abatement.csv`
  (fetch from the Ch. 312 page `https://comptroller.texas.gov/economy/development/search-tools/ch312/abatements-simple.php`);
  append new data center rows (by Record ID) to `data/raw/tx_local_agreements/ch312_abatements.csv`.
- The refresh script picks these up (signal "incentive deal").

## 6. Indiana — IEDC data center tax-exemption contracts
- https://transparencyportal.iedc.in.gov/searchtaxgrantloancontracts → Fund Type = DATA → Search.
  Open each new Project ID for Contract Date, status, expected/actual investment.
- Update `data/raw/state_incentives/in_iedc_data_center_contracts.csv` (keep the `#` header lines and columns).

## 6b. Illinois — DCEO data center certificates (yearly)
- The DCEO Data Center Investment Program annual report (published each spring at
  dceo.illinois.gov → About DCEO → Reports Required by Statute, "<year> Data Centers Annual Report") lists
  operator certificates with company, year, city and investment commitment. When a new report appears, append
  its new rows to `data/raw/state_incentives/il_dceo_data_center_certificates.csv` (year only → July 1;
  county from the city). Otherwise skip.

## 6c. Ohio — Tax Credit Authority data center exemptions
- New exemptions are paused (governor, May 2026); the June 1, 2026 Cologix approval was the last. Each month,
  check the governor's/Development's TCA press releases (development.ohio.gov news, "Governor DeWine Announces
  ... Projects") for any new "data center sales tax exemption"; if the pause ends and one appears, append it to
  `data/raw/state_incentives/oh_tca_data_center_exemptions.csv` (approval date, county, investment).
- Amazon, Meta and Google build under STATEWIDE agreements (no per-site approval). Each month, search news and
  local agendas for new Ohio campuses by these companies (local CRA/TIF/abatement approvals, rezonings, land
  purchases) and add each new campus to `data/raw/state_incentives/oh_statewide_agreement_sites.csv` with its
  earliest dated public record and a source URL.

## 7. EPA air permits (other states) — quarterly only (Jan, Apr, Jul, Oct)
- Needs the ICIS-Air bulk download; ask the user to run Notebooks 08 and 09 (download + rebuild
  `data/processed/epa_datacenter_air_inventory.csv`), then run `python3 refresh/fix_epa_counties.py` —
  EPA lists some facilities with county "Undetermined"; the script fills known ones and prints any new
  ones, which must be looked up (by address, with a source) and added to `data/raw/epa_county_fixes.csv`.
  Skip in other months.

## 8. Rebuild signals and report
```
cd $HOME/mnt/data-center-predictor && python3 refresh/refresh_signals.py D
```
(pandas + openpyxl only; runs in the Mac shell.) Outputs: `data/processed/live_signals_all_counties.csv`,
`early_warning_watchlist_national.csv`, `reports/refresh_D.md`, `refresh/out/live_signals.json`,
`refresh/out/watchlist.json`. Previous outputs are kept in `data/refresh_history/`.

## 9. Update the dashboard
- Stage `refresh/out/live_signals.json` and `refresh/out/watchlist.json` into the cloud session and
  `upload_asset` them to the artifact.
- `db_get` `datasets/live_signals` and `datasets/watchlist` (for their versions), then `db_write` `set`
  each with the new blob URL in `source.url` (keep title/description; `fixed: true`;
  `updated.at` = now, `updated.by` = "Monthly refresh D").

## 10. Report
- Append a section for D to the project doc `claude/Monthly_Refresh_Log.md` (sources that worked or
  failed, number of new records per source, and the "New counties" / "gained a signal" lists from
  `reports/refresh_D.md`).
- Tell the user in 3–5 lines: new counties with signals (especially ones ranked below 100), anything
  that failed, and anything that needs them (e.g. the quarterly EPA download).
- Every 3 months, also run Notebook 28 logic (`data/snapshots/2026-12-03`) to score the frozen forecast.

## Data rules (added Step 160, 2026-12-03)
- **No unchecked assumptions.** Never drop, merge or place a record on a guess. Look up what a record
  represents (address, filing, operator page) and write the source next to it. If it cannot be found,
  exclude it and list it by name in the step output and the log.
- Texas Comptroller: any new record with no county goes into `data/raw/state_permits/tx_comptroller_county_review.csv`
  (county, confidence, basis, source URL) or is reported as excluded. Merge decisions are written to
  `data/processed/tx_comptroller_site_decisions.csv` — skim it each month.
- Crypto: name-matched crypto sites stay excluded unless the site is in `data/raw/crypto_ai_conversions.csv`
  (documented AI/HPC conversion, with date and source). Check news for new conversions each month.
- Scoring: the forecast to score is `data/snapshots/2026-12-03-v2/` (re-frozen after the data fixes). The
  original `2026-12-03/` snapshot is kept unchanged for the record.

## State incentive checks added in Steps 162–164
- **Wisconsin:** WEDC awards database (https://wedc.my.salesforce-sites.com/AnnualReport), filter Program = "Data Center Sales and Use Tax Exemption". Add new awards to `data/raw/state_incentives/wi_wedc_data_center_certifications.csv`. Check each county against the site address; WEDC listed Degas LLC in the wrong county.
- **Louisiana:** there is no list. Search LED news (https://www.opportunitylouisiana.gov/news) for "data center", and add one row per campus to `la_led_data_center_exemption_announcements.csv` when a release names the data center sales tax exemption. Place each campus in its parish with a source. FastLane (`la_fastlane_data_center_notifications.csv`) ended July 2025 and needs no refresh.
- Then rerun `refresh/state_incentive_contracts.py` and `refresh/watch_list.py`.

## 11. Prospective test (added Step 167, 2026-12-03)
Every refresh adds a frozen prediction log and records outcomes the same way for every county, so the model, the signals and the watch list can be scored fairly as their 24-month windows close. Results so far are in `data/prospective/score_<date>.csv`.

**a. Record outcomes from the fixed searches.** Run these four searches every month (web search, standard mode), with the month and year filled in:
1. `data center groundbreaking <Month YYYY>`
2. `data center "breaks ground" <Month YYYY>`
3. `data center campus construction begins <Month YYYY>`
4. `data center construction underway county <Month YYYY>`

Also read the Data Center Dynamics "Data Center Construction" news list for the month.
- **Record every U.S. new data center construction start found** in `data/prospective/outcomes_log.csv`, one row per site, with the county and a source URL.
- **Record before looking up the county's rank or signals.** Never search for a specific county or a watch-list name to find outcomes; that would bias the test.
- **Expansions:** `new_site=no`. **Crypto mining:** `is_crypto=yes`. Neither is scored.
- **Where the other outcomes come from:** EPA records and the state permit records from sections 1–7 are picked up automatically.

**b. Freeze this month's predictions** after section 8 has rebuilt the signals. Use the refresh's data cut-off (a month end) as the date:

    python refresh/freeze_prediction_log.py <YYYY-MM-DD>

The script never overwrites a log and records its SHA-256 in `data/prospective/MANIFEST.json`.

**c. Score:**

    python refresh/score_prospective.py

- **INTERIM** until 13 months after a log's window ends, to give EPA time to catch up. **FINAL** after that.
- The first log (`prediction_log_2026-11-30.csv`) is FINAL from 2029-12-30.
- **Report in the refresh log:** for each open log, the new sites so far and the share caught by the model's top 100, the watch list, and the incentive signal.

**Data rule (Step 167):** EPA records that aren't real sites go in `data/raw/epa_record_exclusions.csv`, with the reason. Any EPA record dated after the data cut-off is ignored.

**d. Dashboard Track record panel (added Step 169, 2026-12-06):** after scoring, rebuild the panel's files:

    python refresh/build_track_record.py

It writes four files to `data/dashboard/` (`track_tests`, `track_prospective`, `track_outcomes`, `track_incentive_check`), reading the newest score file, `MANIFEST.json`, `outcomes_log.csv` and the Step 166 check. Upload the changed files to the dashboard and point the matching `datasets/track_*` entries at the new uploads, with a new `updated` time. `track_tests` changes only when a new outside test is run.

## Washington, Oregon and Iowa checks (added Step 171, 2026-12-06)

EPA barely covers WA (3 sites) and OR (1); Oregon's state records stop Nov 2024. Each month, add dated records to
`data/raw/monthly/<run date>/*.csv` (same columns as other monthly files) and keep the full sourced row, with exclusions
named, in a `data/raw/state_permits/` file like `wa_or_ia_records_step171.csv`.

- **WA Ecology data center permits:** https://ecology.wa.gov/air-climate/air-quality/data-centers (Quincy, Moses Lake, Wenatchee,
  East Wenatchee, Cle Elum). Count an issued approval order that adds generators or buildings; not a revision that only changes
  conditions or cuts generators. Proposed approvals don't count until issued.
  - **Recheck:** Sabey Intergate Columbia II Building E (East Wenatchee, Douglas); comment period ended 2026-08-24, no final order yet.
  - Other WA counties are permitted by local clean air agencies (Puget Sound, Benton, Spokane, etc.); not covered yet.
- **Oregon:** DEQ's pause runs to 2027-07-01, so look for local filings and reported starts: Hillsboro land-use applications
  (city moratorium to 2026-11-24), Umatilla/Morrow/Hermiston news, The Dalles, Prineville.
- **Iowa:** city building permits and development agreements reported by local press (Corridor Business Journal, Des Moines
  Register, Business Record); IEDA board summaries in the Legislative Services Agency fiscal updates (legis.iowa.gov).

## Step 174 findings for the Washington, Oregon and Iowa checks (2026-12-13)
- **Iowa:** IEDA board approvals of local data center tax exemptions are in `data/raw/state_incentives/ia_ieda_data_center_approvals.csv`
  (read by `state_incentive_contracts.py`). The High Quality Jobs program made its final awards in fiscal 2026, so no new IEDA
  rows are expected; keep checking city development agreements and building permits as construction records instead.
- **Oregon:** on 2026-10-09 the governor directed DEQ to pause air and water permits for new or expanded data centers until
  2027-07-01. Expect no DEQ permits until then; record local land-use and building filings and reported starts.
- **Washington, local agencies:** Puget Sound Clean Air Agency (King, Kitsap, Pierce, Snohomish), Benton, Spokane and the other
  local agencies were checked; no data center approval orders were found for 2025-2026. Re-check Puget Sound monthly
  (https://pscleanair.gov public notices), and Ecology's data center General Order coverage list once it is published.

## 12. Commit and push (added Step 173, 2026-12-06)
**Before any git command:** git deletes its own lock files, and a fresh session can't delete files in the connected folder.
Call `device_request_delete_permission` for the `data-center-predictor` folder first. If it is declined, run git anyway, then
move any leftover `.git/*.lock` (and `.git/objects/maintenance.lock`) to `.git/stale-<name>` so the next git command works,
and tell the user. Never touch a lock while a git command is still running.

The project is a git repo with `origin` = https://github.com/yqhsrmfb6p-cyber/sitesignal (public). Large data stays out
(see `.gitignore`); the refresh outputs that are tracked will show as changed.

    cd $HOME/mnt/data-center-predictor && git add -A && git commit -m "Monthly refresh D"

The Mac shell has no GitHub credentials, so it cannot push. Push it one of two ways:
- **From the cloud session, if it can reach the repo:** add the repo with push access (add_repo,
  yqhsrmfb6p-cyber/sitesignal), then on the Mac run `git bundle create .git/export/refresh.bundle main`, stage that
  file into the cloud session, clone it there, add `origin`, and `git push origin main`. Delete `.git/export/` after.
- **Otherwise:** tell the user to run `git push` from the project folder in Terminal.
Never force-push. Check with `git ls-remote origin main` that GitHub matches the Mac's `git log -1`.

