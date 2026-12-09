"""
07_electrification_and_mac_stage7_8.py

STAGE 7 / 8 — Electrification potential by sector/province (writes
electrification_potential.xlsx; FigF Canadian heat demand by temperature
tier), then marginal abatement cost
(MAC) calculation and figures (FigM1-M6) by facility/scenario/stage; writes
mac_results.xlsx. Also produces the Canadian heat-demand figures (FigF by
temperature tier, FigF2 by subsector and province) and the province x subsector
useful-heat workbook.

CORE LOGIC: compute_facility_mac(), which combines grid emission factors,
GDP-scaled heat growth, and boiler capital/O&M costs into a single MAC value
per facility. Figures apply an IQR-based outlier filter before plotting.

This file is one of the 14 stage files (01-10, with 03 and 08 split into a/b
parts, plus the 11_ and 12_ analysis stages). Normally it is executed by
main.py. However, the AUTO-CHAIN mechanism below allows it to be run directly
by automatically executing predecessor stages into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('06_lcoh_and_fossil_fuel_figures_stage5_6.py') via exec(), directly
# into THIS module's globals() dict (not runpy.run_path, which would build a
# separate globals dict per stage — that breaks any function defined in an
# earlier stage that reads a name only assigned in a later one, e.g.
# resolve_bp_shares_for_tier() [Stage 2] reading can_bp_lookup [Stage 3], a
# forward reference, valid because Python resolves function globals at
# call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   BASE_YEAR, CA_PROVINCE_ELECTRICITY_PJ_BASE, CA_YEAR, BOILER_EFFICIENCY, DISCOUNT_RATE, MED_TEMP_CAPEX_MULTIPLIER, HIGH_TEMP_CAPEX_MULTIPLIER, ELEC_CAPEX_SCALE, GJ_PER_MMBTU, LOW_PROCESS_ELEC_EFF, LOW_PROCESS_OVEN_PARAMS, MED_HIGH_ELEC_EFF, ELECTRODE_BOILER_PARAMS, ELECTRODE_EFF, FUEL_PRICE, LIFETIME, NG_BOILER_PARAMS, OUTPUT_DIR, PJ_TO_KW, PJ_TO_MMBTU, PROCESS_HEAT_EFFICIENCY, PROVINCE_TO_ABBR_BY_UPPER, ABBR_TO_PROV, PROV_FULL_BY_GHGRP, SECTOR_DISPLAY, STEAM_DIST_EFF, TEMP_FUELS, STAGE_LEVELS, LEVEL_YEAR, STAGE_TERMINAL_YEAR, _get_fuel_ef, _scale_cost, ca_naics_col, df, ef_cur, ef_nz, em_col, ff_all, gdp_cur, gdp_nz, gdp_scale, get_ca_fuel_price, get_grid_ef, in_analysis_scope, mpatches, np, pd, plt, resolve_bp_shares, resolve_bp_shares_for_tier, sizing_df
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '06_lcoh_and_fossil_fuel_figures_stage5_6.py'

_REQUIRED_NAMES = [
    'BASE_YEAR',
    'CA_PROVINCE_ELECTRICITY_PJ_BASE',
    'CA_YEAR',
    'BOILER_EFFICIENCY',
    'DISCOUNT_RATE',
    'MED_TEMP_CAPEX_MULTIPLIER',
    'HIGH_TEMP_CAPEX_MULTIPLIER',
    'ELEC_CAPEX_SCALE',
    'GJ_PER_MMBTU',
    'LEVEL_YEAR',
    'LOW_PROCESS_ELEC_EFF',
    'MED_HIGH_ELEC_EFF',
    'ELECTRODE_BOILER_PARAMS',
    'LOW_PROCESS_OVEN_PARAMS',
    'ELECTRODE_EFF',
    'FUEL_PRICE',
    'LIFETIME',
    'NG_BOILER_PARAMS',
    'OUTPUT_DIR',
    'PJ_TO_KW',
    'PJ_TO_MMBTU',
    'PROCESS_HEAT_EFFICIENCY',
    'PROVINCE_TO_ABBR_BY_UPPER',
    'ABBR_TO_PROV',
    'PROV_FULL_BY_GHGRP',
    'SECTOR_DISPLAY',
    'STAGE_LEVELS',
    'STAGE_TERMINAL_YEAR',
    'STEAM_DIST_EFF',
    'TEMP_FUELS',
    '_get_fuel_ef',
    '_scale_cost',
    'ca_naics_col',
    'df',
    'ef_cur',
    'ef_nz',
    'em_col',
    'ff_all',
    'gdp_cur',
    'gdp_nz',
    'gdp_scale',
    'get_ca_fuel_price',
    'get_grid_ef',
    'in_analysis_scope',
    'mpatches',
    'np',
    'pd',
    'plt',
    'resolve_bp_shares',
    'resolve_bp_shares_for_tier',
    'sizing_df',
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
        f"Auto-chain for 07_electrification_and_mac_stage7_8.py did not produce required name(s): {_missing}. "
        f"Check 06_lcoh_and_fossil_fuel_figures_stage5_6.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════════════════
# STAGE 7 – ELECTRIFICATION POTENTIAL
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STAGE 7 – Electrification Potential")
print("=" * 70)

_STAGE_FOSSIL_KEY = {1: "fossil_low_PJ", 2: "fossil_med_PJ", 3: "fossil_high_PJ"}

# ── Per-facility technology split, by tier ──────────────────────────────────
# Electrification technology is assigned by BOTH temperature tier AND
# boiler-share vs. process-share within that tier, not by tier alone:
#   - Boiler-share heat (steam/hot-water production), at ANY tier, plus
#     Low-tier (<200C) process-share heat (direct-fired dryers/ovens) ->
#     electrode-class technology (ELECTRODE_EFF). Electrode boilers and
#     electric-resistance process equipment are not temperature-limited in
#     the way the report caps electrode-boiler/HTHP steam replacement at
#     200C for boiler-share heat -- see UCSB Clean Heat Climate Opportunity
#     report -- so boiler-share heat above 200C still uses this bucket.
#   - Medium/High-tier (>=200C) process-share heat (direct-fired kilns,
#     furnaces, calciners) -> MED_HIGH_ELEC-class technology (MED_HIGH_ELEC_EFF), since electric
#     arc furnace / high-temperature resistance technology is this model's
#     proxy for direct-fired process heat above the electrode-boiler/HTHP
#     range.
# This split is computed once per facility here (via resolve_bp_shares for
# US-matched facilities, NREL-only; resolve_bp_shares_for_tier for CA-only
# facilities, NRCan-first) and stored in sizing_df so that Stage 7's
# electrification-potential percentages and Stage 8's MAC curves are built
# from an identical technology assignment.
for _lvl in ["Low", "Medium", "High"]:
    sizing_df[f"_S7_{_lvl}_Boiler_PJ"]  = 0.0
    sizing_df[f"_S7_{_lvl}_Process_PJ"] = 0.0

for _idx, _row in sizing_df.iterrows():
    _naics_str_s7  = str(_row.get("naics_str", "")).split(".")[0].strip()
    _naics_ca_s7   = str(_row.get(ca_naics_col, "")).split(".")[0].strip()
    _is_matched_s7 = bool(_row.get("is_us_matched", False))
    for _lvl in ["Low", "Medium", "High"]:
        _b_tot = _p_tot = 0.0
        for _fuel in TEMP_FUELS:
            _pj = float(_row.get(f"{_fuel}_{_lvl}", 0) or 0)
            if _pj <= 0:
                continue
            if _is_matched_s7:
                _bp = resolve_bp_shares(_naics_str_s7, _lvl)
            else:
                _bp = resolve_bp_shares_for_tier(_naics_ca_s7, _naics_str_s7, _fuel, _lvl)
            _b_tot += _pj * _bp["Boiler_Share"]  * BOILER_EFFICIENCY.get(_fuel, 0.70) * STEAM_DIST_EFF
            _p_tot += _pj * _bp["Process_Share"] * PROCESS_HEAT_EFFICIENCY
        sizing_df.loc[_idx, f"_S7_{_lvl}_Boiler_PJ"]  = _b_tot
        sizing_df.loc[_idx, f"_S7_{_lvl}_Process_PJ"] = _p_tot
print("  Per-facility boiler/process technology split computed for all tiers.")

def _elec_potential(df):
    elec_baseline = df["Electricity"].fillna(0).sum()
    low_heat  = df["Low_Process_Heat_PJ"].fillna(0).sum()
    med_heat  = df["Medium_Process_Heat_PJ"].fillna(0).sum()
    high_heat = df["High_Process_Heat_PJ"].fillna(0).sum()
    f_low  = sum(df[f"{fuel}_Low"].fillna(0).sum()    for fuel in TEMP_FUELS)
    f_med  = sum(df[f"{fuel}_Medium"].fillna(0).sum() for fuel in TEMP_FUELS)
    f_high = sum(df[f"{fuel}_High"].fillna(0).sum()   for fuel in TEMP_FUELS)

    # Electricity INPUT required per tier, using Stage 8's technology split:
    # electrode-class bucket (boiler-share of this tier, PLUS Low-tier
    # process-share) divides by ELECTRODE_EFF, with STEAM_DIST_EFF applied
    # only to the true boiler-share portion (electrode boiler feeds the same
    # steam network as the NG boiler it replaces; direct-fired process heat
    # never did). MED_HIGH_ELEC bucket (Medium/High process-share only) divides by
    # MED_HIGH_ELEC_EFF, also with no distribution loss.
    boiler_low   = df["_S7_Low_Boiler_PJ"].fillna(0).sum()
    boiler_med   = df["_S7_Medium_Boiler_PJ"].fillna(0).sum()
    boiler_high  = df["_S7_High_Boiler_PJ"].fillna(0).sum()
    process_low  = df["_S7_Low_Process_PJ"].fillna(0).sum()
    process_med  = df["_S7_Medium_Process_PJ"].fillna(0).sum()
    process_high = df["_S7_High_Process_PJ"].fillna(0).sum()

    r_low  = ((boiler_low  / (ELECTRODE_EFF * STEAM_DIST_EFF)) if boiler_low  > 0 else 0.0) \
             + ((process_low  / ELECTRODE_EFF) if process_low  > 0 else 0.0)
    r_med  = ((boiler_med  / (ELECTRODE_EFF * STEAM_DIST_EFF)) if boiler_med  > 0 else 0.0) \
             + ((process_med  / MED_HIGH_ELEC_EFF)       if process_med  > 0 else 0.0)
    r_high = ((boiler_high / (ELECTRODE_EFF * STEAM_DIST_EFF)) if boiler_high > 0 else 0.0) \
             + ((process_high / MED_HIGH_ELEC_EFF)       if process_high > 0 else 0.0)
    s1_elec  = r_low;          s1_tot = s1_elec + f_med + f_high
    s2_elec  = r_low + r_med;  s2_tot = s2_elec + f_high
    s3_elec  = r_low + r_med + r_high
    ep1 = 100.0 * s1_elec / s1_tot  if s1_tot  > 0 else np.nan
    ep2 = 100.0 * s2_elec / s2_tot  if s2_tot  > 0 else np.nan
    ep3 = 100.0 if s3_elec > 0 else np.nan
    return {"elec_baseline_PJ": elec_baseline,
            "fossil_low_PJ": f_low, "fossil_med_PJ": f_med, "fossil_high_PJ": f_high,
            "fossil_total_PJ": f_low + f_med + f_high,
            "low_heat_PJ": low_heat, "med_heat_PJ": med_heat, "high_heat_PJ": high_heat,
            "elec_replace_low_PJ": r_low, "elec_replace_med_PJ": r_med,
            "elec_replace_high_PJ": r_high,
            "stage1_elec_PJ": s1_elec, "stage1_total_PJ": s1_tot, "stage1_elec_pct": ep1,
            "stage2_elec_PJ": s2_elec, "stage2_total_PJ": s2_tot, "stage2_elec_pct": ep2,
            "stage3_elec_PJ": s3_elec, "stage3_total_PJ": s3_elec, "stage3_elec_pct": ep3}

nat_ep = _elec_potential(sizing_df)
print(f"  Stage 1 (Low heat):       {nat_ep['stage1_elec_pct']:.1f}%")
print(f"  Stage 2 (Low+Med heat):   {nat_ep['stage2_elec_pct']:.1f}%")
print(f"  Stage 3 (All heat):       {nat_ep['stage3_elec_pct']:.1f}%")

ep_summary_rows = []
for sn, label in [(1, "Stage 1 - Low Heat"),
                   (2, "Stage 2 - Low+Med Heat"),
                   (3, "Stage 3 - All Heat")]:
    # Blended/implied efficiency = this tier's useful heat / this tier's
    # electricity input. Reported here instead of a single per-tier constant
    # because each tier mixes two technologies: boiler-share heat (any tier)
    # uses ELECTRODE_EFF with the steam-distribution loss; process-share
    # heat uses ELECTRODE_EFF (Low tier) or MED_HIGH_ELEC_EFF (Medium/High tier), with
    # no distribution loss for either. A single scalar per tier would only
    # be exact for a tier that is 100% one technology, which is rarely the
    # case, so this figure is computed directly from the modeled PJ flows.
    _low_eff  = (nat_ep["low_heat_PJ"]  / nat_ep["elec_replace_low_PJ"]) if nat_ep["elec_replace_low_PJ"]  > 0 else np.nan
    _med_eff  = (nat_ep["med_heat_PJ"]  / nat_ep["elec_replace_med_PJ"]) if nat_ep["elec_replace_med_PJ"]  > 0 else np.nan
    _high_eff = (nat_ep["high_heat_PJ"] / nat_ep["elec_replace_high_PJ"]) if nat_ep["elec_replace_high_PJ"] > 0 else np.nan
    ep_summary_rows.append({
        "Stage": label, "Stage_Num": sn,
        "Low_Heat_Implied_Elec_Eff":       round(_low_eff, 4)  if not np.isnan(_low_eff)  else np.nan,
        "Medium_Heat_Implied_Elec_Eff":    round(_med_eff, 4)  if not np.isnan(_med_eff)  else np.nan,
        "High_Heat_Implied_Elec_Eff":      round(_high_eff, 4) if not np.isnan(_high_eff) else np.nan,
        "Elec_Baseline_PJ":           nat_ep["elec_baseline_PJ"],
        "Fossil_Stage_PJ":            nat_ep[_STAGE_FOSSIL_KEY[sn]],
        "Total_Elec_At_Stage_PJ":     nat_ep[f"stage{sn}_elec_PJ"],
        "Total_Energy_At_Stage_PJ":   nat_ep[f"stage{sn}_total_PJ"],
        "Electrification_Potential_Pct": nat_ep[f"stage{sn}_elec_pct"],
    })
ep_summary_df = pd.DataFrame(ep_summary_rows)

ep_prov_rows = []
for prov, grp in sizing_df.groupby("province"):
    ep = _elec_potential(grp)
    for sn in [1, 2, 3]:
        ep_prov_rows.append({"Province": prov, "Stage_Num": sn,
                              "Total_Elec_At_Stage_PJ":   ep[f"stage{sn}_elec_PJ"],
                              "Total_Energy_At_Stage_PJ": ep[f"stage{sn}_total_PJ"],
                              "Electrification_Potential_Pct": ep[f"stage{sn}_elec_pct"]})
ep_prov_df = pd.DataFrame(ep_prov_rows)

ep_sec_rows = []
for sec, grp in sizing_df.groupby("sector"):
    ep = _elec_potential(grp)
    for sn in [1, 2, 3]:
        ep_sec_rows.append({"Sector": sec, "Stage_Num": sn,
                             "Total_Elec_At_Stage_PJ":   ep[f"stage{sn}_elec_PJ"],
                             "Total_Energy_At_Stage_PJ": ep[f"stage{sn}_total_PJ"],
                             "Electrification_Potential_Pct": ep[f"stage{sn}_elec_pct"]})
ep_sec_df = pd.DataFrame(ep_sec_rows)

with pd.ExcelWriter(OUTPUT_DIR / "electrification_potential.xlsx", engine="openpyxl") as xw:
    ep_summary_df.to_excel(xw, sheet_name="National_Summary",   index=False)
    ep_prov_df.to_excel(xw,    sheet_name="Province_Breakdown", index=False)
    ep_sec_df.to_excel(xw,     sheet_name="Sector_Breakdown",   index=False)
print("  Saved: electrification_potential.xlsx")


# ── FigF: Canadian sector heat demand by temperature tier ───────────────────
# Stacked bar chart of USEFUL HEAT DEMAND (not fuel input) by temperature
# tier, per subsector. Fuel input and heat demand differ by the fuel-to-
# heat conversion efficiency of the equipment burning it, so summing
# sizing_df's {fuel}_Low/_Medium/_High columns directly gives fuel PJ, not
# heat PJ. This figure instead converts to useful heat, matching this
# pipeline's own established useful-heat convention (the same one
# Boiler_Useful_Heat_PJ / compute_total_boiler_heat_us and the
# electrification calculations elsewhere use):
#   Boiler-share heat   = fuel_pj * boiler_share  * BOILER_EFFICIENCY[fuel] * STEAM_DIST_EFF
#   Process-share heat  = fuel_pj * process_share * PROCESS_HEAT_EFFICIENCY
# (Process-share carries no distribution loss, since direct-fired process
# heat -- dryers, ovens, kilns, furnaces -- never passed through a steam
# network to begin with.) Boiler-share and process-share are then summed
# per tier to get that tier's total useful heat demand. Tiers follow the
# Canadian NAICS End-Use Temperature Summary convention used throughout the
# pipeline: Low = <200°C, Medium = 200-700°C, High = >700°C.
_figf_scope = sizing_df[sizing_df["naics_original"].apply(in_analysis_scope)].copy()
_figf_scope["_sector_disp"] = _figf_scope["sector"].map(SECTOR_DISPLAY).fillna(_figf_scope["sector"])

def _figf_heat_pj_by_tier(row):
    """Useful heat PJ (boiler-share + process-share) for one facility, by
    tier, using the same NRCan-first (unmatched) / NREL-only (matched)
    boiler/process share resolution used everywhere else in the pipeline."""
    naics_us = str(row.get("naics_str", row.get("naics_original", ""))).split(".")[0].strip()
    naics_ca = str(row.get(ca_naics_col, row.get("naics_original", ""))).split(".")[0].strip()
    is_matched = bool(row.get("is_us_matched", False))
    heat_by_tier = {"Low": 0.0, "Medium": 0.0, "High": 0.0}
    for tier in heat_by_tier:
        for fuel in TEMP_FUELS:
            pj = float(row.get(f"{fuel}_{tier}", 0) or 0)
            if pj <= 0:
                continue
            bp = (resolve_bp_shares(naics_us, tier) if is_matched
                  else resolve_bp_shares_for_tier(naics_ca, naics_us, fuel, tier))
            heat_by_tier[tier] += (pj * bp["Boiler_Share"]  * BOILER_EFFICIENCY.get(fuel, 0.70) * STEAM_DIST_EFF
                                  + pj * bp["Process_Share"] * PROCESS_HEAT_EFFICIENCY)
    return heat_by_tier

_figf_rows = []
for _sector_f, _sub_f in _figf_scope.groupby("_sector_disp"):
    _tier_totals = {"Low": 0.0, "Medium": 0.0, "High": 0.0}
    for _, _row_f in _sub_f.iterrows():
        _heat_f = _figf_heat_pj_by_tier(_row_f)
        for _tier_key in _tier_totals:
            _tier_totals[_tier_key] += _heat_f[_tier_key]
    _figf_rows.append({"Subsector": _sector_f,
                        "Low": _tier_totals["Low"],
                        "Medium": _tier_totals["Medium"],
                        "High": _tier_totals["High"]})
_figf_df = pd.DataFrame(_figf_rows).set_index("Subsector")
_figf_df["Total"] = _figf_df.sum(axis=1)
_figf_df = _figf_df.sort_values("Total", ascending=False)

_figf_export = _figf_df.reset_index().rename(columns={
    "Low": "Low_LT200C_PJ", "Medium": "Medium_200to700C_PJ",
    "High": "High_GT700C_PJ", "Total": "Total_PJ"})
_figf_export.to_excel(OUTPUT_DIR / "FigF_Heat_Demand_by_Temperature_data.xlsx", index=False)
print("  Saved: FigF_Heat_Demand_by_Temperature_data.xlsx")

fig, ax = plt.subplots(figsize=(11, 7))
_figf_x = np.arange(len(_figf_df))
_figf_bottom = np.zeros(len(_figf_df))
for _tier_f, _label_f, _color_f in [
        ("Low", "<200°C", "#2A9D8F"), ("Medium", "200–700°C", "#E9C46A"),
        ("High", ">700°C", "#6A4C93")]:
    _vals_f = _figf_df[_tier_f].values
    ax.bar(_figf_x, _vals_f, bottom=_figf_bottom, color=_color_f,
           edgecolor="black", linewidth=0.5, label=_label_f)
    _figf_bottom += _vals_f
for _xi, _total_f in zip(_figf_x, _figf_bottom):
    ax.text(_xi, _total_f, f"{_total_f:.0f}", ha="center", va="bottom", fontsize=12)
ax.set_xticks(_figf_x); ax.set_xticklabels(_figf_df.index, fontsize=11)
ax.set_ylabel("Total heat energy consumed (PJ)")
ax.grid(axis="y", alpha=0.3)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
ax.legend(frameon=True, edgecolor="black", facecolor="white", framealpha=1, loc="upper right")
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "FigF_CA_Heat_Demand_by_Temperature.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigF_CA_Heat_Demand_by_Temperature.png")

# ── FigF2: Canadian sector heat demand by province ───────────────────────────
# Companion to FigF: same x-axis (subsectors, sorted by total), same facility
# scope and the same per-facility useful-heat calculation (_figf_heat_pj_by_tier,
# summed over Low/Medium/High), but each bar is stacked by PROVINCE instead of
# temperature tier -- showing how each subsector's heat demand is distributed
# across provinces. Bar totals therefore equal FigF's. Font sizes are inherited
# from the plt.rcParams block at the top of Stage 5/6, as in FigF.
_figf2_scope = _figf_scope.copy()
_figf2_scope["_prov_abbr"] = (_figf2_scope["province"].astype(str).str.upper()
                              .map(PROVINCE_TO_ABBR_BY_UPPER).fillna(_figf2_scope["province"]))
_figf2_tiers = pd.DataFrame([_figf_heat_pj_by_tier(_row_f2) for _, _row_f2 in _figf2_scope.iterrows()],
                            index=_figf2_scope.index)   # Low / Medium / High useful heat per facility (PJ)
_figf2_scope["_heat_pj"] = _figf2_tiers.sum(axis=1)
_figf2_df = (_figf2_scope.pivot_table(index="_sector_disp", columns="_prov_abbr", values="_heat_pj",
                                      aggfunc="sum", fill_value=0.0))
_figf2_provs = [p for p in ["AB", "BC", "MB", "ON", "QC", "SK"] if p in _figf2_df.columns]
_figf2_df = _figf2_df[_figf2_provs]
_figf2_df["Total"] = _figf2_df.sum(axis=1)
_figf2_df = _figf2_df.sort_values("Total", ascending=False)

_figf2_names = {"AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba", "ON": "Ontario",
                "QC": "Quebec", "SK": "Saskatchewan"}
_figf2_export = _figf2_df.reset_index().rename(columns={"_sector_disp": "Subsector", "Total": "Total_PJ"})
_figf2_export.to_excel(OUTPUT_DIR / "Fig_CA_Heat_Demand_by_Subsector_and_Province_data.xlsx", index=False)
print("  Saved: Fig_CA_Heat_Demand_by_Subsector_and_Province_data.xlsx")

# Paul Tol "muted" qualitative palette (colour-blind safe, print-friendly).
_figf2_colors = {"ON": "#332288", "QC": "#88CCEE", "BC": "#117733", "AB": "#DDCC77", "SK": "#CC6677", "MB": "#882255"}
_figf2_order = list(_figf2_df[_figf2_provs].sum().sort_values(ascending=False).index)  # largest province at the bottom
fig, ax = plt.subplots(figsize=(11, 7))
_figf2_x = np.arange(len(_figf2_df))
_figf2_bottom = np.zeros(len(_figf2_df))
for _prov_f2 in _figf2_order:
    _vals_f2 = _figf2_df[_prov_f2].values
    ax.bar(_figf2_x, _vals_f2, bottom=_figf2_bottom, color=_figf2_colors.get(_prov_f2, "#999999"),
           edgecolor="black", linewidth=0.5, label=_figf2_names.get(_prov_f2, _prov_f2))
    _figf2_bottom += _vals_f2
for _xi, _total_f2 in zip(_figf2_x, _figf2_bottom):
    ax.text(_xi, _total_f2, f"{_total_f2:.0f}", ha="center", va="bottom", fontsize=12)
ax.set_xticks(_figf2_x); ax.set_xticklabels(_figf2_df.index, fontsize=11)
ax.set_ylabel("Total heat energy consumed (PJ)")
ax.grid(axis="y", alpha=0.3)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
ax.legend(frameon=True, edgecolor="black", facecolor="white", framealpha=1, loc="upper right")
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "Fig_CA_Heat_Demand_by_Subsector_and_Province.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: Fig_CA_Heat_Demand_by_Subsector_and_Province.png")

# ── Province x subsector useful-heat workbook ─────────────────────────────────
# Same heat-demand analysis as FigF / FigF2 above, so it lives with them: total
# useful heat (boiler + process, Low/Medium/High tiers, PJ/yr) per province and
# industrial subsector, from the SAME per-facility calculation (_figf2_tiers), so
# the workbook, FigF and FigF2 always agree. Boiler_Useful_Heat_PJ is a subset of
# that total, so process heat = total - boiler.
from openpyxl import Workbook as _Workbook
from openpyxl.styles import Alignment as _Align, Border as _Border, Font as _Font, PatternFill as _Fill, Side as _Side
from openpyxl.utils import get_column_letter as _cl

_hc = pd.DataFrame({
    "facility_id": _figf2_scope["facility_id"],
    "province": _figf2_scope["_prov_abbr"],
    "Sector": _figf2_scope["Sector"],
    "Low_Process_Heat_PJ": _figf2_tiers["Low"],
    "Medium_Process_Heat_PJ": _figf2_tiers["Medium"],
    "High_Process_Heat_PJ": _figf2_tiers["High"],
    "Boiler_Useful_Heat_PJ": pd.to_numeric(_figf2_scope["Boiler_Useful_Heat_PJ"], errors="coerce"),
}).dropna(subset=["province", "Sector"])
for _c in ["Low_Process_Heat_PJ", "Medium_Process_Heat_PJ", "High_Process_Heat_PJ", "Boiler_Useful_Heat_PJ"]:
    _hc[_c] = pd.to_numeric(_hc[_c], errors="coerce").fillna(0.0).clip(lower=0.0)
_hc["total_pj"] = _hc[["Low_Process_Heat_PJ", "Medium_Process_Heat_PJ", "High_Process_Heat_PJ"]].sum(axis=1)
_hc = _hc[_hc["total_pj"] > 0]

_provs = [p for p in ["AB", "BC", "MB", "ON", "QC", "SK"] if p in set(_hc["province"])]
_subs = sorted(_hc["Sector"].unique())
_piv = _hc.pivot_table(index="Sector", columns="province", values="total_pj", aggfunc="sum", fill_value=0.0)

_F = "Arial"
_hdr_fill, _sub_fill = _Fill("solid", fgColor="1F3864"), _Fill("solid", fgColor="D9E1F2")
_hdr_font, _body, _bold = _Font(name=_F, bold=True, color="FFFFFF"), _Font(name=_F), _Font(name=_F, bold=True)
_nf = '#,##0.00;(#,##0.00);"-"'

_wbh = _Workbook()
_ws = _wbh.active
_ws.title = "Heat by Province"
_ws["A1"] = f"Useful process heat demand by province and industrial subsector (PJ/yr, {BASE_YEAR} baseline)"
_ws["A1"].font = _Font(name=_F, bold=True, size=13)
_ws["A2"] = ('Pipeline-calculated useful heat (boiler + process, Low/Medium/High tiers; CHP/non-process fuel '
             'excluded). "-" = no facilities in scope.')
_ws["A2"].font = _Font(name=_F, italic=True, size=9)
_r0, _tc = 4, 2 + len(_provs)
for _j, _h in enumerate(["Subsector"] + _provs + ["Canada total"]):
    _c = _ws.cell(_r0, 1 + _j, _h)
    _c.font, _c.fill, _c.alignment = _hdr_font, _hdr_fill, _Align(horizontal="center")
for _i, _s in enumerate(_subs):
    _r = _r0 + 1 + _i
    _ws.cell(_r, 1, _s).font = _body
    for _j, _p in enumerate(_provs):
        _c = _ws.cell(_r, 2 + _j, float(_piv.loc[_s, _p]) if _p in _piv.columns else 0.0)
        _c.number_format, _c.font = _nf, _body
    _c = _ws.cell(_r, _tc, f"=SUM(B{_r}:{_cl(_tc - 1)}{_r})")
    _c.number_format, _c.font = _nf, _bold
_rt = _r0 + 1 + len(_subs)
_ws.cell(_rt, 1, "All subsectors")
for _j in range(2, _tc + 1):
    _ws.cell(_rt, _j, f"=SUM({_cl(_j)}{_r0 + 1}:{_cl(_j)}{_rt - 1})").number_format = _nf
for _j in range(1, _tc + 1):
    _ws.cell(_rt, _j).font, _ws.cell(_rt, _j).fill = _bold, _sub_fill
    _ws.cell(_rt, _j).border = _Border(top=_Side(style="thin", color="999999"))
_ws.column_dimensions["A"].width = 26
for _j in range(2, _tc + 1):
    _ws.column_dimensions[_cl(_j)].width = 13
_ws.freeze_panes = "B5"

_w2 = _wbh.create_sheet("Tier Detail")
for _j, _h in enumerate(["Province", "Subsector", "Low (<200C) PJ", "Medium (200-700C) PJ", "High (>700C) PJ",
                         "Total useful heat PJ", "Boiler PJ", "Process PJ", "Facilities"]):
    _c = _w2.cell(1, 1 + _j, _h)
    _c.font, _c.fill = _hdr_font, _hdr_fill
    _c.alignment = _Align(horizontal="center", wrap_text=True)
_g = _hc.groupby(["province", "Sector"]).agg(
    low=("Low_Process_Heat_PJ", "sum"), med=("Medium_Process_Heat_PJ", "sum"), high=("High_Process_Heat_PJ", "sum"),
    boiler=("Boiler_Useful_Heat_PJ", "sum"), n=("facility_id", "nunique"))
_r = 2
for _p in _provs:
    for _s in _subs:
        if (_p, _s) not in _g.index:
            continue
        _x = _g.loc[(_p, _s)]
        _vals = [_p, _s, float(_x["low"]), float(_x["med"]), float(_x["high"]), f"=SUM(C{_r}:E{_r})",
                 float(_x["boiler"]), f"=F{_r}-G{_r}", int(_x["n"])]
        for _j, _v in enumerate(_vals):
            _c = _w2.cell(_r, 1 + _j, _v)
            _c.font = _body
            if 2 <= _j <= 7:
                _c.number_format = _nf
        _r += 1
_w2.cell(_r, 1, "Total")
for _j in range(3, 10):
    _w2.cell(_r, _j, f"=SUM({_cl(_j)}2:{_cl(_j)}{_r - 1})").number_format = _nf if _j < 9 else "#,##0"
for _j in range(1, 10):
    _w2.cell(_r, _j).font, _w2.cell(_r, _j).fill = _bold, _sub_fill
_w2.column_dimensions["A"].width, _w2.column_dimensions["B"].width = 10, 26
for _j in range(3, 10):
    _w2.column_dimensions[_cl(_j)].width = 16
_w2.row_dimensions[1].height = 32
_w2.freeze_panes = "C2"

_wn = _wbh.create_sheet("Notes")
for _i, _t in enumerate([
    "Source: same per-facility useful-heat calculation as FigF / FigF2 (Stage 7): fuel PJ x boiler/process share x efficiency, by tier; Boiler PJ = Boiler_Useful_Heat_PJ (a subset of the total).",
    "Heat is USEFUL heat delivered to the process, not fuel input (fuel input divides by boiler eff., 0.80 steam-distribution eff., 0.75 direct-process eff.).",
    "CHP / non-process fuel is excluded (carried as NPH downstream), so values are well below total reported industrial energy use.",
    "Provinces: AB, BC, MB, ON, QC, SK (as modelled). Subsectors: the pipeline's Sector groupings.",
]):
    _wn.cell(1 + _i, 1, _t).font = _body
_wn.column_dimensions["A"].width = 140

_wbh.save(OUTPUT_DIR / "provincial_industrial_heat_by_subsector.xlsx")
print(f"  Saved: provincial_industrial_heat_by_subsector.xlsx "
      f"(total useful heat {_hc['total_pj'].sum():.2f} PJ/yr across {len(_hc)} facilities)")
print("✓ Stage 7 complete.")

# ══════════════════════════════════════════════════════════════════════════════
# STAGE 8 – MARGINAL ABATEMENT COST
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STAGE 8 – Marginal Abatement Cost")
print("=" * 70)

def _pv_annuity_factor(rate, lifetime):
    return sum(1.0 / (1.0 + rate) ** t for t in range(1, lifetime + 1))

def compute_facility_mac(sizing_df, ef_cur, ef_nz, gdp_cur, gdp_nz,
                          scenario_defs=None, price_scenario_map=None):
    """scenario_defs / price_scenario_map let a caller decouple the grid-EF/
    GDP trajectory from the fuel-price trajectory for a one-at-a-time
    sensitivity run (11_scenario_sensitivity_analysis.py): scenario_defs
    overrides the {output_label: (ef_df, gdp)} mapping normally built from
    ef_cur/ef_nz/gdp_cur/gdp_nz below, and price_scenario_map optionally
    maps an output_label to a DIFFERENT scenario string ("Current" or
    "Global_Net_Zero") to pass into get_ca_fuel_price() -- e.g. holding
    grid EF at ef_nz while pricing fuel as if it were still "Current".
    Neither argument is used by any of this pipeline's normal Stage 7/8
    calls, which always compute the two ordinary output scenarios
    (Current Measures, Global Net-Zero) with price and EF/GDP paired
    together."""
    pv_factor = _pv_annuity_factor(DISCOUNT_RATE, LIFETIME)
    # Cumulative, VINTAGE-YEAR stage definition: Stage 1 = Low only (all
    # converted/priced/emissions-factored at its own 2030 vintage), Stage 2 =
    # Low (still at its 2030 vintage) + Medium (converted/priced/emissions-
    # factored at ITS OWN 2040 vintage), Stage 3 = Low@2030 + Medium@2040 +
    # High (at its own 2050 vintage). This is a genuinely SEQUENTIAL rollout:
    # each tier's cost and emissions are locked to the year IT converts, not
    # to the stage's endpoint year — Low-tier heat converted as part of
    # Stage 2 or 3 still uses 2030 fuel/electricity prices and 2030 grid EF,
    # not 2040's or 2050's. (STAGE_LEVELS/LEVEL_YEAR are shared globals from
    # 05_merge_reconciliation_shared_constants.py, so every stage that
    # re-implements this same cumulative-stage pattern — LCOH in Stage 6,
    # load profiles in Stage 8a/9, US-native in Stage 10, sensitivity in
    # Stage 11 — uses the identical vintage-year assumption.)
    #
    # Each heat type keeps its own electrical efficiency: BOILER-share heat
    # (any tier) -> ELECTRODE_EFF; Low-tier PROCESS-share heat ->
    # LOW_PROCESS_ELEC_EFF; Medium/High-tier PROCESS-share heat ->
    # MED_HIGH_ELEC_EFF (applied inline below via elec_pj_boiler_<level>/
    # elec_pj_low_process/elec_pj_<med|high>_process), since a cumulative
    # stage can contain a mix of all three, each at its own vintage year.
    rows = []
    # Both output scenarios (Current Measures, Global Net-Zero) are computed
    # in one pass over this loop, each with its own grid-EF and GDP series.
    _scenario_defs = (scenario_defs if scenario_defs is not None
                       else {"Current": (ef_cur, gdp_cur), "Global_Net_Zero": (ef_nz, gdp_nz)})
    for sc_key, (ef_df, gdp) in _scenario_defs.items():
        # Which scenario string get_ca_fuel_price() actually prices fuel
        # under -- normally identical to sc_key (the label this row's
        # "scenario" column gets and the ef_df/gdp pairing above), but
        # price_scenario_map can point it at a different one to isolate
        # fuel price from grid EF/GDP (see docstring above).
        price_key = (price_scenario_map or {}).get(sc_key, sc_key)
        for sn, levels in STAGE_LEVELS.items():
            # Each level's GDP-scaled heat-demand growth uses ITS OWN vintage
            # year (LEVEL_YEAR), not a single stage-wide year — computed once
            # per (scenario, stage) here, outside the facility loop, since it
            # doesn't depend on any per-facility data.
            LEVEL_SCALE = {level: gdp_scale(gdp, BASE_YEAR, LEVEL_YEAR[level]) for level in levels}
            stage_terminal_yr = max(LEVEL_YEAR[level] for level in levels)

            for idx, row in sizing_df.iterrows():
                province   = str(row.get("province", "")).strip()
                prov_upper = province.upper().strip()
                if not province or prov_upper not in FUEL_PRICE:
                    continue
                naics_str_mac = str(row.get("naics_str", "")).split(".")[0].strip()
                naics_ca_mac  = str(row.get(ca_naics_col, "")).split(".")[0].strip()
                is_matched_mac = bool(row.get("is_us_matched", False))

                # Use NRCan-first bp split for unmatched CA facilities;
                # NREL-only for matched (consistent with Stage 3b and Stage 6).
                # Returns (boiler_useful_pj, process_useful_pj) for one fuel/level,
                # so MAC capex can be allocated the same way LCOH/breakeven are:
                # boiler-share heat (all tiers) -> NG boiler vs electrode boiler
                # cost curves; process-share heat in Medium/High -> MED_HIGH_ELEC
                # proxy (electrode boiler capex x tier multiplier); process-share
                # heat in Low -> resistance-oven economics (LOW_PROCESS_OVEN_PARAMS/
                # LOW_PROCESS_ELEC_EFF), never MED_HIGH_ELEC and never the
                # electrode-boiler curve (see bucket assembly below).
                def _mac_bp_split(fuel, level):
                    pj = float(row.get(f"{fuel}_{level}", 0) or 0) * LEVEL_SCALE[level]
                    if pj <= 0:
                        return 0.0, 0.0
                    if is_matched_mac:
                        bp = resolve_bp_shares(naics_str_mac, level)
                    else:
                        bp = resolve_bp_shares_for_tier(naics_ca_mac, naics_str_mac, fuel, level)
                    boiler_useful  = pj * bp["Boiler_Share"]  * BOILER_EFFICIENCY.get(fuel, 0.70) * STEAM_DIST_EFF
                    process_useful = pj * bp["Process_Share"] * PROCESS_HEAT_EFFICIENCY
                    return boiler_useful, process_useful

                # Useful heat by level (boiler + process combined), so each level's
                # heat can be divided by its own electrical efficiency (electrode
                # boiler for Low, MED_HIGH_ELEC for Medium/High) before being summed into
                # the stage's total elec_pj. Also track PER-FUEL boiler/process
                # useful heat, BOTH summed-across-levels (fuel_boiler_useful/
                # fuel_process_useful, used only for the diagnostic blended-
                # price output fields below) AND per-level (fuel_boiler_useful_
                # by_level/fuel_process_useful_by_level) so the baseline ("keep
                # burning fossil") fuel COST can be priced at each level's own
                # vintage year using the facility's ACTUAL fuel mix, instead of
                # assuming 100% Natural Gas or a single stage-wide price year.
                level_boiler_pj  = {}
                level_process_pj = {}
                fuel_boiler_useful  = {fuel: 0.0 for fuel in TEMP_FUELS}
                fuel_process_useful = {fuel: 0.0 for fuel in TEMP_FUELS}
                fuel_boiler_useful_by_level  = {level: {fuel: 0.0 for fuel in TEMP_FUELS} for level in levels}
                fuel_process_useful_by_level = {level: {fuel: 0.0 for fuel in TEMP_FUELS} for level in levels}
                for level in levels:
                    b_tot = p_tot = 0.0
                    for fuel in TEMP_FUELS:
                        b, p = _mac_bp_split(fuel, level)
                        b_tot += b; p_tot += p
                        fuel_boiler_useful[fuel]  += b
                        fuel_process_useful[fuel] += p
                        fuel_boiler_useful_by_level[level][fuel]  = b
                        fuel_process_useful_by_level[level][fuel] = p
                    level_boiler_pj[level]  = b_tot
                    level_process_pj[level] = p_tot
                level_heat_pj = {level: level_boiler_pj[level] + level_process_pj[level] for level in levels}
                useful_heat_pj = sum(level_heat_pj.values())
                if useful_heat_pj <= 0:
                    continue
                capacity_kw = useful_heat_pj * PJ_TO_KW
                if capacity_kw <= 0:
                    continue

                # ── Technology allocation ────────────────────────────────
                # Consistent with the LCOH/breakeven boiler-vs-process split
                # and with the electrode-boiler/HTHP replacement range this
                # model treats as capped at 200C (see UCSB Clean Heat Climate
                # Opportunity report). MED_HIGH_ELEC is this model's own proxy
                # for direct-fired process heat above 200C; it does not
                # appear in either source study.
                #   "Boiler" bucket = boiler-share heat, split and costed by
                #     its OWN tier -> NG boiler (baseline) vs. electrode
                #     boiler (electrified) CAPEX/O&M cost curves, at each
                #     tier's own capacity. Medium- and High-tier boiler-share
                #     capex (both baseline and electrified) is scaled up by
                #     MED_TEMP_CAPEX_MULTIPLIER (1.5x) / HIGH_TEMP_CAPEX_
                #     MULTIPLIER (2x) -- the same factors already used for
                #     Medium/High-tier PROCESS heat below -- since higher-
                #     temperature/pressure boiler equipment is assumed
                #     pricier than low-temp, matching the same assumption
                #     already applied on the process-heat side. O&M is not
                #     scaled by this multiplier, consistent with how it's
                #     already handled for the process-heat buckets below.
                #   Low-tier PROCESS-share heat (direct-fired dryers/ovens
                #     <200C) is sized/costed separately, at its own capacity:
                #     baseline stays on the NG boiler cost curve (no
                #     dedicated NG-dryer/oven curve is used here); electrified
                #     side uses LOW_PROCESS_OVEN_PARAMS (Table A9 electric
                #     resistance oven — see its definition,
                #     03a_us_proxy_model_functions_stage2.py), not the
                #     electrode-boiler curve. Efficiency, likewise, is
                #     LOW_PROCESS_ELEC_EFF, not ELECTRODE_EFF (see below).
                #   "MED_HIGH_ELEC" bucket = the PROCESS-share of Medium
                #     (200-700C) and High (>700C) tier heat ONLY (non-boiler
                #     direct-fired process heat at >=200C). BOTH baseline and
                #     electrified capex are scaled by the same tier
                #     multipliers: baseline is proxied by the NG boiler cost
                #     curve x MED_TEMP_CAPEX_MULTIPLIER/HIGH_TEMP_CAPEX_
                #     MULTIPLIER (no dedicated NG-furnace/kiln cost curve is
                #     available for this bucket, but higher-temp fossil
                #     equipment is assumed pricier too, same as the
                #     electrified side); electrified capex = the ELECTRODE
                #     BOILER capex at the same capacity (not the NG boiler
                #     capex), multiplied by the same tier-specific factor.
                low_process_pj    = level_process_pj.get("Low", 0.0)
                med_process_pj    = level_process_pj.get("Medium", 0.0)
                high_process_pj   = level_process_pj.get("High", 0.0)
                boiler_low_pj     = level_boiler_pj.get("Low",    0.0)
                boiler_med_pj     = level_boiler_pj.get("Medium", 0.0)
                boiler_high_pj    = level_boiler_pj.get("High",   0.0)
                boiler_low_cap_kw   = boiler_low_pj     * PJ_TO_KW
                boiler_med_cap_kw   = boiler_med_pj     * PJ_TO_KW
                boiler_high_cap_kw  = boiler_high_pj    * PJ_TO_KW
                low_process_cap_kw  = low_process_pj    * PJ_TO_KW
                med_cap_kw          = med_process_pj    * PJ_TO_KW
                high_cap_kw         = high_process_pj   * PJ_TO_KW

                # Capital costs here are GROSS (pre-tax) figures straight from
                # _scale_cost() -- unlike calculate_ng_boiler_lcoh_cad() /
                # calculate_electrode_boiler_lcoh_cad() (03b), MAC's delta_cost
                # does NOT net capital against a MACRS depreciation tax shield.
                # This is intentional: LCOH and MAC in this pipeline serve
                # different reference purposes (LCOH: a facility's realized
                # cost of heat including its tax position; MAC: a
                # tax-position-agnostic marginal-cost-of-abatement ranking)
                # and are not required to share a tax treatment.
                # Boiler-share heat, costed per tier with the Medium/High
                # multiplier applied to capex only (not O&M).
                ng_cap_boiler_low,  ng_om_boiler_low  = _scale_cost(NG_BOILER_PARAMS, boiler_low_cap_kw)
                ng_cap_boiler_med,  ng_om_boiler_med  = _scale_cost(NG_BOILER_PARAMS, boiler_med_cap_kw)
                ng_cap_boiler_high, ng_om_boiler_high = _scale_cost(NG_BOILER_PARAMS, boiler_high_cap_kw)
                eb_cap_boiler_low,  eb_om_boiler_low  = _scale_cost(ELECTRODE_BOILER_PARAMS, boiler_low_cap_kw)
                eb_cap_boiler_med,  eb_om_boiler_med  = _scale_cost(ELECTRODE_BOILER_PARAMS, boiler_med_cap_kw)
                eb_cap_boiler_high, eb_om_boiler_high = _scale_cost(ELECTRODE_BOILER_PARAMS, boiler_high_cap_kw)
                ng_cap_boiler = (ng_cap_boiler_low
                                 + MED_TEMP_CAPEX_MULTIPLIER  * ng_cap_boiler_med
                                 + HIGH_TEMP_CAPEX_MULTIPLIER * ng_cap_boiler_high)
                ng_om_boiler  = ng_om_boiler_low + ng_om_boiler_med + ng_om_boiler_high
                eb_cap_boiler = (eb_cap_boiler_low
                                 + ELEC_CAPEX_SCALE * MED_TEMP_CAPEX_MULTIPLIER  * eb_cap_boiler_med
                                 + ELEC_CAPEX_SCALE * HIGH_TEMP_CAPEX_MULTIPLIER * eb_cap_boiler_high)
                eb_om_boiler  = eb_om_boiler_low + eb_om_boiler_med + eb_om_boiler_high

                # Low-tier PROCESS-share heat is sized/costed separately from
                # true boiler-share heat: baseline stays on NG_BOILER_PARAMS
                # (no dedicated NG-dryer/oven cost curve is used here), sized
                # at its own disaggregated capacity rather than bundled into
                # the (much larger) true-boiler capacity; electrified side
                # uses LOW_PROCESS_OVEN_PARAMS (Table A9 electric resistance
                # oven), not the electrode-boiler curve.
                ng_cap_low_process, ng_om_low_process = _scale_cost(NG_BOILER_PARAMS, low_process_cap_kw)
                ov_cap_low_process, ov_om_low_process = _scale_cost(LOW_PROCESS_OVEN_PARAMS, low_process_cap_kw)

                ng_cap_med_base,  ng_om_med_base  = _scale_cost(NG_BOILER_PARAMS, med_cap_kw)
                ng_cap_high_base, ng_om_high_base = _scale_cost(NG_BOILER_PARAMS, high_cap_kw)
                eb_proxy_cap_med,  eb_proxy_om_med  = _scale_cost(ELECTRODE_BOILER_PARAMS, med_cap_kw)
                eb_proxy_cap_high, eb_proxy_om_high = _scale_cost(ELECTRODE_BOILER_PARAMS, high_cap_kw)
                ng_medhigh_cap = (MED_TEMP_CAPEX_MULTIPLIER  * ng_cap_med_base
                                 + HIGH_TEMP_CAPEX_MULTIPLIER * ng_cap_high_base)
                ng_medhigh_om  = ng_om_med_base + ng_om_high_base
                medhigh_cap = (ELEC_CAPEX_SCALE * MED_TEMP_CAPEX_MULTIPLIER  * eb_proxy_cap_med
                              + ELEC_CAPEX_SCALE * HIGH_TEMP_CAPEX_MULTIPLIER * eb_proxy_cap_high)
                medhigh_om  = eb_proxy_om_med + eb_proxy_om_high

                ng_cap = ng_cap_boiler + ng_cap_low_process + ng_medhigh_cap
                ng_om  = ng_om_boiler + ng_om_low_process + ng_medhigh_om
                # ELEC_CAPEX_SCALE (default 1.0, no-op for every baseline run)
                # applies ONLY to Medium/High-tier electrified capex -- both
                # the boiler-class Med/High share (above, inside eb_cap_boiler)
                # and the process-share Med/High proxy bucket (medhigh_cap,
                # here) -- stacked multiplicatively on top of the existing
                # MED_TEMP_CAPEX_MULTIPLIER/HIGH_TEMP_CAPEX_MULTIPLIER tier-
                # maturity premiums. Low-tier electrified capex (eb_cap_boiler_low,
                # ov_cap_low_process below) is intentionally left untouched,
                # since Low-tier electrification tech (e-boilers, resistance
                # ovens) is considered established. Used by
                # 11_scenario_sensitivity_analysis.py to represent
                # Optimistic/Pessimistic electrification-equipment cost
                # conditions for Medium/High-tier tech specifically. O&M
                # (eb_om) is intentionally left unscaled, consistent with how
                # the tier multipliers already treat O&M.
                eb_cap = eb_cap_boiler + ov_cap_low_process + medhigh_cap
                eb_om  = eb_om_boiler + ov_om_low_process + medhigh_om

                # ── Price-escalated fuel and electricity costs ──────────
                # VINTAGE-YEAR opex/emissions: each tier's fuel and
                # electricity costs, and the grid EF used to cost its
                # electrified emissions, are priced at THAT TIER'S OWN
                # conversion year (LEVEL_YEAR), not a single year for the
                # whole stage. A Stage-3 facility's Low-tier heat is still
                # priced/grid-EF'd at 2030 even though the same facility's
                # newly-added High-tier heat is priced/grid-EF'd at 2050.
                #
                # ng_price_escalated/elec_price_escalated below are
                # REFERENCE/diagnostic figures only (output as
                # ng_price_CAD_MMBtu/elec_price_CAD_MMBtu/ratio below),
                # evaluated at the stage's terminal year (its latest active
                # tier's vintage year) as a single "where things end up by
                # the time this stage is fully realized" snapshot;
                # ng_opex_yr/eb_opex_yr (which actually drive delta_cost_CAD/
                # MAC) are built from the per-level vintage prices computed
                # in the loops just below instead.
                ng_price_escalated   = get_ca_fuel_price(prov_upper, "Natural_Gas",  price_key, stage_terminal_yr)
                elec_price_escalated = get_ca_fuel_price(prov_upper, "Electricity",  price_key, stage_terminal_yr)

                # Baseline ("keep burning fossil") fuel cost — the facility's
                # REAL per-fuel mix, not a 100%-Natural-Gas assumption. Each
                # TEMP_FUELS fuel's own boiler-share/process-share useful-heat
                # contribution is converted back to fuel INPUT using that
                # SAME fuel's own efficiency -- BOILER_EFFICIENCY[fuel] +
                # STEAM_DIST_EFF for the boiler-share portion (true boiler heat
                # feeds a steam network, so it's subject to distribution loss);
                # PROCESS_HEAT_EFFICIENCY (not fuel-specific -- no per-fuel
                # process-heat efficiency data exists in this pipeline, so
                # every fuel's process-share heat uses the same figure) with no
                # distribution loss, since direct-fired units don't feed a
                # steam network -- then priced at that fuel's own CAD/MMBtu
                # trajectory (get_ca_fuel_price), AT THAT LEVEL'S OWN VINTAGE
                # YEAR (fuel_boiler_useful_by_level/fuel_process_useful_by_level,
                # tracked per level above), not one shared year across levels.
                # CAPEX above (ng_cap) uses the NG boiler cost curve for
                # every facility regardless of actual fuel mix — no
                # dedicated boiler capex curve exists in this pipeline for
                # the other 8 TEMP_FUELS buckets (see README "Known
                # limitations").
                ng_fuel_cost = 0.0
                ng_fuel_pj   = 0.0
                for level in levels:
                    lvl_yr = LEVEL_YEAR[level]
                    for _fuel in TEMP_FUELS:
                        _b_useful = fuel_boiler_useful_by_level[level].get(_fuel, 0.0)
                        _p_useful = fuel_process_useful_by_level[level].get(_fuel, 0.0)
                        if _b_useful <= 0 and _p_useful <= 0:
                            continue
                        _eff = BOILER_EFFICIENCY.get(_fuel, 0.70)
                        _fuel_input_pj = ((_b_useful / (_eff * STEAM_DIST_EFF) if _b_useful > 0 else 0.0)
                                           + (_p_useful / PROCESS_HEAT_EFFICIENCY if _p_useful > 0 else 0.0))
                        _fuel_price = get_ca_fuel_price(prov_upper, _fuel, price_key, lvl_yr)
                        ng_fuel_cost += _fuel_input_pj * PJ_TO_MMBTU * _fuel_price
                        ng_fuel_pj   += _fuel_input_pj
                ng_opex_yr   = ng_fuel_cost + ng_om
                baseline_fuel_price_CAD_MMBtu = (
                    ng_fuel_cost / (ng_fuel_pj * PJ_TO_MMBTU) if ng_fuel_pj > 0 else np.nan)

                # Electricity demand: TRUE boiler heat (Low/Medium/High boiler-
                # share) uses ELECTRODE_EFF with the steam-distribution loss
                # (electrode boiler feeds the same steam network, so it's subject
                # to the same downstream loss as the NG boiler it replaces).
                # Low-tier process heat uses LOW_PROCESS_ELEC_EFF instead — a
                # separate, lower efficiency figure for direct-fired process
                # heaters (ovens/dryers), not the electrode-boiler figure —
                # also WITHOUT the distribution loss, since direct-fired
                # process heat never passed through a steam network to begin
                # with. Medium/High process heat (the MED_HIGH_ELEC bucket)
                # uses MED_HIGH_ELEC_EFF, also with no distribution loss.
                # Each tier's electricity is broken out separately (not
                # combined into one elec_pj) so it can be priced, and its
                # emissions grid-EF'd, at THAT TIER'S OWN vintage year below.
                elec_pj_by_level = {
                    "Low":    ((boiler_low_pj  / (ELECTRODE_EFF * STEAM_DIST_EFF) if boiler_low_pj  > 0 else 0.0)
                               + (low_process_pj / LOW_PROCESS_ELEC_EFF if low_process_pj > 0 else 0.0)),
                    "Medium": ((boiler_med_pj  / (ELECTRODE_EFF * STEAM_DIST_EFF) if boiler_med_pj  > 0 else 0.0)
                               + (med_process_pj / MED_HIGH_ELEC_EFF if med_process_pj > 0 else 0.0)),
                    "High":   ((boiler_high_pj / (ELECTRODE_EFF * STEAM_DIST_EFF) if boiler_high_pj > 0 else 0.0)
                               + (high_process_pj / MED_HIGH_ELEC_EFF if high_process_pj > 0 else 0.0)),
                }
                elec_pj = sum(elec_pj_by_level.get(level, 0.0) for level in levels)

                elec_cost = 0.0
                adv_em_yr = 0.0
                _ef_grid_weighted_num = 0.0  # for the diagnostic blended ef_grid output field
                for level in levels:
                    lvl_elec_pj = elec_pj_by_level.get(level, 0.0)
                    if lvl_elec_pj <= 0:
                        continue
                    lvl_yr = LEVEL_YEAR[level]
                    lvl_elec_price = get_ca_fuel_price(prov_upper, "Electricity", price_key, lvl_yr)
                    elec_cost += lvl_elec_pj * PJ_TO_MMBTU * lvl_elec_price
                    lvl_ef_grid = get_grid_ef(ef_df, lvl_yr,
                                              province_full=PROV_FULL_BY_GHGRP.get(prov_upper, prov_upper))
                    lvl_elec_kwh = lvl_elec_pj * 1e15 / 3.6e6
                    adv_em_yr += lvl_elec_kwh * lvl_ef_grid * 1e-3
                    _ef_grid_weighted_num += lvl_ef_grid * lvl_elec_pj
                # Diagnostic-only blend of the per-level grid EFs actually
                # used above, weighted by each level's electricity PJ (NOT
                # what drives adv_em_yr/delta_em/MAC — that's computed per
                # level in the loop above and summed).
                ef_grid = (_ef_grid_weighted_num / elec_pj) if elec_pj > 0 else np.nan
                eb_opex_yr   = elec_cost + eb_om

                delta_cost   = ((eb_cap + eb_opex_yr * pv_factor)
                                - (ng_cap + ng_opex_yr * pv_factor))

                # Baseline ("keep burning fossil") emissions, likewise summed
                # per level at THAT level's own vintage-year GDP-scaled heat
                # demand (LEVEL_SCALE[level]) — a Stage-3 facility's Low-tier
                # baseline emissions reflect 2030-vintage heat demand, not
                # heat demand grown all the way out to 2050.
                baseline_em_yr = sum(
                    float(row.get(f"{fuel}_{level}", 0) or 0) * LEVEL_SCALE[level]
                    * _get_fuel_ef(fuel, province)
                    for level in levels for fuel in TEMP_FUELS)

                delta_em  = (baseline_em_yr - adv_em_yr) * LIFETIME
                mac        = np.nan if delta_em == 0 else delta_cost / delta_em

                # Vintage-year breakdown string for transparency, e.g.
                # Stage 3 -> "Low@2030, Medium@2040, High@2050".
                vintage_years = ", ".join(f"{level}@{LEVEL_YEAR[level]}" for level in levels)

                rows.append({
                    "scenario": sc_key, "stage": sn, "stage_year": stage_terminal_yr,
                    "vintage_years": vintage_years,
                    "facility_id": str(row.get("facility_id", idx)),
                    "province": province, "sector": str(row.get("sector", "")),
                    "capacity_kw":            round(capacity_kw, 2),
                    "useful_heat_pj":         round(useful_heat_pj, 6),
                    # Reference-only: what Natural Gas/Electricity alone would
                    # cost this facility AT THE STAGE'S TERMINAL YEAR. Does
                    # NOT drive delta_cost_CAD/MAC — see the per-level vintage
                    # pricing loops above, which are what actually feed those.
                    "ng_price_CAD_MMBtu":     round(ng_price_escalated, 4),
                    "elec_price_CAD_MMBtu":   round(elec_price_escalated, 4),
                    # Guarded like every other division in this function (see
                    # baseline_fuel_price_CAD_MMBtu/ef_grid above) -- these two
                    # were the only ungated divisions in compute_facility_mac,
                    # dividing by FUEL_PRICE's CA_YEAR base price. That base
                    # price is real CER data and is never actually 0 today,
                    # but nothing enforces that upstream, and a NaN here should
                    # never raise ZeroDivisionError for a diagnostic-only field.
                    "ng_price_ratio":         (round(ng_price_escalated / FUEL_PRICE[prov_upper]["Natural_Gas"], 4)
                                                if FUEL_PRICE[prov_upper]["Natural_Gas"] else np.nan),
                    "elec_price_ratio":       (round(elec_price_escalated / FUEL_PRICE[prov_upper]["Electricity"], 4)
                                                if FUEL_PRICE[prov_upper]["Electricity"] else np.nan),
                    # The blended baseline fossil price actually used for
                    # delta_cost_CAD/MAC: this facility's real per-fuel mix,
                    # each fuel at its own price AND its own tier's vintage
                    # year (NaN if the facility has no positive baseline fuel
                    # input in this stage/scenario).
                    "baseline_fuel_price_CAD_MMBtu": (
                        round(baseline_fuel_price_CAD_MMBtu, 4)
                        if not np.isnan(baseline_fuel_price_CAD_MMBtu) else np.nan),
                    "delta_cost_CAD":         round(delta_cost, 2),
                    "baseline_em_t_yr":       round(baseline_em_yr, 4),
                    "adv_em_t_yr":            round(adv_em_yr, 4),
                    "delta_em_t_CO2e":        round(delta_em, 4),
                    "MAC_CAD_per_tCO2e":      round(mac, 4) if not np.isnan(mac) else np.nan,
                    # Diagnostic blend across vintage years (see the
                    # per-level ef_grid loop above) — a PJ-weighted average
                    # across whichever tiers are active in this stage, not a
                    # single-year lookup.
                    "ef_grid_kg_per_kWh":     round(ef_grid, 6) if not np.isnan(ef_grid) else np.nan,
                })
    return pd.DataFrame(rows)

mac_df = compute_facility_mac(sizing_df, ef_cur, ef_nz, gdp_cur, gdp_nz)
print(f"  MAC rows: {len(mac_df)}")
if not mac_df.empty:
    valid = mac_df["MAC_CAD_per_tCO2e"].dropna()
    if len(valid):
        print(f"  MAC range: {valid.min():.1f} to {valid.max():.1f} CAD/t CO2e")

# ── Avg MAC at subsector / province level ──────────────────────────
# "Total lifetime costs across all facilities in a sector or state, divided by
#  total lifetime emissions reductions", with facilities below the
#  disclosure threshold suppressed: "at least two facilities per sector or per
#  state were required to show results."
MIN_FACILITIES_FOR_DISCLOSURE = 2

def aggregate_mac(mac_df, group_cols, mac_col="MAC_CAD_per_tCO2e",
                  cost_col="delta_cost_CAD", em_col="delta_em_t_CO2e"):
    # Include all facilities (positive and negative MAC/delta_em) in the
    # aggregate sums. Only rows where delta_em == 0 (undefined MAC) are
    # excluded, since dividing by zero is meaningless. Negative delta_em
    # (grid dirtier than fuel) and negative delta_cost (net cost saving)
    # are both valid and intentionally included per Eq. A27.
    valid = mac_df[mac_df[em_col] != 0].copy()
    agg = (valid.groupby(group_cols, as_index=False)
                .agg(n_facilities=("facility_id", "nunique"),
                     delta_cost_total=(cost_col, "sum"),
                     delta_em_total=(em_col, "sum")))
    agg[mac_col] = np.where(agg["delta_em_total"] != 0,
                            agg["delta_cost_total"] / agg["delta_em_total"], np.nan)
    suppressed   = agg["n_facilities"] < MIN_FACILITIES_FOR_DISCLOSURE
    n_suppressed = suppressed.sum()
    if n_suppressed:
        print(f"    Suppressing {n_suppressed} group(s) with < {MIN_FACILITIES_FOR_DISCLOSURE} "
              f"facilities ({group_cols})")
    agg.loc[suppressed, [mac_col, "delta_cost_total", "delta_em_total"]] = np.nan
    return agg

def flag_large_negative_macs(mac_df, mac_col, label, threshold=-100,
                              cost_col=None, em_col="delta_em_t_CO2e",
                              region_col=None):
    """A large-magnitude negative MAC is ambiguous on its own: it can mean
    either (a) a genuine win-win -- cost goes down AND emissions go down
    (real abatement), a legitimately good result -- or (b) a PERVERSE
    result -- cost goes up AND emissions go up (electrification makes
    things worse on both axes, usually because the local grid isn't clean
    enough yet to beat on-site fossil combustion once electrode/
    distribution losses are included). Both land on the same negative MAC
    sign, so a bare row count/range is not self-explanatory. This splits
    the flagged rows into those two quadrants so the console output makes
    the same distinction the MAC figures already make visually (see the
    hatching in FigM1/M2/M5/M6 and the hatch/marker logic in
    plot_mac_boxplots for FigM3/M4)."""
    big_neg = mac_df[mac_df[mac_col] < threshold]
    if big_neg.empty:
        return
    # cost_col/region_col are inferred from mac_col when not given explicitly,
    # so this one function works for both mac_df (MAC_CAD_per_tCO2e,
    # delta_cost_CAD, "province") and us_mac_df (MAC_USD_per_tCO2e,
    # delta_cost_USD, "state") without the caller having to know the schema.
    if cost_col is None:
        cost_col = "delta_cost_CAD" if "CAD" in mac_col else "delta_cost_USD"
    if region_col is None:
        region_col = "province" if "province" in mac_df.columns else "state"
    win_win  = big_neg[(big_neg[cost_col] < 0)  & (big_neg[em_col] > 0)]
    perverse = big_neg[(big_neg[cost_col] >= 0) & (big_neg[em_col] <= 0)]
    other    = big_neg[~big_neg.index.isin(win_win.index) & ~big_neg.index.isin(perverse.index)]
    print(f"  ⚠ {label}: {len(big_neg)} facility-stage rows with {mac_col} < {threshold}")
    print(f"    Range: {big_neg[mac_col].min():.1f} to {big_neg[mac_col].max():.1f}")
    print(f"    Win-win (cost down AND real abatement -- legitimately good): {len(win_win)}")
    print(f"    Perverse (cost up AND emissions worse -- grid not clean enough yet): {len(perverse)}")
    if len(other):
        print(f"    Other/ambiguous sign combination: {len(other)}")
    if len(perverse) and region_col in perverse.columns:
        top_region = perverse.groupby(region_col).size().sort_values(ascending=False)
        print(f"    Perverse rows by {region_col}: {dict(top_region.head(5))}")

def _quadrant_breakdown(mac_df, group_cols):
    """Facility-count/share breakdown of the four (delta_cost, delta_em) sign
    combinations within each group. Only the 'cost up, em up (abated)'
    quadrant is a normal, comparable abatement-cost figure; the other three
    mix into a MAC ratio whose sign does not mean what it normally means
    (see FigM2/M3/M4 hatching, and FigM5/M6's existing hatch convention)."""
    df = mac_df.dropna(subset=["delta_cost_CAD", "delta_em_t_CO2e"]).copy()
    df["quadrant"] = np.select(
        [(df["delta_cost_CAD"] >= 0) & (df["delta_em_t_CO2e"] > 0),
         (df["delta_cost_CAD"] <  0) & (df["delta_em_t_CO2e"] > 0),
         (df["delta_cost_CAD"] >= 0) & (df["delta_em_t_CO2e"] <= 0),
         (df["delta_cost_CAD"] <  0) & (df["delta_em_t_CO2e"] <= 0)],
        ["cost_up_real_abatement", "cost_down_real_abatement",
         "cost_up_emissions_worse", "cost_down_emissions_worse"],
        default="undefined")
    counts = (df.groupby(list(group_cols) + ["quadrant"])
                .size().rename("n_facilities").reset_index())
    pivot = counts.pivot_table(index=list(group_cols), columns="quadrant",
                                values="n_facilities", fill_value=0).reset_index()
    for col in ["cost_up_real_abatement", "cost_down_real_abatement",
                "cost_up_emissions_worse", "cost_down_emissions_worse"]:
        if col not in pivot.columns:
            pivot[col] = 0
    pivot["n_total"] = pivot[["cost_up_real_abatement", "cost_down_real_abatement",
                              "cost_up_emissions_worse", "cost_down_emissions_worse"]].sum(axis=1)
    pivot["pct_emissions_worse"] = (
        (pivot["cost_up_emissions_worse"] + pivot["cost_down_emissions_worse"])
        / pivot["n_total"].replace(0, np.nan))
    return pivot

quadrant_by_province = _quadrant_breakdown(mac_df, ["scenario", "stage", "province"])
quadrant_by_sector    = _quadrant_breakdown(mac_df, ["scenario", "stage", "sector"])

# ── Raw (unfiltered) aggregates ──────────────────────────────────────────────
# Straight Σdelta_cost/Σdelta_em across every facility, no outlier handling.
# Kept for transparency/audit (written to the *_Raw sheets below) but this is
# NOT what any MAC figure plots — see the IQR-filtered aggregates immediately
# after, which are what FigM1-M6 actually draw and also what the primary
# Sector_MAC / Province_MAC sheets are built from, so the spreadsheet numbers
# match what's on the charts.
sector_summary_raw   = aggregate_mac(mac_df, ["scenario", "stage", "sector"])
province_summary_raw = aggregate_mac(mac_df, ["scenario", "stage", "province"])

# ── MAC constants and shared helpers ─────────────────────────────────────────
plt.rcParams.update({
    "font.size": 11, "axes.titlesize": 12, "axes.labelsize": 11,
    "xtick.labelsize": 10, "ytick.labelsize": 10, "legend.fontsize": 12,})
SUBSECTOR_ORDER_MAC = ["Pulp & Paper","Smelting & Refining","Other Manufacturing",
                        "Chemicals","Iron & Steel","Cement"]
PROVINCE_ORDER_MAC  = ["AB", "BC", "MB", "ON", "QC", "SK"]
LABEL_WRAP_MAC = {"Smelting & Refining": "Smelting &\nRefining",
                  "Other Manufacturing": "Other Manufacturing"}
CURRENT_STAGE_COLORS = {1: "#9ecae1", 2: "#4C72B0", 3: "#084594"}
NZ_STAGE_COLORS      = {1: "#fdd0a2", 2: "#f16913", 3: "#a63603"}
SECTOR_COLORS_MAC = {
    "pulp and paper":       "#4C72B0",
    "smelting and refining":"#55A868",
    "other manufacturing":  "#C44E52",
    "chemicals":            "#8172B2",
    "iron and steel":       "#CCB974",
    "cement":               "#64B5CD",
}

MAC_IQR_FENCE_MULTIPLIER = 3.0
# Tukey's fence multiplier for _iqr_filter_mac() below. 1.5x ("mild
# outlier") is the more common textbook default, but this pipeline uses
# 3.0x ("extreme outlier", the other standard Tukey convention) because the
# filter is applied WITHIN each (scenario, stage, province) or (scenario,
# stage, sector) group (see the comment above the two _iqr_filter_mac calls
# below), and a province/sector with a genuinely TIGHT underlying MAC
# distribution -- e.g. a clean-grid province where nearly every facility's
# electrification MAC clusters together -- produces a narrow 1.5x fence
# that then flags some of that group's LARGEST facilities as "outliers"
# purely for sitting slightly outside their own peers' tight cluster, not
# because their $/tonne value is actually extreme in any absolute sense.
# Since this filter runs on an INTENSIVE ratio (CAD/tonne) before the
# aggregate bar/curve charts sum an EXTENSIVE quantity (total tonnes) from
# it, losing a handful of large facilities that way can remove a
# disproportionate share of a group's total abatement potential. 3.0x
# keeps the filter's original purpose (catching genuine data errors /
# implausible facility-level MAC values) while being far less likely to
# trip on a large, otherwise-unremarkable facility just because its own
# province's/sector's peers happen to cluster unusually tightly.
def _iqr_filter_mac(df, mac_col="MAC_CAD_per_tCO2e", group_cols=("scenario","stage"),
                     k=MAC_IQR_FENCE_MULTIPLIER, min_group_n=4):
    """Remove facility rows whose MAC falls outside k×IQR within each
    group_cols group (Tukey's fence; k=1.5 is the conventional "mild
    outlier" threshold, k=3.0 the conventional "extreme outlier" threshold
    -- see MAC_IQR_FENCE_MULTIPLIER above for why this pipeline uses 3.0).
    Only affects plotting and re-aggregation — the full unfiltered
    Facility_MAC sheet in mac_results.xlsx is unchanged.
    Groups with fewer than min_group_n (default 4) valid MAC values are
    passed through WITHOUT filtering -- a 3-facility group's own quartiles
    are too noisy to fence reliably, so those rows are kept as-is rather
    than risk discarding a legitimate facility from a group too small to
    tell outlier from real spread. Returns the filtered DataFrame, a count
    of removed rows, and a count of groups that hit this pass-through path
    (call site should surface that count -- see the two call sites below --
    since a group silently going unfiltered is otherwise invisible in the
    output)."""
    out, n_removed, n_small_groups = [], 0, 0
    for keys, grp in df.groupby(list(group_cols)):
        m = grp[mac_col].dropna()
        if len(m) < min_group_n:
            n_small_groups += 1
            out.append(grp); continue
        q1, q3 = m.quantile(0.25), m.quantile(0.75)
        iqr = q3 - q1
        lo, hi = q1 - k * iqr, q3 + k * iqr
        mask = grp[mac_col].isna() | ((grp[mac_col] >= lo) & (grp[mac_col] <= hi))
        n_removed += (~mask).sum()
        out.append(grp[mask])
    filtered = pd.concat(out, ignore_index=True)
    return filtered, n_removed, n_small_groups

# IQR-filtered facility data is used for ALL MAC figures (bar charts
# FigM1/M2, boxplots FigM3/M4, and MAC curves FigM5/M6) so every figure is
# built from the same filtered facility set — consistent across the whole
# MAC section rather than mixing filtered and unfiltered data between
# figure types.
#
# IMPORTANT: the IQR fences are computed WITHIN the same grouping that each
# figure actually plots by. Filtering on (scenario, stage) alone and then
# slicing that pooled-filtered data into per-sector or per-province boxes
# causes a mismatch: a facility can be a legitimate outlier for its own
# sector/province (skewing that group's mean past its own box) while not
# being extreme enough to trip the fences of the pooled, Canada-wide
# distribution. Using matching group_cols for the filter and the plot avoids
# that mismatch — each box's mean falls inside or much closer to its own
# IQR box.
mac_df_filtered_sector, _n_mac_outliers_sector, _n_small_groups_sector = _iqr_filter_mac(
    mac_df, group_cols=("scenario", "stage", "sector"))
mac_df_filtered_province, _n_mac_outliers_province, _n_small_groups_province = _iqr_filter_mac(
    mac_df, group_cols=("scenario", "stage", "province"))
print(f"  MAC IQR filter (sector-matched):   removed {_n_mac_outliers_sector} "
      f"facility-stage rows ({100*_n_mac_outliers_sector/max(len(mac_df),1):.1f}%) before plotting.")
print(f"  MAC IQR filter (province-matched): removed {_n_mac_outliers_province} "
      f"facility-stage rows ({100*_n_mac_outliers_province/max(len(mac_df),1):.1f}%) before plotting.")
if _n_small_groups_sector or _n_small_groups_province:
    print(f"  MAC IQR filter: {_n_small_groups_sector} sector-matched and "
          f"{_n_small_groups_province} province-matched group(s) had fewer than 4 "
          f"facilities and were passed through UNFILTERED (see _iqr_filter_mac's "
          f"min_group_n).")
sector_summary_filt   = aggregate_mac(mac_df_filtered_sector,   ["scenario","stage","sector"])
province_summary_filt = aggregate_mac(mac_df_filtered_province, ["scenario","stage","province"])

# ── mac_results.xlsx ─────────────────────────────────────────────────────────
# Sector_MAC / Province_MAC hold the SAME IQR-filtered aggregates that
# FigM1/M2 (bars), FigM3/M4 (boxplots), and FigM5/M6 (MAC curves) are drawn
# from (sector_summary_filt / province_summary_filt, built off
# mac_df_filtered_sector / _province above) — so a value read off a chart
# matches the value in this sheet for the same (scenario, stage, sector/
# province). The pre-filter Σdelta_cost/Σdelta_em aggregates are kept
# alongside as *_Raw sheets for anyone auditing what the outlier fence
# removed; Facility_MAC itself is always the complete, unfiltered
# facility-level table regardless.
_n_removed_by_group = pd.DataFrame([
    {"grouping": "sector",   "facility_rows_removed": _n_mac_outliers_sector,
     "facility_rows_total": len(mac_df),
     "pct_removed": round(100 * _n_mac_outliers_sector / max(len(mac_df), 1), 2)},
    {"grouping": "province", "facility_rows_removed": _n_mac_outliers_province,
     "facility_rows_total": len(mac_df),
     "pct_removed": round(100 * _n_mac_outliers_province / max(len(mac_df), 1), 2)},
])
with pd.ExcelWriter(OUTPUT_DIR / "mac_results.xlsx", engine="openpyxl") as xw:
    mac_df.to_excel(xw, sheet_name="Facility_MAC", index=False)
    sector_summary_filt.to_excel(xw, sheet_name="Sector_MAC", index=False)
    province_summary_filt.to_excel(xw, sheet_name="Province_MAC", index=False)
    sector_summary_raw.to_excel(xw, sheet_name="Sector_MAC_Raw", index=False)
    province_summary_raw.to_excel(xw, sheet_name="Province_MAC_Raw", index=False)
    quadrant_by_province.to_excel(xw, sheet_name="Quadrant_by_Province", index=False)
    quadrant_by_sector.to_excel(xw, sheet_name="Quadrant_by_Sector", index=False)
    _n_removed_by_group.to_excel(xw, sheet_name="IQR_Filter_Summary", index=False)
print("  Saved: mac_results.xlsx")
print("    Sector_MAC / Province_MAC       = IQR-filtered, matches FigM1-M6")
print("    Sector_MAC_Raw / Province_MAC_Raw = unfiltered Σdelta_cost/Σdelta_em")
print("    Facility_MAC                    = complete unfiltered facility-level rows")
print("    Quadrant_by_Province / _Sector, IQR_Filter_Summary = diagnostic sheets")

def _facility_mac_iqr_bounds(filtered_df, group_cols, mac_col="MAC_CAD_per_tCO2e"):
    """UNweighted 25th/75th-percentile facility-level MAC within each
    group, computed from the SAME IQR-filtered facility rows already used
    to build that group's aggregate bar (mac_df_filtered_sector/_province
    above) — the spread of individual facilities' cost-per-tonne inside a
    group, not a statistical confidence interval on the aggregate
    (total-cost / total-abatement) estimate itself. Every facility counts
    equally toward the percentile (no abatement-weighting), matching
    FigM3/M4's boxplot spread, which is drawn from this exact same
    unweighted distribution. Plotted as error-bar whiskers on FigM1/M2
    alongside the aggregated bar height.
    """
    def _bounds(g):
        s = g[mac_col].dropna()
        if len(s) < 4:
            return pd.Series({"mac_p25": np.nan, "mac_p75": np.nan})
        return pd.Series({"mac_p25": s.quantile(0.25), "mac_p75": s.quantile(0.75)})
    return (filtered_df.groupby(list(group_cols))[[mac_col]]
            .apply(_bounds).reset_index())

sector_summary_filt = sector_summary_filt.merge(
    _facility_mac_iqr_bounds(mac_df_filtered_sector, ["scenario","stage","sector"]),
    on=["scenario","stage","sector"], how="left")
province_summary_filt = province_summary_filt.merge(
    _facility_mac_iqr_bounds(mac_df_filtered_province, ["scenario","stage","province"]),
    on=["scenario","stage","province"], how="left")

def _bar_offsets(stages, bar_w=0.10, cluster_gap=0.05):
    """Evenly-spaced x-offsets for a (scenario × stage) grouped bar cluster,
    with a small extra gap between the Current and Net-Zero clusters."""
    n = len(stages)
    cluster_w = n * bar_w
    start_cur = -cluster_w - cluster_gap / 2
    start_nz  = cluster_gap / 2
    offsets = {}
    for j, stage in enumerate(stages):
        offsets[("Current", stage)]         = start_cur + bar_w * (j + 0.5)
        offsets[("Global_Net_Zero", stage)] = start_nz  + bar_w * (j + 0.5)
    return offsets

STAGE_YEARS_MAC = STAGE_TERMINAL_YEAR  # shared with LCOH/load-profile/US-native/sensitivity (05_merge_reconciliation_shared_constants.py)

def _mac_legend_items(stages):
    items = []
    for stage in stages:
        items.append(mpatches.Patch(facecolor=CURRENT_STAGE_COLORS[stage], edgecolor="black",
                                     label=f"Current – Stage {stage} ({STAGE_YEARS_MAC[stage]})"))
    for stage in stages:
        items.append(mpatches.Patch(facecolor=NZ_STAGE_COLORS[stage], edgecolor="black",
                                     label=f"Net Zero – Stage {stage} ({STAGE_YEARS_MAC[stage]})"))
    return items

def plot_mac_figures_aggregated(sector_summary, province_summary, stages,
                                 fname_m1, fname_m2, title_suffix=""):
    """M1/M2: grouped bar charts of IQR-filtered aggregated MAC by subsector/province.
    stages: list of stage numbers to include (e.g. [1,2,3] for the SI version,
    [3] for the paper's Stage-3/complete-electrification version)."""
    bar_w   = 0.10 if len(stages) == 3 else 0.30
    offsets = _bar_offsets(stages, bar_w=bar_w)
    # ── M1: Subsector ──────────────────────────────────────────────────────
    fig, ax = plt.subplots(figsize=(14, 7))
    tmp = sector_summary.copy()
    tmp["Subsector"] = tmp["sector"].map(SECTOR_DISPLAY).fillna(tmp["sector"]).replace(LABEL_WRAP_MAC)
    order = [LABEL_WRAP_MAC.get(s, s) for s in SUBSECTOR_ORDER_MAC]
    x = np.arange(len(order)) * 0.8
    for scenario in ["Current","Global_Net_Zero"]:
        for stage in stages:
            sub  = tmp[(tmp["scenario"]==scenario) & (tmp["stage"]==stage)]
            sub_idx = sub.set_index("Subsector").reindex(order)
            vals = sub_idx["MAC_CAD_per_tCO2e"]
            neg_abatement = sub_idx["delta_em_total"] < 0
            color = CURRENT_STAGE_COLORS[stage] if scenario=="Current" else NZ_STAGE_COLORS[stage]
            bars = ax.bar(x+offsets[(scenario,stage)], vals.values, width=bar_w,
                   color=color, edgecolor="black", linewidth=0.8)
            # Facility-level uncertainty: 25th-75th percentile whiskers from
            # the same IQR-filtered facility rows behind this bar. Shows the
            # spread of individual facility MACs inside the group, not a
            # confidence interval on the aggregate bar height itself.
            lo_err = (vals - sub_idx["mac_p25"]).clip(lower=0).values
            hi_err = (sub_idx["mac_p75"] - vals).clip(lower=0).values
            ax.errorbar(x+offsets[(scenario,stage)], vals.values,
                        yerr=[lo_err, hi_err], fmt="none",
                        ecolor="black", elinewidth=0.9, capsize=2, alpha=0.6)
            # Hatch bars whose group-level MAC is driven by a net *increase*
            # in emissions (delta_em_total < 0) — same convention as the
            # FigM5/M6 waterfall curves. These MAC values do not represent
            # cost-per-tonne-abated; the sign is not comparable to a normal
            # abatement-cost bar.
            for bar_patch, is_neg in zip(bars, neg_abatement.values):
                if is_neg:
                    bar_patch.set_hatch("///")
    ax.set_xticks(x); ax.set_xticklabels(order, fontsize=14)
    ax.tick_params(axis="y", labelsize=14)
    ax.set_ylabel(r"MAC (CAD/t CO$_2$e)", fontsize=15)
    ax.grid(axis="y", alpha=0.3)
    ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
    legend_items_m1 = _mac_legend_items(stages) + [
        plt.Line2D([0], [0], color="black", alpha=0.6, linewidth=0.9,
                  marker="_", markersize=8,
                  label="Error bars = individual facility-level\n25th-75th pctile MAC")]
    ax.legend(handles=legend_items_m1, ncol=2, frameon=True, loc="upper left")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / fname_m1, dpi=300, bbox_inches="tight")
    plt.close(); print(f"  Saved: {fname_m1}")
    # ── M2: Province ───────────────────────────────────────────────────────
    # One or more provinces' MAC values can run far larger in magnitude than
    # the rest, which crushes everyone else down near zero on a shared
    # y-axis. Rather than hardcoding which province that is, detect it from
    # the data: any province whose peak |MAC| is more than ~2.5x the median
    # peak across provinces is split into its own "outlier" panel on the
    # left with its own y-scale, sized to the number of outliers found; the
    # remaining provinces keep a shared, much more legible y-scale on the
    # right. The outlier panel keeps its own y-axis values visible (not
    # hidden or matched to the main panel's scale) -- each panel is
    # labeled with its own province name(s), and printing real numbers on
    # both lets a reader see exactly how different the two scales are,
    # rather than leaving that gap to be assumed.
    tmp = province_summary.copy()
    tmp["Province"] = tmp["province"].map(PROVINCE_TO_ABBR_BY_UPPER).fillna(tmp["province"])
    _peak_abs = (
        tmp[tmp["province"].map(PROVINCE_TO_ABBR_BY_UPPER).fillna(tmp["province"]).isin(PROVINCE_ORDER_MAC)]
        .groupby("Province")["MAC_CAD_per_tCO2e"].apply(lambda s: s.abs().max())
        .reindex(PROVINCE_ORDER_MAC)
    )
    _median_peak = _peak_abs.median()
    order_outlier = [p for p in PROVINCE_ORDER_MAC
                      if pd.notna(_peak_abs.get(p)) and _median_peak > 0
                      and _peak_abs[p] > 2.5 * _median_peak]
    if not order_outlier:
        order_outlier = [_peak_abs.idxmax()] if _peak_abs.notna().any() else []
    order_main = [p for p in PROVINCE_ORDER_MAC if p not in order_outlier]
    if order_outlier:
        fig, (ax_out, ax) = plt.subplots(
            1, 2, figsize=(14, 7),
            gridspec_kw={"width_ratios": [max(1, len(order_outlier)), len(order_main)]})
        panels = [(ax_out, order_outlier), (ax, order_main)]
    else:
        fig, ax = plt.subplots(figsize=(14, 7))
        panels = [(ax, order_main)]
    for panel_ax, order in panels:
        x = np.arange(len(order)) * 0.8
        for scenario in ["Current","Global_Net_Zero"]:
            for stage in stages:
                sub  = tmp[(tmp["scenario"]==scenario) & (tmp["stage"]==stage)]
                sub_idx = sub.set_index("Province").reindex(order)
                vals = sub_idx["MAC_CAD_per_tCO2e"]
                neg_abatement = sub_idx["delta_em_total"] < 0
                color = CURRENT_STAGE_COLORS[stage] if scenario=="Current" else NZ_STAGE_COLORS[stage]
                bars = panel_ax.bar(x+offsets[(scenario,stage)], vals.values, width=bar_w,
                       color=color, edgecolor="black", linewidth=0.8)
                lo_err = (vals - sub_idx["mac_p25"]).clip(lower=0).values
                hi_err = (sub_idx["mac_p75"] - vals).clip(lower=0).values
                panel_ax.errorbar(x+offsets[(scenario,stage)], vals.values,
                                  yerr=[lo_err, hi_err], fmt="none",
                                  ecolor="black", elinewidth=0.9, capsize=2, alpha=0.6)
                for bar_patch, is_neg in zip(bars, neg_abatement.values):
                    if is_neg:
                        bar_patch.set_hatch("///")
        panel_ax.set_xticks(x)
        panel_ax.set_xticklabels([ABBR_TO_PROV.get(p, p) for p in order],
                                 fontsize=13)
        panel_ax.tick_params(axis="y", labelsize=14)
        panel_ax.grid(axis="y", alpha=0.3)
        panel_ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
    if order_outlier:
        ax_out.set_ylabel(r"MAC (CAD/t CO$_2$e)", fontsize=15)
        ax_out.set_title("(" + ", ".join(ABBR_TO_PROV.get(p, p) for p in order_outlier) + ")",
                         fontsize=10)
    ax.set_ylabel(r"MAC (CAD/t CO$_2$e)", fontsize=15)
    legend_items_m2 = _mac_legend_items(stages) + [
        mpatches.Patch(facecolor="white", edgecolor="black", hatch="///",
                       label="Hatched = net emissions\nincrease (not real abatement)"),
        plt.Line2D([0], [0], color="black", alpha=0.6, linewidth=0.9,
                  marker="_", markersize=8,
                  label="Error bars = individual facility-level\n25th-75th pctile MAC")]
    ax.legend(handles=legend_items_m2, ncol=2, frameon=True, loc="upper left", fontsize=10)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / fname_m2, dpi=300, bbox_inches="tight")
    plt.close(); print(f"  Saved: {fname_m2}")

