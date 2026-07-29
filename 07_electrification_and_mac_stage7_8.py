"""
07_electrification_and_mac_stage7_8.py

STAGE 7 / 8 — Electrification potential by sector/province (writes
electrification_potential.xlsx; FigE electrification-potential comparison,
FigF Canadian heat demand by temperature tier), then marginal abatement cost
(MAC) calculation and figures (FigM1-M8) by facility/scenario/stage; writes
mac_results.xlsx. Also produces FigL (baseline electricity demand vs.
electrification-driven increase, by province and scenario).

CORE LOGIC: compute_facility_mac(), which combines grid emission factors,
GDP-scaled heat growth, and boiler capital/O&M costs into a single MAC value
per facility. Figures apply an IQR-based outlier filter before plotting.

This file is one stage in a 12-file pipeline (01-10, with 03/08 split into
a/b parts). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('06_lcoh_and_fossil_fuel_figures_stage5_6.py') via exec(), directly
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
#   BASE_YEAR, CA_PROVINCE_ELECTRICITY_PJ_BASE, BOILER_EFFICIENCY, DISCOUNT_RATE, MED_TEMP_CAPEX_MULTIPLIER, HIGH_TEMP_CAPEX_MULTIPLIER, LOW_PROCESS_ELEC_EFF, LOW_PROCESS_OVEN_PARAMS, MED_HIGH_ELEC_EFF, ELECTRODE_BOILER_PARAMS, ELECTRODE_EFF, FUEL_PRICE, LIFETIME, NG_BOILER_PARAMS, PJ_TO_KW, PJ_TO_MMBTU, PROCESS_HEAT_EFFICIENCY, PROVINCE_TO_ABBR_BY_UPPER, PROV_FULL_BY_GHGRP, SECTOR_DISPLAY, STEAM_DIST_EFF, TEMP_FUELS, _get_fuel_ef, _scale_cost, ca_naics_col, df, ef_cur, ef_nz, em_col, ff_all, gdp_cur, gdp_nz, gdp_scale, get_ca_fuel_price, get_grid_ef, mpatches, np, pd, plt, resolve_bp_shares, resolve_bp_shares_for_tier, sizing_df
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '06_lcoh_and_fossil_fuel_figures_stage5_6.py'

_REQUIRED_NAMES = [
    'BASE_YEAR',
    'CA_PROVINCE_ELECTRICITY_PJ_BASE',
    'BOILER_EFFICIENCY',
    'DISCOUNT_RATE',
    'MED_TEMP_CAPEX_MULTIPLIER',
    'HIGH_TEMP_CAPEX_MULTIPLIER',
    'LOW_PROCESS_ELEC_EFF',
    'MED_HIGH_ELEC_EFF',
    'ELECTRODE_BOILER_PARAMS',
    'LOW_PROCESS_OVEN_PARAMS',
    'ELECTRODE_EFF',
    'FUEL_PRICE',
    'LIFETIME',
    'NG_BOILER_PARAMS',
    'PJ_TO_KW',
    'PJ_TO_MMBTU',
    'PROCESS_HEAT_EFFICIENCY',
    'PROVINCE_TO_ABBR_BY_UPPER',
    'PROV_FULL_BY_GHGRP',
    'SECTOR_DISPLAY',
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

_EP_STAGE_LABELS = ["Stage 1\n(2030)", "Stage 2\n(2040)", "Stage 3\n(2050)"]
_EP_THIS_STUDY   = [nat_ep[f"stage{s}_elec_pct"] for s in [1, 2, 3]]
_EP_REF_STUDY    = [42, 50, 99]
_EP_REF_STUDY2   = [10, 45, 85]
_x = np.arange(len(_EP_STAGE_LABELS)); _width = 0.26
fig, ax = plt.subplots(figsize=(8, 7))
bars1 = ax.bar(_x - _width, _EP_THIS_STUDY,  _width, label="This study",         color="#1f77b4")
bars2 = ax.bar(_x,          _EP_REF_STUDY,   _width, label="Reference study",    color="#d62728")
bars3 = ax.bar(_x + _width, _EP_REF_STUDY2,  _width, label="Reference study 2",  color="#2ca02c")
for _bars in [bars1, bars2, bars3]:
    for _bar in _bars:
        _h = _bar.get_height()
        ax.text(_bar.get_x() + _bar.get_width() / 2, _h + 1.5, f"{_h:.0f}%",
                ha="center", va="bottom", fontsize=9)
ax.set_xticks(_x); ax.set_xticklabels(_EP_STAGE_LABELS, fontsize=9)
ax.set_ylabel("Electrification potential (%)", fontsize=11)
ax.tick_params(axis="y", labelsize=9)
ax.set_ylim(0, 112)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
ax.legend(frameon=False, fontsize=10)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "FigE_Electrification_Potential.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigE_Electrification_Potential.png")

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
_PJ_TO_TBTU = PJ_TO_MMBTU / 1e6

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
                        "Low": _tier_totals["Low"] * _PJ_TO_TBTU,
                        "Medium": _tier_totals["Medium"] * _PJ_TO_TBTU,
                        "High": _tier_totals["High"] * _PJ_TO_TBTU})
_figf_df = pd.DataFrame(_figf_rows).set_index("Subsector")
_figf_df["Total"] = _figf_df.sum(axis=1)
_figf_df = _figf_df.sort_values("Total", ascending=False)

_figf_export = _figf_df.reset_index().rename(columns={
    "Low": "Low_LT200C_TBtu", "Medium": "Medium_200to700C_TBtu",
    "High": "High_GT700C_TBtu", "Total": "Total_TBtu"})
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
ax.set_ylabel("Total heat energy consumed (TBtu)")
#ax.set_title("Canadian Manufacturing Sector Heat Demand Across Temperature Ranges",
             #fontsize=13, fontweight="bold")
ax.grid(axis="y", alpha=0.3)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
ax.legend(frameon=True, edgecolor="black", facecolor="white", framealpha=1, loc="upper right")
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "FigF_CA_Heat_Demand_by_Temperature.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigF_CA_Heat_Demand_by_Temperature.png")
print("✓ Stage 7 complete.")

# ══════════════════════════════════════════════════════════════════════════════
# STAGE 8 – MARGINAL ABATEMENT COST
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STAGE 8 – Marginal Abatement Cost")
print("=" * 70)

def _pv_annuity_factor(rate, lifetime):
    return sum(1.0 / (1.0 + rate) ** t for t in range(1, lifetime + 1))

def compute_facility_mac(sizing_df, ef_cur, ef_nz, gdp_cur, gdp_nz):
    pv_factor = _pv_annuity_factor(DISCOUNT_RATE, LIFETIME)
    # Cumulative stage definition: Stage 1 = Low only, Stage 2 = Low+Medium,
    # Stage 3 = Low+Medium+High. Each heat type keeps its own electrical
    # efficiency: BOILER-share heat (any tier) -> ELECTRODE_EFF; Low-tier
    # PROCESS-share heat -> LOW_PROCESS_ELEC_EFF; Medium/High-tier PROCESS-
    # share heat -> MED_HIGH_ELEC_EFF (applied inline below via elec_pj_
    # boiler/elec_pj_low_process/elec_pj_process), since a cumulative stage
    # can contain a mix of all three.
    STAGE_DEF = {
        1: {"levels": ["Low"],                    "year": 2030},
        2: {"levels": ["Low", "Medium"],          "year": 2040},
        3: {"levels": ["Low", "Medium", "High"],  "year": 2050},
    }
    rows = []
    for sc_key, (ef_df, gdp) in {"Current": (ef_cur, gdp_cur),
                                   "Canada_Net_Zero": (ef_nz, gdp_nz)}.items():
        for sn, sdef in STAGE_DEF.items():
            yr        = sdef["year"]
            hyr       = yr
            levels    = sdef["levels"]
            ng_yr     = yr
            elec_yr   = yr
            scale_hyr = gdp_scale(gdp, BASE_YEAR, hyr)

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
                    pj = float(row.get(f"{fuel}_{level}", 0) or 0) * scale_hyr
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
                # the stage's total elec_pj.
                level_boiler_pj  = {}
                level_process_pj = {}
                for level in levels:
                    b_tot = p_tot = 0.0
                    for fuel in TEMP_FUELS:
                        b, p = _mac_bp_split(fuel, level)
                        b_tot += b; p_tot += p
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
                boiler_true_pj    = boiler_low_pj + boiler_med_pj + boiler_high_pj
                medhigh_bucket_pj = med_process_pj + high_process_pj
                boiler_low_cap_kw   = boiler_low_pj     * PJ_TO_KW
                boiler_med_cap_kw   = boiler_med_pj     * PJ_TO_KW
                boiler_high_cap_kw  = boiler_high_pj    * PJ_TO_KW
                low_process_cap_kw  = low_process_pj    * PJ_TO_KW
                med_cap_kw          = med_process_pj    * PJ_TO_KW
                high_cap_kw         = high_process_pj   * PJ_TO_KW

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
                                 + MED_TEMP_CAPEX_MULTIPLIER  * eb_cap_boiler_med
                                 + HIGH_TEMP_CAPEX_MULTIPLIER * eb_cap_boiler_high)
                eb_om_boiler  = eb_om_boiler_low + eb_om_boiler_med + eb_om_boiler_high

                # Low-tier PROCESS-share heat is sized/costed separately from
                # true boiler-share heat: baseline stays on NG_BOILER_PARAMS
                # (no dedicated NG-dryer/oven cost curve is used here) but now
                # at its own, correctly-disaggregated capacity rather than
                # bundled into the (much larger) true-boiler capacity;
                # electrified side uses LOW_PROCESS_OVEN_PARAMS (Table A9
                # electric resistance oven), not the electrode-boiler curve.
                ng_cap_low_process, ng_om_low_process = _scale_cost(NG_BOILER_PARAMS, low_process_cap_kw)
                ov_cap_low_process, ov_om_low_process = _scale_cost(LOW_PROCESS_OVEN_PARAMS, low_process_cap_kw)

                ng_cap_med_base,  ng_om_med_base  = _scale_cost(NG_BOILER_PARAMS, med_cap_kw)
                ng_cap_high_base, ng_om_high_base = _scale_cost(NG_BOILER_PARAMS, high_cap_kw)
                eb_proxy_cap_med,  eb_proxy_om_med  = _scale_cost(ELECTRODE_BOILER_PARAMS, med_cap_kw)
                eb_proxy_cap_high, eb_proxy_om_high = _scale_cost(ELECTRODE_BOILER_PARAMS, high_cap_kw)
                ng_medhigh_cap = (MED_TEMP_CAPEX_MULTIPLIER  * ng_cap_med_base
                                 + HIGH_TEMP_CAPEX_MULTIPLIER * ng_cap_high_base)
                ng_medhigh_om  = ng_om_med_base + ng_om_high_base
                medhigh_cap = (MED_TEMP_CAPEX_MULTIPLIER  * eb_proxy_cap_med
                              + HIGH_TEMP_CAPEX_MULTIPLIER * eb_proxy_cap_high)
                medhigh_om  = eb_proxy_om_med + eb_proxy_om_high

                ng_cap = ng_cap_boiler + ng_cap_low_process + ng_medhigh_cap
                ng_om  = ng_om_boiler + ng_om_low_process + ng_medhigh_om
                eb_cap = eb_cap_boiler + ov_cap_low_process + medhigh_cap
                eb_om  = eb_om_boiler + ov_om_low_process + medhigh_om

                # ── Price-escalated fuel and electricity costs ──────────
                ng_price_escalated   = get_ca_fuel_price(prov_upper, "Natural_Gas",  sc_key, ng_yr)
                elec_price_escalated = get_ca_fuel_price(prov_upper, "Electricity",  sc_key, elec_yr)

                # Baseline NG fuel input uses the efficiency that matches
                # each heat type: TRUE boiler heat is back-calculated through
                # boiler efficiency + steam-distribution loss; ALL
                # direct-fired process heat (including the Low-tier share)
                # goes through PROCESS_HEAT_EFFICIENCY with no distribution
                # loss, since direct-fired units don't feed a steam network.
                process_total_pj   = low_process_pj + medhigh_bucket_pj
                ng_fuel_pj_boiler  = (boiler_true_pj
                                      / (BOILER_EFFICIENCY["Natural Gas"] * STEAM_DIST_EFF)
                                      if boiler_true_pj > 0 else 0.0)
                ng_fuel_pj_process = (process_total_pj / PROCESS_HEAT_EFFICIENCY
                                      if process_total_pj > 0 else 0.0)
                ng_fuel_pj   = ng_fuel_pj_boiler + ng_fuel_pj_process
                ng_fuel_cost = ng_fuel_pj * PJ_TO_MMBTU * ng_price_escalated
                ng_opex_yr   = ng_fuel_cost + ng_om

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
                elec_pj_boiler       = (boiler_true_pj / (ELECTRODE_EFF * STEAM_DIST_EFF)
                                        if boiler_true_pj > 0 else 0.0)
                elec_pj_low_process  = (low_process_pj / LOW_PROCESS_ELEC_EFF
                                        if low_process_pj > 0 else 0.0)
                elec_pj_process      = (medhigh_bucket_pj / MED_HIGH_ELEC_EFF
                                        if medhigh_bucket_pj > 0 else 0.0)
                elec_pj      = elec_pj_boiler + elec_pj_low_process + elec_pj_process
                elec_cost    = elec_pj * PJ_TO_MMBTU * elec_price_escalated
                eb_opex_yr   = elec_cost + eb_om

                delta_cost   = ((eb_cap + eb_opex_yr * pv_factor)
                                - (ng_cap + ng_opex_yr * pv_factor))

                baseline_em_yr = sum(
                    float(row.get(f"{fuel}_{level}", 0) or 0) * scale_hyr
                    * _get_fuel_ef(fuel, province)
                    for level in levels for fuel in TEMP_FUELS)

                ef_grid   = get_grid_ef(ef_df, yr,
                                        province_full=PROV_FULL_BY_GHGRP.get(prov_upper, prov_upper))
                elec_kwh  = elec_pj * 1e15 / 3.6e6
                adv_em_yr = elec_kwh * ef_grid * 1e-3
                delta_em  = (baseline_em_yr - adv_em_yr) * LIFETIME
                mac        = np.nan if delta_em == 0 else delta_cost / delta_em

                rows.append({
                    "scenario": sc_key, "stage": sn, "stage_year": yr,
                    "facility_id": str(row.get("facility_id", idx)),
                    "province": province, "sector": str(row.get("sector", "")),
                    "capacity_kw":            round(capacity_kw, 2),
                    "useful_heat_pj":         round(useful_heat_pj, 6),
                    "ng_price_CAD_MMBtu":     round(ng_price_escalated, 4),
                    "elec_price_CAD_MMBtu":   round(elec_price_escalated, 4),
                    "ng_price_ratio":         round(ng_price_escalated / FUEL_PRICE[prov_upper]["Natural_Gas"], 4),
                    "elec_price_ratio":       round(elec_price_escalated / FUEL_PRICE[prov_upper]["Electricity"], 4),
                    "delta_cost_CAD":         round(delta_cost, 2),
                    "baseline_em_t_yr":       round(baseline_em_yr, 4),
                    "adv_em_t_yr":            round(adv_em_yr, 4),
                    "delta_em_t_CO2e":        round(delta_em, 4),
                    "MAC_CAD_per_tCO2e":      round(mac, 4) if not np.isnan(mac) else np.nan,
                    "ef_grid_kg_per_kWh":     round(ef_grid, 6),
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

def flag_large_negative_macs(mac_df, mac_col, label, threshold=-100):
    big_neg = mac_df[mac_df[mac_col] < threshold]
    if not big_neg.empty:
        print(f"  ⚠ {label}: {len(big_neg)} facility-stage rows with {mac_col} < {threshold}")
        print(f"    Range: {big_neg[mac_col].min():.1f} to {big_neg[mac_col].max():.1f}")

def _quadrant_breakdown(mac_df, group_cols):
    """Facility-count/share breakdown of the four (delta_cost, delta_em) sign
    combinations within each group. Only the 'cost up, em up (abated)'
    quadrant is a normal, comparable abatement-cost figure; the other three
    mix into a MAC ratio whose sign does not mean what it normally means
    (see FigM2/M3/M4 hatching, and FigM7/M8's existing hatch convention)."""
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

sector_summary   = aggregate_mac(mac_df, ["scenario", "stage", "sector"])
province_summary = aggregate_mac(mac_df, ["scenario", "stage", "province"])
with pd.ExcelWriter(OUTPUT_DIR / "mac_results.xlsx", engine="openpyxl") as xw:
    mac_df.to_excel(xw, sheet_name="Facility_MAC", index=False)
    sector_summary.to_excel(xw, sheet_name="Sector_MAC", index=False)
    province_summary.to_excel(xw, sheet_name="Province_MAC", index=False)
    quadrant_by_province.to_excel(xw, sheet_name="Quadrant_by_Province", index=False)
    quadrant_by_sector.to_excel(xw, sheet_name="Quadrant_by_Sector", index=False)
print("  Saved: mac_results.xlsx (incl. Quadrant_by_Province / Quadrant_by_Sector diagnostic sheets)")

# ── MAC constants and shared helpers ─────────────────────────────────────────
plt.rcParams.update({
    "font.size": 11, "axes.titlesize": 12, "axes.labelsize": 11,
    "xtick.labelsize": 10, "ytick.labelsize": 10, "legend.fontsize": 12,})
SUBSECTOR_ORDER_MAC = ["Pulp & Paper","Smelting & Refining","Other Manufacturing",
                        "Chemicals","Iron and Steel","Cement"]
PROVINCE_ORDER_MAC  = ["AB", "BC", "MB", "ON", "QC", "SK"]
LABEL_WRAP_MAC = {"Smelting & Refining": "Smelting & Refining",
                  "Other Manufacturing": "Other Manufacturing",
                  "Iron and Steel": "Iron & Steel"}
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

def _iqr_filter_mac(df, mac_col="MAC_CAD_per_tCO2e", group_cols=("scenario","stage")):
    """Remove facility rows whose MAC falls outside 1.5×IQR within each
    (scenario, stage) group.  Only affects plotting and re-aggregation —
    the full unfiltered Facility_MAC sheet in mac_results.xlsx is unchanged.
    Returns the filtered DataFrame and a count of removed rows."""
    out, n_removed = [], 0
    for keys, grp in df.groupby(list(group_cols)):
        m = grp[mac_col].dropna()
        if len(m) < 4:
            out.append(grp); continue
        q1, q3 = m.quantile(0.25), m.quantile(0.75)
        iqr = q3 - q1
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        mask = grp[mac_col].isna() | ((grp[mac_col] >= lo) & (grp[mac_col] <= hi))
        n_removed += (~mask).sum()
        out.append(grp[mask])
    filtered = pd.concat(out, ignore_index=True)
    return filtered, n_removed

# Re-aggregate using IQR-filtered facility data for bar charts, boxplots, and
# MAC curves. The raw aggregates (sector_summary / province_summary) are still
# saved to mac_results.xlsx; filtered versions are for plotting only.
#
# IMPORTANT: the IQR fences are computed WITHIN the same grouping that each
# figure actually plots by. Filtering on (scenario, stage) alone and then
# slicing that pooled-filtered data into per-sector or per-province boxes
# causes a mismatch: a facility can be a legitimate outlier for its own
# sector/province (skewing that group's mean past its own box) while not
# being extreme enough to trip the fences of the pooled, Canada-wide
# distribution. Using matching group_cols for the filter and the plot avoids
# that mismatch — each box's mean should now fall inside or much closer to
# its own IQR box.
mac_df_filtered_sector, _n_mac_outliers_sector = _iqr_filter_mac(
    mac_df, group_cols=("scenario", "stage", "sector"))
mac_df_filtered_province, _n_mac_outliers_province = _iqr_filter_mac(
    mac_df, group_cols=("scenario", "stage", "province"))
print(f"  MAC IQR filter (sector-matched):   removed {_n_mac_outliers_sector} "
      f"facility-stage rows ({100*_n_mac_outliers_sector/max(len(mac_df),1):.1f}%) before plotting.")
print(f"  MAC IQR filter (province-matched): removed {_n_mac_outliers_province} "
      f"facility-stage rows ({100*_n_mac_outliers_province/max(len(mac_df),1):.1f}%) before plotting.")
sector_summary_filt   = aggregate_mac(mac_df_filtered_sector,   ["scenario","stage","sector"])
province_summary_filt = aggregate_mac(mac_df_filtered_province, ["scenario","stage","province"])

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
        offsets[("Canada_Net_Zero", stage)] = start_nz  + bar_w * (j + 0.5)
    return offsets

STAGE_YEARS_MAC = {1: 2030, 2: 2040, 3: 2050}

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
    x = np.arange(len(order))
    for scenario in ["Current","Canada_Net_Zero"]:
        for stage in stages:
            sub  = tmp[(tmp["scenario"]==scenario) & (tmp["stage"]==stage)]
            sub_idx = sub.set_index("Subsector").reindex(order)
            vals = sub_idx["MAC_CAD_per_tCO2e"]
            neg_abatement = sub_idx["delta_em_total"] < 0
            color = CURRENT_STAGE_COLORS[stage] if scenario=="Current" else NZ_STAGE_COLORS[stage]
            bars = ax.bar(x+offsets[(scenario,stage)], vals.values, width=bar_w,
                   color=color, edgecolor="black", linewidth=0.8)
            # Hatch bars whose group-level MAC is driven by a net *increase*
            # in emissions (delta_em_total < 0) — same convention as the
            # FigM7/M8 waterfall curves. These MAC values do not represent
            # cost-per-tonne-abated; the sign is not comparable to a normal
            # abatement-cost bar.
            for bar_patch, is_neg in zip(bars, neg_abatement.values):
                if is_neg:
                    bar_patch.set_hatch("///")
    ax.set_xticks(x); ax.set_xticklabels(order)
    ax.set_ylabel(r"MAC (CAD/t CO$_2$e)")
    ax.grid(axis="y", alpha=0.3)
    ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
    legend_items_m1 = _mac_legend_items(stages) + [
        mpatches.Patch(facecolor="white", edgecolor="black", hatch="///",
                       label="Hatched = net emissions\nincrease (not real abatement)")]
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
    # right. A "different y-axis scale" note on the outlier panel keeps the
    # two panels from being mis-read as directly comparable at a glance.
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
        x = np.arange(len(order))
        for scenario in ["Current","Canada_Net_Zero"]:
            for stage in stages:
                sub  = tmp[(tmp["scenario"]==scenario) & (tmp["stage"]==stage)]
                sub_idx = sub.set_index("Province").reindex(order)
                vals = sub_idx["MAC_CAD_per_tCO2e"]
                neg_abatement = sub_idx["delta_em_total"] < 0
                color = CURRENT_STAGE_COLORS[stage] if scenario=="Current" else NZ_STAGE_COLORS[stage]
                bars = panel_ax.bar(x+offsets[(scenario,stage)], vals.values, width=bar_w,
                       color=color, edgecolor="black", linewidth=0.8)
                for bar_patch, is_neg in zip(bars, neg_abatement.values):
                    if is_neg:
                        bar_patch.set_hatch("///")
        panel_ax.set_xticks(x); panel_ax.set_xticklabels(order)
        panel_ax.grid(axis="y", alpha=0.3)
        panel_ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
    if order_outlier:
        ax_out.set_ylabel(r"MAC (CAD/t CO$_2$e)")
        ax_out.set_title(", ".join(order_outlier) + "\n(note different y-axis scale)", fontsize=10)
    ax.set_ylabel(r"MAC (CAD/t CO$_2$e)")
    legend_items_m2 = _mac_legend_items(stages) + [
        mpatches.Patch(facecolor="white", edgecolor="black", hatch="///",
                       label="Hatched = net emissions\nincrease (not real abatement)")]
    ax.legend(handles=legend_items_m2, ncol=2, frameon=True, loc="upper left")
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
    was only "normal" relative to the pooled national distribution.
    stages: list of stage numbers to include (e.g. [1,2,3] for the SI
    version, [3] for the paper's Stage-3/complete-electrification version)."""
    stage_palette = {1: "#9ecae1", 2: "#4C72B0", 3: "#084594"}
    box_w   = 0.55 / len(stages)
    spacing = box_w * 1.22
    stage_offset = {s: (i - (len(stages) - 1) / 2) * spacing for i, s in enumerate(stages)}
    # ── M3: by Subsector, M4: by Province ────────────────────────────────
    for group_col, order_list, fname, group_title, mac_df_filtered in [
        ("sector",   SUBSECTOR_ORDER_MAC, fname_m3, "Subsector", mac_df_filtered_sector),
        ("province", PROVINCE_ORDER_MAC,  fname_m4, "Province",  mac_df_filtered_province),
    ]:
        fig, axes = plt.subplots(1, 2, figsize=(18, 7), sharey=False, layout="constrained")
        for ax, scenario, sc_label in zip(
            axes,
            ["Current", "Canada_Net_Zero"],
            ["Current Measures", "Canada Net-Zero"],
        ):
            sub = mac_df_filtered[mac_df_filtered["scenario"] == scenario].copy()
            if group_col == "sector":
                sub["_grp"] = sub["sector"].map(SECTOR_DISPLAY).fillna(sub["sector"]).replace(LABEL_WRAP_MAC)
                x_order = [LABEL_WRAP_MAC.get(s, s) for s in SUBSECTOR_ORDER_MAC]
            else:
                sub["_grp"] = sub["province"].map(PROVINCE_TO_ABBR_BY_UPPER).fillna(sub["province"])
                x_order = PROVINCE_ORDER_MAC
            # One box per (group × stage), colour-coded by stage
            for stage in stages:
                s_sub = sub[sub["stage"] == stage].copy()
                present_groups = [g for g in x_order if g in s_sub["_grp"].values]
                positions = [x_order.index(g) + stage_offset[stage] for g in present_groups]
                grp_data  = [s_sub.loc[s_sub["_grp"] == g, "MAC_CAD_per_tCO2e"].dropna().values
                             for g in present_groups]
                # Fraction of facilities in each box where electrification
                # increases net emissions (delta_em_t_CO2e < 0). These
                # facility MACs are mixed into the box unchanged (the box
                # itself is not split), but boxes dominated by such
                # facilities are hatched, and boxes with a smaller
                # perverse minority get a warning marker, so a reader
                # isn't misled by sign alone the way FigM2 already flags
                # this at the aggregate level.
                pct_perverse = [
                    (s_sub.loc[s_sub["_grp"] == g, "delta_em_t_CO2e"] < 0).mean()
                    for g in present_groups
                ]
                keep = [len(d) > 0 for d in grp_data]
                grp_data  = [d for d, k in zip(grp_data, keep) if k]
                positions = [p for p, k in zip(positions, keep) if k]
                pct_perverse = [p for p, k in zip(pct_perverse, keep) if k]
                bp = ax.boxplot(
                    grp_data,
                    positions=positions,
                    widths=box_w, patch_artist=True, showfliers=False,
                    showmeans=True,
                    meanprops={"marker":"D","markerfacecolor":"gold",
                               "markeredgecolor":"black","markersize":6},
                    medianprops={"color":"white","linewidth":1.5},
                    boxprops={"facecolor":stage_palette[stage],"alpha":0.85},
                    whiskerprops={"color":"black"},
                    capprops={"color":"black"},
                )
                for box_patch, pos, pct, data in zip(bp["boxes"], positions, pct_perverse, grp_data):
                    if pct >= 0.5:
                        box_patch.set_hatch("///")
                    elif pct > 0:
                        y_marker = data.max() + 0.06 * (data.max() - data.min() + 1e-9)
                        ax.plot(pos, y_marker, marker="v", color="red",
                                markersize=6, clip_on=False, zorder=5)
            ax.set_xticks(range(len(x_order)))
            ax.set_xticklabels(x_order, rotation=0, ha="center")
            ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
            ax.set_ylabel(r"Facility MAC (CAD/t CO$_2$e)")
            ax.set_title(sc_label, fontsize=12, fontweight="bold")
            ax.grid(axis="y", alpha=0.3)
        stage_legend = [
            mpatches.Patch(facecolor=stage_palette[s], edgecolor="black",
                           label=f"Stage {s} ({STAGE_YEARS_MAC[s]})")
            for s in stages
        ] + [
            mpatches.Patch(facecolor="white", edgecolor="black", hatch="///",
                           label="Hatched = majority of facilities\nhave net emissions increase"),
            plt.Line2D([0],[0], marker="v", color="red", linestyle="None", markersize=6,
                       label="Red marker = some facilities\n(<50%) have net emissions increase"),
        ]
        # "outside upper center" (constrained-layout-aware) instead of a
        # manual bbox_to_anchor fraction — tight_layout's rect trick sized
        # the reserved suptitle/legend band off the figure's pre-crop
        # height, leaving a large blank band once bbox_inches="tight"
        # expanded the canvas (worst on the single-panel Stage-3 figures).
        fig.legend(handles=stage_legend, loc="outside upper center", ncol=3,
                   frameon=True, fontsize=9)
        plt.savefig(OUTPUT_DIR / fname, dpi=300, bbox_inches="tight")
        plt.close(); print(f"  Saved: {fname}")

# SI version: all three stages
plot_mac_boxplots(mac_df_filtered_sector, mac_df_filtered_province, [1, 2, 3],
                   "FigM3_MAC_Boxplot_Subsector.png", "FigM4_MAC_Boxplot_Province.png")

def _draw_mac_curve_ax(ax, agg_df, scenario, stage, label_col,
                         color_map, label_map, stage_year):
    """Draw one MAC curve subplot onto ax.
    agg_df: aggregated DataFrame with delta_cost_total, delta_em_total,
            MAC_CAD_per_tCO2e columns.  label_col: 'sector' or 'province'.
    Rectangles sorted cheapest→most expensive left to right.
    Groups where electrification worsens net emissions (delta_em_total <= 0)
    are plotted below zero with a hatched pattern so the direction is clear.
    Width = aggregate lifetime abatement potential (Mt CO2e, absolute value).
    Height = |MAC|.  Negative-abatement bars are hatched and labelled.
    """
    sub = agg_df[
        (agg_df["scenario"] == scenario) &
        (agg_df["stage"]    == stage)
    ].dropna(subset=["MAC_CAD_per_tCO2e", "delta_em_total"]).copy()
    # Abatement width = |lifetime abatement in Mt CO2e|
    sub["abatement_Mt"] = sub["delta_em_total"].abs() / 1e6
    sub = sub[sub["abatement_Mt"] > 0].sort_values("MAC_CAD_per_tCO2e").reset_index(drop=True)
    ax.set_xlabel(r"Cumulative Abatement Potential (Mt CO$_2$e)", fontsize=10)
    ax.set_ylabel(r"Aggregated MAC (CAD/t CO$_2$e)", fontsize=10)
    ax.set_title(f"Stage {stage} ({stage_year})", fontsize=11, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)
    if sub.empty:
        return
    total_w = sub["abatement_Mt"].sum()
    cum_x = 0.0
    for _, row in sub.iterrows():
        w   = row["abatement_Mt"]
        mac = row["MAC_CAD_per_tCO2e"]
        lbl = str(row.get(label_col, "")).lower()
        col = color_map.get(lbl, "#888888")
        negative_abatement = row["delta_em_total"] < 0
        bottom = min(0.0, mac)
        height = abs(mac)
        hatch  = "///" if negative_abatement else None
        ax.bar(cum_x + w / 2, height, width=w * 0.97, bottom=bottom,
               color=col, edgecolor="white", linewidth=0.4,
               alpha=0.85, hatch=hatch)
        # Label each bar with its display name. Rotate to vertical when the
        # bar is narrow *relative to the plot's total width* (not an
        # absolute Mt cutoff, which never triggered at real data scales) so
        # adjacent narrow bars with similar MAC (e.g. "Smelting & Refining"
        # next to "Iron & Steel") get slim vertical labels instead of
        # colliding horizontal ones. IMPORTANT: the multi-line ("\n"-wrapped)
        # label is only safe when horizontal — rotating a two-line block
        # 90° turns its line-stacking direction sideways, which is what was
        # producing the overlap even after adding rotation. Rotated labels
        # must stay single-line.
        narrow = w < 0.05 * total_w
        if narrow:
            display = label_map.get(lbl, lbl.upper() if label_col == "province"
                                    else SECTOR_DISPLAY.get(lbl, lbl))
        else:
            display = label_map.get(lbl, lbl.upper() if label_col == "province"
                                    else SECTOR_DISPLAY.get(lbl, lbl).replace(" ", "\n"))
        ax.text(cum_x + w / 2, mac + (2 if mac >= 0 else -4),
                display, ha="center", va="bottom" if mac >= 0 else "top",
                fontsize=7.5, rotation=90 if narrow else 0, clip_on=False)
        cum_x += w
    # Bars already span the full data range contiguously — drop matplotlib's
    # default ~5% autoscale margin so there's no blank strip before the
    # first bar or after the last one.
    ax.set_xlim(0, cum_x)
    ax.margins(x=0)
    ax.axhline(0, color="black", linewidth=0.9, linestyle="--", alpha=0.6)

def plot_mac_curves(sector_summary_filt, province_summary_filt, stages,
                     fname_suffix="", title_suffix=""):
    """M5/M6: sector MAC curves; M7/M8: province MAC curves.
    Each rectangle represents one aggregated group (sector or province).
    Width = IQR-filtered aggregate lifetime abatement (Mt CO2e).
    Height = IQR-filtered aggregate MAC (CAD/t CO2e).
    Sorted cheapest to most expensive left to right.
    Hatching marks groups where electrification worsens net emissions.
    Two figures per grouping (one per scenario), one subplot per stage in `stages`.
    stages: list of stage numbers to include (e.g. [1,2,3] for the SI
    version, [3] for the paper's Stage-3/complete-electrification version).
    """
    PROVINCE_COLORS_MAC = {
        "alberta":          "#E69F00",
        "british columbia": "#56B4E9",
        "manitoba":         "#009E73",
        "ontario":          "#0072B2",
        "quebec":           "#D55E00",
        "saskatchewan":     "#CC79A7",
    }
    PROVINCE_LABEL_MAP = {p.lower(): abbr for p, abbr in {
        "alberta":"AB","british columbia":"BC","manitoba":"MB",
        "ontario":"ON","quebec":"QC","saskatchewan":"SK"}.items()}
    SECTOR_LABEL_MAP = {k: v.replace(" & ", "\n& ")
                        for k, v in SECTOR_DISPLAY.items()}

    configs = [
        # (agg_df,              label_col,  color_map,           label_map,         fnames)
        (sector_summary_filt,   "sector",   SECTOR_COLORS_MAC,   SECTOR_LABEL_MAP,
         (f"FigM5{fname_suffix}_MAC_Curve_Sector_Current.png",
          f"FigM6{fname_suffix}_MAC_Curve_Sector_NetZero.png"),
         "By Subsector"),
        (province_summary_filt, "province", PROVINCE_COLORS_MAC, PROVINCE_LABEL_MAP,
         (f"FigM7{fname_suffix}_MAC_Curve_Province_Current.png",
          f"FigM8{fname_suffix}_MAC_Curve_Province_NetZero.png"),
         "By Province"),
    ]
    for agg_df, label_col, color_map, label_map, (fname_cur, fname_nz), grouping in configs:
        for scenario, sc_label, fname in [
            ("Current",         "Current Measures", fname_cur),
            ("Canada_Net_Zero", "Canada Net-Zero",  fname_nz),
        ]:
            n = len(stages)
            fig, axes = plt.subplots(1, n, figsize=(20 * n / 3, 7), sharey=False,
                                      layout="constrained")
            axes = np.atleast_1d(axes)
            for ax, stage in zip(axes, stages):
                _draw_mac_curve_ax(ax, agg_df, scenario, stage,
                                   label_col, color_map, label_map, STAGE_YEARS_MAC[stage])
            # Legend: one patch per group
            groups = agg_df[label_col].dropna().unique()
            legend_items = [
                mpatches.Patch(facecolor=color_map.get(str(g).lower(), "#888888"),
                               edgecolor="none", alpha=0.85,
                               label=(SECTOR_DISPLAY.get(str(g).lower(), str(g))
                                      if label_col == "sector"
                                      else PROVINCE_TO_ABBR_BY_UPPER.get(
                                          str(g).upper(), str(g))))
                for g in sorted(groups, key=lambda g: str(g).lower())
            ]
            # Add hatching note
            legend_items.append(
                mpatches.Patch(facecolor="grey", edgecolor="none", alpha=0.5,
                               hatch="///", label="Hatched = electrification\nworsens net emissions"))
            # "outside lower center" (constrained-layout-aware) instead of a
            # manual bbox_to_anchor fraction: tight_layout's rect trick was
            # sizing the reserved suptitle/legend bands off the *original*
            # (pre-crop) figure height, which left large blank bands once
            # bbox_inches="tight" expanded the canvas to fit the wide
            # suptitle — most visible on the single-panel Stage-3 figures.
            fig.legend(handles=legend_items, loc="outside lower center",
                       ncol=min(len(legend_items), 7),
                       frameon=True, fontsize=9)
            plt.savefig(OUTPUT_DIR / fname, dpi=300, bbox_inches="tight")
            plt.close()
            print(f"  Saved: {fname}")

# SI version: all three stages
plot_mac_curves(sector_summary_filt, province_summary_filt, [1, 2, 3])
print("✓ Stage 8 complete.")

# ══════════════════════════════════════════════════════════════════════════════
# Fig L — Baseline (GDP-scaled) electricity demand vs. projected increase,
# by province and scenario.
# ══════════════════════════════════════════════════════════════════════════════
# "Baseline" = each facility's current (BASE_YEAR) electricity draw, scaled
# forward with the same GDP path used for facility heat growth elsewhere in
# the pipeline (gdp_cur / gdp_nz via the same ratio as gdp_scale()) — i.e.
# what provincial industrial electricity demand would be from GDP-driven
# growth alone, with no electrification. "Increase" = the Stage 1/2/3
# electrification-driven increase already computed in ff_all (06). Stacking
# the two shows how much of future demand is just economic growth of
# existing consumption vs. the incremental load added by electrifying
# industrial heat.
_FIGL_STAGE_YEAR = {1: 2030, 2: 2040, 3: 2050}
_FIGL_YEAR_STAGE = {v: k for k, v in _FIGL_STAGE_YEAR.items()}
_PROV_ORDER_L = PROVINCE_ORDER_MAC
# Full province names on the x-axis (BC alone is long enough relative to the
# others that it's put on two lines — "British" / "Columbia" — so it doesn't
# force extra width onto every other province's tick label); matches the
# same treatment used in Fig_ElecIncrease_Province.
_FIGL_PROV_XLABELS = ["British\nColumbia" if p == "BC" else ABBR_TO_PROV.get(p, p)
                       for p in _PROV_ORDER_L]
_figl_years   = [BASE_YEAR] + list(_FIGL_STAGE_YEAR.values())

def _figl_baseline_by_province(gdp, year):
    if year not in gdp.index:
        return pd.Series(dtype=float)
    scale = float(gdp.loc[year]) / float(gdp.loc[BASE_YEAR])
    # CA_PROVINCE_ELECTRICITY_PJ_BASE (Stage 3, 04_canada_only_model_stage3.py)
    # holds each province's CA_YEAR (== BASE_YEAR) electricity use in PJ,
    # read directly from the aggregate workbooks' "Electricity" row. The
    # facility-level sizing_df["Electricity"] column is always 0 (GHGRP/
    # US-proxy data has no facility-level electricity-for-heat field — see
    # the comment where sizing_df["Electricity"] is defaulted, in
    # 05_merge_reconciliation_shared_constants.py), so it's not usable here.
    base_by_abbr = pd.Series({
        PROVINCE_TO_ABBR_BY_UPPER.get(p, p): v
        for p, v in CA_PROVINCE_ELECTRICITY_PJ_BASE.items()
    })
    return base_by_abbr * scale

def _figl_increase_by_province(scenario, year):
    stage = _FIGL_YEAR_STAGE.get(year)
    if stage is None:
        return pd.Series(dtype=float)
    sub = ff_all[(ff_all["scenario"] == scenario) & (ff_all["year"] == year)].copy()
    if sub.empty:
        return pd.Series(dtype=float)
    sub["Province"] = sub["province"].astype(str).str.strip().str.upper().map(PROVINCE_TO_ABBR_BY_UPPER)
    return sub.groupby("Province")[f"Stage{stage}_Elec_Increase_PJ"].sum()

_FIGL_BASE_COLOR = "#b0b0b0"
_FIGL_INC_COLORS = {"Current": CURRENT_STAGE_COLORS, "Canada_Net_Zero": NZ_STAGE_COLORS}

fig, axes = plt.subplots(1, 2, figsize=(16, 7), sharey=False)
_figl_export_rows = []
for ax_l, (scenario_l, gdp_l, title_l) in zip(
        axes, [("Current", gdp_cur, "Current Measures"),
               ("Canada_Net_Zero", gdp_nz, "Canada Net-Zero")]):
    n_yr  = len(_figl_years)
    w_l   = 0.85 / n_yr
    x_l   = np.arange(len(_PROV_ORDER_L))
    for j, year_l in enumerate(_figl_years):
        base_s = _figl_baseline_by_province(gdp_l, year_l).reindex(_PROV_ORDER_L).fillna(0.0) / 3.6
        inc_s  = _figl_increase_by_province(scenario_l, year_l).reindex(_PROV_ORDER_L).fillna(0.0) / 3.6
        stage_l = _FIGL_YEAR_STAGE.get(year_l)
        for prov_l in _PROV_ORDER_L:
            _figl_export_rows.append({
                "scenario": scenario_l, "province": prov_l, "year": year_l,
                "stage": stage_l if stage_l is not None else 0,
                "baseline_electricity_TWh": round(base_s[prov_l], 4),
                "electrification_increase_TWh": round(inc_s[prov_l], 4),
                "total_electricity_TWh": round(base_s[prov_l] + inc_s[prov_l], 4),
            })
        xpos   = x_l + (j - (n_yr - 1) / 2) * w_l
        ax_l.bar(xpos, base_s.values, w_l * 0.92, color=_FIGL_BASE_COLOR,
                 edgecolor="black", linewidth=0.5,
                 label="Baseline demand (GDP-scaled)" if j == 0 else None)
        if stage_l is not None:
            inc_color = _FIGL_INC_COLORS[scenario_l][stage_l]
            ax_l.bar(xpos, inc_s.values, w_l * 0.92, bottom=base_s.values,
                     color=inc_color, edgecolor="black", linewidth=0.5,
                     label=f"+ Electrification increase (Stage {stage_l}, {year_l})")
    ax_l.set_xticks(x_l)
    ax_l.set_xticklabels(_FIGL_PROV_XLABELS, fontsize=9)
    ax_l.set_ylabel("Electricity demand (TWh / yr)")
    ax_l.set_title(title_l, fontsize=12, fontweight="bold")
    ax_l.grid(axis="y", alpha=0.3)
    ax_l.spines["top"].set_visible(False); ax_l.spines["right"].set_visible(False)
    ax_l.legend(fontsize=8, frameon=True, loc="upper left")
    # Year labels under each sub-bar within a province group.
    for i, _ in enumerate(_PROV_ORDER_L):
        for j, year_l in enumerate(_figl_years):
            xp = x_l[i] + (j - (n_yr - 1) / 2) * w_l
            # Offset is pushed well below the axis compared to what a
            # single-line x-tick label would need, because British
            # Columbia's x-tick label is two lines ("British" / "Columbia").
            # -18pt (the original) and -30pt (a first attempt) both still
            # left the year labels nearly touching "Columbia" in the actual
            # rendered output; -44pt was verified against the real figure to
            # leave a clean gap.
            ax_l.annotate(str(year_l), (xp, 0), xycoords=("data", "axes fraction"),
                          xytext=(0, -44), textcoords="offset points",
                          ha="center", va="top", fontsize=6.5, rotation=90, color="#444444")
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "FigL_Electricity_Demand_vs_Increase_Province.png",
            dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigL_Electricity_Demand_vs_Increase_Province.png")

pd.DataFrame(_figl_export_rows).to_excel(
    OUTPUT_DIR / "FigL_Electricity_Demand_by_Province_data.xlsx", index=False)
print("  Saved: FigL_Electricity_Demand_by_Province_data.xlsx")

# ══════════════════════════════════════════════════════════════════════════════