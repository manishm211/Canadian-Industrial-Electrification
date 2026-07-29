"""
03b_us_proxy_model_pricing_execution_stage2.py

STAGE 2 (pricing + execution, part 2/2) — Fuel/electricity price-ratio and
price-scaling functions across scenarios/years, CAD-converted LCOH function
aliases, breakeven() calculation, and the execution loop over matched facilities
that writes us_proxy_breakeven_results.xlsx.

CORE LOGIC: the breakeven() formula and the scenario/year price-scaling logic
drive every downstream LCOH and MAC number, so they are the most important
functions in this file to understand.

This file is one stage in a 12-file pipeline (01-10, with 03/08 split into
a/b parts). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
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
# forward reference that is perfectly valid in the original single-file
# script since Python resolves function globals at call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace, exactly like the
# original monolithic script. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   AEO_US_GRANULAR_RATIO, BOILER_EFFICIENCY, CA_EMISSION_FACTORS_T_PJ, CA_FUEL_PRICE_CURRENT_FILE, CA_FUEL_PRICE_NET_ZERO_FILE, CA_YEAR, DISCOUNT_RATE, MED_HIGH_ELEC_EFF, ELECTRODE_EFF, GJ_PER_MMBTU, LIFETIME, PJ_TO_KW, PJ_TO_MMBTU, STEAM_DIST_EFF, TEMP_FUELS, USD_2025_TO_CAD, US_EPA_EF_T_PJ, US_FUEL_TO_CA, _AEO_PRICES, _AEO_US_GRANULAR_PRICES, _US_GRANULAR_TO_AEO_KEY, _depreciation, _lcoh_pv_components, _scale_cost, calculate_electrode_boiler_lcoh_usd, calculate_ng_boiler_lcoh_usd, compute_total_boiler_heat_us, fuel_pj_to_useful_heat, ghgrp, np, pd, resolve_bp_shares, us_elec_price_usd_kwh, us_grid_ef_scenario, us_info_lookup, us_naics_lookup, us_ng_price_usd_mmbtu
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '03a_us_proxy_model_functions_stage2.py'

_REQUIRED_NAMES = [
    'AEO_US_GRANULAR_RATIO',
    'BOILER_EFFICIENCY',
    'CA_EMISSION_FACTORS_T_PJ',
    'CA_FUEL_PRICE_CURRENT_FILE',
    'CA_FUEL_PRICE_NET_ZERO_FILE',
    'CA_YEAR',
    'DISCOUNT_RATE',
    'MED_HIGH_ELEC_EFF',
    'ELECTRODE_EFF',
    'GJ_PER_MMBTU',
    'LIFETIME',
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
# original monolithic script (e.g. loop/helper variables inside def bodies),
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
    # Also accept the CA-scenario name "Canada_Net_Zero" → "Net_Zero" for safety
    sc = "Net_Zero" if scenario in ("Net_Zero", "Canada_Net_Zero") else "Current"
    sc_ratios = AEO_US_GRANULAR_RATIO.get(sc, AEO_US_GRANULAR_RATIO.get("Current", {}))
    ratios = sc_ratios.get(aeo_key, sc_ratios.get("Natural Gas (AEO)", {}))
    if not ratios:
        return 1.0
    yrs = sorted(ratios.keys())
    if year <= yrs[0]:
        return ratios[yrs[0]]
    if year >= yrs[-1]:
        return ratios[yrs[-1]]
    lo = max(y for y in yrs if y <= year)
    hi = min(y for y in yrs if y >= year)
    if lo == hi:
        return ratios[lo]
    frac = (year - lo) / (hi - lo)
    return ratios[lo] + frac * (ratios[hi] - ratios[lo])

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
    sc = "Net_Zero" if scenario in ("Net_Zero", "Canada_Net_Zero") else "Current"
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
    yrs = sorted(ratios.keys())
    if year <= yrs[0]:
        return ratios[yrs[0]]
    if year >= yrs[-1]:
        return ratios[yrs[-1]]
    lo = max(y for y in yrs if y <= year)
    hi = min(y for y in yrs if y >= year)
    if lo == hi:
        return ratios[lo]
    frac = (year - lo) / (hi - lo)
    return ratios[lo] + frac * (ratios[hi] - ratios[lo])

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
# scenario keys: "Current", "Net_Zero" (the file names / underlying CER
# scenarios; "Canada_Net_Zero" used elsewhere in the pipeline is normalized
# to "Net_Zero" by _ca_price_scenario_key() below).
CA_END_USE_PRICES_GJ = {
    "Current":  _load_ca_end_use_prices_gj(CA_FUEL_PRICE_CURRENT_FILE),
    "Net_Zero": _load_ca_end_use_prices_gj(CA_FUEL_PRICE_NET_ZERO_FILE),
}

_CA_VALID_SCENARIOS = ("Current", "Net_Zero", "Canada_Net_Zero")

def _ca_price_scenario_key(scenario: str) -> str:
    """Normalize any scenario label used across the pipeline ('Current',
    'Net_Zero', 'Canada_Net_Zero') to the two keys CA_END_USE_PRICES_GJ uses.
    Raises on anything else instead of silently defaulting to 'Current' —
    a typo'd or new scenario label should be caught immediately, not
    silently priced as business-as-usual."""
    if scenario not in _CA_VALID_SCENARIOS:
        raise ValueError(
            f"Unrecognized CA price scenario {scenario!r}; expected one of {_CA_VALID_SCENARIOS}"
        )
    return "Net_Zero" if scenario in ("Net_Zero", "Canada_Net_Zero") else "Current"

# FUEL_PRICE keys -> CA_END_USE_PRICES_GJ fuel labels. "Diesel Fuel Oil,
# Light Fuel Oil and Kerosene" is the TEMP_FUELS bucket this pipeline uses
# for what StatCan/CER call "Oil" (see FUELS mapping in
# 01_setup_constants_and_price_lookups.py / Stage 3's "Oil" -> that bucket).
_CA_PRICE_FUEL_KEY = {
    "Natural_Gas": "Natural Gas",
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
#   - Still Gas: proxied with the Gasoline price (both refinery products).
#   - Wood Waste: EIA SEDS 2024 wood-waste fuel price, inflated 2024->2025
#     USD then converted to CAD.
#   - Other2: straight average of all fuels listed for that province.
# Only Heavy_Fuel_Oil, Still_Gas, LPG, Coal, Coke, Wood_Waste, and Other are
# actually used as fallback prices below -- Natural_Gas, Electricity, and
# Diesel ("Oil") are excluded from the active lookup because those three
# come from the dynamically-imported CER workbooks instead.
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

def _ca_ng_ratio(scenario: str, year: int, base_year: int = CA_YEAR) -> float:
    """CA-wide Natural Gas price ratio for *year* relative to *base_year*,
    averaged across the 6 in-scope provinces, for the given scenario.
    Used only to scale the "other" TEMP_FUELS that have no CER price series
    of their own (see _CA_OTHER_FUEL_BASE_PRICE_MMBTU_BY_PROVINCE)."""
    sc = _ca_price_scenario_key(scenario)
    provs = CA_END_USE_PRICES_GJ[sc]
    base_vals = [provs[p]["Natural Gas"].get(base_year) for p in provs
                 if provs[p]["Natural Gas"].get(base_year) is not None]
    if not base_vals:
        return 1.0
    base = sum(base_vals) / len(base_vals)
    yr_vals = [provs[p]["Natural Gas"].get(year) for p in provs if provs[p]["Natural Gas"].get(year) is not None]
    if not yr_vals or base == 0:
        return 1.0
    yr_avg = sum(yr_vals) / len(yr_vals)
    return yr_avg / base

def get_ca_fuel_price(province: str, fuel: str, scenario: str, year: int) -> float:
    """
    Return a Canadian fuel price in 2025-real CAD/MMBtu for *province* /
    *fuel* / *scenario* / *year*.

    *fuel* = 'Natural_Gas', 'Electricity', or 'Oil' (also accepts the raw
    TEMP_FUELS bucket name 'Diesel Fuel Oil, Light Fuel Oil and Kerosene' as
    an alias for 'Oil') are read DIRECTLY from CA_END_USE_PRICES_GJ — the CER
    End-Use-Prices workbooks — for the requested year (2005-2050 all present,
    no interpolation needed for this pipeline's ANALYSIS_YEARS_CA).

    Any other TEMP_FUELS bucket (Heavy Fuel Oil, Coal, LPG and Gas Plant NGL,
    Still Gas and Petroleum Coke, Coke and Coke Oven Gas, Wood Waste and
    Pulping Liquor, Other2) has no CER-reported CAD price of its own, so its
    2025 per-province base price (see
    _CA_OTHER_FUEL_BASE_PRICE_MMBTU_BY_PROVINCE) is escalated using this
    pipeline's own CA Natural Gas ratio (_ca_ng_ratio) rather than a separate
    US-AEO trajectory.

    *scenario* accepts 'Current', 'Net_Zero', or 'Canada_Net_Zero'
    (normalized internally — see _ca_price_scenario_key()); an unrecognized
    scenario raises rather than silently defaulting.
    """
    sc = _ca_price_scenario_key(scenario)
    prov = str(province).upper().strip()
    price_key = _CA_PRICE_FUEL_KEY.get(fuel)
    if price_key is not None:
        prov_prices = CA_END_USE_PRICES_GJ.get(sc, {}).get(prov)
        if prov_prices is not None:
            series = prov_prices[price_key]
            if year in series:
                price_gj = series[year]
            else:
                yrs = sorted(series.keys())
                if year <= yrs[0]:
                    price_gj = series[yrs[0]]
                elif year >= yrs[-1]:
                    price_gj = series[yrs[-1]]
                else:
                    lo = max(y for y in yrs if y <= year)
                    hi = min(y for y in yrs if y >= year)
                    frac = (year - lo) / (hi - lo) if hi != lo else 0.0
                    price_gj = series[lo] + frac * (series[hi] - series[lo])
            return price_gj * GJ_PER_MMBTU
        # price_key matched (Natural_Gas/Electricity/Oil) but the province
        # itself is missing from CA_END_USE_PRICES_GJ. This shouldn't happen
        # given the fail-fast check in _load_ca_end_use_prices_gj(), but
        # raise explicitly rather than falling through to the "other fuel"
        # branch below, which has no entry for these three fuel keys and
        # would otherwise recurse into this same call forever.
        raise ValueError(f"No CER price series for province {prov!r} ({fuel!r}, scenario {sc!r}).")
    # "Other" fuel fallback: 2025-anchored per-province absolute price, scaled by the CA NG ratio.
    base_mmbtu = _CA_OTHER_FUEL_BASE_PRICE_MMBTU_BY_PROVINCE.get(prov, {}).get(fuel)
    if base_mmbtu is None:
        raise ValueError(f"Unrecognized fuel bucket {fuel!r} for province {prov!r} in get_ca_fuel_price().")
    return base_mmbtu * _ca_ng_ratio(scenario, year, base_year=OTHER_FUEL_PRICE_BASE_YEAR)

# FUEL_PRICE[province] = {"Natural_Gas", "Electricity", "Oil"} in 2025-real
# CAD/MMBtu at CA_YEAR (2023) — the base-year price used wherever a function
# is called without an explicit scenario/year override (matched-facility
# Stage 2c diagnostics, unmatched-facility Stage 3b baseline LCOH). Current
# and Net_Zero are identical at CA_YEAR since the two CER scenarios only
# diverge from ~2026 onward, so either scenario's file gives the same value.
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

def calculate_ng_boiler_lcoh_cad(useful_heat_pj, capacity_kw, province,
                                    ng_price_override=None):
    """Return NG boiler LCOH in 2025 CAD/MMBtu.
    *ng_price_override*: if supplied, replaces the base-year 2025 price from
    FUEL_PRICE so callers can pass a scenario/year-escalated price (still in
    real 2025 CAD — e.g. from get_ca_fuel_price(), CER-sourced) for
    future-year comparisons.
    """
    if useful_heat_pj <= 0 or capacity_kw <= 0: return np.nan
    capital_cost, fixed_om = _scale_cost(NG_BOILER_PARAMS_CAD, capacity_kw)
    fuel_burned_pj = useful_heat_pj / (BOILER_EFFICIENCY["Natural Gas"] * STEAM_DIST_EFF)
    ng_price = ng_price_override if ng_price_override is not None else FUEL_PRICE[province]["Natural_Gas"]
    fuel_cost_yr   = fuel_burned_pj * PJ_TO_MMBTU * ng_price
    annual_heat_mmbtu = useful_heat_pj * PJ_TO_MMBTU
    tax_rate = FEDERAL_TAX + PROVINCE_TAX[province]
    pv_costs, pv_heat = capital_cost, 0.0
    for year in range(1, LIFETIME + 1):
        tax_shield = capital_cost * _depreciation(year) * tax_rate
        pv_costs += (fuel_cost_yr + fixed_om - tax_shield) / ((1 + DISCOUNT_RATE) ** year)
        pv_heat  += annual_heat_mmbtu / ((1 + DISCOUNT_RATE) ** year)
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

def calculate_ng_boiler_lcoh_cad_components(useful_heat_pj, capacity_kw, province,
                                             ng_price_override=None):
    """Same inputs as calculate_ng_boiler_lcoh_cad(), but returns the
    (capital, fixed_om, variable) levelized CAD/MMBtu breakdown instead of
    the single total. Uses the same shared _lcoh_pv_components() engine as
    the USD *_components() functions, so capital + fixed_om + variable ==
    calculate_ng_boiler_lcoh_cad(...) exactly."""
    if useful_heat_pj <= 0 or capacity_kw <= 0: return np.nan, np.nan, np.nan
    capital_cost, fixed_om = _scale_cost(NG_BOILER_PARAMS_CAD, capacity_kw)
    fuel_burned_pj = useful_heat_pj / (BOILER_EFFICIENCY["Natural Gas"] * STEAM_DIST_EFF)
    ng_price = ng_price_override if ng_price_override is not None else FUEL_PRICE[province]["Natural_Gas"]
    fuel_cost_yr = fuel_burned_pj * PJ_TO_MMBTU * ng_price
    annual_heat_mmbtu = useful_heat_pj * PJ_TO_MMBTU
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
    ng_price_usd   = us_ng_price_usd_mmbtu(state_raw)
    elec_price_usd = us_elec_price_usd_kwh(state_raw)
    ng_lcoh_usd    = calculate_ng_boiler_lcoh_usd(boiler_heat_pj, boiler_capacity_kw, ng_price_usd)
    eb_lcoh_usd    = calculate_electrode_boiler_lcoh_usd(boiler_heat_pj, boiler_capacity_kw, elec_price_usd)
    ghgrp.loc[idx, "NG_Boiler_LCOH_USD_per_GJ"]        = (ng_lcoh_usd  / GJ_PER_MMBTU if not np.isnan(ng_lcoh_usd)  else np.nan)
    ghgrp.loc[idx, "Electrode_Boiler_LCOH_USD_per_GJ"] = (eb_lcoh_usd  / GJ_PER_MMBTU if not np.isnan(eb_lcoh_usd)  else np.nan)

    # ── CAD LCOH — Canadian province prices, tax rates, CAD capital costs ──
    # These are the values that flow into all downstream analyses (Stages 5-10).
    province = row["province"]   # already upper-stripped in Stage 1
    if province not in FUEL_PRICE:
        continue
    ng_cap, ng_fom, ng_var = calculate_ng_boiler_lcoh_cad_components(boiler_heat_pj, boiler_capacity_kw, province)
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
            # Breakeven now spans all tiers' boiler share (see gate above), so
            # the electrical efficiency is still ELECTRODE_EFF — this breakeven
            # compares fossil boiler vs. electrode boiler specifically, not an
            # EAF (MED_HIGH_ELEC_EFF applies only to the separate MAC electrification stage).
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