# SI version: all three stages
plot_mac_figures_aggregated(sector_summary_filt, province_summary_filt, [1, 2, 3],
                             "FigM1_MAC_by_Subsector.png", "FigM2_MAC_by_Province.png")

def plot_mac_boxplots(mac_df_filtered_sector, mac_df_filtered_province, stages,
                       fname_m3, fname_m4, title_suffix=""):
    """M3/M4: facility-level MAC boxplots by subsector and province.
    Mirrors the LCOH boxplot style already used in Stage 5.
    Each figure uses the IQR-filtered frame whose filter group_cols match
    that figure's own plotting group (sector or province), so the outlier
    fences used to build each box are computed on the same slice of data
    the box itself is drawn from. This keeps the mean marker consistent
    with the box/whiskers instead of being pulled out by a facility that
    was only "normal" relative to the pooled national distribution. That
    marker is the same sum(delta_cost)/sum(delta_em) aggregate FigM1/FigM2's
    bar for the same group shows, computed directly rather than via
    boxplot's showmeans (which would average individual facility MAC
    ratios one-by-one, a different statistic).
    stages: list of stage numbers to include (e.g. [1,2,3] for the SI
    version, [3] for the paper's Stage-3/complete-electrification version).

    M4 (province) additionally splits Alberta and Saskatchewan into their
    own panels: both provinces' facility-level MAC runs far larger in
    magnitude than the other 4 (large, low-abatement-cost facilities --
    same pattern already documented on FigM2/FigS1 panel d), so sharing one
    y-axis crushes the other 4 provinces into a sliver near zero."""
    stage_palette = {1: "#9ecae1", 2: "#4C72B0", 3: "#084594"}
    box_w   = 0.55 / len(stages)
    spacing = box_w * 1.22
    stage_offset = {s: (i - (len(stages) - 1) / 2) * spacing for i, s in enumerate(stages)}

    def _draw_stage_boxes(ax, df_all_stages, x_order):
        """One box per (x_order category x stage), read off df_all_stages's
        `_grp`/`stage` columns. Diamond = aggregate MAC (sum(delta_cost)/
        sum(delta_em)) for that exact box's facilities; hatch/red-marker =
        the perverse-sign (net emissions increase) facility share."""
        for stage in stages:
            s_sub = df_all_stages[df_all_stages["stage"] == stage]
            present_groups = [g for g in x_order if g in s_sub["_grp"].values]
            positions = [x_order.index(g) + stage_offset[stage] for g in present_groups]
            grp_data  = [s_sub.loc[s_sub["_grp"] == g, "MAC_CAD_per_tCO2e"].dropna().values
                         for g in present_groups]
            pct_perverse = [
                (s_sub.loc[s_sub["_grp"] == g, "delta_em_t_CO2e"] < 0).mean()
                for g in present_groups
            ]
            keep = [len(d) > 0 for d in grp_data]
            grp_data  = [d for d, k in zip(grp_data, keep) if k]
            positions = [p for p, k in zip(positions, keep) if k]
            pct_perverse = [p for p, k in zip(pct_perverse, keep) if k]
            if not grp_data:
                continue
            bp = ax.boxplot(
                grp_data, positions=positions, widths=box_w, patch_artist=True,
                showfliers=False, showmeans=False,
                medianprops={"color": "white", "linewidth": 1.5},
                boxprops={"facecolor": stage_palette[stage], "alpha": 0.85},
                whiskerprops={"color": "black"}, capprops={"color": "black"},
            )
            for g, pos in zip(present_groups, positions):
                g_sub = s_sub.loc[s_sub["_grp"] == g]
                g_valid = g_sub[g_sub["delta_em_t_CO2e"] != 0]
                if len(g_valid) and g_valid["delta_em_t_CO2e"].sum() != 0:
                    agg_mac = g_valid["delta_cost_CAD"].sum() / g_valid["delta_em_t_CO2e"].sum()
                    ax.plot(pos, agg_mac, marker="D", markerfacecolor="gold",
                            markeredgecolor="black", markersize=6, zorder=4)
            for box_patch, pos, pct, data in zip(bp["boxes"], positions, pct_perverse, grp_data):
                if pct >= 0.5:
                    box_patch.set_hatch("///")
                elif pct > 0:
                    y_marker = data.max() + 0.06 * (data.max() - data.min() + 1e-9)
                    ax.plot(pos, y_marker, marker="v", color="red",
                            markersize=6, clip_on=False, zorder=5)

    # ── M3: by Subsector, M4: by Province ────────────────────────────────
    for group_col, order_list, fname, group_title, mac_df_filtered in [
        ("sector",   SUBSECTOR_ORDER_MAC, fname_m3, "Subsector", mac_df_filtered_sector),
        ("province", PROVINCE_ORDER_MAC,  fname_m4, "Province",  mac_df_filtered_province),
    ]:
        split_ab_sk = group_col == "province"
        n_cols = 4 if split_ab_sk else 2
        fig, axes = plt.subplots(1, n_cols, figsize=(18 if not split_ab_sk else 22, 7),
                                  sharey=False, layout="constrained")
        main_x_order = [LABEL_WRAP_MAC.get(p, p) for p in order_list if p not in ("AB", "SK")] \
                       if split_ab_sk else [LABEL_WRAP_MAC.get(p, p) for p in order_list]
        for ax, scenario, sc_label in zip(
            axes[:2],
            ["Current", "Global_Net_Zero"],
            ["Current Measures", "Global Net-Zero"],
        ):
            sub = mac_df_filtered[mac_df_filtered["scenario"] == scenario].copy()
            if group_col == "sector":
                sub["_grp"] = sub["sector"].map(SECTOR_DISPLAY).fillna(sub["sector"]).replace(LABEL_WRAP_MAC)
            else:
                sub["_grp"] = sub["province"].map(PROVINCE_TO_ABBR_BY_UPPER).fillna(sub["province"])
            _draw_stage_boxes(ax, sub, main_x_order)
            ax.set_xticks(range(len(main_x_order)))
            if group_col == "province":
                ax.set_xticklabels([ABBR_TO_PROV.get(p, p) for p in main_x_order], fontsize=9)
            else:
                ax.set_xticklabels(main_x_order, rotation=0, ha="center")
            ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
            ax.set_ylabel(r"Facility MAC (CAD/t CO$_2$e)")
            ax.set_xlabel(f"{'a' if sc_label == 'Current Measures' else 'b'}. {sc_label}", fontsize=12, fontweight="bold", labelpad=10)
            ax.grid(axis="y", alpha=0.3)

        if split_ab_sk:
            _scenario_x_order = ["Current Measures", "Global Net-Zero"]
            for ax, prov_abbr in zip(axes[2:], ["AB", "SK"]):
                sub = mac_df_filtered[mac_df_filtered["province"].map(
                    PROVINCE_TO_ABBR_BY_UPPER).fillna(mac_df_filtered["province"]) == prov_abbr].copy()
                sub["_grp"] = sub["scenario"].map(
                    {"Current": "Current Measures", "Global_Net_Zero": "Global Net-Zero"})
                _draw_stage_boxes(ax, sub, _scenario_x_order)
                ax.set_xticks(range(len(_scenario_x_order)))
                ax.set_xticklabels(_scenario_x_order, fontsize=10)
                ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
                ax.set_ylabel(r"Facility MAC (CAD/t CO$_2$e)")
                # Own y-scale, same as Saskatchewan's panel to the right --
                # values are shown, not hidden, matching FigM2's convention
                # (see plot_mac_figures_aggregated's outlier-panel comment).
                _prov4_label = f"{ABBR_TO_PROV.get(prov_abbr, prov_abbr)} -- separate scale"
                ax.set_xlabel(f"{'c' if prov_abbr == 'AB' else 'd'}. ({_prov4_label})",
                              fontsize=12, fontweight="bold", labelpad=10)
                ax.grid(axis="y", alpha=0.3)

        stage_legend = [
            mpatches.Patch(facecolor=stage_palette[s], edgecolor="black",
                           label=f"Stage {s} ({STAGE_YEARS_MAC[s]})")
            for s in stages
        ] + [
            plt.Line2D([0],[0], marker="D", color="none", markerfacecolor="gold",
                       markeredgecolor="black", markersize=6,
                       label="Aggregate MAC (matches FigM1/FigM2's bar)"),
            mpatches.Patch(facecolor="white", edgecolor="black", hatch="///",
                           label="Hatched = majority of facilities have net emissions increase"),
            plt.Line2D([0],[0], marker="v", color="red", linestyle="None", markersize=6,
                       label="Red marker = some facilities (<50%) have net emissions increase"),
        ]
        # "outside upper center" (constrained-layout-aware) instead of a
        # manual bbox_to_anchor fraction — tight_layout's rect trick sized
        # the reserved suptitle/legend band off the figure's pre-crop
        # height, leaving a large blank band once bbox_inches="tight"
        # expanded the canvas (worst on the single-panel Stage-3 figures).
        fig.legend(handles=stage_legend, loc="outside upper center", ncol=len(stage_legend),
                   frameon=True, fontsize=9)
        plt.savefig(OUTPUT_DIR / fname, dpi=300, bbox_inches="tight")
        plt.close(); print(f"  Saved: {fname}")

