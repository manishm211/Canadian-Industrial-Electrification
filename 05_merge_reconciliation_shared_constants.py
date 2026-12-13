"""
05_merge_reconciliation_shared_constants.py

STAGE 3d / 4 / 4b + SHARED CONSTANTS — Defines constants shared by Stages
3d-10 (BASE_YEAR, SC_LABELS, gdp_cur/gdp_nz, gdp_scale(), _get_fuel_ef()),
computes scenario/year-specific real-2025-CAD LCOH columns (Stage 3d, using
GDP-scaled boiler heat and AEO-escalated prices), merges US-proxy and
Canada-only results into one facility table, builds sizing_df (the unified
facility table used by every later stage), writes the breakeven, fuel/heat
value and facility-matching/fuel-allocation workbooks, and reconciles
facility-level fuel totals against provincial totals (Stage 4b).

CORE LOGIC: sizing_df construction (the single source of truth downstream) and
the GDP-scaling helper gdp_scale(), since every later stage's facility heat growth
depends on it.

This file is one of the 14 stage files (01-10, with 03 and 08 split into a/b
parts, plus the 11_ and 12_ analysis stages). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('04_canada_only_model.py') via exec(), directly
# into THIS module's globals() dict (not runpy.run_path, which would build a
# separate globals dict per stage — that breaks any function defined in an
# earlier stage that reads a name only assigned in a later one, e.g.
# resolve_bp_shares_for_tier() [Stage 2] reading can_bp_lookup [Stage 3], a
# forward reference, valid because Python resolves function globals at
# call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   ANALYSIS_YEARS_CA, ELECTRODE_EFF, FUELS, FUEL_PRICE, GJ_PER_MMBTU, IN_SCOPE_TABLE_MAP, OUTPUT_DIR, PJ_TO_KW, PROVINCE_FILES, PROVINCE_TO_ABBR_BY_UPPER, PROV_FULL_BY_GHGRP, Path, STAGE3_PROV_TOL_PCT, TABLE_MAP, TEMP_FUELS, _read_sector_fuels_s3, _s3_applicable_counts, breakeven, ca_breakeven_df, ca_naics_col, calculate_electrode_boiler_lcoh_cad, calculate_electrode_boiler_lcoh_cad_components, calculate_ng_boiler_lcoh_cad, calculate_ng_boiler_lcoh_cad_components, chp_scope_df, compute_blended_wef_eta_ca, compute_boiler_heat_by_fuel_ca, compute_total_boiler_heat_ca, ef_cur, ef_nz, get_ca_fuel_price, get_ca_grid_ef, ghgrp, match_df, math, np, other_em_df, pd, plt, prov_col, resolve_bp_shares_for_tier, resolve_bp_shares_meta, s, sheet, stage3_budget_log, stage3_method_log, unmatched_mask, us_breakeven_df, workbook
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '04_canada_only_model.py'

_REQUIRED_NAMES = [
    'ANALYSIS_YEARS_CA',
    'ELECTRODE_EFF',
    'FUELS',
    'FUEL_PRICE',
    'GJ_PER_MMBTU',
    'IN_SCOPE_TABLE_MAP',
    'OUTPUT_DIR',
    'PJ_TO_KW',
    'PROVINCE_FILES',
    'PROVINCE_TO_ABBR_BY_UPPER',
    'PROV_FULL_BY_GHGRP',
    'Path',
    'STAGE3_PROV_TOL_PCT',
    'TABLE_MAP',
    'TEMP_FUELS',
    '_read_sector_fuels_s3',
    '_s3_applicable_counts',
    'breakeven',
    'ca_breakeven_df',
    'ca_naics_col',
    'calculate_electrode_boiler_lcoh_cad',
    'calculate_electrode_boiler_lcoh_cad_components',
    'calculate_ng_boiler_lcoh_cad',
    'calculate_ng_boiler_lcoh_cad_components',
    'chp_scope_df',
    'compute_blended_wef_eta_ca',
    'compute_total_boiler_heat_ca',
    'compute_boiler_heat_by_fuel_ca',
    'compute_boiler_heat_by_fuel_us',
    'fuel_pj_to_useful_heat',
    'fuel_pj_to_useful_heat_with_bp',
    'us_naics_lookup',
    'write_multisheet_workbook',
    'ef_cur',
    'ef_nz',
    'get_ca_fuel_price',
    'get_ca_grid_ef',
    'ghgrp',
    'match_df',
    'math',
    'np',
    'other_em_df',
    'pd',
    'plt',
    'prov_col',
    'resolve_bp_shares_for_tier',
    'resolve_bp_shares_meta',
    's',
    'sheet',
    'stage3_budget_log',
    'stage3_method_log',
    'unmatched_mask',
    'workbook',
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
        f"Auto-chain for 05_merge_reconciliation_shared_constants.py did not produce required name(s): {_missing}. "
        f"Check 04_canada_only_model.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════
# NOTE: the electrode boiler capacity cap filter (removing facilities whose
# implied electrode boiler capacity exceeds 335 MMBtu/hr) is applied at the
# END of this file, AFTER Stage 4b's reconciliation check, not here. Stage
# 4b validates Stage 3's facility-level fuel allocation against the full
# provincial reported totals — those reported totals have no knowledge of
# this later, separate modeling-scope decision, so removing facilities
# before Stage 4b runs would create large spurious "gaps" for any province/
# sector where an excluded facility held a meaningful share of the reported
# total, misreporting a real allocation problem that doesn't exist. See the
# filter itself, at the end of this file, for its full rationale.


# ═════════════════════════════════════════════════════════════════════════
# SHARED CONSTANTS FOR STAGES 3d-10
# Define BASE_YEAR, SC_LABELS, gdp_cur, gdp_nz, gdp_scale() here — before
# Stage 3d below (which needs gdp_scale() directly) — so both the rest of
# this file and every downstream stage can reference them.
# ═════════════════════════════════════════════════════════════════════════
BASE_YEAR = 2023
SC_LABELS = {
    "Current":         "Current Measures",
    "Global_Net_Zero": "Global Net-Zero",
}

# ── Cumulative stage / vintage-year definition (shared across every stage
# that models electrification timing: LCOH in Stage 6, the MAC engine in
# Stage 7/8, load profiles in Stage 8a/9, US-native in Stage 10, and
# sensitivity analysis in Stage 11) ─────────────────────────────────────
# SEQUENTIAL rollout: each heat-temperature tier converts to electricity in
# its own year, and that year is used for ALL of that tier's pricing/
# emissions-factoring for as long as it appears in any stage — a tier does
# NOT get re-priced/re-emissions-factored to a later stage's year just
# because it's carried forward into that stage. Concretely:
#   Stage 1 = Low only,                     Low costed/emissions-factored @ 2030
#   Stage 2 = Low (still @ 2030) + Medium,  Medium costed/emissions-factored @ 2040
#   Stage 3 = Low@2030 + Medium@2040 + High, High costed/emissions-factored @ 2050
# STAGE_LEVELS gives the cumulative set of active tiers per stage;
# LEVEL_YEAR gives each tier's own fixed vintage year, independent of which
# stage it's being reported under.
STAGE_LEVELS = {
    1: ["Low"],
    2: ["Low", "Medium"],
    3: ["Low", "Medium", "High"],
}
LEVEL_YEAR = {"Low": 2030, "Medium": 2040, "High": 2050}
# Convenience: each stage's terminal/latest-active-tier year, for figure
# titles, axis labels, and diagnostic-only price/EF snapshots that need a
# single representative year rather than a per-tier breakdown.
STAGE_TERMINAL_YEAR = {sn: max(LEVEL_YEAR[l] for l in levels) for sn, levels in STAGE_LEVELS.items()}

def _load_macro_raw(path):
    """Read a Macro_Indicators file with no assumptions about header
    position, then locate the real year-header row and the indicator rows
    beneath it. Returns a DataFrame re-indexed with that row as columns."""
    raw = pd.read_excel(path, header=None)

    # Find the row that looks like the year header: first cell is junk/"_"
    # (or blank), and most of the rest of the row are 4-digit year-like
    # numbers (e.g. 2005..2050).
    header_row_idx = None
    for i in range(min(20, len(raw))):  # header should be near the top
        row = raw.iloc[i]
        numeric_year_count = 0
        for v in row[1:]:
            try:
                yr = int(float(v))
                if 1900 <= yr <= 2100:
                    numeric_year_count += 1
            except (ValueError, TypeError):
                continue
        if numeric_year_count >= 10:  # comfortably a year-header row, not a fluke
            header_row_idx = i
            break

    if header_row_idx is None:
        raise ValueError(
            f"_load_macro_raw: could not locate a year-header row in the "
            f"first 20 rows of {path}. First few rows:\n{raw.head(10)}"
        )

    new_header = raw.iloc[header_row_idx]
    body = raw.iloc[header_row_idx + 1:].reset_index(drop=True)
    body.columns = new_header.values
    return body

def _extract_gdp_series(df_or_path):
    """Return a pandas Series indexed by year, extracted from a
    Macro_Indicators file. Accepts either an already-loaded DataFrame
    (any header alignment) or a file path — if a DataFrame is passed and
    its columns don't look like years, it's reloaded headerlessly and the
    real header row is located automatically."""
    if isinstance(df_or_path, str):
        df = _load_macro_raw(df_or_path)
    else:
        df = df_or_path.copy()
        df.columns = [str(c).strip() for c in df.columns]
        # If columns don't look like years (i.e. the "Unnamed: N" case),
        # we don't have the original path here, so the caller must pass
        # the path instead. Raise a clear, actionable error rather than
        # silently failing further down.
        has_year_like_cols = any(
            str(c).replace(".0", "").isdigit() and 1900 <= int(float(c)) <= 2100
            for c in df.columns[1:] if str(c) not in ("nan",)
        )
        if not has_year_like_cols:
            raise ValueError(
                "_extract_gdp_series: DataFrame columns don't look like "
                "years (got Unnamed: N placeholders), which means the "
                "preamble rows were captured as the header. Pass the file "
                "PATH instead of a pre-loaded DataFrame so the real header "
                "row can be located automatically, e.g. "
                "_extract_gdp_series('Macro_Indicators_Current.xlsx')."
            )

    label_col = df.columns[0]
    year_cols = []
    for c in df.columns[1:]:
        try:
            yr = int(float(str(c)))
            if 1900 <= yr <= 2100:
                year_cols.append((c, yr))
        except (ValueError, TypeError):
            continue

    if not year_cols:
        raise ValueError(
            "_extract_gdp_series: could not find year-labeled columns. "
            f"Columns seen: {list(df.columns)}"
        )

    label_series = df[label_col].astype(str)
    gdp_row_mask = label_series.str.contains("Gross Domestic Product", case=False, na=False) \
                 & ~label_series.str.contains("Deflator", case=False, na=False)

    if not gdp_row_mask.any():
        raise ValueError(
            "_extract_gdp_series: no row matching 'Gross Domestic Product' "
            f"(excluding Deflator) found. Labels seen: {label_series.tolist()}"
        )

    gdp_row = df.loc[gdp_row_mask].iloc[0]

    data = {}
    for col, yr in year_cols:
        val = pd.to_numeric(gdp_row[col], errors="coerce")
        if pd.notna(val):
            data[yr] = val

    if not data:
        raise ValueError("_extract_gdp_series: GDP row found but no numeric year values parsed.")

    return pd.Series(data).sort_index()

gdp_cur = _extract_gdp_series("Macro_Indicators_Current.xlsx")
gdp_nz  = _extract_gdp_series("Macro_Indicators_Global_Net_Zero.xlsx")

# ── US GDP series (heat-growth scaling for the US-native MAC) ───────────────
# Source: Macroeconomic_Indicators_Real_Gross_Domestic_Product_USA.csv, billion
# 2012 $. "Counterfactual Baseline case" -> Current scenario; "Low Zero-Carbon
# Technology Cost" -> Net_Zero scenario. Parallels gdp_cur/gdp_nz (Canada):
# used to scale US-native facility heat across MAC stages the same way
# Canadian heat is scaled by gdp_scale() in compute_facility_mac.
_US_GDP_RAW = {
    2025: (22086.08398, 22086.08398), 2026: (22669.73828, 22671.74414),
    2027: (23098.16797, 23099.60742), 2028: (23395.32422, 23397.69727),
    2029: (23757.66797, 23763.56445), 2030: (24183.54492, 24190.41016),
    2031: (24596.78516, 24606.51758), 2032: (25035.38086, 25044.875),
    2033: (25529.19336, 25534.83594), 2034: (26062.33594, 26060.57227),
    2035: (26611.96289, 26603.75781), 2036: (27095.49414, 27079.9375),
    2037: (27565.30273, 27551.36719), 2038: (28031.35938, 28016.14453),
    2039: (28504.9375,  28481.25977), 2040: (28966.25,    28947.25977),
    2041: (29402.88477, 29384.625),   2042: (29856.30078, 29838.83008),
    2043: (30307.93945, 30298.19336), 2044: (30769.50586, 30755.45508),
    2045: (31240.24805, 31228.26758), 2046: (31715.17773, 31692.65039),
    2047: (32175.60938, 32153.49805), 2048: (32641.2168,  32618.94531),
    2049: (33094.78125, 33067.71094), 2050: (33560.51563, 33535.42188),
}
gdp_us_cur = pd.Series({yr: v[0] for yr, v in _US_GDP_RAW.items()}).sort_index()
gdp_us_nz  = pd.Series({yr: v[1] for yr, v in _US_GDP_RAW.items()}).sort_index()
US_BASE_YEAR = 2025  # earliest year available in the US GDP series

# gdp_scale helper
def gdp_scale(gdp_series, base_year, target_year):
    missing = [y for y in [base_year, target_year] if y not in gdp_series.index]
    if missing:
        print(f"  [WARNING] gdp_scale: years {missing} not in GDP series "
              f"(available: {sorted(gdp_series.index.tolist())}). Returning 1.0.")
        return 1.0
    return float(gdp_series.loc[target_year]) / float(gdp_series.loc[base_year])

# Fuel EF helper for Stage 8. Defined in 04_canada_only_model.py,
# right after _get_ng_ef_for_province_s3(), because compute_blended_wef_eta_ca()
# (Stage 3/4 breakeven, called before this point in the pipeline) already
# needs it. See the NOTE there for details. Still available here under the
# same name via the shared pipeline namespace — nothing downstream changes.
# Both matched and unmatched facilities have CAD LCOH in
# NG_Boiler_LCOH_CAD_per_GJ / Electrode_Boiler_LCOH_CAD_per_GJ
# (matched: computed in Stage 2c with CA prices; unmatched: Stage 3b).
# Promote to _final columns uniformly — no currency conversion needed.
ghgrp["NG_Boiler_LCOH_CAD_per_GJ_final"]        = ghgrp["NG_Boiler_LCOH_CAD_per_GJ"]
ghgrp["Electrode_Boiler_LCOH_CAD_per_GJ_final"] = ghgrp["Electrode_Boiler_LCOH_CAD_per_GJ"]
# Same promotion for the capital / fixed O&M / variable component columns,
# so the _final components sum exactly to the _final scalar LCOH above.
for _prefix in ("NG_Boiler_LCOH_CAD_", "Electrode_Boiler_LCOH_CAD_"):
    for _part in ("Capital_per_GJ", "FixedOM_per_GJ", "Variable_per_GJ"):
        ghgrp[f"{_prefix}{_part}_final"] = ghgrp[f"{_prefix}{_part}"]

# ── Stage 3d: Scenario/year-specific LCOH columns (real 2025 CAD) ────────────
# The _final columns above use BASE_YEAR (2023) prices and are used by Stage 5
# figures and Stage 11 cross-country comparison.  Here we add per-scenario,
# per-year LCOH columns using escalated prices (get_ca_fuel_price(): a
# real CA_YEAR (2023)-observed CER level for Natural Gas/Electricity/Oil,
# escalated by a fuel-specific growth ratio (GCAM 6.0 NGFS for Natural
# Gas/Electricity/Oil/Coal, US EIA AEO 2026 otherwise); a hardcoded
# NRCan/EIA-SEDS 2025-CAD base, escalated the same way, for the other 6
# TEMP_FUELS buckets — see get_ca_fuel_price()'s docstring in 03b) so the
# LCOH output is directly comparable to Stage 8 MAC
# outputs (which also use get_ca_fuel_price() for CA facilities, always in
# real 2025 CAD). The fossil-boiler side of both LCOH and MAC costs each
# facility's ACTUAL reported multi-fuel mix (compute_boiler_heat_by_
# fuel_ca(), each fuel priced/efficiency-converted individually) rather
# than assuming every facility's baseline fuel is 100% Natural Gas — CAPEX
# still uses the NG boiler cost curve for every facility regardless (see
# calculate_ng_boiler_lcoh_cad() docstring / README "Known limitations").
# AEO is otherwise the US-side price source (get_us_*_price functions,
# 03a/03b_us_proxy_model_*.py) and is used on the CA side only as the
# escalation ratio for the fuels GCAM does not cover (and for High_ZTC).
#
# Column naming: NG_Boiler_LCOH_CAD_GJ_{scenario}_{year}
#                Electrode_Boiler_LCOH_CAD_GJ_{scenario}_{year}
# Component columns (capital/fixed O&M/variable), needed for the Fig02-style
# stacked bar charts by year/scenario, are written for all three years
# (2030/2040/2050) so the combined 3-year x 2-scenario LCOH grid figure
# (Stage 5) has a full component breakdown at every panel:
#   NG_Boiler_LCOH_CAD_{Capital,FixedOM,Variable}_per_GJ_{scenario}_{year}
#   Electrode_Boiler_LCOH_CAD_{Capital,FixedOM,Variable}_per_GJ_{scenario}_{year}
#
# These columns are written to Facility_LCOH_Combined in the Stage 4c output.
_LCOH_SCENARIO_YEARS = {
    "Current":         [2030, 2040, 2050],
    "Global_Net_Zero": [2030, 2040, 2050],
}
_LCOH_COMPONENT_YEARS = {2030, 2040, 2050}
print("\n" + "=" * 70)
print("STAGE 3d – Scenario/year-specific LCOH columns (real 2025 CAD)")
print("=" * 70)
_LCOH_GDP_SERIES = {"Current": gdp_cur, "Global_Net_Zero": gdp_nz}
for _sc_lcoh, _years_lcoh in _LCOH_SCENARIO_YEARS.items():
    _gdp_series_lcoh = _LCOH_GDP_SERIES[_sc_lcoh]
    for _yr_lcoh in _years_lcoh:
        _ng_col  = f"NG_Boiler_LCOH_CAD_GJ_{_sc_lcoh}_{_yr_lcoh}"
        _eb_col  = f"Electrode_Boiler_LCOH_CAD_GJ_{_sc_lcoh}_{_yr_lcoh}"
        ghgrp[_ng_col] = np.nan
        ghgrp[_eb_col] = np.nan
        # GDP-scale the same all-tiers boiler heat used at the base year, so
        # the electrode boiler is sized to electrify the (grown) 2030/2040/
        # 2050 boiler load, not the frozen base-year load re-priced at a
        # future year's fuel/electricity prices. Capacity scales with heat
        # (capacity_kw = heat_pj * PJ_TO_KW), so both are scaled by the same
        # factor to keep that relationship intact for _scale_cost()'s
        # economies-of-scale capital-cost curve.
        _gdp_scale_lcoh = gdp_scale(_gdp_series_lcoh, BASE_YEAR, _yr_lcoh)
        _want_components = _yr_lcoh in _LCOH_COMPONENT_YEARS
        if _want_components:
            _ng_comp_cols = {p: f"NG_Boiler_LCOH_CAD_{p}_per_GJ_{_sc_lcoh}_{_yr_lcoh}"
                              for p in ("Capital", "FixedOM", "Variable")}
            _eb_comp_cols = {p: f"Electrode_Boiler_LCOH_CAD_{p}_per_GJ_{_sc_lcoh}_{_yr_lcoh}"
                              for p in ("Capital", "FixedOM", "Variable")}
            for _c in list(_ng_comp_cols.values()) + list(_eb_comp_cols.values()):
                ghgrp[_c] = np.nan
        for _idx_lcoh, _row_lcoh in ghgrp.iterrows():
            _prov_lcoh = str(_row_lcoh.get("province", "")).upper().strip()
            if _prov_lcoh not in FUEL_PRICE:
                continue
            # Size on boiler-share-only useful heat across ALL tiers (set above
            # in the matched/unmatched LCOH blocks), not Low-tier-only heat —
            # so escalated-price LCOH stays consistent with the base-year LCOH.
            # Both heat and capacity are GDP-scaled to this year/scenario
            # (see _gdp_scale_lcoh above).
            _cap_kw_lcoh  = float(_row_lcoh.get("Boiler_Capacity_kW",   0) or 0) * _gdp_scale_lcoh
            # Real per-facility fuel mix (not a 100%-Natural-Gas assumption)
            # for the fuel/opex side; CAPEX stays on the NG boiler cost curve
            # regardless (see calculate_ng_boiler_lcoh_cad() docstring).
            _heat_by_fuel_lcoh = {f: v * _gdp_scale_lcoh for f, v in
                                   compute_boiler_heat_by_fuel_ca(_row_lcoh).items()}
            _heat_pj_lcoh = sum(_heat_by_fuel_lcoh.values())
            if _cap_kw_lcoh <= 0 or _heat_pj_lcoh <= 0:
                continue
            # Escalated prices — still in real 2025 CAD (CA_YEAR's CER-observed
            # level grown by AEO's own real-dollar growth ratio -- see
            # get_ca_fuel_price() in 03b)
            _eb_price_sc  = get_ca_fuel_price(_prov_lcoh, "Electricity",  _sc_lcoh, _yr_lcoh)
            _ng_lcoh_sc   = calculate_ng_boiler_lcoh_cad(
                _heat_by_fuel_lcoh, _cap_kw_lcoh, _prov_lcoh, scenario=_sc_lcoh, year=_yr_lcoh)
            _eb_lcoh_sc   = calculate_electrode_boiler_lcoh_cad(
                _heat_pj_lcoh, _cap_kw_lcoh, _prov_lcoh, elec_price_override=_eb_price_sc)
            ghgrp.loc[_idx_lcoh, _ng_col] = (
                _ng_lcoh_sc / GJ_PER_MMBTU if not np.isnan(_ng_lcoh_sc) else np.nan)
            ghgrp.loc[_idx_lcoh, _eb_col] = (
                _eb_lcoh_sc / GJ_PER_MMBTU if not np.isnan(_eb_lcoh_sc) else np.nan)
            if _want_components:
                _ng_cap_sc, _ng_fom_sc, _ng_var_sc = calculate_ng_boiler_lcoh_cad_components(
                    _heat_by_fuel_lcoh, _cap_kw_lcoh, _prov_lcoh, scenario=_sc_lcoh, year=_yr_lcoh)
                _eb_cap_sc, _eb_fom_sc, _eb_var_sc = calculate_electrode_boiler_lcoh_cad_components(
                    _heat_pj_lcoh, _cap_kw_lcoh, _prov_lcoh, elec_price_override=_eb_price_sc)
                for _part, _val in (("Capital", _ng_cap_sc), ("FixedOM", _ng_fom_sc), ("Variable", _ng_var_sc)):
                    ghgrp.loc[_idx_lcoh, _ng_comp_cols[_part]] = (
                        _val / GJ_PER_MMBTU if not np.isnan(_val) else np.nan)
                for _part, _val in (("Capital", _eb_cap_sc), ("FixedOM", _eb_fom_sc), ("Variable", _eb_var_sc)):
                    ghgrp.loc[_idx_lcoh, _eb_comp_cols[_part]] = (
                        _val / GJ_PER_MMBTU if not np.isnan(_val) else np.nan)
        _n_ng = ghgrp[_ng_col].notna().sum()
        print(f"  [{_sc_lcoh} {_yr_lcoh}] GDP scale from {BASE_YEAR}: {_gdp_scale_lcoh:.4f} | "
              f"NG LCOH: {_n_ng} facilities | "
              f"EB LCOH: {ghgrp[_eb_col].notna().sum()} facilities")
ghgrp["LCOH_Source"] = np.where(
    ghgrp["is_us_matched"],
    "US_PROXY_FUEL_CA_ECONOMICS",   # US fuel PJ + temp split, CA prices/tax
    "CANADA_ONLY",                  # fully CA-derived (Stage 3 allocation below)
)

# ── Stamp each unmatched facility with its Stage 3 allocation method ──────────
# Build a (province, sector) → method lookup from stage3_method_log (using
# Natural Gas as the representative fuel since it dominates most cells).
def _s3_method_for_row(row):
    prov   = str(row.get("province", "")).upper().strip()
    sector = str(row.get("Sector",   "")).strip()
    key_ng = (prov, sector, "Natural Gas")
    return stage3_method_log.get(key_ng, "Distribution_no_workbook")

ghgrp["Stage3_Alloc_Method"] = ""
ghgrp.loc[unmatched_mask, "Stage3_Alloc_Method"] = ghgrp.loc[unmatched_mask].apply(
    _s3_method_for_row, axis=1)
ghgrp.loc[ghgrp["is_us_matched"], "Stage3_Alloc_Method"] = "US_PROXY"

# ── Breakeven for matched facilities: CA grid EF + CA fuel EFs ────────────
# compute_blended_wef_eta_ca() uses _get_fuel_ef() for all fuels, which
# applies province-specific NG EFs (consistent with Stage 3 allocation and
# Stage 8 MAC baseline). Non-NG fuels use national CA_EMISSION_FACTORS_T_PJ.
# The fuel PJ columns hold CA-bucket values for both matched and unmatched
# rows so CA EFs are the correct emission intensity.
matched_ca_breakeven_rows = []
for idx, row in ghgrp[ghgrp["is_us_matched"]].iterrows():
    # Broadened gate: total boiler heat across all tiers, not Low_Process_Heat_PJ
    # only — see compute_total_boiler_heat_ca() docstring.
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
            ef_grid = get_ca_grid_ef(ef_df, year, province_full)  # CA grid EF
            # Breakeven: fossil boiler (all tiers, boiler share only) vs. electrode boiler -> ELECTRODE_EFF.
            stage_eff = ELECTRODE_EFF
            bk = breakeven(wef_kg_mmbtu, eta_boiler, ef_grid, stage_eff)
            matched_ca_breakeven_rows.append({
                "facility_id": row["facility_id"], "province": province_full,
                "scenario": scenario, "year": year,
                "CA_grid_EF_kg_kWh": round(ef_grid, 5),
                "Blended_EF_fuel_kg_per_MMBtu": round(wef_kg_mmbtu, 4),
                "Blended_eta_boiler":           round(eta_boiler, 4),
                "Blended_elec_eff":             round(stage_eff, 4),
                "Total_Boiler_Heat_PJ":         round(total_boiler_heat_pj, 6),
                "Boiler_Capacity_kW":           round(capacity_kw, 2),
                **bk})
matched_ca_breakeven_df = pd.DataFrame(matched_ca_breakeven_rows)

all_ca_breakeven_df = pd.concat([ca_breakeven_df, matched_ca_breakeven_df], ignore_index=True, sort=False)

# Base year (2023) LCOH columns + scenario/year LCOH columns from Stage 3d.
# The _final columns use BASE_YEAR (2023) prices; the scenario/year
# columns use escalated prices (still real 2025 CAD) for comparison
# with Stage 8 MAC.
_scenario_lcoh_cols = sorted(
    [c for c in ghgrp.columns
     if c.startswith("NG_Boiler_LCOH_CAD_GJ_") or
        c.startswith("Electrode_Boiler_LCOH_CAD_GJ_")])
out_cols = ["facility_id", prov_col, ca_naics_col, "Sector", "US_Match_Status",
            "US_Facility_ID", "Stage3_Alloc_Method", "LCOH_Source",
            "Low_Process_Heat_PJ",
            "Medium_Process_Heat_PJ", "High_Process_Heat_PJ",
            "Boiler_Useful_Heat_PJ", "Boiler_Capacity_kW",
            "NG_Boiler_LCOH_CAD_per_GJ_final", "Electrode_Boiler_LCOH_CAD_per_GJ_final"
            ] + _scenario_lcoh_cols
out_cols = [c for c in out_cols if c in ghgrp.columns]
# Written to lcoh_results.xlsx (sheet Facility_LCOH_Combined) in Stage 5,
# alongside the Fig02 / Fig03 LCOH tables.
lcoh_facility_df = ghgrp[out_cols].copy()

# ── NAICS boiler/process split reference sheet ───────────────────────────
# Shows every CA facility's resolved boiler/process split per temperature
# tier.  For MATCHED facilities: NREL only (US NAICS, tier-aware).
# For UNMATCHED facilities: NRCan-first per tier, then NREL (tier-aware),
# then NREL NAICS-level, then tier-default (100% boiler [Low] / 100%
# process [Medium, High]).
# bp_source_* columns indicate which dataset supplied the split per tier.
_bp_ref_rows = []
for _idx_bp, _row_bp in ghgrp.iterrows():
    _naics_us_bp = str(_row_bp.get("naics_str", _row_bp.get("naics_original", ""))).split(".")[0].strip()
    _naics_ca_bp = str(_row_bp.get(ca_naics_col, "")).split(".")[0].strip()
    _matched_bp  = bool(_row_bp.get("is_us_matched", False))
    _row_out = {
        "facility_id":    _row_bp.get("facility_id", ""),
        "Province":       _row_bp.get("province", ""),
        "Sector":         _row_bp.get("Sector", ""),
        "US_Match_Status": _row_bp.get("US_Match_Status", ""),
        "CA_NAICS":       _naics_ca_bp,
        "US_NAICS":       _naics_us_bp,
    }
    if _matched_bp:
        # Matched: NREL tier-aware split (US NAICS)
        for _tier_bp in ("Low", "Medium", "High"):
            _meta_bp = resolve_bp_shares_meta(_naics_us_bp, _tier_bp)
            _row_out[f"Boiler_Share_{_tier_bp}"]  = round(_meta_bp["Boiler_Share"],  4)
            _row_out[f"Process_Share_{_tier_bp}"] = round(_meta_bp["Process_Share"], 4)
            _row_out[f"bp_source_{_tier_bp}"]     = (_meta_bp["match_type"] if str(_meta_bp["match_type"]).startswith("archetype")
                                                     else f"NREL_{_meta_bp['match_type']}")
    else:
        # Unmatched: NRCan-first per tier
        for _tier_bp in ("Low", "Medium", "High"):
            # Use a representative fuel (Natural Gas) for the lookup key
            # since NRCan can_bp_lookup is per (naics, fuel, tier).
            # We show the NG-based split; Stage 3b and Stage 6 resolve
            # per-fuel individually.
            _bp_ng = resolve_bp_shares_for_tier(_naics_ca_bp, _naics_us_bp, "Natural Gas", _tier_bp)
            _row_out[f"Boiler_Share_{_tier_bp}"]  = round(_bp_ng["Boiler_Share"],  4)
            _row_out[f"Process_Share_{_tier_bp}"] = round(_bp_ng["Process_Share"], 4)
            _row_out[f"bp_source_{_tier_bp}"]     = _bp_ng["bp_source"]
    _bp_ref_rows.append(_row_out)
_bp_ref_df = pd.DataFrame(_bp_ref_rows)

# Source-quality breakdown across all Low/Med/High tier-slots.  Distinguishes
# tier-SPECIFIC NREL matches (the data we actually want) from NAICS-level
# NREL matches blended across all three temperature tiers (a coarser,
# second-best match — "alltier"), from NRCan (CA-specific, already
# tier-specific by construction), from the true no-data tier-default
# fallback (100% boiler for Low, 100% process for Medium/High).
def _bp_source_count(predicate):
    return sum(
        _bp_ref_df.get(f"bp_source_{t}", pd.Series(dtype=str)).fillna("").map(predicate).sum()
        for t in ("Low", "Medium", "High"))
_bp_arch_n       = _bp_source_count(lambda s: s.startswith("archetype"))
_bp_nrcan_n      = _bp_source_count(lambda s: s.startswith("NRCan"))
_bp_nrel_tier_n  = _bp_source_count(lambda s: ("NREL" in s) and ("alltier" not in s) and ("fallback" not in s))
_bp_nrel_all_n   = _bp_source_count(lambda s: "alltier" in s)
_bp_fallback_n   = _bp_source_count(lambda s: ("fallback" in s) or (s == "fallback_50_50"))
_bp_total_slots  = _bp_arch_n + _bp_nrcan_n + _bp_nrel_tier_n + _bp_nrel_all_n + _bp_fallback_n
print(f"  NAICS boiler/process split ({_bp_total_slots} tier-slots across all facilities):")
print(f"    {_bp_arch_n} from ISAL archetypes (tier-specific, US NAICS; no NRCan/NREL used)")
print(f"    {_bp_nrcan_n} from NRCan (tier-specific, CA NAICS)")
print(f"    {_bp_nrel_tier_n} from NREL (tier-specific, US NAICS)")
print(f"    {_bp_nrel_all_n} from NREL (NAICS-level, blended across tiers — coarser match)")
print(f"    {_bp_fallback_n} on tier-default fallback "
      f"(100% boiler [Low] / 100% process [Med,High] — no NRCan/NREL match at any prefix length)")

# ── Detailed per-facility fuel allocation report ──────────────────────────
alloc_report_cols = (
    ["facility_id", prov_col, ca_naics_col, "Sector",
     "US_Match_Status", "US_Facility_ID", "Stage3_Alloc_Method"]
    + [c for c in TEMP_FUELS if c in ghgrp.columns]
    + [c for c in ghgrp.columns if c in ("emissions_t", "bio_co2_t")]
)
alloc_report_cols = [c for c in alloc_report_cols if c in ghgrp.columns]
fuel_alloc_report_df = ghgrp[alloc_report_cols].copy()

# ── Provincial reconciliation summary for Stage 3 cells ──────────────────
s3_recon_rows = []
for (prov_r, sector_r, fuel_r), method_r in stage3_method_log.items():
    cell_mask_r = (
        (ghgrp["province"] == prov_r) &
        (ghgrp["sector"]   == sector_r.lower())
    )
    us_matched_pj_r = (
        pd.to_numeric(ghgrp.loc[cell_mask_r & ghgrp["is_us_matched"], fuel_r],
                      errors="coerce").fillna(0).sum()
    )
    unmatched_pj_r = (
        pd.to_numeric(ghgrp.loc[cell_mask_r & unmatched_mask, fuel_r],
                      errors="coerce").fillna(0).sum()
    )
    total_calc_r = us_matched_pj_r + unmatched_pj_r
    # try to get reported total
    _wb_r = PROVINCE_FILES.get(prov_r)
    _sheet_r = TABLE_MAP.get(sector_r)
    reported_r = np.nan
    if _wb_r and _sheet_r and Path(_wb_r).exists():
        try:
            _sf_r = _read_sector_fuels_s3(_wb_r, _sheet_r, sector_r)
            reported_r = _sf_r.get(fuel_r, np.nan)
        except Exception as _e_r:
            print(f"  [WARNING Stage 4b] {_wb_r}/{_sheet_r} ({sector_r}): "
                  f"{_e_r} — Reported_PJ left as NaN for this row")
    # For Applicable_EF_then_NonApplicable_EmShare / Applicable_EF_then_SelfEmShare
    # (Subcase C1) the full remaining budget is always accounted for by
    # construction:
    #   applicable_ef_total + leftover = remaining_budget
    #   => us_matched_pj + applicable_ef_total + leftover = reported_total
    # By construction, leftover is always written to a facility row
    # (either non-Applicable facilities, or back onto Applicable
    # facilities if none exist), so the row-level sum should already
    # match. Recompute from the logged sub-totals as a belt-and-suspenders
    # check rather than relying purely on the row-level sum.
    if method_r in (
        "Applicable_EF_then_NonApplicable_EmShare",
        "Applicable_EF_then_SelfEmShare",
    ):
        _budget_r = stage3_budget_log.get((prov_r, sector_r, fuel_r))
        if _budget_r is not None:
            _ef_total_r, _leftover_r = _budget_r
            total_calc_r = us_matched_pj_r + _ef_total_r + _leftover_r
    pct_diff_r = (
        100.0 * abs(total_calc_r - reported_r) / reported_r
        if (not np.isnan(reported_r) and reported_r > 0) else np.nan
    )
    s3_recon_rows.append({
        "Province":          prov_r,
        "Sector":            sector_r,
        "Fuel":              fuel_r,
        "Allocation_Method": method_r,
        "Reported_PJ":       round(reported_r, 6) if not np.isnan(reported_r) else np.nan,
        "US_Matched_PJ":     round(us_matched_pj_r, 6),
        "Unmatched_PJ":      round(unmatched_pj_r, 6),
        "Total_Calc_PJ":     round(total_calc_r, 6),
        "Pct_Diff":          round(pct_diff_r, 2) if not np.isnan(pct_diff_r) else np.nan,
        "Within_15pct":      (abs(pct_diff_r) <= STAGE3_PROV_TOL_PCT
                              if not np.isnan(pct_diff_r) else None),
        "N_Applicable_Unmatched": _s3_applicable_counts.get((prov_r, sector_r), np.nan),
    })
s3_recon_df = pd.DataFrame(s3_recon_rows)
print(f"  Stage3_Provincial_Recon sheet: {len(s3_recon_df)} rows written.")

# ── Breakeven workbook ───────────────────────────────────────────────────────
# Facility-level breakeven grid EF: every Canadian facility on its own
# provincial grid (the margin heatmap and the Stage 3 breakeven tables read
# the same rows).
write_multisheet_workbook(OUTPUT_DIR / "facility_breakeven_results.xlsx", [
    ("Facility_Breakeven_CA_EF", all_ca_breakeven_df,
     "Breakeven grid emission factor for every Canadian facility on its own provincial grid (all scenarios and years)"),
])
print("  Saved: facility_breakeven_results.xlsx")

# ── Per-facility, per-fuel fuel and useful-heat values ───────────────────────
# One row per facility x fuel: the fuel allocated to the facility (PJ), its split
# by temperature tier (Low <200 C / Medium 200-700 C / High >700 C / non-process
# CHP), and the useful heat that fuel delivers in each tier. Useful heat uses the
# same boiler/process split and efficiencies as the LCOH / MAC stages
# (fuel_pj_to_useful_heat*), so the per-fuel values sum exactly to each
# facility's Low/Medium/High_Process_Heat_PJ and Boiler_Useful_Heat_PJ.
def _num0(_v):
    _v = pd.to_numeric(_v, errors="coerce")
    return 0.0 if pd.isna(_v) else float(_v)

_fh_rows = []
for _, _r_fh in ghgrp.iterrows():
    _matched_fh = bool(_r_fh.get("is_us_matched", False))
    _naics_ca_fh = str(_r_fh.get(ca_naics_col, "")).split(".")[0].strip()
    _naics_us_fh = str(_r_fh.get("naics_str", "")).split(".")[0].strip()
    if _matched_fh:
        _heat_naics_fh = us_naics_lookup.get(str(_r_fh["US_Facility_ID"]), str(_r_fh["naics_original"]))
        _boiler_by_fuel_fh = compute_boiler_heat_by_fuel_us(_r_fh)
    else:
        _boiler_by_fuel_fh = compute_boiler_heat_by_fuel_ca(_r_fh)
    for _fuel_fh in TEMP_FUELS:
        _heat_fh = {}
        for _tier_fh in ("Low", "Medium", "High"):
            _pj_fh = _num0(_r_fh.get(f"{_fuel_fh}_{_tier_fh}"))
            if _matched_fh:
                _heat_fh[_tier_fh] = fuel_pj_to_useful_heat(_fuel_fh, _pj_fh, _heat_naics_fh, _tier_fh)
            elif _pj_fh > 0:
                _bp_fh = resolve_bp_shares_for_tier(_naics_ca_fh, _naics_us_fh, _fuel_fh, _tier_fh)
                _heat_fh[_tier_fh] = fuel_pj_to_useful_heat_with_bp(
                    _fuel_fh, _pj_fh, _bp_fh["Boiler_Share"], _bp_fh["Process_Share"])
            else:
                _heat_fh[_tier_fh] = 0.0
        _fh_rows.append({
            "facility_id":      _r_fh["facility_id"],
            "Province":         _r_fh.get(prov_col, ""),
            "CA_NAICS":         _naics_ca_fh,
            "Sector":           _r_fh.get("Sector", ""),
            "US_Match_Status":  _r_fh.get("US_Match_Status", ""),
            "US_Facility_ID":   _r_fh.get("US_Facility_ID", ""),
            "Fuel":             _fuel_fh,
            "Fuel_Total_PJ":       _num0(_r_fh.get(_fuel_fh)),
            "Fuel_Low_PJ":         _num0(_r_fh.get(f"{_fuel_fh}_Low")),
            "Fuel_Medium_PJ":      _num0(_r_fh.get(f"{_fuel_fh}_Medium")),
            "Fuel_High_PJ":        _num0(_r_fh.get(f"{_fuel_fh}_High")),
            "Fuel_NonProcess_PJ":  _num0(_r_fh.get(f"{_fuel_fh}_NonProcess")),
            "Tier_Sum_Minus_Total_PJ": (
                _num0(_r_fh.get(f"{_fuel_fh}_Low")) + _num0(_r_fh.get(f"{_fuel_fh}_Medium"))
                + _num0(_r_fh.get(f"{_fuel_fh}_High")) + _num0(_r_fh.get(f"{_fuel_fh}_NonProcess"))
                - _num0(_r_fh.get(_fuel_fh))),
            "Useful_Heat_Low_PJ":     _heat_fh["Low"],
            "Useful_Heat_Medium_PJ":  _heat_fh["Medium"],
            "Useful_Heat_High_PJ":    _heat_fh["High"],
            "Useful_Heat_AllTiers_PJ": _heat_fh["Low"] + _heat_fh["Medium"] + _heat_fh["High"],
            "Boiler_Useful_Heat_PJ":  _boiler_by_fuel_fh.get(_fuel_fh, 0.0),
        })
fuel_heat_by_fuel_df = pd.DataFrame(_fh_rows)

_fh_summary_cols = (
    ["facility_id", prov_col, ca_naics_col, "Sector", "US_Match_Status", "US_Facility_ID"]
    + ["Low_Process_Heat_PJ", "Medium_Process_Heat_PJ", "High_Process_Heat_PJ",
       "Boiler_Useful_Heat_PJ", "Boiler_Capacity_kW"])
_fh_summary_cols = [c for c in _fh_summary_cols if c in ghgrp.columns]
fuel_heat_summary_df = ghgrp[_fh_summary_cols].copy()
_fh_totals = (fuel_heat_by_fuel_df.groupby("facility_id")[
    ["Fuel_Total_PJ", "Fuel_NonProcess_PJ"]].sum().rename(
    columns={"Fuel_Total_PJ": "Fuel_Total_AllFuels_PJ",
             "Fuel_NonProcess_PJ": "Fuel_NonProcess_AllFuels_PJ"}))
fuel_heat_summary_df = fuel_heat_summary_df.merge(
    _fh_totals, left_on="facility_id", right_index=True, how="left").rename(
    columns={prov_col: "Province", ca_naics_col: "CA_NAICS"})

write_multisheet_workbook(OUTPUT_DIR / "facility_fuel_and_heat_values.xlsx", [
    ("Fuel_and_Heat_by_Fuel", fuel_heat_by_fuel_df,
     "One row per Canadian facility x fuel: allocated fuel (PJ) total and by temperature tier, and the useful heat "
     "(PJ) it delivers in each tier. Fuel_NonProcess_PJ is CHP/non-process fuel (no useful-heat conversion). "
     "Tier_Sum_Minus_Total_PJ = Low+Medium+High+NonProcess minus Fuel_Total: ~0 everywhere except 18 facility-fuel rows "
     "(about -0.3 PJ in total) where Stage 3 allocated fuel without a temperature split, so that fuel carries no useful heat."),
    ("Facility_Heat_Summary", fuel_heat_summary_df,
     "One row per Canadian facility: useful heat by tier, boiler heat and boiler capacity (sums of the per-fuel sheet), "
     "plus total fuel across all fuels"),
    ("NAICS_BoilerProcess_Reference", _bp_ref_df,
     "Boiler vs process-heat share used for every facility and temperature tier, and the dataset that supplied it "
     "(archetype / NRCan / NREL / fallback)"),
])
print("  Saved: facility_fuel_and_heat_values.xlsx")

# Build sizing_df — the unified facility DataFrame for Stages 5-10.
# Contains ALL Canadian facilities (matched + unmatched) with fuel PJ,
# temp-tier heat, LCOH, and lat/lon columns.
sizing_df = ghgrp.copy()

# Stage 6 (and _elec_potential in Stage 7) read an "Electricity" column as
# the facility's existing on-site electricity baseline for heat — but
# neither the CA GHGRP nor the US-proxy data in this pipeline separates out
# electricity-for-heat from total facility electricity use, so there's no
# real value to put here. Default to 0.0 (i.e. assume no pre-existing
# electric heat at baseline) rather than letting downstream code KeyError.
if "Electricity" not in sizing_df.columns:
    sizing_df["Electricity"] = 0.0

# ═════════════════════════════════════════════════════════════════════════
# STAGE 4: MERGE
# ═════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70); print("STAGE 4 - Merge US-proxy + CA-only results"); print("=" * 70)

# ═════════════════════════════════════════════════════════════════════════
# STAGE 4b – PROVINCIAL FUEL-USE RECONCILIATION
#
# PURPOSE: Compare facility-level calculated fuel use (aggregated by
#   province × sector from sizing_df) against the reported provincial
#   totals from the ECCC/StatCan energy-balance Excel workbooks
#   (agg_*.xlsx, read via _read_sector_fuels_s3(), Stage 3).
#
# METHOD:
#   1. Read rows 14-23 from the column matching CA_YEAR (located
#      dynamically in each workbook's year-header row, not a fixed column —
#      see _read_sector_fuels_s3()'s docstring) of each provincial
#      workbook/sector sheet.
#   2. Group sizing_df by province (UPPERCASE) × sector (title-case) and
#      sum each fuel's PJ column.
#   3. Compute absolute difference and % difference.
#   4. Write the result to the Provincial_Fuel_Reconciliation sheet of
#      facility_matching_and_fuel_allocation.xlsx and to
#      Fig01_Provincial_Fuel_Reconciliation.png (one panel per province).
#
# NOTE: sizing_df["province"] is UPPERCASE; PROVINCE_FILES keys match.
#       sizing_df["sector"]   is lowercase; TABLE_MAP keys are title-case
#       → convert with .str.title() before lookup.
# ═════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STAGE 4b – Provincial Fuel-Use Reconciliation")
print("=" * 70)

_PROV4B_FILES     = PROVINCE_FILES   # already defined at top of file
_PROV4B_TABLE_MAP = IN_SCOPE_TABLE_MAP  # restricted to in-scope sectors only
# Electricity is excluded here (same convention as TEMP_FUELS elsewhere):
# sizing_df["Electricity"] is a hardcoded 0.0 placeholder for baseline
# on-site electric heat (see comment above), not a calculated total this
# pipeline ever derives from the combustion-fuel allocation in Stage 3 --
# so comparing it against the workbooks' reported grid-electricity PJ would
# always read as a 100% miss and isn't a real reconciliation check. Every
# reported Electricity PJ is a true category mismatch here, not an
# allocation gap, so it's dropped before the loop rather than filtered out
# of the summary stats after the fact.
_PROV4B_FUELS     = TEMP_FUELS       # already defined at top of file (FUELS minus Electricity)

# This step reuses _read_sector_fuels_s3() (defined in Stage 3, and already
# used a few lines above — see _sf_r = _read_sector_fuels_s3(...) in the
# reconciliation summary block — and already declared as a required
# auto-chain name) rather than defining a second, separately-maintained
# reader for the same workbook layout (same iloc[14:24, col] slice, same
# FUELS list). Keeping a single reader means a future workbook-layout change
# only needs to be made in one place.

recon4b_rows = []
_prov4b_missing = []

for _prov4b, _wb4b in _PROV4B_FILES.items():
    if not Path(_wb4b).exists():
        _prov4b_missing.append(_wb4b)
        print(f"  [SKIP] Missing workbook: {_wb4b}")
        continue

    for _sector4b_title, _sheet4b in _PROV4B_TABLE_MAP.items():
        # reported totals from provincial workbook
        try:
            _reported = _read_sector_fuels_s3(_wb4b, _sheet4b, _sector4b_title)
        except Exception as _e:
            print(f"  [WARN] {_wb4b} / {_sheet4b}: {_e}")
            continue

        # calculated totals from sizing_df
        # sizing_df["province"] is UPPERCASE; sizing_df["sector"] is lowercase
        _sector4b_lower = _sector4b_title.lower()
        _mask4b = (
            (sizing_df["province"] == _prov4b) &
            (sizing_df["sector"]   == _sector4b_lower)
        )
        _grp4b = sizing_df.loc[_mask4b]

        # US-matched fuel mask for this cell, retained for diagnostics only;
        # the Note logic classifies cells using Stage3_Alloc_Method below.
        _us_matched_mask4b = _mask4b & sizing_df["is_us_matched"]

        for _fuel4b in _PROV4B_FUELS:
            _rep   = _reported.get(_fuel4b, 0.0)
            _calc  = (
                pd.to_numeric(_grp4b[_fuel4b], errors="coerce").fillna(0).sum()
                if _fuel4b in sizing_df.columns else 0.0
            )
            _diff        = _rep - _calc
            _abs_diff    = abs(_diff)
            _pct_diff    = (100.0 * _abs_diff / _rep) if _rep != 0 else np.nan

            # Classify the row for the Note column so large discrepancies are
            # self-explanatory without needing to cross-reference Stage 3 logs.
            #
            # IMPORTANT: this is keyed entirely off the actual Alloc_Method
            # (stage3_method_log), not re-derived independently from _calc/
            # _rep. Re-deriving it independently from _calc/_rep would
            # mislabel cells with a blank Alloc_Method (cells the main
            # Stage 3 loop never visited because they had no unmatched
            # facilities) as "(Zero_no_budget)" — implying a categorization
            # that was never actually recorded for that cell. Stage 3c tags
            # every such cell explicitly, so Alloc_Method should never be
            # blank here when Reported_PJ > 0 and the workbook exists.
            _alloc_method4b = stage3_method_log.get((_prov4b, _sector4b_title, _fuel4b), "")
            if _rep == 0:
                _note4b = ""
            elif _alloc_method4b in ("Zero_no_budget", "Zero_no_budget_AllMatched"):
                _note4b = ("US-proxy matched facilities alone met/exceeded the reported ")
                _note4b += ("total for this fuel; they were scaled down proportionally so ")
                _note4b += ("Calculated_PJ matches Reported_PJ (any Difference_PJ here is ")
                _note4b += ("rounding only). Non-matched facilities in this cell got 0 for ")
                _note4b += ("this fuel, since the (scaled) matched facilities already account ")
                _note4b += ("for the full reported total.")
            elif _alloc_method4b == "EmShare_ZeroCalc_Correction":
                _note4b = ("Stage 3c post-hoc correction: calculated total was zero; ")
                _note4b += ("reported PJ distributed by emissions share across all ")
                _note4b += ("facilities in the cell.")
            elif _alloc_method4b == "EmShare_PartialGap_Correction":
                _note4b = ("Stage 3c post-hoc correction: no unmatched facilities existed ")
                _note4b += ("to absorb the shortfall, so the gap (Reported − Calculated) ")
                _note4b += ("was distributed across all facilities in the cell by ")
                _note4b += ("emissions share.")
            elif _alloc_method4b == "Applicable_EF_then_SelfEmShare":
                _note4b = ("No non-Applicable unmatched facilities existed in this cell; ")
                _note4b += ("leftover budget after EF-derived allocation was distributed ")
                _note4b += ("back across the Applicable facilities themselves by emissions share.")
            elif _alloc_method4b == "Distribution_no_workbook":
                _note4b = ("No provincial workbook was available for this province/sector, ")
                _note4b += ("so unmatched facilities' fuel use was derived purely from their ")
                _note4b += ("own CA emissions and a CA-NAICS fuel-share split, with no ")
                _note4b += ("reported provincial total to reconcile against — Reported_PJ ")
                _note4b += ("here may itself be incomplete/unavailable rather than the ")
                _note4b += ("calculated total being wrong.")
            elif _alloc_method4b == "EmShare_BioCO2":
                _note4b = ("Emission-allocated subsector: wood waste and pulping liquor were "
                           "distributed across the cell's facilities in proportion to each "
                           "facility's reported biomass CO2 (bio_co2_t).")
            elif _alloc_method4b == "EmShare_AllFacilities_FallbackNoBioCO2":
                _note4b = ("Emission-allocated subsector: no facility in this cell reports biomass "
                           "CO2, so wood waste and pulping liquor were distributed by the "
                           "fossil-emissions share instead.")
            elif _alloc_method4b == "AllUnmatched_EmShare":
                _note4b = ("EF-derived fuel use for Applicable facilities alone would have ")
                _note4b += ("exceeded the remaining budget after US-matched facilities, so ")
                _note4b += ("the EF-based step was skipped entirely; the full remaining ")
                _note4b += ("budget was instead distributed across all unmatched facilities ")
                _note4b += ("(Applicable + non-Applicable) by emissions share.")
            else:
                _note4b = ""

            # N_Facilities reports facilities that actually have a nonzero
            # value for THIS fuel, not the count of all facilities in the
            # (province, sector) cell (which would repeat the same number
            # across every fuel row for that sector and could mislead a
            # reader into thinking it's fuel-specific). The cell-level total
            # is kept alongside as N_Facilities_Cell for context.
            if _fuel4b in sizing_df.columns:
                _n_fuel4b = int(
                    (pd.to_numeric(_grp4b[_fuel4b], errors="coerce").fillna(0) != 0).sum()
                )
            else:
                _n_fuel4b = 0

            recon4b_rows.append({
                "Province":            _prov4b,
                "Sector":              _sector4b_title,
                "Fuel":                _fuel4b,
                "Reported_PJ":         round(_rep,       6),
                "Calculated_PJ":       round(_calc,      6),
                "Difference_PJ":       round(_diff,      6),
                "Abs_Difference_PJ":   round(_abs_diff,  6),
                "Pct_Difference":      round(_pct_diff,  2) if not np.isnan(_pct_diff) else np.nan,
                "N_Facilities":        _n_fuel4b,
                "N_Facilities_Cell":   int(_mask4b.sum()),
                "Alloc_Method":        _alloc_method4b,
                "Note":                _note4b,
            })

recon4b_df = pd.DataFrame(recon4b_rows)

# ── Facility matching + fuel allocation workbook ─────────────────────────────
# One workbook for everything about how facilities were matched and how fuel
# was allocated to them: CA-US facility matching, CHP scope decisions, "other"
# emissions disentangled, per-facility fuel allocation, and the two provincial
# reconciliation checks. The NREL temperature-match log is appended to this
# same workbook in Stage 10, when the final log is complete.
FACILITY_MATCHING_FILE = OUTPUT_DIR / "facility_matching_and_fuel_allocation.xlsx"
write_multisheet_workbook(FACILITY_MATCHING_FILE, [
    ("Facility_Match", match_df,
     "Canadian GHGRP facility to US EPA GHGRP facility matching result and match status"),
    ("CHP_Scope_Decisions", chp_scope_df,
     "Stage 1b/1c: combined-heat-and-power scope decisions for the emissions allocated to heat"),
    ("Other_Emissions_Disentangled", other_em_df,
     "Stage 1d: 'other' emissions disentangled into fuel-specific emissions using US EPA emission factors"),
    ("Fuel_Allocation_Report", fuel_alloc_report_df,
     "Per-facility fuel (PJ) allocated to each of the nine fuel categories (wood waste and pulping liquor keyed on "
     "reported biomass CO2 in Pulp and Paper), with the allocation method, reported emissions and biomass CO2 (bio_co2_t)"),
    ("Provincial_Fuel_Reconciliation", recon4b_df,
     "Stage 4b: province x sector x fuel, reported vs calculated fuel (PJ) after facility allocation"),
    ("Stage3_Provincial_Recon", s3_recon_df,
     "Stage 3: Canada-only allocation check per province x sector x fuel cell, with the allocation method used"),
])
print("  Saved: facility_matching_and_fuel_allocation.xlsx")

if not recon4b_df.empty:
    print(f"  Rows written: {len(recon4b_df)}")

    _fuel4b_labels = {
        "Natural Gas":                                  "NG",
        "Diesel Fuel Oil, Light Fuel Oil and Kerosene": "LFO",
        "Heavy Fuel Oil":                               "HFO",
        "Still Gas and Petroleum Coke":                 "SG+PC",
        "LPG and Gas Plant NGL":                        "LPG",
        "Coal":                                         "Coal",
        "Coke and Coke Oven Gas":                       "Coke",
        "Wood Waste and Pulping Liquor":                "Wood",
        "Other2":                                       "Other",
    }
    _fuels4b_plot = list(_PROV4B_FUELS)  # Electricity already excluded above
    _xlabels4b    = [_fuel4b_labels[f] for f in _fuels4b_plot]

    _provs4b = sorted(recon4b_df["Province"].unique())
    _ncols4b = 3
    _nrows4b = math.ceil(len(_provs4b) / _ncols4b)

    fig4b, axes4b = plt.subplots(
        _nrows4b, _ncols4b,
        figsize=(6 * _ncols4b, 4 * _nrows4b),
        sharey=False,
    )
    axes4b = np.array(axes4b).flatten()

    for _ai, _prov4b_p in enumerate(_provs4b):
        ax4b = axes4b[_ai]
        _sub4b = recon4b_df[recon4b_df["Province"] == _prov4b_p]

        # Aggregate across all sectors for this province
        _agg4b = (
            _sub4b.groupby("Fuel")[["Reported_PJ", "Calculated_PJ"]]
            .sum()
            .reindex(_fuels4b_plot)
            .fillna(0)
        )

        _xpos4b = np.arange(len(_fuels4b_plot))
        _w4b    = 0.35
        ax4b.bar(_xpos4b - _w4b / 2, _agg4b["Reported_PJ"],   _w4b,
                 color="#4C72B0", label="Reported",   edgecolor="white", linewidth=0.4)
        ax4b.bar(_xpos4b + _w4b / 2, _agg4b["Calculated_PJ"], _w4b,
                 color="#DD8452", label="Calculated", edgecolor="white", linewidth=0.4,
                 alpha=0.85)
        ax4b.set_xticks(_xpos4b)
        ax4b.set_xticklabels(_xlabels4b, fontsize=9, rotation=0, ha="center")
        ax4b.set_ylabel("PJ", fontsize=9)
        # Caption below the panel (not a title above it) -- consistent with
        # every other multi-panel figure in this pipeline.
        _full4b = PROV_FULL_BY_GHGRP.get(_prov4b_p, _prov4b_p)
        ax4b.set_xlabel(f"{chr(97 + _ai)}. {_full4b}", fontsize=11, fontweight="bold", labelpad=8)
        ax4b.grid(axis="y", alpha=0.3)
        ax4b.spines["top"].set_visible(False)
        ax4b.spines["right"].set_visible(False)
        if _ai == 0:
            ax4b.legend(fontsize=9, frameon=False)

    # Hide any unused subplots
    for _ai2 in range(len(_provs4b), len(axes4b)):
        axes4b[_ai2].set_visible(False)

    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "Fig01_Provincial_Fuel_Reconciliation.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved: Fig01_Provincial_Fuel_Reconciliation.png")

    # ── Summary statistics ───────────────────────────────────────────────
    _nonzero4b = recon4b_df[recon4b_df["Reported_PJ"] != 0]
    print(f"\n  Mean absolute % difference (non-zero reported): "
          f"{_nonzero4b['Pct_Difference'].mean():.1f}%")
    print(f"  Median absolute % difference:                   "
          f"{_nonzero4b['Pct_Difference'].median():.1f}%")
    print(f"  Rows within {STAGE3_PROV_TOL_PCT:.0f}% tolerance:                      "
          f"{((_nonzero4b['Pct_Difference'] <= STAGE3_PROV_TOL_PCT).sum())} / {len(_nonzero4b)}")
else:
    print("  [WARNING] No reconciliation rows produced — "
          "check that provincial workbooks are present.")

# NOTE: facilities whose implied capacity exceeds the largest commercially-
# reported unit size (335 MMBtu/hr = 98,181.7 kW = MAX_UNIT_CAPACITY_KW,
# 03a_us_proxy_model_functions.py) are not excluded here. All
# capacity-based costing (_scale_cost(), used by Stage 3d LCOH above and by
# Stage 8/Stage 10 MAC) models any equipment above that size as multiple
# parallel units instead, keeping every facility in the analysis and
# preserving agreement with the Stage 4b provincial reconciliation check
# above, which still counts these facilities' reported fuel. See _scale_cost()'s own
# docstring for details.
