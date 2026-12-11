"""
09_us_native_and_comparison_stage10_11.py

STAGE 10 / 11 — US-native facility analysis (parallel LCOH/breakeven/MAC/
electrification pipeline run directly on US facilities, not via the CA proxy
match), then Canada-vs-US comparison figures (FigG/H/I).

CORE LOGIC: Stage 10 reuses the same LCOH/MAC formulas as Stages 2/8, applied
directly to US facilities rather than through the CA proxy match, so Stage 11
can compare Canadian and US results side by side on a consistent basis.

IMPORTANT — this is genuinely a *US-native* analysis: it is run on every
US EPA GHGRP facility in scope (us_direct / us_scope below), independent of
whether that facility was ever used as a CA proxy match in Stage 1-2. It is
NOT the diagnostic USD column already attached to CA-matched rows in
ghgrp/sizing_df (those describe Canadian facilities priced as if they were
in the matched US state — this is the reverse: real US facilities, US
economics, US grid).

This file is one of the 14 stage files (01-10, with 03 and 08 split into a/b
parts, plus the 11_ and 12_ analysis stages). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('08b_load_profile_peak_demand_output_stage9.py') via exec(), directly
# into THIS module's globals() dict (not runpy.run_path, which would build a
# separate globals dict per stage — that breaks any function defined in an
# earlier stage that reads a name only assigned in a later one, e.g.
# resolve_bp_shares_for_tier() [Stage 2] reading can_bp_lookup [Stage 3], a
# forward reference, valid because Python resolves function globals at
# call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   ABBR_TO_PROV, ANALYSIS_YEARS_US, BOILER_EFFICIENCY, CONV_FACTOR, DISCOUNT_RATE, MED_TEMP_CAPEX_MULTIPLIER, HIGH_TEMP_CAPEX_MULTIPLIER, LOW_PROCESS_ELEC_EFF, LOW_PROCESS_OVEN_PARAMS_USD, MED_HIGH_ELEC_EFF, ELECTRODE_BOILER_PARAMS_USD, ELECTRODE_EFF, GJ_PER_MMBTU, IN_SCOPE_SECTORS, LEVEL_YEAR, LIFETIME, NG_BOILER_PARAMS_USD, NREL_TEMP_MATCH_LOG, OUTPUT_DIR, PJ_TO_KW, PJ_TO_MMBTU, PROCESS_HEAT_EFFICIENCY, PROVINCES, SECTOR_DISPLAY, STAGE_LEVELS, STAGE_PLOT_YEARS, STAGE_TERMINAL_YEAR, STATE_TO_ISO_REGION, STEAM_DIST_EFF, TEMP_FUELS, USD_2025_TO_CAD, US_BASE_YEAR, US_BUCKET_EF_T_PJ, US_EPA_EF_T_PJ, US_FUEL_TO_CA, US_GRID_EF_DECLINE, _elec_potential, _fuel_emissions_for_us_facility, _fuel_pj_shares_for_us_facility, _ng_fallback_fac_ids, _other_heat_idx, _print_nonprocess_summary, _print_nrel_fallback_summary, _pv_annuity_factor, _scale_cost, _state_lookup_key, aggregate_mac, all_ca_breakeven_df, breakeven, calculate_electrode_boiler_lcoh_usd_components, calculate_ng_boiler_lcoh_usd_components, compute_blended_wef_eta_us, compute_boiler_heat_by_fuel_us, compute_total_boiler_heat_us, get_us_ca_bucket_fuel_price, ef_cur, ef_df, ef_nz, flag_large_negative_macs, fuel_pj_to_useful_heat, gdp_scale, gdp_us_cur, gdp_us_nz, get_us_blended_ng_price, get_us_elec_price, mac_df, map_sector, mpatches, np, nrel_temp_shares, pd, plt, resolve_bp_shares, sizing_df, sns, us_direct, us_elec_price_usd_kwh, us_grid_ef_scenario
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '08b_load_profile_peak_demand_output_stage9.py'

_REQUIRED_NAMES = [
    'ABBR_TO_PROV',
    'ANALYSIS_YEARS_US',
    'BOILER_EFFICIENCY',
    'CONV_FACTOR',
    'DISCOUNT_RATE',
    'MED_TEMP_CAPEX_MULTIPLIER',
    'HIGH_TEMP_CAPEX_MULTIPLIER',
    'LOW_PROCESS_ELEC_EFF',
    'MED_HIGH_ELEC_EFF',
    'ELECTRODE_BOILER_PARAMS_USD',
    'LOW_PROCESS_OVEN_PARAMS_USD',
    'ELECTRODE_EFF',
    'GJ_PER_MMBTU',
    'IN_SCOPE_SECTORS',
    'LEVEL_YEAR',
    'LIFETIME',
    'NG_BOILER_PARAMS_USD',
    'FACILITY_MATCHING_FILE',
    'NREL_TEMP_MATCH_LOG',
    'OUTPUT_DIR',
    'PJ_TO_KW',
    'PJ_TO_MMBTU',
    'PROCESS_HEAT_EFFICIENCY',
    'PROVINCES',
    'SECTOR_DISPLAY',
    'STAGE_LEVELS',
    'STAGE_PLOT_YEARS',
    'STAGE_TERMINAL_YEAR',
    'STATE_TO_ISO_REGION',
    'STEAM_DIST_EFF',
    'TEMP_FUELS',
    'USD_2025_TO_CAD',
    'US_BASE_YEAR',
    'US_BUCKET_EF_T_PJ',
    'US_EPA_EF_T_PJ',
    'US_FUEL_TO_CA',
    'US_GRID_EF_DECLINE',
    '_elec_potential',
    '_fuel_emissions_for_us_facility',
    '_fuel_pj_shares_for_us_facility',
    '_ng_fallback_fac_ids',
    '_other_heat_idx',
    '_print_nonprocess_summary',
    '_print_nrel_fallback_summary',
    '_pv_annuity_factor',
    '_scale_cost',
    '_state_lookup_key',
    'aggregate_mac',
    'all_ca_breakeven_df',
    'breakeven',
    'calculate_electrode_boiler_lcoh_usd_components',
    'calculate_ng_boiler_lcoh_usd_components',
    'compute_boiler_heat_by_fuel_us',
    'get_us_ca_bucket_fuel_price',
    'compute_blended_wef_eta_us',
    'compute_total_boiler_heat_us',
    'ef_cur',
    'ef_df',
    'ef_nz',
    'flag_large_negative_macs',
    'fuel_pj_to_useful_heat',
    'gdp_scale',
    'gdp_us_cur',
    'gdp_us_nz',
    'get_us_blended_ng_price',
    'get_us_elec_price',
    'mac_df',
    'map_sector',
    'mpatches',
    'np',
    'nrel_temp_shares',
    'pd',
    'plt',
    'resolve_bp_shares',
    'sizing_df',
    'sns',
    'us_direct',
    'us_elec_price_usd_kwh',
    'us_grid_ef_scenario',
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
        f"Auto-chain for 09_us_native_and_comparison_stage10_11.py did not produce required name(s): {_missing}. "
        f"Check 08b_load_profile_peak_demand_output_stage9.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

# ═════════════════════════════════════════════════════════════════════════
# 10.0 — Real US state grid emission intensity (eGRID 2023, Table A7)
# ═════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70); print("STAGE 10 - US-Native Facility Analysis"); print("=" * 70)
US_GRID_EF_TABLE_A7_KG_KWH = {
    "VERMONT": 0.0237, "WASHINGTON": 0.1209, "NEW HAMPSHIRE": 0.1253,
    "IDAHO": 0.1424, "MAINE": 0.1437, "SOUTH DAKOTA": 0.1522,
    "OREGON": 0.1655, "CALIFORNIA": 0.1790, "WASHINGTON DC": 0.1791,
    "NEW YORK": 0.2116, "NEW JERSEY": 0.2132, "ILLINOIS": 0.2152,
    "MARYLAND": 0.2368, "VIRGINIA": 0.2447, "CONNECTICUT": 0.2452,
    "SOUTH CAROLINA": 0.2541, "NORTH CAROLINA": 0.2841, "IOWA": 0.2876,
    "NEVADA": 0.2920, "PENNSYLVANIA": 0.2940, "OKLAHOMA": 0.2943,
    "TENNESSEE": 0.2998, "ARIZONA": 0.3125, "DELAWARE": 0.3194,
    "ALABAMA": 0.3238, "GEORGIA": 0.3254, "KANSAS": 0.3326,
    "MINNESOTA": 0.3412, "LOUISIANA": 0.3461, "US": 0.3496,
    "TEXAS": 0.3497, "NEW MEXICO": 0.3509, "FLORIDA": 0.3580,
    "MICHIGAN": 0.3617, "ALASKA": 0.3694, "MISSISSIPPI": 0.3756,
    "MASSACHUSETTS": 0.3765, "RHODE ISLAND": 0.3810, "ARKANSAS": 0.4528,
    "NEBRASKA": 0.4652, "MONTANA": 0.4825, "OHIO": 0.4845,
    "COLORADO": 0.4948, "WISCONSIN": 0.5277, "NORTH DAKOTA": 0.5886,
    "HAWAII": 0.6325, "UTAH": 0.6446, "MISSOURI": 0.6597,
    "INDIANA": 0.6646, "PUERTO RICO": 0.7023, "KENTUCKY": 0.7923,
    "WYOMING": 0.8314, "WEST VIRGINIA": 0.8929,
}
# Overwrite the synthetic ISO-region-derived table built earlier so every
# lookup via us_grid_ef_2023()/_state_lookup_key() resolves to the real
# eGRID 2023 state factors.
# ORDERING DEPENDENCY: this mutation takes effect from this point forward.
# Code that ran BEFORE Stage 10 used the ISO-region approximation of US state
# grid factors; the Breakeven sheet of us_native_results.xlsx (Stage 10.3) and
# everything after this point use the real eGRID 2023 table. Do not move this
# assignment earlier in the script without reviewing that.
US_GRID_EF_2023_KG_KWH = dict(US_GRID_EF_TABLE_A7_KG_KWH)
# ═════════════════════════════════════════════════════════════════════════
# 10.0b — Real US national decarbonization trajectories
#         Net_Zero: NREL Cambium Mid Case, 95% decarbonization by 2050.
#         Current:  moderate reference-case decline (fraction of 2023 US
#           avg eGRID intensity), independent of the Net_Zero trajectory.
# ═════════════════════════════════════════════════════════════════════════
_US_BASE_2023 = US_GRID_EF_2023_KG_KWH["US"]
_US_MIDCASE_KG_KWH = {
    2023: _US_BASE_2023,
    2030: 136.2898516 / 1000.0,
    2040: 84.13116438 / 1000.0,
    2050: 26.45631279 / 1000.0,}
_us_decline_curve_netzero = {yr: v / _US_BASE_2023 for yr, v in _US_MIDCASE_KG_KWH.items()}
_us_decline_curve_current = {2023: 1.00, 2030: 0.88, 2040: 0.75, 2050: 0.65}
US_GRID_EF_DECLINE["Current"]  = dict(_us_decline_curve_current)
US_GRID_EF_DECLINE["Net_Zero"] = dict(_us_decline_curve_netzero)

print(f"  US grid EF table: eGRID 2023 state values "
      f"(US avg = {_US_BASE_2023:.4f} kg/kWh).")
print(f"  US Net_Zero decline curve (fraction of 2023 US avg): "
      f"{ {y: round(v, 4) for y, v in _us_decline_curve_netzero.items()} }")
print(f"  US Current decline curve (fraction of 2023 US avg): "
      f"{ {y: round(v, 4) for y, v in _us_decline_curve_current.items()} }")
# ═════════════════════════════════════════════════════════════════════════
# 10.1 — Build the US-native facility dataset (ALL in-scope US GHGRP
#         facilities, independent of CA-matching in Stage 1)
# ═════════════════════════════════════════════════════════════════════════
us_direct["Sector"] = us_direct["naics_str"].apply(map_sector)
us_scope = us_direct[us_direct["Sector"].isin(IN_SCOPE_SECTORS)].copy().reset_index(drop=True)
us_scope["sector_lower"] = us_scope["Sector"].str.lower()
print(f"  US in-scope facilities: {len(us_scope)}")
for fuel in TEMP_FUELS:
    us_scope[fuel] = 0.0
for idx, row in us_scope.iterrows():
    fac_id = row["facility_id"]
    sc_em_t = row["sc_em_t"]
    fuel_ems = _fuel_emissions_for_us_facility(fac_id, sc_em_t)  # granular fuel -> that fuel's own emissions (t)
    for gen_fuel, em_t in fuel_ems.items():
        ef = US_EPA_EF_T_PJ.get(gen_fuel)
        if ef is None or ef <= 0:
            continue
        bucket = US_FUEL_TO_CA.get(gen_fuel, "Other2")  # bucket AFTER EF lookup
        if bucket not in TEMP_FUELS:
            continue
        pj_val = em_t / ef
        us_scope.loc[idx, bucket] = us_scope.loc[idx, bucket] + pj_val
    if _other_heat_idx is not None and fac_id in _other_heat_idx.groups:
        for _, oh_row in _other_heat_idx.get_group(fac_id).iterrows():
            bucket, ef_t_pj = oh_row["ca_bucket"], oh_row["ef_t_pj"]
            if ef_t_pj <= 0 or bucket not in TEMP_FUELS:
                continue
            us_scope.loc[idx, bucket] = us_scope.loc[idx, bucket] + (oh_row["other_heat_em_t"] / ef_t_pj)
print(f"  Total US-native Natural Gas PJ: {us_scope['Natural Gas'].sum():.3f}")
print(f"  Stray columns check: {[c for c in us_scope.columns if c in US_EPA_EF_T_PJ and c not in TEMP_FUELS]}")
print(f"  [INFO] NG fallback count (Stage 10 US-native dataset only — Stage 2 CA-matched "
      f"facilities are pre-filtered in Stage 1 and should contribute none): "
      f"{len(_ng_fallback_fac_ids)} unique US facility IDs used 100% Natural Gas fuel share.")
# 10.1b — NREL-only temperature split (same approach as Stage 2b)
for fuel in TEMP_FUELS:
    us_scope[f"{fuel}_Low"] = 0.0
    us_scope[f"{fuel}_Medium"] = 0.0
    us_scope[f"{fuel}_High"] = 0.0
    us_scope[f"{fuel}_NonProcess"] = 0.0
for idx, row in us_scope.iterrows():
    shares = nrel_temp_shares(row["naics_str"], source_stage="Stage10")
    for fuel in TEMP_FUELS:
        v = float(row.get(fuel, 0.0) or 0.0)
        us_scope.loc[idx, f"{fuel}_Low"]    = v * shares.get("Low", 0.0)
        us_scope.loc[idx, f"{fuel}_Medium"] = v * shares.get("Medium", 0.0)
        us_scope.loc[idx, f"{fuel}_High"]   = v * shares.get("High", 0.0)
        # NOTE: unlike the CA GHGRP population, these are US-native
        # facilities and may genuinely operate CHP equipment, so this
        # NonProcess share isn't necessarily a "facility type that doesn't
        # exist here" artifact the way it is for Stage 2/11 and 3b — it may
        # reflect real CHP fuel use at these facilities. Kept for mass
        # conservation and consistency; not redistributed into the tiers.
        us_scope.loc[idx, f"{fuel}_NonProcess"] = v * shares.get("NonProcess", 0.0)
print("  NREL temperature split complete for US-native facilities.")
_print_nrel_fallback_summary("Stage10")
_print_nonprocess_summary(us_scope, "Stage10")
# ═════════════════════════════════════════════════════════════════════════
# 10.2 — Heat sizing + US LCOH (USD prices, USD capital costs, US tax/MACRS)
# ═════════════════════════════════════════════════════════════════════════
for col in ["Low_Process_Heat_PJ", "Medium_Process_Heat_PJ", "High_Process_Heat_PJ",
            "Low_Process_Heat_kW", "NG_Boiler_LCOH_USD_per_GJ",
            "Electrode_Boiler_LCOH_USD_per_GJ",
            "Boiler_Useful_Heat_PJ", "Boiler_Capacity_kW",
            "NG_Boiler_LCOH_USD_Capital_per_GJ", "NG_Boiler_LCOH_USD_FixedOM_per_GJ",
            "NG_Boiler_LCOH_USD_Variable_per_GJ", "Electrode_Boiler_LCOH_USD_Capital_per_GJ",
            "Electrode_Boiler_LCOH_USD_FixedOM_per_GJ", "Electrode_Boiler_LCOH_USD_Variable_per_GJ"]:
    us_scope[col] = np.nan
for idx, row in us_scope.iterrows():
    naics_str_v = row["naics_str"]
    low_heat  = sum(fuel_pj_to_useful_heat(f, float(row.get(f"{f}_Low",    0) or 0), naics_str_v, "Low") for f in TEMP_FUELS)
    med_heat  = sum(fuel_pj_to_useful_heat(f, float(row.get(f"{f}_Medium", 0) or 0), naics_str_v, "Medium") for f in TEMP_FUELS)
    high_heat = sum(fuel_pj_to_useful_heat(f, float(row.get(f"{f}_High",   0) or 0), naics_str_v, "High") for f in TEMP_FUELS)
    capacity_kw = low_heat * PJ_TO_KW
    us_scope.loc[idx, "Low_Process_Heat_PJ"]    = low_heat
    us_scope.loc[idx, "Medium_Process_Heat_PJ"] = med_heat
    us_scope.loc[idx, "High_Process_Heat_PJ"]   = high_heat
    us_scope.loc[idx, "Low_Process_Heat_kW"]    = capacity_kw

    # LCOH compares a fossil BOILER against an electrode boiler, so size it on
    # boiler-share-only useful heat summed across ALL tiers, not Low-tier
    # combined boiler+process heat — picks up Medium/High-tier boiler fuel
    # (e.g. a 300°C industrial steam boiler) that low_heat alone misses.
    boiler_heat_pj = compute_total_boiler_heat_us(row)
    boiler_capacity_kw = boiler_heat_pj * PJ_TO_KW
    us_scope.loc[idx, "Boiler_Useful_Heat_PJ"] = boiler_heat_pj
    us_scope.loc[idx, "Boiler_Capacity_kW"]    = boiler_capacity_kw
    if boiler_capacity_kw <= 0:
        continue
    state_raw   = row["state_raw"]
    fac_id      = row["facility_id"]
    # Real per-fuel efficiency AND price (not a blended price applied
    # through a single Natural-Gas efficiency) — 2025 = AEO's own base year.
    elec_price  = us_elec_price_usd_kwh(state_raw)
    ng_cap, ng_fom, ng_var = calculate_ng_boiler_lcoh_usd_components(
        compute_boiler_heat_by_fuel_us(row), boiler_capacity_kw,
        lambda f: get_us_ca_bucket_fuel_price(f, state_raw, "Current", 2025))
    eb_cap, eb_fom, eb_var = calculate_electrode_boiler_lcoh_usd_components(boiler_heat_pj, boiler_capacity_kw, elec_price)
    us_scope.loc[idx, "NG_Boiler_LCOH_USD_Capital_per_GJ"]  = ng_cap / GJ_PER_MMBTU
    us_scope.loc[idx, "NG_Boiler_LCOH_USD_FixedOM_per_GJ"]  = ng_fom / GJ_PER_MMBTU
    us_scope.loc[idx, "NG_Boiler_LCOH_USD_Variable_per_GJ"] = ng_var / GJ_PER_MMBTU
    us_scope.loc[idx, "Electrode_Boiler_LCOH_USD_Capital_per_GJ"]  = eb_cap / GJ_PER_MMBTU
    us_scope.loc[idx, "Electrode_Boiler_LCOH_USD_FixedOM_per_GJ"]  = eb_fom / GJ_PER_MMBTU
    us_scope.loc[idx, "Electrode_Boiler_LCOH_USD_Variable_per_GJ"] = eb_var / GJ_PER_MMBTU
    us_scope.loc[idx, "NG_Boiler_LCOH_USD_per_GJ"]        = (
        np.nan if np.isnan(ng_cap) else (ng_cap + ng_fom + ng_var) / GJ_PER_MMBTU)
    us_scope.loc[idx, "Electrode_Boiler_LCOH_USD_per_GJ"] = (
        np.nan if np.isnan(eb_cap) else (eb_cap + eb_fom + eb_var) / GJ_PER_MMBTU)
print(f"  US-native LCOH computed for {us_scope['NG_Boiler_LCOH_USD_per_GJ'].notna().sum()} facilities.")

# NOTE: facilities whose implied capacity exceeds the largest commercially-
# reported unit size are not excluded here (see the equivalent NOTE
# in 05_merge_reconciliation_shared_constants.py for why). _scale_cost()'s
# built-in multi-unit costing (03a_us_proxy_model_functions_stage2.py)
# already applies automatically to the LCOH calculation just above and to
# Stage 10's MAC calculation below, since both call that shared function.
# ═════════════════════════════════════════════════════════════════════════
# FigI — CA-vs-US LCOH comparison figure, grouped with the other LCOH
# figure (FigJ, Stage 5). It needs us_scope's LCOH columns, which just
# became available above, so it runs here rather than later in Stage 11
# alongside the MAC / electrification-potential / peak-demand work.
# ═════════════════════════════════════════════════════════════════════════
_lcoh_fig_rcparams = plt.rcParams.copy()  # restore after, so Stage 10's own
                                           # figures aren't affected by this
plt.rcParams.update({"font.size": 12, "axes.titlesize": 13, "axes.labelsize": 12})

# FigI — LCOH comparison: CA (CAD/GJ) vs US converted to CAD/GJ
ca_ng     = sizing_df["NG_Boiler_LCOH_CAD_per_GJ_final"].dropna()
ca_eb     = sizing_df["Electrode_Boiler_LCOH_CAD_per_GJ_final"].dropna()
us_ng_cad = us_scope["NG_Boiler_LCOH_USD_per_GJ"].dropna() * USD_2025_TO_CAD
us_eb_cad = us_scope["Electrode_Boiler_LCOH_USD_per_GJ"].dropna() * USD_2025_TO_CAD

fig, ax = plt.subplots(figsize=(9, 6))
ng_color = "#0072B2"   # Blue
eb_color = "#D55E00"   # Vermillion/Orange
combo_data = pd.concat([
    pd.DataFrame({"LCOH": ca_ng,     "Category": "Canada – NG"}),
    pd.DataFrame({"LCOH": us_ng_cad, "Category": "US – NG"}),
    pd.DataFrame({"LCOH": ca_eb,     "Category": "Canada – Electrode"}),
    pd.DataFrame({"LCOH": us_eb_cad, "Category": "US – Electrode"}),
], ignore_index=True)
order_i = ["Canada – NG", "US – NG", "Canada – Electrode", "US – Electrode"]
sns.boxplot(data=combo_data, x="Category", y="LCOH", order=order_i, ax=ax,
            showfliers=False, showmeans=True, width=0.40,
            palette=[ng_color, ng_color, eb_color, eb_color],
            meanprops={"marker": "D", "markerfacecolor": "gold",
                       "markeredgecolor": "black", "markersize": 7})
ax.legend(handles=[
    mpatches.Patch(facecolor=ng_color, edgecolor="black", label="NG Boiler"),
    mpatches.Patch(facecolor=eb_color, edgecolor="black", label="Electrode Boiler"),
], loc="upper right", frameon=True)   # no title= → no "Technology" heading
ax.set_xlabel("")
ax.set_ylabel("LCOH (2025 CAD/GJ)")
ax.grid(axis="y", alpha=0.3)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "FigI_LCOH_Context_All.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigI_LCOH_Context_All.png")

plt.rcParams.update(_lcoh_fig_rcparams)

# ═════════════════════════════════════════════════════════════════════════
# 10.3 — US-native breakeven grid EF (electrode boiler vs. NG boiler)
# ═════════════════════════════════════════════════════════════════════════
us_native_breakeven_rows = []
for idx, row in us_scope.iterrows():
    # Broadened gate: total boiler heat across all tiers, not Low_Process_Heat_PJ
    # only — see compute_total_boiler_heat_us() docstring.
    total_boiler_heat_pj = compute_total_boiler_heat_us(row)
    if total_boiler_heat_pj <= 0:
        continue
    capacity_kw = total_boiler_heat_pj * PJ_TO_KW
    state_raw = row["state_raw"]
    wef_kg_mmbtu, eta_boiler = compute_blended_wef_eta_us(row)
    for scenario in ["Current", "Net_Zero"]:
        for year in ANALYSIS_YEARS_US:
            ef_grid = us_grid_ef_scenario(state_raw, year, scenario)
            # Breakeven: fossil boiler (all tiers, boiler share only) vs. electrode boiler -> ELECTRODE_EFF.
            stage_eff = ELECTRODE_EFF
            bk = breakeven(wef_kg_mmbtu, eta_boiler, ef_grid, stage_eff)
            us_native_breakeven_rows.append({
                "facility_id": row["facility_id"], "state": state_raw,
                "sector": row["sector_lower"], "scenario": scenario, "year": year,
                "US_grid_EF_kg_kWh": round(ef_grid, 5),
                "Blended_EF_fuel_kg_per_MMBtu": round(wef_kg_mmbtu, 4),
                "Blended_eta_boiler": round(eta_boiler, 4),
                "Blended_elec_eff":  round(stage_eff, 4),
                "Total_Boiler_Heat_PJ": round(total_boiler_heat_pj, 6),
                "Boiler_Capacity_kW": round(capacity_kw, 2),
                **bk,
            })
us_native_breakeven_df = pd.DataFrame(us_native_breakeven_rows)
# (written to us_native_results.xlsx at the end of Stage 10, with the US-native
# MAC and electrification-potential tables)
# ═════════════════════════════════════════════════════════════════════════
# 10.4 — US-native MAC
# ═════════════════════════════════════════════════════════════════════════
def compute_us_facility_mac(us_scope_df):
    pv_factor = _pv_annuity_factor(DISCOUNT_RATE, LIFETIME)
    # VINTAGE-YEAR cumulative stage definition, consistent with
    # compute_facility_mac (CA MAC, Stage 8): Stage 1 = Low only, Stage 2 =
    # Low (still at its own 2030 vintage) + Medium (at its own 2040
    # vintage), Stage 3 = Low@2030 + Medium@2040 + High@2050. Each tier's
    # heat volume, fuel/electricity prices, and grid EF are anchored to
    # THAT TIER'S OWN vintage year (LEVEL_YEAR), not the stage's terminal
    # year — see STAGE_LEVELS/LEVEL_YEAR in
    # 05_merge_reconciliation_shared_constants.py.
    rows = []
    for scenario in ["Current", "Net_Zero"]:
        gdp_us = gdp_us_cur if scenario == "Current" else gdp_us_nz
        for sn, levels in STAGE_LEVELS.items():
            LEVEL_SCALE_US = {level: gdp_scale(gdp_us, US_BASE_YEAR, LEVEL_YEAR[level]) for level in levels}
            stage_terminal_yr = max(LEVEL_YEAR[level] for level in levels)
            for idx, row in us_scope_df.iterrows():
                state_raw   = row["state_raw"]
                naics_str_v = row["naics_str"]
                fac_id      = row["facility_id"]

                # Separate boiler-share and process-share useful heat per
                # level, matching the same technology split used in
                # compute_facility_mac (CA MAC, Stage 8). resolve_bp_shares
                # uses NREL (US NAICS) for all US-native facilities. Also
                # track PER-FUEL boiler/process useful heat, BOTH summed
                # across levels (fuel_boiler_useful_us/fuel_process_useful_us,
                # diagnostic only) and per-level (fuel_boiler_useful_us_
                # by_level/fuel_process_useful_us_by_level) so the baseline
                # ("keep burning fossil") cost below can be priced at EACH
                # level's own vintage year using the facility's ACTUAL fuel
                # mix, instead of a single Natural-Gas efficiency/year.
                level_boiler_pj_us  = {}
                level_process_pj_us = {}
                fuel_boiler_useful_us  = {fuel: 0.0 for fuel in TEMP_FUELS}
                fuel_process_useful_us = {fuel: 0.0 for fuel in TEMP_FUELS}
                fuel_boiler_useful_us_by_level  = {level: {fuel: 0.0 for fuel in TEMP_FUELS} for level in levels}
                fuel_process_useful_us_by_level = {level: {fuel: 0.0 for fuel in TEMP_FUELS} for level in levels}
                for level in levels:
                    bp = resolve_bp_shares(naics_str_v, level)
                    b_tot = p_tot = 0.0
                    for fuel in TEMP_FUELS:
                        pj = float(row.get(f"{fuel}_{level}", 0) or 0) * LEVEL_SCALE_US[level]
                        if pj <= 0:
                            continue
                        b = pj * bp["Boiler_Share"]  * BOILER_EFFICIENCY.get(fuel, 0.70) * STEAM_DIST_EFF
                        p = pj * bp["Process_Share"] * PROCESS_HEAT_EFFICIENCY
                        b_tot += b; p_tot += p
                        fuel_boiler_useful_us[fuel]  += b
                        fuel_process_useful_us[fuel] += p
                        fuel_boiler_useful_us_by_level[level][fuel]  += b
                        fuel_process_useful_us_by_level[level][fuel] += p
                    level_boiler_pj_us[level]  = b_tot
                    level_process_pj_us[level] = p_tot

                # Boiler bucket = boiler-share heat, split and costed by its
                # OWN tier (Medium/High get the same capex multiplier used
                # for process heat below). Low-tier process-share heat
                # (direct-fired dryers/ovens <200C) is sized/costed
                # separately below, with its own dedicated cost curve
                # (LOW_PROCESS_OVEN_PARAMS_USD, Table A9 electric resistance
                # oven) rather than the electrode-boiler curve. MED_HIGH_ELEC
                # bucket = process-share in Medium (200-700C) and High
                # (>700C) tiers, sized separately since each tier gets its
                # own capex multiplier below.
                low_process_pj_us = level_process_pj_us.get("Low", 0.0)
                med_process_pj_us  = level_process_pj_us.get("Medium", 0.0)
                high_process_pj_us = level_process_pj_us.get("High", 0.0)
                boiler_low_pj_us   = level_boiler_pj_us.get("Low",    0.0)
                boiler_med_pj_us   = level_boiler_pj_us.get("Medium", 0.0)
                boiler_high_pj_us  = level_boiler_pj_us.get("High",   0.0)
                boiler_true_pj_us = boiler_low_pj_us + boiler_med_pj_us + boiler_high_pj_us
                medhigh_bucket_pj = med_process_pj_us + high_process_pj_us
                useful_heat_pj   = boiler_true_pj_us + low_process_pj_us + medhigh_bucket_pj
                if useful_heat_pj <= 0:
                    continue
                boiler_low_cap_kw  = boiler_low_pj_us     * PJ_TO_KW
                boiler_med_cap_kw  = boiler_med_pj_us     * PJ_TO_KW
                boiler_high_cap_kw = boiler_high_pj_us    * PJ_TO_KW
                low_process_cap_kw = low_process_pj_us    * PJ_TO_KW
                med_cap_kw         = med_process_pj_us    * PJ_TO_KW
                high_cap_kw        = high_process_pj_us   * PJ_TO_KW
                capacity_kw   = useful_heat_pj   * PJ_TO_KW
                if capacity_kw <= 0:
                    continue

                # Baseline (NG boiler) capex/O&M split by bucket, consistent
                # with the CA MAC. Boiler-share, Low-process, and Medium/High
                # process buckets all use the NG boiler curve (no dedicated
                # NG-dryer/oven/furnace curve is used here); Medium/High
                # capex (boiler-share AND process-share alike) is scaled by
                # the same tier multipliers used on the electrified side,
                # since higher-temperature fossil equipment is assumed
                # pricier too. O&M is not scaled by the multiplier.
                ng_cap_boiler_low,  ng_om_boiler_low  = _scale_cost(NG_BOILER_PARAMS_USD, boiler_low_cap_kw)
                ng_cap_boiler_med,  ng_om_boiler_med  = _scale_cost(NG_BOILER_PARAMS_USD, boiler_med_cap_kw)
                ng_cap_boiler_high, ng_om_boiler_high = _scale_cost(NG_BOILER_PARAMS_USD, boiler_high_cap_kw)
                ng_cap_boiler = (ng_cap_boiler_low
                                 + MED_TEMP_CAPEX_MULTIPLIER  * ng_cap_boiler_med
                                 + HIGH_TEMP_CAPEX_MULTIPLIER * ng_cap_boiler_high)
                ng_om_boiler  = ng_om_boiler_low + ng_om_boiler_med + ng_om_boiler_high
                ng_cap_low_process, ng_om_low_process = _scale_cost(NG_BOILER_PARAMS_USD, low_process_cap_kw)
                ng_cap_med_base,  ng_om_med_base  = _scale_cost(NG_BOILER_PARAMS_USD, med_cap_kw)
                ng_cap_high_base, ng_om_high_base = _scale_cost(NG_BOILER_PARAMS_USD, high_cap_kw)
                ng_medhigh_cap = (MED_TEMP_CAPEX_MULTIPLIER  * ng_cap_med_base
                                 + HIGH_TEMP_CAPEX_MULTIPLIER * ng_cap_high_base)
                ng_medhigh_om  = ng_om_med_base + ng_om_high_base
                ng_cap = ng_cap_boiler + ng_cap_low_process + ng_medhigh_cap
                ng_om  = ng_om_boiler  + ng_om_low_process  + ng_medhigh_om

                # Electrification capex/O&M: boiler bucket -> electrode boiler
                # real cost curve, per tier, with the same Medium/High
                # multiplier; Low-process bucket -> LOW_PROCESS_OVEN_PARAMS_USD
                # (Table A9 electric resistance oven), not the electrode-boiler
                # curve; Medium/High process buckets -> electrode boiler capex
                # at the same capacity, multiplied by a tier-specific factor
                # (MED_TEMP_CAPEX_MULTIPLIER for 200-700C,
                # HIGH_TEMP_CAPEX_MULTIPLIER for >700C).
                eb_cap_boiler_low,  eb_om_boiler_low  = _scale_cost(ELECTRODE_BOILER_PARAMS_USD, boiler_low_cap_kw)
                eb_cap_boiler_med,  eb_om_boiler_med  = _scale_cost(ELECTRODE_BOILER_PARAMS_USD, boiler_med_cap_kw)
                eb_cap_boiler_high, eb_om_boiler_high = _scale_cost(ELECTRODE_BOILER_PARAMS_USD, boiler_high_cap_kw)
                eb_cap_boiler = (eb_cap_boiler_low
                                 + MED_TEMP_CAPEX_MULTIPLIER  * eb_cap_boiler_med
                                 + HIGH_TEMP_CAPEX_MULTIPLIER * eb_cap_boiler_high)
                eb_om_boiler  = eb_om_boiler_low + eb_om_boiler_med + eb_om_boiler_high
                ov_cap_low_process, ov_om_low_process = _scale_cost(LOW_PROCESS_OVEN_PARAMS_USD, low_process_cap_kw)
                eb_proxy_cap_med,  eb_proxy_om_med  = _scale_cost(ELECTRODE_BOILER_PARAMS_USD, med_cap_kw)
                eb_proxy_cap_high, eb_proxy_om_high = _scale_cost(ELECTRODE_BOILER_PARAMS_USD, high_cap_kw)
                medhigh_cap = (MED_TEMP_CAPEX_MULTIPLIER  * eb_proxy_cap_med
                              + HIGH_TEMP_CAPEX_MULTIPLIER * eb_proxy_cap_high)
                medhigh_om  = eb_proxy_om_med + eb_proxy_om_high
                eb_cap  = eb_cap_boiler + ov_cap_low_process + medhigh_cap
                eb_om   = eb_om_boiler  + ov_om_low_process  + medhigh_om

                # ── Price-escalated fuel cost ────────────────────────────
                # Reference-only (diagnostic), evaluated at the stage's
                # terminal year — NOT what drives eb_opex_yr/delta_cost_USD
                # below (that's built per-level at each tier's own vintage
                # year in the loops that follow).
                elec_price_esc = get_us_elec_price(state_raw, scenario, stage_terminal_yr)

                # Baseline fossil fuel cost — the facility's REAL per-fuel
                # mix, not a single Natural-Gas efficiency/price applied to
                # everything, AND at EACH level's own vintage year (not one
                # shared year across levels). Each TEMP_FUELS fuel's own
                # boiler-share/process-share useful-heat contribution
                # (fuel_boiler_useful_us_by_level/fuel_process_useful_us_
                # by_level, tracked per level above) is converted back to
                # fuel INPUT using that SAME fuel's own efficiency
                # (BOILER_EFFICIENCY[fuel] + STEAM_DIST_EFF for boiler-share;
                # PROCESS_HEAT_EFFICIENCY, not fuel-specific, for process-
                # share — no per-fuel process-heat efficiency data exists in
                # this pipeline), then priced via get_us_ca_bucket_fuel_price
                # (state-specific base + AEO escalation for Natural Gas; AEO
                # absolute trajectory for every other TEMP_FUELS bucket,
                # since no state-level price data exists for those) AT THAT
                # LEVEL'S OWN VINTAGE YEAR. CAPEX above uses the NG boiler
                # cost curve regardless of fuel mix.
                ng_fuel_pj   = 0.0
                ng_fuel_cost = 0.0
                for level in levels:
                    lvl_yr = LEVEL_YEAR[level]
                    for _fuel in TEMP_FUELS:
                        _b_useful = fuel_boiler_useful_us_by_level[level].get(_fuel, 0.0)
                        _p_useful = fuel_process_useful_us_by_level[level].get(_fuel, 0.0)
                        if _b_useful <= 0 and _p_useful <= 0:
                            continue
                        _eff = BOILER_EFFICIENCY.get(_fuel, 0.70)
                        _fuel_input_pj = ((_b_useful / (_eff * STEAM_DIST_EFF) if _b_useful > 0 else 0.0)
                                           + (_p_useful / PROCESS_HEAT_EFFICIENCY if _p_useful > 0 else 0.0))
                        _fuel_price = get_us_ca_bucket_fuel_price(_fuel, state_raw, scenario, lvl_yr)
                        ng_fuel_cost += _fuel_input_pj * PJ_TO_MMBTU * _fuel_price
                        ng_fuel_pj   += _fuel_input_pj
                ng_opex_yr = ng_fuel_cost + ng_om
                # Reference-only figure (output as ng_price_USD_MMBtu below),
                # evaluated at the stage's terminal year — NOT what drives
                # ng_opex_yr/delta_cost_USD (see per-level loop above).
                fuel_shares  = _fuel_pj_shares_for_us_facility(fac_id, row["sc_em_t"])
                ng_price_esc = get_us_blended_ng_price(state_raw, scenario, stage_terminal_yr, fuel_shares)

                # Electricity demand: TRUE boiler heat uses ELECTRODE_EFF with the
                # steam-distribution loss (electrode boiler feeds the same steam
                # network as the NG boiler it replaces). Low-tier process heat
                # uses LOW_PROCESS_ELEC_EFF instead — a separate, lower efficiency
                # figure for direct-fired process heaters (ovens/dryers), not the
                # electrode-boiler figure — also WITHOUT the distribution loss,
                # since direct-fired heat never passed through a steam network.
                # Medium/High process heat (the MED_HIGH_ELEC bucket) uses
                # MED_HIGH_ELEC_EFF, also with no distribution loss. Each tier's
                # electricity is broken out separately (not combined into one
                # elec_pj) so it can be priced, and its emissions grid-EF'd, at
                # THAT TIER'S OWN vintage year below.
                # elec_price_esc is USD/kWh (US-native, unlike the CA block which
                # uses CAD/MMBtu), so the cost path is elec_kwh * $/kWh.
                elec_pj_by_level_us = {
                    "Low":    ((boiler_low_pj_us  / (ELECTRODE_EFF * STEAM_DIST_EFF) if boiler_low_pj_us  > 0 else 0.0)
                               + (low_process_pj_us / LOW_PROCESS_ELEC_EFF if low_process_pj_us > 0 else 0.0)),
                    "Medium": ((boiler_med_pj_us  / (ELECTRODE_EFF * STEAM_DIST_EFF) if boiler_med_pj_us  > 0 else 0.0)
                               + (med_process_pj_us / MED_HIGH_ELEC_EFF if med_process_pj_us > 0 else 0.0)),
                    "High":   ((boiler_high_pj_us / (ELECTRODE_EFF * STEAM_DIST_EFF) if boiler_high_pj_us > 0 else 0.0)
                               + (high_process_pj_us / MED_HIGH_ELEC_EFF if high_process_pj_us > 0 else 0.0)),
                }
                elec_pj  = sum(elec_pj_by_level_us.get(level, 0.0) for level in levels)

                eb_opex_cost = 0.0
                adv_em_yr = 0.0
                _ef_grid_weighted_num_us = 0.0
                for level in levels:
                    lvl_elec_pj = elec_pj_by_level_us.get(level, 0.0)
                    if lvl_elec_pj <= 0:
                        continue
                    lvl_yr = LEVEL_YEAR[level]
                    lvl_elec_kwh = lvl_elec_pj * 1e15 / 3.6e6
                    lvl_elec_price = get_us_elec_price(state_raw, scenario, lvl_yr)
                    eb_opex_cost += lvl_elec_kwh * lvl_elec_price
                    lvl_ef_grid = us_grid_ef_scenario(state_raw, lvl_yr, scenario)
                    adv_em_yr += lvl_elec_kwh * lvl_ef_grid * 1e-3
                    _ef_grid_weighted_num_us += lvl_ef_grid * lvl_elec_pj
                # Diagnostic-only blend of the per-level grid EFs actually
                # used above (NOT what drives adv_em_yr/delta_em/MAC).
                ef_grid = (_ef_grid_weighted_num_us / elec_pj) if elec_pj > 0 else np.nan
                eb_opex_yr = eb_opex_cost + eb_om

                delta_cost = (eb_cap + eb_opex_yr * pv_factor) - (ng_cap + ng_opex_yr * pv_factor)

                # Baseline ("keep burning fossil") emissions, likewise summed
                # per level at THAT level's own vintage-year GDP-scaled heat
                # demand (LEVEL_SCALE_US[level]).
                baseline_em_yr = sum(
                    float(row.get(f"{fuel}_{level}", 0) or 0) * LEVEL_SCALE_US[level]
                    * US_BUCKET_EF_T_PJ.get(fuel, US_BUCKET_EF_T_PJ["Natural Gas"])
                    for level in levels for fuel in TEMP_FUELS)

                delta_em  = (baseline_em_yr - adv_em_yr) * LIFETIME
                mac = np.nan if delta_em == 0 else delta_cost / delta_em
                vintage_years_us = ", ".join(f"{level}@{LEVEL_YEAR[level]}" for level in levels)

                rows.append({
                    "scenario": scenario, "stage": sn, "stage_year": stage_terminal_yr,
                    "vintage_years":     vintage_years_us,
                    "facility_id":       row["facility_id"],
                    "state":             state_raw,
                    "sector":            row["sector_lower"],
                    "capacity_kw":       round(capacity_kw, 2),
                    "useful_heat_pj":    round(useful_heat_pj, 6),
                    "ng_price_USD_MMBtu":  round(ng_price_esc, 4),
                    "elec_price_USD_kWh":  round(elec_price_esc, 6),
                    "ng_price_ratio":      round(ng_price_esc / (get_us_blended_ng_price(state_raw, "Current", 2025, fuel_shares) or 1.0), 4),
                    "elec_price_ratio":    round(elec_price_esc / (us_elec_price_usd_kwh(state_raw) or 1.0), 4),
                    "delta_cost_USD":      round(delta_cost, 2),
                    "baseline_em_t_yr":    round(baseline_em_yr, 4),
                    "adv_em_t_yr":         round(adv_em_yr, 4),
                    "delta_em_t_CO2e":     round(delta_em, 4),
                    "MAC_USD_per_tCO2e":   round(mac, 4) if not np.isnan(mac) else np.nan,
                    "ef_grid_kg_per_kWh":  round(ef_grid, 6) if not np.isnan(ef_grid) else np.nan,
                })
    return pd.DataFrame(rows)
us_mac_df = compute_us_facility_mac(us_scope)
flag_large_negative_macs(mac_df, "MAC_CAD_per_tCO2e", "Canada")
flag_large_negative_macs(us_mac_df, "MAC_USD_per_tCO2e", "US")
# After:  mac_df    = compute_facility_mac(...)
# After:  us_mac_df = compute_us_facility_mac(...)
# ── Stage 10.4 sanity check: one large facility ──────────────────────────
if not us_mac_df.empty:
    _test_pool = us_mac_df[(us_mac_df["stage"] == 1) & (us_mac_df["scenario"] == "Current")]
    if not _test_pool.empty:
        test_fac = _test_pool.sort_values("useful_heat_pj", ascending=False).iloc[0]
        fac_id   = test_fac["facility_id"]
        _sc_rows = us_direct.loc[us_direct["facility_id"] == fac_id, "sc_em_t"]
        if not _sc_rows.empty:
            reported_total_em_t = _sc_rows.iloc[0]
            print(f"  Sanity check — Facility {fac_id}")
            print(f"    Reported sc_em_t:          {reported_total_em_t:,.0f} t CO2e/yr")
            print(f"    Stage-1 baseline_em_t_yr:  {test_fac['baseline_em_t_yr']:,.0f} t CO2e/yr")
            if reported_total_em_t != 0:
                print(f"    Ratio (expect ≤ 1.0):      "
                      f"{test_fac['baseline_em_t_yr'] / reported_total_em_t:.3f}")
            else:
                print("    Ratio (expect ≤ 1.0):      undefined (reported sc_em_t is 0)")
n_ca_excluded = (mac_df["delta_em_t_CO2e"] == 0).sum()
n_us_excluded = (us_mac_df["delta_em_t_CO2e"] == 0).sum()
print(f"  CA MAC: {n_ca_excluded} of {len(mac_df)} rows with delta_em == 0 (undefined MAC, excluded)")
print(f"  US MAC: {n_us_excluded} of {len(us_mac_df)} rows with delta_em == 0 (undefined MAC, excluded)")
print(f"  US-native MAC rows: {len(us_mac_df)}")
if not us_mac_df.empty:
    valid = us_mac_df["MAC_USD_per_tCO2e"].dropna()
    if len(valid):
        print(f"  US MAC range: {valid.min():.1f} to {valid.max():.1f} USD/t CO2e")
# ── Aggregate US MAC using the same Eq. method as CA (aggregate_mac) ──
# "region" clusters US states into their electricity market/ISO region
# (STATE_TO_ISO_REGION, e.g. PJM_EAST, ERCOT, CAISO, MISO_NORTH, ...), since
# that is the geography electricity price and grid carbon intensity actually
# vary by for US facilities, rather than by individual state.
if not us_mac_df.empty:
    # state_raw (from GHGRP's own "State" column) is a 2-letter USPS
    # abbreviation (e.g. "TX"), but STATE_TO_ISO_REGION is keyed by FULL
    # state names ("TEXAS"), so the lookup is routed through
    # _state_lookup_key() first (the same abbreviation -> full-name
    # translation already used by us_grid_ef_2023 / us_ng_price_usd_mmbtu)
    # rather than looking the abbreviation up directly against
    # STATE_TO_ISO_REGION.
    us_mac_df["region"] = us_mac_df["state"].map(
        lambda s: STATE_TO_ISO_REGION.get(_state_lookup_key(s) or "", "Other/Unmapped"))
us_sector_summary   = aggregate_mac(us_mac_df, ["scenario", "stage", "sector"],
                                    mac_col="MAC_USD_per_tCO2e",
                                    cost_col="delta_cost_USD")
us_province_summary = aggregate_mac(us_mac_df, ["scenario", "stage", "state"],
                                    mac_col="MAC_USD_per_tCO2e",
                                    cost_col="delta_cost_USD")
us_region_summary    = aggregate_mac(us_mac_df, ["scenario", "stage", "region"],
                                    mac_col="MAC_USD_per_tCO2e",
                                    cost_col="delta_cost_USD")

# Simple mean/median summaries, retained for reference alongside the
# abatement-weighted aggregates above.
def _us_mac_mean_table(_group_col):
    return us_mac_df.groupby(["scenario", "stage", _group_col]).agg(
        MAC_mean=("MAC_USD_per_tCO2e", "mean"),
        MAC_median=("MAC_USD_per_tCO2e", "median"),
        n_facilities=("facility_id", "count"),
    ).reset_index()
us_sector_mac_mean = _us_mac_mean_table("sector") if not us_mac_df.empty else pd.DataFrame()
us_state_mac_mean  = _us_mac_mean_table("state")  if not us_mac_df.empty else pd.DataFrame()
us_region_mac_mean = _us_mac_mean_table("region") if not us_mac_df.empty else pd.DataFrame()
# (written to us_native_results.xlsx at the end of Stage 10)

# ═════════════════════════════════════════════════════════════════════════
# 10.5 — US-native electrification potential (reuses Stage-7 helper)
# ═════════════════════════════════════════════════════════════════════════
us_scope["Electricity"] = 0.0  # US GHGRP direct-emitter data has no on-site electricity fuel field

# _elec_potential() (Stage 7) requires the _S7_{tier}_Boiler_PJ /
# _S7_{tier}_Process_PJ columns, which describe the same boiler/process
# technology split used throughout the MAC and electrification-potential
# calculations. us_scope is built independently of sizing_df/CA matching, so
# these columns are computed here using resolve_bp_shares(naics_str, tier)
# directly (NREL/US-NAICS split; there is no matched/unmatched cascade for
# US-native facilities), matching how the US-native MAC function above
# resolves boiler/process shares.
for _lvl in ["Low", "Medium", "High"]:
    us_scope[f"_S7_{_lvl}_Boiler_PJ"]  = 0.0
    us_scope[f"_S7_{_lvl}_Process_PJ"] = 0.0

for _idx, _row in us_scope.iterrows():
    _naics_str_us_s7 = str(_row.get("naics_str", "")).split(".")[0].strip()
    for _lvl in ["Low", "Medium", "High"]:
        _b_tot = _p_tot = 0.0
        for _fuel in TEMP_FUELS:
            _pj = float(_row.get(f"{_fuel}_{_lvl}", 0) or 0)
            if _pj <= 0:
                continue
            _bp = resolve_bp_shares(_naics_str_us_s7, _lvl)
            _b_tot += _pj * _bp["Boiler_Share"]  * BOILER_EFFICIENCY.get(_fuel, 0.70) * STEAM_DIST_EFF
            _p_tot += _pj * _bp["Process_Share"] * PROCESS_HEAT_EFFICIENCY
        us_scope.loc[_idx, f"_S7_{_lvl}_Boiler_PJ"]  = _b_tot
        us_scope.loc[_idx, f"_S7_{_lvl}_Process_PJ"] = _p_tot

us_ep = _elec_potential(us_scope)
print(f"  US Stage 1 (Low heat):     {us_ep['stage1_elec_pct']:.1f}%")
print(f"  US Stage 2 (Low+Med heat): {us_ep['stage2_elec_pct']:.1f}%")
print(f"  US Stage 3 (All heat):     {us_ep['stage3_elec_pct']:.1f}%")
us_ep_summary_rows = []
for sn, label in [(1, "Stage 1 - Low Heat (2030)"),
                   (2, "Stage 2 - Low+Med Heat (2040)"),
                   (3, "Stage 3 - All Heat (2050)")]:
    us_ep_summary_rows.append({
        "Stage": label, "Stage_Num": sn,
        "Total_Elec_At_Stage_PJ":   us_ep[f"stage{sn}_elec_PJ"],
        "Total_Energy_At_Stage_PJ": us_ep[f"stage{sn}_total_PJ"],
        "Electrification_Potential_Pct": us_ep[f"stage{sn}_elec_pct"],
    })
us_ep_summary_df = pd.DataFrame(us_ep_summary_rows)
us_ep_sector_rows = []
for sec, grp in us_scope.groupby("sector_lower"):
    ep = _elec_potential(grp)
    for sn in [1, 2, 3]:
        us_ep_sector_rows.append({"Sector": sec, "Stage_Num": sn,
                                   "Electrification_Potential_Pct": ep[f"stage{sn}_elec_pct"]})
us_ep_sector_df = pd.DataFrame(us_ep_sector_rows)

# ── One workbook for all US-only results ─────────────────────────────────────
write_multisheet_workbook(OUTPUT_DIR / "us_native_results.xlsx", [
    ("Electrification_National", us_ep_summary_df,
     "US-native electrification potential by stage, national"),
    ("Electrification_Sector", us_ep_sector_df,
     "US-native electrification potential by stage and subsector"),
    ("MAC_Facility", us_mac_df,
     "US-native facility-level marginal abatement cost (USD/t CO2e) by scenario and stage"),
    ("MAC_Sector", us_sector_summary,
     "US-native aggregate MAC by subsector (total cost / total abatement)"),
    ("MAC_State", us_province_summary,
     "US-native aggregate MAC by state"),
    ("MAC_Region", us_region_summary,
     "US-native aggregate MAC by region"),
    ("MAC_Sector_Mean", us_sector_mac_mean,
     "Simple facility mean and median MAC by subsector (reference)"),
    ("MAC_State_Mean", us_state_mac_mean,
     "Simple facility mean and median MAC by state (reference)"),
    ("MAC_Region_Mean", us_region_mac_mean,
     "Simple facility mean and median MAC by region (reference)"),
    ("Breakeven", us_native_breakeven_df,
     "US-native breakeven grid emission factor per facility, scenario and year (eGRID 2023 state/region grid EFs)"),
])
print("  Saved: us_native_results.xlsx")

# The NREL temperature-match log is complete only now (it includes the Stage 10
# lookups), so it is appended to the facility matching / fuel allocation
# workbook written in Stage 4.
append_sheet_to_workbook(
    FACILITY_MATCHING_FILE, "NREL_Temp_Match_Log",
    pd.DataFrame(NREL_TEMP_MATCH_LOG).drop_duplicates(),
    "NAICS codes looked up in the NREL temperature split, the stage that looked them up, and how each matched "
    "(archetype / exact / prefix / default)")
print("  Appended NREL_Temp_Match_Log to: facility_matching_and_fuel_allocation.xlsx")
print("✓ Stage 10 complete.")

# ═════════════════════════════════════════════════════════════════════════
# STAGE 11 — CANADA vs. US COMPARISON FIGURES
# ═════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70); print("STAGE 11 - Canada vs. US Comparison"); print("=" * 70)
plt.rcParams.update({"font.size": 12, "axes.titlesize": 13, "axes.labelsize": 12})
# FigI (CA-vs-US LCOH comparison) is generated at the end of Stage 10.2,
# right after us_scope's LCOH columns are computed, alongside the other LCOH
# figure (FigJ, Stage 5) rather than here.

# 11.2 — Electrification potential comparison
ca_ep = _elec_potential(sizing_df)
_stages = ["Stage 1", "Stage 2", "Stage 3"]
_ca_vals = [ca_ep[f"stage{s}_elec_pct"] for s in [1, 2, 3]]
_us_vals = [us_ep[f"stage{s}_elec_pct"] for s in [1, 2, 3]]
_x = np.arange(len(_stages)); _w = 0.32
fig, ax = plt.subplots(figsize=(7, 6))
b1 = ax.bar(_x - _w / 2, _ca_vals, _w, label="Canada", color="#1f77b4")
b2 = ax.bar(_x + _w / 2, _us_vals, _w, label="US",     color="#d62728")
for bars in [b1, b2]:
    for bar in bars:
        h = bar.get_height()
        if not np.isnan(h):
            ax.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.0f}%",
                    ha="center", va="bottom")
ax.set_xticks(_x); ax.set_xticklabels(_stages)
ax.set_ylabel("Electrification potential (%)"); ax.set_ylim(0, 112)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
ax.legend(frameon=False)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "FigG_Electrification_Potential_CA_vs_US.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigG_Electrification_Potential_CA_vs_US.png")

# ── Figure H: US aggregated MAC by electricity region (ISO/RTO market) ──────
# Clusters US facilities by electricity region (STATE_TO_ISO_REGION) rather
# than comparing US and Canada nationally — grid price and carbon intensity
# vary by electricity market within the US, so a region-level breakdown is
# more informative than a single US-wide number. Uses the same Eq. A27
# aggregation (sum of lifetime delta_cost / sum of lifetime delta_em) as
# Figures M1 and M2, computed per region/stage/scenario from us_region_summary.

_region_hatch_info = {}
if not us_mac_df.empty:
    for (sc_r, stage_r, region_r), grp_r in us_mac_df.groupby(["scenario", "stage", "region"]):
        em_r = grp_r["delta_em_t_CO2e"].dropna()
        if len(em_r):
            _region_hatch_info[(sc_r, stage_r, region_r)] = (em_r < 0).mean()

_STAGE_YEAR_H = STAGE_TERMINAL_YEAR  # shared with CA MAC/LCOH/load-profile/sensitivity (05_merge_reconciliation_shared_constants.py); label-only here
_STAGE_COLORS_US = {1: "#9ecae1", 2: "#4292c6", 3: "#08519c"}
_us_scenarios = [s for s in ["Current", "Net_Zero"] if s in us_region_summary["scenario"].unique()]

# Panel width scales with the number of regions plotted (rather than a flat
# 9in/panel) so that a panel with ~20 regions gets enough horizontal room
# for each region's 3 stage-bars and their value labels to stay legible;
# without this, labels for adjacent bars/regions crowd together and overlap.
_panel_widths_h = []
for sc_h in _us_scenarios:
    n_reg_h = us_region_summary.loc[us_region_summary["scenario"] == sc_h, "region"].nunique()
    _panel_widths_h.append(max(9, 0.85 * n_reg_h))
fig, axes = plt.subplots(1, max(len(_us_scenarios), 1),
                          figsize=(sum(_panel_widths_h) or 9, 6), sharey=False)
axes = np.atleast_1d(axes)

for panel_idx, sc_h in enumerate(_us_scenarios):
    ax = axes[panel_idx]
    sub_h = us_region_summary[us_region_summary["scenario"] == sc_h].copy()
    regions_h = sorted(sub_h["region"].unique())
    if not regions_h:
        ax.set_visible(False)
        continue
    # Extra spacing between region clusters (beyond the bar width itself)
    # gives the rotated value labels room to breathe on either side.
    x = np.arange(len(regions_h)) * 1.35
    w = 0.26
    for i, stage_h in enumerate([1, 2, 3]):
        vals, ns, hatches = [], [], []
        for region_h in regions_h:
            row_h = sub_h[(sub_h["stage"] == stage_h) & (sub_h["region"] == region_h)]
            if row_h.empty or pd.isna(row_h["MAC_USD_per_tCO2e"].values[0]):
                vals.append(np.nan); ns.append(0); hatches.append(False)
            else:
                vals.append(row_h["MAC_USD_per_tCO2e"].values[0])
                ns.append(int(row_h["n_facilities"].values[0]))
                frac_neg = _region_hatch_info.get((sc_h, stage_h, region_h), 0.0)
                hatches.append(frac_neg >= 0.5)
        bars = ax.bar(x + (i - 1) * w, vals, w, label=f"Stage {stage_h} ({_STAGE_YEAR_H[stage_h]})",
                      color=_STAGE_COLORS_US[stage_h], zorder=3)
        for bar, val, n, hatched in zip(bars, vals, ns, hatches):
            if np.isnan(val):
                continue
            if hatched:
                bar.set_hatch("//")
            # Rotated (vertical) labels take up much less horizontal space,
            # so neighbouring bars' labels don't run into each other.
            ax.text(bar.get_x() + bar.get_width() / 2, val, f"{val:,.0f} (n={n})",
                    ha="center", va="bottom" if val >= 0 else "top",
                    rotation=90, fontsize=6.5)
    ax.set_xticks(x); ax.set_xticklabels(regions_h, rotation=35, ha="right", fontsize=9)
    ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
    ax.set_ylabel(r"Aggregated MAC (2025 USD / t CO$_2$e)")
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.set_title(sc_h.replace("_", " "), fontsize=12, fontweight="bold")
    # Headroom so the tallest rotated label isn't clipped by the axes edge.
    ymin, ymax = ax.get_ylim()
    span = ymax - ymin
    ax.set_ylim(ymin - 0.06 * span, ymax + 0.12 * span)
    if panel_idx == 0:
        ax.legend(frameon=True, fontsize=9)

plt.tight_layout()
plt.savefig(OUTPUT_DIR / "FigH_MAC_US_by_Region.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigH_MAC_US_by_Region.png")
print("✓ Stage 11 complete.")

# ══════════════════════════════════════════════════════════════════════════════