# SI version: all three stages
plot_mac_boxplots(mac_df_filtered_sector, mac_df_filtered_province, [1, 2, 3],
                   "FigM3_MAC_Boxplot_Subsector.png", "FigM4_MAC_Boxplot_Province.png")

def _bold_caption_xlabel(unit_label, caption_text):
    """Build a two-line xlabel where the top line (axis unit, e.g.
    'Cumulative Abatement Potential (Mt CO2e)') stays regular weight and
    only the bottom line (the lettered panel caption, e.g. 'a. Stage 1
    2030 (Current Measures)') is bold. Uses a single Text artist (mathtext
    for the bold half) rather than a second manually-positioned text
    object, so constrained_layout still reserves the correct amount of
    space for it automatically. A regular '-' inside $\\mathbf{...}$ is
    parsed by mathtext as a minus-sign operator (adding stray spacing
    around it, e.g. in 'Net-Zero'), so hyphens are swapped for a
    non-breaking hyphen (U+2011) first, which mathtext treats as a normal
    literal character.
    """
    safe = caption_text.replace("-", "\u2011").replace(" ", r"\ ")
    return unit_label + "\n" + r"$\mathbf{" + safe + r"}$"

def _draw_mac_curve_ax(ax, agg_df, scenario, stage, label_col,
                         color_map, label_map, stage_year,
                         fs_axis=10, fs_title=11, fs_bar=7.5, fs_tick=None,
                         label_min_frac=0.0, no_inplot_label=frozenset(),
                         narrow_frac=0.05, top_label_for_negative=False,
                         robust_ycap=True, show_clip_indicator=True):
    """Draw one MAC curve subplot onto ax.
    agg_df: aggregated DataFrame with delta_cost_total, delta_em_total,
            MAC_CAD_per_tCO2e columns.  label_col: 'sector' or 'province'.
    Rectangles sorted cheapest→most expensive left to right.
    Groups where electrification worsens net emissions (delta_em_total <= 0)
    are plotted below zero with a hatched pattern so the direction is clear.
    Width = aggregate lifetime abatement potential (Mt CO2e, absolute value).
    Height = |MAC|.  Negative-abatement bars are hatched and labelled.
    Title is left to the caller (plot_mac_curves): it's folded into the
    lettered x-axis caption below the panel instead of a separate title, so
    the scenario/stage/year only appears once per panel, not twice.
    fs_axis/fs_title/fs_bar: font sizes for axis labels/title and the
    per-bar group-name labels; fs_tick (defaults to fs_axis) sizes the
    numeric tick labels. Larger values are used for FigM5/M6, which are
    laid out with fewer, wider panels.
    label_min_frac: bars narrower than this fraction of the panel's total
    width are still drawn (coloured, in the legend) but get NO text label.
    Default 0.0 labels every bar, which is fine for FigM5/M6 (≤10 groups
    per panel); FigM7 (sector×province, ~30-50 groups per panel) needs a
    nonzero value or the labels overlap into an unreadable smear.
    no_inplot_label: lowercase group keys (e.g. {"alberta"}) to draw without
    an in-panel text label regardless of width — for a group whose bar is
    reliably a hairline at the origin (colliding with the y-axis/x-axis
    title) or crowds an adjacent label in every panel it appears in, not
    just an occasionally-narrow one; identified via the legend instead.
    narrow_frac: fraction of the panel's total width below which a bar's
    label is rotated vertical instead of horizontal. Raised well above the
    FigM5/M6 default for panels with many groups (e.g. FigM7's sector x
    province cut), where most bars are narrow enough to collide if kept
    horizontal — there, only genuinely wide ("super-wide") bars stay
    horizontal.
    top_label_for_negative: when True, a negative-value bar's group-name
    label is placed at the TOP of the bar (i.e. right at y=0, since a
    negative bar's top edge is the zero line) instead of at its bottom
    tip (the bar's most-negative point). With very few, wide bars per
    panel (e.g. FigM8's 3-tier cut) a label hugging that bottom tip sits
    right where the panel's own lettered caption goes, immediately
    underneath the axis — this keeps the two apart, the same way a
    positive bar's label already sits just above its own top edge.
    robust_ycap: when True (default), caps the y-axis against a single
    extreme-|MAC| bar dominating the panel's scale (see below), visually
    truncating any bar that exceeds the cap. FigM5/M6 (few, fairly
    aggregated groups per panel) haven't shown this problem, so
    plot_mac_curves passes False for them; FigM7's much finer sector x
    province cut is prone to exactly this (a sparse cell's one surviving
    facility dominating the scale) and keeps the default True.
    show_clip_indicator: when a bar IS truncated by robust_ycap, whether
    to draw the small triangle break-marker + its real-value text on top
    of it. Kept independent of robust_ycap itself (which still trims the
    axis to a sane range either way) so a panel can get the readable
    y-scale without the extra marker/number clutter — FigM7 sets this to
    False.
    """
    if fs_tick is None:
        fs_tick = fs_axis
    sub = agg_df[
        (agg_df["scenario"] == scenario) &
        (agg_df["stage"]    == stage)
    ].dropna(subset=["MAC_CAD_per_tCO2e", "delta_em_total"]).copy()
    # Abatement width = |lifetime abatement in Mt CO2e|
    sub["abatement_Mt"] = sub["delta_em_total"].abs() / 1e6
    sub = sub[sub["abatement_Mt"] > 0].sort_values("MAC_CAD_per_tCO2e").reset_index(drop=True)
    ax.set_xlabel(r"Cumulative Abatement Potential (Mt CO$_2$e)", fontsize=fs_axis)
    ax.set_ylabel(r"Aggregated MAC (CAD/t CO$_2$e)", fontsize=fs_axis)
    ax.tick_params(axis="both", labelsize=fs_tick)
    ax.grid(axis="y", alpha=0.25)
    if sub.empty:
        return
    total_w = sub["abatement_Mt"].sum()

    # ── Robust y-cap ─────────────────────────────────────────────────────
    # A single group with an extreme |MAC| (e.g. a small sector x province
    # cell with only 1-2 facilities surviving the IQR filter) otherwise
    # forces the panel's autoscale to that one bar's height, squashing
    # every other — often much more representative — bar down near zero.
    # Cap the axis using the same 3.0x Tukey-fence convention already used
    # elsewhere in the pipeline for outlier handling, based on |MAC| across
    # the groups in THIS panel; bars taller than the cap are visually
    # truncated (hatched break marker + a small text label of their real
    # value) rather than silently redrawn shorter, so nothing is hidden.
    abs_mac = sub["MAC_CAD_per_tCO2e"].abs().to_numpy()
    if robust_ycap and len(abs_mac) >= 4:
        q1, q3 = np.percentile(abs_mac, [25, 75])
        iqr = q3 - q1
        y_cap = q3 + 3.0 * iqr
        # Guard against a degenerate (near-zero IQR) fence that would clip
        # almost everything; never cap below ~1.5x the median bar height.
        y_cap = max(y_cap, 1.5 * np.median(abs_mac))
    else:
        y_cap = np.inf
    y_cap = float(y_cap) if np.isfinite(y_cap) and y_cap > 0 else float(abs_mac.max() if abs_mac.size else 1.0)
    any_clipped = robust_ycap and (bool(abs_mac.max() > y_cap) if abs_mac.size else False)

    cum_x = 0.0
    for _, row in sub.iterrows():
        w   = row["abatement_Mt"]
        mac = row["MAC_CAD_per_tCO2e"]
        lbl = str(row.get(label_col, "")).lower()
        col = color_map.get(lbl, "#888888")
        negative_abatement = row["delta_em_total"] < 0
        clipped = any_clipped and abs(mac) > y_cap
        plot_mac = np.sign(mac) * y_cap if clipped else mac
        bottom = min(0.0, plot_mac)
        height = abs(plot_mac)
        hatch  = "///" if negative_abatement else None
        ax.bar(cum_x + w / 2, height, width=w * 0.97, bottom=bottom,
               color=col, edgecolor="white", linewidth=0.4,
               alpha=0.85, hatch=hatch)
        if clipped and show_clip_indicator:
            # Break marker (small triangle) at the truncated edge, plus the
            # real value so the true magnitude is still readable.
            marker_y = plot_mac
            ax.plot(cum_x + w / 2, marker_y, marker="^" if mac >= 0 else "v",
                    color="black", markersize=5, clip_on=False, zorder=6)
            ax.text(cum_x + w / 2, marker_y + (3 if mac >= 0 else -3),
                    f"{mac:,.0f}", ha="center",
                    va="bottom" if mac >= 0 else "top",
                    fontsize=max(fs_bar - 1.5, 5.5), rotation=90, clip_on=False)
        # Label each bar with its display name, UNLESS it's too narrow to
        # read (label_min_frac) or its group is in no_inplot_label — those
        # bars stay coloured/hatched but unlabelled, relying on the legend
        # for identification.
        if w >= label_min_frac * total_w and lbl not in no_inplot_label:
            # Rotate to vertical when the bar is narrow *relative to the
            # plot's total width* (not an absolute Mt cutoff, which never
            # triggered at real data scales) so adjacent narrow bars with
            # similar MAC (e.g. "Smelting & Refining" next to "Iron &
            # Steel") get slim vertical labels instead of colliding
            # horizontal ones. IMPORTANT: the multi-line ("\n"-wrapped)
            # label is only safe when horizontal — rotating a two-line
            # block 90° turns its line-stacking direction sideways, which
            # is what was producing the overlap even after adding
            # rotation. Rotated labels must stay single-line.
            narrow = w < narrow_frac * total_w
            if narrow:
                display = label_map.get(lbl, lbl.upper() if label_col == "province"
                                        else SECTOR_DISPLAY.get(lbl, lbl))
            else:
                display = label_map.get(lbl, lbl.upper() if label_col == "province"
                                        else SECTOR_DISPLAY.get(lbl, lbl).replace(" ", "\n"))
                # Provinces come from label_map already filled in (so the
                # SECTOR_DISPLAY-style ".replace(" ","\n")" fallback above
                # never actually triggers for them) - wrap the one
                # two-word province name here instead, only in the
                # horizontal/wide branch (rotated labels must stay
                # single-line, per the narrow branch above).
                if label_col == "province":
                    display = display.replace(" ", "\n")
            if top_label_for_negative and mac < 0:
                # A negative bar's top edge sits at y=0 (bottom=mac,
                # height=|mac|, so bottom+height=0) - place the label just
                # above that edge, the same small offset/va="bottom" a
                # positive bar's label gets above ITS top edge, instead of
                # hugging the bar's bottom tip out at its most-negative
                # point (which is what collided with the caption below).
                label_y = 2
                ax.text(cum_x + w / 2, label_y,
                        display, ha="center", va="bottom",
                        fontsize=fs_bar, rotation=90 if narrow else 0, clip_on=False)
            else:
                label_y = plot_mac + (2 if mac >= 0 else -4)
                if clipped and show_clip_indicator:
                    # Push past the value annotation added just above so the
                    # two texts don't overlap.
                    label_y = plot_mac + (10 if mac >= 0 else -10)
                ax.text(cum_x + w / 2, label_y,
                        display, ha="center", va="bottom" if mac >= 0 else "top",
                        fontsize=fs_bar, rotation=90 if narrow else 0, clip_on=False)
        cum_x += w
    # Bars already span the full data range contiguously — drop matplotlib's
    # default ~5% autoscale margin so there's no blank strip before the
    # first bar or after the last one.
    ax.set_xlim(0, cum_x)
    ax.margins(x=0)
    # Extra headroom on y so the clip_on=False bar-top labels (which can
    # sit right at the top of a tall bar, e.g. when one tier/province fills
    # most of the panel's height) don't collide with the panel's own title.
    ax.margins(y=0.18)
    ax.axhline(0, color="black", linewidth=0.9, linestyle="--", alpha=0.6)

