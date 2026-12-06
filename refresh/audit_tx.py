# SITESIGNAL | Step 136 — Texas Data Center Construction Events
#
# Texas has no data center air-permit list (most sites use Permit-by-Rule).
# Two official sources are used instead:
#  1. TDLR TABS: every Texas building project of $50,000+ must register,
#     with county, registration date, estimated start date, cost and work type.
#     Kept: new construction, $10M+, and clearly a data center.
#  2. Texas Comptroller: registered Qualifying Data Centers / Large Data Center
#     Projects (sales-tax exemption), with an effective date. Used to add sites
#     that TABS name searches missed. County assigned by hand (see file).
# A "site" = one operator campus in one county. The first record of a site is
# a new_site event; later buildings on the same campus are expansions.

import re
import numpy as np
import pandas as pd
from pathlib import Path

project_root = Path.home() / "data-center-predictor"
raw = project_root / "data/raw/state_permits"
processed = project_root / "data/processed"

master = pd.read_csv(processed / "master_county_transmission.csv", dtype={"county_fips": str})
tx_fips = (master[master["state"] == "TX"]
           .assign(key=lambda d: d["county_name"].str.replace(" County", "", regex=False).str.lower())
           .set_index("key")["county_fips"])

# ---- 1. TDLR TABS -----------------------------------------------------------
cols = ["project_number", "project_name", "facility_name", "registered", "est_start",
        "county", "city", "est_cost_musd", "matched"]
# Step 146 adds code-named projects found by the data center fingerprint (same columns)
lines = [l for f in ["tx_tdlr_tabs_datacenter_projects.txt", "tx_tdlr_tabs_codename_additions.txt"]
         if (raw / f).exists()
         for l in (raw / f).read_text().splitlines() if l.strip() and not l.startswith("#")]
tabs = (pd.DataFrame([l.split("|") for l in lines], columns=cols).fillna("")
        .drop_duplicates("project_number"))
tabs["est_cost_musd"] = tabs["est_cost_musd"].astype(float)
text = (tabs["project_name"] + " " + tabs["facility_name"]).str.upper()

NOT_DC = (r"FIRE STATION|STATION 56|HHS |PROJECT TOASTER|SUS3|ENCOMPASS|COMPASS CHRISTIAN|BLUE COMPASS|"
          r"SELF STORAGE|GDT ADDITION|HANGAR|RESIDENTIAL|DPS MEGACENTER|OPERATIONS FACILITY|SCHNEIDER|"
          r"SCHOOL OF DATA SCIENCE|REHAB|HOSPITAL|PEC CONTROL|SMU DATA|GCCISD|911|PARKING GARAGE|CAMPUS UPGRADES|COMCAST")
is_dc = ~text.str.contains(NOT_DC, regex=True)
AUD_notdc = tabs[~is_dc].copy(); AUD_small = tabs[is_dc & (tabs["est_cost_musd"] < 10)].copy()
tabs = tabs[is_dc & (tabs["est_cost_musd"] >= 10)].copy()

# Campus (operator) key from names
RULES = [
    (r"CORE SCIENTIFIC", "Core Scientific"), (r"HELIOS", "Galaxy Helios"),
    (r"ABILENE BUILDING|ABILENE CAMPUS|LUDICROUS", "Crusoe"), (r"^AUS02 ", "AUS02 Temple"),
    (r"DFW04-0", "DFW04 Fort Worth"), (r"STACK", "Stack"), (r"DFW20", "DFW20 Freestone"),
    (r"DIGITAL GARLAND|DIGITAL REALTY|PROJECT GOLD", "Digital Realty"), (r"HICKS FIELD", "Hicks Field"),
    (r"SERVERFARM", "Serverfarm"), (r"EDGED", "Edged"), (r"DATA HALL", "Verizon Southlake"),
    (r"PROJECT HYPER", "Project Hyper"), (r"LLANO", "Google Llano"), (r"KATI", "Soluna Kati"),
    (r"PROJECT LONGHORN", "Project Longhorn"), (r"PROJECT RISE", "Google Rise"), (r"PASCA", "Project Pasca"),
    (r"ERNST", "Project Ernst"), (r"WHISPER", "Project Whisper"), (r"MICROSOFT SN\d|SN7", "Microsoft SAT"),
    (r"SKYBOX", "Skybox"), (r"QTS.*(DFW\d|FTW\d|SAT\d)|^QTS", "QTS"), (r"CYRUSONE|CYRUSNE", "CyrusOne"),
    (r"COMPASS|DFW III|DFW II A|DALLAS 2|THUNDERBALL|ROADRUNNER", "Compass"), (r"DATABANK|DATA BANK|DB DFW", "DataBank"),
    (r"SABEY", "Sabey"), (r"TEMPLE DATA CENTER|TTX03", "Rowan Temple"), (r"VANTAGE|^TX\d|TX\d\d", "Vantage"), (r"NTT", "NTT"), (r"STREAM|SDC|FICUS", "Stream"),
    (r"ALIGNED|ADC|DFW0[234]", "Aligned"), (r"PLAID|CRUSOE", "Crusoe"), (r"NEXUS|APEX", "Nexus"),
    (r"SHARKA", "Google Midlothian"), (r"PUMPKIN", "Google Meitner"), (r"THM\dA", "Google Thelma"),
    (r"SAT\s?\d|SAT14", "Microsoft SAT"), (r"PROJECT EAGLE", "Amazon Boling"),
    (r"HORIZON JUNCTION|CONFIDENTIAL DATA CENTER", "Amazon Floydada"), (r"PECOS COUNTY DATA CENTER", "Amazon Pecos"),
    (r"ROCKFISH|ALE06", "Amazon Rockfish"), (r"PRIME", "Prime"), (r"COLOVORE", "Colovore"), (r"BEACON POINT", "Beacon Point"),
    (r"FREEBIRD", "Freebird"), (r"TEMPLE DATA CENTER|TTX03", "Rowan Temple"), (r"RIOT|DITTO", "Riot"),
    (r"AREP|POWER ?HOUSE", "AREP Powerhouse"), (r"EX WEST GREEN", "EX West Green"), (r"EDGECORE", "EdgeCore"),
    (r"VIAWEST", "ViaWest"), (r"CISCO", "Cisco"), (r"STREAM HOUSTON", "Stream"), (r"DAL130", "DAL130"),
    (r"BT GATEWAY", "BT Gateway"), (r"AMERICAN TOWER", "American Tower"), (r"OPPIDAN", "Oppidan"),
    (r"RELLIS", "Rellis"), (r"LAVENDER HILL|BITTER BLUE", "Unnamed SA"),
]
def campus(t):
    for pat, name in RULES:
        if re.search(pat, t):
            return name
    return t[:30]
