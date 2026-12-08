"""
03b_us_proxy_model_pricing_execution_stage2.py

STAGE 2 (pricing + execution, part 2/2) — Fuel/electricity price-ratio and
price-scaling functions across scenarios/years, CAD-converted LCOH function
aliases, breakeven() calculation, and the execution loop over matched facilities
that writes us_proxy_breakeven_results.xlsx.

CORE LOGIC: the breakeven() formula and the scenario/year price-scaling logic
drive every downstream LCOH and MAC number, so they are the most important
functions in this file to understand.

This file is one of the 14 stage files (01-10, with 03 and 08 split into a/b
parts, plus the 11_ and 12_ analysis stages). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('03a_us_proxy_model_functions_stage2.py') via exec(), directly
# into THIS module's globals() dict (not runpy.run_path, which would build a
# separate globals dict per stage — that breaks any function defined in an
# earlier stage that reads a name only assigned in a later one, e.g.
# resolve_bp_shares_for_tier() [Stage 2] reading can_bp_lookup [Stage 3], a
# forward reference, valid because Python resolves function globals at
# call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   AEO_US_GRANULAR_RATIO, BOILER_EFFICIENCY, CA_EMISSION_FACTORS_T_PJ, CA_FUEL_PRICE_CURRENT_FILE, CA_YEAR, DISCOUNT_RATE, MED_HIGH_ELEC_EFF, ELECTRODE_EFF, GJ_PER_MMBTU, LIFETIME, OUTPUT_DIR, PJ_TO_KW, PJ_TO_MMBTU, STEAM_DIST_EFF, TEMP_FUELS, USD_2025_TO_CAD, US_EPA_EF_T_PJ, US_FUEL_TO_CA, _AEO_PRICES, _AEO_US_GRANULAR_PRICES, _US_GRANULAR_TO_AEO_KEY, _depreciation, _interp_year_series, _lcoh_pv_components, _scale_cost, calculate_electrode_boiler_lcoh_usd, calculate_ng_boiler_lcoh_usd, compute_boiler_heat_by_fuel_us, compute_total_boiler_heat_us, fuel_pj_to_useful_heat, ghgrp, np, pd, resolve_bp_shares, us_elec_price_usd_kwh, us_grid_ef_scenario, us_info_lookup, us_naics_lookup, us_ng_price_usd_mmbtu
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '03a_us_proxy_model_functions_stage2.py'

_REQUIRED_NAMES = [
    'AEO_US_GRANULAR_RATIO',
    'BOILER_EFFICIENCY',
    'CA_EMISSION_FACTORS_T_PJ',
    '_interp_year_series',
    'CA_FUEL_PRICE_CURRENT_FILE',
    'CA_YEAR',
    'DISCOUNT_RATE',
    'MED_HIGH_ELEC_EFF',
    'ELECTRODE_EFF',
    'GJ_PER_MMBTU',
    'LIFETIME',
    'OUTPUT_DIR',
    'PJ_TO_KW',
    'PJ_TO_MMBTU',
    'STEAM_DIST_EFF',
    'TEMP_FUELS',
    'USD_2025_TO_CAD',
    'US_EPA_EF_T_PJ',
    'US_FUEL_TO_CA',
    '_AEO_PRICES',
    '_AEO_US_GRANULAR_PRICES',
    '_US_GRANULAR_TO_AEO_KEY',
    '_depreciation',
    '_lcoh_pv_components',
    '_scale_cost',
    'calculate_electrode_boiler_lcoh_usd',
    'calculate_ng_boiler_lcoh_usd',
    'compute_total_boiler_heat_us',
    'compute_boiler_heat_by_fuel_us',
    'fuel_pj_to_useful_heat',
    'ghgrp',
    'np',
    'pd',
    'resolve_bp_shares',
    'us_elec_price_usd_kwh',
    'us_grid_ef_scenario',
    'us_info_lookup',
    'us_naics_lookup',
    'us_ng_price_usd_mmbtu',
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
        f"Auto-chain for 03b_us_proxy_model_pricing_execution_stage2.py did not produce required name(s): {_missing}. "
        f"Check 03a_us_proxy_model_functions_stage2.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

def get_us_fuel_price_ratio(scenario: str, gen_fuel: str, year: int) -> float:
    """
    Return AEO 2026 price escalation ratio for a granular US EPA fuel name,
    relative to its 2025 base, for a given scenario and year.
    Interpolates linearly between tabulated years (2025/2030/2035/2040/2045/2050).
    Falls back to Natural Gas ratio for unmapped fuels.
    *scenario* must be 'Current' or 'Net_Zero'.
    """
    aeo_key = _US_GRANULAR_TO_AEO_KEY.get(gen_fuel, "Natural Gas (AEO)")
    # Also accept the CA-scenario name "Global_Net_Zero" → "Net_Zero" for safety
    sc = "Net_Zero" if scenario in ("Net_Zero", "Global_Net_Zero") else "Current"
    sc_ratios = AEO_US_GRANULAR_RATIO.get(sc, AEO_US_GRANULAR_RATIO.get("Current", {}))
    ratios = sc_ratios.get(aeo_key, sc_ratios.get("Natural Gas (AEO)", {}))
    if not ratios:
        return 1.0
    return _interp_year_series(ratios, year)

def get_us_granular_fuel_price_mmbtu(gen_fuel: str, base_price_usd_mmbtu: float,
                                      scenario: str, year: int) -> float:
    """
    Return the AEO-escalated price (2025 USD/MMBtu) for a granular US fuel at
    a given year/scenario, starting from the supplied 2023 base price.
    For NG and Electricity, the state-level base price is passed in; for all
    other fuels the 2025 AEO absolute value is the more reliable anchor, so
    we scale from that instead.
    """
    aeo_key = _US_GRANULAR_TO_AEO_KEY.get(gen_fuel, "Natural Gas (AEO)")
    sc = "Net_Zero" if scenario in ("Net_Zero", "Global_Net_Zero") else "Current"
    # Absolute 2025 AEO price for non-NG fuels (used as base when available)
    abs_prices = _AEO_US_GRANULAR_PRICES.get((sc, aeo_key)) or \
                 _AEO_US_GRANULAR_PRICES.get(("Current", aeo_key))
    if abs_prices and aeo_key not in ("Natural Gas (AEO)", "Electricity (AEO)"):
        # Use AEO absolute value at 2025 as base, then scale by ratio
        base = abs_prices[2025]
        return base * get_us_fuel_price_ratio(scenario, gen_fuel, year)
    # For NG and electricity: scale from state-specific base price
    return base_price_usd_mmbtu * get_us_fuel_price_ratio(scenario, gen_fuel, year)

# ── Price escalation ratios relative to 2025 base ────────────────────────
# AEO_PRICE_RATIO[scenario][fuel][year] = price_year / price_2025
AEO_PRICE_RATIO: dict = {}
for (_sc, _fuel), _yr_prices in _AEO_PRICES.items():
    _base = _yr_prices[2025]
    AEO_PRICE_RATIO.setdefault(_sc, {}).setdefault(_fuel, {})
    for _yr, _p in _yr_prices.items():
        AEO_PRICE_RATIO[_sc][_fuel][_yr] = (_p / _base) if _base != 0 else 1.0

def get_price_ratio(scenario: str, fuel: str, year: int) -> float:
    """
    Return AEO 2026 price escalation ratio for *year* relative to 2025.
    Interpolates linearly between the tabulated years (2025/2030/2040/2050).
    Falls back to Natural Gas ratio for unmapped fuels.
    *scenario* must be 'Current' or 'Net_Zero'.
    *fuel* is a CA-bucket fuel label or 'Electricity'.
    """
    sc_map = AEO_PRICE_RATIO.get(scenario, AEO_PRICE_RATIO.get("Current", {}))
    ratios = sc_map.get(fuel, sc_map.get("Natural Gas", {}))
    if not ratios:
        return 1.0
    return _interp_year_series(ratios, year)

def get_us_ng_price(state_raw: str, scenario: str, year: int) -> float:
    """Return US NG price (2025 USD/MMBtu) escalated to *year*."""
    base = us_ng_price_usd_mmbtu(state_raw)
    return base * get_price_ratio(scenario, "Natural Gas", year)

def get_us_elec_price(state_raw: str, scenario: str, year: int) -> float:
    """Return US electricity price (2025 USD/kWh) escalated to *year*."""
    base = us_elec_price_usd_kwh(state_raw)
    # AEO Electricity ratio is in $/MMBtu units but the ratio itself is
    # dimensionless, so it applies equally to $/kWh.
    return base * get_price_ratio(scenario, "Electricity", year)

def get_us_blended_ng_price(state_raw: str, scenario: str, year: int,
                             fuel_shares: dict) -> float:
    """
    Return a blended NG-equivalent fuel price (2025 USD/MMBtu) for a US
    facility, escalated to *year*, using the granular AEO price trajectory
    for each fuel in *fuel_shares* (keyed by granular EPA fuel name).
    For NG/electricity, the state-level base price is used; for all other
    fuels, the AEO absolute price at 2025 is the anchor.

    This PRICE-only blend (fuel_shares are whole-facility energy shares, not
    a boiler-share-only or per-tier breakdown) is used where only a single
    representative price is needed (e.g. base-year LCOH diagnostics). Where
    the fuel MIX also needs its own EFFICIENCY per fuel (not just a blended
    price applied through a single NG efficiency), see
    get_us_ca_bucket_fuel_price() below instead, used together with
    calculate_ng_boiler_lcoh_usd()'s per-fuel boiler_heat_by_fuel dict.
    """
    if not fuel_shares:
        return get_us_ng_price(state_raw, scenario, year)
    ng_base = us_ng_price_usd_mmbtu(state_raw)
    total_share = 0.0
    blended_price = 0.0
    for gen_fuel, share in fuel_shares.items():
        if share <= 0:
            continue
        # Use NG state price as base for natural gas variants; AEO absolute for others
        if _US_GRANULAR_TO_AEO_KEY.get(gen_fuel, "") == "Natural Gas (AEO)":
            p = get_us_granular_fuel_price_mmbtu(gen_fuel, ng_base, scenario, year)
        else:
            p = get_us_granular_fuel_price_mmbtu(gen_fuel, 0.0, scenario, year)
        blended_price += share * p
        total_share   += share
    if total_share <= 0:
        return get_us_ng_price(state_raw, scenario, year)
    return blended_price / total_share

def get_us_ca_bucket_fuel_price(fuel: str, state_raw: str, scenario: str, year: int) -> float:
    """
    USD/MMBtu price for a single TEMP_FUELS bucket (CA-bucket-labeled, e.g.
    'Natural Gas', 'Heavy Fuel Oil', 'Coal', ...) at a US facility.

    Used together with calculate_ng_boiler_lcoh_usd()'s boiler_heat_by_fuel
    dict so the US-side LCOH/MAC "keep burning fossil fuel" baseline can be
    priced AND efficiency-converted per fuel — not just price-blended
    through a single Natural-Gas efficiency the way get_us_blended_ng_price()
    is used elsewhere. {fuel}_{level} PJ columns for US-matched/US-native
    facilities are already populated by CA-bucket name (via US_FUEL_TO_CA,
    see 03a_us_proxy_model_functions_stage2.py), so this reads by that same
    CA-bucket name directly rather than a granular EPA fuel name.

    Natural Gas uses the state-specific 2025 base price (get_us_ng_price) —
    consistent with how NG is priced everywhere else on the US side. Every
    other TEMP_FUELS bucket has no state-level price data in this pipeline,
    so it uses the AEO 2025 absolute value as its anchor (_AEO_PRICES,
    03a_us_proxy_model_functions_stage2.py — the same series
    get_us_granular_fuel_price_mmbtu() uses for granular EPA categories),
    escalated to *year* under *scenario*. Falls back to the NG price if a
    fuel is somehow missing from _AEO_PRICES entirely.
    """
    if fuel == "Natural Gas":
        return get_us_ng_price(state_raw, scenario, year)
    sc = "Net_Zero" if scenario in ("Net_Zero", "Global_Net_Zero") else "Current"
    series = _AEO_PRICES.get((sc, fuel)) or _AEO_PRICES.get(("Current", fuel))
    if series is None:
        return get_us_ng_price(state_raw, scenario, year)
    return _interp_year_series(series, year)

#    Electricity, Natural Gas, and Oil prices come from the CER's own
#    industrial "End-Use Prices" workbooks (2025-real C$/GJ, one per
#    scenario) — NOT hard-coded here. See _load_ca_end_use_prices_gj() and
#    CA_END_USE_PRICES_GJ below.
# ── Canadian fuel/electricity prices, boiler capital costs, tax rates, and
#    CAD LCOH functions — defined here (before Stage 2c) so they are available
#    for BOTH matched facilities (Stage 2c) and unmatched facilities (Stage 3b).
_CA_PRICE_PROVINCE_TO_UPPER = {
    "alberta": "ALBERTA", "british columbia": "BRITISH COLUMBIA",
    "saskatchewan": "SASKATCHEWAN", "manitoba": "MANITOBA",
    "ontario": "ONTARIO", "quebec": "QUEBEC",
}
_CA_PRICE_FUELS = ("Electricity", "Natural Gas", "Oil")

def _load_ca_end_use_prices_gj(filepath: str) -> dict:
    """
    Parse a CER "Canada's Energy Future" industrial End-Use-Prices workbook
    into {province_upper: {"Electricity"/"Natural Gas"/"Oil": {year: C$/GJ}}}.

    The sheet is a stack of per-province blocks, each shaped as:
        row i    : province name (col 0)
        row i+1  : "_", 2005, 2006, ..., 2050  (year header)
        row i+2  : "Electricity", <price>, <price>, ...
        row i+3  : "Natural Gas", <price>, <price>, ...
        row i+4  : "Oil",         <price>, <price>, ...
    Only the 6 in-scope provinces (matching PROVINCE_TO_ABBR / PROVINCE_FILES)
    are kept; other provinces/territories in the workbook are skipped since
    no facility data exists for them in this pipeline.
    """
    # Sheet naming varies by workbook vintage ("End Use Prices" vs.
    # "End - Use Prices"); try both so either vintage loads correctly.
    try:
        raw = pd.read_excel(filepath, sheet_name="End Use Prices", header=None)
    except ValueError:
        raw = pd.read_excel(filepath, sheet_name="End - Use Prices", header=None)
    out: dict = {}
    n_rows = len(raw)
    for i in range(n_rows):
        cell = raw.iat[i, 0]
        if not isinstance(cell, str):
            continue
        prov_key = _CA_PRICE_PROVINCE_TO_UPPER.get(cell.strip().lower())
        if prov_key is None or i + 4 >= n_rows:
            continue
        year_row = raw.iloc[i + 1]
        year_cols = {}
        for c, v in year_row.items():
            if c == 0 or pd.isna(v):
                continue
            try:
                yr = int(float(v))
            except (TypeError, ValueError):
                continue
            if 1990 <= yr <= 2100:
                year_cols[yr] = c
        fuels = {}
        for r_off in (2, 3, 4):
            row = raw.iloc[i + r_off]
            label = str(row.iat[0]).strip()
            if label not in _CA_PRICE_FUELS:
                continue
            fuels[label] = {yr: float(row.iat[c]) for yr, c in year_cols.items()
                             if pd.notna(row.iat[c])}
        if len(fuels) == len(_CA_PRICE_FUELS):
            out[prov_key] = fuels
    missing = set(_CA_PRICE_PROVINCE_TO_UPPER.values()) - set(out.keys())
    if missing:
        # Fail fast rather than silently loading a partial price table: any
        # downstream lookup for a missing province in get_ca_fuel_price()
        # would have no valid fallback and could recurse without resolving.
        # Raising here means a CER workbook layout change (e.g. renamed or
        # reordered province blocks) surfaces immediately at load time with
        # a clear message, instead of failing deep inside a MAC loop.
        raise ValueError(
            f"{filepath}: no End-Use-Prices block found for {sorted(missing)} "
            "— check the workbook layout hasn't changed."
        )
    return out

# CA_END_USE_PRICES_GJ[scenario][province][fuel][year] = 2025-real C$/GJ
# "Current" is loaded for get_ca_fuel_price()'s CA_YEAR anchor as always
# (see the block just above -- unchanged, still never used as a forecast
# by get_ca_fuel_price() itself). "Global_Net_Zero" is loaded ADDITIONALLY
# here, from CER's companion "Canada's Energy Future 2023" workbook for
# that scenario -- used ONLY by 12_price_model_comparison_analysis.py's
# CER price-model comparison (a genuine CER FORECAST, not just a CA_YEAR
# anchor). Nothing in Stages 1-12 of the core pipeline reads this key, so
# adding it here does not change get_ca_fuel_price()'s behavior or GCAM's
# role as this pipeline's base case anywhere else.
CA_FUEL_PRICE_GLOBAL_NET_ZERO_FILE = "End_-_Use_Prices_Global_Net_Zero.xlsx"
CA_END_USE_PRICES_GJ = {
    "Current": _load_ca_end_use_prices_gj(CA_FUEL_PRICE_CURRENT_FILE),
}
try:
    CA_END_USE_PRICES_GJ["Global_Net_Zero"] = _load_ca_end_use_prices_gj(CA_FUEL_PRICE_GLOBAL_NET_ZERO_FILE)
except (FileNotFoundError, ValueError) as _e_cer_nz:
    print(f"  [WARNING] Could not load {CA_FUEL_PRICE_GLOBAL_NET_ZERO_FILE!r} ({_e_cer_nz}); "
          "CER-model price comparison (12_price_model_comparison_analysis.py) will be unavailable "
          "this run, but nothing else in the pipeline depends on this file.")

_CA_VALID_SCENARIOS = ("Current", "Net_Zero", "Global_Net_Zero", "High_ZTC")

def _ca_price_scenario_key(scenario: str) -> str:
    """Normalize any scenario label used across the pipeline ('Current',
    'Net_Zero', 'Global_Net_Zero', 'High_ZTC') to the keys _AEO_PRICES uses
    ('Current', 'Net_Zero', 'High_ZTC'). Raises on anything else instead of
    silently defaulting to 'Current' — a typo'd or stale scenario label
    (e.g. the retired 'Lower' scenario) should be caught immediately, not
    silently priced as business-as-usual.

    'High_ZTC' (AEO's High Zero-Carbon Technology Cost side case) is used
    ONLY for 11_scenario_sensitivity_analysis.py's Pessimistic scenario —
    it is NOT a Canadian scenario CANOE reports on its own the way Current
    Measures/Global Net-Zero are; it exists purely to give the Pessimistic
    scenario its own price growth path (still anchored at the same CER
    CA_YEAR-observed level as every other scenario), distinct from both
    Current Measures (AEO's Counterfactual Baseline/CB2026) and Canada
    Net-Zero (AEO's Low Zero-Carbon Technology Cost/LOWZTC)."""
    if scenario not in _CA_VALID_SCENARIOS:
        raise ValueError(
            f"Unrecognized CA price scenario {scenario!r}; expected one of {_CA_VALID_SCENARIOS}"
        )
    if scenario == "High_ZTC":
        return "High_ZTC"
    return "Net_Zero" if scenario in ("Net_Zero", "Global_Net_Zero") else "Current"

# FUEL_PRICE keys -> CA_END_USE_PRICES_GJ fuel labels. "Diesel Fuel Oil,
# Light Fuel Oil and Kerosene" is the TEMP_FUELS bucket this pipeline uses
# for what StatCan/CER call "Oil" (see FUELS mapping in
# 01_setup_constants_and_price_lookups.py / Stage 3's "Oil" -> that bucket).
# Both the underscore-joined keys used by the rest of this pipeline
# ('Natural_Gas') AND the raw TEMP_FUELS bucket names with a space
# ('Natural Gas') are aliased here to the same CER series, since
# get_ca_fuel_price() is called both ways: with 'Natural_Gas' by most of
# the pipeline, and directly with the TEMP_FUELS bucket name by the
# per-fuel LCOH/MAC blending added for Medium/High-tier real-fuel-mix
# costing (compute_facility_mac() in 07_electrification_and_mac_stage7_8.py,
# calculate_ng_boiler_lcoh_cad() in this file) — without this alias, a
# 'Natural Gas' (space) lookup would silently miss _CA_PRICE_FUEL_KEY and
# fall through to the "other fuel" branch below, which has no 'Natural Gas'
# entry either and would raise.
_CA_PRICE_FUEL_KEY = {
    "Natural_Gas": "Natural Gas",
    "Natural Gas": "Natural Gas",
    "Electricity": "Electricity",
    "Oil": "Oil",
    "Diesel Fuel Oil, Light Fuel Oil and Kerosene": "Oil",
}

# ─────────────────────────────────────────────────────────────────────────
# Per-province Canadian 2025-real CAD/MMBtu fossil fuel prices, used as a
# fallback for TEMP_FUELS buckets that have no CER End-Use-Prices series of
# their own. Sourced as follows:
#   - Natural Gas / Electricity: CER "Energy Futures" apps (same source as
#     CA_END_USE_PRICES_GJ; retained here only so "Other" can be averaged
#     across all fuels per the source formula -- NOT used as the model's
#     active NG/Electricity price, which comes from CA_END_USE_PRICES_GJ).
#   - Diesel / Heavy Fuel Oil: NRCan Petroleum Prices, by-city monthly
#     average, 2025 (also NOT used as the model's active "Oil" price, which
#     comes from CA_END_USE_PRICES_GJ -- kept only for the "Other" average).
#   - Coal: EIA AEO2026 (no province-level Canadian coal price found).
#   - Coke: no separate Canadian coke price found; proxied with the Coal price.
#   - Still Gas and Petroleum Coke: priced as Natural Gas by
#     get_ca_fuel_price() (same base level and growth path), since refinery
#     still gas is used on-site and has no market price reference. The
#     Still_Gas entries below are used only in the "Other" province average.
#   - Wood Waste: EIA SEDS 2024 wood-waste fuel price, inflated 2024->2025
#     USD then converted to CAD.
#   - Other2: straight average of all fuels listed for that province.
# Only Heavy_Fuel_Oil, LPG, Coal, Coke, Wood_Waste, and Other are
# actually used as fallback prices below (Still_Gas only enters "Other").
# Natural_Gas, Electricity, and Diesel ("Oil") are excluded from the active
# lookup because those three come from the dynamically-imported CER
# workbooks instead.
# ---------------------------------------------------------------------------
USD_2024_TO_USD_2025 = 1.023   # US CPI inflation 2024->2025;
USD_2025_TO_CAD_2025 = USD_2025_TO_CAD  # same 2025-average Bank of Canada FX rate

_CA_HARDCODED_FUEL_PRICE_2025_CAD_MMBTU = {
    "ALBERTA": {"Natural_Gas": 9.968906682, "Electricity": 21.91688722, "Diesel": 39.04,
        "Heavy_Fuel_Oil": 39.99348404, "Still_Gas": 39.1956432, "LPG": 41.37,
        "Coal": 6.42 * USD_2025_TO_CAD_2025, "Coke": 6.42 * USD_2025_TO_CAD_2025,
        "Wood_Waste": 3.10 * USD_2024_TO_USD_2025 * USD_2025_TO_CAD_2025},
    "BRITISH COLUMBIA": {"Natural_Gas": 9.967851626, "Electricity": 23.83234121, "Diesel": 47.45,
        "Heavy_Fuel_Oil": 39.99348404, "Still_Gas": 49.02770913, "LPG": 59.34,
        "Coal": 6.42 * USD_2025_TO_CAD_2025, "Coke": 6.42 * USD_2025_TO_CAD_2025,
        "Wood_Waste": 3.10 * USD_2024_TO_USD_2025 * USD_2025_TO_CAD_2025},
    "SASKATCHEWAN": {"Natural_Gas": 10.83806173, "Electricity": 32.43642758, "Diesel": 40.16,
        "Heavy_Fuel_Oil": 39.99348404, "Still_Gas": 42.60305174, "LPG": 54.46,
        "Coal": 6.42 * USD_2025_TO_CAD_2025, "Coke": 6.42 * USD_2025_TO_CAD_2025,
        "Wood_Waste": 3.10 * USD_2024_TO_USD_2025 * USD_2025_TO_CAD_2025},
    "MANITOBA": {"Natural_Gas": 11.25196016, "Electricity": 18.72217796, "Diesel": 41.63,
        "Heavy_Fuel_Oil": 39.99348404, "Still_Gas": 42.61381331, "LPG": 59.38,
        "Coal": 6.42 * USD_2025_TO_CAD_2025, "Coke": 6.42 * USD_2025_TO_CAD_2025,
        "Wood_Waste": 3.10 * USD_2024_TO_USD_2025 * USD_2025_TO_CAD_2025},
    "ONTARIO": {"Natural_Gas": 11.61648198, "Electricity": 28.44177493, "Diesel": 40.01,
        "Heavy_Fuel_Oil": 40.06210557, "Still_Gas": 39.60605995, "LPG": 57.93,
        "Coal": 6.42 * USD_2025_TO_CAD_2025, "Coke": 6.42 * USD_2025_TO_CAD_2025,
        "Wood_Waste": 3.10 * USD_2024_TO_USD_2025 * USD_2025_TO_CAD_2025},
    "QUEBEC": {"Natural_Gas": 10.22539077, "Electricity": 19.75127948, "Diesel": 48.28,
        "Heavy_Fuel_Oil": 45.4596176, "Still_Gas": 53.44839335, "LPG": 62.11,
        "Coal": 6.42 * USD_2025_TO_CAD_2025, "Coke": 6.42 * USD_2025_TO_CAD_2025,
        "Wood_Waste": 3.10 * USD_2024_TO_USD_2025 * USD_2025_TO_CAD_2025},
}
for _d in _CA_HARDCODED_FUEL_PRICE_2025_CAD_MMBTU.values():
    _d["Other"] = sum(_d.values()) / len(_d)

# Map the user-facing keys above to this pipeline's TEMP_FUELS bucket names.
_CA_OTHER_FUEL_KEY_MAP = {
    "Heavy Fuel Oil":                "Heavy_Fuel_Oil",
    "Still Gas and Petroleum Coke":  "Still_Gas",
    "LPG and Gas Plant NGL":         "LPG",
    "Coal":                          "Coal",
    "Coke and Coke Oven Gas":        "Coke",
    "Wood Waste and Pulping Liquor": "Wood_Waste",
    "Other2":                        "Other",
}
_CA_OTHER_FUEL_BASE_PRICE_MMBTU_BY_PROVINCE = {
    prov: {bucket: vals[key] for bucket, key in _CA_OTHER_FUEL_KEY_MAP.items()}
    for prov, vals in _CA_HARDCODED_FUEL_PRICE_2025_CAD_MMBTU.items()
}
# These hardcoded prices are 2025-real CAD, not CA_YEAR (2023)-real like the
# CER series, so they're escalated relative to a 2025 anchor, not CA_YEAR.
OTHER_FUEL_PRICE_BASE_YEAR = 2025

def _aeo_fuel_ratio(fuel: str, scenario: str, year: int, base_year: int = OTHER_FUEL_PRICE_BASE_YEAR):
    """Fuel-SPECIFIC US EIA AEO 2026 price ratio for *year* relative to
    *base_year*, for the given scenario, from _AEO_PRICES (defined in
    03a_us_proxy_model_functions_stage2.py — the same AEO price set already
    used to escalate US-native prices for ALL fuels in this pipeline, per
    CANOE convention). Returns None if *fuel* has no _AEO_PRICES entry at
    all — doesn't happen for any of the 9 TEMP_FUELS buckets (see
    _AEO_FALLBACK_FUELS in 03a), so callers treat a None here as a hard
    error rather than falling back to anything CER-sourced.

    _AEO_PRICES covers all 9 TEMP_FUELS buckets: Natural Gas, Electricity,
    and "Diesel Fuel Oil, Light Fuel Oil and Kerosene" (Oil) have their own
    AEO series and are used for BOTH the growth trajectory AND (as of the
    pricing methodology below) provide the only forward-looking signal for
    those three fuels; Heavy Fuel Oil and Coal have their OWN distinct AEO
    trajectories; and LPG, Still Gas and Petroleum Coke, Coke and Coke Oven
    Gas, Wood Waste and Pulping Liquor, and Other2 inherit the AEO Natural
    Gas trajectory as their best available proxy (_AEO_FALLBACK_FUELS in
    03a) — i.e. every TEMP_FUELS bucket is escalated from the SAME AEO 2026
    outlook the US-native analysis uses, not a separately-sourced CA ratio."""
    sc = _ca_price_scenario_key(scenario)
    series = _AEO_PRICES.get((sc, fuel))
    if series is None:
        return None
    # _interp_year_series (not series.get()) so base_year values outside
    # AEO's own tabulated years (2025/2030/2040/2050) -- e.g. CA_YEAR
    # (2023), used as the base_year for Natural Gas/Electricity/Oil -- get
    # the correct clamped-to-2025 value instead of an exact-key-match
    # miss (series.get(2023) is always None, since 2023 isn't literally
    # one of AEO's 4 tabulated years).
    base = _interp_year_series(series, base_year)
    if base is None or base == 0:
        return None
    p = _interp_year_series(series, year)
    return p / base

# Maps every fuel-name spelling get_ca_fuel_price() is called with (the
# three price-key aliases AND the raw TEMP_FUELS bucket names) to its
# _AEO_PRICES key. The 7 non-price-key buckets already share their exact
# string with a native or fallback _AEO_PRICES entry (see
# _AEO_FALLBACK_FUELS in 03a) -- only the three price-key fuels need
# renaming (e.g. "Oil" -> the full AEO/TEMP_FUELS oil bucket name).
_CA_FUEL_TO_AEO_KEY = {
    "Natural_Gas": "Natural Gas",
    "Natural Gas": "Natural Gas",
    "Electricity": "Electricity",
    "Oil": "Diesel Fuel Oil, Light Fuel Oil and Kerosene",
    "Diesel Fuel Oil, Light Fuel Oil and Kerosene": "Diesel Fuel Oil, Light Fuel Oil and Kerosene",
    "Heavy Fuel Oil": "Heavy Fuel Oil",
    "Still Gas and Petroleum Coke": "Still Gas and Petroleum Coke",
    "LPG and Gas Plant NGL": "LPG and Gas Plant NGL",
    "Coal": "Coal",
    "Coke and Coke Oven Gas": "Coke and Coke Oven Gas",
    "Wood Waste and Pulping Liquor": "Wood Waste and Pulping Liquor",
    "Other2": "Other2",
}

# CA_YEAR (2023)-real CAD/MMBtu base price for Natural Gas / Electricity /
# Oil, BY PROVINCE, read directly off CER's own "Current" scenario at
# CA_YEAR -- the one real, historical/OBSERVED price point this pipeline
# still takes from CER (not a forecast: 2023 is GHGRP's own reporting year,
# the same base year every other part of this pipeline anchors to).
# Interpolation isn't actually needed here (CER's yearly grid has an exact
# 2023 row), but _interp_year_series is used anyway for consistency with
# every other price lookup in this file.
_CA_PRICE_KEY_BASE_MMBTU_BY_PROVINCE = {
    prov: {
        price_key: _interp_year_series(prov_prices[price_key], CA_YEAR) * GJ_PER_MMBTU
        for price_key in ("Natural Gas", "Electricity", "Oil")
    }
    for prov, prov_prices in CA_END_USE_PRICES_GJ["Current"].items()
}

# ─────────────────────────────────────────────────────────────────────────
# GCAM 6.0 NGFS Canada-native price trajectories (replaces AEO 2026 as the
# post-CA_YEAR growth-ratio source for Natural Gas, Electricity, Oil, and
# Coal -- the 4 TEMP_FUELS buckets GCAM's Canada region reports a price
# for). Still Gas and Petroleum Coke follows Natural Gas. The other 4
# buckets (Heavy Fuel Oil, LPG, Coke, Wood Waste/Other2) have no GCAM
# series and use the AEO ratio (_aeo_fuel_ratio()) below.
#
# SOURCE: NGFS Phase 5 Scenario Explorer (IIASA), region
# "GCAM 6.0 NGFS|Canada", Secondary Energy price variables
# (Price|Secondary Energy|Gases|Natural Gas, |Liquids|Oil, |Solids|Coal,
# |Electricity -- delivered/end-use prices, the right basis to compare
# against CER's own End-Use-Prices series, unlike Primary Energy which is
# closer to a wellhead/commodity price). Units US$2010/GJ in the source;
# converted to CAD2025/MMBtu at load time.
#
# The base-year price level is the SAME shared, CA_YEAR-anchored value
# used for both scenarios elsewhere in this file
# (_CA_PRICE_KEY_BASE_MMBTU_BY_PROVINCE for Gas/Electricity/Oil; the
# hardcoded fallback for Coal) -- only the forward-growth ratio differs by
# scenario, exactly like the AEO path it complements. No separate CER
# file is needed for this.
#
# NGFS scenario name -> pipeline scenario key mapping used here:
#   'Current Policies' -> Current Measures ('Current')
#   'Net Zero 2050'     -> Global Net-Zero ('Net_Zero' / 'Global_Net_Zero')
# High_ZTC (Stage 11's Pessimistic only) has no natural GCAM-scenario
# counterpart and stays on the AEO ratio unconditionally -- see the
# scenario check in get_ca_fuel_price() below.
GCAM_USD2010_GJ_TO_CAD2025_MMBTU = 1.48 * USD_2025_TO_CAD * GJ_PER_MMBTU  # 1.48: 2010->2025 USD (given); USD_2025_TO_CAD: given (1.41)

_GCAM_NGFS_CA_PRICES_USD2010_GJ = {
    ("Current Policies", "Natural Gas"): {2020: 6.468772, 2025: 6.860668, 2030: 6.614724, 2035: 6.555595, 2040: 6.612142, 2045: 6.718234, 2050: 6.936807},
    ("Net Zero 2050",    "Natural Gas"): {2020: 6.468772, 2025: 6.999907, 2030: 7.130399, 2035: 7.272608, 2040: 7.577036, 2045: 8.387875, 2050: 9.938354},
    ("Current Policies", "Electricity"): {2020: 29.059672, 2025: 27.323703, 2030: 27.062105, 2035: 27.560319, 2040: 27.689520, 2045: 27.472657, 2050: 27.324058},
    ("Net Zero 2050",    "Electricity"): {2020: 29.059672, 2025: 27.953151, 2030: 31.491384, 2035: 34.072244, 2040: 36.251848, 2045: 38.106431, 2050: 40.216318},
    ("Current Policies", "Oil"):         {2020: 19.127838, 2025: 19.126418, 2030: 18.943090, 2035: 18.607322, 2040: 18.372545, 2045: 18.121728, 2050: 17.714856},
    ("Net Zero 2050",    "Oil"):         {2020: 19.127838, 2025: 19.516668, 2030: 20.685094, 2035: 20.592914, 2040: 20.792509, 2045: 22.082713, 2050: 25.852624},
    ("Current Policies", "Coal"):        {2020: 2.406889, 2025: 2.385322, 2030: 2.394059, 2035: 2.399623, 2040: 2.394511, 2045: 2.397703, 2050: 2.402957},
    ("Net Zero 2050",    "Coal"):        {2020: 2.406889, 2025: 2.448705, 2030: 2.116117, 2035: 2.104710, 2040: 2.158776, 2045: 2.538226, 2050: 2.895768},
}
# Pre-converted to CAD2025/MMBtu so downstream lookups don't repeat the conversion.
_GCAM_NGFS_CA_PRICES_CAD_MMBTU = {
    key: {yr: v * GCAM_USD2010_GJ_TO_CAD2025_MMBTU for yr, v in series.items()}
    for key, series in _GCAM_NGFS_CA_PRICES_USD2010_GJ.items()
}

# TEMP_FUELS/_CA_FUEL_TO_AEO_KEY spelling -> GCAM fuel name, for the 4
# buckets GCAM covers. Anything not in this dict falls through to AEO.
_CA_FUEL_TO_GCAM_KEY = {
    "Natural Gas": "Natural Gas",
    "Electricity": "Electricity",
    "Diesel Fuel Oil, Light Fuel Oil and Kerosene": "Oil",
    "Coal": "Coal",
}
_GCAM_SCENARIO_NAME = {"Current": "Current Policies", "Net_Zero": "Net Zero 2050"}

def _gcam_fuel_ratio(gcam_fuel: str, scenario: str, year: int, base_year: int):
    """
    GCAM-sourced price ratio for *year* relative to *base_year*, for the
    given pipeline *scenario* ('Current' or 'Net_Zero' -- as already
    normalized by _ca_price_scenario_key()). Mirrors _aeo_fuel_ratio()'s
    shape exactly (same _interp_year_series() clamping behavior for a
    base_year like CA_YEAR/2023 that isn't one of GCAM's own tabulated
    years). Returns None for 'High_ZTC' (no GCAM counterpart -- caller
    falls back to AEO) or if the (scenario, fuel) pair has no series.
    """
    gcam_sc = _GCAM_SCENARIO_NAME.get(scenario)
    if gcam_sc is None:
        return None
    series = _GCAM_NGFS_CA_PRICES_CAD_MMBTU.get((gcam_sc, gcam_fuel))
    if series is None:
        return None
    base = _interp_year_series(series, base_year)
    if base is None or base == 0:
        return None
    p = _interp_year_series(series, year)
    return p / base
# ─────────────────────────────────────────────────────────────────────────

def get_ca_fuel_price(province: str, fuel: str, scenario: str, year: int) -> float:
    """
    Return a Canadian fuel price in 2025-real CAD/MMBtu for *province* /
    *fuel* / *scenario* / *year*.

    METHODOLOGY: every one of the 9 TEMP_FUELS buckets (Natural Gas,
    Electricity, Oil, Heavy Fuel Oil, Coal, LPG, Still Gas, Coke, Wood
    Waste, Other2) is priced as (a real, CA_YEAR-observed per-province
    base level) x (a fuel-specific growth ratio for the requested
    scenario/year, relative to CA_YEAR). Concretely --
      - Natural Gas / Electricity / Oil: base level is CER's OWN "Current"
        scenario at CA_YEAR (2023), by province
        (_CA_PRICE_KEY_BASE_MMBTU_BY_PROVINCE) — CER's real observed price,
        not any part of its forecast.
      - Heavy Fuel Oil, LPG, Coal, Coke, Wood Waste, Other2: base level is
        NRCan/EIA-SEDS-sourced per-province 2025 prices
        (_CA_OTHER_FUEL_BASE_PRICE_MMBTU_BY_PROVINCE), since neither CER
        nor GHGRP reports a price for any of them.
      - Still Gas and Petroleum Coke: priced exactly as Natural Gas (same
        base level and growth ratio), because refinery still gas has no
        independent market price reference.
    No CER price FORECAST is used anywhere in this pipeline — CER's
    End-Use-Prices workbooks are read ONLY for the CA_YEAR anchor above,
    and only the "Current" file at that. The SAME base-year level is used
    for every scenario; only the forward-growth ratio differs by scenario.

    GROWTH RATIO SOURCE: for Natural Gas, Electricity, Oil, and Coal, the
    growth ratio comes from GCAM 6.0 NGFS's Canada-native price
    trajectories (_gcam_fuel_ratio(), NGFS Phase 5 Scenario Explorer)
    rather than US EIA AEO 2026 (_aeo_fuel_ratio()) -- see the GCAM block
    just above this function. This is a genuine Canada-specific,
    carbon-price-bearing series (unlike AEO's US wellhead-price side
    case -- see below), used for BOTH Current Measures ('Current' ->
    GCAM's 'Current Policies') and Global Net-Zero
    ('Net_Zero'/'Global_Net_Zero' -> GCAM's 'Net Zero 2050'). Still Gas
    and Petroleum Coke follows Natural Gas. The other 4 TEMP_FUELS buckets
    (Heavy Fuel Oil, LPG, Coke, Wood Waste/Other2) have no GCAM series and
    use the AEO ratio, as does
    every fuel under the 'High_ZTC' scenario (Stage 11's Pessimistic
    only -- no GCAM counterpart exists for it).

    AEO's Net-Zero side case (used for the 4 non-GCAM buckets and
    High_ZTC) represents a wellhead/commodity price under faster
    clean-tech cost decline and does not embed a rising carbon price.
    GCAM's Net Zero 2050 series, used for the other 4 buckets, does embed
    one -- e.g. GCAM's Canada gas price rises ~40% under Net Zero 2050 by
    2050 relative to Current Policies, versus AEO's Net-Zero gas price for
    the same fuel coming out flat-to-lower than Current. Electrification's
    cost advantage under Net-Zero in this pipeline therefore comes through
    BOTH the grid emission factor (CanGrid-sourced) AND a fossil-fuel
    carbon-price signal for Gas/Electricity/Oil/Coal (not the 5
    AEO-only buckets).

    *fuel* accepts 'Natural_Gas', 'Electricity', 'Oil', or any raw
    TEMP_FUELS bucket name. *scenario* accepts 'Current', 'Net_Zero', or
    'Global_Net_Zero' (normalized via _ca_price_scenario_key()); an
    unrecognized scenario raises rather than silently defaulting.
    """
    if fuel == "Still Gas and Petroleum Coke":
        fuel = "Natural_Gas"
    sc = _ca_price_scenario_key(scenario)
    prov = str(province).upper().strip()
    price_key = _CA_PRICE_FUEL_KEY.get(fuel)
    if price_key is not None:
        base_mmbtu = _CA_PRICE_KEY_BASE_MMBTU_BY_PROVINCE.get(prov, {}).get(price_key)
        if base_mmbtu is None:
            raise ValueError(f"No CER {CA_YEAR} base price for province {prov!r} ({fuel!r}).")
    else:
        base_mmbtu = _CA_OTHER_FUEL_BASE_PRICE_MMBTU_BY_PROVINCE.get(prov, {}).get(fuel)
        if base_mmbtu is None:
            raise ValueError(f"Unrecognized fuel bucket {fuel!r} for province {prov!r} in get_ca_fuel_price().")
    aeo_key = _CA_FUEL_TO_AEO_KEY.get(fuel)
    if aeo_key is None:
        raise ValueError(f"Unrecognized fuel bucket {fuel!r} in get_ca_fuel_price().")
    base_year = CA_YEAR if price_key is not None else OTHER_FUEL_PRICE_BASE_YEAR

    # Prefer GCAM's Canada-native ratio for the 4 fuels it covers, under
    # 'Current'/'Net_Zero' only (High_ZTC has no GCAM counterpart and
    # always falls through to AEO below).
    ratio = None
    gcam_fuel = _CA_FUEL_TO_GCAM_KEY.get(aeo_key)
    if gcam_fuel is not None and sc != "High_ZTC":
        ratio = _gcam_fuel_ratio(gcam_fuel, sc, year, base_year=base_year)
    if ratio is None:
        ratio = _aeo_fuel_ratio(aeo_key, scenario, year, base_year=base_year)
    if ratio is None:
        raise ValueError(f"No price ratio (GCAM or AEO) for fuel {aeo_key!r}, scenario {sc!r}.")
    return base_mmbtu * ratio

# FUEL_PRICE[province] = {"Natural_Gas", "Electricity", "Oil"} in 2025-real
# CAD/MMBtu at CA_YEAR (2023) — the base-year price used wherever a function
# is called without an explicit scenario/year override (matched-facility
# Stage 2c diagnostics, unmatched-facility Stage 3b baseline LCOH). Current
# and Net_Zero are identical at CA_YEAR (both clamp to the 2025 AEO ratio of
# 1.0 at that year, times the CER-observed 2025 province base): the base
# price itself, not just the ratio, is defined at 2025.
FUEL_PRICE = {
    prov: {
        "Natural_Gas": get_ca_fuel_price(prov, "Natural_Gas", "Current", CA_YEAR),
        "Electricity": get_ca_fuel_price(prov, "Electricity", "Current", CA_YEAR),
        "Oil":         get_ca_fuel_price(prov, "Oil",         "Current", CA_YEAR),
    }
    for prov in _CA_PRICE_PROVINCE_TO_UPPER.values()
}
PROVINCE_TAX = {"BRITISH COLUMBIA": 0.12, "MANITOBA": 0.12, "ONTARIO": 0.115,
                "SASKATCHEWAN": 0.12, "ALBERTA": 0.08, "QUEBEC": 0.115}
FEDERAL_TAX = 0.28

NG_BOILER_PARAMS_CAD = {
    "IF": 1.8,
    "cost_min": {"C0": 58473.6  * USD_2025_TO_CAD, "S0": 2543, "n": 0.8431, "maint_frac": 0.0111},
    "cost_max": {"C0": 701496.2 * USD_2025_TO_CAD, "S0": 1969, "n": 0.8431, "maint_frac": 0.0444},
}
ELECTRODE_BOILER_PARAMS_CAD = {
    "IF": 1.8,
    "cost_min": {"C0": 130000 * USD_2025_TO_CAD, "S0": 1780, "n": 0.8431, "maint_frac": 0.0056},
    "cost_max": {"C0": 435000 * USD_2025_TO_CAD, "S0": 1700, "n": 0.8431, "maint_frac": 0.0056},
}
LOW_PROCESS_OVEN_PARAMS_CAD = {
    "IF": 1.5,
    "cost_min": {"C0": 60000 * USD_2025_TO_CAD, "S0": 57.6, "n": 0.6476, "maint_frac": 0.0167},
    "cost_max": {"C0": 85000 * USD_2025_TO_CAD, "S0": 57.6, "n": 0.6476, "maint_frac": 0.08},
}

# Un-suffixed aliases used by Stage 8 MAC
NG_BOILER_PARAMS        = NG_BOILER_PARAMS_CAD
ELECTRODE_BOILER_PARAMS = ELECTRODE_BOILER_PARAMS_CAD
LOW_PROCESS_OVEN_PARAMS = LOW_PROCESS_OVEN_PARAMS_CAD

def calculate_ng_boiler_lcoh_cad(boiler_heat_by_fuel, capacity_kw, province,
                                    scenario="Current", year=CA_YEAR, price_fn=None):
    """Return NG-boiler-CAPEX-curve LCOH in 2025 CAD/MMBtu.

    *boiler_heat_by_fuel*: {fuel: useful_heat_pj} for the facility's ACTUAL
    reported boiler-share fuel mix (see compute_boiler_heat_by_fuel_ca()/
    compute_boiler_heat_by_fuel_us() in
    03a_us_proxy_model_functions_stage2.py) — NOT an assumption that the
    facility burns 100% Natural Gas. Each fuel's own useful-heat share is
    converted back to fuel-input PJ using that SAME fuel's own
    BOILER_EFFICIENCY (+ STEAM_DIST_EFF), then priced at that fuel's own
    CAD/MMBtu trajectory. A plain float is also accepted as a shortcut for
    quick one-off calls, and is treated as a 100% Natural Gas price.

    CAPEX and fixed O&M are the same regardless of fuel mix: every facility
    is costed on the NG boiler cost curve (NG_BOILER_PARAMS_CAD), since no
    dedicated boiler capex curve exists in this pipeline for the other 8
    TEMP_FUELS buckets (see README "Known limitations"). Only the fuel/opex
    side is fuel-mix-specific.

    *scenario*/*year*: which CAD/MMBtu price trajectory to read each fuel
    at (via *price_fn*, default get_ca_fuel_price — still real 2025 CAD
    either way). Defaults to the base year (CA_YEAR) under the Current
    Measures scenario, i.e. the same price point FUEL_PRICE was built from,
    so callers that don't need scenario/year escalation get equivalent
    base-year pricing without having to pass it explicitly.
    """
    if isinstance(boiler_heat_by_fuel, dict):
        boiler_heat_by_fuel = {f: v for f, v in boiler_heat_by_fuel.items() if v}
    else:
        boiler_heat_by_fuel = {"Natural Gas": float(boiler_heat_by_fuel or 0.0)}
    total_heat_pj = sum(boiler_heat_by_fuel.values())
    if total_heat_pj <= 0 or capacity_kw <= 0: return np.nan
    price_fn = price_fn or get_ca_fuel_price
    capital_cost, fixed_om = _scale_cost(NG_BOILER_PARAMS_CAD, capacity_kw)
    fuel_cost_yr = 0.0
    for fuel, heat_pj in boiler_heat_by_fuel.items():
        if heat_pj <= 0: continue
        eff = BOILER_EFFICIENCY.get(fuel, 0.70)
        fuel_burned_pj = heat_pj / (eff * STEAM_DIST_EFF)
        fuel_cost_yr += fuel_burned_pj * PJ_TO_MMBTU * price_fn(province, fuel, scenario, year)
    annual_heat_mmbtu = total_heat_pj * PJ_TO_MMBTU
    tax_rate = FEDERAL_TAX + PROVINCE_TAX[province]
    pv_costs, pv_heat = capital_cost, 0.0
    for yr_i in range(1, LIFETIME + 1):
        tax_shield = capital_cost * _depreciation(yr_i) * tax_rate
        pv_costs += (fuel_cost_yr + fixed_om - tax_shield) / ((1 + DISCOUNT_RATE) ** yr_i)
        pv_heat  += annual_heat_mmbtu / ((1 + DISCOUNT_RATE) ** yr_i)
    return np.nan if pv_heat == 0 else pv_costs / pv_heat

def calculate_electrode_boiler_lcoh_cad(useful_heat_pj, capacity_kw, province,
                                         elec_price_override=None):
    """Return electrode boiler LCOH in 2025 CAD/MMBtu.
    *elec_price_override*: if supplied, replaces the base-year 2025 electricity
    price from FUEL_PRICE so callers can pass a scenario/year-escalated price
    (still in real 2025 CAD — e.g. from get_ca_fuel_price(), CER-sourced) for
    future-year comparisons.
    """
    if useful_heat_pj <= 0 or capacity_kw <= 0: return np.nan
    capital_cost, fixed_om = _scale_cost(ELECTRODE_BOILER_PARAMS_CAD, capacity_kw)
    # STEAM_DIST_EFF is applied symmetrically with the NG boiler calc: both
    # technologies feed the same downstream steam distribution network, so
    # the distribution loss applies to both, not just the NG case.
    elec_needed_pj = useful_heat_pj / (ELECTRODE_EFF * STEAM_DIST_EFF)
    elec_price = elec_price_override if elec_price_override is not None else FUEL_PRICE[province]["Electricity"]
    elec_cost_yr   = elec_needed_pj * PJ_TO_MMBTU * elec_price
    annual_heat_mmbtu = useful_heat_pj * PJ_TO_MMBTU
    tax_rate = FEDERAL_TAX + PROVINCE_TAX[province]
    pv_costs, pv_heat = capital_cost, 0.0
    for year in range(1, LIFETIME + 1):
        tax_shield = capital_cost * _depreciation(year) * tax_rate
        pv_costs += (elec_cost_yr + fixed_om - tax_shield) / ((1 + DISCOUNT_RATE) ** year)
        pv_heat  += annual_heat_mmbtu / ((1 + DISCOUNT_RATE) ** year)
    return np.nan if pv_heat == 0 else pv_costs / pv_heat

def calculate_ng_boiler_lcoh_cad_components(boiler_heat_by_fuel, capacity_kw, province,
                                             scenario="Current", year=CA_YEAR, price_fn=None):
    """Same inputs as calculate_ng_boiler_lcoh_cad(), but returns the
    (capital, fixed_om, variable) levelized CAD/MMBtu breakdown instead of
    the single total. Uses the same shared _lcoh_pv_components() engine as
    the USD *_components() functions, so capital + fixed_om + variable ==
    calculate_ng_boiler_lcoh_cad(...) exactly."""
    if isinstance(boiler_heat_by_fuel, dict):
        boiler_heat_by_fuel = {f: v for f, v in boiler_heat_by_fuel.items() if v}
    else:
        boiler_heat_by_fuel = {"Natural Gas": float(boiler_heat_by_fuel or 0.0)}
    total_heat_pj = sum(boiler_heat_by_fuel.values())
    if total_heat_pj <= 0 or capacity_kw <= 0: return np.nan, np.nan, np.nan
    price_fn = price_fn or get_ca_fuel_price
    capital_cost, fixed_om = _scale_cost(NG_BOILER_PARAMS_CAD, capacity_kw)
    fuel_cost_yr = 0.0
    for fuel, heat_pj in boiler_heat_by_fuel.items():
        if heat_pj <= 0: continue
        eff = BOILER_EFFICIENCY.get(fuel, 0.70)
        fuel_burned_pj = heat_pj / (eff * STEAM_DIST_EFF)
        fuel_cost_yr += fuel_burned_pj * PJ_TO_MMBTU * price_fn(province, fuel, scenario, year)
    annual_heat_mmbtu = total_heat_pj * PJ_TO_MMBTU
    tax_rate = FEDERAL_TAX + PROVINCE_TAX[province]
    return _lcoh_pv_components(capital_cost, fixed_om, fuel_cost_yr,
                                annual_heat_mmbtu, tax_rate)

def calculate_electrode_boiler_lcoh_cad_components(useful_heat_pj, capacity_kw, province,
                                                     elec_price_override=None):
    if useful_heat_pj <= 0 or capacity_kw <= 0: return np.nan, np.nan, np.nan
    capital_cost, fixed_om = _scale_cost(ELECTRODE_BOILER_PARAMS_CAD, capacity_kw)
    # STEAM_DIST_EFF is applied symmetrically with the NG boiler calc — both
    # technologies feed the same downstream steam distribution network.
    elec_needed_pj = useful_heat_pj / (ELECTRODE_EFF * STEAM_DIST_EFF)
    elec_price = elec_price_override if elec_price_override is not None else FUEL_PRICE[province]["Electricity"]
    elec_cost_yr = elec_needed_pj * PJ_TO_MMBTU * elec_price
    annual_heat_mmbtu = useful_heat_pj * PJ_TO_MMBTU
    tax_rate = FEDERAL_TAX + PROVINCE_TAX[province]
    return _lcoh_pv_components(capital_cost, fixed_om, elec_cost_yr,
                                annual_heat_mmbtu, tax_rate)

# Initialise heat-sizing and CAD LCOH columns for matched facilities.
# USD LCOH columns are retained only for the Stage 2d diagnostic output;
# they play no role in any downstream Canadian analysis (Stages 5-10).
matched_init_cols = [
    "Low_Process_Heat_PJ", "Low_Process_Heat_kW",
    "NG_Boiler_LCOH_USD_per_GJ", "Electrode_Boiler_LCOH_USD_per_GJ",  # diagnostic only
    "NG_Boiler_Fuel_Consumed_PJ", "Electrode_Boiler_Electricity_Consumed_PJ",
    "Medium_Process_Heat_PJ", "High_Process_Heat_PJ",
    "Boiler_Useful_Heat_PJ", "Boiler_Capacity_kW",
]
for col in matched_init_cols:
    ghgrp[col] = np.nan

# Also initialise the CAD LCOH columns that Stage 3b normally writes for
# unmatched facilities; matched facilities will write into the same columns.
for col in ["NG_Boiler_LCOH_CAD_per_GJ", "Electrode_Boiler_LCOH_CAD_per_GJ"]:
    if col not in ghgrp.columns:
        ghgrp[col] = np.nan

for idx, row in ghgrp[ghgrp["is_us_matched"]].iterrows():
    us_id    = str(row["US_Facility_ID"])
    us_naics = us_naics_lookup.get(us_id, str(row["naics_original"]))
    state_raw = us_info_lookup.get(us_id, {}).get("state_raw", "")

    # Heat sizing uses US-proxy NAICS for boiler/process split (from NREL).
    # Low/Medium/High_Process_Heat_PJ remain BOILER+PROCESS combined useful
    # heat per tier (used by Stage 5 reporting and the Stage 8 MAC stage
    # sizing, unchanged). For LCOH/breakeven — which compare a fossil BOILER
    # against an electrode boiler — we instead size on Boiler_Useful_Heat_PJ:
    # the boiler-share-only useful heat, summed across ALL THREE tiers, via
    # compute_total_boiler_heat_us(). This captures boiler fuel sitting in
    # the Medium/High tiers (e.g. a 300°C industrial steam boiler), which is
    # part of the LCOH/breakeven economics even though it isn't a Low-tier
    # facility.
    low_heat  = sum(fuel_pj_to_useful_heat(f, float(row.get(f"{f}_Low",    0) or 0), us_naics, "Low") for f in TEMP_FUELS)
    med_heat  = sum(fuel_pj_to_useful_heat(f, float(row.get(f"{f}_Medium", 0) or 0), us_naics, "Medium") for f in TEMP_FUELS)
    high_heat = sum(fuel_pj_to_useful_heat(f, float(row.get(f"{f}_High",   0) or 0), us_naics, "High") for f in TEMP_FUELS)
    capacity_kw = low_heat * PJ_TO_KW

    boiler_heat_pj = compute_total_boiler_heat_us(row)
    boiler_capacity_kw = boiler_heat_pj * PJ_TO_KW

    ghgrp.loc[idx, "Low_Process_Heat_PJ"]    = low_heat
    ghgrp.loc[idx, "Medium_Process_Heat_PJ"] = med_heat
    ghgrp.loc[idx, "High_Process_Heat_PJ"]   = high_heat
    ghgrp.loc[idx, "Low_Process_Heat_kW"]    = capacity_kw
    ghgrp.loc[idx, "Boiler_Useful_Heat_PJ"]  = boiler_heat_pj
    ghgrp.loc[idx, "Boiler_Capacity_kW"]     = boiler_capacity_kw
    ghgrp.loc[idx, "NG_Boiler_Fuel_Consumed_PJ"]               = (
        boiler_heat_pj / (BOILER_EFFICIENCY["Natural Gas"] * STEAM_DIST_EFF) if boiler_heat_pj > 0 else np.nan)
    ghgrp.loc[idx, "Electrode_Boiler_Electricity_Consumed_PJ"] = (
        boiler_heat_pj / ELECTRODE_EFF if boiler_heat_pj > 0 else np.nan)

    if boiler_capacity_kw <= 0:
        continue

    # ── Diagnostic USD LCOH (stored for reference only, not used downstream) ──
    # 2025 = AEO's own base year (all _AEO_PRICES/AEO_PRICE_RATIO series are
    # normalized to 2025=1.0), so this is an unescalated base-year price.
    elec_price_usd = us_elec_price_usd_kwh(state_raw)
    ng_lcoh_usd    = calculate_ng_boiler_lcoh_usd(
        compute_boiler_heat_by_fuel_us(row), boiler_capacity_kw,
        lambda f: get_us_ca_bucket_fuel_price(f, state_raw, "Current", 2025))
    eb_lcoh_usd    = calculate_electrode_boiler_lcoh_usd(boiler_heat_pj, boiler_capacity_kw, elec_price_usd)
    ghgrp.loc[idx, "NG_Boiler_LCOH_USD_per_GJ"]        = (ng_lcoh_usd  / GJ_PER_MMBTU if not np.isnan(ng_lcoh_usd)  else np.nan)
    ghgrp.loc[idx, "Electrode_Boiler_LCOH_USD_per_GJ"] = (eb_lcoh_usd  / GJ_PER_MMBTU if not np.isnan(eb_lcoh_usd)  else np.nan)

    # ── CAD LCOH — Canadian province prices, tax rates, CAD capital costs ──
    # These are the values that flow into all downstream analyses (Stages 5-10).
    province = row["province"]   # already upper-stripped in Stage 1
    if province not in FUEL_PRICE:
        continue
    ng_cap, ng_fom, ng_var = calculate_ng_boiler_lcoh_cad_components(
        compute_boiler_heat_by_fuel_us(row), boiler_capacity_kw, province)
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

print(f"  CAD LCOH (CA economics) computed for "
      f"{ghgrp.loc[ghgrp['is_us_matched'], 'NG_Boiler_LCOH_CAD_per_GJ'].notna().sum()} matched facilities.")
print(f"  (USD LCOH diagnostic retained for "
      f"{ghgrp.loc[ghgrp['is_us_matched'], 'NG_Boiler_LCOH_USD_per_GJ'].notna().sum()} matched facilities.)")

# 2d. US electrification & breakeven
CONV_FACTOR = 293.071
ANALYSIS_YEARS_US = [2023, 2030, 2040, 2050]
ANALYSIS_YEARS_CA = [2023, 2030, 2040, 2050]
STAGE_PLOT_YEARS = ANALYSIS_YEARS_CA   # alias used by the CA province margin heatmap

# Bucket-level US EF, derived by averaging the granular EPA factors that
# map into each CA bucket via US_FUEL_TO_CA. Used anywhere downstream that
# needs an EF for an already-bucketed fuel column (breakeven, MAC baseline).
US_BUCKET_EF_T_PJ = {}
for ca_bucket in TEMP_FUELS:
    granular = [f for f, b in US_FUEL_TO_CA.items() if b == ca_bucket and f in US_EPA_EF_T_PJ]
    US_BUCKET_EF_T_PJ[ca_bucket] = (
        float(np.mean([US_EPA_EF_T_PJ[f] for f in granular])) if granular
        else CA_EMISSION_FACTORS_T_PJ.get(ca_bucket, CA_EMISSION_FACTORS_T_PJ["Natural Gas"])
    )

def compute_blended_wef_eta_us(row):
    """Return (blended_EF_kg_MMBtu, blended_boiler_efficiency) for US breakeven.
    Boilers can operate across Low, Medium, and High temperature tiers — e.g.
    industrial steam boilers at 200-500°C fall in the Medium tier.  We therefore
    accumulate only the BOILER SHARE of each tier's fuel (via resolve_bp_shares
    using the US NAICS), rather than assuming all boiler fuel is Low-tier only.
    Process heat fuel (the process share of each tier) is excluded because the
    breakeven compares fossil boiler vs electrode boiler specifically.
    """
    naics_us = str(row.get("naics_str", "")).split(".")[0].strip()
    num_ef = num_eta = den = 0.0
    for tier in ("Low", "Medium", "High"):
        bp = resolve_bp_shares(naics_us, tier)
        boiler_share = bp["Boiler_Share"]
        for fuel in TEMP_FUELS:
            qty = float(row.get(f"{fuel}_{tier}", 0.0) or 0.0)
            if qty <= 0: continue
            boiler_qty = qty * boiler_share
            if boiler_qty <= 0: continue
            ef_kg_mmbtu = US_BUCKET_EF_T_PJ.get(fuel, US_BUCKET_EF_T_PJ["Natural Gas"]) * 1000.0 / PJ_TO_MMBTU
            eta = BOILER_EFFICIENCY.get(fuel, 0.70)
            num_ef  += boiler_qty * ef_kg_mmbtu
            num_eta += boiler_qty * eta
            den     += boiler_qty
    if den == 0:
        return US_BUCKET_EF_T_PJ["Natural Gas"] * 1000.0 / PJ_TO_MMBTU, BOILER_EFFICIENCY["Natural Gas"]
    return num_ef / den, num_eta / den

def breakeven(ef_fuel_kg_mmbtu, eta_boiler, ef_grid_kg_kwh, elec_eff):
    """Fossil-boiler vs. electrode-boiler emissions breakeven, per Eq. A27's
    grid-EF threshold: electrifying reduces emissions iff ef_grid_kg_kwh is
    below eboiler_rhs_kg_per_kWh (equivalently, fuel_term > eb_rhs below).
    PRECONDITION (not checked here): eta_boiler and elec_eff must both be
    > 0, since both are divisors. This holds at every current call site --
    eta_boiler always comes from compute_blended_wef_eta_ca()/_us() (both
    guarded to fall back to BOILER_EFFICIENCY["Natural Gas"], never 0, when
    their own denominator would be 0), and elec_eff is always the fixed
    constant ELECTRODE_EFF -- but that safety lives in the CALLERS, not
    here. A future caller passing either as 0 would raise ZeroDivisionError
    rather than fail silently, which is preferable to a NaN/inf sneaking
    into a breakeven result -- but if a caller ever legitimately needs to
    pass an unguaranteed value, guard it before calling, not after."""
    fuel_term = ef_fuel_kg_mmbtu / (eta_boiler * CONV_FACTOR)
    eb_rhs = ef_grid_kg_kwh / elec_eff
    return {"fuel_term_kg_per_kWh": round(fuel_term, 8), "eboiler_rhs_kg_per_kWh": round(eb_rhs, 8),
            "eboiler_delta": round(fuel_term - eb_rhs, 8), "eboiler_reduces_emissions": fuel_term > eb_rhs}

us_breakeven_rows = []
for idx, row in ghgrp[ghgrp["is_us_matched"]].iterrows():
    # Gate on TOTAL boiler heat (Low+Medium+High boiler share), not Low only —
    # compute_blended_wef_eta_us() already blends boiler fuel/eta across all
    # three tiers, so a facility with zero Low-tier heat but real Medium/High
    # boiler heat (e.g. a 300°C industrial steam boiler) should still be
    # included. capacity_kw is sized off this same total-boiler-heat basis
    # (rather than Low_Process_Heat_kW) so it reflects the boiler fleet the
    # breakeven is actually describing.
    total_boiler_heat_pj = compute_total_boiler_heat_us(row)
    if total_boiler_heat_pj <= 0:
        continue
    capacity_kw = total_boiler_heat_pj * PJ_TO_KW
    us_id     = str(row["US_Facility_ID"])
    state_raw = us_info_lookup.get(us_id, {}).get("state_raw", "")
    wef_kg_mmbtu, eta_boiler = compute_blended_wef_eta_us(row)
    for scenario in ["Current", "Net_Zero"]:
        for year in ANALYSIS_YEARS_US:
            ef_grid = us_grid_ef_scenario(state_raw, year, scenario)
            # The breakeven spans all tiers' boiler share (per the gate above),
            # so the electrical efficiency used here is ELECTRODE_EFF — this
            # breakeven compares fossil boiler vs. electrode boiler
            # specifically, not an EAF (MED_HIGH_ELEC_EFF applies only to the
            # separate MAC electrification stage).
            stage_eff = ELECTRODE_EFF
            bk = breakeven(wef_kg_mmbtu, eta_boiler, ef_grid, stage_eff)
            us_breakeven_rows.append({"ca_facility_id": row["facility_id"], "us_facility_id": us_id,
                                       "state": state_raw, "scenario": scenario, "year": year,
                                       "US_grid_EF_kg_kWh": round(ef_grid, 5),
                                       "Blended_EF_fuel_kg_per_MMBtu": round(wef_kg_mmbtu, 4),
                                       "Blended_eta_boiler": round(eta_boiler, 4),
                                       "Total_Boiler_Heat_PJ": round(total_boiler_heat_pj, 6),
                                       "Boiler_Capacity_kW": round(capacity_kw, 2),
                                       **bk})
us_breakeven_df = pd.DataFrame(us_breakeven_rows)
# NOTE: us_breakeven_df uses the ISO-region-approximate US_GRID_EF_2023_KG_KWH
# (built at startup, before Stage 10 replaces it with real eGRID 2023 values).
# This is intentional: the CA-proxy diagnostic reflects the grid EF table that
# was in effect when the CA-matched facilities were processed.  Stage 10 builds
# a separate us_native_breakeven_df using the real eGRID table.
if not us_breakeven_df.empty:
    us_breakeven_df.to_excel(OUTPUT_DIR / "us_proxy_breakeven_results.xlsx", index=False)
    print("  Saved: us_proxy_breakeven_results.xlsx")
