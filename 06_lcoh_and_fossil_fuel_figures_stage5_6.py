"""
06_lcoh_and_fossil_fuel_figures_stage5_6.py

STAGE 5 / 6 — LCOH grid figure (FigJ: 2 scenarios x 3 years, stacked NG-vs-
electrode-boiler cost components) for the combined CA dataset, then the
fossil-fuel displaced-vs-added calculation due to electrification; writes
fossil_fuel_change_results.xlsx.

CORE LOGIC: the fossil-fuel displacement formula in Stage 6, which nets the
fuel displaced by electrification against the electricity added to serve it.

This file is one stage in a 12-file pipeline (01-10, with 03/08 split into
a/b parts). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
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
# forward reference that is perfectly valid in the original single-file
# script since Python resolves function globals at call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace, exactly like the
# original monolithic script. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   ANALYSIS_YEARS_CA, BASE_YEAR, BOILER_EFFICIENCY, LOW_PROCESS_ELEC_EFF, MED_HIGH_ELEC_EFF, ELECTRODE_EFF, PJ_TO_MMBTU, PROCESS_HEAT_EFFICIENCY, SC_LABELS, STEAM_DIST_EFF, TEMP_FUELS, ca_naics_col, col, df, gdp_cur, gdp_nz, ghgrp, in_analysis_scope, mpatches, np, pd, plt, resolve_bp_shares, resolve_bp_shares_for_tier, sizing_df, sns, tier
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '05_merge_reconciliation_shared_constants.py'

_REQUIRED_NAMES = [
    'ANALYSIS_YEARS_CA',
    'BASE_YEAR',
    'BOILER_EFFICIENCY',
    'LOW_PROCESS_ELEC_EFF',
    'MED_HIGH_ELEC_EFF',
    'ELECTRODE_EFF',
    'PJ_TO_MMBTU',
    'PROCESS_HEAT_EFFICIENCY',
    'SC_LABELS',
    'STEAM_DIST_EFF',
    'TEMP_FUELS',
    'ca_naics_col',
    'col',
    'df',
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
        f"Auto-chain for 06_lcoh_and_fossil_fuel_figures_stage5_6.py did not produce required name(s): {_missing}. "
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

# ── FigJ: combined LCOH grid, 2 scenarios (rows) x 3 years (cols), 1 shared legend ──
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

def _draw_lcoh_ax(ax, df, ng_col, eb_col, ng_comp_cols, eb_comp_cols,
                   sector_col, sector_display_map, fx_to_cad=1.0):
    from scipy import stats as _scipy_stats
    all_cols = [sector_col, ng_col, eb_col] + list(ng_comp_cols) + list(eb_comp_cols)
    d = df[all_cols].copy()
    d.columns = ["Subsector", "NG", "Electrode",
                 "NG_Capital", "NG_FixedOM", "NG_Variable",
                 "EB_Capital", "EB_FixedOM", "EB_Variable"]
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
        out = {"total": filt[total_col].mean(), "ci": ci}
        for c in comp_cols:
            out[c] = filt[c].mean()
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
        return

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
    ng_ci    = np.array([rows[s]["ng"]["ci"]    if rows[s]["ng"] else np.nan for s in order])
    eb_ci    = np.array([rows[s]["eb"]["ci"]    if rows[s]["eb"] else np.nan for s in order])
    ax.errorbar(x - w/2, ng_total, yerr=np.nan_to_num(ng_ci),
                fmt="none", color="black", capsize=3, linewidth=1.0, zorder=5)
    ax.errorbar(x + w/2, eb_total, yerr=np.nan_to_num(eb_ci),
                fmt="none", color="black", capsize=3, linewidth=1.0, zorder=5)

    ax.set_xticks(x)
    # Horizontal labels read better than the previous 25° rotation; "Other
    # Manufacturing" and "Smelting & Refining" are long enough to collide
    # with their neighbors at 0°, so those two are wrapped onto a second
    # line (matches the same two-line treatment used in the subsector
    # electricity-increase figure).
    _figj_two_line = {"Other Manufacturing": "Other\nManufacturing",
                       "Smelting & Refining": "Smelting &\nRefining"}
    ax.set_xticklabels([_figj_two_line.get(lbl, lbl) for lbl in order],
                        rotation=0, ha="center", fontsize=9.5)
    ax.grid(axis="y", alpha=0.3)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    tallest = np.nanmax(np.concatenate([
        ng_total + np.nan_to_num(ng_ci), eb_total + np.nan_to_num(eb_ci)]))
    if np.isfinite(tallest) and tallest > 0:
        ax.set_ylim(0, tallest * 1.15)

# Column years match the MAC/electrification-potential "Stage" milestones
# (2030/2040/2050) for report consistency, but unlike those figures, LCOH
# here always covers the SAME all-tiers boiler heat in every column — there
# is no partial-heat-tier scoping for LCOH, only the boiler load growing via
# GDP scaling and NG/electricity prices changing by year. So these columns
# are labeled by year alone, not "Stage N", to avoid implying a heat-tier
# subset that doesn't apply to this figure.
_FIGJ_GRID_YEARS = [2030, 2040, 2050]
fig, axes = plt.subplots(2, 3, figsize=(20, 11), sharey=False)
for row_idx, (sc, sc_label) in enumerate(
        [("Current", "Current Measures"), ("Canada_Net_Zero", "Canada Net-Zero")]):
    for col_idx, year_g in enumerate(_FIGJ_GRID_YEARS):
        ax = axes[row_idx, col_idx]
        _draw_lcoh_ax(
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
            "_sector_for_bars", SECTOR_DISPLAY)
        ax.set_title(f"{year_g}", fontsize=12, fontweight="bold")
        if col_idx == 0:
            # Mathtext bold (\mathbf) only covers the scenario name itself —
            # "Mean LCOH (2025 CAD/GJ)" stays regular weight. Spaces and the
            # hyphen in "Net-Zero" are escaped ("\ ", "{-}") since mathtext
            # would otherwise drop the space or read "-" as a minus sign.
            _sc_label_bold = r"$\mathbf{" + sc_label.replace(" ", r"\ ").replace("-", "{-}") + r"}$"
            ax.set_ylabel(f"{_sc_label_bold}\nMean LCOH (2025 CAD/GJ)", fontsize=10.5)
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
           bbox_to_anchor=(0.5, -0.02))
plt.tight_layout(rect=[0, 0.03, 1, 1])
plt.savefig(OUTPUT_DIR / "FigJ_LCOH_NGvsElectrode_Canada_Grid.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigJ_LCOH_NGvsElectrode_Canada_Grid.png")

# ══════════════════════════════════════════════════════════════════════════════
# STAGE 6 – FOSSIL FUEL CHANGE DUE TO ELECTRIFICATION
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STAGE 6 – Fossil Fuel Change Due to Electrification")
print("=" * 70)

GWH_PER_PJ = 1e12 / (3.6e9)   # 277.778 GWh per PJ

STAGE6_SCENARIOS = {
    "Current":         "Current Measures",
    "Canada_Net_Zero": "Canada Net-zero",
}
FOSSIL_VARS      = {"Coal & Coke", "Natural Gas", "Oil"}
STAGE_YEARS_MAP  = {1: 2030, 2: 2040, 3: 2050}

gen_df = pd.read_csv("electricity-generation-2026.csv")
dem_df = pd.read_csv("end-use-demand-2026.csv")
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
    print(f"  [{sc_key}] Fossil intensity (GWh fossil / GWh elec): "
          + str({yr: round(v, 5) for yr, v in rows.items() if not pd.isna(v)}))

def compute_stage6_results(sizing_df, gdp, fossil_intensity_series, scenario_key):
    # Guard: ca_naics_col must be present so resolve_bp_shares_for_tier can
    # look up the Canadian NAICS for unmatched facilities. A missing column
    # would silently fall through to the 50/50 fallback with no warning.
    if ca_naics_col not in sizing_df.columns:
        raise KeyError(
            f"compute_stage6_results: expected column '{ca_naics_col}' in "
            f"sizing_df (needed for NRCan-first boiler/process split). "
            f"Available columns: {list(sizing_df.columns)}")
    rows = []
    for year in ANALYSIS_YEARS_CA:
        if year not in gdp.index:
            continue
        scale = float(gdp.loc[year]) / float(gdp.loc[BASE_YEAR])
        fi    = fossil_intensity_series.get(year, np.nan)

        for idx, row in sizing_df.iterrows():
            province = str(row.get("province", "")).strip()
            if not province:
                continue

            elec_base_pj = float(row.get("Electricity", 0) or 0) * scale

            # Fossil fuel PJ consumed per temperature tier (for FF-displaced calc).
            ff_low  = sum(float(row.get(f"{fuel}_Low",    0) or 0) * scale for fuel in TEMP_FUELS)
            ff_med  = sum(float(row.get(f"{fuel}_Medium", 0) or 0) * scale for fuel in TEMP_FUELS)
            ff_high = sum(float(row.get(f"{fuel}_High",   0) or 0) * scale for fuel in TEMP_FUELS)

            # Useful heat delivered per tier using NAICS-appropriate efficiencies.
            # For MATCHED facilities (US proxy): NREL boiler/process split via
            #   resolve_bp_shares(naics_us, tier).
            # For UNMATCHED (CA-only) facilities: NRCan-first boiler/process
            #   split via resolve_bp_shares_for_tier, falling back to NREL then
            #   50/50.  Temperature split (_Low/_Medium/_High) is unchanged in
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
            # separately so that split can be applied here.
            naics_s6_us = str(row.get("naics_str",     row.get("naics_original", ""))).split(".")[0].strip()
            naics_s6_ca = str(row.get(ca_naics_col,    row.get("naics_original", ""))).split(".")[0].strip()
            _is_matched_s6 = bool(row.get("is_us_matched", False))

            def _s6_useful_split(fuel, tier):
                pj = float(row.get(f"{fuel}_{tier}", 0) or 0) * scale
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
            # 03a_us_proxy_model_functions_stage2.py), not the electrode-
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

            if pd.isna(fi) or fi == 0:
                ff_added_1 = ff_added_2 = ff_added_3 = 0.0
            else:
                ff_added_1 = delta_elec_1 * fi
                ff_added_2 = delta_elec_2 * fi
                ff_added_3 = delta_elec_3 * fi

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
                "fossil_intensity_gwh_gwh": round(fi, 6) if not pd.isna(fi) else np.nan,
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
                                         fossil_intensity["Canada_Net_Zero"], "Canada_Net_Zero")
ff_all = pd.concat([ff_results_cur, ff_results_nz], ignore_index=True)
print(f"  Facility-year rows: {len(ff_all)}")


def national_ff_summary(ff_df):
    agg_cols = {}
    for st in [1, 2, 3]:
        for metric in ["FF_Displaced_PJ", "Elec_Increase_PJ", "FF_Added_PJ", "Net_Reduction_PJ"]:
            agg_cols[f"Stage{st}_{metric}"] = "sum"
    return ff_df.groupby(["scenario", "year"]).agg(agg_cols).reset_index()

def province_ff_summary(ff_df):
    agg_cols = {}
    for st in [1, 2, 3]:
        for metric in ["FF_Displaced_PJ", "Elec_Increase_PJ", "FF_Added_PJ", "Net_Reduction_PJ"]:
            agg_cols[f"Stage{st}_{metric}"] = "sum"
    return ff_df.groupby(["scenario", "year", "province"]).agg(agg_cols).reset_index()


nat_ff  = national_ff_summary(ff_all)
prov_ff = province_ff_summary(ff_all)

with pd.ExcelWriter(OUTPUT_DIR / "fossil_fuel_change_results.xlsx", engine="openpyxl") as xw:
    nat_ff.to_excel(xw,  sheet_name="National_FF_Summary",  index=False)
    prov_ff.to_excel(xw, sheet_name="Province_FF_Summary",  index=False)
    ff_all.to_excel(xw,  sheet_name="Facility_FF_Changes",  index=False)
    fi_rows = []
    for sc_key, sc_label in STAGE6_SCENARIOS.items():
        for yr in ANALYSIS_YEARS_CA:
            fi_rows.append({
                "Scenario":  sc_key,
                "Year":      yr,
                "Fossil_Input_PJ":              round(fossil_input_pj[sc_key].get(yr, np.nan), 3),
                "Fossil_Intensity_GWh_per_GWh": round(fossil_intensity[sc_key].get(yr, np.nan), 6),
            })
    pd.DataFrame(fi_rows).to_excel(xw, sheet_name="Fossil_Intensity_Reference", index=False)
print("  Saved: fossil_fuel_change_results.xlsx")

# ── Stage 6 figures ───────────────────────────────────────────────────────────
STAGE_COLORS_FF = {1: "#2196F3", 2: "#FF9800", 3: "#4CAF50"}
_PJ_TO_TBTU = PJ_TO_MMBTU / 1e6  # 1 PJ = 947,817 MMBtu = 0.947817 TBtu (same convention as FigF)

# Electrification begins in 2030 (2023 is only the historical/base year, not
# a stage), so FigA shows exactly one stage per year — the stage that "turns
# on" that year — rather than all three stages side-by-side at every year:
#   2030 -> Stage 1 (Low-Heat), 2040 -> Stage 2 (Low+Med), 2050 -> Stage 3 (All).
# Both scenarios (Current Measures vs. Canada Net-Zero) are drawn together in
# a single panel instead of two side-by-side subplots.
_FIGA_YEAR_STAGE = [(2030, 1), (2040, 2), (2050, 3)]
_SCENARIO_COLORS_FF = {"Current": "#2196F3", "Canada_Net_Zero": "#4CAF50"}

_figa_export_rows = []
fig, ax = plt.subplots(figsize=(10, 7))
xs = np.arange(len(_FIGA_YEAR_STAGE))
for i_sc, sc_key in enumerate(["Current", "Canada_Net_Zero"]):
    sub = nat_ff[nat_ff["scenario"] == sc_key].set_index("year")
    displaced = np.array([
        sub.loc[yr, f"Stage{stage}_FF_Displaced_PJ"] * _PJ_TO_TBTU if yr in sub.index else np.nan
        for yr, stage in _FIGA_YEAR_STAGE
    ])
    added = np.array([
        sub.loc[yr, f"Stage{stage}_FF_Added_PJ"] * _PJ_TO_TBTU if yr in sub.index else np.nan
        for yr, stage in _FIGA_YEAR_STAGE
    ])
    for i_yr, (yr_val, stage) in enumerate(_FIGA_YEAR_STAGE):
        _figa_export_rows.append({
            "scenario": sc_key, "year": yr_val, "stage": stage,
            "FF_Displaced_TBtu": round(float(displaced[i_yr]), 4),
            "FF_Added_TBtu":     round(float(added[i_yr]), 4),
        })
    offset = (i_sc - 0.5) * 0.4
    color  = _SCENARIO_COLORS_FF[sc_key]
    ax.bar(xs + offset - 0.4 / 6, displaced, 0.4 * 0.45,
           color=color, alpha=0.85, edgecolor="white")
    ax.bar(xs + offset + 0.4 / 6, added,     0.4 * 0.45,
           color=color, alpha=0.35, hatch="//", edgecolor="white")
ax.set_xticks(xs)
ax.set_xticklabels([f"{yr}\n(Stage {stage})" for yr, stage in _FIGA_YEAR_STAGE], fontsize=11)
ax.set_ylabel("Fossil Fuel (TBtu)", fontsize=15)
ax.grid(axis="y", alpha=0.3)
ax.axhline(0, color="black", linewidth=0.8)
handles_ff = []
for sc_key in ["Current", "Canada_Net_Zero"]:
    color = _SCENARIO_COLORS_FF[sc_key]
    handles_ff.append(mpatches.Patch(color=color, alpha=0.85, label=f"{SC_LABELS[sc_key]} Displaced"))
    handles_ff.append(mpatches.Patch(color=color, alpha=0.35, hatch="//", label=f"{SC_LABELS[sc_key]} Added (grid)"))
fig.legend(handles=handles_ff, loc="lower center", ncol=2, fontsize=10,
           bbox_to_anchor=(0.5, -0.10), framealpha=0.9)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "FigA_FF_Displaced_vs_Added.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigA_FF_Displaced_vs_Added.png")

pd.DataFrame(_figa_export_rows).to_excel(
    OUTPUT_DIR / "FigA_FF_Displaced_vs_Added_data.xlsx", index=False)
print("  Saved: FigA_FF_Displaced_vs_Added_data.xlsx")
print("✓ Stage 6 complete.")