PROVINCE_COLORS_MAC = {
    "alberta":          "#E69F00",
    "british columbia": "#56B4E9",
    "manitoba":         "#009E73",
    "ontario":          "#0072B2",
    "quebec":           "#D55E00",
    "saskatchewan":     "#CC79A7",
}

# ══════════════════════════════════════════════════════════════════════════════
# FigT — Grid emission factor and fuel price trajectories, Current Measures vs
# Global Net-Zero. These are the underlying scenario assumptions behind every
# MAC/electrification figure above: under the VINTAGE-YEAR timing used
# throughout this pipeline, a tier's cost and emissions are locked to the
# grid/price conditions in ITS OWN conversion year (LEVEL_YEAR), so these
# trajectories — how steeply the grid decarbonizes, and how fuel/electricity
# prices move, per province and per scenario — are what shape the Stage 2/3
# MAC and electricity-increase results, and why they differ so much between
# provinces and between the two scenarios.
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("FigT — Price / grid-EF trajectories (Current Measures vs Global Net-Zero)")
print("="*70)

_figt_years  = list(range(BASE_YEAR, 2051))
_figt_provs  = PROVINCE_ORDER_MAC  # ["AB","BC","MB","ON","QC","SK"]
_figt_colors = {p: PROVINCE_COLORS_MAC[ABBR_TO_PROV[p].lower()] for p in _figt_provs}
_figt_scenarios = [("Current", "Current Measures"), ("Global_Net_Zero", "Global Net-Zero")]