tabs["operator"] = [campus(t) for t in (tabs["project_name"] + " " + tabs["facility_name"]).str.upper()]
tabs["event_date"] = pd.to_datetime(tabs[["registered", "est_start"]].min(axis=1))  # construction start proxy
# A few TABS rows have a county that does not match the city (e.g. San Antonio listed in Colorado County)
tabs.loc[tabs["city"] == "San Antonio", "county"] = "Bexar"
tabs["county_fips"] = tabs["county"].str.lower().map(tx_fips)
tabs["source"] = "TDLR TABS"
tabs["record"] = tabs["project_number"] + " " + tabs["project_name"]

# ---- 2. Comptroller list ----------------------------------------------------
comp = pd.read_csv(raw / "tx_comptroller_qualifying_data_centers.csv", dtype=str)
comp["event_date"] = pd.to_datetime(comp["effective_date"])
comp["county_fips"] = comp["county"].str.lower().map(tx_fips)
comp["operator"] = comp["occupant"].fillna(comp["owner"]).str.extract(r"^([A-Za-z0-9]+)", expand=False)
comp["source"] = "TX Comptroller"
comp["record"] = comp["data_center"]
comp["est_cost_musd"] = np.nan

CRYPTO = r"BITCOIN|BLOCKCHAIN|MINING|BITDEER|DORY CREEK|WHINSTONE|RHODIUM|LONESTAR DREAM|U\.S\. DATA LONE|IONIC|RIOT|FORT BLOCKS|WTDM"
ev = pd.concat([
    tabs[["county_fips", "county", "event_date", "operator", "est_cost_musd", "source", "record"]],
    comp[["county_fips", "county", "event_date", "operator", "est_cost_musd", "source", "record", "county_confidence"]]
        .assign(_crypto_text=(comp["owner"].fillna("") + " " + comp["occupant"].fillna("")).str.upper()),
], ignore_index=True)
ev["is_crypto"] = ev.get("_crypto_text", pd.Series("", index=ev.index)).fillna("").str.contains(CRYPTO)
unmapped = ev["county_fips"].isna()
ev = ev[~unmapped].sort_values("event_date").reset_index(drop=True)

# Comptroller records are certification dates (often after construction starts).
# Keep one only if TABS has no data center in that county in the prior 36 months.
tabs_ev = ev[ev["source"] == "TDLR TABS"]
def covered(r):
    if r["source"] != "TX Comptroller":
        return False
    w = tabs_ev[(tabs_ev["county_fips"] == r["county_fips"]) &
                (tabs_ev["event_date"] <= r["event_date"]) &
                (tabs_ev["event_date"] >= r["event_date"] - pd.DateOffset(months=36))]
    return len(w) > 0
AUD_cov = ev[ev.apply(covered, axis=1)].copy()
def cov_ops(r):
    w = tabs_ev[(tabs_ev["county_fips"] == r["county_fips"]) & (tabs_ev["event_date"] <= r["event_date"]) & (tabs_ev["event_date"] >= r["event_date"] - pd.DateOffset(months=36))]
    return "; ".join(sorted(set(w["operator"])))
AUD_cov["tabs_ops"] = AUD_cov.apply(cov_ops, axis=1)
ev = ev[~ev.apply(covered, axis=1)].copy()

# Site = county + operator; first record is the new site
ev["site_key"] = ev["county_fips"] + "|" + ev["operator"].str.upper()
ev["event_type"] = np.where(ev.groupby("site_key").cumcount() == 0, "new_site", "expansion")
ev["state"] = "TX"
tx_events = ev.drop(columns=["_crypto_text"], errors="ignore")


pd.set_option('display.width',250,'display.max_colwidth',60,'display.max_rows',400)
print("== TABS excluded as not a data center:", len(AUD_notdc)); print(AUD_notdc[["project_name","facility_name","county","est_cost_musd"]].to_string())
print("== TABS dropped for < $10M:", len(AUD_small)); print(AUD_small[["project_name","facility_name","county","registered","est_cost_musd"]].to_string())
print("== Comptroller dropped as covered by TABS:", len(AUD_cov)); print(AUD_cov[["record","operator","county","event_date","tabs_ops"]].to_string())
