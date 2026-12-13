"""
02_data_loading_and_ca_us_matching.py

STAGE 0 / 1a-1d / 1 (cont.) — Loads the Canadian GHGRP (ca_stat, incl. Latitude/
Longitude) and US EPA GHGRP, identifies CHP facilities and applies GHG scope
decisions, disentangles 'other' emissions, then matches each Canadian facility to a
US proxy facility by NAICS + emissions tolerance band (EMISSION_TOL_LARGE/SMALL).
Also builds the US all-units fuel-unit lookup (fuel_heat_only, dominant_fuel,
fuel_by_fac_grp, _us_fac_ids_with_fuel_data -- covers boiler, process-heater,
and CHP units alike, not boiler-only) and reclassifies any CA facility
matched to a US facility with NO fuel data from MATCHED to MATCHED_NO_FUEL_DATA
(is_us_matched = False), so it flows through the CANADA-ONLY model
instead of being defaulted to 100% Natural Gas (see the facility-matching and
scope notes in 01_setup_constants_and_price_lookups.py). Facilities in
EMISSION_ALLOCATED_SECTORS (Pulp and Paper, Iron and Steel) are likewise moved
to the Canada-only model (US_Match_Status = EMISSION_ALLOCATED) even when they
have a US match.
Produces: match_df, ghgrp, fuel_heat_only, dominant_fuel, fuel_by_fac_grp,
          us_fuel_emissions_by_fac.

CORE LOGIC: the matching tolerance logic (_emission_tol), the CHP scope
decisions that route facilities to be matched vs. excluded, and the
MATCHED_NO_FUEL_DATA and EMISSION_ALLOCATED reclassification logic, which must run after
US_Match_Status is assigned and before any downstream stage reads
is_us_matched.

This file is one of the 14 stage files (01-10, with 03 and 08 split into a/b
parts, plus the 11_ and 12_ analysis stages). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('01_setup_constants_and_price_lookups.py') via exec(), directly
# into THIS module's globals() dict (not runpy.run_path, which would build a
# separate globals dict per stage — that breaks any function defined in an
# earlier stage that reads a name only assigned in a later one, e.g.
# resolve_bp_shares_for_tier() [Stage 2] reading can_bp_lookup [Stage 3], a
# forward reference, valid because Python resolves function globals at
# call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   CA_EMISSION_FACTORS_T_PJ, CA_YEAR, CHP_INSTALL_FILE, EMISSION_ALLOCATED_SECTORS, GHGRP_CA_FILE, IN_SCOPE_SECTORS, OTHER_EMISSION_PARAMS, PROVINCE_TO_ABBR, PSEUDO_FUEL_CA_BUCKET, US_DIRECT_FILE, US_PSEUDO_FUEL_EF_T_PJ, US_UNIT_FILE, US_YEAR, _emission_tol, _find_col, _to_numeric, _unit_is_chp, _unit_is_process, apply_naics_crosswalk, estimate_chp_ghg, map_sector, map_sector_in_scope, np, pd, re
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '01_setup_constants_and_price_lookups.py'

_REQUIRED_NAMES = [
    'CA_EMISSION_FACTORS_T_PJ',
    'CA_YEAR',
    'EMISSION_ALLOCATED_SECTORS',
    'CHP_INSTALL_FILE',
    'GHGRP_CA_FILE',
    'IN_SCOPE_SECTORS',
    'OTHER_EMISSION_PARAMS',
    'PROVINCE_TO_ABBR',
    'PSEUDO_FUEL_CA_BUCKET',
    'US_DIRECT_FILE',
    'US_PSEUDO_FUEL_EF_T_PJ',
    'US_UNIT_FILE',
    'US_YEAR',
    '_emission_tol',
    '_find_col',
    '_to_numeric',
    '_unit_is_chp',
    '_unit_is_process',
    'apply_naics_crosswalk',
    'estimate_chp_ghg',
    'map_sector',
    'map_sector_in_scope',
    'np',
    'pd',
    're',
]
# When run inside main.py's shared pipeline namespace, every ancestor stage
# has ALREADY executed in order (main.py's __name__ sentinel is '__pipeline__'),
# so auto-chaining is unnecessary and unsafe to attempt: several names in
# _REQUIRED_NAMES are only ever bound as function-local variables in the
# the pipeline (e.g. loop/helper variables inside def bodies),
# never as module-level globals, so a literal 'name in globals()' check on
# them can never be satisfied even after a correct run — it exists purely as
# a best-effort convenience check for standalone (`python 0X_....py`) use.
_RUNNING_UNDER_PIPELINE = (__name__ == "__pipeline__")
if _RUNNING_UNDER_PIPELINE:
    pass
elif not all(_n in globals() for _n in _REQUIRED_NAMES):
    with open(_PREV_STAGE, "r", encoding="utf-8") as _prev_f:
        _prev_source = _prev_f.read()
    exec(compile(_prev_source, str(_PREV_STAGE), "exec"), globals())
    if '_prev_source' in globals():
        del _prev_source
    if '_prev_f' in globals():
        del _prev_f
_missing = [] if _RUNNING_UNDER_PIPELINE else [n for n in _REQUIRED_NAMES if n not in globals()]
if _missing:
    raise ImportError(
        f"Auto-chain for 02_data_loading_and_ca_us_matching.py did not produce required name(s): {_missing}. "
        f"Check 01_setup_constants_and_price_lookups.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

# ═════════════════════════════════════════════════════════════════════════
# STAGE 0: Load Canadian GHGRP
# ═════════════════════════════════════════════════════════════════════════
print("=" * 70); print(f"STAGE 0 - Loading Canadian GHGRP (stationary combustion, {CA_YEAR})"); print("=" * 70)
ca_raw = pd.read_excel(GHGRP_CA_FILE, sheet_name="GHG Sources GES 2022-2024")
ca_raw = ca_raw[ca_raw["Reference Year / Année de référence"] == CA_YEAR].copy()
if ca_raw.empty:
    raise ValueError(
        f"No CA GHGRP rows found for Reference Year {CA_YEAR}. "
        f"Check CA_YEAR constant and sheet 'GHG Sources GES 2022-2024'.")
em_src_col = "Emission Source / Source d'emission"
ca_stat = ca_raw[ca_raw[em_src_col] == "EC_GeneralStationaryCombustionEmissions"].copy()
prov_col     = "Facility Province or Territory / Province ou territoire de l'installation"
VALID_PROVINCES = {p.upper() for p in PROVINCE_TO_ABBR.keys()}
ca_stat = ca_stat[ca_stat[prov_col].astype(str).str.upper().isin(VALID_PROVINCES)].copy()
em_col       = ("Total Emissions from Source (tonnes CO2e) / "
                "Émissions totales de la Source (tonnes éq. CO2)  - excl. CO2bio")
ca_naics_col = "Facility NAICS Code / Code SCIAN de l'installation"
ca_id_col    = "GHGRP ID No. / No d'identification du PDGES"
ca_name_col  = ("English Facility Name / Nom de l'installation en anglais"
                if "English Facility Name / Nom de l'installation en anglais" in ca_stat.columns else None)

# Capture lat/lon columns from ca_raw for Stage 9 bubble maps.
lat_col = next((c for c in ca_raw.columns if "latitude" in c.lower()), None)
lon_col = next((c for c in ca_raw.columns if "longitude" in c.lower()), None)

ca_stat["naics_original"] = ca_stat[ca_naics_col].astype(str).str.split(".").str[0].str.strip()
ca_stat["emissions_t"]    = _to_numeric(ca_stat[em_col])
crosswalk_results = ca_stat["naics_original"].apply(apply_naics_crosswalk)
ca_stat["naics_str"]         = crosswalk_results.apply(lambda t: t[0])
ca_stat["naics_crosswalked"] = crosswalk_results.apply(lambda t: t[1])
ca_stat["Sector"] = ca_stat["naics_original"].apply(map_sector)
ca_stat = ca_stat[ca_stat["Sector"].isin(IN_SCOPE_SECTORS)].copy()

# Biogenic CO2 from biomass combustion (EC_CO2BiomassCombustion), per facility.
# Per ECCC technical guidance, CO2 from biomass burned for energy is reported
# ONLY on this line (CH4/N2O go under stationary combustion), so it is the best
# available facility-level key for how much wood waste / pulping liquor each
# facility burns. Used in Stage 3 (04) to allocate the provincial "Wood Waste
# and Pulping Liquor" PJ in EMISSION_ALLOCATED_SECTORS; the provincial total
# itself is unchanged.
_bio_col = next((c for c in ca_raw.columns if str(c).startswith("CO2 from biomass combustion")), None)
if _bio_col is None:
    print("  [WARNING] No 'CO2 from biomass combustion' column in CA GHGRP sheet; "
          "wood/liquor allocation falls back to fossil emissions share.")
    ca_stat["bio_co2_t"] = 0.0
else:
    _bio_by_fac = (ca_raw[ca_raw[em_src_col] == "EC_CO2BiomassCombustion"]
                   .assign(_b=lambda d: _to_numeric(d[_bio_col]).fillna(0.0))
                   .groupby(ca_id_col)["_b"].sum())
    ca_stat["bio_co2_t"] = ca_stat[ca_id_col].map(_bio_by_fac).fillna(0.0)
    _n_bio = int((ca_stat["bio_co2_t"] > 0).sum())
    print(f"  Biomass CO2 attached: {_n_bio} in-scope facilities, "
          f"{ca_stat['bio_co2_t'].sum()/1e6:.2f} Mt")
    _orphan = set(_bio_by_fac[_bio_by_fac > 0].index) - set(ca_stat[ca_id_col])
    if _orphan:
        print(f"  [INFO] {len(_orphan)} facilities report biomass CO2 but are out of scope "
              f"or have no stationary-combustion row (not attached).")

# Attach lat/lon if available
if lat_col:
    ca_stat["Latitude"]  = _to_numeric(ca_stat[lat_col])
if lon_col:
    ca_stat["Longitude"] = _to_numeric(ca_stat[lon_col])

print(f"  Canadian in-scope facilities (stat. comb., {CA_YEAR}): {len(ca_stat)}")

# ═════════════════════════════════════════════════════════════════════════
# STAGE 1a: Load US EPA GHGRP
# ═════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70); print("STAGE 1a - Loading US EPA GHGRP"); print("=" * 70)

us_direct_raw = pd.read_excel(US_DIRECT_FILE, sheet_name="Direct Point Emitters", header=3)
us_direct_raw.columns = [str(c).strip() for c in us_direct_raw.columns]
us_facid_col   = _find_col(us_direct_raw, "facility id")
us_naics_col   = _find_col(us_direct_raw, "primary naics")
us_total_col   = _find_col(us_direct_raw, "total reported direct")
us_sc_col      = _find_col(us_direct_raw, "stationary combustion")
us_state_col   = _find_col(us_direct_raw, "state")
us_name_col_d  = _find_col(us_direct_raw, "facility name")
us_zip_col     = _find_col(us_direct_raw, "zip")

OTHER_CONTRIBUTOR_FRAGMENTS = {
    "Hydrogen Production": "hydrogen", "Cement Production": "cement",
    "Lime Production": "lime", "Glass Production": "glass",
    "Miscellaneous Use of Carbonates": "miscellaneous.*carbon",
    "Petroleum Refining": "petroleum refin", "Lead Production": "lead",
    "Electronics Manufacture": "electronics", "Nitric Acid Production": "nitric",
    "Petroleum and Natural Gas Systems – Offshore Production": "offshore",
    "Iron and Steel Production": "iron.*steel",
    "Industrial Wastewater Treatment": "wastewater",}
other_col_map = {}
for contributor, frag in OTHER_CONTRIBUTOR_FRAGMENTS.items():
    for c in us_direct_raw.columns:
        if re.search(frag, str(c).lower()):
            other_col_map[contributor] = c
            break

us_direct = us_direct_raw.dropna(subset=[us_facid_col]).copy()
us_direct["naics_str"]   = us_direct[us_naics_col].astype(str).str.split(".").str[0].str.strip()
us_direct["total_em_t"]  = _to_numeric(us_direct[us_total_col])
us_direct["sc_em_t"]     = _to_numeric(us_direct[us_sc_col]) if us_sc_col else 0.0
us_direct["facility_id"] = us_direct[us_facid_col].astype(str).str.strip()
us_direct["state_raw"]   = us_direct[us_state_col].astype(str).str.strip() if us_state_col else ""
print(f"  US facilities loaded: {len(us_direct)}")

unit_raw = pd.read_excel(US_UNIT_FILE, sheet_name="UNIT_DATA", header=6, engine="pyxlsb")
unit_raw.columns = [str(c).strip() for c in unit_raw.columns]
yr_col_u = _find_col(unit_raw, "reporting year")
if yr_col_u:
    unit_raw = unit_raw[_to_numeric(unit_raw[yr_col_u]) == US_YEAR].copy()
else:
    print("  [WARNING] No 'reporting year' column found in UNIT_DATA sheet — "
          "all years retained (expected column containing 'reporting year').")
unit_facid_col = _find_col(unit_raw, "facility id")
unit_unit_col  = _find_col(unit_raw, "unit name")
unit_type_col  = _find_col(unit_raw, "unit type")
unit_data = unit_raw.copy()
unit_data["facility_id"] = unit_data[unit_facid_col].astype(str).str.strip()
unit_data["unit_name"]   = unit_data[unit_unit_col].astype(str).str.strip() if unit_unit_col else ""
unit_data["unit_type"]   = unit_data[unit_type_col] if unit_type_col else ""
unit_data["is_process_unit"] = unit_data.apply(lambda r: _unit_is_process(r["unit_type"], r["unit_name"]), axis=1)
unit_data["is_chp_unit"]     = unit_data.apply(lambda r: _unit_is_chp(r["unit_type"], r["unit_name"]), axis=1)
unit_co2_col = _find_col(unit_raw, "co2 emissions", "non-biogenic")
unit_data["co2_t"] = _to_numeric(unit_data[unit_co2_col]) if unit_co2_col else 0.0

fuel_raw = pd.read_excel(US_UNIT_FILE, sheet_name="FUEL_DATA", header=5, engine="pyxlsb")
fuel_raw.columns = [str(c).strip() for c in fuel_raw.columns]
yr_col_f = _find_col(fuel_raw, "reporting year")
if yr_col_f:
    fuel_raw = fuel_raw[_to_numeric(fuel_raw[yr_col_f]) == US_YEAR].copy()
else:
    print("  [WARNING] No 'reporting year' column found in FUEL_DATA sheet — "
          "all years retained (expected column containing 'reporting year').")
fuel_facid_col = _find_col(fuel_raw, "facility id")
fuel_unit_col  = _find_col(fuel_raw, "unit name")
fuel_gen_col   = _find_col(fuel_raw, "specific fuel type")
fuel_ch4_col   = _find_col(fuel_raw, "fuel methane")
fuel_n2o_col   = _find_col(fuel_raw, "fuel nitrous oxide")
fuel_data = fuel_raw.copy()
fuel_data["facility_id"] = fuel_data[fuel_facid_col].astype(str).str.strip()
fuel_data["unit_name"]   = fuel_data[fuel_unit_col].astype(str).str.strip() if fuel_unit_col else ""
fuel_data["gen_fuel"]    = fuel_data[fuel_gen_col].astype(str).str.strip() if fuel_gen_col else "Unknown"
fuel_data["ch4_co2e"]    = _to_numeric(fuel_data[fuel_ch4_col]) if fuel_ch4_col else 0.0
fuel_data["n2o_co2e"]    = _to_numeric(fuel_data[fuel_n2o_col]) if fuel_n2o_col else 0.0

_unit_flags = unit_data[["facility_id", "unit_name", "is_process_unit", "is_chp_unit"]].drop_duplicates(
    subset=["facility_id", "unit_name"])
fuel_data = fuel_data.merge(_unit_flags, on=["facility_id", "unit_name"], how="left")
fuel_data["is_process_unit"] = fuel_data["is_process_unit"].fillna(False)
fuel_data["is_chp_unit"]     = fuel_data["is_chp_unit"].fillna(False)
print(f"  Unit records: {len(unit_data)} | Fuel records: {len(fuel_data)}")

# ═════════════════════════════════════════════════════════════════════════
# STAGE 1b/1c: CHP identification + scope decision
# ═════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70); print("STAGE 1b/1c - CHP identification + GHG scope decision"); print("=" * 70)
try:
    from rapidfuzz import fuzz, process as rfuzz_process
    RAPIDFUZZ_AVAILABLE = True
except ImportError:
    print("  [WARNING] rapidfuzz not installed — the CHP-to-ICF-database name")
    print("  matching below will be SKIPPED ENTIRELY, not degraded to a simpler")
    print("  method. That means fully_out_of_scope_ids will stay empty, so NO")
    print("  facility will be excluded for being ~100% CHP-driven (i.e. its")
    print("  reported emissions being almost entirely from power generation")
    print("  rather than process heat). Any such facility will instead have")
    print("  its FULL reported emissions counted as heat demand for the rest")
    print("  of this run. Install rapidfuzz (see requirements.txt) before")
    print("  trusting results from a run that shows this warning.")
    RAPIDFUZZ_AVAILABLE = False

chp_install = pd.read_excel(CHP_INSTALL_FILE)
chp_install.columns = [str(c).strip() for c in chp_install.columns]
chp_name_col  = next((c for c in chp_install.columns if "project" in c.lower() or "facility" in c.lower()), None)
chp_naics_col = next((c for c in chp_install.columns if "naics" in c.lower()), None)
chp_zip_col   = next((c for c in chp_install.columns if "zip" in c.lower()), None)
chp_cap_col   = next((c for c in chp_install.columns if "chp capacity" in c.lower()), None)
chp_pm_col    = next((c for c in chp_install.columns if "prime mover" in c.lower()), None)

# Restrict the fuzzy-matching pool to industrial (NAICS 31-33) CHP systems
# only, same as the cited UCSB Clean Heat report (Appendix A3.3.2), which
# filters the full ICF/DOE database (4,120 systems) down to industrial
# systems (595) before matching. Without this, GHGRP industrial facility
# names can spuriously fuzzy-match non-industrial CHP installs (hospitals,
# schools, hotels, etc.) that dominate the raw database.
if chp_naics_col:
    _n_before = len(chp_install)
    chp_install = chp_install[chp_install[chp_naics_col].astype(str).str.strip().str[:2].isin(["31", "32", "33"])].copy()
    print(f"  CHP install DB filtered to industrial NAICS 31-33: {len(chp_install)} of {_n_before} systems")

us_facility_info = us_direct[["facility_id", us_name_col_d, us_naics_col]].rename(
    columns={us_name_col_d: "us_name", us_naics_col: "us_naics"}).copy()
us_facility_info["us_zip"] = us_direct[us_zip_col].astype(str).str.strip() if us_zip_col else ""

chp_matched_ids, chp_match_records = set(), []
if RAPIDFUZZ_AVAILABLE and chp_name_col:
    chp_names      = chp_install[chp_name_col].fillna("").astype(str).tolist()
    chp_naics_list = chp_install[chp_naics_col].fillna("").astype(str).str.strip().tolist() if chp_naics_col else [""] * len(chp_install)
    chp_zip_list   = chp_install[chp_zip_col].fillna("").astype(str).str.strip().tolist() if chp_zip_col else [""] * len(chp_install)
    chp_cap_list   = chp_install[chp_cap_col].tolist() if chp_cap_col else [np.nan] * len(chp_install)
    chp_pm_list    = chp_install[chp_pm_col].tolist() if chp_pm_col else [np.nan] * len(chp_install)
    for _, us_row in us_facility_info.iterrows():
        us_fac_id, us_name = us_row["facility_id"], str(us_row.get("us_name", ""))
        us_naics_v, us_zip = str(us_row.get("us_naics", ""))[:6], str(us_row.get("us_zip", ""))[:5]
        results = rfuzz_process.extract(us_name, chp_names, scorer=fuzz.token_sort_ratio, limit=5)
        for match_name, score, idx in results:
            if score < 60: continue
            naics_ok = (chp_naics_list[idx][:6] == us_naics_v[:6]) if us_naics_v else False
            zip_ok   = (chp_zip_list[idx][:5]   == us_zip[:5])     if us_zip     else False
            if not ((score >= 95) or (score >= 80 and (naics_ok or zip_ok))): continue
            chp_matched_ids.add(us_fac_id)
            chp_match_records.append({"us_facility_id": us_fac_id, "chp_capacity_kw": chp_cap_list[idx],
                                       "chp_prime_mover": chp_pm_list[idx]})
            break
    print(f"  CHP facilities identified: {len(chp_matched_ids)}")
chp_match_df = pd.DataFrame(chp_match_records)

chp_scope_records = []
if not chp_match_df.empty:
    for _, rec in chp_match_df.iterrows():
        fac_id, cap_kw, pm = rec["us_facility_id"], rec.get("chp_capacity_kw", np.nan), rec.get("chp_prime_mover", "Unknown")
        if pd.isna(cap_kw) or cap_kw <= 0: continue
        chp_ghg, _ = estimate_chp_ghg(cap_kw, pm)
        fac_row = us_direct[us_direct["facility_id"] == fac_id]
        fac_sc  = fac_row["sc_em_t"].values[0] if len(fac_row) > 0 else 0.0
        chp_scope_records.append({"us_facility_id": fac_id, "chp_exceeds_sc": bool(chp_ghg > fac_sc) if fac_sc > 0 else False})
chp_scope_df = pd.DataFrame(chp_scope_records)
fully_out_of_scope_ids = set(chp_scope_df.loc[chp_scope_df["chp_exceeds_sc"], "us_facility_id"]) if not chp_scope_df.empty else set()
print(f"  Fully out-of-scope (100% CHP): {len(fully_out_of_scope_ids)}")

us_direct = us_direct[~us_direct["facility_id"].isin(fully_out_of_scope_ids)].copy()
fuel_data = fuel_data[~fuel_data["facility_id"].isin(fully_out_of_scope_ids)].copy()

# ═════════════════════════════════════════════════════════════════════════
# STAGE 1d: "Other" emissions disentanglement
# ═════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70); print("STAGE 1d - 'Other' emissions disentanglement (US EPA EFs)"); print("=" * 70)

other_em_records = []
for _, fac_row in us_direct.iterrows():
    fac_id = fac_row["facility_id"]
    for contributor, col_name in other_col_map.items():
        e_other = _to_numeric(pd.Series([fac_row.get(col_name, 0)])).iloc[0]
        if e_other <= 0: continue
        params = OTHER_EMISSION_PARAMS.get(contributor)
        if params is None: continue
        eta, chi, fuel_type, unit_type = params
        e_fuel = e_other * eta
        if fuel_type in US_PSEUDO_FUEL_EF_T_PJ:
            ef_t_pj, ca_bucket = US_PSEUDO_FUEL_EF_T_PJ[fuel_type], PSEUDO_FUEL_CA_BUCKET.get(fuel_type, "Natural Gas")
        elif fuel_type in CA_EMISSION_FACTORS_T_PJ:
            # fuel_type here is a CA-bucket-style label, not a granular EPA_EF_KG_MMBTU
            # key, so the bucket-level factor table is the right lookup.
            ef_t_pj, ca_bucket = CA_EMISSION_FACTORS_T_PJ[fuel_type], fuel_type
        else:
            ef_t_pj, ca_bucket = CA_EMISSION_FACTORS_T_PJ["Natural Gas"], "Natural Gas"
        other_em_records.append({"facility_id": fac_id, "ca_bucket": ca_bucket,
                                  "e_fuel_t": round(e_fuel, 2), "ef_t_pj": round(ef_t_pj, 1)})
other_em_df = pd.DataFrame(other_em_records)
if not other_em_df.empty:
    other_heat_by_fac = (other_em_df.groupby(["facility_id", "ca_bucket"])
                          .agg(other_heat_em_t=("e_fuel_t", "sum"), ef_t_pj=("ef_t_pj", "first")).reset_index())
    print(f"  Heat-attributed 'Other' emissions: {other_em_df['e_fuel_t'].sum():,.0f} t CO2e")
else:
    other_heat_by_fac = pd.DataFrame(columns=["facility_id", "ca_bucket", "other_heat_em_t", "ef_t_pj"])
# Pre-index by facility_id for O(1) lookup in Stage 2, 10 facility loops
# (avoids an O(n×m) linear scan inside iterrows).
_other_heat_idx = (
    other_heat_by_fac.groupby("facility_id")
    if not other_heat_by_fac.empty else None
)

# ═════════════════════════════════════════════════════════════════════════
# STAGE 1 (cont): CA -> US facility matching
# ═════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70); print("STAGE 1 - CA -> US facility matching"); print("=" * 70)

us_by_naics = us_direct.groupby("naics_str")
match_rows = []
for _, ca_row in ca_stat.iterrows():
    ca_naics, ca_em = ca_row["naics_str"], ca_row["emissions_t"]
    ca_id = str(ca_row[ca_id_col])
    result = {"ca_facility_id": ca_id, "ca_naics": ca_naics, "ca_emissions_t": ca_em,
              "match_status": None, "us_facility_id": None, "us_total_em_t": None}
    if ca_naics in us_by_naics.groups:
        pool = us_by_naics.get_group(ca_naics).copy()
        if ca_em > 0:
            tol = _emission_tol(ca_em)
            lo, hi = ca_em * (1 - tol), ca_em * (1 + tol)
            candidates = pool[(pool["total_em_t"] >= lo) & (pool["total_em_t"] <= hi)]
        else:
            candidates = pool[pool["total_em_t"] == 0]
        if len(candidates) > 0:
            candidates = candidates.copy()
            candidates["_diff"] = (candidates["total_em_t"] - ca_em).abs()
            best = candidates.sort_values("_diff").iloc[0]
            result.update({"match_status": "MATCHED", "us_facility_id": best["facility_id"],
                            "us_total_em_t": best["total_em_t"],
                            "emission_tol_used": tol})
        else:
            result["match_status"] = "NO_EMISSION_MATCH"
            result["emission_tol_used"] = tol if ca_em > 0 else np.nan
    else:
        result["match_status"] = "NO_NAICS_MATCH"
        result["emission_tol_used"] = np.nan
    match_rows.append(result)

match_df = pd.DataFrame(match_rows)
match_rate = (match_df["match_status"] == "MATCHED").mean() * 100
print(f"  Total CA facilities: {len(match_df)} | Matched: {(match_df['match_status']=='MATCHED').sum()} "
      f"({match_rate:.1f}%)")

ghgrp = ca_stat.copy()
ghgrp["facility_id"] = ghgrp[ca_id_col].astype(str)
_n_before_merge = len(ghgrp)
ghgrp = ghgrp.merge(match_df[["ca_facility_id", "match_status", "us_facility_id"]],
                     left_on="facility_id", right_on="ca_facility_id", how="left")
# Guard against merge fan-out (duplicate ca_facility_id rows in match_df would
# silently expand ghgrp beyond the original facility count).
if len(ghgrp) != _n_before_merge:
    print(f"  [WARNING] Merge expanded ghgrp from {_n_before_merge} to {len(ghgrp)} rows — "
          f"duplicate facility IDs in match_df. Deduplicating by keeping first match.")
    ghgrp = ghgrp.drop_duplicates(subset="facility_id", keep="first")
    if len(ghgrp) != _n_before_merge:
        raise RuntimeError(
            f"Post-dedup row count {len(ghgrp)} != pre-merge {_n_before_merge}; "
            "investigate duplicate facility_id values in ca_stat.")
ghgrp["US_Match_Status"] = ghgrp["match_status"].fillna("NO_NAICS_MATCH")
ghgrp["US_Facility_ID"]  = ghgrp["us_facility_id"].fillna("")
ghgrp["is_us_matched"]   = ghgrp["US_Match_Status"] == "MATCHED"

# ── Build US fuel-unit lookup here, ahead of CA/US routing, so we can
#    check fuel-data availability BEFORE deciding which CA facilities flow
#    into the US-proxy model vs. the CA-only model. ─────────────────────────
# Pulls fuel records from ALL of a US-matched facility's units (boiler,
# process heater, and CHP alike), not just its boiler units, so a CA
# facility's borrowed fuel mix reflects the full US proxy facility rather
# than an artificially narrow boiler-only slice. Every fuel record is
# bucketed into the CA fuel dictionary via US_FUEL_TO_CA
# (01_setup_constants_and_price_lookups.py), falling back to "Other2" for
# any granular fuel name that doesn't map to a known CA bucket. The variable
# is named `fuel_heat_only` for naming continuity with the rest of the
# pipeline, even though it spans all unit types rather than heat-only units.
fuel_heat_only = fuel_data.copy()
dominant_fuel = (fuel_heat_only.sort_values("ch4_co2e", ascending=False)
                  .drop_duplicates(subset=["facility_id", "unit_name"], keep="first")
                  [["facility_id", "unit_name", "gen_fuel"]])
fuel_by_fac_grp = dominant_fuel.groupby("facility_id")
_us_fac_ids_with_fuel_data = set(fuel_by_fac_grp.groups.keys())

# ── Direct fuel-level emissions lookup for Stage 2 ──────────────────────────
# Stage 2 needs each US-matched facility's emissions attributable to EACH
# fuel it burns, so that fuel PJ = (that fuel's own emissions) / (that fuel's
# own EF) directly -- no facility-total "share" apportionment. UNIT_DATA
# reports CO2 per UNIT (not per fuel); FUEL_DATA reports CH4/N2O per FUEL
# per unit. So:
#   - single-fuel unit (~84% of units in the 2023 data): 100% of
#     the unit's CO2 attributes directly to its one fuel.
#   - multi-fuel unit (~16%): CO2 is apportioned across its fuels in
#     proportion to each fuel's own (CH4+N2O) CO2e -- the only fuel-level
#     signal actually reported -- falling back to an equal split across the
#     unit's fuels if it reports zero CH4/N2O for all of them.
# Unlike `dominant_fuel` above (which keeps only the single highest-CH4 fuel
# per unit for the Stage 3 NAICS-average-share lookup), this keeps EVERY
# fuel a unit burns.
_unit_co2 = unit_data[["facility_id", "unit_name", "co2_t"]].drop_duplicates(
    subset=["facility_id", "unit_name"])
_fh = fuel_heat_only.merge(_unit_co2, on=["facility_id", "unit_name"], how="left")
_fh["co2_t"] = _fh["co2_t"].fillna(0.0)
_fh["_ch4_n2o"] = _fh["ch4_co2e"] + _fh["n2o_co2e"]
_unit_wt_tot  = _fh.groupby(["facility_id", "unit_name"])["_ch4_n2o"].transform("sum")
_unit_n_fuels = _fh.groupby(["facility_id", "unit_name"])["gen_fuel"].transform("count")
_fh["_co2_share"] = np.where(_unit_wt_tot > 0, _fh["_ch4_n2o"] / _unit_wt_tot, 1.0 / _unit_n_fuels)
_fh["fuel_em_t"] = _fh["co2_t"] * _fh["_co2_share"] + _fh["_ch4_n2o"]

_fuel_em_agg = _fh.groupby(["facility_id", "gen_fuel"])["fuel_em_t"].sum().reset_index()
us_fuel_emissions_by_fac = {
    fac_id: dict(zip(g["gen_fuel"], g["fuel_em_t"]))
    for fac_id, g in _fuel_em_agg.groupby("facility_id")
}
del _unit_co2, _fh, _unit_wt_tot, _unit_n_fuels, _fuel_em_agg

# ── Reclassify CA facilities whose matched US facility has NO fuel data ─────
# A CA facility can be MATCHED (NAICS + emissions match) to a US facility
# that nonetheless has no unit-level fuel records in FUEL_DATA at all (i.e.
# the facility never appears in FUEL_DATA, across boiler, process-heater,
# and CHP units alike). Such a facility is NOT treated as US-proxied — there
# is no real US fuel mix to borrow. Instead it's reclassified as unmatched so
# it flows through the CANADA-ONLY model (Stage 3) and gets its fuel use
# derived from CA emission factors + its Applicable/non-Applicable status,
# exactly like any other unmatched Canadian facility.
_no_fuel_data_mask = (
    ghgrp["is_us_matched"] &
    ~ghgrp["US_Facility_ID"].astype(str).isin(_us_fac_ids_with_fuel_data)
)
_n_no_fuel_data = int(_no_fuel_data_mask.sum())
if _n_no_fuel_data > 0:
    ghgrp.loc[_no_fuel_data_mask, "US_Match_Status"] = "MATCHED_NO_FUEL_DATA"
    ghgrp.loc[_no_fuel_data_mask, "is_us_matched"]    = False
    # Keep the standalone match_df (exported later as the "Facility_Match"
    # audit sheet in facility_matching_and_fuel_allocation.xlsx) consistent with ghgrp —
    # otherwise that sheet would still show these facilities as "MATCHED"
    # even though the model treats them as CANADA-ONLY everywhere else.
    _reclassified_ca_ids = set(ghgrp.loc[_no_fuel_data_mask, "facility_id"])
    match_df.loc[match_df["ca_facility_id"].isin(_reclassified_ca_ids), "match_status"] = \
        "MATCHED_NO_FUEL_DATA"
    print(f"  [INFO] {_n_no_fuel_data} CA facilities matched to a US facility with NO fuel data "
          f"(no unit-level records in FUEL_DATA at all) were reclassified from US-PROXY to "
          f"CANADA-ONLY (US_Match_Status = 'MATCHED_NO_FUEL_DATA'). US_Facility_ID is retained "
          f"for reference only; it is not used to derive fuel mix for these facilities.")

# ── Emission-allocated subsectors: bypass US matching ─────────────────────
# Facilities in EMISSION_ALLOCATED_SECTORS (see 01_setup_constants_and_price_
# lookups.py) are not US-proxied even when a US match exists: Stage 3 gives
# them fuel by provincial emissions share. The original match status is kept
# in US_Match_Status_Original for reference.
ghgrp["US_Match_Status_Original"] = ghgrp["US_Match_Status"]
_em_alloc_mask = ghgrp["is_us_matched"] & ghgrp["Sector"].isin(EMISSION_ALLOCATED_SECTORS)
_n_em_alloc = int(_em_alloc_mask.sum())
if _n_em_alloc > 0:
    ghgrp.loc[_em_alloc_mask, "US_Match_Status"] = "EMISSION_ALLOCATED"
    ghgrp.loc[_em_alloc_mask, "is_us_matched"]   = False
    _em_alloc_ids = set(ghgrp.loc[_em_alloc_mask, "facility_id"])
    match_df.loc[match_df["ca_facility_id"].isin(_em_alloc_ids), "match_status"] = "EMISSION_ALLOCATED"
    print(f"  [INFO] {_n_em_alloc} US-matched facilities in {sorted(EMISSION_ALLOCATED_SECTORS)} "
          f"moved to the Canada-only model (US_Match_Status = 'EMISSION_ALLOCATED'); "
          f"fuel is allocated by emissions share.")

print(f"  Facilities flowing into US PROXY MODEL:    {ghgrp['is_us_matched'].sum()}")
print(f"  Facilities flowing into CANADA-ONLY MODEL: {(~ghgrp['is_us_matched']).sum()}")

ghgrp["province"] = ghgrp[prov_col].astype(str).str.upper().str.strip()
ghgrp["sector"]    = ghgrp["Sector"].str.lower().str.strip()

def in_analysis_scope(naics):
    return map_sector_in_scope(naics) is not None

# ═════════════════════════════════════════════════════════════════════════