# Grid EF (CanGrid, intensity_multiregion_*.csv) is genuine ANNUAL data
# (2005-2050) -- get_grid_ef() already returns the real value for every
# year in _figt_years, no interpolation needed, so that row is plotted at
# its true full resolution already.
#
# Fuel prices are a different story: get_ca_fuel_price() is only backed by
# 5 real data points per province/scenario (CA_YEAR=2023's CER-observed
# level, then AEO 2026's own 2025/2030/2040/2050 outlook years -- see
# get_ca_fuel_price() in 03b) -- there is no finer AEO price data available
# in this pipeline to plot (AEO's own published tables don't go finer than
# 5-year steps beyond the near-term, and this pipeline has no network
# access to re-fetch a fuller EIA table). Calling get_ca_fuel_price() at
# every year in between, as the EF row does, would not add any real
# information -- get_ca_fuel_price()'s own interpolation is linear, so it
# would just retrace the same straight segments at higher x-resolution,
# unchanged. FOR PLOTTING ONLY, the price rows below instead fit a
# monotonic PCHIP spline (scipy) through those same 5 real points and
# sample THAT at every year -- still passes through every real data point
# exactly, adds no invented precision, but reads as a smooth trend instead
# of straight-line segments with visible kinks at each AEO year. This is
# cosmetic only: get_ca_fuel_price() itself (used by every LCOH/MAC
# calculation elsewhere in this pipeline) is untouched and still
# interpolates linearly.
from scipy.interpolate import PchipInterpolator
_FIGT_PRICE_KNOT_YEARS = sorted(set([CA_YEAR, 2025, 2030, 2040, 2050]))

