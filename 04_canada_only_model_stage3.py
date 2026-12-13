"""
04_canada_only_model.py

STAGE 3 / 3c — Canada-only model for facilities that did NOT match a US proxy:
provincial-reconciled fuel allocation against ECCC energy-balance workbooks, plus
post-hoc redistribution for zero-calculated cells.

CORE LOGIC: the allocation method and the redistribution logic for zero cells —
this determines fuel-use estimates for every Canadian facility that lacks a US
comparator.

This file is one of the 14 stage files (01-10, with 03 and 08 split into a/b
parts, plus the 11_ and 12_ analysis stages). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('03b_us_proxy_model_pricing_execution.py') via exec(), directly
# into THIS module's globals() dict (not runpy.run_path, which would build a
# separate globals dict per stage — that breaks any function defined in an
# earlier stage that reads a name only assigned in a later one, e.g.
# resolve_bp_shares_for_tier() [Stage 2] reading can_bp_lookup [Stage 3], a
# forward reference, valid because Python resolves function globals at
# call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   ANALYSIS_YEARS_CA, BOILER_EFFICIENCY, CA_EMISSION_FACTORS_T_PJ, CA_YEAR, CHEMICALS_ENERGY_FRACTION, Counter, ELECTRODE_EFF, EMISSION_ALLOCATED_SECTORS, FUELS, FUEL_PRICE, GJ_PER_MMBTU, IN_SCOPE_TABLE_MAP, NREL_TEMP_MATCH_LOG, PJ_TO_KW, PJ_TO_MMBTU, PROVINCE_FILES, PROVINCE_TO_ABBR, Path, STEAM_DIST_EFF, TEMP_FUELS, US_FUEL_TO_CA, _CA_GWP_CH4, _CA_GWP_N2O, _CA_NG_CH4_g_m3, _CA_NG_MJ_m3, _CA_NG_N2O_g_m3, _nrel_prefix_match, _print_nonprocess_summary, _print_nrel_fallback_summary, breakeven, ca_naics, ca_naics_col, calculate_electrode_boiler_lcoh_cad_components, calculate_ng_boiler_lcoh_cad_components, compute_boiler_heat_by_fuel_ca, compute_boiler_heat_by_fuel_us, compute_total_boiler_heat_ca, compute_total_boiler_heat_us, em_col, fuel_pj_to_useful_heat, fuel_pj_to_useful_heat_with_bp, ghgrp, match_type, np, nrel_lookup, pd, resolve_bp_shares, resolve_bp_shares_for_tier, us_direct, us_fuel_emissions_by_fac, us_info_lookup, us_naics_lookup
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '03b_us_proxy_model_pricing_execution.py'

_REQUIRED_NAMES = [
    'ANALYSIS_YEARS_CA',
    'ARCHETYPE_TEMP_SHARES',
    'BOILER_EFFICIENCY',
    'CA_EMISSION_FACTORS_T_PJ',
    'CHEMICALS_ENERGY_FRACTION',
    'EMISSION_ALLOCATED_SECTORS',
    'CA_YEAR',
    'Counter',
    'ELECTRODE_EFF',
    'FUELS',
    'FUEL_PRICE',
    'GJ_PER_MMBTU',
    'IN_SCOPE_TABLE_MAP',
    'NREL_TEMP_MATCH_LOG',
    'PJ_TO_KW',
    'PJ_TO_MMBTU',
    'PROVINCE_FILES',
    'PROVINCE_TO_ABBR',
    'Path',
    'STEAM_DIST_EFF',
    'TEMP_FUELS',
    'US_FUEL_TO_CA',
    '_CA_GWP_CH4',
    '_CA_GWP_N2O',
    '_CA_NG_CH4_g_m3',
    '_CA_NG_MJ_m3',
    '_CA_NG_N2O_g_m3',
    '_nrel_prefix_match',
    '_print_nonprocess_summary',
    '_print_nrel_fallback_summary',
    'breakeven',
    'ca_naics',
    'ca_naics_col',
    'calculate_electrode_boiler_lcoh_cad_components',
    'calculate_ng_boiler_lcoh_cad_components',
    'compute_total_boiler_heat_ca',
    'compute_total_boiler_heat_us',
    'compute_boiler_heat_by_fuel_ca',
    'compute_boiler_heat_by_fuel_us',
    'em_col',
    'fuel_pj_to_useful_heat',
    'fuel_pj_to_useful_heat_with_bp',
    'ghgrp',
    'match_type',
    'np',
    'nrel_lookup',
    'pd',
    'resolve_bp_shares',
    'resolve_bp_shares_for_tier',
    'us_direct',
    'us_fuel_emissions_by_fac',
    'us_info_lookup',
    'us_naics_lookup',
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
        f"Auto-chain for 04_canada_only_model.py did not produce required name(s): {_missing}. "
        f"Check 03b_us_proxy_model_pricing_execution.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

# ═════════════════════════════════════════════════════════════════════════
# STAGE 3: CANADA-ONLY MODEL (unmatched facilities)
# ═════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70); print("STAGE 3 - CANADA-ONLY MODEL (unmatched facilities)"); print("=" * 70)

us_with_naics = us_direct[["facility_id", "naics_str"]].copy()

# ── NAICS-average fuel mix for the "no provincial workbook" fallback ───────
# Built from us_fuel_emissions_by_fac (02_data_loading_and_ca_us_matching.py),
# which uses ALL fuels a US unit burns (not just the single highest-CH4 fuel
# dominant_fuel keeps) and weights by each fuel's own reported emissions
# (t CO2e), not raw unit-record counts. This is the same underlying
# fuel-level data used for Stage 2's direct fuel-level PJ calculation, reused
# here as an emissions-weighted "typical industry fuel mix" proxy.
#
# NOTE: as of this dataset, this fallback (Case A / "Distribution_no_workbook"
# below) triggers on 0 province/sector cells, since every in-scope cell has a
# matching CA provincial workbook -- it is a dormant safety net, kept correct
# in case a workbook is ever missing for a future sector/province/year.
_naics_fuel_em_rows = [
    {"facility_id": fac_id, "gen_fuel": gen_fuel, "em_t": em_t}
    for fac_id, fuel_em in us_fuel_emissions_by_fac.items()
    for gen_fuel, em_t in fuel_em.items()
]
_naics_fuel_em = pd.DataFrame(_naics_fuel_em_rows).merge(us_with_naics, on="facility_id", how="left")
_naics_fuel_em = _naics_fuel_em[_naics_fuel_em["naics_str"].notna() & (_naics_fuel_em["em_t"] > 0)]
naics_fuel_totals = _naics_fuel_em.groupby(["naics_str", "gen_fuel"])["em_t"].sum().reset_index()
naics_totals = naics_fuel_totals.groupby("naics_str")["em_t"].transform("sum")
naics_fuel_totals["share"] = naics_fuel_totals["em_t"] / naics_totals
naics_fuel_lookup = {}
for naics, grp in naics_fuel_totals.groupby("naics_str"):
    naics_fuel_lookup[naics] = grp.set_index("gen_fuel")["share"].to_dict()
del _naics_fuel_em_rows, _naics_fuel_em, naics_fuel_totals, naics_totals

def _ca_shares_for_naics(ca_naics):
    raw_shares = naics_fuel_lookup.get(ca_naics) or {"Natural Gas": 1.0}
    ca_shares = {}
    for gen_fuel, share in raw_shares.items():
        bucket = US_FUEL_TO_CA.get(gen_fuel, "Other2")
        ca_shares[bucket] = ca_shares.get(bucket, 0.0) + share
    tot = sum(ca_shares.values())
    return {k: v / tot for k, v in ca_shares.items()} if tot > 0 else {"Natural Gas": 1.0}

unmatched_mask = ~ghgrp["is_us_matched"]

# ─────────────────────────────────────────────────────────────────────────────
# STAGE 3  ―  Provincial-reconciled fuel allocation for UNMATCHED facilities
# ─────────────────────────────────────────────────────────────────────────────
# Subsectors in EMISSION_ALLOCATED_SECTORS (Pulp and Paper, Iron and Steel) are
# handled first and separately: every facility in the cell, whether or not it
# has a US match, receives each fuel's provincial reported PJ in proportion to
# its share of the cell's emissions (method "EmShare_AllFacilities"); Wood Waste
# and Pulping Liquor is instead keyed on reported biomass CO2 ("EmShare_BioCO2").
# The cases below apply to all other subsectors.
#
# For each (province × sector × fuel) cell we:
#
#   CASE A – No workbook available:
#     Each unmatched facility's fuel PJ is derived directly from its reported
#     GHGRP emissions and the Canadian EF for that fuel (no reconciliation).
#
#   CASE B – US-matched fuel ≥ reported total  (remaining_budget ≤ 0):
#     Nothing left for unmatched facilities (they get 0). Matched facilities
#     in the cell are proportionally SCALED DOWN so their sum lands exactly
#     on the reported total, preserving each matched facility's relative
#     fuel mix (borrowed from its own US proxy) while restoring agreement
#     with Canada's reported provincial/sector total for this fuel.
#
#   CASE C – remaining_budget > 0:
#     Step 1: For every Applicable unmatched facility compute its fuel use
#             from Canadian EFs, scaling the facility's total reported
#             emissions by this fuel's provincial-reported ratio first (so
#             we don't assume 100% of the facility's emissions came from
#             just this one fuel):
#               ratio           = fuel_reported_PJ / cell_total_reported_PJ
#               facility_fuel_PJ = emissions_t * ratio / EF   (t CO2e ÷ t CO2e/PJ)
#             Sum these → applicable_ef_total.
#
#     Subcase C1 – (remaining_budget − applicable_ef_total) ≥ 0:
#       Commit the EF-derived values to each Applicable facility, then
#       distribute the leftover (remaining_budget − applicable_ef_total)
#       to non-Applicable facilities only, by their GHGRP emissions share.
#       Method: "Applicable_EF_then_NonApplicable_EmShare"
#
#       If the cell has no non-Applicable unmatched facilities to absorb
#       the leftover (every unmatched facility here is "Applicable"), the
#       leftover is instead distributed back across the Applicable
#       facilities themselves, by their own GHGRP emissions share, on top
#       of their EF-derived value. This ensures the leftover always lands
#       on a real facility row rather than being dropped.
#       Method: "Applicable_EF_then_SelfEmShare"
#
#     Subcase C2 – (remaining_budget − applicable_ef_total) < 0:
#       The Applicable EF total alone exceeds the remaining budget, so we
#       cannot honour the EF-based values without over-running the target.
#       Instead, distribute the full remaining_budget across ALL unmatched
#       facilities (Applicable + non-Applicable) by their GHGRP emissions share.
#       Method: "AllUnmatched_EmShare"
#
# Allocation method recorded in stage3_method_log[(prov, sector, fuel)]:
#   "Applicable_EF_then_NonApplicable_EmShare" – Subcase C1 (normal path)
#   "Applicable_EF_then_SelfEmShare"           – Subcase C1, no non-Applicable
#                                                 facilities to absorb leftover
#   "AllUnmatched_EmShare"                     – Subcase C2 (Applicable EF over-runs)
#   "Zero_no_budget"                           – Case B (US-matched ≥ reported)
#   "Distribution_no_workbook"                 – Case A (workbook missing)
#   "EmShare_AllFacilities"                    – emission-allocated subsectors
#                                                 (Pulp and Paper, Iron and Steel):
#                                                 provincial PJ split by emission share
#   "EmShare_BioCO2"                           – same subsectors, Wood Waste and
#                                                 Pulping Liquor only: split by each
#                                                 facility's reported biomass CO2
#                                                 (bio_co2_t)
#   "EmShare_AllFacilities_FallbackNoBioCO2"   – wood/liquor in a cell where no
#                                                 facility reports biomass CO2:
#                                                 falls back to emission share
# ─────────────────────────────────────────────────────────────────────────────

APPLICABLE_COL = "Emission Factors / Coefficients d'\u00e9mission"
STAGE3_PROV_TOL_PCT = 15.0   # reconciliation tolerance (%)

stage3_method_log = {}
# For Applicable_EF_then_NonApplicable_EmShare cells, store the two
# sub-totals so the reconciliation can verify by calculation:
#   (prov, sector, fuel) → (applicable_ef_total, non_applicable_leftover)
stage3_budget_log = {}

# Province-specific NG emission factors, used by the helper defined below.
_NG_CO2_BY_PROVINCE_G_M3 = {
    "BRITISH COLUMBIA": 1966.0, "ALBERTA": 1962.0, "SASKATCHEWAN": 1920.0,
    "MANITOBA": 1915.0, "ONTARIO": 1921.0, "QUEBEC": 1926.0,
}
def _get_ng_ef_for_province_s3(province_upper):
    co2_g_m3 = _NG_CO2_BY_PROVINCE_G_M3.get(province_upper,
                                              _NG_CO2_BY_PROVINCE_G_M3["ALBERTA"])
    ng_m3_pj = 1e9 / _CA_NG_MJ_m3
    return ((co2_g_m3 + _CA_NG_CH4_g_m3 * _CA_GWP_CH4 + _CA_NG_N2O_g_m3 * _CA_GWP_N2O)
            * ng_m3_pj / 1e6)

# Defined here, immediately after its dependency _get_ng_ef_for_province_s3(),
# because compute_blended_wef_eta_ca() below (used by both the unmatched CA
# breakeven loop right after it and the matched-facility breakeven loop in
# Stage 4) calls it.
def _get_fuel_ef(fuel, province):
    """Return CA emission factor (t CO2e / PJ) for given fuel and province.
    Natural Gas uses province-specific CO2 EF (same source as Stage 3) so that
    Stage 8 MAC baseline emissions are consistent with the Stage 3 fuel allocation.
    All other fuels use the national CA_EMISSION_FACTORS_T_PJ values.
    """
    if fuel == "Natural Gas":
        return _get_ng_ef_for_province_s3(str(province).upper().strip())
    return CA_EMISSION_FACTORS_T_PJ.get(fuel, CA_EMISSION_FACTORS_T_PJ["Natural Gas"])

_s3_year_col_warned = set()
_s3_workbook_cache = {}  # (workbook, sheet) -> raw DataFrame, avoids re-reading
                          # the same agg_*.xlsx sheet from disk on every call
                          # (this function is called once per province/sector
                          # across Stage 3 allocation, Stage 3c, and Stage 4b
                          # reconciliation -- tens of calls per workbook).

def _read_sector_fuels_s3(workbook, sheet, sector_title=None):
    """Read provincial fuel-use table (PJ) for CA_YEAR ― same read logic as
    Stage 1 / 4b.

    The year header row (row 10 in every agg_*.xlsx workbook checked) runs
    2000, 2001, ... up to whatever the most recent year in that workbook is.
    The column matching CA_YEAR is located by searching this header row
    rather than assuming a fixed column index, since a hardcoded index would
    go stale the moment CA_YEAR changes to a year the workbook's column
    layout doesn't match -- e.g. if CA_YEAR were ever bumped to a year
    beyond what these provincial workbooks (StatCan-derived, agg_*.xlsx)
    cover (currently up to 2023). If CA_YEAR isn't present in the header
    row, this falls back to the latest available year at or before CA_YEAR
    and prints an explicit one-time warning per workbook, so a facility-
    data/reconciliation-target year mismatch is visible rather than silent.

    sector_title: if "Chemicals", every non-Electricity fuel's reported PJ
    is scaled by CHEMICALS_ENERGY_FRACTION (0.36) before being returned --
    the provincial workbook reports TOTAL chemicals-sector fossil fuel use
    (feedstock + energy combined), but only the energy-use share is actually
    combusted for process heat, so only that share should ever enter Stage
    3's process-heat fuel allocation (see CHEMICALS_ENERGY_FRACTION in
    01_setup_constants_and_price_lookups.py for the sourcing/rationale).
    Applied HERE (the single shared reader) rather than at each of the three
    call sites, so the discount is automatically consistent across Stage 3
    allocation, Stage 3c, and the Stage 4b reconciliation summary.
    """
    _cache_key = (workbook, sheet)
    df_wb = _s3_workbook_cache.get(_cache_key)
    if df_wb is None:
        df_wb = pd.read_excel(workbook, sheet_name=sheet, header=None)
        _s3_workbook_cache[_cache_key] = df_wb
    year_row = df_wb.iloc[10]
    year_cols = {int(v): i for i, v in year_row.items() if pd.notna(v)
                 and float(v).is_integer() and 1990 <= float(v) <= 2100}
    if CA_YEAR in year_cols:
        col = year_cols[CA_YEAR]
    else:
        available_le = [y for y in year_cols if y <= CA_YEAR]
        fallback_year = max(available_le) if available_le else max(year_cols)
        col = year_cols[fallback_year]
        _warn_key = (workbook, sheet)
        if _warn_key not in _s3_year_col_warned:
            _s3_year_col_warned.add(_warn_key)
            print(f"  [WARNING Stage 3] {workbook}/{sheet}: no column for "
                  f"CA_YEAR={CA_YEAR}; using latest available year "
                  f"{fallback_year} instead (reconciliation target will not "
                  f"match the {CA_YEAR} facility data exactly).")
    vals = pd.to_numeric(df_wb.iloc[14:24, col], errors="coerce").fillna(0)
    sector_fuels = dict(zip(FUELS, vals))
    if sector_title == "Chemicals":
        sector_fuels = {
            f: (v * CHEMICALS_ENERGY_FRACTION if f != "Electricity" else v)
            for f, v in sector_fuels.items()
        }
    return sector_fuels

# ── Province-level baseline electricity use (CA_YEAR) ───────────────────────
# Read from the same aggregate workbooks/tables used above, independently of
# the facility-allocation loop below (which only allocates TEMP_FUELS —
# Electricity is excluded there since it isn't a combustion fuel and that
# loop allocates combustion emissions to individual facilities). Facility-
# level electricity use has no equivalent in the GHGRP/US-proxy data, so
# this province-level total is the only electricity baseline available in
# this pipeline; it is used downstream (07_electrification_and_mac.py,
# Fig24) as the pre-electrification electricity demand to compare against the
# electrification-driven increase. Some (province, sector, year) cells report
# electricity as "n.a." rather than a number; _read_sector_fuels_s3's
# pd.to_numeric(..., errors="coerce") turns those into 0 for that cell, the
# same as any other non-numeric marker (e.g. "X").
CA_PROVINCE_ELECTRICITY_PJ_BASE = {p: 0.0 for p in PROVINCE_FILES}
for _prov_e, _wb_e in PROVINCE_FILES.items():
    if not Path(_wb_e).exists():
        continue
    for _sector_e, _sheet_e in IN_SCOPE_TABLE_MAP.items():
        try:
            _sf_e = _read_sector_fuels_s3(_wb_e, _sheet_e, _sector_e)
        except Exception as _e_elec:
            print(f"  [WARNING Stage 3] {_wb_e}/{_sheet_e}: {_e_elec} "
                  f"— skipping for baseline electricity total")
            continue
        CA_PROVINCE_ELECTRICITY_PJ_BASE[_prov_e] += float(_sf_e.get("Electricity", 0.0) or 0.0)
print(f"  Baseline ({CA_YEAR}) electricity use by province (PJ, in-scope sectors): "
      + str({p: round(v, 2) for p, v in CA_PROVINCE_ELECTRICITY_PJ_BASE.items()}))

def _distrib_by_em_share_s3(df, idx_list, em_col_name, fuel_col, total_pj):
    """Distribute total_pj across idx_list rows by their emissions share."""
    total_em = pd.to_numeric(df.loc[idx_list, em_col_name], errors="coerce").fillna(0).sum()
    if total_em > 0:
        for idx in idx_list:
            em_v = pd.to_numeric(df.loc[idx, em_col_name], errors="coerce")
            em_v = 0.0 if pd.isna(em_v) else float(em_v)
            df.loc[idx, fuel_col] += total_pj * em_v / total_em
    elif len(idx_list) > 0:
        for idx in idx_list:
            df.loc[idx, fuel_col] += total_pj / len(idx_list)

# ── Initialize all unmatched fuel columns to 0 ───────────────────────────────
for _f3_fuel in TEMP_FUELS:
    ghgrp.loc[unmatched_mask, _f3_fuel] = 0.0

_s3_workbook_missing = set()
_s3_zero_budget_cells = []
# Tracks every matched facility whose fuel PJ was scaled down (Case B below,
# and the Stage 3c AllMatched branch), keyed by ghgrp row index -> {fuel:
# scale_factor}. After ALL scaling is done (both the main loop and Stage 3c),
# a Stage 3d pass uses this to also rescale each facility's {fuel}_Low/
# _Medium/_High tier columns and recompute the downstream boiler sizing/LCOH
# columns that Stage 2 (03a/03b) computed from the PRE-scaling fuel PJ, so
# they stay consistent with the scaled fuel totals. See "Stage 3d" below.
_s3_rescale_log = {}
_s3_subcase_c2_cells  = []          # cells where Applicable EF total exceeded budget
_s3_applicable_counts = {}          # (prov, sector) → n_applicable facilities

for prov_name, workbook in PROVINCE_FILES.items():
    # ── Read workbook once per province ──────────────────────────────────────
    workbook_exists = Path(workbook).exists()
    if not workbook_exists:
        _s3_workbook_missing.add(workbook)

    for sector_title, sheet in IN_SCOPE_TABLE_MAP.items():
        sector_lower = sector_title.lower()

        # Facilities in this (province, sector) cell
        cell_mask = (
            (ghgrp["province"] == prov_name) &
            (ghgrp["sector"]   == sector_lower)
        )
        # Unmatched facilities in this cell
        unmatched_cell_mask = cell_mask & unmatched_mask
        # US-matched facilities in this cell
        matched_cell_mask   = cell_mask & ghgrp["is_us_matched"]

        unmatched_grp = ghgrp.loc[unmatched_cell_mask]
        if len(unmatched_grp) == 0:
            continue   # nothing to allocate here

        # ── Provincial reported totals ────────────────────────────────────────
        if workbook_exists:
            try:
                sector_fuels = _read_sector_fuels_s3(workbook, sheet, sector_title)
            except Exception as _e:
                print(f"  [WARNING Stage 3] {workbook}/{sheet}: {_e} – using pure EF fallback")
                sector_fuels = None
        else:
            sector_fuels = None

        # Total reported FOSSIL fuel use (PJ) for this (province, sector) cell
        # — denominator for each fuel's provincial-reported ratio, used below
        # in CASE C to avoid attributing a facility's *entire* reported
        # emissions to a single fuel when computing that fuel's EF-derived
        # fuel use. Excludes Electricity: Electricity is not in TEMP_FUELS
        # (it isn't allocated by this loop and doesn't produce the combustion
        # emissions being apportioned here), so including its reported PJ
        # would dilute every fossil fuel's ratio against a population it
        # isn't actually part of.
        cell_total_reported_pj = (
            sum(v for f, v in sector_fuels.items() if f != "Electricity")
            if sector_fuels is not None else 0.0
        )

        prov_ef = dict(CA_EMISSION_FACTORS_T_PJ)
        prov_ef["Natural Gas"] = _get_ng_ef_for_province_s3(prov_name)

        # ── Applicable vs non-Applicable index lists ─────────────────────────
        applicable_mask_cell = (
            unmatched_cell_mask &
            (ghgrp[APPLICABLE_COL].astype(str).str.strip().str.lower() == "applicable")
        )
        applicable_idx      = ghgrp.index[applicable_mask_cell].tolist()
        non_applicable_idx  = [i for i in ghgrp.index[unmatched_cell_mask].tolist()
                                if i not in set(applicable_idx)]
        all_unmatched_idx   = applicable_idx + non_applicable_idx
        n_applicable        = len(applicable_idx)
        _s3_applicable_counts[(prov_name, sector_title)] = n_applicable

        # ── Emission-allocated subsectors ────────────────────────────────────
        # Every facility in the cell receives each fuel's provincial reported
        # PJ in proportion to its share of the cell's reported emissions (no
        # US proxy, no Applicable-EF step). Wood Waste and Pulping Liquor is
        # keyed on each facility's reported biomass CO2 (bio_co2_t) instead.
        if sector_title in EMISSION_ALLOCATED_SECTORS and sector_fuels is not None:
            _WOOD_FUEL = "Wood Waste and Pulping Liquor"
            _bio_cell_t = (pd.to_numeric(ghgrp.loc[all_unmatched_idx, "bio_co2_t"], errors="coerce")
                           .fillna(0).sum()
                           if "bio_co2_t" in ghgrp.columns else 0.0)
            for fuel in TEMP_FUELS:
                _rep_em = float(sector_fuels.get(fuel, 0.0) or 0.0)
                if fuel == _WOOD_FUEL and _bio_cell_t > 0:
                    # Wood/liquor CO2 is biogenic and absent from em_col, so
                    # allocate by each facility's reported biomass CO2 instead.
                    if _rep_em > 0:
                        _distrib_by_em_share_s3(ghgrp, all_unmatched_idx, "bio_co2_t", fuel, _rep_em)
                    stage3_method_log[(prov_name, sector_title, fuel)] = "EmShare_BioCO2"
                    continue
                if _rep_em > 0:
                    _distrib_by_em_share_s3(ghgrp, all_unmatched_idx, em_col, fuel, _rep_em)
                stage3_method_log[(prov_name, sector_title, fuel)] = (
                    "EmShare_AllFacilities_FallbackNoBioCO2" if fuel == _WOOD_FUEL
                    else "EmShare_AllFacilities")
            continue

        for fuel in TEMP_FUELS:

            # ── US-matched total already assigned for this cell/fuel ───────────
            us_matched_pj = (
                pd.to_numeric(ghgrp.loc[matched_cell_mask, fuel], errors="coerce")
                .fillna(0).sum()
            )

            # ── Reported total (if workbook available) ────────────────────────
            if sector_fuels is not None:
                reported_total = sector_fuels.get(fuel, 0.0)
            else:
                reported_total = None

            # ── CASE A: no workbook  →  pure EF-based fallback ───────────────
            if reported_total is None:
                for idx in all_unmatched_idx:
                    ca_em_t = float(ghgrp.loc[idx, "emissions_t"])
                    shares  = _ca_shares_for_naics(str(ghgrp.loc[idx, "naics_str"]))
                    ef = prov_ef.get(fuel, prov_ef["Natural Gas"])
                    share = shares.get(fuel, 0.0)
                    ghgrp.loc[idx, fuel] = (ca_em_t * share / ef) if ef > 0 else 0.0
                stage3_method_log[(prov_name, sector_title, fuel)] = "Distribution_no_workbook"
                continue

            # ── Remaining budget after US-matched ────────────────────────────
            remaining_budget = reported_total - us_matched_pj

            # ── CASE B: US-matched already ≥ reported  →  zero budget for ──────
            #    unmatched, but SCALE DOWN matched facilities proportionally so
            #    the cell's total lands on the Canadian-reported figure instead
            #    of silently over-reporting. This preserves each matched
            #    facility's relative fuel mix (borrowed from its own US proxy)
            #    while restoring agreement with Canada's own reported
            #    provincial/sector total for this fuel. Unmatched facilities in
            #    this cell still get 0 — by construction, after scaling, matched
            #    facilities alone consume the ENTIRE reported budget, so there
            #    is genuinely nothing left over for them (not an oversight).
            if remaining_budget <= 0:
                matched_idx_cell = ghgrp.index[matched_cell_mask].tolist()
                scale_factor = (reported_total / us_matched_pj) if us_matched_pj > 0 else 1.0
                for _midx in matched_idx_cell:
                    ghgrp.loc[_midx, fuel] = float(ghgrp.loc[_midx, fuel]) * scale_factor
                    if abs(scale_factor - 1.0) > 1e-9:
                        _s3_rescale_log.setdefault(_midx, {})[fuel] = scale_factor
                _s3_zero_budget_cells.append(
                    (prov_name, sector_title, fuel, reported_total, us_matched_pj, scale_factor))
                stage3_method_log[(prov_name, sector_title, fuel)] = "Zero_no_budget"
                continue

            # ── CASE C: remaining_budget > 0 ─────────────────────────────────
            #
            # Step 1: compute EF-based fuel use for each Applicable facility.
            #   facility_fuel_PJ = emissions_t * ratio / EF   (t CO2e ÷ t CO2e / PJ)
            #   where ratio = this fuel's share of the province/sector cell's
            #   total reported fuel use (reported_total / cell_total_reported_pj).
            #   em_t is the facility's TOTAL reported emissions (all fuels), so
            #   dividing it by a single fuel's EF without this ratio would
            #   assume 100% of the facility's emissions came from that one
            #   fuel — repeated for every fuel in TEMP_FUELS. Scaling em_t by
            #   the fuel's provincial-reported ratio first apportions only the
            #   share of emissions plausibly attributable to that fuel.
            ef_for_fuel = prov_ef.get(fuel, prov_ef["Natural Gas"])
            fuel_ratio  = (reported_total / cell_total_reported_pj) if cell_total_reported_pj > 0 else 0.0
            applicable_allocs  = {}   # idx → EF-derived PJ
            applicable_ef_total = 0.0
            for idx in applicable_idx:
                em_t = pd.to_numeric(ghgrp.loc[idx, em_col], errors="coerce")
                em_t = 0.0 if pd.isna(em_t) else float(em_t)
                val  = (em_t * fuel_ratio / ef_for_fuel) if ef_for_fuel > 0 else 0.0
                applicable_allocs[idx] = val
                applicable_ef_total   += val

            leftover = remaining_budget - applicable_ef_total

            if leftover >= 0:
                # ── Subcase C1: Applicable EF fits within budget ──────────────
                #    Assign EF-derived values to Applicable facilities, then
                #    distribute the leftover to non-Applicable facilities by
                #    emissions share. If this cell has no non-Applicable
                #    unmatched facilities (every unmatched facility here is
                #    flagged "Applicable"), there is nothing in
                #    non_applicable_idx to absorb the leftover, so it is
                #    instead distributed across the Applicable facilities
                #    themselves, by their own emissions share, on top of
                #    their EF-derived value — ensuring the full reported
                #    total always lands on a real facility row rather than
                #    being dropped from the facility-level columns while
                #    still balancing in stage3_budget_log.
                for idx, val in applicable_allocs.items():
                    ghgrp.loc[idx, fuel] = val
                if leftover > 0 and non_applicable_idx:
                    _distrib_by_em_share_s3(
                        ghgrp, non_applicable_idx, em_col, fuel, leftover)
                    stage3_method_log[(prov_name, sector_title, fuel)] = (
                        "Applicable_EF_then_NonApplicable_EmShare")
                elif leftover > 0:
                    # No non-Applicable unmatched facilities exist in this
                    # cell — distribute the leftover back across the
                    # Applicable facilities by emissions share instead of
                    # dropping it.
                    _distrib_by_em_share_s3(
                        ghgrp, applicable_idx, em_col, fuel, leftover)
                    stage3_method_log[(prov_name, sector_title, fuel)] = (
                        "Applicable_EF_then_SelfEmShare")
                else:
                    # leftover == 0: nothing extra to distribute.
                    stage3_method_log[(prov_name, sector_title, fuel)] = (
                        "Applicable_EF_then_NonApplicable_EmShare")
                # Store sub-totals for reconciliation verification:
                #   applicable_ef_total = sum of (emissions_t * ratio / EF) for Applicable facilities
                #   leftover            = remaining_budget - applicable_ef_total
                #                      = amount distributed by em-share, either
                #                        to non-Applicable facilities (if any
                #                        exist) or back onto the Applicable
                #                        facilities themselves (fallback above)
                # By construction: applicable_ef_total + leftover = remaining_budget
                #   => us_matched_pj + applicable_ef_total + leftover = reported_total
                # This holds at the facility-row level as well as in the
                # logged sub-totals.
                stage3_budget_log[(prov_name, sector_title, fuel)] = (
                    applicable_ef_total, leftover)
            else:
                # ── Subcase C2: Applicable EF alone exceeds budget ────────────
                #    Distribute the full remaining_budget across ALL unmatched
                #    facilities (Applicable + non-Applicable) by emissions share
                #    so we do not over-run the provincial reported total.
                _s3_subcase_c2_cells.append(
                    (prov_name, sector_title, fuel,
                     reported_total, us_matched_pj, applicable_ef_total))
                _distrib_by_em_share_s3(
                    ghgrp, all_unmatched_idx, em_col, fuel, remaining_budget)
                stage3_method_log[(prov_name, sector_title, fuel)] = (
                    "AllUnmatched_EmShare")

# ── Print summary ─────────────────────────────────────────────────────────────
print(f"  CA fuel PJ (provincial-reconciled) populated for "
      f"{unmatched_mask.sum()} unmatched facilities.")
if _s3_workbook_missing:
    print(f"  [WARNING] Missing workbooks (pure EF fallback used): "
          f"{sorted(_s3_workbook_missing)}")
# ── Method frequency summary ─────────────────────────────────────────────────
_method_counts = Counter(stage3_method_log.values())
print("  Stage 3 allocation method summary:")
print("    Applicable_EF_then_NonApplicable_EmShare")
print("      Subcase C1: Applicable facilities → fuel use from CA EFs (emissions_t * ratio / EF,")
print("                  ratio = fuel's share of provincial/sector reported fuel use);")
print("                  leftover (remaining_budget − applicable_ef_total) distributed")
print("                  to non-Applicable facilities by GHGRP emissions share.")
print("    EmShare_AllFacilities")
print("      Emission-allocated subsectors: every facility gets the provincial reported")
print("                  fuel in proportion to its GHGRP emissions share (no US proxy).")
print("    EmShare_BioCO2")
print("      Emission-allocated subsectors, Wood Waste and Pulping Liquor: provincial")
print("                  reported fuel in proportion to each facility's GHGRP biomass CO2.")
print("    Applicable_EF_then_SelfEmShare")
print("      Subcase C1: same as above, but no non-Applicable unmatched facilities")
print("                  existed in the cell; leftover distributed back across the")
print("                  Applicable facilities themselves by GHGRP emissions share.")
print("    AllUnmatched_EmShare")
print("      Subcase C2: Applicable EF total exceeded remaining budget;")
print("                  full remaining_budget distributed to ALL unmatched by emissions share.")
print("    Zero_no_budget")
print("      Case B:     US-matched fuel >= reported total; all unmatched set to 0.")
print("    Distribution_no_workbook")
print("      Case A:     No provincial workbook; fuel derived from CA EFs for all unmatched.")
for _method, _n in sorted(_method_counts.items()):
    print(f"    {_method:50s}: {_n:4d} cells")


# ── Stage 3c: Post-hoc handling for cells the main loop never visited ────────
# The main Stage 3 loop only processes a (prov, sector, fuel) cell if it has
# at least one *unmatched* facility (`if len(unmatched_grp) == 0: continue`
# skips it immediately). That means two situations produce NO entry in
# stage3_method_log at all, even when Reported_PJ > 0:
#   (a) All facilities in the cell are US-matched, and those matched
#       facilities happen to under-assign fuel relative to the reported
#       provincial total (Calculated_PJ < Reported_PJ, often exactly 0).
#   (b) All facilities in the cell are US-matched and OVER-assign fuel
#       relative to the reported total (Calculated_PJ > Reported_PJ) — the
#       same "known limitation" as the Zero_no_budget case, just never
#       reaching the code that records it, so Alloc_Method is left blank
#       even though the explanation is identical.
#   (c) The cell has no facilities at all in ghgrp (N_Facilities = 0) —
#       cannot be corrected at the facility level; skipped.
#
# This block handles (a) and (b) explicitly:
#   - (a): distribute the shortfall (Reported_PJ − Calculated_PJ) across the
#     cell's facilities by GHGRP emissions share, so the gap is not left
#     unaccounted for.
#   - (b): matched facilities are proportionally SCALED DOWN so their sum
#     lands exactly on the reported total (same treatment as the main loop's
#     Case B), and the cell is explicitly tagged "Zero_no_budget_AllMatched"
#     so Alloc_Method/Note are never blank for a cell that actually has a
#     real, explainable discrepancy.
#
# Cells the main loop DID already process (any existing stage3_method_log
# entry — including genuine Zero_no_budget, where unmatched facilities exist
# but get 0 by design) are left untouched here.
print("\n" + "=" * 70)
print("STAGE 3c - Post-hoc handling for cells with no unmatched facilities")
print("=" * 70)

_s3c_corrected     = 0
_s3c_tagged_zero   = 0
_s3c_skipped       = 0
_S3C_GAP_TOL        = 1e-6   # ignore floating-point noise around 0

for _prov3c, _wb3c in PROVINCE_FILES.items():
    if not Path(_wb3c).exists():
        continue
    for _sector3c_title, _sheet3c in IN_SCOPE_TABLE_MAP.items():
        _sector3c_lower = _sector3c_title.lower()
        _cell_mask3c = (
            (ghgrp["province"] == _prov3c) &
            (ghgrp["sector"]   == _sector3c_lower)
        )
        if not _cell_mask3c.any():
            _s3c_skipped += 1  # case (c): no facilities in ghgrp
            continue

        try:
            _sf3c = _read_sector_fuels_s3(_wb3c, _sheet3c, _sector3c_title)
        except Exception as _e3c:
            print(f"  [WARNING Stage 3c] {_wb3c}/{_sheet3c} ({_sector3c_title}): "
                  f"{_e3c} — skipping post-hoc correction for this cell")
            continue

        _prov3c_ef = dict(CA_EMISSION_FACTORS_T_PJ)
        _prov3c_ef["Natural Gas"] = _get_ng_ef_for_province_s3(_prov3c)

        for _fuel3c in TEMP_FUELS:
            _rep3c = _sf3c.get(_fuel3c, 0.0)
            if _rep3c <= 0:
                continue  # nothing to distribute

            _key3c = (_prov3c, _sector3c_title, _fuel3c)
            if _key3c in stage3_method_log:
                # Already handled by the main Stage 3 loop (Subcase C1/C2,
                # genuine Zero_no_budget, or Distribution_no_workbook) —
                # leave it exactly as the main loop resolved it.
                continue

            # No entry exists → this cell had no unmatched facilities at all,
            # so the main loop's early-continue skipped it without recording
            # anything.
            _calc3c = (
                pd.to_numeric(ghgrp.loc[_cell_mask3c, _fuel3c], errors="coerce")
                .fillna(0).sum()
            )
            _gap3c = _rep3c - _calc3c

            if _gap3c > _S3C_GAP_TOL:
                # US-matched facilities under-assigned relative to the
                # reported total. Distribute the shortfall across the
                # cell's facilities by GHGRP emissions share.
                _idx3c = ghgrp.index[_cell_mask3c].tolist()
                _distrib_by_em_share_s3(ghgrp, _idx3c, em_col, _fuel3c, _gap3c)
                stage3_method_log[_key3c] = (
                    "EmShare_ZeroCalc_Correction" if _calc3c == 0
                    else "EmShare_PartialGap_Correction")
                _s3c_corrected += 1
            else:
                # US-matched facilities alone already meet/exceed the
                # reported total. Every facility in this cell is matched (that
                # is what routed it here — the main loop's early-continue only
                # skips a cell when it has zero unmatched facilities), so scale
                # them all down proportionally to land on the reported total,
                # same treatment as the main loop's Case B. Tag explicitly so
                # Alloc_Method/Note are never silently blank.
                _matched_idx3c = ghgrp.index[_cell_mask3c & ghgrp["is_us_matched"]].tolist()
                _scale3c = (_rep3c / _calc3c) if _calc3c > 0 else 1.0
                for _midx3c in _matched_idx3c:
                    ghgrp.loc[_midx3c, _fuel3c] = float(ghgrp.loc[_midx3c, _fuel3c]) * _scale3c
                    if abs(_scale3c - 1.0) > 1e-9:
                        _s3_rescale_log.setdefault(_midx3c, {})[_fuel3c] = _scale3c
                stage3_method_log[_key3c] = "Zero_no_budget_AllMatched"
                _s3c_tagged_zero += 1

print(f"  Corrected {_s3c_corrected} (prov, sector, fuel) cells with a positive "
      f"gap (Reported > Calculated) and no unmatched facilities to absorb it.")
print(f"  Tagged    {_s3c_tagged_zero} cells as Zero_no_budget_AllMatched "
      f"(US-matched alone already >= reported; matched facilities scaled down to reported total).")
print(f"  Skipped   {_s3c_skipped} cells with no facilities in ghgrp (cannot correct).")

# ── Stage 3d: propagate the scaling back into Stage 2's already-computed ────
# tier columns / boiler sizing / LCOH for every matched facility touched by
# Case B or the Stage 3c AllMatched branch above. This keeps those
# facilities' {fuel}_Low/_Medium/_High/_NonProcess columns, Boiler_Useful_Heat_PJ,
# Boiler_Capacity_kW, and every LCOH/fuel-consumption column derived from
# them consistent with the scaled aggregate fuel total.
print("\n" + "=" * 70)
print("STAGE 3d - Propagating fuel-scaling into Stage 2 sizing/LCOH columns")
print("=" * 70)
_s3d_recomputed = 0
for _idx3d, _fuel_factors in _s3_rescale_log.items():
    for _fuel3d, _factor3d in _fuel_factors.items():
        # _NonProcess is rescaled with the other tiers so that
        # Low + Medium + High + NonProcess still sums to the scaled fuel total.
        for _tier3d in ("Low", "Medium", "High", "NonProcess"):
            _col3d = f"{_fuel3d}_{_tier3d}"
            if _col3d in ghgrp.columns:
                ghgrp.loc[_idx3d, _col3d] = float(ghgrp.loc[_idx3d, _col3d] or 0.0) * _factor3d

    _row3d = ghgrp.loc[_idx3d]
    _us_id3d = str(_row3d["US_Facility_ID"])
    _us_naics3d = us_naics_lookup.get(_us_id3d, str(_row3d["naics_original"]))
    _state3d = us_info_lookup.get(_us_id3d, {}).get("state_raw", "")

    _low3d  = sum(fuel_pj_to_useful_heat(f, float(ghgrp.loc[_idx3d, f"{f}_Low"]    or 0), _us_naics3d, "Low")    for f in TEMP_FUELS)
    _med3d  = sum(fuel_pj_to_useful_heat(f, float(ghgrp.loc[_idx3d, f"{f}_Medium"] or 0), _us_naics3d, "Medium") for f in TEMP_FUELS)
    _high3d = sum(fuel_pj_to_useful_heat(f, float(ghgrp.loc[_idx3d, f"{f}_High"]   or 0), _us_naics3d, "High")   for f in TEMP_FUELS)
    _cap3d  = _low3d * PJ_TO_KW

    _boiler_heat3d    = compute_total_boiler_heat_us(ghgrp.loc[_idx3d])
    _boiler_cap3d      = _boiler_heat3d * PJ_TO_KW

    ghgrp.loc[_idx3d, "Low_Process_Heat_PJ"]    = _low3d
    ghgrp.loc[_idx3d, "Medium_Process_Heat_PJ"] = _med3d
    ghgrp.loc[_idx3d, "High_Process_Heat_PJ"]   = _high3d
    ghgrp.loc[_idx3d, "Low_Process_Heat_kW"]    = _cap3d
    ghgrp.loc[_idx3d, "Boiler_Useful_Heat_PJ"]  = _boiler_heat3d
    ghgrp.loc[_idx3d, "Boiler_Capacity_kW"]     = _boiler_cap3d
    ghgrp.loc[_idx3d, "NG_Boiler_Fuel_Consumed_PJ"] = (
        _boiler_heat3d / (BOILER_EFFICIENCY["Natural Gas"] * STEAM_DIST_EFF) if _boiler_heat3d > 0 else np.nan)
    ghgrp.loc[_idx3d, "Electrode_Boiler_Electricity_Consumed_PJ"] = (
        _boiler_heat3d / ELECTRODE_EFF if _boiler_heat3d > 0 else np.nan)

    if _boiler_cap3d <= 0:
        # Scaling zeroed this facility's boiler heat out entirely (e.g. a
        # Reported_PJ == 0 cell) -- clear the now-meaningless LCOH columns
        # so no pre-scaling values remain.
        for _c3d in ("NG_Boiler_LCOH_CAD_Capital_per_GJ", "NG_Boiler_LCOH_CAD_FixedOM_per_GJ",
                     "NG_Boiler_LCOH_CAD_Variable_per_GJ", "NG_Boiler_LCOH_CAD_per_GJ",
                     "Electrode_Boiler_LCOH_CAD_Capital_per_GJ", "Electrode_Boiler_LCOH_CAD_FixedOM_per_GJ",
                     "Electrode_Boiler_LCOH_CAD_Variable_per_GJ", "Electrode_Boiler_LCOH_CAD_per_GJ"):
            if _c3d in ghgrp.columns:
                ghgrp.loc[_idx3d, _c3d] = np.nan
        _s3d_recomputed += 1
        continue

    # CAD LCOH -- these flow into all downstream analyses (Stages 5-10)
    _province3d = _row3d["province"]
    if _province3d in FUEL_PRICE:
        _ng_cap3d, _ng_fom3d, _ng_var3d = calculate_ng_boiler_lcoh_cad_components(
            compute_boiler_heat_by_fuel_us(ghgrp.loc[_idx3d]), _boiler_cap3d, _province3d)
        _eb_cap3d, _eb_fom3d, _eb_var3d = calculate_electrode_boiler_lcoh_cad_components(_boiler_heat3d, _boiler_cap3d, _province3d)
        ghgrp.loc[_idx3d, "NG_Boiler_LCOH_CAD_Capital_per_GJ"]  = _ng_cap3d / GJ_PER_MMBTU
        ghgrp.loc[_idx3d, "NG_Boiler_LCOH_CAD_FixedOM_per_GJ"]  = _ng_fom3d / GJ_PER_MMBTU
        ghgrp.loc[_idx3d, "NG_Boiler_LCOH_CAD_Variable_per_GJ"] = _ng_var3d / GJ_PER_MMBTU
        ghgrp.loc[_idx3d, "Electrode_Boiler_LCOH_CAD_Capital_per_GJ"]  = _eb_cap3d / GJ_PER_MMBTU
        ghgrp.loc[_idx3d, "Electrode_Boiler_LCOH_CAD_FixedOM_per_GJ"]  = _eb_fom3d / GJ_PER_MMBTU
        ghgrp.loc[_idx3d, "Electrode_Boiler_LCOH_CAD_Variable_per_GJ"] = _eb_var3d / GJ_PER_MMBTU
        ghgrp.loc[_idx3d, "NG_Boiler_LCOH_CAD_per_GJ"] = (
            np.nan if np.isnan(_ng_cap3d) else (_ng_cap3d + _ng_fom3d + _ng_var3d) / GJ_PER_MMBTU)
        ghgrp.loc[_idx3d, "Electrode_Boiler_LCOH_CAD_per_GJ"] = (
            np.nan if np.isnan(_eb_cap3d) else (_eb_cap3d + _eb_fom3d + _eb_var3d) / GJ_PER_MMBTU)
    _s3d_recomputed += 1

print(f"  Recomputed tier columns + boiler sizing + LCOH for {_s3d_recomputed} "
      f"matched facilities whose fuel PJ was scaled in Case B / AllMatched above.")

# 3b. Temperature split: NRCan -> NREL -> sector fallback
FUEL_MAP = {"Coal": "Coal", "Coke": "Coke and Coke Oven Gas", "Coke oven gas": "Coke and Coke Oven Gas",
            "Diesel": "Diesel Fuel Oil, Light Fuel Oil and Kerosene", "Natural gas": "Natural Gas",
            "Oil": "Diesel Fuel Oil, Light Fuel Oil and Kerosene", "Other": "Other2",
            "Pet coke": "Still Gas and Petroleum Coke", "Refinery flue gas": "Other2"}
TEMP_MAP = {"< 200°C": "Low", "200°C - 700°C": "Medium", "> 700°C": "High", "Captive combustion": "Medium"}

can_temp = pd.read_excel("energy-mapping-canada.xlsx")
can_temp = can_temp[can_temp["End user"].astype(str).str.contains("process|boiler", case=False, na=False)].copy()
can_temp = can_temp[can_temp["Temperature level"].isin(["< 200°C", "200°C - 700°C", "> 700°C", "Captive combustion"])].copy()
can_temp["MappedFuel"] = can_temp["Type of fossil fuel"].map(FUEL_MAP)
can_temp["MappedTemp"] = can_temp["Temperature level"].map(TEMP_MAP)
can_temp = can_temp[can_temp["MappedFuel"].notna() & can_temp["MappedTemp"].notna()].copy()
can_temp["NAICS"] = can_temp["NAICS"].astype(str).str.replace(".0", "", regex=False).str.strip()
can_summary = can_temp.groupby(["NAICS", "MappedFuel", "MappedTemp"])["Fossil fuel (PJ)"].sum().reset_index()
fuel_totals = can_summary.groupby(["NAICS", "MappedFuel"])["Fossil fuel (PJ)"].transform("sum")
can_summary["Share"] = np.where(fuel_totals > 0,can_summary["Fossil fuel (PJ)"] / fuel_totals,0.0)
can_lookup = {}
for (naics, fuel), grp in can_summary.groupby(["NAICS", "MappedFuel"]):
    can_lookup[(naics, fuel)] = {row["MappedTemp"]: row["Share"] for _, row in grp.iterrows()}
can_naics = set(k[0] for k in can_lookup.keys())

# Build NRCan boiler/process split lookup — keyed (naics, fuel, temp_tier).
# can_temp is already filtered to "process|boiler" End user rows with valid
# temperature levels.  Within each (NAICS, fuel, temperature tier) group we
# separate "Conventional Boiler Use" from "Process Heating" and compute shares.
# This gives a more granular split than NREL (which aggregates across tiers).
can_bp_lookup = {}   # (naics, fuel, tier) → {"Boiler_Share": x, "Process_Share": y}
for (naics, fuel, tier), grp in can_temp.groupby(["NAICS", "MappedFuel", "MappedTemp"]):
    b = grp.loc[grp["End user"].str.contains("boiler", case=False, na=False),
                "Fossil fuel (PJ)"].sum()
    p = grp.loc[grp["End user"].str.contains("process", case=False, na=False),
                "Fossil fuel (PJ)"].sum()
    tot = b + p
    if tot > 0:
        can_bp_lookup[(naics, fuel, tier)] = {
            "Boiler_Share":  b / tot,
            "Process_Share": p / tot,
        }
print(f"  NRCan boiler/process lookup built: {len(can_bp_lookup)} (NAICS, fuel, tier) entries "
      f"across {len(set(k[0] for k in can_bp_lookup))} NAICS codes.")

CHEMICAL_TEMP_SHARES = {
    "325110": {"Low": 0.17, "Medium": 0.24, "High": 0.59}, "325120": {"Low": 0.12, "Medium": 0.80, "High": 0.08},
    "325180": {"Low": 0.83, "Medium": 0.00, "High": 0.17}, "325199": {"Low": 0.77, "Medium": 0.00, "High": 0.23},
    "325212": {"Low": 1.00, "Medium": 0.00, "High": 0.00}, "325510": {"Low": 0.75, "Medium": 0.00, "High": 0.25},
    "325998": {"Low": 0.73, "Medium": 0.00, "High": 0.27},
}
# Fallback-of-fallback for a Chemicals-sector facility whose specific NAICS
# code has no entry in CHEMICAL_TEMP_SHARES above: the average Low/Medium/
# High share across all seven chemical subsectors in that table, rather
# than defaulting every unmatched chemical facility to the Petrochemicals
# (325110) row specifically. Computed directly from CHEMICAL_TEMP_SHARES
# (not hardcoded) so it can never drift out of sync if that table is edited.
# By construction this still sums to 1.0, since every individual row does.
#
# 325110, 325180, and 325212 are excluded from this average (though kept in
# CHEMICAL_TEMP_SHARES itself above, as a fallback for the rare case where
# a facility's naics_ca and naics_us diverge -- see the two separate
# variables below): each is also present in ARCHETYPE_TEMP_SHARES (checked
# ahead of this table, keyed on naics_us), so including their generic
# estimates in this average would pull the sector-wide fallback used for
# genuinely uncovered Chemicals NAICS toward numbers a NAICS-specific
# archetype-derived figure already covers elsewhere.
_CHEMICAL_TEMP_SHARES_FOR_AVG = {
    k: v for k, v in CHEMICAL_TEMP_SHARES.items() if k not in ARCHETYPE_TEMP_SHARES
}
CHEMICAL_TEMP_SHARES_AVG = {
    _tier: sum(v[_tier] for v in _CHEMICAL_TEMP_SHARES_FOR_AVG.values()) / len(_CHEMICAL_TEMP_SHARES_FOR_AVG)
    for _tier in ["Low", "Medium", "High"]
}
unmatched_naics_set = set()

def _log_nrel_match(naics, source_stage, match_type):
    NREL_TEMP_MATCH_LOG.append({"naics": naics, "source_stage": source_stage, "match_type": match_type})

for idx, row in ghgrp[unmatched_mask].iterrows():
    naics_ca = str(row[ca_naics_col]).split(".")[0].strip()   # Canadian code — for NRCan lookup only
    naics_us = str(row["naics_str"]).split(".")[0].strip()    # crosswalked US-equivalent — for NREL lookups
    sector = row["Sector"]
    shares_map = {f: None for f in TEMP_FUELS}
    # Archetype-covered NAICS (ARCHETYPE_TEMP_SHARES, built from ISAL's archetype_*.py
    # CSV outputs -- see 03a_us_proxy_model_functions.py): the archetype split is
    # used for every fuel for the Low/Medium/High (boiler+process) split, and NRCan / NREL
    # tier splits / sector fallbacks are NOT consulted. The archetypes have no CHP, so NREL's
    # CHP share is carved out first (archetype_shares_with_chp). Keyed on naics_us like the
    # matched path.
    _arch = archetype_shares_with_chp(naics_us)
    if _arch is not None:
        for fuel in TEMP_FUELS:
            shares_map[fuel] = _arch
            _log_nrel_match(naics_us, "Stage3b", "archetype_exact")
    can_key = (None if _arch is not None else
               ("322" if naics_ca.startswith("322") and "322" in can_naics else (naics_ca if naics_ca in can_naics else None)))
    if can_key is not None:
        for fuel in TEMP_FUELS:
            cs = can_lookup.get((can_key, fuel))
            if cs is not None:
                shares_map[fuel] = cs
                _log_nrel_match(naics_us, "Stage3b", "can_lookup_exact")
    # NREL — exact NAICS, then the full 5/4/3/2-digit prefix chain. Checked
    # in full here (rather than stopping at prefix_5) so a genuine NREL
    # match at 4 or 3 digits gets priority over the hand-picked sector
    # fallback below — real data before judgment-call defaults.
    nrel_exact = nrel_lookup.get(naics_us)
    for fuel in TEMP_FUELS:
        if shares_map[fuel] is not None: continue
        if nrel_exact is not None:
            shares_map[fuel] = nrel_exact
            _log_nrel_match(naics_us, "Stage3b", "exact")
        else:
            for plen in (5, 4, 3, 2):
                s = _nrel_prefix_match(naics_us, plen)
                if s is not None:
                    shares_map[fuel] = s
                    _log_nrel_match(naics_us, "Stage3b", f"prefix_{plen}")
                    break
    for fuel in TEMP_FUELS:
        if shares_map[fuel] is not None: continue
        fallback = None
        if sector == "Chemicals":
            fallback = CHEMICAL_TEMP_SHARES.get(naics_ca, CHEMICAL_TEMP_SHARES_AVG)
        elif sector == "Pulp and Paper":
            fallback = {"Low": 0.55, "Medium": 0.40, "High": 0.05}
        elif sector == "Smelting and Refining":
            fallback = ({"Low": 0.75, "Medium": 0.25, "High": 0.00} if fuel == "Natural Gas" else {"Low": 0.00, "Medium": 0.00, "High": 1.00})
        elif sector == "Iron and Steel":
            fallback = {"Low": 0.00, "Medium": 0.40, "High": 0.60}
        elif sector == "Cement":
            fallback = {"Low": 0.05, "Medium": 0.15, "High": 0.80}
        if fallback is not None:
            shares_map[fuel] = fallback
            _log_nrel_match(naics_us, "Stage3b", "sector_fallback")
    for fuel in TEMP_FUELS:
        if shares_map[fuel] is not None: continue
        shares_map[fuel] = {"Low": 0.30, "Medium": 0.45, "High": 0.25}
        unmatched_naics_set.add(naics_us)
        _log_nrel_match(naics_us, "Stage3b", "generic_default")
    for fuel in TEMP_FUELS:
        value = pd.to_numeric(row[fuel], errors="coerce") or 0.0
        sh = shares_map[fuel]
        ghgrp.loc[idx, f"{fuel}_Low"]    = value * sh.get("Low",    0.0)
        ghgrp.loc[idx, f"{fuel}_Medium"] = value * sh.get("Medium", 0.0)
        ghgrp.loc[idx, f"{fuel}_High"]   = value * sh.get("High",   0.0)
        # NRCan (can_lookup), sector fallback, and the generic default are
        # already boiler/process-only (no CHP route exists in those sources),
        # so they sum to 1.0 and .get("NonProcess", 0.0) correctly yields 0.
        # Only NREL-derived shares (exact/prefix match) carry a nonzero
        # NonProcess component, per the CHP handling in _nrel_shares_from_rows.
        ghgrp.loc[idx, f"{fuel}_NonProcess"] = value * sh.get("NonProcess", 0.0)

print(f"  NRCan/NREL/fallback temperature split complete for {unmatched_mask.sum()} unmatched facilities.")
_print_nrel_fallback_summary("Stage3b")
_print_nonprocess_summary(ghgrp[unmatched_mask], "Stage3b")

# 3b (cont). CA prices/params/functions are defined earlier (before Stage 2c)
# so matched facilities can also use them. Referred to here for unmatched LCOH.

for col in ["Low_Process_Heat_PJ", "Low_Process_Heat_kW", "NG_Boiler_LCOH_CAD_per_GJ",
            "Electrode_Boiler_LCOH_CAD_per_GJ", "Medium_Process_Heat_PJ", "High_Process_Heat_PJ",
            "Boiler_Useful_Heat_PJ", "Boiler_Capacity_kW",
            "NG_Boiler_LCOH_CAD_Capital_per_GJ", "NG_Boiler_LCOH_CAD_FixedOM_per_GJ",
            "NG_Boiler_LCOH_CAD_Variable_per_GJ", "Electrode_Boiler_LCOH_CAD_Capital_per_GJ",
            "Electrode_Boiler_LCOH_CAD_FixedOM_per_GJ", "Electrode_Boiler_LCOH_CAD_Variable_per_GJ"]:
    if col not in ghgrp.columns:
        ghgrp[col] = np.nan

for idx, row in ghgrp[unmatched_mask].iterrows():
    naics_str_v  = str(row["naics_str"]).split(".")[0].strip()
    naics_ca_v   = str(row.get(ca_naics_col, "")).split(".")[0].strip()
    province     = row["province"]
    if province not in FUEL_PRICE: continue
    # Resolve boiler/process split per fuel and tier using NRCan-first cascade.
    # Temperature split (_Low/_Medium/_High) is already set by Stage 3b above
    # and is unchanged. The boiler/process split within each tier uses
    # NRCan data where available, falling back to NREL then to the
    # physically-motivated TIER_BP_DEFAULT (Low -> 100% boiler, Medium/High
    # -> 100% process heat).
    def _useful_heat_unmatched(fuel, tier):
        pj = float(row.get(f"{fuel}_{tier}", 0) or 0)
        if pj <= 0:
            return 0.0
        bp = resolve_bp_shares_for_tier(naics_ca_v, naics_str_v, fuel, tier)
        return fuel_pj_to_useful_heat_with_bp(fuel, pj, bp["Boiler_Share"], bp["Process_Share"])
    low_heat  = sum(_useful_heat_unmatched(f, "Low")    for f in TEMP_FUELS)
    med_heat  = sum(_useful_heat_unmatched(f, "Medium") for f in TEMP_FUELS)
    high_heat = sum(_useful_heat_unmatched(f, "High")   for f in TEMP_FUELS)
    capacity_kw = low_heat * PJ_TO_KW
    ghgrp.loc[idx, "Low_Process_Heat_PJ"]    = low_heat
    ghgrp.loc[idx, "Medium_Process_Heat_PJ"] = med_heat
    ghgrp.loc[idx, "High_Process_Heat_PJ"]   = high_heat
    ghgrp.loc[idx, "Low_Process_Heat_kW"]    = capacity_kw

    # LCOH compares a fossil BOILER against an electrode boiler, so size it on
    # boiler-share-only useful heat summed across ALL tiers (not Low-tier
    # combined boiler+process heat) — this picks up Medium/High-tier boiler
    # fuel (e.g. a 300°C industrial steam boiler) that low_heat alone misses.
    boiler_heat_pj = compute_total_boiler_heat_ca(row)
    boiler_capacity_kw = boiler_heat_pj * PJ_TO_KW
    ghgrp.loc[idx, "Boiler_Useful_Heat_PJ"] = boiler_heat_pj
    ghgrp.loc[idx, "Boiler_Capacity_kW"]    = boiler_capacity_kw
    if boiler_capacity_kw <= 0: continue
    ng_cap, ng_fom, ng_var = calculate_ng_boiler_lcoh_cad_components(
        compute_boiler_heat_by_fuel_ca(row), boiler_capacity_kw, province)
    eb_cap, eb_fom, eb_var = calculate_electrode_boiler_lcoh_cad_components(boiler_heat_pj, boiler_capacity_kw, province)
    ghgrp.loc[idx, "NG_Boiler_LCOH_CAD_Capital_per_GJ"]  = ng_cap / GJ_PER_MMBTU
    ghgrp.loc[idx, "NG_Boiler_LCOH_CAD_FixedOM_per_GJ"]  = ng_fom / GJ_PER_MMBTU
    ghgrp.loc[idx, "NG_Boiler_LCOH_CAD_Variable_per_GJ"] = ng_var / GJ_PER_MMBTU
    ghgrp.loc[idx, "Electrode_Boiler_LCOH_CAD_Capital_per_GJ"]  = eb_cap / GJ_PER_MMBTU
    ghgrp.loc[idx, "Electrode_Boiler_LCOH_CAD_FixedOM_per_GJ"]  = eb_fom / GJ_PER_MMBTU
    ghgrp.loc[idx, "Electrode_Boiler_LCOH_CAD_Variable_per_GJ"] = eb_var / GJ_PER_MMBTU
    ghgrp.loc[idx, "NG_Boiler_LCOH_CAD_per_GJ"] = (
        np.nan if np.isnan(ng_cap) else (ng_cap + ng_fom + ng_var) / GJ_PER_MMBTU)
    ghgrp.loc[idx, "Electrode_Boiler_LCOH_CAD_per_GJ"] = (
        np.nan if np.isnan(eb_cap) else (eb_cap + eb_fom + eb_var) / GJ_PER_MMBTU)

print(f"  CAD LCOH computed for {ghgrp.loc[unmatched_mask, 'NG_Boiler_LCOH_CAD_per_GJ'].notna().sum()} unmatched facilities.")

# 3c. CA electrification & breakeven
EF_CURRENT_CSV = "intensity_multiregion_2023_Current_AR6_kgco2e_per_kwh.csv"
EF_NZ_CSV      = "intensity_multiregion_2023_Global_Net_Zero_AR6_kgco2e_per_kwh.csv"
ef_cur = pd.read_csv(EF_CURRENT_CSV)
ef_nz  = pd.read_csv(EF_NZ_CSV)

PROVINCE_TO_ABBR_BY_UPPER = {k.upper(): v for k, v in PROVINCE_TO_ABBR.items()}
PROV_FULL_BY_GHGRP = {"ALBERTA": "Alberta", "BRITISH COLUMBIA": "British Columbia",
                       "MANITOBA": "Manitoba", "ONTARIO": "Ontario",
                       "QUEBEC": "Quebec", "SASKATCHEWAN": "Saskatchewan"}

def get_ca_grid_ef(ef_df, year, province_full):
    abbr   = PROVINCE_TO_ABBR.get(province_full)
    yr_row = ef_df[ef_df["Year"] == year]
    if yr_row.empty:
        yr_row = ef_df.iloc[(ef_df["Year"] - year).abs().argsort()[:1]]
    if abbr and abbr in yr_row.columns:
        return float(yr_row[abbr].values[0])
    print(f"  [WARNING] get_ca_grid_ef: province '{province_full}' "
          f"(abbr='{abbr}') not found in grid EF columns {list(yr_row.columns)}. "
          f"Using national mean.")
    prov_cols = [c for c in yr_row.columns if c != "Year"]
    return float(yr_row[prov_cols].mean(axis=1).values[0])

# Alias used by Stage 8
get_grid_ef = get_ca_grid_ef

def compute_blended_wef_eta_ca(row, province_upper):
    """Return (blended_EF_kg_MMBtu, blended_boiler_efficiency) for CA breakeven.
    Boilers can operate across Low, Medium, and High temperature tiers — e.g.
    industrial steam boilers at 200-500°C fall in the Medium tier.  We therefore
    accumulate only the BOILER SHARE of each tier's fuel (via
    resolve_bp_shares_for_tier, NRCan-first for unmatched CA facilities), rather
    than assuming all boiler fuel is Low-tier only.
    Process heat fuel is excluded because the breakeven compares fossil boiler
    vs electrode boiler specifically.
    Province-specific NG EF used (via _get_fuel_ef) for consistency with the
    Stage 8 MAC baseline. Non-NG fuels use national CA_EMISSION_FACTORS_T_PJ.
    """
    naics_ca = str(row.get(ca_naics_col, "")).split(".")[0].strip()
    naics_us = str(row.get("naics_str",   "")).split(".")[0].strip()
    is_matched = bool(row.get("is_us_matched", False))
    num_ef = num_eta = den = 0.0
    for tier in ("Low", "Medium", "High"):
        for fuel in TEMP_FUELS:
            qty = float(row.get(f"{fuel}_{tier}", 0.0) or 0.0)
            if qty <= 0: continue
            # Resolve bp per-fuel: NRCan lookup is keyed (naics, fuel, tier) so
            # each fuel gets its own boiler/process split; NREL (matched) has no
            # fuel dimension so resolve_bp_shares() is called per (naics, tier).
            if is_matched:
                bp = resolve_bp_shares(naics_us, tier)
            else:
                bp = resolve_bp_shares_for_tier(naics_ca, naics_us, fuel, tier)
            boiler_qty = qty * bp["Boiler_Share"]
            if boiler_qty <= 0: continue
            ef_kg_mmbtu = _get_fuel_ef(fuel, province_upper) * 1000.0 / PJ_TO_MMBTU
            eta = BOILER_EFFICIENCY.get(fuel, 0.70)
            num_ef  += boiler_qty * ef_kg_mmbtu
            num_eta += boiler_qty * eta
            den     += boiler_qty
    if den == 0:
        return _get_fuel_ef("Natural Gas", province_upper) * 1000.0 / PJ_TO_MMBTU, BOILER_EFFICIENCY["Natural Gas"]
    return num_ef / den, num_eta / den

ca_breakeven_rows = []
for idx, row in ghgrp[unmatched_mask].iterrows():
    # Gate: total boiler heat across all tiers (see helper docstring), not
    # Low_Process_Heat_PJ only — a Medium/High-temp-only boiler facility
    # still gets a breakeven row here, since compute_blended_wef_eta_ca()
    # blends boiler fuel/eta across all three tiers.
    total_boiler_heat_pj = compute_total_boiler_heat_ca(row)
    if total_boiler_heat_pj <= 0:
        continue
    capacity_kw = total_boiler_heat_pj * PJ_TO_KW
    province_full = PROV_FULL_BY_GHGRP.get(row["province"])
    if province_full is None:
        continue
    wef_kg_mmbtu, eta_boiler = compute_blended_wef_eta_ca(row, row["province"])
    for scenario, ef_df in [("Current", ef_cur), ("Global_Net_Zero", ef_nz)]:
        for year in ANALYSIS_YEARS_CA:
            ef_grid = get_ca_grid_ef(ef_df, year, province_full)
            # Breakeven: fossil boiler (all tiers, boiler share only) vs. electrode boiler -> ELECTRODE_EFF.
            stage_eff = ELECTRODE_EFF
            bk = breakeven(wef_kg_mmbtu, eta_boiler, ef_grid, stage_eff)
            ca_breakeven_rows.append({"facility_id": row["facility_id"], "province": province_full,
                                       "scenario": scenario, "year": year,
                                       "CA_grid_EF_kg_kWh": round(ef_grid, 5),
                                       "Blended_EF_fuel_kg_per_MMBtu": round(wef_kg_mmbtu, 4),
                                       "Blended_eta_boiler": round(eta_boiler, 4),
                                       "Blended_elec_eff": round(stage_eff, 4),
                                       "Total_Boiler_Heat_PJ": round(total_boiler_heat_pj, 6),
                                       "Boiler_Capacity_kW": round(capacity_kw, 2),
                                       **bk})
ca_breakeven_df = pd.DataFrame(ca_breakeven_rows)
