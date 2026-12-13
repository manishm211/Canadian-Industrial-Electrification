"""
06_lcoh_and_fossil_fuel_figures.py

STAGE 5 / 6 — LCOH grid figure (Fig02: 2 scenarios x 3 years, stacked NG-vs-
electrode-boiler cost components) for the combined CA dataset, then the
fossil-fuel displaced-vs-added calculation due to electrification. Writes
lcoh_results.xlsx; the fossil-fuel and Fig05 tables it builds are written by
Stages 7 and 9 into electrification_and_fossil_fuel_results.xlsx and
electricity_demand_and_peak_results.xlsx.

CORE LOGIC: the fossil-fuel displacement formula in Stage 6, which nets the
fuel displaced by electrification against the electricity added to serve it.

This file is one of the 14 stage files (01-10, with 03 and 08 split into a/b
parts, plus the 11_ and 12_ analysis stages). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('05_merge_reconciliation_shared_constants.py') via exec(), directly
# into THIS module's globals() dict (not runpy.run_path, which would build a
# separate globals dict per stage — that breaks any function defined in an
# earlier stage that reads a name only assigned in a later one, e.g.
# resolve_bp_shares_for_tier() [Stage 2] reading can_bp_lookup [Stage 3], a
# forward reference, valid because Python resolves function globals at
# call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   ANALYSIS_YEARS_CA, BASE_YEAR, BOILER_EFFICIENCY, LOW_PROCESS_ELEC_EFF, MED_HIGH_ELEC_EFF, ELECTRODE_EFF, LEVEL_YEAR, OUTPUT_DIR, PJ_TO_MMBTU, PROCESS_HEAT_EFFICIENCY, SC_LABELS, STAGE_TERMINAL_YEAR, STEAM_DIST_EFF, TEMP_FUELS, ca_naics_col, col, df, gdp_cur, gdp_nz, ghgrp, in_analysis_scope, mpatches, np, pd, plt, resolve_bp_shares, resolve_bp_shares_for_tier, sizing_df, sns, tier
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '05_merge_reconciliation_shared_constants.py'

_REQUIRED_NAMES = [
    'ABBR_TO_PROV',
    'ANALYSIS_YEARS_CA',
    'BASE_YEAR',
    'BOILER_EFFICIENCY',
    'LEVEL_YEAR',
    'LOW_PROCESS_ELEC_EFF',
    'MED_HIGH_ELEC_EFF',
    'ELECTRODE_EFF',
    'OUTPUT_DIR',
    'PJ_TO_MMBTU',
    'PROVINCES',
    'PROCESS_HEAT_EFFICIENCY',
    'SC_LABELS',
    'STAGE_PLOT_YEARS',
    'STAGE_TERMINAL_YEAR',
    'STEAM_DIST_EFF',
    'TEMP_FUELS',
    'all_ca_breakeven_df',
    'lcoh_facility_df',
    'write_multisheet_workbook',
    'ca_naics_col',
    'col',
    'df',
    'ef_cur',
    'ef_nz',
    'gdp_cur',
    'gdp_nz',
    'ghgrp',
    'in_analysis_scope',
    'mpatches',
    'np',
    'pd',
    'plt',
    'resolve_bp_shares',
    'resolve_bp_shares_for_tier',
    'sizing_df',
    'sns',
    'tier',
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
        f"Auto-chain for 06_lcoh_and_fossil_fuel_figures.py did not produce required name(s): {_missing}. "
        f"Check 05_merge_reconciliation_shared_constants.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

# STAGE 5: LCOH FIGURES (combined CA dataset)
# ═════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70); print("STAGE 5 - LCOH Figures (combined dataset)"); print("=" * 70)

plt.rcParams.update({"font.size": 16, "axes.titlesize": 18, "axes.labelsize": 18,
                     "xtick.labelsize": 15, "ytick.labelsize": 15, "legend.fontsize": 16})
SECTOR_DISPLAY = {"pulp and paper": "Pulp & Paper", "smelting and refining": "Smelting & Refining",
                   "chemicals": "Chemicals", "other manufacturing": "Other Manufacturing",
                   "iron and steel": "Iron & Steel", "cement": "Cement"}

# Canada — CAD, no conversion needed
sizing_df["_sector_for_bars"] = sizing_df["sector"]

# ── Fig02: combined LCOH grid, 2 scenarios (rows) x 3 years (cols), 1 shared legend ──
# Stacked bar chart of mean NG-boiler vs. electrode-boiler LCOH by subsector,
# split into capital / fixed O&M / variable (fuel or electricity) cost
# components, drawn into a shared 2x3 grid of axes (Current/Net-Zero x
# 2030/2040/2050) with one legend for the 6 cost components, mirroring the
# MAC-curve grid figures (plot_mac_curves) below. Unlike those MAC/
# electrification-potential figures, every column here covers the SAME
# all-tiers boiler heat (GDP-scaled to that year) — there is no partial-
# heat-tier "Stage" scoping for LCOH, only the boiler load's magnitude and
# NG/electricity prices changing by year (see Stage 3d,
# 05_merge_reconciliation_shared_constants.py).

# Sector labels long enough to collide at 0° rotation get wrapped onto a
# second line (shared by both Fig02's bar chart and Fig03's boxplot below).
_FIGJ_TWO_LINE_LABELS = {"Other Manufacturing": "Other\nManufacturing",
                          "Smelting & Refining": "Smelting &\nRefining"}

def _draw_lcoh_ax(ax, df, ng_col, eb_col, ng_comp_cols, eb_comp_cols,
                   sector_col, sector_display_map, fx_to_cad=1.0,
                   heat_weighted=False, weight_col="Boiler_Useful_Heat_PJ"):
    """Stacked NG-vs-electrode LCOH bars by subsector. Facilities outside
    1.5x IQR of a subsector's LCOH are trimmed first. With heat_weighted=False
    each bar is the unweighted mean of the trimmed facilities and the whiskers
    are the 25th/75th percentiles of the untrimmed facilities. With
    heat_weighted=True each bar is the boiler-heat-weighted mean of the trimmed
    facilities (equal to their total present-value cost / total present-value
    heat) and the whiskers are the unweighted 25th/75th percentiles of those
    same trimmed facilities."""
    from scipy import stats as _scipy_stats
    all_cols = [sector_col, ng_col, eb_col] + list(ng_comp_cols) + list(eb_comp_cols) + [weight_col]
    d = df[all_cols].copy()
    d.columns = ["Subsector", "NG", "Electrode",
                 "NG_Capital", "NG_FixedOM", "NG_Variable",
                 "EB_Capital", "EB_FixedOM", "EB_Variable", "Heat"]
    for c in ["NG", "Electrode", "NG_Capital", "NG_FixedOM", "NG_Variable",
              "EB_Capital", "EB_FixedOM", "EB_Variable"]:
        d[c] = d[c] * fx_to_cad
    d["Subsector"] = d["Subsector"].map(sector_display_map).fillna(d["Subsector"])

    def _stack_stats(sub, total_col, comp_cols):
        s = sub[total_col].dropna()
        if s.empty:
            return None
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        keep = s[(s >= q1 - 1.5 * iqr) & (s <= q3 + 1.5 * iqr)].index
        filt = sub.loc[keep]
        n = len(filt)
        if n == 0:
            return None
        ci = np.nan
        if n >= 2:
            se = _scipy_stats.sem(filt[total_col])
            ci = se * _scipy_stats.t.ppf(0.975, df=n - 1)
        # Unweighted bars: p25/p75 are the facility-level percentiles of the
        # raw (pre-fence) distribution. Heat-weighted bars: p25/p75 are
        # unweighted percentiles of the same fenced facilities the bar is
        # computed from. "ci" (the SEM x t CI on the unweighted fenced mean)
        # is exported with the figure data but not drawn; only p25/p75 is
        # plotted, as a normal capped error bar (see ax.errorbar below).
        if heat_weighted:
            _w = filt["Heat"].fillna(0.0)
            if _w.sum() <= 0:
                _w = pd.Series(1.0, index=filt.index)

            def _central(col):
                _ok = filt[col].notna()
                return (float(np.average(filt.loc[_ok, col], weights=_w[_ok]))
                        if _ok.any() and _w[_ok].sum() > 0 else np.nan)
            _p25, _p75 = filt[total_col].quantile(0.25), filt[total_col].quantile(0.75)
        else:
            def _central(col):
                return filt[col].mean()
            _p25, _p75 = q1, q3
        out = {"total": _central(total_col), "ci": ci, "n": n,
               "unweighted_total": filt[total_col].mean(),
               "p25": _p25, "p75": _p75}
        for c in comp_cols:
            out[c] = _central(c)
        return out

    ng_comp = ["NG_Capital", "NG_FixedOM", "NG_Variable"]
    eb_comp = ["EB_Capital", "EB_FixedOM", "EB_Variable"]
    rows = {}
    for subsector, sub in d.groupby("Subsector"):
        ng_stats = _stack_stats(sub, "NG", ng_comp)
        eb_stats = _stack_stats(sub, "Electrode", eb_comp)
        if ng_stats is None and eb_stats is None:
            continue
        rows[subsector] = {"ng": ng_stats, "eb": eb_stats}
    if not rows:
        return rows

    order = sorted(rows.keys(), key=lambda s: rows[s]["ng"]["total"]
                    if rows[s]["ng"] is not None else 0)
    x = np.arange(len(order)); w = 0.35

    comp_style = [
        ("Capital",  "Capital",       "#0B3C8A", "#8C2D04", None),
        ("FixedOM",  "Fixed O&M",     "#5DA5DA", "#F28E2B", None),
        ("Variable", "Variable/Fuel", "#CFE2F3", "#FDD0A2", None),
    ]
    ng_bottom = np.zeros(len(order)); eb_bottom = np.zeros(len(order))
    for part, label, ng_color, eb_color, hatch in comp_style:
        ng_vals = np.array([rows[s]["ng"][f"NG_{part}"] if rows[s]["ng"] else 0 for s in order])
        eb_vals = np.array([rows[s]["eb"][f"EB_{part}"] if rows[s]["eb"] else 0 for s in order])
        ax.bar(x - w/2, ng_vals, w, bottom=ng_bottom, color=ng_color,
               edgecolor="black", linewidth=0.5, hatch=hatch,
               label=f"NG Boiler – {label}")
        ax.bar(x + w/2, eb_vals, w, bottom=eb_bottom, color=eb_color,
               edgecolor="black", linewidth=0.5, hatch=hatch,
               label=f"Electrode Boiler – {label}")
        ng_bottom += ng_vals; eb_bottom += eb_vals

    ng_total = np.array([rows[s]["ng"]["total"] if rows[s]["ng"] else np.nan for s in order])
    eb_total = np.array([rows[s]["eb"]["total"] if rows[s]["eb"] else np.nan for s in order])
    ng_p25   = np.array([rows[s]["ng"]["p25"]   if rows[s]["ng"] else np.nan for s in order])
    ng_p75   = np.array([rows[s]["ng"]["p75"]   if rows[s]["ng"] else np.nan for s in order])
    eb_p25   = np.array([rows[s]["eb"]["p25"]   if rows[s]["eb"] else np.nan for s in order])
    eb_p75   = np.array([rows[s]["eb"]["p75"]   if rows[s]["eb"] else np.nan for s in order])
    # Facility-level 25th-75th percentile whiskers, drawn as a normal
    # capped error bar and left out of the legend (no label=) to keep the
    # legend to the stacked-bar components.
    ng_iqr_lo = np.nan_to_num(ng_total - ng_p25); ng_iqr_hi = np.nan_to_num(ng_p75 - ng_total)
    eb_iqr_lo = np.nan_to_num(eb_total - eb_p25); eb_iqr_hi = np.nan_to_num(eb_p75 - eb_total)
    ax.errorbar(x - w/2, ng_total, yerr=[ng_iqr_lo, ng_iqr_hi],
                fmt="none", color="black", capsize=3, linewidth=1.0, zorder=5)
    ax.errorbar(x + w/2, eb_total, yerr=[eb_iqr_lo, eb_iqr_hi],
                fmt="none", color="black", capsize=3, linewidth=1.0, zorder=5)

    ax.set_xticks(x)
    # Horizontal labels; "Other
    # Manufacturing" and "Smelting & Refining" are long enough to collide
    # with their neighbors at 0°, so those two are wrapped onto a second
    # line (matches the same two-line treatment used in the subsector
    # electricity-increase figure).
    _figj_two_line = _FIGJ_TWO_LINE_LABELS
    ax.set_xticklabels([_figj_two_line.get(lbl, lbl) for lbl in order],
                        rotation=0, ha="center", fontsize=9.5)
    ax.grid(axis="y", alpha=0.3)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    tallest = np.nanmax(np.concatenate([ng_p75, eb_p75]))
    if np.isfinite(tallest) and tallest > 0:
        ax.set_ylim(0, tallest * 1.15)
    return rows

# Column years match the MAC/electrification-potential "Stage" milestones
# (2030/2040/2050) for report consistency, but unlike those figures, LCOH
# here always covers the SAME all-tiers boiler heat in every column — there
# is no partial-heat-tier scoping for LCOH, only the boiler load growing via
# GDP scaling and NG/electricity prices changing by year. So these columns
# are labeled by year alone, not "Stage N", to avoid implying a heat-tier
# subset that doesn't apply to this figure.
_FIGJ_GRID_YEARS = [2030, 2040, 2050]
_figj_letters = "abcdef"
# Fig02 plots heat-weighted bars (the unweighted trimmed mean is carried in the
# data table alongside, as Unweighted_Mean_LCOH_CAD_per_GJ).
for _fj_heat, _fj_png, _fj_ylabel, _fj_mean_key in [
        (True, "Fig02_LCOH_NG_vs_Electrode_Boiler.png",
         "Heat-weighted mean LCOH (2025 CAD/GJ)", "Heat_Weighted_Mean_LCOH_CAD_per_GJ")]:
    _figj_mean_export_rows = []
    fig, axes = plt.subplots(2, 3, figsize=(20, 11.5), sharey=False)
    for row_idx, (sc, sc_label) in enumerate(
            [("Current", "Current Measures"), ("Global_Net_Zero", "Global Net-Zero")]):
        for col_idx, year_g in enumerate(_FIGJ_GRID_YEARS):
            ax = axes[row_idx, col_idx]
            _panel_rows = _draw_lcoh_ax(
                ax,
                sizing_df[sizing_df["naics_original"].apply(in_analysis_scope)],
                f"NG_Boiler_LCOH_CAD_GJ_{sc}_{year_g}",
                f"Electrode_Boiler_LCOH_CAD_GJ_{sc}_{year_g}",
                (f"NG_Boiler_LCOH_CAD_Capital_per_GJ_{sc}_{year_g}",
                 f"NG_Boiler_LCOH_CAD_FixedOM_per_GJ_{sc}_{year_g}",
                 f"NG_Boiler_LCOH_CAD_Variable_per_GJ_{sc}_{year_g}"),
                (f"Electrode_Boiler_LCOH_CAD_Capital_per_GJ_{sc}_{year_g}",
                 f"Electrode_Boiler_LCOH_CAD_FixedOM_per_GJ_{sc}_{year_g}",
                 f"Electrode_Boiler_LCOH_CAD_Variable_per_GJ_{sc}_{year_g}"),
                "_sector_for_bars", SECTOR_DISPLAY,
                heat_weighted=_fj_heat)
            for _subsector, _d in (_panel_rows or {}).items():
                for _tech, _key in [("NG Boiler", "ng"), ("Electrode Boiler", "eb")]:
                    _stats = _d.get(_key)
                    if _stats is None:
                        continue
                    _figj_mean_export_rows.append({
                        "Subsector": _subsector, "Scenario": sc_label, "Year": year_g,
                        "Technology": _tech,
                        _fj_mean_key: _stats["total"],
                        "Unweighted_Mean_LCOH_CAD_per_GJ": _stats["unweighted_total"],
                        "CI95_of_Unweighted_Mean_CAD_per_GJ": _stats["ci"],
                        "Facility_P25_CAD_per_GJ": _stats["p25"],
                        "Facility_P75_CAD_per_GJ": _stats["p75"],
                        "N_facilities_after_1p5xIQR_trim": _stats["n"],
                    })
            ax.set_xlabel(f"{_figj_letters[row_idx * 3 + col_idx]}. {year_g} ({sc_label})",
                          fontsize=12, fontweight="bold")
            if col_idx == 0:
                # The scenario name is in the per-panel caption above, so this
                # label is just the axis unit.
                ax.set_ylabel(_fj_ylabel, fontsize=12.5)
        # Share one y-axis scale across all three years within this scenario row,
        # so bar heights are directly comparable year-to-year (each row keeps
        # its own scale independent of the other row, since Current and Net-Zero
        # LCOH ranges differ substantially by 2050).
        _row_ymax = max(axes[row_idx, c].get_ylim()[1] for c in range(3))
        for c in range(3):
            axes[row_idx, c].set_ylim(0, _row_ymax)
    # Single shared legend, built from one panel's handles (identical across all panels).
    _legend_handles, _legend_labels = axes[0, 0].get_legend_handles_labels()
    _legend_order = [0, 2, 4, 1, 3, 5]
    fig.legend([_legend_handles[i] for i in _legend_order],
               [_legend_labels[i]  for i in _legend_order],
               loc="lower center", ncol=6, frameon=True, edgecolor="black",
               facecolor="white", framealpha=1, fontsize=10,
               bbox_to_anchor=(0.5, 0.0))
    plt.tight_layout(rect=[0, 0.035, 1, 1])
    plt.savefig(OUTPUT_DIR / _fj_png, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved: {_fj_png}")

    # Bar-height mean (1.5xIQR-fenced), the unweighted fenced mean, the
    # facility-level p25/p75 (matching the error bars) and the 95% CI on the
    # unweighted fenced mean (not plotted), one row per
    # subsector/scenario/year/technology.
    figj_mean_df = pd.DataFrame(_figj_mean_export_rows).sort_values(
        ["Subsector", "Scenario", "Year", "Technology"]
    )

# ── Fig03: same grid, but boxplots of the raw facility-level LCOH instead of
# mean + facility-percentile-whisker stacked bars. Fig02 above deliberately
# IQR-trims outliers before averaging (see _stack_stats) so the "typical
# facility" comparison isn't skewed by a handful of extreme sizing_df rows --
# the right call for Fig02's purpose, but it also means Fig02's own error bars
# are the p25/p75 of that TRIMMED subset, not the full facility population --
# so Fig02 says nothing about the outliers it just removed. Fig03 shows the
# same NG-boiler-vs-electrode-boiler-by-subsector comparison with NO
# trimming -- full IQR box, 1.5xIQR whiskers, and outliers plotted as
# points -- so a reader can see the real, untrimmed facility-to-facility
# spread behind each of Fig02's bars (e.g. Chemicals' NG-boiler box is far
# wider than its electrode-boiler box, which Fig02's bar heights alone don't
# convey).
def _draw_lcoh_box_ax(ax, df, ng_col, eb_col, sector_col, sector_display_map):
    d = df[[sector_col, ng_col, eb_col, "Boiler_Useful_Heat_PJ"]].copy()
    d.columns = ["Subsector", "NG", "Electrode", "Heat"]
    d["Subsector"] = d["Subsector"].map(sector_display_map).fillna(d["Subsector"])

    # Drop subsectors with no LCOH data at all for either technology (e.g.
    # Cement, whose GHGRP-reported heat is 100% kiln/process rather than
    # boiler load -- same subsectors Fig02's _stack_stats silently skips).
    groups = {s: sub for s, sub in d.groupby("Subsector")
              if sub["NG"].notna().any() or sub["Electrode"].notna().any()}
    if not groups:
        return None, None, []
    order = sorted(groups.keys(), key=lambda s: groups[s]["NG"].median())
    x = np.arange(len(order)); w = 0.32
    ng_data = [groups[s]["NG"].dropna().values for s in order]
    eb_data = [groups[s]["Electrode"].dropna().values for s in order]

    flier_props = dict(marker="o", markersize=3, markerfacecolor="none", alpha=0.5)

    def _fenced_mean(sub, col):
        """Boiler-heat-weighted mean of the 1.5x-IQR-fenced facilities, the
        same statistic Fig02's bar shows for this subsector/technology (the
        fence is applied to this box's own facilities, so it can differ from
        the whisker fence only in which points it keeps, not in the data)."""
        s = sub[col].dropna()
        if s.empty:
            return np.nan
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        keep = s[(s >= q1 - 1.5 * iqr) & (s <= q3 + 1.5 * iqr)].index
        w = sub.loc[keep, "Heat"].fillna(0.0)
        if w.sum() <= 0:
            return float(sub.loc[keep, col].mean())
        return float(np.average(sub.loc[keep, col], weights=w))

    ng_means = [_fenced_mean(groups[s], "NG") for s in order]
    eb_means = [_fenced_mean(groups[s], "Electrode") for s in order]
    # showmeans + meanprops: an explicit diamond marker for the MEAN of each
    # box, distinct from the box's own median line (the dark horizontal
    # line matplotlib draws by default) and distinct from the small circular
    # "flier" markers above/below the whiskers, which are individual
    # OUTLIER facility values -- not means, and not one-per-facility either
    # (see the module note above _draw_lcoh_box_ax for why some sectors show
    # many fliers and others show none).
    bp_ng = ax.boxplot(ng_data, positions=x - w / 2, widths=w * 0.85, patch_artist=True,
                        showmeans=False,
                        flierprops=dict(flier_props, markeredgecolor="#0B3C8A"),
                        medianprops=dict(color="#0B3C8A", linewidth=1.6),
                        boxprops=dict(facecolor="#CFE2F3", edgecolor="#0B3C8A"),
                        whiskerprops=dict(color="#0B3C8A"), capprops=dict(color="#0B3C8A"))
    bp_eb = ax.boxplot(eb_data, positions=x + w / 2, widths=w * 0.85, patch_artist=True,
                        showmeans=False,
                        flierprops=dict(flier_props, markeredgecolor="#8C2D04"),
                        medianprops=dict(color="#8C2D04", linewidth=1.6),
                        boxprops=dict(facecolor="#FDD0A2", edgecolor="#8C2D04"),
                        whiskerprops=dict(color="#8C2D04"), capprops=dict(color="#8C2D04"))
    for xi, m in zip(x - w / 2, ng_means):
        if pd.notna(m):
            ax.plot(xi, m, marker="D", markersize=5, markerfacecolor="white",
                    markeredgecolor="#0B3C8A", markeredgewidth=1.3, zorder=5)
    for xi, m in zip(x + w / 2, eb_means):
        if pd.notna(m):
            ax.plot(xi, m, marker="D", markersize=5, markerfacecolor="white",
                    markeredgecolor="#8C2D04", markeredgewidth=1.3, zorder=5)

    ax.set_xticks(x)
    ax.set_xticklabels([_FIGJ_TWO_LINE_LABELS.get(lbl, lbl) for lbl in order],
                        rotation=0, ha="center", fontsize=9.5)
    ax.grid(axis="y", alpha=0.3)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    # Median (the box's own line) + fenced mean (the diamond marker) + n --
    # the two summary statistics this panel actually plots, per subsector/
    # technology, for export.
    export_rows = []
    for s, ng_arr, eb_arr, ng_m, eb_m in zip(order, ng_data, eb_data, ng_means, eb_means):
        if ng_arr.size:
            export_rows.append({"Subsector": s, "Technology": "NG Boiler",
                                 "Median_LCOH_CAD_per_GJ": float(np.median(ng_arr)),
                                 "Heat_Weighted_Mean_LCOH_CAD_per_GJ": (float(ng_m) if pd.notna(ng_m) else np.nan),
                                 "N_facilities": int(ng_arr.size)})
        if eb_arr.size:
            export_rows.append({"Subsector": s, "Technology": "Electrode Boiler",
                                 "Median_LCOH_CAD_per_GJ": float(np.median(eb_arr)),
                                 "Heat_Weighted_Mean_LCOH_CAD_per_GJ": (float(eb_m) if pd.notna(eb_m) else np.nan),
                                 "N_facilities": int(eb_arr.size)})
    return bp_ng, bp_eb, export_rows

fig, axes = plt.subplots(2, 3, figsize=(20, 11.5), sharey=False)
_figj2_summary_export_rows = []
for row_idx, (sc, sc_label) in enumerate(
        [("Current", "Current Measures"), ("Global_Net_Zero", "Global Net-Zero")]):
    for col_idx, year_g in enumerate(_FIGJ_GRID_YEARS):
        ax = axes[row_idx, col_idx]
        bp_ng, bp_eb, _panel_export_rows = _draw_lcoh_box_ax(
            ax,
            sizing_df[sizing_df["naics_original"].apply(in_analysis_scope)],
            f"NG_Boiler_LCOH_CAD_GJ_{sc}_{year_g}",
            f"Electrode_Boiler_LCOH_CAD_GJ_{sc}_{year_g}",
            "_sector_for_bars", SECTOR_DISPLAY)
        for _r in _panel_export_rows:
            _figj2_summary_export_rows.append({**_r, "Scenario": sc_label, "Year": year_g})
        ax.set_xlabel(f"{_figj_letters[row_idx * 3 + col_idx]}. {year_g} ({sc_label})",
                      fontsize=13.5, fontweight="bold")
        if col_idx == 0:
            ax.set_ylabel("LCOH (2025 CAD/GJ)", fontsize=14)
    _row_ymax = max(axes[row_idx, c].get_ylim()[1] for c in range(3))
    for c in range(3):
        axes[row_idx, c].set_ylim(0, _row_ymax)
import matplotlib.lines as mlines
_box_handles = [bp_ng["boxes"][0], bp_eb["boxes"][0],
                mlines.Line2D([], [], marker="D", linestyle="None", markersize=6,
                               markerfacecolor="white", markeredgecolor="black",
                               markeredgewidth=1.3, label="Heat-weighted mean"),
                mlines.Line2D([], [], marker="o", linestyle="None", markersize=5,
                               markerfacecolor="none", markeredgecolor="black",
                               alpha=0.6, label="Outlier facility")]
fig.legend(_box_handles, ["NG Boiler", "Electrode Boiler", "Heat-weighted mean", "Outlier facility"],
           loc="lower center", ncol=4,
           frameon=True, edgecolor="black", facecolor="white", framealpha=1,
           fontsize=13.5, bbox_to_anchor=(0.5, 0.0))
plt.tight_layout(rect=[0, 0.035, 1, 1])
plt.savefig(OUTPUT_DIR / "Fig03_LCOH_Boxplot_by_Subsector.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: Fig03_LCOH_Boxplot_by_Subsector.png")

# ── Facility-level LCOH values behind Fig03, one row per facility per
# subsector/scenario/year/technology -- the exact (unfiltered, untrimmed)
# numbers each box/whisker/outlier-point in Fig03 is drawn from, scoped to
# the same in_analysis_scope facilities and SECTOR_DISPLAY subsector labels
# the figure itself uses. (The Facility_LCOH_Combined sheet of
# lcoh_results.xlsx carries these same LCOH columns, but for every GHGRP
# facility regardless of analysis scope and without the figure's own
# subsector grouping -- the Fig03 sheets are scoped and shaped to match
# Fig03 one-for-one.)
_figj2_scope_df = sizing_df[sizing_df["naics_original"].apply(in_analysis_scope)].copy()
_figj2_export_rows = []
for _sc, _sc_label in [("Current", "Current Measures"), ("Global_Net_Zero", "Global Net-Zero")]:
    for _yr in _FIGJ_GRID_YEARS:
        _ng_col = f"NG_Boiler_LCOH_CAD_GJ_{_sc}_{_yr}"
        _eb_col = f"Electrode_Boiler_LCOH_CAD_GJ_{_sc}_{_yr}"
        if _ng_col not in _figj2_scope_df.columns or _eb_col not in _figj2_scope_df.columns:
            continue
        _d = _figj2_scope_df[["facility_id", "_sector_for_bars", _ng_col, _eb_col]].copy()
        _d["Subsector"] = _d["_sector_for_bars"].map(SECTOR_DISPLAY).fillna(_d["_sector_for_bars"])
        _d["Scenario"] = _sc_label
        _d["Year"] = _yr
        for _tech, _col in [("NG Boiler", _ng_col), ("Electrode Boiler", _eb_col)]:
            _t = _d[["facility_id", "Subsector", "Scenario", "Year", _col]].dropna(subset=[_col])
            _t = _t.rename(columns={_col: "LCOH_CAD_per_GJ"})
            _t["Technology"] = _tech
            _figj2_export_rows.append(_t)
_figj2_export_df = pd.concat(_figj2_export_rows, ignore_index=True)[
    ["facility_id", "Subsector", "Scenario", "Year", "Technology", "LCOH_CAD_per_GJ"]
].sort_values(["Subsector", "Scenario", "Year", "Technology", "facility_id"])
# Median (box line) + heat-weighted fenced mean (diamond marker) + n, one row per
# subsector/scenario/year/technology -- the two summary statistics Fig03
# actually plots, alongside the raw facility values above.
_figj2_summary_export_df = pd.DataFrame(_figj2_summary_export_rows)[
    ["Subsector", "Scenario", "Year", "Technology",
     "Median_LCOH_CAD_per_GJ", "Heat_Weighted_Mean_LCOH_CAD_per_GJ", "N_facilities"]
].sort_values(["Subsector", "Scenario", "Year", "Technology"])
# ── One workbook for every LCOH calculation ──────────────────────────────────
write_multisheet_workbook(OUTPUT_DIR / "lcoh_results.xlsx", [
    ("Facility_LCOH_Combined", lcoh_facility_df,
     "Facility-level LCOH (NG boiler vs electrode boiler): 2023 base-year LCOH plus the scenario/year LCOH columns "
     "(real 2025 CAD/GJ), with heat and boiler capacity, for every Canadian GHGRP facility"),
    ("Fig02_Mean_LCOH_by_Subsector", figj_mean_df,
     "Values behind Fig02: heat-weighted and unweighted mean LCOH per subsector, scenario, year and technology, with "
     "facility P25/P75 whiskers (1.5xIQR-trimmed)"),
    ("Fig03_Facility_LCOH", _figj2_export_df,
     "Values behind Fig03: untrimmed facility-level LCOH per subsector, scenario, year and technology"),
    ("Fig03_Median_WtdMean", _figj2_summary_export_df,
     "Fig03 summary statistics: median and heat-weighted mean LCOH per subsector, scenario, year and technology"),
])
print("  Saved: lcoh_results.xlsx")

# ── Fig 2: breakeven grid-EF margin heatmap (Canada) ─────────────────────────
# Uses only Canadian data (all_ca_breakeven_df + the provincial grid-EF tables),
# so it is grouped with the other Canadian LCOH/breakeven figures.
def plot_breakeven_margin_heatmaps(fac_all, ef_cur, ef_nz,
                          out_path=None):
    """
    Two-panel heatmap (Current vs Net-Zero) of:
        margin = breakeven grid EF − actual grid EF   (kg CO2e / kWh)
 
    Green  (+margin) → electrification reduces emissions
    Red    (−margin) → fossil fuel is still the lower-emission choice
    Parameters
    ----------
    fac_all : pd.DataFrame
        Combined CA breakeven frame (all_ca_breakeven_df).  Must have columns:
        scenario, year, province (Title Case), Blended_EF_fuel_kg_per_MMBtu,
        Blended_eta_boiler, Blended_elec_eff.
    ef_cur, ef_nz : pd.DataFrame
        Grid-EF CSVs loaded upstream (columns: Year + province abbrs AB BC …).
    """
    if out_path is None:
        out_path = OUTPUT_DIR / "Fig04_Breakeven_Margin_Heatmap.png"
    required = {"scenario", "year", "province",
                "Blended_EF_fuel_kg_per_MMBtu",
                "Blended_eta_boiler", "Blended_elec_eff"}
    missing = required - set(fac_all.columns)
    if missing:
        print(f"  [plot_breakeven_margin_heatmaps] Missing columns: {missing} — skipping."); return
 
    # Electrification only begins in 2030 (2023 is the historical/base year,
    # not a stage), so the breakeven margin heatmap only ever shows the three
    # electrification-stage years, regardless of what STAGE_PLOT_YEARS (which
    # also carries the 2023 base year for other uses) contains.
    _heatmap_years = [yr for yr in STAGE_PLOT_YEARS if yr != 2023]

    def build_matrix(fac_sub, ef_df):
        mat = pd.DataFrame(index=PROVINCES, columns=_heatmap_years, dtype=float)
        for abbr in PROVINCES:
            prov_full = ABBR_TO_PROV[abbr]
            for yr in _heatmap_years:
                sub = fac_sub[
                    (fac_sub["year"]     == yr) &
                    (fac_sub["province"] == prov_full)
                ]
                if sub.empty:
                    mat.loc[abbr, yr] = np.nan; continue
                # breakeven grid EF: the grid EF at which electrode boiler
                # emissions equal fossil boiler emissions
                #   fuel_ef [kg/MMBtu] / (eta_boiler * CONV_FACTOR [kWh/MMBtu])
                #   × elec_eff  →  kg CO2e / kWh of grid electricity
                be_ef = (
                    sub["Blended_EF_fuel_kg_per_MMBtu"]
                    / (sub["Blended_eta_boiler"] * CONV_FACTOR)
                    * sub["Blended_elec_eff"]
                ).mean()
                r = ef_df[ef_df["Year"] == yr]
                grid_ef = float(r[abbr].values[0]) if (not r.empty and abbr in r.columns) else np.nan
                mat.loc[abbr, yr] = round(be_ef - grid_ef, 4)
        return mat.astype(float)
    mat_cur = build_matrix(fac_all[fac_all["scenario"] == "Current"],         ef_cur)
    mat_nz  = build_matrix(fac_all[fac_all["scenario"] == "Global_Net_Zero"], ef_nz)
    abs_max = max(
        mat_cur.abs().max().max() if not mat_cur.isnull().all().all() else 0,
        mat_nz.abs().max().max()  if not mat_nz.isnull().all().all()  else 0,)
    vmax = abs_max * 1.05 if abs_max > 0 else 0.1
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for ax, mat, title in [
        (axes[0], mat_cur, "a. Current Measures"),
        (axes[1], mat_nz,  "b. Global Net-Zero"),
    ]:
        sns.heatmap(
            mat, ax=ax, cmap="RdYlGn", center=0, vmin=-vmax, vmax=vmax,
            annot=True, fmt=".3f", linewidths=0.5,
            cbar_kws={"label": r"Margin (kg CO$_2$e/kWh)"},
        )
        ax.set_xlabel(title, fontsize=12, fontweight="bold", labelpad=10)
        ax.set_ylabel("Province", fontsize=12)
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved: {out_path}")
# Stage 5/6 sets larger global font sizes (plt.rcParams block above) than the
# Stage 11 settings this figure was designed under, so they are pinned here to
# keep the figure's appearance unchanged.
with plt.rc_context({"axes.labelsize": 12.0, "axes.titlesize": 13.0, "figure.dpi": 150.0,
                     "font.size": 12.0, "legend.fontsize": 12.0,
                     "xtick.labelsize": 10.0, "ytick.labelsize": 10.0}):
    plot_breakeven_margin_heatmaps(all_ca_breakeven_df, ef_cur, ef_nz)

# ══════════════════════════════════════════════════════════════════════════════
# STAGE 6 – FOSSIL FUEL CHANGE DUE TO ELECTRIFICATION
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STAGE 6 – Fossil Fuel Change Due to Electrification")
print("=" * 70)

GWH_PER_PJ = 1e12 / (3.6e9)   # 277.778 GWh per PJ

STAGE6_SCENARIOS = {
    "Current":         "Current Measures",
    # electricity-generation-2023.csv is CER's 2023-vintage generation-mix
    # data, which includes a "Global Net-zero" scenario ("Canada achieves
    # net-zero emissions by 2050 and the rest of the world reduces
    # emissions enough to limit warming to 1.5C, by 2050" -- per
    # ef2023-data-dictionary.csv), the real match for this pipeline's
    # Global_Net_Zero key.
    "Global_Net_Zero": "Global Net-zero",
}
FOSSIL_VARS      = {"Coal & Coke", "Natural Gas", "Oil"}
# (Vintage-year stage timing comes from the shared STAGE_LEVELS/LEVEL_YEAR
# in 05_merge_reconciliation_shared_constants.py, used inside
# compute_stage6_results() below.)

gen_df = pd.read_csv("electricity-generation-2023.csv")
dem_df = pd.read_csv("end-use-demand-2023.csv")
gen_df.columns = gen_df.columns.str.strip()
dem_df.columns = dem_df.columns.str.strip()
print(f"  Generation file: {gen_df.shape}")
print(f"  Demand file:     {dem_df.shape}")

def get_total_electricity_output_gwh(dem_df, scenario_label, year):
    mask = (
        (dem_df["Scenario"] == scenario_label) &
        (dem_df["Variable"] == "Electricity") &
        (dem_df["Year"] == year)
    )
    sub = dem_df[mask].copy()
    if sub.empty:
        return np.nan
    canada = sub[sub["Region"].str.strip().str.lower() == "canada"]
    if not canada.empty:
        total_pj = pd.to_numeric(canada["Value"], errors="coerce").sum()
    else:
        total_pj = pd.to_numeric(
            sub[sub["Region"].str.strip().str.lower() != "canada"]["Value"],
            errors="coerce").sum()
    return total_pj * GWH_PER_PJ

def get_fossil_input_gwh(gen_df, scenario_label, year):
    mask = (
        (gen_df["Scenario"] == scenario_label) &
        (gen_df["Region"].str.strip().str.lower() == "canada") &
        (gen_df["Variable"].isin(FOSSIL_VARS)) &
        (gen_df["Year"] == year)
    )
    sub = gen_df[mask]
    if sub.empty:
        return 0.0
    return pd.to_numeric(sub["Value"], errors="coerce").sum()

fossil_intensity = {}
fossil_input_pj  = {}
for sc_key, sc_label in STAGE6_SCENARIOS.items():
    rows, rows_pj = {}, {}
    for year in ANALYSIS_YEARS_CA:
        ff_gwh   = get_fossil_input_gwh(gen_df, sc_label, year)
        elec_gwh = get_total_electricity_output_gwh(dem_df, sc_label, year)
        intensity = (ff_gwh / elec_gwh
                     if (elec_gwh and not np.isnan(elec_gwh) and elec_gwh > 0) else np.nan)
        rows[year]    = intensity
        rows_pj[year] = ff_gwh / GWH_PER_PJ
    fossil_intensity[sc_key] = pd.Series(rows)
    fossil_input_pj[sc_key]  = pd.Series(rows_pj)

def compute_stage6_results(sizing_df, gdp, fossil_intensity_series, scenario_key):
    # Guard: ca_naics_col must be present so resolve_bp_shares_for_tier can
    # look up the Canadian NAICS for unmatched facilities. A missing column
    # would silently fall through to the TIER_BP_DEFAULT fallback with no warning.
    if ca_naics_col not in sizing_df.columns:
        raise KeyError(
            f"compute_stage6_results: expected column '{ca_naics_col}' in "
            f"sizing_df (needed for NRCan-first boiler/process split). "
            f"Available columns: {list(sizing_df.columns)}")
    rows = []
    # VINTAGE-YEAR timing (consistent with Stage 7/8's compute_facility_mac):
    # Low-tier fossil/electricity quantities are always scaled to
    # LEVEL_YEAR["Low"] (2030), Medium to LEVEL_YEAR["Medium"] (2040), High
    # to LEVEL_YEAR["High"] (2050) — independent of which `year` this outer
    # loop is currently on. Only elec_base_pj (the facility's own PRE-
    # EXISTING, non-heat electricity load) tracks the loop's `year`, since
    # it's a general "by this year, other/unrelated load will have grown to
    # X" snapshot, not a heat-tier conversion.
    _LEVEL_SCALE_S6 = {
        level: (float(gdp.loc[yr]) / float(gdp.loc[BASE_YEAR]) if yr in gdp.index else np.nan)
        for level, yr in LEVEL_YEAR.items()
    }
    _fi_by_level = {level: fossil_intensity_series.get(yr, np.nan) for level, yr in LEVEL_YEAR.items()}

    def _blended_fi(parts):
        """PJ-weighted blend of each active tier's OWN vintage-year fossil
        intensity (diagnostic-consistent with Stage 7/8's ef_grid blend) —
        parts is a list of (elec_pj, fi_value) for the tiers active in this
        cumulative stage."""
        num = sum(e * f for e, f in parts if not pd.isna(f))
        den = sum(e for e, f in parts if not pd.isna(f))
        return (num / den) if den > 0 else np.nan

    for year in ANALYSIS_YEARS_CA:
        if year not in gdp.index:
            continue
        scale = float(gdp.loc[year]) / float(gdp.loc[BASE_YEAR])

        for idx, row in sizing_df.iterrows():
            province = str(row.get("province", "")).strip()
            if not province:
                continue

            elec_base_pj = float(row.get("Electricity", 0) or 0) * scale

            # Fossil fuel PJ consumed per temperature tier (for FF-displaced
            # calc), each tier at ITS OWN fixed vintage-year GDP scale.
            ff_low  = sum(float(row.get(f"{fuel}_Low",    0) or 0) * _LEVEL_SCALE_S6["Low"]    for fuel in TEMP_FUELS)
            ff_med  = sum(float(row.get(f"{fuel}_Medium", 0) or 0) * _LEVEL_SCALE_S6["Medium"] for fuel in TEMP_FUELS)
            ff_high = sum(float(row.get(f"{fuel}_High",   0) or 0) * _LEVEL_SCALE_S6["High"]   for fuel in TEMP_FUELS)

            # Useful heat delivered per tier using NAICS-appropriate efficiencies.
            # For MATCHED facilities (US proxy): NREL boiler/process split via
            #   resolve_bp_shares(naics_us, tier).
            # For UNMATCHED (CA-only) facilities: NRCan-first boiler/process
            #   split via resolve_bp_shares_for_tier, falling back to NREL then
            #   to TIER_BP_DEFAULT (Low -> 100% boiler, Medium/High -> 100%
            #   process heat).  Temperature split (_Low/_Medium/_High) is unchanged in
            #   both cases — only the within-tier boiler/process share differs.
            #
            # Technology split, matching Stage 8's MAC calculation: boiler-
            # share heat (any tier) goes to electrode-boiler economics (this
            # model treats the electrode-boiler replacement range as capped
            # at 200C for direct-fired process heat, but not for boiler-
            # share heat, which uses the electrode boiler at any tier);
            # Low-tier process-share heat goes to its own resistance-oven
            # economics (LOW_PROCESS_ELEC_EFF, not the electrode-boiler
            # figure); Medium/High-tier process-share heat goes to the
            # MED_HIGH_ELEC proxy.
            # _s6_useful_split returns (boiler_useful, process_useful)
            # separately so that split can be applied here, using TIER's
            # own vintage-year scale (not the outer loop's `year`/`scale`).
            naics_s6_us = str(row.get("naics_str",     row.get("naics_original", ""))).split(".")[0].strip()
            naics_s6_ca = str(row.get(ca_naics_col,    row.get("naics_original", ""))).split(".")[0].strip()
            _is_matched_s6 = bool(row.get("is_us_matched", False))

            def _s6_useful_split(fuel, tier):
                pj = float(row.get(f"{fuel}_{tier}", 0) or 0) * _LEVEL_SCALE_S6[tier]
                if pj <= 0:
                    return 0.0, 0.0
                if _is_matched_s6:
                    bp = resolve_bp_shares(naics_s6_us, tier)
                else:
                    bp = resolve_bp_shares_for_tier(naics_s6_ca, naics_s6_us, fuel, tier)
                boiler_useful  = pj * bp["Boiler_Share"]  * BOILER_EFFICIENCY.get(fuel, 0.70) * STEAM_DIST_EFF
                process_useful = pj * bp["Process_Share"] * PROCESS_HEAT_EFFICIENCY
                return boiler_useful, process_useful

            _boiler_low = _process_low = _boiler_med = _process_med = _boiler_high = _process_high = 0.0
            for fuel in TEMP_FUELS:
                b, p = _s6_useful_split(fuel, "Low");    _boiler_low  += b; _process_low  += p
                b, p = _s6_useful_split(fuel, "Medium"); _boiler_med  += b; _process_med  += p
                b, p = _s6_useful_split(fuel, "High");   _boiler_high += b; _process_high += p

            # Electricity input per tier: boiler-share (any tier) uses
            # ELECTRODE_EFF (electrode-boiler steam efficiency), carrying
            # STEAM_DIST_EFF since the electrode boiler feeds the same steam
            # network as the NG boiler it replaces. Low-tier process-share
            # heat (direct-fired dryers/ovens, no steam network) uses
            # LOW_PROCESS_ELEC_EFF instead — a separate, lower efficiency
            # figure for direct-fired process heaters (see its definition,
            # 03a_us_proxy_model_functions.py), not the electrode-
            # boiler figure. Medium/High-tier process-share uses
            # MED_HIGH_ELEC_EFF, also with no distribution loss.
            elec_to_replace_low  = ((_boiler_low  / (ELECTRODE_EFF * STEAM_DIST_EFF)) if _boiler_low  > 0 else 0.0) \
                                    + ((_process_low  / LOW_PROCESS_ELEC_EFF) if _process_low  > 0 else 0.0)
            elec_to_replace_med  = ((_boiler_med  / (ELECTRODE_EFF * STEAM_DIST_EFF)) if _boiler_med  > 0 else 0.0) \
                                    + ((_process_med  / MED_HIGH_ELEC_EFF)       if _process_med  > 0 else 0.0)
            elec_to_replace_high = ((_boiler_high / (ELECTRODE_EFF * STEAM_DIST_EFF)) if _boiler_high > 0 else 0.0) \
                                    + ((_process_high / MED_HIGH_ELEC_EFF)       if _process_high > 0 else 0.0)

            delta_elec_1 = max(0.0, elec_to_replace_low - elec_base_pj)
            delta_elec_2 = max(0.0, elec_to_replace_low + elec_to_replace_med - elec_base_pj)
            delta_elec_3 = max(0.0, elec_to_replace_low + elec_to_replace_med
                               + elec_to_replace_high - elec_base_pj)

            # Fossil intensity of the grid electricity serving each stage's
            # NEW demand — blended across whichever tiers are active in that
            # stage, each weighted by its own electricity contribution and
            # evaluated at ITS OWN vintage year (not the outer loop's `year`).
            fi_stage1 = _fi_by_level["Low"]
            fi_stage2 = _blended_fi([(elec_to_replace_low, _fi_by_level["Low"]),
                                      (elec_to_replace_med, _fi_by_level["Medium"])])
            fi_stage3 = _blended_fi([(elec_to_replace_low,  _fi_by_level["Low"]),
                                      (elec_to_replace_med,  _fi_by_level["Medium"]),
                                      (elec_to_replace_high, _fi_by_level["High"])])
            ff_added_1 = 0.0 if pd.isna(fi_stage1) else delta_elec_1 * fi_stage1
            ff_added_2 = 0.0 if pd.isna(fi_stage2) else delta_elec_2 * fi_stage2
            ff_added_3 = 0.0 if pd.isna(fi_stage3) else delta_elec_3 * fi_stage3

            ff_displaced_1 = ff_low
            ff_displaced_2 = ff_low + ff_med
            ff_displaced_3 = ff_low + ff_med + ff_high

            rows.append({
                "scenario":             scenario_key,
                "year":                 year,
                "province":             province,
                "sector":               str(row.get("sector", "")),
                "facility_id":          str(row.get("facility_id", "")),
                "gdp_scale_factor":     round(scale, 5),
                # Diagnostic column only — Stage1/2/3 columns use the blended,
                # per-tier-vintage fossil intensities (fi_stage1/2/3) above,
                # not a single year-wide value.
                "fossil_intensity_gwh_gwh": round(_fi_by_level["Low"], 6) if not pd.isna(_fi_by_level["Low"]) else np.nan,
                "Stage1_FF_Displaced_PJ":   round(ff_displaced_1, 8),
                "Stage1_Elec_Increase_PJ":  round(delta_elec_1,   8),
                "Stage1_FF_Added_PJ":       round(ff_added_1,     8),
                "Stage1_Net_Reduction_PJ":  round(ff_displaced_1 - ff_added_1, 8),
                "Stage2_FF_Displaced_PJ":   round(ff_displaced_2, 8),
                "Stage2_Elec_Increase_PJ":  round(delta_elec_2,   8),
                "Stage2_FF_Added_PJ":       round(ff_added_2,     8),
                "Stage2_Net_Reduction_PJ":  round(ff_displaced_2 - ff_added_2, 8),
                "Stage3_FF_Displaced_PJ":   round(ff_displaced_3, 8),
                "Stage3_Elec_Increase_PJ":  round(delta_elec_3,   8),
                "Stage3_FF_Added_PJ":       round(ff_added_3,     8),
                "Stage3_Net_Reduction_PJ":  round(ff_displaced_3 - ff_added_3, 8),
            })
    return pd.DataFrame(rows)


ff_results_cur = compute_stage6_results(sizing_df, gdp_cur,
                                         fossil_intensity["Current"],         "Current")
ff_results_nz  = compute_stage6_results(sizing_df, gdp_nz,
                                         fossil_intensity["Global_Net_Zero"], "Global_Net_Zero")
ff_all = pd.concat([ff_results_cur, ff_results_nz], ignore_index=True)
print(f"  Facility-year rows: {len(ff_all)}")


def national_ff_summary(ff_df):
    # Stage1/2/3_{FF_Displaced,Elec_Increase,FF_Added,Net_Reduction}_PJ are
    # computed entirely from each tier's OWN fixed vintage year (LEVEL_YEAR)
    # inside compute_stage6_results(), not from this function's `year`
    # column. elec_base_pj (a facility's pre-existing non-heat electricity
    # load) is hardcoded to 0.0 in 05_merge_reconciliation_shared_
    # constants.py, a documented data limitation: neither GHGRP nor the
    # US-proxy data separates electricity-for-heat from total facility
    # electricity use. Every Stage{n} column here is therefore identical
    # across all 4 ANALYSIS_YEARS_CA rows per scenario, so this collapses
    # to one row per scenario rather than reporting duplicate rows as a
    # year column. (Fig05_Fossil_Fuel_Displaced_vs_Added.png, the only consumer of
    # this data, indexes by Stage/STAGE_TERMINAL_YEAR, not by this table's
    # year column.)
    agg_cols = {}
    for st in [1, 2, 3]:
        for metric in ["FF_Displaced_PJ", "Elec_Increase_PJ", "FF_Added_PJ", "Net_Reduction_PJ"]:
            agg_cols[f"Stage{st}_{metric}"] = "sum"
    out = ff_df[ff_df["year"] == ff_df["year"].min()].groupby(
        ["scenario"]).agg(agg_cols).reset_index()
    out.insert(1, "note", "values are for full tier-vintage completion "
                           "(not year-dependent; elec_base_pj=0 -- see comment above)")
    return out

def province_ff_summary(ff_df):
    # NOTE: kept per-year (unlike national_ff_summary above) because
    # Fig05_Fossil_Fuel_Displaced_vs_Added.png's per-province panels index this
    # table's rows by year directly (prov_sub_all...set_index("year")) --
    # collapsing it breaks that chart. The values are still identical
    # across the 4 years for the reason noted in national_ff_summary()
    # above; this table just keeps the (redundant but harmless) year rows
    # so the chart's existing lookup keeps working.
    agg_cols = {}
    for st in [1, 2, 3]:
        for metric in ["FF_Displaced_PJ", "Elec_Increase_PJ", "FF_Added_PJ", "Net_Reduction_PJ"]:
            agg_cols[f"Stage{st}_{metric}"] = "sum"
    return ff_df.groupby(["scenario", "year", "province"]).agg(agg_cols).reset_index()


nat_ff  = national_ff_summary(ff_all)
prov_ff = province_ff_summary(ff_all)

fi_rows = []
for sc_key, sc_label in STAGE6_SCENARIOS.items():
    for yr in ANALYSIS_YEARS_CA:
        fi_rows.append({
            "Scenario":  sc_key,
            "Year":      yr,
            "Fossil_Input_PJ":              round(fossil_input_pj[sc_key].get(yr, np.nan), 3),
            "Fossil_Intensity_GWh_per_GWh": round(fossil_intensity[sc_key].get(yr, np.nan), 6),
        })
# These fossil-fuel tables are written in Stage 7 to
# electrification_and_fossil_fuel_results.xlsx, next to the electrification
# potential tables they pair with.
fossil_fuel_sheets = [
    ("FossilFuel_National", nat_ff,
     "Fossil fuel displaced on-site, added indirectly via grid demand, and net reduction (PJ), national, by scenario and stage"),
    ("FossilFuel_Province", prov_ff,
     "Same fossil-fuel displaced / added / net metrics by province, scenario and year"),
    ("FossilFuel_Facility_Changes", ff_all,
     "Facility-level fossil-fuel displaced / added / net reduction (PJ) by scenario, year and stage"),
    ("FossilFuel_Intensity_Reference", pd.DataFrame(fi_rows),
     "Grid fossil-fuel input (PJ) and intensity (GWh fossil input per GWh delivered) used to convert new electricity demand to indirect fossil fuel"),
]

# ── Stage 6 figures ───────────────────────────────────────────────────────────

# Electrification begins in 2030 (2023 is only the historical/base year, not
# a stage), so Fig05 shows exactly one stage per year — the stage that "turns
# on" that year — rather than all three stages side-by-side at every year:
#   2030 -> Stage 1 (Low-Heat), 2040 -> Stage 2 (Low+Med), 2050 -> Stage 3 (All).
# Both scenarios (Current Measures vs. Canada Net-Zero) are drawn together in
# a single panel instead of two side-by-side subplots.
#
# Layout rationale: two same-direction, solid-vs-hatched bars both labeled
# generically ("Displaced"/"Added") would read to a first-time audience as
# "why does electrification ADD fossil fuel?" and bury the actual takeaway
# (the net reduction) in a mental-subtraction step. Two design choices
# address that directly:
#   1. Naming: "Added" (which sounds like new on-site fossil combustion) is
#      labeled "Indirect (via new grid demand)" everywhere it's user-facing
#      (legend, axis note) — the underlying data/column names and Excel
#      export keep the "Added" naming.
#   2. Layout: the indirect-grid quantity is plotted as a NEGATIVE bar
#      (below the zero line) rather than a second positive bar, so it reads
#      as "a bite taken out of the benefit" rather than a second stack of
#      fossil fuel. A diamond marker at the net value makes the actual
#      headline number (on-site displaced minus indirect-grid) readable at
#      a glance without mental math.
# Stage numbering (opaque outside this codebase) is dropped from the
# x-axis in favor of the cumulative temperature tiers it actually
# represents, consistent with terminology used in the rest of the deck.
_FIGA_YEAR_STAGE = [(STAGE_TERMINAL_YEAR[s], s) for s in (1, 2, 3)]  # years from shared STAGE_TERMINAL_YEAR (05_merge_reconciliation_shared_constants.py)
_FIGA_STAGE_LABEL = {1: "Low-Temp\nHeat", 2: "+ Med-Temp\nHeat", 3: "+ High-Temp\nHeat"}
_SCENARIO_COLORS_FF = {"Current": "#2196F3", "Global_Net_Zero": "#4CAF50"}

# Province small-multiples: one subplot per province, each panel identical
# in structure (year clusters on the x-axis, scenario distinguished by
# color, Displaced = solid / Added = hatched). Uses prov_ff
# (province_ff_summary(), just above) instead of nat_ff, so provincial
# totals are shown directly rather than summed away.
_FIGA_PROV_ORDER = ["ALBERTA", "BRITISH COLUMBIA", "SASKATCHEWAN",
                     "MANITOBA", "ONTARIO", "QUEBEC"]
_FIGA_PROV_TITLES = {p: p.title() for p in _FIGA_PROV_ORDER}
_figa_letters = "abcdef"

_figa_export_rows = []
n_prov = len(_FIGA_PROV_ORDER)
n_cols = 3
n_rows = -(-n_prov // n_cols)  # ceil
fig, axes = plt.subplots(n_rows, n_cols, figsize=(7 * n_cols, 7 * n_rows), sharey=False)
axes_flat = np.atleast_1d(axes).flatten()
xs = np.arange(len(_FIGA_YEAR_STAGE))

for i_prov, prov in enumerate(_FIGA_PROV_ORDER):
    ax = axes_flat[i_prov]
    prov_sub_all = prov_ff[prov_ff["province"] == prov]
    for i_sc, sc_key in enumerate(["Current", "Global_Net_Zero"]):
        sub = prov_sub_all[prov_sub_all["scenario"] == sc_key].set_index("year")
        # Values already in PJ (Stage{n}_FF_Displaced_PJ / _FF_Added_PJ) — no
        # unit conversion needed; PJ is the right scale for per-province
        # fossil-fuel displacement (TBtu was only used for the national
        # total, which was ~1 to 2 orders of magnitude larger).
        displaced = np.array([
            sub.loc[yr, f"Stage{stage}_FF_Displaced_PJ"] if yr in sub.index else 0.0
            for yr, stage in _FIGA_YEAR_STAGE
        ])
        added = np.array([
            sub.loc[yr, f"Stage{stage}_FF_Added_PJ"] if yr in sub.index else 0.0
            for yr, stage in _FIGA_YEAR_STAGE
        ])
        net = np.array([
            sub.loc[yr, f"Stage{stage}_Net_Reduction_PJ"] if yr in sub.index else 0.0
            for yr, stage in _FIGA_YEAR_STAGE
        ])
        for i_yr, (yr_val, stage) in enumerate(_FIGA_YEAR_STAGE):
            _figa_export_rows.append({
                "province": prov, "scenario": sc_key, "year": yr_val, "stage": stage,
                "FF_Displaced_PJ": round(float(displaced[i_yr]), 4),
                "FF_Added_PJ":     round(float(added[i_yr]), 4),
                "Net_Reduction_PJ": round(float(net[i_yr]), 4),
            })
        offset = (i_sc - 0.5) * 0.4
        color  = _SCENARIO_COLORS_FF[sc_key]
        # Displaced (on-site fossil combustion avoided) stays a positive bar.
        ax.bar(xs + offset, displaced, 0.4 * 0.85,
               color=color, alpha=0.85, edgecolor="white")
        # Indirect fossil fuel from the new grid demand is plotted BELOW
        # the zero line ("-added") — a bite out of the benefit above, not a
        # second stack of fossil fuel — so the two bars' physical meaning
        # (avoided vs. re-incurred elsewhere) matches their visual direction.
        ax.bar(xs + offset, -added, 0.4 * 0.85,
               color=color, alpha=0.35, hatch="//", edgecolor="white")
        # Net reduction marker: the actual headline number, readable without
        # mentally subtracting the two bars.
        ax.scatter(xs + offset, net, marker="D", s=42, color=color,
                   edgecolor="black", linewidth=0.8, zorder=5)
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{yr}\n({_FIGA_STAGE_LABEL[stage]})" for yr, stage in _FIGA_YEAR_STAGE], fontsize=15)
    ax.tick_params(axis="y", labelsize=15)
    ax.set_ylabel("Fossil Fuel (PJ)\n$\\uparrow$ avoided on-site   $\\downarrow$ indirect (grid)", fontsize=15)
    ax.set_xlabel(f"{_figa_letters[i_prov]}. {_FIGA_PROV_TITLES[prov]}", fontsize=19,
                  labelpad=10, fontweight="bold")
    ax.grid(axis="y", alpha=0.3)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

# Hide any unused grid cells (only relevant if n_prov isn't a multiple of n_cols)
for j in range(n_prov, len(axes_flat)):
    axes_flat[j].axis("off")

import matplotlib.lines as mlines
handles_ff = []
for sc_key in ["Current", "Global_Net_Zero"]:
    color = _SCENARIO_COLORS_FF[sc_key]
    handles_ff.append(mpatches.Patch(color=color, alpha=0.85,
                       label=f"{SC_LABELS[sc_key]}: Displaced (on-site)"))
    handles_ff.append(mpatches.Patch(color=color, alpha=0.35, hatch="//",
                       label=f"{SC_LABELS[sc_key]}: Indirect (new grid demand)"))
handles_ff.append(mlines.Line2D([], [], marker="D", linestyle="None", markersize=7,
                   markerfacecolor="none", markeredgecolor="black",
                   label="Net fossil fuel reduction (displaced − indirect)"))
fig.legend(handles=handles_ff, loc="lower center", ncol=3, fontsize=15,
           bbox_to_anchor=(0.5, 0.0), framealpha=0.9)
plt.tight_layout(rect=[0, 0.06, 1, 1])
plt.savefig(OUTPUT_DIR / "Fig05_Fossil_Fuel_Displaced_vs_Added.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: Fig05_Fossil_Fuel_Displaced_vs_Added.png")

# Written in Stage 9 to electricity_demand_and_peak_results.xlsx (Fig05 sheet).
figa_export_df = pd.DataFrame(_figa_export_rows)
print("✓ Stage 6 complete.")