def _smoothed_price_series(sc, prov_full, fuel_key, years):
    knot_vals = [get_ca_fuel_price(prov_full, fuel_key, sc, yr) / GJ_PER_MMBTU
                 for yr in _FIGT_PRICE_KNOT_YEARS]
    pchip = PchipInterpolator(_FIGT_PRICE_KNOT_YEARS, knot_vals)
    return list(pchip(years))

_figt_rows = [
    ("Grid Emission Factor", "kg CO$_2$e / kWh",
     lambda sc, prov_full, ef_df, yrs: [get_grid_ef(ef_df, yr, province_full=prov_full) for yr in yrs]),
    # get_ca_fuel_price() returns CAD/MMBtu (this pipeline's internal unit
    # for all LCOH/MAC math), but the CER End-Use-Prices workbook this
    # figure's CA_YEAR anchor comes from is itself reported in CAD/GJ, so
    # divide back out by GJ_PER_MMBTU here to plot in that native unit
    # rather than the pipeline's internal MMBtu basis.
    ("Electricity Price", "CAD / GJ",
     lambda sc, prov_full, ef_df, yrs: _smoothed_price_series(sc, prov_full, "Electricity", yrs)),
    ("Natural Gas Price", "CAD / GJ",
     lambda sc, prov_full, ef_df, yrs: _smoothed_price_series(sc, prov_full, "Natural_Gas", yrs)),
]
_ef_df_by_scenario = {"Current": ef_cur, "Global_Net_Zero": ef_nz}

