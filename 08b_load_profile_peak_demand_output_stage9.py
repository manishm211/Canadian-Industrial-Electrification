"""
08b_load_profile_peak_demand_output_stage9.py

STAGE 9 (part 2/2) — Peak demand increase calculations (build_peak_profile,
applied to the GDP-scaled, scenario-specific electricity increase from
ff_all), monthly/representative-hour load profiles, figures, and writes
peak_demand_increase_report.xlsx + load_profiles_monthly.xlsx.

CORE LOGIC: build_peak_profile(), which applies the electricity increase
per-stage and per-scenario, consistent with the Stage 6 electrification
figures (ff_all / FigL).

This file is one stage in a 12-file pipeline (01-10, with 03/08 split into
a/b parts). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('08a_load_profile_setup_naics_matching_stage9.py') via exec(), directly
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
#   DOW_LABELS, MONTH_LABELS, PJ_TO_MWH, PROVINCE_TO_ABBR_BY_UPPER, PROVINCE_TO_ABBR_SAFE, PROV_COLORS, SECTOR_DISPLAY, STAGE_COLORS, _panel_label, df_calendar, df_monthly, df_summary, elec_df, fac_total_heat_pj, gwh_to_twh, mpatches, mw_to_gw, nat_hourly, nat_lf, nat_mean_mw, nat_p95_mw, nat_peak_mw, np, pd, plt, prov_peak, v
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '08a_load_profile_setup_naics_matching_stage9.py'

_REQUIRED_NAMES = [
    'DOW_LABELS',
    'MONTH_LABELS',
    'PJ_TO_MWH',
    'PROVINCE_TO_ABBR_BY_UPPER',
    'PROVINCE_TO_ABBR_SAFE',
    'PROV_COLORS',
    'SECTOR_DISPLAY',
    'STAGE_COLORS',
    '_panel_label',
    'df_calendar',
    'df_monthly',
    'df_summary',
    'elec_df',
    'fac_total_heat_pj',
    'gwh_to_twh',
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
        f"Auto-chain for 08b_load_profile_peak_demand_output_stage9.py did not produce required name(s): {_missing}. "
        f"Check 08a_load_profile_setup_naics_matching_stage9.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════════════════
# SECTION C — Direct coincident peak demand increase from load profiles
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("PEAK DEMAND REPORT — Section C: Coincident Peak Demand Increase")
print("="*70)

"""
Method
------
For every facility that has a profile in df_calendar:

    scale_factor = Elec_Increase_PJ  /  total_heat_PJ_in_profile

The new electric load at each representative hour is:
    elec_MW(h) = heat_MW(h) * scale_factor

Summing elec_MW(h) across all facilities at each slot gives the
stacked electric load shape. Peak of that shape = coincident peak
demand increase. No proxy fractions, no distributional assumptions.

