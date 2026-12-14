"""
10b_load_profile_peak_demand_output.py

STAGE 9 (part 2/2) — Peak demand increase calculations (build_peak_profile,
applied to the GDP-scaled, scenario-specific electricity increase from
ff_all), monthly/representative-hour load profiles, figures, and writes
electricity_demand_and_peak_results.xlsx (peak demand + Fig24 + Fig05 data;
the monthly load-profile workbook is written by 10a).

CORE LOGIC: build_peak_profile(), which applies the electricity increase
per-stage and per-scenario, consistent with the Stage 6 electrification
figures (ff_all / Fig24).

This file is one of the 14 stage files (01-12, with 03 and 10 split
into a/b parts). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('10a_load_profile_setup_naics_matching.py') via exec(), directly
# into THIS module's globals() dict (not runpy.run_path, which would build a
# separate globals dict per stage — that breaks any function defined in an
# earlier stage that reads a name only assigned in a later one, e.g.
# resolve_bp_shares_for_tier() [Stage 2] reading can_bp_lookup [Stage 3], a
# forward reference, valid because Python resolves function globals at
# call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   ABBR_TO_PROV, DOW_LABELS, MONTH_LABELS, OUTPUT_DIR, PJ_TO_MWH, PROVINCE_ORDER_MAC, PROVINCE_TO_ABBR_BY_UPPER, PROVINCE_TO_ABBR_SAFE, SECTOR_DISPLAY, STAGE_COLORS, _panel_label, df_calendar, df_monthly, elec_df, fac_total_heat_pj, gwh_to_twh, matplotlib, mpatches, mw_to_gw, nat_hourly, nat_lf, nat_mean_mw, nat_p95_mw, nat_peak_mw, np, pd, plt, prov_peak, v
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '10a_load_profile_setup_naics_matching.py'

_REQUIRED_NAMES = [
    'figa_export_df',
    'ABBR_TO_PROV',
    'BASE_YEAR',
    'CA_PROVINCE_ELECTRICITY_PJ_BASE',
    'CURRENT_STAGE_COLORS',
    'DOW_LABELS',
    'MONTH_LABELS',
    'NZ_STAGE_COLORS',
    'OUTPUT_DIR',
    'PJ_TO_MWH',
    'PROVINCE_ORDER_MAC',
    'PROVINCE_TO_ABBR_BY_UPPER',
    'PROVINCE_TO_ABBR_SAFE',
    'SECTOR_DISPLAY',
    'STAGE_COLORS',
    'STAGE_TERMINAL_YEAR',
    '_panel_label',
    'df_calendar',
    'df_monthly',
    'elec_df',
    'ff_all',
    'fac_total_heat_pj',
    'gdp_cur',
    'gdp_nz',
    'gwh_to_twh',
    'matplotlib',
    'mpatches',
    'mw_to_gw',
    'nat_hourly',
    'nat_lf',
    'nat_mean_mw',
    'nat_p95_mw',
    'nat_peak_mw',
    'np',
    'pd',
    'plt',
    'prov_peak',
    'v',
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
        f"Auto-chain for 10b_load_profile_peak_demand_output.py did not produce required name(s): {_missing}. "
        f"Check 10a_load_profile_setup_naics_matching.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════════════════
# SECTION C — Direct coincident peak demand increase from load profiles
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("PEAK DEMAND REPORT — Section C: Coincident Peak Demand Increase")
print("="*70)

# Method: for every facility that has a profile in df_calendar,
#   scale_factor = Elec_Increase_PJ  /  total_heat_PJ_in_profile
# The new electric load at each representative hour is:
#   elec_MW(h) = heat_MW(h) * scale_factor
# Summing elec_MW(h) across all facilities at each slot gives the stacked
# electric load shape. Peak of that shape = coincident peak demand
# increase. No proxy fractions, no distributional assumptions.
# For facilities WITHOUT a profile we add a flat hourly average as a
# conservative lower-bound contribution.
def build_peak_profile(elec_df_stage, df_calendar, fac_total_heat_pj):
    """
    Returns a DataFrame with columns [month, dayofweek, hour, elec_MW_increase]
    representing the stacked coincident electric load shape after electrification.
    Also returns MW contributed by unmatched facilities (flat average).
    """
    # split matched / unmatched
    matched   = elec_df_stage[elec_df_stage["has_profile"]].copy()
    unmatched = elec_df_stage[~elec_df_stage["has_profile"]].copy()

    # ── matched: scale existing heat_MW profiles ───────────────────────────
    scale_map = {}
    for _, r in matched.iterrows():
        fid       = r["facility_id"]
        ei_pj     = r["Elec_Increase_PJ"]
        total_pj  = fac_total_heat_pj.get(fid, 0.0)
        scale_map[fid] = (ei_pj / total_pj) if total_pj > 0 else 0.0

    cal_sub = df_calendar[df_calendar["facility_id"].isin(scale_map)].copy()
    cal_sub["scale"] = cal_sub["facility_id"].map(scale_map)
    cal_sub["elec_MW"] = cal_sub["heat_MW"] * cal_sub["scale"]

    stacked = (cal_sub.groupby(["month", "dayofweek", "hour"])["elec_MW"]
               .sum().reset_index()
               .rename(columns={"elec_MW": "elec_MW_increase"}))

    # ── unmatched: flat average contribution (conservative) ────────────────
    unmatched_flat_mw = (unmatched["Elec_Increase_PJ"].sum() * PJ_TO_MWH) / 8760.0

    return stacked, unmatched_flat_mw

# build peak profiles for each scenario × stage × [national, province, sector]
peak_results = {}   # key = (scenario, stage), value = dict of aggregates
_S9_SCENARIOS = ["Current", "Global_Net_Zero"]

if not df_calendar.empty and not elec_df.empty:
    for scenario in _S9_SCENARIOS:
        for stage in [1, 2, 3]:
            stage_elec = elec_df[(elec_df["scenario"] == scenario) &
                                  (elec_df["stage"] == stage)].copy()

            # ── national ──────────────────────────────────────────────────
            stacked_nat, unmatched_mw_nat = build_peak_profile(
                stage_elec, df_calendar, fac_total_heat_pj)

            nat_peak_inc_mw = stacked_nat["elec_MW_increase"].max() + unmatched_mw_nat
            nat_mean_inc_mw = stacked_nat["elec_MW_increase"].mean() + unmatched_mw_nat
            nat_p95_inc_mw  = stacked_nat["elec_MW_increase"].quantile(0.95) + unmatched_mw_nat

            # ── province ──────────────────────────────────────────────────
            prov_peaks = {}
            for prov, grp in stage_elec.groupby("province"):
                prov_cal = df_calendar[df_calendar["province"] == prov]
                prov_fac_heat = {fid: pj for fid, pj in fac_total_heat_pj.items()
                                 if fid in prov_cal["facility_id"].values}
                stk, unmatch_mw = build_peak_profile(grp, prov_cal, prov_fac_heat)
                pk  = (stk["elec_MW_increase"].max()  if not stk.empty else 0.0) + unmatch_mw
                mn  = (stk["elec_MW_increase"].mean() if not stk.empty else 0.0) + unmatch_mw
                prov_peaks[prov] = {"peak_MW": pk, "mean_MW": mn,
                                    "stacked": stk, "unmatched_MW": unmatch_mw}

            # ── sector ────────────────────────────────────────────────────
            sec_peaks = {}
            for sec, grp in stage_elec.groupby("sector"):
                sec_cal = df_calendar[df_calendar["sector"] == sec]
                sec_fac_heat = {fid: pj for fid, pj in fac_total_heat_pj.items()
                                if fid in sec_cal["facility_id"].values}
                stk, unmatch_mw = build_peak_profile(grp, sec_cal, sec_fac_heat)
                pk = (stk["elec_MW_increase"].max()  if not stk.empty else 0.0) + unmatch_mw
                mn = (stk["elec_MW_increase"].mean() if not stk.empty else 0.0) + unmatch_mw
                sec_peaks[sec] = {"peak_MW": pk, "mean_MW": mn}

            peak_results[(scenario, stage)] = {
                "nat_peak_MW":      nat_peak_inc_mw,
                "nat_mean_MW":      nat_mean_inc_mw,
                "nat_p95_MW":       nat_p95_inc_mw,
                "nat_stacked":      stacked_nat,
                "nat_unmatched_MW": unmatched_mw_nat,
                "prov_peaks":       prov_peaks,
                "sec_peaks":        sec_peaks,
            }

            print(f"\n  [{scenario}] Stage {stage}:")
            print(f"    National coincident peak increase : "
                  f"{mw_to_gw(nat_peak_inc_mw):.2f} GW")
            print(f"    National mean increase            : "
                  f"{mw_to_gw(nat_mean_inc_mw):.2f} GW")
            print(f"    Unmatched-facility flat contrib   : "
                  f"{mw_to_gw(unmatched_mw_nat):.3f} GW")

# ── aggregate tables for Excel / figures ─────────────────────────────────
nat_peak_rows, prov_peak_rows, sec_peak_rows = [], [], []

for (scenario, stage), res in peak_results.items():
    stage_lbl = {1:"Stage 1 – Low (2030)",
                 2:"Stage 2 – Low+Med (2040)",
                 3:"Stage 3 – All (2050)"}[stage]
    elec_s = elec_df[(elec_df["scenario"] == scenario) & (elec_df["stage"] == stage)]

    nat_peak_rows.append({
        "scenario": scenario, "stage": stage, "stage_label": stage_lbl,
        "Elec_Increase_GWh":     elec_s["Elec_Increase_GWh"].sum(),
        "Elec_Increase_TWh":     gwh_to_twh(elec_s["Elec_Increase_GWh"].sum()),
        "Coincident_Peak_Inc_MW":res["nat_peak_MW"],
        "Coincident_Peak_Inc_GW":mw_to_gw(res["nat_peak_MW"]),
        "Mean_Inc_MW":           res["nat_mean_MW"],
        "P95_Inc_MW":            res["nat_p95_MW"],
        "n_facilities":          elec_s["facility_id"].nunique(),
    })

    for prov, pp in res["prov_peaks"].items():
        elec_p = elec_s[elec_s["province"] == prov]
        prov_peak_rows.append({
            "scenario": scenario, "stage": stage, "stage_label": stage_lbl, "province": prov,
            "province_abbr":         PROVINCE_TO_ABBR_BY_UPPER.get(prov, prov),  # province is UPPERCASE here
            "Elec_Increase_GWh":     elec_p["Elec_Increase_GWh"].sum(),
            "Elec_Increase_TWh":     gwh_to_twh(elec_p["Elec_Increase_GWh"].sum()),
            "Coincident_Peak_Inc_MW":pp["peak_MW"],
            "Coincident_Peak_Inc_GW":mw_to_gw(pp["peak_MW"]),
            "n_facilities":          elec_p["facility_id"].nunique(),
        })

    for sec, sp in res["sec_peaks"].items():
        elec_s2 = elec_s[elec_s["sector"] == sec]
        sec_peak_rows.append({
            "scenario": scenario, "stage": stage, "stage_label": stage_lbl, "sector": sec,
            "sector_display":        SECTOR_DISPLAY.get(sec, sec.title()),
            "Elec_Increase_GWh":     elec_s2["Elec_Increase_GWh"].sum(),
            "Elec_Increase_TWh":     gwh_to_twh(elec_s2["Elec_Increase_GWh"].sum()),
            "Coincident_Peak_Inc_MW":sp["peak_MW"],
            "Coincident_Peak_Inc_GW":mw_to_gw(sp["peak_MW"]),
            "n_facilities":          elec_s2["facility_id"].nunique(),
        })

nat_peak_df  = pd.DataFrame(nat_peak_rows)
prov_peak_df = pd.DataFrame(prov_peak_rows)
sec_peak_df  = pd.DataFrame(sec_peak_rows)

# ══════════════════════════════════════════════════════════════════════════════
# SECTION D — Write Excel
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("PEAK DEMAND REPORT — Section D: Writing Excel")
print("="*70)

# The workbook is written after Fig24 below, so it can also carry the Fig24
# (province electricity demand) and Fig05 (fossil fuel displaced vs added)
# data tables: electricity_demand_and_peak_results.xlsx.
_peak_sheets = []

# baseline load profile summary
if not nat_hourly.empty:
    _peak_sheets.append(("Baseline_National_Peak", pd.DataFrame([{
        "peak_GW":             round(mw_to_gw(nat_peak_mw), 3),
        "p95_GW":              round(mw_to_gw(nat_p95_mw),  3),
        "mean_GW":             round(mw_to_gw(nat_mean_mw),  3),
        "load_factor":         round(nat_lf, 4),
        "total_annual_heat_PJ":round(df_calendar["heat_PJ"].sum(), 4),
    }]), "Baseline (pre-electrification) national heat load: peak, 95th percentile, mean (GW), load factor"))

if not prov_peak.empty:
    out = prov_peak.copy()
    for c in ["peak_MW","p95_MW","mean_MW"]:
        out[c.replace("MW","GW")] = out[c].apply(mw_to_gw).round(4)
    _peak_sheets.append(("Baseline_Province_Peak", out.round(4),
                         "Baseline heat load peak, 95th percentile and mean by province (MW and GW)"))

# electrification results
if not nat_peak_df.empty:
    _peak_sheets.append(("National_Peak_Increase", nat_peak_df.round(4),
                         "Peak and mean electricity demand increase from electrification, national, by scenario and stage"))
if not prov_peak_df.empty:
    _peak_sheets.append(("Province_Peak_Increase", prov_peak_df.round(4),
                         "Peak and mean electricity demand increase by province, scenario and stage"))
if not sec_peak_df.empty:
    _peak_sheets.append(("Subsector_Peak_Increase", sec_peak_df.round(4),
                         "Peak and mean electricity demand increase by subsector, scenario and stage"))

# annual electricity increase (all facilities)
if not elec_df.empty:
    _peak_sheets.append(("Facility_Elec_Increase", elec_df.round(6),
                         "Annual electricity increase from electrification for every facility, by scenario and stage"))

# (Monthly load and the per-facility load-profile summary live in
# load_profile_results.xlsx, written by Stage 9a.)

# ══════════════════════════════════════════════════════════════════════════════
# SECTION E — Figures
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("PEAK DEMAND REPORT — Section E: Figures")
print("="*70)

plt.rcParams.update({"font.size": 12, "axes.titlesize": 13, "axes.labelsize": 12,
                     "figure.dpi": 150})

# ── Fig22: National baseline hourly & monthly load profile ─────────────
if not nat_hourly.empty:
    fig, axes = plt.subplots(2, 1, figsize=(14, 10))
    fig.subplots_adjust(bottom=0.10, hspace=0.45)

    ax = axes[0]
    cmap = matplotlib.colormaps["tab20"].resampled(12)
    for mo in range(1, 13):
        sub = nat_hourly[nat_hourly["month"] == mo].groupby("hour")["heat_MW"].mean()
        ax.plot(sub.index, sub.apply(mw_to_gw).values,
                color=cmap(mo-1), linewidth=1.6, label=MONTH_LABELS[mo-1])
    ax.axhline(mw_to_gw(nat_mean_mw), color="black", linestyle="--", linewidth=1.2,
               label=f"Annual mean ({mw_to_gw(nat_mean_mw):.2f} GW)")
    ax.axhline(mw_to_gw(nat_peak_mw), color="red", linestyle=":", linewidth=1.2,
               label=f"Annual peak ({mw_to_gw(nat_peak_mw):.2f} GW)")
    ax.set_xlabel("Hour of day"); ax.set_ylabel("Heat demand (GW)")
    ax.set_xlim(0, 23); ax.grid(alpha=0.3)
    ax.legend(ncol=4, fontsize=9, frameon=False)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    _panel_label(ax, "a")

    ax2 = axes[1]
    if not df_monthly.empty:
        nat_m = df_monthly.groupby("month")["heat_MWh"].sum().reset_index()
        ax2.bar(nat_m["month"], (nat_m["heat_MWh"] / 1e6),
                color="#1976D2", edgecolor="white", alpha=0.85)
        ax2.set_xticks(range(1,13)); ax2.set_xticklabels(MONTH_LABELS)
        ax2.set_xlabel("Month"); ax2.set_ylabel("Heat demand (TWh)")
        ax2.grid(axis="y", alpha=0.3)
        ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)
    _panel_label(ax2, "b")

    plt.savefig(OUTPUT_DIR / "Fig22_Peak_Demand_Canada.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved: Fig22_Peak_Demand_Canada.png")

# Fig23 shows the national, province and subsector electricity increase
# (nat_peak_df/prov_peak_df/sec_peak_df, assembled above) as three rows of
# one figure.

# ── Fig23: Combined national + province + subsector electricity
# increase, one figure — 3 rows (Canada / Province / Subsector, top to
# bottom) x 2 columns (Current Measures / Global Net-Zero). Reuses the same
# nat_peak_df/prov_peak_df/sec_peak_df already assembled above, and a single
# consistent TWh-bar-height + GW-bar-top-label convention across all three
# rows.
if not nat_peak_df.empty and not prov_peak_df.empty and not sec_peak_df.empty:
    # Uses a plain tight_layout + explicit rect + fig.legend(loc="lower
    # center", bbox_to_anchor=...) pattern, consistent with the other
    # multi-row combined figures in this pipeline (e.g. Fig02, Fig05), so
    # the legend gets a reserved band below the captions rather than
    # overlapping them.
    fig, axes = plt.subplots(3, 2, figsize=(19, 20))
    fig.subplots_adjust(hspace=0.5, wspace=0.15)
    _combo_scenarios = [("Current", "Current Measures"), ("Global_Net_Zero", "Global Net-Zero")]

    # Row 1 — Canada (national total)
    _combo_xlabels_nat = ["Stage 1\nLow heat (2030)", "Stage 2\nLow+Med (2040)", "Stage 3\nAll heat (2050)"]
    for col_idx, (scenario, _sc_label) in enumerate(_combo_scenarios):
        ax = axes[0, col_idx]
        sorted_nat  = nat_peak_df[nat_peak_df["scenario"] == scenario].sort_values("stage")
        colors_list = [STAGE_COLORS[s] for s in sorted_nat["stage"]]
        bars = ax.bar(_combo_xlabels_nat, sorted_nat["Elec_Increase_TWh"].values,
                      color=colors_list, edgecolor="white", width=0.6)
        ax.bar_label(bars, labels=[f"{v:.0f} GW" for v in sorted_nat["Coincident_Peak_Inc_GW"]],
                     padding=4, fontsize=16)
        ax.set_ylabel("Electricity increase (TWh / yr)", fontsize=19)
        ax.tick_params(axis="x", labelsize=17)
        ax.tick_params(axis="y", labelsize=17)
        ax.margins(x=0.1, y=0.13)
        ax.grid(axis="y", alpha=0.3)
        ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    # Row 2 — Province
    _combo_provinces = sorted(prov_peak_df["province"].unique())
    _combo_abbrs     = [PROVINCE_TO_ABBR_BY_UPPER.get(p, p) for p in _combo_provinces]
    _combo_full      = [ABBR_TO_PROV.get(a, a) for a in _combo_abbrs]
    _combo_prov_lbls = ["British\nColumbia" if a == "BC" else n for a, n in zip(_combo_abbrs, _combo_full)]
    _combo_x_prov    = np.arange(len(_combo_provinces))
    _combo_w         = 0.25
    for col_idx, (scenario, _sc_label) in enumerate(_combo_scenarios):
        ax = axes[1, col_idx]
        scenario_df = prov_peak_df[prov_peak_df["scenario"] == scenario]
        for i, stage in enumerate([1, 2, 3]):
            sub       = scenario_df[scenario_df["stage"] == stage]
            vals      = [sub.loc[sub["province"]==p, "Elec_Increase_TWh"].sum() for p in _combo_provinces]
            peak_vals = [sub.loc[sub["province"]==p, "Coincident_Peak_Inc_GW"].sum() for p in _combo_provinces]
            bars = ax.bar(_combo_x_prov + (i-1)*_combo_w, vals, _combo_w,
                   color=STAGE_COLORS[stage], edgecolor="white", linewidth=0.5)
            ax.bar_label(bars, labels=[f"{v:.0f}" for v in peak_vals], padding=2, fontsize=13)
        ax.set_xticks(_combo_x_prov)
        ax.set_xticklabels(_combo_prov_lbls, fontsize=16)
        ax.margins(x=0.02, y=0.14)
        ax.set_ylabel("Electricity increase (TWh / yr)", fontsize=19)
        ax.tick_params(axis="y", labelsize=17)
        ax.grid(axis="y", alpha=0.3)
        ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    # Row 3 — Subsector
    # "Other Manufacturing" and "Smelting & Refining" are long enough to
    # collide with their neighbours at 0° rotation, so those two are
    # wrapped onto a second line; the other (shorter) sector names stay on
    # one line.
    _sec_two_line = {"Other Manufacturing": "Other\nManufacturing",
                      "Smelting & Refining": "Smelting &\nRefining"}
    _combo_sec_order = (sec_peak_df[(sec_peak_df["stage"]==3) & (sec_peak_df["scenario"]=="Current")]
                        .sort_values("Elec_Increase_TWh", ascending=False)["sector"].tolist())
    _combo_sec_lbls  = [SECTOR_DISPLAY.get(s, s.title()) for s in _combo_sec_order]
    _combo_sec_lbls  = [_sec_two_line.get(lbl, lbl) for lbl in _combo_sec_lbls]
    _combo_x_sec     = np.arange(len(_combo_sec_order))
    for col_idx, (scenario, _sc_label) in enumerate(_combo_scenarios):
        ax = axes[2, col_idx]
        scenario_df = sec_peak_df[sec_peak_df["scenario"] == scenario]
        for i, stage in enumerate([1, 2, 3]):
            sub       = scenario_df[scenario_df["stage"] == stage]
            vals      = [sub.loc[sub["sector"]==s, "Elec_Increase_TWh"].sum() for s in _combo_sec_order]
            peak_vals = [sub.loc[sub["sector"]==s, "Coincident_Peak_Inc_GW"].sum() for s in _combo_sec_order]
            bars = ax.bar(_combo_x_sec + (i-1)*_combo_w, vals, _combo_w,
                   color=STAGE_COLORS[stage], edgecolor="white", linewidth=0.5)
            ax.bar_label(bars, labels=[f"{v:.0f}" for v in peak_vals], padding=2, fontsize=13)
        ax.set_xticks(_combo_x_sec)
        ax.set_xticklabels(_combo_sec_lbls, fontsize=15, rotation=0, ha="center")
        ax.margins(x=0.02, y=0.14)
        ax.set_ylabel("Electricity increase (TWh / yr)", fontsize=19)
        ax.tick_params(axis="y", labelsize=17)
        ax.grid(axis="y", alpha=0.3)
        ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    # Lettered captions below each panel (a-f), replacing per-panel titles
    # and the scenario column headers — placed as each axes' xlabel so
    # constrained_layout reserves real space for them automatically,
    # instead of a manually-positioned annotation that risks overlapping
    # the row above/below as other elements resize. Scenario names come
    # from _combo_scenarios' own sc_label (not hardcoded a second time),
    # so a relabeled/reordered scenario there can't silently drift out of
    # sync with the caption text here.
    _combo_row_titles = {0: "Canada", 1: "Provincial-level", 2: "Subsector-level"}
    _combo_letters = "abcdef"
    _combo_captions = {}
    for _row_idx, _row_title in _combo_row_titles.items():
        for _col_idx, (_, _sc_label) in enumerate(_combo_scenarios):
            _letter = _combo_letters[_row_idx * len(_combo_scenarios) + _col_idx]
            _combo_captions[(_row_idx, _col_idx)] = f"{_letter}. {_row_title} ({_sc_label})"
    for (row_idx, col_idx), caption in _combo_captions.items():
        axes[row_idx, col_idx].set_xlabel(caption, fontsize=18, fontweight="bold", labelpad=10)

    _combo_handles = [mpatches.Patch(color=STAGE_COLORS[s],
                label=f"Stage {s} – {['Low','Low+Med','All'][s-1]} heat "
                      f"({[2030,2040,2050][s-1]})")
               for s in [1,2,3]]
    fig.legend(handles=_combo_handles, loc="lower center", ncol=3, fontsize=18,
               bbox_to_anchor=(0.5, 0.0), frameon=True, edgecolor="black",
               facecolor="white", framealpha=1)
    plt.tight_layout(rect=[0, 0.035, 1, 1])
    # Bar-top labels are GW everywhere in this combined figure (bar height
    # is always TWh) — noted once here rather than repeating "GW" on every
    # one of the ~60 province/subsector bar labels, since at this figure's
    # scale that repetition would read as clutter.
    # Row 2/3 bar-top labels are rotated 90° so the larger font fits within
    # each narrow (0.25-wide) bar group without overlapping its neighbours.
    plt.savefig(OUTPUT_DIR / "Fig23_Electricity_Increase_Combined.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved: Fig23_Electricity_Increase_Combined.png")

# ══════════════════════════════════════════════════════════════════════════════
# Fig24 — Baseline (GDP-scaled) electricity demand vs. projected increase,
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
# Fig24 uses its own font settings; they are pinned for this block and restored
# right after it so the later figures keep the settings set above.
_figl_rc_saved = plt.rcParams.copy()
plt.rcParams.update({"axes.labelsize": 11.0, "axes.titlesize": 12.0, "figure.dpi": 200.0, "font.size": 11.0})
_FIGL_STAGE_YEAR = STAGE_TERMINAL_YEAR  # shared (05_merge_reconciliation_shared_constants.py)
_FIGL_YEAR_STAGE = {v: k for k, v in _FIGL_STAGE_YEAR.items()}
_PROV_ORDER_L = PROVINCE_ORDER_MAC
# Full province names on the x-axis (BC alone is long enough relative to the
# others that it's put on two lines — "British" / "Columbia" — so it doesn't
# force extra width onto every other province's tick label); matches the
# same treatment used for the province row of Fig23_Electricity_Increase_Combined
# (10b_load_profile_peak_demand_output.py).
_FIGL_PROV_XLABELS = ["British\nColumbia" if p == "BC" else ABBR_TO_PROV.get(p, p)
                       for p in _PROV_ORDER_L]
_figl_years   = [BASE_YEAR] + list(_FIGL_STAGE_YEAR.values())

def _figl_baseline_by_province(gdp, year):
    if year not in gdp.index:
        return pd.Series(dtype=float)
    scale = float(gdp.loc[year]) / float(gdp.loc[BASE_YEAR])
    # CA_PROVINCE_ELECTRICITY_PJ_BASE (Stage 3, 04_canada_only_model.py)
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
_FIGL_INC_COLORS = {"Current": CURRENT_STAGE_COLORS, "Global_Net_Zero": NZ_STAGE_COLORS}

fig, axes = plt.subplots(1, 2, figsize=(16, 7), sharey=False)
_figl_export_rows = []
_figl_letters = "ab"
for _figl_i, (ax_l, (scenario_l, gdp_l, title_l)) in enumerate(zip(
        axes, [("Current", gdp_cur, "Current Measures"),
               ("Global_Net_Zero", gdp_nz, "Global Net-Zero")])):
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
    # Years are the primary x-tick labels (one per sub-bar, larger font);
    # province names sit in a group-label row underneath (larger/bold, one
    # per province cluster).
    _figl_year_xpos = [x_l[i] + (j - (n_yr - 1) / 2) * w_l
                        for i in range(len(_PROV_ORDER_L)) for j in range(n_yr)]
    _figl_year_lbls = [str(year_l) for _ in range(len(_PROV_ORDER_L)) for year_l in _figl_years]
    ax_l.set_xticks(_figl_year_xpos)
    ax_l.set_xticklabels(_figl_year_lbls, fontsize=11, rotation=90)
    ax_l.set_ylabel("Electricity demand (TWh / yr)", fontsize=12)
    ax_l.grid(axis="y", alpha=0.3)
    ax_l.spines["top"].set_visible(False); ax_l.spines["right"].set_visible(False)
    ax_l.legend(fontsize=12, frameon=True, loc="upper left")
    # Province group labels under the year ticks - regular weight, so only
    # the lettered caption below is bold and stands out.
    for i, prov_lbl in enumerate(_FIGL_PROV_XLABELS):
        ax_l.annotate(prov_lbl, (x_l[i], 0), xycoords=("data", "axes fraction"),
                      xytext=(0, -46), textcoords="offset points",
                      ha="center", va="top", fontsize=11, fontweight="normal", color="#222222")
    # Lettered caption below the province row, e.g. "a. Current Measures" /
    # "b. Global Net-Zero" - top-to-bottom reading order (a, b), same
    # convention as the other lettered-caption figures in this pipeline,
    # here placed below the panel instead of as a title above it.
    ax_l.annotate(f"{_figl_letters[_figl_i]}. {title_l}", (0.5, 0), xycoords="axes fraction",
                  xytext=(0, -74), textcoords="offset points",
                  ha="center", va="top", fontsize=13, fontweight="bold", color="black")
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "Fig24_Electricity_Demand_vs_Increase_by_Province.png",
            dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: Fig24_Electricity_Demand_vs_Increase_by_Province.png")

_peak_sheets += [
    ("Fig24_Elec_Demand_by_Province", pd.DataFrame(_figl_export_rows),
     "Values behind Fig24: provincial electricity demand vs the increase from industrial heat electrification"),
    ("Fig05_FF_Displaced_vs_Added", figa_export_df,
     "Values behind Fig05: fossil fuel displaced on-site vs added indirectly through new grid demand (PJ), by province"),
]
write_multisheet_workbook(OUTPUT_DIR / "electricity_demand_and_peak_results.xlsx", _peak_sheets)
print("  Saved: electricity_demand_and_peak_results.xlsx")
plt.rcParams.update(_figl_rc_saved)

# ── Literature comparison: our national total industrial electricity
# demand vs. O'Keefe et al. (2025) -- a Canada-specific, industry-only GCAM
# study chosen so every bar here shares our own scope exactly: Canada,
# industrial sector only, a resulting electricity-demand LEVEL (not a
# delta), 2050.
# O'Keefe's own scenario set doesn't line up 1:1 with our Current Measures/
# Global Net-Zero pair, so each of our bars is matched to O'Keefe's closest
# policy-ambition analogue: "Optimistic Policies, SSP2" <-> Current
# Measures, "Net-Zero, SSP2, Low CDR" <-> Global Net-Zero. Industry total =
# the 5 O'Keefe subsector variables (Cement/Chemicals & Fertilizers/Iron &
# Steel/Non-Ferrous Metals/Other Industry, all "...|Electricity", 2050
# column) summed per scenario, read from the study's results sheet -- not
# hand-typed off O'Keefe's own published summary table, which doesn't
# exactly reconcile with a fresh sum of that sheet's underlying rows.
_OKEEFE_EJ_TO_TWH = 277.7778
okeefe_optimistic_twh = 1.427404180892 * _OKEEFE_EJ_TO_TWH   # Optimistic_Policies_SSP2
okeefe_netzero_twh    = 2.484103262945342 * _OKEEFE_EJ_TO_TWH  # Net-zero_SSP2_w_Low_CDR

# ESMIA (NATEM-Canada; NRCan project "A robust analysis of uncertainty in
# technology deployment to guide optimal investment priorities in industrial
# innovation for a net-zero Canada") -- Canada, industrial-sector electricity
# final energy consumption in 2050, "Most likely" parameter values
# (Dashboard data file, sheet "All industry", table "Final energy consumption
# by fuel", Fuel = Electricity, Region = CAN, Year = 2050):
#   REF        (baseline)   = 798.957 PJ  -> 221.9 TWh  <-> our Current Measures
#   NZ50_0001  (net-zero)   = 1136.262 PJ -> 315.6 TWh  <-> our Global Net-Zero
# Scenario "NZ50_0001" is the Net-zero run with every uncertain parameter at
# its "Most likely" value (see sheet "Scenarios and uncertainties").
# Public sources:
#   Report:    https://esmia.ca/wp-content/uploads/2026/12/2026-12-07_ESMIA_NRCan_PublicReport_Final.pdf
#   Dashboard: https://esmia.ca/en/POWER-bi
_PJ_TO_TWH = 1.0 / 3.6
esmia_ref_twh = 798.957205 * _PJ_TO_TWH
esmia_nz_twh  = 1136.262173 * _PJ_TO_TWH

if not nat_peak_df.empty:
    _figl_year3 = _FIGL_STAGE_YEAR.get(3) if "_FIGL_STAGE_YEAR" in globals() else None
    if _figl_year3 is not None:
        def _total_elec_twh_national(scenario, gdp):
            base = _figl_baseline_by_province(gdp, _figl_year3).reindex(PROVINCE_ORDER_MAC).fillna(0.0)
            inc  = _figl_increase_by_province(scenario, _figl_year3).reindex(PROVINCE_ORDER_MAC).fillna(0.0)
            return float((base + inc).sum()) / 3.6  # PJ -> TWh

        _our_cur_twh = _total_elec_twh_national("Current", gdp_cur)
        _our_nz_twh  = _total_elec_twh_national("Global_Net_Zero", gdp_nz)

        # (label, detail, value_TWh, is_this_study) -- ordered so each of our
        # bars sits directly above its matched O'Keefe analogue.
        _lit_rows = [
            ("This study (Current Measures)",
             "Canada, industrial electrification\nStage 3 (all heat)", _our_cur_twh, True),
            ("O'Keefe et al. (2025)\nOptimistic Policies, SSP2",
             "Canada, industrial electricity\nconsumption (5 subsectors)", okeefe_optimistic_twh, False),
            ("This study (Global Net-Zero)",
             "Canada, industrial electrification\nStage 3 (all heat)", _our_nz_twh, True),
            ("O'Keefe et al. (2025)\nNet-Zero, SSP2, Low CDR",
             "Canada, industrial electricity\nconsumption (5 subsectors)", okeefe_netzero_twh, False),
        ]
        # Reverse so the first row in the list above reads at the TOP of the
        # horizontal bar chart (barh plots bottom-up by default).
        _lit_rows = _lit_rows[::-1]
        # ESMIA rows are inserted directly under the matched O'Keefe analogue.
        _lit_rows.insert(2, ("ESMIA (NATEM-Canada)\nReference, 'Most likely'",
                             "Canada, industrial electricity\nconsumption (industry sector)", esmia_ref_twh, False))
        _lit_rows.insert(0, ("ESMIA (NATEM-Canada)\nNet-zero, 'Most likely'",
                           "Canada, industrial electricity\nconsumption (industry sector)", esmia_nz_twh, False))

        _lit_labels  = [r[0] for r in _lit_rows]
        _lit_details = [r[1] for r in _lit_rows]
        _lit_values  = [r[2] for r in _lit_rows]
        _lit_ours    = [r[3] for r in _lit_rows]

        _THIS_STUDY_COLOR = "#2E7D32"   # darker green, distinct from STAGE_COLORS[3]
        _LIT_COLOR        = "#90A4AE"   # neutral grey-blue, matches fallback province colour
        _ESMIA_COLOR = "#E69F00"        # orange, distinct from O'Keefe's grey-blue
        _lit_colors = [_THIS_STUDY_COLOR if is_ours else (_ESMIA_COLOR if lbl.startswith("ESMIA") else _LIT_COLOR)
                       for is_ours, lbl in zip(_lit_ours, _lit_labels)]

        fig, ax = plt.subplots(figsize=(12, 9))
        _y_pos = np.arange(len(_lit_rows))
        ax.barh(_y_pos, _lit_values, color=_lit_colors, edgecolor="white", linewidth=0.8, height=0.5)

        ax.set_xlim(0, max(_lit_values) * 1.35)
        ax.set_yticks(_y_pos)
        # Two separate Text artists per row (name bold, detail regular) --
        # see the notes in 09_price_model_comparison_analysis.py for why this isn't done via
        # set_yticklabels() (one Text object can't mix font weights).
        ax.set_yticklabels([])
        ax.tick_params(axis="y", length=0)
        ax.set_ylim(-0.7, len(_lit_rows) - 0.3)
        _trans_y = ax.get_yaxis_transform()
        # Each row's label block (bold title lines, then regular detail lines) is
        # stacked in POINTS, not data units, so line heights do not depend on the
        # axis scale or figure height. The block is centred vertically on its bar.
        _TITLE_FS, _DETAIL_FS, _LINE_PITCH, _BLOCK_GAP_PT = 13, 10.5, 1.4, 5
        for y, lbl, det in zip(_y_pos, _lit_labels, _lit_details):
            _lines = ([(t.strip(), _TITLE_FS, "bold", "black") for t in lbl.split("\n")]
                      + [(t.strip(), _DETAIL_FS, "normal", "dimgray") for t in det.split("\n")])
            _heights = [fs * _LINE_PITCH for _, fs, _, _ in _lines]
            _block_h = sum(_heights) + _BLOCK_GAP_PT
            _offset = _block_h / 2.0            # top of the block, in points above the bar centre
            for i, (txt, fs, fw, col) in enumerate(_lines):
                if i == lbl.count("\n") + 1:      # first detail line: add the gap below the title
                    _offset -= _BLOCK_GAP_PT
                ax.annotate(txt, xy=(0, y), xycoords=_trans_y,
                            xytext=(-8, _offset), textcoords="offset points",
                            ha="right", va="top", fontsize=fs, fontweight=fw, color=col,
                            annotation_clip=False)
                _offset -= _heights[i]
        ax.set_xlabel("Total industrial electricity demand (TWh)", fontsize=14, labelpad=10)
        ax.grid(axis="x", alpha=0.3)
        ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

        for y, v in zip(_y_pos, _lit_values):
            ax.text(v + max(_lit_values) * 0.02, y, f"{v:,.0f} TWh", va="center", fontsize=12)

        plt.tight_layout()
        plt.savefig(OUTPUT_DIR / "Fig25_Electricity_Total_vs_Literature.png", dpi=300, bbox_inches="tight")
        plt.close()
        print("  Saved: Fig25_Electricity_Total_vs_Literature.png")

# ── Fig26: Average hourly profile by day-of-week ───────────────────────
if not df_calendar.empty:
    fig, axes = plt.subplots(2, 4, figsize=(18, 8), sharey=True)
    axes_flat = axes.flatten()
    cmap_dow  = matplotlib.colormaps["tab10"].resampled(7)
    for dow in range(7):
        ax  = axes_flat[dow]
        sub = (df_calendar[df_calendar["dayofweek"] == dow]
               .groupby("hour")["heat_MW"].mean().apply(mw_to_gw))
        ax.fill_between(sub.index, sub.values, alpha=0.35, color=cmap_dow(dow))
        ax.plot(sub.index, sub.values, color=cmap_dow(dow), linewidth=2)
        ax.set_title(DOW_LABELS[dow], fontweight="bold")
        ax.set_xlabel("Hour"); ax.set_xlim(0, 23)
        ax.grid(alpha=0.25)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
        if dow % 4 == 0:
            ax.set_ylabel("Mean heat demand (GW)")
    axes_flat[7].set_visible(False)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "Fig26_Load_Profile_by_Day_of_Week.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved: Fig26_Load_Profile_by_Day_of_Week.png")

# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("STAGE 9 OUTPUTS")
print("  electricity_demand_and_peak_results.xlsx  (Sheets: see its Contents sheet)")
print("  load_profile_results.xlsx")
print("  Fig22_Peak_Demand_Canada.png")
print("  Fig23_Electricity_Increase_Combined.png")
print("  Fig25_Electricity_Total_vs_Literature.png")
print("  Fig26_Load_Profile_by_Day_of_Week.png")
print("="*70)
print("✓ Peak demand report complete.")