fig, axes = plt.subplots(3, 2, figsize=(15, 16.5), sharex=True, layout="constrained")
# Row/column spacing sized for a single-line caption on every row.
fig.get_layout_engine().set(hspace=0.08, wspace=0.05, h_pad=0.15)
_figt_export_rows = []
_figt_letters = "abcdef"

for row_idx, (row_title, row_ylabel, row_fn) in enumerate(_figt_rows):
    # "Grid Emission Factor" -> "Grid emission factor" for the caption
    # (sentence case), while row_title itself stays title case for the
    # Excel export's "metric" column.
    _row_caption_title = row_title[0] + row_title[1:].lower()
    for col_idx, (sc_key, sc_label) in enumerate(_figt_scenarios):
        ax = axes[row_idx, col_idx]
        ef_df = _ef_df_by_scenario[sc_key]
        for p in _figt_provs:
            prov_full = ABBR_TO_PROV[p]
            vals = row_fn(sc_key, prov_full, ef_df, _figt_years)
            ax.plot(_figt_years, vals, color=_figt_colors[p], linewidth=2.2, label=prov_full)
            for yr, v in zip(_figt_years, vals):
                _figt_export_rows.append({"metric": row_title, "scenario": sc_key,
                                          "province": prov_full, "year": yr, "value": v})
        if col_idx == 0:
            ax.set_ylabel(row_ylabel, fontsize=18)
        letter = _figt_letters[row_idx * 2 + col_idx]
        _caption = f"{letter}. {_row_caption_title} ({sc_label})"
        ax.set_xlabel(_caption, fontsize=18, fontweight="bold")
        ax.tick_params(labelsize=16)
        # sharex=True hides x tick labels on all but the bottom row by
        # default; every row's year values are still informative here
        # (rows aren't identical spans of the same trend), so force year
        # tick labels to show on every subplot, not just row 3.
        ax.tick_params(axis="x", labelbottom=True)
        ax.grid(alpha=0.3)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

handles, labels = axes[0, 0].get_legend_handles_labels()
fig.legend(handles, labels, loc="outside lower center", ncol=6, fontsize=18, frameon=True)
plt.savefig(OUTPUT_DIR / "FigT_Price_and_EF_Trajectories.png", dpi=300, bbox_inches="tight")
plt.close()
pd.DataFrame(_figt_export_rows).to_excel(
    OUTPUT_DIR / "FigT_Price_and_EF_Trajectories_data.xlsx", index=False)
print("  Saved: FigT_Price_and_EF_Trajectories.png")
print("  Saved: FigT_Price_and_EF_Trajectories_data.xlsx")