For facilities WITHOUT a profile we add a flat hourly average as a
conservative lower-bound contribution.
"""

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
_S9_SCENARIOS = ["Current", "Canada_Net_Zero"]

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

with pd.ExcelWriter(OUTPUT_DIR / "peak_demand_increase_report.xlsx", engine="openpyxl") as xw:

    # baseline load profile summary
    if not nat_hourly.empty:
        pd.DataFrame([{
            "peak_GW":             round(mw_to_gw(nat_peak_mw), 3),
            "p95_GW":              round(mw_to_gw(nat_p95_mw),  3),
            "mean_GW":             round(mw_to_gw(nat_mean_mw),  3),
            "load_factor":         round(nat_lf, 4),
            "total_annual_heat_PJ":round(df_calendar["heat_PJ"].sum(), 4),
        }]).to_excel(xw, sheet_name="Baseline_National_Peak", index=False)

    if not prov_peak.empty:
        out = prov_peak.copy()
        for c in ["peak_MW","p95_MW","mean_MW"]:
            out[c.replace("MW","GW")] = out[c].apply(mw_to_gw).round(4)
        out.round(4).to_excel(xw, sheet_name="Baseline_Province_Peak", index=False)

    # electrification results
    if not nat_peak_df.empty:
        nat_peak_df.round(4).to_excel(xw, sheet_name="National_Peak_Increase", index=False)
    if not prov_peak_df.empty:
        prov_peak_df.round(4).to_excel(xw, sheet_name="Province_Peak_Increase", index=False)
    if not sec_peak_df.empty:
        sec_peak_df.round(4).to_excel(xw, sheet_name="Subsector_Peak_Increase", index=False)

    # annual electricity increase (all facilities)
    if not elec_df.empty:
        elec_df.round(6).to_excel(xw, sheet_name="Facility_Elec_Increase", index=False)

    # monthly load
    if not df_monthly.empty:
        (df_monthly.groupby(["province","month"])[["heat_MWh","heat_PJ"]]
         .sum().reset_index().round(4)
         .to_excel(xw, sheet_name="Province_Monthly_Load", index=False))

    if not df_summary.empty:
        df_summary.round(4).to_excel(xw, sheet_name="Facility_Summary", index=False)

print("  Saved: peak_demand_increase_report.xlsx")

# ══════════════════════════════════════════════════════════════════════════════
# SECTION E — Figures
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("PEAK DEMAND REPORT — Section E: Figures")
print("="*70)

plt.rcParams.update({"font.size": 12, "axes.titlesize": 13, "axes.labelsize": 12,
                     "figure.dpi": 150})

# ── Figure 1: Baseline province peak demand & load factor ─────────────────
if not prov_peak.empty:
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.subplots_adjust(bottom=0.18)

    ax = axes[0]
    pp = prov_peak.sort_values("peak_MW", ascending=True)
    bars = ax.barh(pp["province_abbr"].fillna(pp["province"]),
                   pp["peak_MW"].apply(mw_to_gw),
                   color=[PROV_COLORS.get(p,"#90A4AE") for p in pp["province"]],
                   edgecolor="white", linewidth=0.6)
    ax.bar_label(bars, fmt=lambda v: f"{v:.0f}", padding=3, fontsize=10)
    ax.set_xlabel("Baseline peak heat demand (GW)")
    ax.grid(axis="x", alpha=0.3)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    _panel_label(ax, "a")

    ax2 = axes[1]
    pp2  = prov_peak.sort_values("load_factor", ascending=True)
    bars2 = ax2.barh(pp2["province_abbr"].fillna(pp2["province"]), pp2["load_factor"],
                     color=[PROV_COLORS.get(p,"#90A4AE") for p in pp2["province"]],
                     edgecolor="white", linewidth=0.6)
    ax2.bar_label(bars2, fmt=lambda v: f"{v:.3f}", padding=3, fontsize=10)
    ax2.set_xlabel("Load factor (mean / peak)")
    ax2.grid(axis="x", alpha=0.3)
    ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)
    _panel_label(ax2, "b")

    plt.tight_layout(rect=[0, 0.04, 1, 1])
    plt.savefig(OUTPUT_DIR / "Fig_PeakDemand_Province.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved: Fig_PeakDemand_Province.png")

# ── Figure 2: National baseline hourly & monthly load profile ─────────────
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

    plt.savefig(OUTPUT_DIR / "Fig_PeakDemand_Canada.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved: Fig_PeakDemand_Canada.png")

# ── Figure 3: Province electricity increase & coincident peak increase ─────
# 2 rows (scenario) x 2 columns (TWh, GW), mirroring FigL's scenario split.
if not prov_peak_df.empty:
    provinces = sorted(prov_peak_df["province"].unique())
    n_prov    = len(provinces)
    # province column is UPPERCASE (e.g. "ALBERTA") — use PROVINCE_TO_ABBR_BY_UPPER
    abbrs     = [PROVINCE_TO_ABBR_BY_UPPER.get(p, p) for p in provinces]
    # Full province names on the x-axis (BC alone is long enough relative to
    # the others that it's put on two lines — "British" / "Columbia" — so it
    # doesn't force extra width onto every other province's tick label).
    full_names = [ABBR_TO_PROV.get(a, a) for a in abbrs]
    xlabels_prov = ["British\nColumbia" if a == "BC" else n
                    for a, n in zip(abbrs, full_names)]
    x         = np.arange(n_prov)
    width     = 0.25

    fig, axes = plt.subplots(1, 2, figsize=(14, 6.5))
    fig.subplots_adjust(bottom=0.12, wspace=0.15)

    for row_idx, (scenario, sc_label) in enumerate(
            [("Current", "Current Measures"), ("Canada_Net_Zero", "Canada Net-Zero")]):
        scenario_df = prov_peak_df[prov_peak_df["scenario"] == scenario]
        ax = axes[row_idx]
        for i, stage in enumerate([1, 2, 3]):
            sub       = scenario_df[scenario_df["stage"] == stage]
            vals      = [sub.loc[sub["province"]==p, "Elec_Increase_TWh"].sum() for p in provinces]
            peak_vals = [sub.loc[sub["province"]==p, "Coincident_Peak_Inc_GW"].sum() for p in provinces]
            bars = ax.bar(x + (i-1)*width, vals, width,
                   color=STAGE_COLORS[stage], edgecolor="white", linewidth=0.5)
            ax.bar_label(bars, labels=[f"{v:.0f}" for v in peak_vals],
                         rotation=0, padding=2, fontsize=8)
        ax.set_xticks(x); ax.set_xticklabels(xlabels_prov, fontsize=9)
        ax.margins(x=0.02)
        ax.set_title(sc_label, fontsize=13, fontweight="bold")
        ax.set_ylabel("Electricity increase (TWh / yr)")
        ax.grid(axis="y", alpha=0.3)
        ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    handles = [mpatches.Patch(color=STAGE_COLORS[s],
                label=f"Stage {s} – {['Low','Low+Med','All'][s-1]} heat "
                      f"({[2030,2040,2050][s-1]})")
               for s in [1,2,3]]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=10,
               bbox_to_anchor=(0.5, 0.0), frameon=True, edgecolor="black",
               facecolor="white", framealpha=1)
    plt.tight_layout(rect=[0, 0.07, 1, 1])
    plt.savefig(OUTPUT_DIR / "Fig_ElecIncrease_Province.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved: Fig_ElecIncrease_Province.png")

# ── Figure 4: National electricity increase & coincident peak increase ─────
# 2 rows (scenario) x 3 columns (TWh, PJ, GW).
if not nat_peak_df.empty:
    xlabels     = ["Stage 1\nLow heat (2030)",
                   "Stage 2\nLow+Med (2040)",
                   "Stage 3\nAll heat (2050)"]

    # NOTE: Stage 5 (06_lcoh_and_fossil_fuel_figures_stage5_6.py) sets global
    # rcParams (font.size=16, axes.labelsize=18, xtick.labelsize=15,
    # ytick.labelsize=15, legend.fontsize=16, ...) that persist for the rest
    # of the pipeline run. At this figure's narrower width those defaults are
    # too large for 3 two-line x-tick labels side by side — explicitly
    # setting a smaller xtick fontsize here (rather than relying on whatever
    # rcParams happens to be active) keeps this figure correct regardless of
    # what earlier stages changed globally. All other text in this figure is
    # sized one point above the effective rcParams default (bar-top value
    # labels and the per-panel "Current Measures"/"Canada Net-Zero" titles
    # are intentionally left at their existing sizes).
    _fig4_xtick_fs  = 10.5
    _fig4_ylabel_fs = 14
    _fig4_ytick_fs  = 16
    _fig4_legend_fs = 11
    fig, axes = plt.subplots(2, 2, figsize=(11, 10.5))
    fig.subplots_adjust(bottom=0.14, hspace=0.35, wspace=0.28)

    for row_idx, (scenario, sc_label) in enumerate(
            [("Current", "Current Measures"), ("Canada_Net_Zero", "Canada Net-Zero")]):
        sorted_nat  = nat_peak_df[nat_peak_df["scenario"] == scenario].sort_values("stage")
        colors_list = [STAGE_COLORS[s] for s in sorted_nat["stage"]]

        # (a) TWh
        ax = axes[row_idx, 0]
        bars = ax.bar(xlabels, sorted_nat["Elec_Increase_TWh"].values,
                      color=colors_list, edgecolor="white", width=0.65)
        ax.bar_label(bars, fmt=lambda v: f"{v:.0f}", padding=3, fontsize=12)
        ax.set_title(sc_label, fontsize=13, fontweight="bold")
        ax.set_ylabel("Electricity increase (TWh / yr)", fontsize=_fig4_ylabel_fs)
        ax.tick_params(axis="x", labelsize=_fig4_xtick_fs)
        ax.tick_params(axis="y", labelsize=_fig4_ytick_fs)
        ax.margins(x=0.08)
        ax.grid(axis="y", alpha=0.3)
        ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

        # (b) GW — coincident peak (the real number)
        ax3 = axes[row_idx, 1]
        bars3 = ax3.bar(xlabels, sorted_nat["Coincident_Peak_Inc_GW"].values,
                        color=colors_list, edgecolor="white", width=0.65)
        ax3.bar_label(bars3, fmt=lambda v: f"{v:.0f}", padding=3, fontsize=12)
        ax3.set_title(sc_label, fontsize=13, fontweight="bold")
        ax3.set_ylabel("Peak demand increase (GW)", fontsize=_fig4_ylabel_fs)
        ax3.tick_params(axis="x", labelsize=_fig4_xtick_fs)
        ax3.tick_params(axis="y", labelsize=_fig4_ytick_fs)
        ax3.margins(x=0.08)
        ax3.grid(axis="y", alpha=0.3)
        ax3.set_axisbelow(True)
        ax3.spines["top"].set_visible(False); ax3.spines["right"].set_visible(False)

    handles = [mpatches.Patch(color=STAGE_COLORS[s],
                label=f"Stage {s} – {['Low','Low+Med','All'][s-1]} heat "
                      f"({[2030,2040,2050][s-1]})")
               for s in [1,2,3]]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=_fig4_legend_fs,
               bbox_to_anchor=(0.5, 0.0), frameon=True, edgecolor="black",
               facecolor="white", framealpha=1)
    plt.tight_layout(rect=[0, 0.06, 1, 1])
    plt.savefig(OUTPUT_DIR / "Fig_ElecIncrease_Canada.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved: Fig_ElecIncrease_Canada.png")

# ── Figure 5: Subsector electricity increase & coincident peak increase ────
if not sec_peak_df.empty:
    # order sectors by Stage 3 electricity increase, descending (Current
    # Measures used as the consistent ordering basis for both scenario rows,
    # so subsectors appear in the same left-to-right order in each row)
    sec_order = (sec_peak_df[(sec_peak_df["stage"]==3) & (sec_peak_df["scenario"]=="Current")]
                 .sort_values("Elec_Increase_TWh", ascending=False)["sector"].tolist())
    sec_labels = [SECTOR_DISPLAY.get(s, s.title()) for s in sec_order]
    # Horizontal x-tick labels read better than the previous 15° rotation,
    # but "Other Manufacturing" and "Smelting & Refining" are long enough to
    # collide with their neighbors at 0°, so those two are wrapped onto a
    # second line; the other (shorter) sector names are left on one line.
    _sec_two_line = {"Other Manufacturing": "Other\nManufacturing",
                      "Smelting & Refining": "Smelting &\nRefining"}
    sec_labels = [_sec_two_line.get(lbl, lbl) for lbl in sec_labels]
    x          = np.arange(len(sec_order))
    width      = 0.25

    fig, axes = plt.subplots(1, 2, figsize=(14, 6.5))
    fig.subplots_adjust(bottom=0.16, wspace=0.15)

    for row_idx, (scenario, sc_label) in enumerate(
            [("Current", "Current Measures"), ("Canada_Net_Zero", "Canada Net-Zero")]):
        scenario_df = sec_peak_df[sec_peak_df["scenario"] == scenario]
        ax = axes[row_idx]
        for i, stage in enumerate([1, 2, 3]):
            sub       = scenario_df[scenario_df["stage"] == stage]
            vals      = [sub.loc[sub["sector"]==s, "Elec_Increase_TWh"].sum() for s in sec_order]
            peak_vals = [sub.loc[sub["sector"]==s, "Coincident_Peak_Inc_GW"].sum() for s in sec_order]
            bars = ax.bar(x + (i-1)*width, vals, width,
                   color=STAGE_COLORS[stage], edgecolor="white", linewidth=0.5)
            ax.bar_label(bars, labels=[f"{v:.0f}" for v in peak_vals],
                         rotation=0, padding=2, fontsize=8)
        ax.set_xticks(x)
        ax.set_xticklabels(sec_labels, rotation=0, ha="center", fontsize=9)
        ax.margins(x=0.02)
        ax.set_title(sc_label, fontsize=13, fontweight="bold")
        ax.set_ylabel("Electricity increase (TWh / yr)")
        ax.grid(axis="y", alpha=0.3)
        ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    handles = [mpatches.Patch(color=STAGE_COLORS[s],
                label=f"Stage {s} – {['Low','Low+Med','All'][s-1]} heat "
                      f"({[2030,2040,2050][s-1]})")
               for s in [1,2,3]]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=10,
               bbox_to_anchor=(0.5, 0.0), frameon=True, edgecolor="black",
               facecolor="white", framealpha=1)
    plt.tight_layout(rect=[0.02, 0.08, 1, 1])
    plt.savefig(OUTPUT_DIR / "Fig_ElecIncrease_Subsector_Canada.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved: Fig_ElecIncrease_Subsector_Canada.png")

# ── Figure 6: Monthly load profile — national + by province ───────────────
if not df_monthly.empty:
    provinces_with_data = sorted(df_monthly["province"].dropna().unique())
    n_p   = len(provinces_with_data)
    ncols = 3
    nrows = (n_p + ncols) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(16, nrows * 3.8))
    axes_flat = axes.flatten()

    ax0  = axes_flat[0]
    nat_m = df_monthly.groupby("month")["heat_MWh"].sum().reindex(range(1,13), fill_value=0)
    ax0.bar(range(1,13), (nat_m.values / 1e6), color="#1976D2", edgecolor="white")
    ax0.set_xticks(range(1,13)); ax0.set_xticklabels(MONTH_LABELS, fontsize=8, rotation=45)
    ax0.set_ylabel("TWh"); ax0.set_title("Canada (all)", fontweight="bold")
    ax0.grid(axis="y", alpha=0.3)
    ax0.spines["top"].set_visible(False); ax0.spines["right"].set_visible(False)

    for i, prov in enumerate(provinces_with_data, start=1):
        ax   = axes_flat[i]
        sub  = (df_monthly[df_monthly["province"] == prov]
                .groupby("month")["heat_MWh"].sum()
                .reindex(range(1,13), fill_value=0))
        ax.bar(range(1,13), (sub.values / 1e6),
               color=PROV_COLORS.get(prov, "#90A4AE"), edgecolor="white")
        ax.set_xticks(range(1,13)); ax.set_xticklabels(MONTH_LABELS, fontsize=8, rotation=45)
        ax.set_ylabel("TWh")
        ax.set_title(PROVINCE_TO_ABBR_SAFE.get(prov, prov), fontweight="bold")
        ax.grid(axis="y", alpha=0.3)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    for j in range(n_p + 1, len(axes_flat)):
        axes_flat[j].set_visible(False)

    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "Fig_LoadProfile_Monthly.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved: Fig_LoadProfile_Monthly.png")

# ── Figure 7: Average hourly profile by day-of-week ───────────────────────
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
    plt.savefig(OUTPUT_DIR / "Fig_LoadProfile_DayOfWeek.png", dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved: Fig_LoadProfile_DayOfWeek.png")

# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("STAGE 9 OUTPUTS")
print("  peak_demand_increase_report.xlsx  (Sheets: see final manifest)")
print("  load_profiles_monthly.xlsx")
print("  load_profiles_unmatched_naics.xlsx")
print("  Fig_PeakDemand_Province.png")
print("  Fig_PeakDemand_Canada.png")
print("  Fig_ElecIncrease_Province.png")
print("  Fig_ElecIncrease_Canada.png")
print("  Fig_ElecIncrease_Subsector_Canada.png")
print("  Fig_LoadProfile_Monthly.png")
print("  Fig_LoadProfile_DayOfWeek.png")
print("="*70)
print("✓ Peak demand report complete.")

"""
STAGE 10 — US-NATIVE LCOH / BREAKEVEN GRID EF / MAC / ELECTRIFICATION POTENTIAL
STAGE 11 — CANADA vs. US COMPARISON FIGURES
================================================================================
Append this block to the end of the merged pipeline (after Stage 9). It
reuses every helper/constant already defined upstream (TEMP_FUELS,
BOILER_EFFICIENCY, fuel_pj_to_useful_heat, _scale_cost, breakeven,
NG_BOILER_PARAMS_USD, ELECTRODE_BOILER_PARAMS_USD, us_ng_price_usd_mmbtu,
us_elec_price_usd_kwh, nrel_temp_shares, resolve_bp_shares,
compute_blended_wef_eta_us, ANALYSIS_YEARS_US, ELECTRODE_EFF, MED_HIGH_ELEC_EFF,
DISCOUNT_RATE, LIFETIME, PJ_TO_KW, PJ_TO_MMBTU, GJ_PER_MMBTU, _elec_potential,
sizing_df, SC_LABELS, etc.).
IMPORTANT — this is genuinely a *US-native* analysis: it is run on every
US EPA GHGRP facility in scope (us_direct / us_scope below), independent of
whether that facility was ever used as a CA proxy match in Stage 1-2. It is
NOT the diagnostic USD column already attached to CA-matched rows in
ghgrp/sizing_df (those describe Canadian facilities priced as if they were
in the matched US state — this is the reverse: real US facilities, US
economics, US grid).
"""