def plot_mac_curves(sector_summary, province_summary, stages,
                     fname_suffix="", title_suffix=""):
    """M5: sector MAC curves; M6: province MAC curves.
    Each rectangle represents one aggregated group (sector or province).
    Width = IQR-filtered aggregate lifetime abatement (Mt CO2e).
    Height = IQR-filtered aggregate MAC (CAD/t CO2e).
    Sorted cheapest to most expensive left to right.
    Hatching marks groups where electrification worsens net emissions.
    One figure per grouping (sector, province): n rows (one per stage in
    `stages`) x 2 columns (Current Measures, Global Net-Zero) — both
    scenarios live in a single file per grouping instead of two separate
    per-scenario files. Each panel is lettered (a, b, c...) in a caption
    below it instead of a title, reading left-to-right/top-to-bottom, so
    stage/year/scenario appear once per panel rather than split across a
    title and a column header.
    stages: list of stage numbers to include (e.g. [1,2,3] for the SI
    version, [3] for the paper's Stage-3/complete-electrification version).
    """
    PROVINCE_LABEL_MAP = {ABBR_TO_PROV[a].lower(): ABBR_TO_PROV[a] for a in PROVINCE_ORDER_MAC}
    SECTOR_LABEL_MAP = {k: v.replace(" & ", "\n& ")
                        for k, v in SECTOR_DISPLAY.items()}
    # "Other Manufacturing" has no "&" for the replace() above to split on,
    # so left alone it renders as one wide single-line label — wrapped here
    # the same two-line way the "&" sectors already are.
    SECTOR_LABEL_MAP["other manufacturing"] = "Other\nManufacturing"
    _letters = "abcdefghijklmnopqrstuvwxyz"

    configs = [
        # (agg_df,           label_col,  color_map,            label_map,
        #  fname,                                            grouping,     fontsizes,
        #  no_inplot_label groups — groups whose bars are either a reliable
        #  hairline at the origin, or reliably crowd an adjacent label, in
        #  every panel they appear in, so their names are dropped from the
        #  bars themselves and shown only via the legend)
        (sector_summary,   "sector",   SECTOR_COLORS_MAC,   SECTOR_LABEL_MAP,
         f"FigM5{fname_suffix}_MAC_Curve_Sector.png",   "By Subsector",
         dict(fs_axis=20, fs_title=23, fs_bar=17, fs_tick=18),
         {"chemicals", "smelting and refining", "cement"}),
        (province_summary, "province", PROVINCE_COLORS_MAC, PROVINCE_LABEL_MAP,
         f"FigM6{fname_suffix}_MAC_Curve_Province.png", "By Province",
         dict(fs_axis=20, fs_title=23, fs_bar=17, fs_tick=18),
         {"alberta"}),
    ]
    n = len(stages)
    for agg_df, label_col, color_map, label_map, fname, grouping, fsz, no_label_groups in configs:
        split_alberta = label_col == "province"
        scenarios = [("Current", "Current Measures"), ("Global_Net_Zero", "Global Net-Zero")]
        # Rows = stage (n, up to 3); columns = scenario (2), plus (FigM6
        # only) a 3rd Alberta-only column: Alberta's own aggregate MAC runs
        # far larger in magnitude than every other province (same pattern
        # documented on FigM2/FigM4/FigS1 panel d), so sharing FigM6's
        # cheapest-to-priciest waterfall axis with it would flatten every
        # other province's bar to a hairline. No header row — scenario/
        # stage/year are all folded into each panel's own lettered caption
        # below it instead.
        n_cols = 3 if split_alberta else 2
        fig, axes = plt.subplots(n, n_cols, figsize=(15 + (5 if split_alberta else 0), max(6.3 * n, 6.3)),
                                  sharey=False, layout="constrained",
                                  gridspec_kw={"width_ratios": [1, 1, 0.6]} if split_alberta else None)
        fig.get_layout_engine().set(hspace=0.04, wspace=0.02)
        axes = np.array(axes).reshape(n, n_cols)
        agg_df_main = agg_df[agg_df["province"] != "ALBERTA"] if split_alberta else agg_df
        letter_idx = 0
        for row_idx, stage in enumerate(stages):
            for col_idx, (scenario, sc_label) in enumerate(scenarios):
                ax = axes[row_idx, col_idx]
                _draw_mac_curve_ax(ax, agg_df_main, scenario, stage,
                                   label_col, color_map, label_map, STAGE_YEARS_MAC[stage],
                                   no_inplot_label=no_label_groups,
                                   # FigM5/M6 aggregate over fairly broad
                                   # groups (sector-only or province-only,
                                   # not both), so the "one sparse cell
                                   # dominates the scale" problem FigM7 has
                                   # doesn't show up here - skip the cap/
                                   # triangle-marker/value-label machinery
                                   # so bars plot at their true height with
                                   # nothing extra drawn on top of them.
                                   robust_ycap=False, **fsz)
                letter = _letters[letter_idx]; letter_idx += 1
                # Only the lettered caption line is bold; the "Cumulative
                # Abatement Potential..." axis-unit line above it stays
                # regular weight.
                ax.set_xlabel(_bold_caption_xlabel(
                    r"Cumulative Abatement Potential (Mt CO$_2$e)",
                    f"{letter}. Stage {stage} {STAGE_YEARS_MAC[stage]} ({sc_label})"),
                    fontsize=fsz["fs_axis"])
                if label_col == "sector":
                    # FigM5 only: the auto-placed x-tick at 0 duplicates
                    # information the y-axis already gives (the y=0 gridline
                    # marks the same zero point) and, with narrow low-|MAC|
                    # bars near the origin, its label routinely lands right
                    # on top of "Cement"'s bar. Drop just that one tick;
                    # every other x-tick (the actual cumulative-abatement
                    # scale) is untouched.
                    ax.set_xticks([t for t in ax.get_xticks() if t != 0])
            if split_alberta:
                ax_ab = axes[row_idx, 2]
                ab_rows = []
                for scenario, sc_label in scenarios:
                    row = agg_df[(agg_df["province"] == "ALBERTA") & (agg_df["scenario"] == scenario)
                                  & (agg_df["stage"] == stage)]
                    if row.empty:
                        continue
                    mac = float(row["MAC_CAD_per_tCO2e"].iloc[0])
                    delta_em = float(row["delta_em_total"].iloc[0])
                    ab_rows.append({
                        "sc_label": sc_label, "mac": mac,
                        "abatement_Mt": abs(delta_em) / 1e6,
                        "hatch": delta_em <= 0,
                        "color": "#4C72B0" if scenario == "Current" else "#B22222",
                    })
                # Same waterfall convention as every other panel in this
                # figure (_draw_mac_curve_ax): sorted cheapest to most
                # expensive, width = |lifetime abatement| (Mt CO2e), so
                # Alberta's own x-axis reads the same way as the other
                # provinces'.
                ab_rows.sort(key=lambda r: r["mac"])
                # This panel is much narrower than the other two (it only
                # ever holds 2 bars), so its axis text is scaled down from
                # the panel-wide fsz -- at full size neither the caption nor
                # the tick labels fit without running past the figure edge.
                ab_fs_axis = fsz["fs_axis"] * 0.6
                ab_fs_tick = fsz["fs_tick"] * 0.6
                ab_fs_bar  = fsz["fs_bar"] * 0.7
                cum_x_ab = 0.0
                for r in ab_rows:
                    w = r["abatement_Mt"]
                    _bar = ax_ab.bar(cum_x_ab + w / 2, r["mac"], width=w * 0.97,
                                      color=r["color"], edgecolor="black", linewidth=0.6, alpha=0.85)[0]
                    if r["hatch"]:
                        _bar.set_hatch("///")
                    # Negative bars: label at the TOP of the bar (y=0, where
                    # bottom=mac/height=|mac| means the top edge sits) same
                    # as _draw_mac_curve_ax's top_label_for_negative -- not
                    # at the bar's bottom tip, which in this narrow panel
                    # sits right on top of the x-axis tick numbers below it.
                    label_y = (r["mac"] + 2) if r["mac"] >= 0 else 2
                    ax_ab.text(cum_x_ab + w / 2, label_y, r["sc_label"].replace(" ", "\n"),
                               ha="center", va="bottom", fontsize=ab_fs_bar, clip_on=False)
                    cum_x_ab += w
                ax_ab.axhline(0, color="black", linewidth=0.8)
                ax_ab.tick_params(axis="both", labelsize=ab_fs_tick)
                ax_ab.grid(axis="y", alpha=0.3)
                ax_ab.set_ylabel(r"Aggregate MAC (CAD/t CO$_2$e)", fontsize=ab_fs_axis)
                letter = _letters[letter_idx]; letter_idx += 1
                ax_ab.set_xlabel(_bold_caption_xlabel(
                    r"Cumulative Abatement Potential (Mt CO$_2$e)",
                    f"{letter}. Stage {stage} {STAGE_YEARS_MAC[stage]} (Alberta)"),
                    fontsize=ab_fs_axis)
            # Neither FigM5 (sector) nor FigM6 (province) harmonizes the
            # Current Measures / Global Net-Zero columns' y-limits: each
            # scenario's own MAC range sets its own axis with
            # sharey=False (needed across ROWS regardless, since cost
            # magnitude changes a lot stage to stage). Stretching one
            # column to match its counterpart's range would make the
            # smaller-range panel's bars unreadably short for no reason
            # tied to its own data.
        # Legend: every other group already has its name written directly
        # on its bar in every panel, so it doesn't need a legend entry too
        # — the legend here is just the no_label_groups (dropped from the
        # bars above) plus the hatching explanation, all on one line (the
        # hatch label has no internal line break, and ncol == item count).
        # FigM6 (split_alberta=True) excludes Alberta here: it has its own
        # dedicated "(Alberta)" column instead of sharing a panel/colour
        # with the other provinces, so a gold Alberta swatch in this
        # legend would be stale (pointing at a panel Alberta isn't in).
        _legend_groups = (no_label_groups - {"alberta"}) if split_alberta else no_label_groups
        legend_items = [
            mpatches.Patch(facecolor=color_map.get(g, "#888888"),
                           edgecolor="none", alpha=0.85,
                           label=(SECTOR_DISPLAY.get(g, g.title())
                                  if label_col == "sector"
                                  else ABBR_TO_PROV.get(
                                      PROVINCE_TO_ABBR_BY_UPPER.get(g.upper(), ""),
                                      g.title())))
            for g in sorted(_legend_groups)
        ]
        _has_hatched = ((agg_df["stage"].isin(stages)) & (agg_df["delta_em_total"] <= 0)
                        & (agg_df["delta_em_total"].abs() / 1e6 > 0)).any()
        if _has_hatched:
            legend_items.append(
                mpatches.Patch(facecolor="grey", edgecolor="none", alpha=0.5,
                               hatch="///", label="Hatched = electrification worsens net emissions"))
        # "outside lower center" (constrained-layout-aware) instead of a
        # manual bbox_to_anchor fraction: tight_layout's rect trick was
        # sizing the reserved suptitle/legend bands off the *original*
        # (pre-crop) figure height, which left large blank bands once
        # bbox_inches="tight" expanded the canvas to fit the wide
        # suptitle — most visible on the single-panel Stage-3 figures.
        # Small bottom padding (h_pad) below the last row's two-line
        # caption so the legend sits close without crowding against it.
        fig.get_layout_engine().set(h_pad=0.08)
        if legend_items:
            fig.legend(handles=legend_items, loc="outside lower center",
                       ncol=len(legend_items),
                       frameon=True, fontsize=16)
        plt.savefig(OUTPUT_DIR / fname, dpi=300, bbox_inches="tight")
        plt.close()
        print(f"  Saved: {fname}")

# SI version: all three stages
plot_mac_curves(sector_summary_filt, province_summary_filt, [1, 2, 3])

# ══════════════════════════════════════════════════════════════════════════════
# MOCK-UPS — MAC curve at finer granularity. Two exploratory alternatives
# for reviewing before either is adopted as a "real" numbered figure:
#   FigM7: one bar per (sector, province) combination — the finest cut the
#          existing MAC accounting already supports without changes.
#   FigM8: one bar per temperature tier (Low/Medium/High) — requires an
#          APPROXIMATION, flagged below, since mac_df's delta_cost/delta_em
#          are only tracked per facility-stage, not split out by tier.
# ══════════════════════════════════════════════════════════════════════════════

# ── FigM7 — MAC curve by sector × province ──────────────────────────────
# Exact (no approximation): same aggregate_mac() machinery as FigM5/M6,
# just grouped by both dimensions at once. Suppression (< 2 facilities per
# group) and IQR filtering both apply per (sector, province) group, matched
# to what's actually being plotted, same convention as FigM5/M6 above.
mac_df_filtered_sector_province, _n_mac_outliers_sp, _n_small_groups_sp = _iqr_filter_mac(
    mac_df, group_cols=("scenario", "stage", "sector", "province"))
sector_province_summary = aggregate_mac(
    mac_df_filtered_sector_province, ["scenario", "stage", "sector", "province"])
sector_province_summary["sector_province"] = (
    sector_province_summary["province"].str.upper() + " – "
    + sector_province_summary["sector"].map(SECTOR_DISPLAY).fillna(sector_province_summary["sector"]))
SECTOR_PROVINCE_LABEL_MAP = {
    str(row.sector_province).lower(): row.sector_province
    for row in sector_province_summary.itertuples()
}
# Colour by province (so same-province bars read as a family across the
# curve), reusing PROVINCE_COLORS_MAC; label_col is the combined field.
sector_province_summary["_color_key"] = sector_province_summary["province"].str.lower()
SECTOR_PROVINCE_COLOR_MAP = {
    str(row.sector_province).lower(): PROVINCE_COLORS_MAC.get(row.province.lower(), "#888888")
    for row in sector_province_summary.itertuples()
}
fig, axes = plt.subplots(3, 2, figsize=(24, 24), sharey=False, layout="constrained")
_figm7_letters = "abcdef"
for col_idx, (scenario, sc_label) in enumerate(
        [("Current", "Current Measures"), ("Global_Net_Zero", "Global Net-Zero")]):
    for row_idx, stage in enumerate([1, 2, 3]):
        _draw_mac_curve_ax(axes[row_idx, col_idx], sector_province_summary, scenario, stage,
                           "sector_province", SECTOR_PROVINCE_COLOR_MAP, SECTOR_PROVINCE_LABEL_MAP,
                           STAGE_YEARS_MAC[stage],
                           fs_axis=19, fs_title=21, fs_bar=13, fs_tick=17,
                           label_min_frac=0.02,
                           # Many (~30-50) narrow groups per panel here, so
                           # keep almost all labels vertical; only a
                           # genuinely super-wide bar (>25% of the panel)
                           # gets the horizontal two-line treatment.
                           narrow_frac=0.25,
                           # Cap still trims a sparse cell's outlier |MAC|
                           # off the panel's scale, but skip the
                           # triangle/value marker on top of it - with
                           # ~30-50 bars per panel already, an extra marker
                           # + number reads as clutter rather than useful
                           # detail here.
                           show_clip_indicator=False)
        letter = _figm7_letters[row_idx * 2 + col_idx]
        axes[row_idx, col_idx].set_xlabel(_bold_caption_xlabel(
            r"Cumulative Abatement Potential (Mt CO$_2$e)",
            f"{letter}. Stage {stage} {STAGE_YEARS_MAC[stage]} ({sc_label})"),
            fontsize=19)
legend_items = [mpatches.Patch(facecolor=c, edgecolor="none", alpha=0.85,
                                label=ABBR_TO_PROV.get(PROVINCE_TO_ABBR_BY_UPPER.get(p.upper(), ""), p.title()))
                for p, c in sorted({str(r.province).lower(): PROVINCE_COLORS_MAC.get(str(r.province).lower(), "#888888")
                                     for r in sector_province_summary.itertuples()}.items())]
legend_items.append(mpatches.Patch(facecolor="grey", edgecolor="none", alpha=0.5,
                     hatch="///", label="Hatched = electrification\nworsens net emissions"))
fig.legend(handles=legend_items, loc="outside lower center", ncol=min(len(legend_items), 7),
           frameon=True, fontsize=17)
plt.savefig(OUTPUT_DIR / "MOCKUP_FigM7_MAC_Curve_Sector_Province.png", dpi=200, bbox_inches="tight")
plt.close()
print("  Saved: MOCKUP_FigM7_MAC_Curve_Sector_Province.png  (mock-up, not a numbered pipeline figure)")

# ── FigM8 — MAC curve aggregated by heat-temperature tier ──────────────
# APPROXIMATION: mac_df's delta_cost_CAD/delta_em_t_CO2e are computed per
# facility-stage as a single number covering whichever tiers that stage
# includes (Stage 1 = Low, Stage 2 = Low+Medium, Stage 3 = all) — the
# underlying cost/emissions model does not keep a separate running total
# per tier. To split each facility's stage total across tiers, this uses
# each facility's OWN useful-heat PJ split across tiers (from
# _figf_heat_pj_by_tier, the same function behind FigF), restricted to the
# tiers active in that stage, and allocates delta_cost/delta_em to tiers
# in proportion to that split. This assumes cost and abatement scale
# roughly with the amount of heat in each tier — a reasonable first-order
# approximation, but NOT a tier-specific cost/efficiency model (e.g. it
# doesn't reflect that High-tier electrification is typically more
# expensive per unit of heat than Low-tier). Treat FigM8 as illustrative
# only, not a substitute for a real tier-resolved MAC calculation.
_tier_pj_by_facility = {}
for _idx_t, _row_t in sizing_df.iterrows():
    _fid_t = str(_row_t.get("facility_id", _idx_t))
    _tier_pj_by_facility[_fid_t] = _figf_heat_pj_by_tier(_row_t)

_STAGE_TIERS = STAGE_LEVELS  # shared (05_merge_reconciliation_shared_constants.py)
_tier_rows = []
for _row_m in mac_df.itertuples():
    _tiers_active = _STAGE_TIERS.get(_row_m.stage, [])
    _pj = _tier_pj_by_facility.get(_row_m.facility_id, {})
    _active_total = sum(_pj.get(t, 0.0) for t in _tiers_active)
    if _active_total <= 0:
        continue
    for _tier in _tiers_active:
        _share = _pj.get(_tier, 0.0) / _active_total
        if _share <= 0:
            continue
        _tier_rows.append({
            "scenario": _row_m.scenario, "stage": _row_m.stage, "tier": _tier,
            "facility_id": _row_m.facility_id,
            "delta_cost_CAD": _row_m.delta_cost_CAD * _share,
            "delta_em_t_CO2e": _row_m.delta_em_t_CO2e * _share,
        })
mac_df_tier = pd.DataFrame(_tier_rows)
if not mac_df_tier.empty:
    mac_df_tier["MAC_CAD_per_tCO2e"] = np.where(
        mac_df_tier["delta_em_t_CO2e"] != 0,
        mac_df_tier["delta_cost_CAD"] / mac_df_tier["delta_em_t_CO2e"], np.nan)
mac_df_tier_filtered, _n_mac_outliers_tier, _n_small_groups_tier = _iqr_filter_mac(
    mac_df_tier, group_cols=("scenario", "stage", "tier"))
tier_summary = aggregate_mac(mac_df_tier_filtered, ["scenario", "stage", "tier"])
TIER_COLORS = {"low": "#2A9D8F", "medium": "#E9C46A", "high": "#6A4C93"}
TIER_LABEL_MAP = {"low": "<200°C\n(Low)", "medium": "200–700°C\n(Medium)", "high": ">700°C\n(High)"}
fig, axes = plt.subplots(3, 2, figsize=(14, 15), sharey=False, layout="constrained")
_figm8_letters = "abcdef"
for col_idx, (scenario, sc_label) in enumerate(
        [("Current", "Current Measures"), ("Global_Net_Zero", "Global Net-Zero")]):
    for row_idx, stage in enumerate([1, 2, 3]):
        _draw_mac_curve_ax(axes[row_idx, col_idx], tier_summary, scenario, stage,
                           "tier", TIER_COLORS, TIER_LABEL_MAP, STAGE_YEARS_MAC[stage],
                           fs_axis=14, fs_title=15, fs_bar=12, fs_tick=12,
                           # Only 3 wide bars per panel here, so a
                           # negative-MAC tier's label (e.g. the
                           # ">700°C (High)" tier) sitting at its bar's
                           # bottom tip collides with the panel's own
                           # caption just underneath - put it at the top
                           # of the bar (y=0, right at the x-axis) instead.
                           top_label_for_negative=True)
        letter = _figm8_letters[row_idx * 2 + col_idx]
        axes[row_idx, col_idx].set_xlabel(_bold_caption_xlabel(
            r"Cumulative Abatement Potential (Mt CO$_2$e)",
            f"{letter}. Stage {stage} {STAGE_YEARS_MAC[stage]} ({sc_label})"),
            fontsize=14)
legend_items = [mpatches.Patch(facecolor=c, edgecolor="none", alpha=0.85,
                                label=TIER_LABEL_MAP[t].replace("\n", " "))
                for t, c in TIER_COLORS.items()]
legend_items.append(mpatches.Patch(facecolor="grey", edgecolor="none", alpha=0.5,
                     hatch="///", label="Hatched = electrification\nworsens net emissions"))
fig.legend(handles=legend_items, loc="outside lower center", ncol=len(legend_items),
           frameon=True, fontsize=11)
plt.savefig(OUTPUT_DIR / "MOCKUP_FigM8_MAC_Curve_TempTier.png", dpi=200, bbox_inches="tight")
plt.close()
print("  Saved: MOCKUP_FigM8_MAC_Curve_TempTier.png  (mock-up, approximated tier split — not a numbered pipeline figure)")

print("✓ Stage 8 complete.")

# ══════════════════════════════════════════════════════════════════════════════