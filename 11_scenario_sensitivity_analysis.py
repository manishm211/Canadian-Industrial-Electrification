"""
11_scenario_sensitivity_analysis.py

STAGE 8b (sensitivity) — Optimistic/Pessimistic scenario bundle
analysis (four bundles total, alongside the Current Measures and Global
Net-Zero baselines).

The headline MAC results (Stage 7/8, 07_electrification_and_mac_stage7_8.py)
contrast "Current Measures" vs. "Global Net-Zero" on fuel price + grid-
emission-factor assumptions alone. This stage asks a broader question: how
does the Medium/High-tier electrification economics change under a best-case
vs. worst-case bundle of conditions, not just the price/EF axis? Two
additional levers are bundled in on top of the existing price/EF scenario
choice, both scoped to Medium/High-tier tech specifically (Low-tier
electrode-boiler/resistance-oven tech is treated as already commercially
established and is NOT varied):

  - CAPEX: ELEC_CAPEX_SCALE, a multiplier stacked on top of the existing
    MED_TEMP_CAPEX_MULTIPLIER/HIGH_TEMP_CAPEX_MULTIPLIER tier-maturity
    premiums, applied only to Medium/High-tier electrified capex.
  - Efficiency: MED_HIGH_ELEC_EFF, the electrical efficiency of Medium/High-
    tier electrification tech (baseline 70%). Low-tier efficiencies
    (ELECTRODE_EFF = 0.97 electrode-boiler, LOW_PROCESS_ELEC_EFF = 0.875
    resistance-oven) are left at their baseline values in every bundle.

OPTIMISTIC  = Current Measures fuel-price trajectory + Global Net-Zero
              grid-EF/GDP trajectory + 0.75x Med/High CAPEX + 90% Med/High
              efficiency.
PESSIMISTIC = Global Net-Zero fuel-price trajectory + Current Measures
              grid-EF/GDP trajectory + 1.5x Med/High CAPEX + 60% Med/High
              efficiency.

Price and grid-EF/GDP are deliberately DECOUPLED here, not paired to the
same baseline the way the two ordinary output scenarios (Current Measures,
Global Net-Zero) are. Optimistic is optimistic FOR electrification
specifically: cheap, flat Current Measures fuel/electricity prices keep
the cost side favourable, while Global Net-Zero's cleaner grid means every
unit of heat electrified actually abates more -- both levers pushing
toward "electrification looks good" at once. Pessimistic is the mirror
image: Global Net-Zero's rising fuel/electricity prices make the cost
side worse, while Current Measures' dirtier grid means the same
electrified heat abates less -- both levers pushing toward "electrification
looks bad." CAPEX/efficiency point the same direction as price/EF within
each bundle (cheaper prices with cheaper capex/better efficiency, and vice
versa). The AEO High-ZTC price path remains available separately via
get_ca_fuel_price(..., scenario="High_ZTC") elsewhere in the pipeline.

The Pessimistic scenario runs on Current Measures' grid EF trajectory, which is also
the trajectory behind the Alberta "perverse quadrant" pattern described
near the bottom of this file (electrification increasing, not decreasing,
emissions for a majority of Alberta facilities by 2050 under that
trajectory -- see compute_facility_mac()'s "Perverse (cost up AND
emissions worse)" sanity check). So the Pessimistic scenario's fuel/electricity
prices are pricier AND its emissions-abatement denominator can be noisier
or flip sign for the same reason Current Measures itself does -- cost and
abatement do not necessarily move together the way the bundle's name
implies. The Quadrant_by_Province/Quadrant_by_Sector sheets in
mac_results.xlsx are worth checking for the Pessimistic bundle
specifically before treating its MAC as a clean "worst case" number.

DISCOUNT_RATE is not one of the bundle levers: at a 30-year lifetime, opex
present value dominates the cost stack, and the direction in which a
higher discount rate moves MAC depends on the sign of the annual opex
delta, which varies by scenario and stage. DISCOUNT_RATE stays at its
Stage 7/8 baseline value in every bundle here.

Both bundles are compared against the two unmodified baseline runs already
sitting in mac_df (Current Measures and Global Net-Zero, both at baseline
CAPEX/efficiency/discount-rate) to show how much of the total spread comes
from the price/EF axis alone vs. how much the added economic-condition
bundle contributes on top.

CORE LOGIC: _run_bundle() re-runs compute_facility_mac() after overriding
ELEC_CAPEX_SCALE / MED_HIGH_ELEC_EFF (DISCOUNT_RATE is left at baseline in
every bundle -- see above), keeping only the rows for the bundle's own
price/EF scenario. Results are combined with the (unmodified) baseline
mac_df into one four-way "bundle" comparison, reported both as full
cumulative-stage MAC (all tiers, matching the headline MAC curves) and as
a Medium/High-tier-isolated increment (isolating exactly the tiers the
CAPEX/efficiency levers target from the CAPEX/efficiency-unaffected
Low-tier heat that is also bundled into every cumulative stage total).

STAGE 8c (below, after the bundle figures): a one-at-a-time (OAT)
sensitivity, run separately per baseline scenario (Current Measures,
Global Net-Zero) rather than against a single pooled baseline. Within
each scenario, Med/High CAPEX and Med/High efficiency are swept one at a
time between the same two bounds used in the bundles above (0.75x/1.5x,
60%/90%); discount rate is swept between 4%/9% (illustrative, no existing
bound pair to reuse -- see the Stage 8c section comment for the
rationale), against that scenario's own unmodified Stage 3 MAC. Reported as facility-level MAC distribution (boxplot, FigS3). Every error
bar/box in FigS3 is the individual-facility 25th-75th percentile spread
(unweighted, unresampled) -- there is no separate bootstrap-distribution
figure. Price, grid EF, and GDP are not swept here -- they are what
defines each scenario, not an input to vary within one. See the Stage 8c
section comment below for the full design.
Production order in the file below: FigS1/FigS2 (bundle barplot/boxplot),
then Stage 8c/FigS3 (this section). The scenario-bundle electrification
potential feeds the Scen_Electrification_Potential sheet of
sensitivity_results.xlsx (together with the one-at-a-time OAT_* sheets).

This file is one stage in the pipeline (01-10 core stages, plus this
sensitivity add-on). Normally it is executed by main.py. However, the
AUTO-CHAIN mechanism below allows it to be run directly by automatically
executing predecessor stages into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('07_electrification_and_mac_stage7_8.py')
# via exec(), directly into THIS module's globals() dict (not runpy.run_path,
# which would build a separate globals dict per stage — see the identical
# note in every other stage file for why that matters). Names this file
# specifically relies on:
#   OUTPUT_DIR, ELEC_CAPEX_SCALE, MED_HIGH_ELEC_EFF, SECTOR_DISPLAY, STAGE_TERMINAL_YEAR,
#   _bold_caption_xlabel, _iqr_filter_mac, compute_facility_mac, aggregate_mac, mac_df,
#   sizing_df, ef_cur, ef_nz, gdp_cur, gdp_nz, mpatches, np, pd, plt
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib
import textwrap

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '07_electrification_and_mac_stage7_8.py'

_REQUIRED_NAMES = [
    'OUTPUT_DIR',
    'ELEC_CAPEX_SCALE',
    'MED_HIGH_ELEC_EFF',
    'SECTOR_DISPLAY',
    'STAGE_TERMINAL_YEAR',
    '_bold_caption_xlabel',
    '_iqr_filter_mac',
    'compute_facility_mac',
    'aggregate_mac',
    'mac_df',
    'sizing_df',
    'ef_cur',
    'ef_nz',
    'gdp_cur',
    'gdp_nz',
    'mpatches',
    'np',
    'pd',
    'plt',
]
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
        f"Auto-chain for 11_scenario_sensitivity_analysis.py did not produce required name(s): {_missing}. "
        f"Check 07_electrification_and_mac_stage7_8.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

print("\n" + "=" * 70)
print("STAGE 8b – Scenario-Bundle Electrification Sensitivity Analysis (Optimistic/Pessimistic)")
print("=" * 70)

STAGE_YEARS_SENS = STAGE_TERMINAL_YEAR  # shared with CA MAC/LCOH/load-profile/US-native (05_merge_reconciliation_shared_constants.py); label-only here
STAGE_TIER_SCOPE = {1: "Low", 2: "Low+Med", 3: "Low+Med+High"}

# Baseline values captured once, before any bundle overrides them, so every
# bundle is defined and restored relative to what Stage 7/8 actually ran
# with (not a hardcoded literal that could drift out of sync).
_BASE_ELEC_CAPEX_SCALE  = ELEC_CAPEX_SCALE
_BASE_MED_HIGH_ELEC_EFF = MED_HIGH_ELEC_EFF
_BASE_DISCOUNT_RATE     = DISCOUNT_RATE

# Bundle order used consistently across every figure/table (highest cost -> lowest cost).
BUNDLE_ORDER = [
    "Pessimistic",
    "Global Net-Zero (baseline)",
    "Current Measures (baseline)",
    "Optimistic",
]
_BUNDLE_COLORS = {
    "Pessimistic":                  "#C44E52",
    "Current Measures (baseline)":  "#8C8C8C",
    "Global Net-Zero (baseline)":   "#4C72B0",
    "Optimistic":                   "#55A868",
}
# Tick-label text for BUNDLE_ORDER, with "(baseline)" on its own line for the
# two baseline entries so labels can stay horizontal (no rotation) without
# running into each other.
_BUNDLE_TICK_LABELS = {
    "Pessimistic":                  "Pessimistic",
    "Current Measures (baseline)":  "Current Measures\n(baseline)",
    "Global Net-Zero (baseline)":   "Global Net-Zero\n(baseline)",
    "Optimistic":                   "Optimistic",
}

# Only the two NEW bundles need a compute_facility_mac() re-run; the two
# baseline entries are just the unmodified mac_df, filtered and relabeled.
# DISCOUNT_RATE is intentionally left at baseline here -- see the module
# docstring for why a single discount-rate direction can't be labeled as
# consistently raising or lowering cost across scenarios/stages in this
# model. price_scenario and ef_scenario are deliberately DECOUPLED here
# (see module docstring): each bundle's fuel price and grid-EF/GDP
# trajectory are picked independently, not paired to the same baseline.
SCENARIO_BUNDLES = {
    "Optimistic": {
        "price_scenario":    "Current",           # cheaper, flatter Current Measures fuel/electricity prices
        "ef_scenario":       "Global_Net_Zero",    # cleaner grid -- optimistic FOR electrification's abatement value
        "elec_capex_scale":  0.75,
        "med_high_elec_eff": 0.90,
    },
    "Pessimistic": {
        "price_scenario":    "Global_Net_Zero",    # higher, rising Global Net-Zero fuel/electricity prices
        "ef_scenario":       "Current",            # dirtier grid -- pessimistic FOR electrification's abatement value
        "elec_capex_scale":  1.5,
        "med_high_elec_eff": 0.60,
    },
}

_BASELINE_LABELS = {
    "Current":          "Current Measures (baseline)",
    "Global_Net_Zero":  "Global Net-Zero (baseline)",
}


def _incremental_tier_mac(mac_df_in, group_key="bundle"):
    """Facility-level incremental cost/emissions for the Medium-tier-only
    increment (Stage 2 minus Stage 1) and High-tier-only increment (Stage 3
    minus Stage 2), grouped by `group_key` (here, 'bundle') instead of
    'scenario' -- mac_df's per-stage rows are CUMULATIVE, so differencing
    consecutive stages for the same facility isolates just the tier the
    CAPEX-scale/efficiency levers actually target, rather than being diluted
    by the (lever-unaffected) Low-tier heat also bundled into every
    cumulative stage total."""
    idx_cols = [group_key, "facility_id", "province", "sector"]
    piv_cost = mac_df_in.pivot_table(index=idx_cols, columns="stage",
                                      values="delta_cost_CAD", aggfunc="first")
    piv_em   = mac_df_in.pivot_table(index=idx_cols, columns="stage",
                                      values="delta_em_t_CO2e", aggfunc="first")
    frames = []
    for tier_name, s_hi, s_lo in [("Medium", 2, 1), ("High", 3, 2)]:
        if s_hi not in piv_cost.columns or s_lo not in piv_cost.columns:
            continue
        cost_inc = (piv_cost[s_hi] - piv_cost[s_lo]).dropna()
        em_inc   = (piv_em[s_hi]   - piv_em[s_lo]).dropna()
        common   = cost_inc.index.intersection(em_inc.index)
        d = pd.DataFrame({"delta_cost_CAD":  cost_inc.loc[common],
                           "delta_em_t_CO2e": em_inc.loc[common]}).reset_index()
        d["tier"] = tier_name
        frames.append(d)
    if not frames:
        return pd.DataFrame(columns=idx_cols + ["delta_cost_CAD", "delta_em_t_CO2e", "tier"])
    return pd.concat(frames, ignore_index=True)


def _run_bundle(label, params):
    """Re-runs compute_facility_mac() with ELEC_CAPEX_SCALE/MED_HIGH_ELEC_EFF
    overridden per `params` (DISCOUNT_RATE stays at baseline -- see module
    docstring), tags the resulting rows with the bundle label, and always
    restores the baseline globals before returning (even on error) so later
    stages (e.g. Stage 9/10, which reuse these same constants) never see a
    leaked override.

    price_scenario and ef_scenario are independent here (see module
    docstring for why): compute_facility_mac()'s scenario_defs/
    price_scenario_map lets this run's grid-EF/GDP trajectory come from one
    baseline (ef_scenario) while get_ca_fuel_price() prices fuel as if it
    were the OTHER baseline (price_scenario) -- e.g. Optimistic prices fuel
    under Current Measures but grid-decarbonizes under Global Net-Zero."""
    global ELEC_CAPEX_SCALE, MED_HIGH_ELEC_EFF
    print(f"  Running bundle: {label}  "
          f"(price={params['price_scenario']}, grid EF/GDP={params['ef_scenario']}, "
          f"Med/High capex x{params['elec_capex_scale']}, "
          f"Med/High eff={params['med_high_elec_eff']:.0%})")
    _ef_df, _gdp = ((ef_nz, gdp_nz) if params["ef_scenario"] == "Global_Net_Zero"
                    else (ef_cur, gdp_cur))
    try:
        ELEC_CAPEX_SCALE  = params["elec_capex_scale"]
        MED_HIGH_ELEC_EFF = params["med_high_elec_eff"]
        _df = compute_facility_mac(sizing_df, ef_cur, ef_nz, gdp_cur, gdp_nz,
                                    scenario_defs={label: (_ef_df, _gdp)},
                                    price_scenario_map={label: params["price_scenario"]})
        _df = _df[_df["scenario"] == label].copy()
        _df["bundle"] = label
        return _df
    finally:
        ELEC_CAPEX_SCALE  = _BASE_ELEC_CAPEX_SCALE
        MED_HIGH_ELEC_EFF = _BASE_MED_HIGH_ELEC_EFF


# ── Assemble the four-way bundle comparison ─────────────────────────────
_bundle_frames = []
for _sc_key, _label in _BASELINE_LABELS.items():
    _b = mac_df[mac_df["scenario"] == _sc_key].copy()
    _b["bundle"] = _label
    _bundle_frames.append(_b)
    print(f"  Using existing baseline run: {_label} (no re-run needed)")
for _label, _params in SCENARIO_BUNDLES.items():
    _bundle_frames.append(_run_bundle(_label, _params))

bundle_mac_df = pd.concat(_bundle_frames, ignore_index=True)

# ── Quadrant (delta_cost, delta_em) breakdown, per bundle ──────────────────
# Same diagnostic as 07_electrification_and_mac_stage7_8.py's
# _quadrant_breakdown(), applied to the two baselines and extended here to
# the Optimistic/Pessimistic bundles: capex/efficiency overrides change
# delta_cost_CAD, not delta_em_t_CO2e, so a bundle's headline MAC can look
# like a clean "best case" while still carrying a share of "cost down but
# emissions worse" / "emissions-increasing" facilities underneath. Only the
# "cost up, emissions really abated" quadrant is a normal, comparable
# abatement-cost figure.
def _quadrant_breakdown_by_bundle(df, group_cols):
    d = df.dropna(subset=["delta_cost_CAD", "delta_em_t_CO2e"]).copy()
    d["quadrant"] = np.select(
        [(d["delta_cost_CAD"] >= 0) & (d["delta_em_t_CO2e"] > 0),
         (d["delta_cost_CAD"] <  0) & (d["delta_em_t_CO2e"] > 0),
         (d["delta_cost_CAD"] >= 0) & (d["delta_em_t_CO2e"] <= 0),
         (d["delta_cost_CAD"] <  0) & (d["delta_em_t_CO2e"] <= 0)],
        ["cost_up_real_abatement", "cost_down_real_abatement",
         "cost_up_emissions_worse", "cost_down_emissions_worse"],
        default="undefined")
    counts = (d.groupby(list(group_cols) + ["quadrant"])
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

bundle_quadrant_by_province = _quadrant_breakdown_by_bundle(bundle_mac_df, ["bundle", "stage", "province"])
bundle_quadrant_by_sector    = _quadrant_breakdown_by_bundle(bundle_mac_df, ["bundle", "stage", "sector"])

# ── Individual facility-level error bands for every sensitivity plot ──────
# Every bar in this stage is an AGGREGATE statistic (sum(delta_cost)/
# sum(delta_em), or a straight sum of PJ) computed across many facilities.
# Rather than showing a bootstrap confidence interval on that aggregate
# statistic itself (how precisely the aggregate is "pinned down" under
# resampling), every error bar here shows the 25th-75th percentile SPREAD
# of the individual facilities that make up the bar -- the same
# facility-to-facility variation FigS2/FigS3's boxplots already draw, just
# collapsed to a whisker so it can sit on a bar chart. This is unweighted
# (every facility counts once toward the percentile, matching FigS2/FigS3
# and, per the same convention FigM1/M2/M3/M4 use in
# 07_electrification_and_mac_stage7_8.py, NOT abatement-weighted) and
# involves no resampling: it is read directly off the facility rows behind
# the bar. A group's own facility-level MAC values are IQR-fenced first
# (same 3.0x Tukey fence and rationale as _iqr_filter_mac() elsewhere in
# this pipeline) so a single extreme-magnitude facility can't blow out the
# whisker the way it would the bar's own axis scale.
_MIN_N_FOR_BOUNDS = 4


def _facility_level_bounds(df, group_cols, value_col="MAC_CAD_per_tCO2e",
                            q=(0.25, 0.75), min_n=_MIN_N_FOR_BOUNDS, iqr_filter=True):
    """25th/75th percentile of `value_col` across the individual facility
    rows within each group_cols group -- an unweighted, unresampled
    read of facility-to-facility spread (see module note above), not a
    confidence interval on the group's own aggregate statistic. When
    iqr_filter=True (the default; only meaningful for the MAC ratio
    column, so callers on an extensive PJ sum pass False), the group is
    first fenced with _iqr_filter_mac() on this SAME group_cols grouping,
    matching the fencing every other facility-level MAC figure in this
    pipeline uses. Returns a DataFrame with group_cols + ['err_lo','err_hi']
    (ABSOLUTE bound values -- callers subtract off their own plotted bar
    value to get ax.errorbar's required yerr, via _attach_errorbars)."""
    src = df
    if iqr_filter:
        src, _, _ = _iqr_filter_mac(df, mac_col=value_col, group_cols=tuple(group_cols))
    out = []
    for keys, grp in src.groupby(list(group_cols)):
        key_tuple = keys if isinstance(keys, tuple) else (keys,)
        row = dict(zip(group_cols, key_tuple))
        s = grp[value_col].dropna()
        if len(s) < min_n:
            row["err_lo"], row["err_hi"] = np.nan, np.nan
        else:
            row["err_lo"] = s.quantile(q[0])
            row["err_hi"] = s.quantile(q[1])
        out.append(row)
    return pd.DataFrame(out)


def _attach_errorbars(agg_df, bounds_df, group_cols, val_col="MAC_CAD_per_tCO2e"):
    """Merges facility-level err_lo/err_hi onto an aggregated frame and
    converts them to the (lower, upper) OFFSETS ax.errorbar expects,
    clipped so a bound that crosses the point estimate (possible when the
    aggregate bar sits outside the facility-level IQR, e.g. because the
    aggregate is abatement-weighted while the whisker is not) never
    produces a negative offset."""
    merged = agg_df.merge(bounds_df, on=list(group_cols), how="left")
    merged["yerr_lo"] = (merged[val_col] - merged["err_lo"]).clip(lower=0)
    merged["yerr_hi"] = (merged["err_hi"] - merged[val_col]).clip(lower=0)
    return merged


def _panel_caption(ax, letter, text, fontsize=10):
    """Bottom-of-panel caption ('a.  <text>') in place of a top title --
    keeps every sensitivity figure's panels labelled the same way."""
    ax.set_xlabel(f"{letter}.  {text}", fontsize=fontsize, fontweight="bold", labelpad=9)


def _wrap_label(s, width=11, max_lines=2):
    """Wraps a category name onto up to `max_lines` lines instead of
    rotating tick labels -- e.g. 'Smelting and Refining' -> 'Smelting and\\nRefining'."""
    parts = textwrap.wrap(str(s), width=width, break_long_words=False)
    return "\n".join(parts[:max_lines])


# ── National cumulative-stage MAC (all tiers, matches the headline MAC
# curves) — the "how does the whole picture move" view. ────────────────────
scenario_national = aggregate_mac(bundle_mac_df, ["bundle", "stage"])
scenario_national["bundle"] = pd.Categorical(scenario_national["bundle"],
                                              categories=BUNDLE_ORDER, ordered=True)
scenario_national = scenario_national.sort_values(["stage", "bundle"]).reset_index(drop=True)
_national_bounds = _facility_level_bounds(
    bundle_mac_df[bundle_mac_df["delta_em_t_CO2e"] != 0], ["bundle", "stage"])
scenario_national = _attach_errorbars(scenario_national, _national_bounds, ["bundle", "stage"])

# ── Medium/High-tier-isolated increment — the "how much did the levers we
# actually changed move things" view. ───────────────────────────────────────
_tier_inc = _incremental_tier_mac(bundle_mac_df)
_tier_inc = _tier_inc[_tier_inc["delta_em_t_CO2e"] != 0]
# Facility-level MAC ratio for the tier-isolated increment itself (not
# computed by _incremental_tier_mac(), which only differences the cost/
# emissions columns) -- needed so _facility_level_bounds has a per-facility
# MAC value to take the 25th/75th percentile of, same as every other panel.
_tier_inc["MAC_CAD_per_tCO2e"] = _tier_inc["delta_cost_CAD"] / _tier_inc["delta_em_t_CO2e"]
scenario_tier = (_tier_inc.groupby(["bundle", "tier"], as_index=False)
                 .agg(n_facilities=("facility_id", "nunique"),
                      delta_cost_total=("delta_cost_CAD", "sum"),
                      delta_em_total=("delta_em_t_CO2e", "sum"),
                      n_cost_competitive=("delta_cost_CAD",
                                          lambda s: int((s < 0).sum()))))
scenario_tier["MAC_CAD_per_tCO2e"] = np.where(
    scenario_tier["delta_em_total"] != 0,
    scenario_tier["delta_cost_total"] / scenario_tier["delta_em_total"], np.nan)
scenario_tier["pct_cost_competitive"] = (
    scenario_tier["n_cost_competitive"] / scenario_tier["n_facilities"])
scenario_tier["bundle"] = pd.Categorical(scenario_tier["bundle"],
                                          categories=BUNDLE_ORDER, ordered=True)
scenario_tier = scenario_tier.sort_values(["tier", "bundle"]).reset_index(drop=True)
_tier_bounds = _facility_level_bounds(_tier_inc, ["bundle", "tier"])
scenario_tier = _attach_errorbars(scenario_tier, _tier_bounds, ["bundle", "tier"])

# ── Electrification potential: PJ of (cumulative, all-tier) useful heat
# that is cost-competitive (delta_cost_CAD < 0) under each bundle, by stage —
# the "how big is the adoption envelope" view. ──────────────────────────────
_pot = bundle_mac_df.dropna(subset=["delta_cost_CAD", "useful_heat_pj"]).copy()
_pot_total = (_pot.groupby(["bundle", "stage"], as_index=False)
              .agg(total_heat_pj=("useful_heat_pj", "sum")))
_pot_competitive = (_pot[_pot["delta_cost_CAD"] < 0]
                    .groupby(["bundle", "stage"], as_index=False)
                    .agg(competitive_heat_pj=("useful_heat_pj", "sum")))
scenario_potential = _pot_total.merge(_pot_competitive, on=["bundle", "stage"], how="left")
scenario_potential["competitive_heat_pj"] = scenario_potential["competitive_heat_pj"].fillna(0.0)
scenario_potential["pct_heat_competitive"] = np.where(
    scenario_potential["total_heat_pj"] != 0,
    scenario_potential["competitive_heat_pj"] / scenario_potential["total_heat_pj"], np.nan)
scenario_potential["bundle"] = pd.Categorical(scenario_potential["bundle"],
                                               categories=BUNDLE_ORDER, ordered=True)
scenario_potential = scenario_potential.sort_values(["stage", "bundle"]).reset_index(drop=True)
# NOTE: no error bars on this bar -- individual-facility spread genuinely
# doesn't translate to a meaningful whisker here. Every OTHER error bar in
# this file is on an INTENSIVE ratio (MAC, CAD/tonne): a single facility's
# own MAC sits on the SAME scale as the group's aggregate MAC, so a
# facility-level percentile is a sensible whisker around the bar. This bar
# is an EXTENSIVE sum (total PJ across every facility in the group): a
# single facility's own competitive-heat PJ is, by construction, a small
# fraction of that sum (with dozens-to-hundreds of facilities per group),
# so its 25th-75th percentile sits far below the bar almost everywhere --
# the resulting whisker would stretch from near-zero to the bar top on
# essentially every bar, which is not a meaningful uncertainty band, just
# an artifact of comparing one facility's size to the group's total. There
# is no bootstrap alternative either (the pipeline uses no bootstrap; see the
# module note above _facility_level_bounds()), so this bar is shown
# without a whisker rather than with a misleading one.

# ── FigS1 disaggregation data: WHERE the headline national MAC comparison
# comes from, at the final stage (Stage 3 = full 2050 economy, Low+Med+High).
# Two views: by sector, and by province. ────────────────────────────────────
_FINAL_STAGE = 3
_stage3_df = bundle_mac_df[bundle_mac_df["stage"] == _FINAL_STAGE]

scenario_sector_s3 = aggregate_mac(_stage3_df, ["bundle", "sector"])
scenario_sector_s3["bundle"] = pd.Categorical(scenario_sector_s3["bundle"],
                                               categories=BUNDLE_ORDER, ordered=True)
_SECTOR_ORDER = (scenario_sector_s3.dropna(subset=["MAC_CAD_per_tCO2e"])
                  .groupby("sector")["n_facilities"].sum()
                  .sort_values(ascending=False).index.tolist())
scenario_sector_s3 = scenario_sector_s3.sort_values(["sector", "bundle"]).reset_index(drop=True)
_sector_bounds = _facility_level_bounds(
    _stage3_df[_stage3_df["delta_em_t_CO2e"] != 0], ["bundle", "sector"])
scenario_sector_s3 = _attach_errorbars(scenario_sector_s3, _sector_bounds, ["bundle", "sector"])

scenario_province_s3 = aggregate_mac(_stage3_df, ["bundle", "province"])
scenario_province_s3["bundle"] = pd.Categorical(scenario_province_s3["bundle"],
                                                 categories=BUNDLE_ORDER, ordered=True)
_PROVINCE_ORDER = (scenario_province_s3.dropna(subset=["MAC_CAD_per_tCO2e"])
                    .groupby("province")["n_facilities"].sum()
                    .sort_values(ascending=False).index.tolist())
scenario_province_s3 = scenario_province_s3.sort_values(["province", "bundle"]).reset_index(drop=True)
_province_bounds = _facility_level_bounds(
    _stage3_df[_stage3_df["delta_em_t_CO2e"] != 0], ["bundle", "province"])
scenario_province_s3 = _attach_errorbars(scenario_province_s3, _province_bounds, ["bundle", "province"])

# ── Low/Medium/High tier decomposition per bundle, each tier at its own
# vintage year: Low is Stage 1 as-is (Stage 1's cumulative total IS Low-tier
# only, so no differencing needed); Medium/High reuse the tier-isolated
# increments already computed above in scenario_tier (Stage 2 minus Stage 1,
# Stage 3 minus Stage 2). Together these show which temperature tier is
# actually driving the national MAC gap between bundles. ───────────────────
_low_tier_mac = scenario_national.loc[scenario_national["stage"] == 1,
                                       ["bundle", "MAC_CAD_per_tCO2e", "yerr_lo", "yerr_hi"]].copy()
_low_tier_mac["tier"] = "Low"
_medhigh_tier_mac = scenario_tier[["bundle", "tier", "MAC_CAD_per_tCO2e", "yerr_lo", "yerr_hi"]].copy()
scenario_tier_all = pd.concat([_low_tier_mac, _medhigh_tier_mac], ignore_index=True)
_TIER_ORDER = ["Low", "Medium", "High"]
scenario_tier_all["tier"] = pd.Categorical(scenario_tier_all["tier"], categories=_TIER_ORDER, ordered=True)
scenario_tier_all["bundle"] = pd.Categorical(scenario_tier_all["bundle"],
                                              categories=BUNDLE_ORDER, ordered=True)
scenario_tier_all = scenario_tier_all.sort_values(["tier", "bundle"]).reset_index(drop=True)

# ── Assumptions table (for the Excel export, so the bundle definitions
# travel with the results). ─────────────────────────────────────────────────
_assumptions_rows = [
    {"bundle": "Current Measures (baseline)", "price_ef_scenario": "Current Measures",
     "med_high_capex_scale": 1.0, "med_high_efficiency": _BASE_MED_HIGH_ELEC_EFF},
    {"bundle": "Global Net-Zero (baseline)", "price_ef_scenario": "Global Net-Zero",
     "med_high_capex_scale": 1.0, "med_high_efficiency": _BASE_MED_HIGH_ELEC_EFF},
]
_PRICE_SCENARIO_LABEL = {
    "Global_Net_Zero": "Global Net-Zero",
    "Current":         "Current Measures",
}
for _label, _p in SCENARIO_BUNDLES.items():
    _assumptions_rows.append({
        "bundle": _label,
        "price_ef_scenario": _PRICE_SCENARIO_LABEL[_p["price_scenario"]],
        "med_high_capex_scale": _p["elec_capex_scale"],
        "med_high_efficiency": _p["med_high_elec_eff"],
    })
scenario_assumptions = pd.DataFrame(_assumptions_rows)
scenario_assumptions["bundle"] = pd.Categorical(scenario_assumptions["bundle"],
                                                 categories=BUNDLE_ORDER, ordered=True)
scenario_assumptions = scenario_assumptions.sort_values("bundle").reset_index(drop=True)

# ── Excel export ─────────────────────────────────────────────────────────
# Written together with the one-at-a-time (OAT) tables further below, to a
# single sensitivity_results.xlsx ("Scen_" = scenario bundles, "OAT_" =
# one-at-a-time parameter sensitivity).
_sensitivity_sheets = [
    ("Scen_Assumptions", scenario_assumptions,
     "Scenario bundles (Optimistic / Pessimistic and the two baselines): price/EF scenario, Med/High CAPEX scale and efficiency"),
    ("Scen_National_by_Stage", scenario_national,
     "National MAC per bundle and stage (cumulative, all tiers up to that stage)"),
    ("Scen_MedHigh_Tier_Isolated", scenario_tier,
     "National MAC of the Medium/High-temperature tier alone, per bundle and stage"),
    ("Scen_Electrification_Potential", scenario_potential,
     "Electrification potential per bundle and stage"),
    ("Scen_Stage3_by_Sector", scenario_sector_s3,
     "Stage 3 (all heat) MAC by subsector per bundle"),
    ("Scen_Stage3_by_Province", scenario_province_s3,
     "Stage 3 (all heat) MAC by province per bundle"),
    ("Scen_Stage3_by_Tier", scenario_tier_all,
     "Stage 3 (all heat) MAC by temperature tier per bundle"),
    ("Scen_Quadrant_by_Province", bundle_quadrant_by_province,
     "Cost/emissions quadrant classification of facility MACs by province per bundle"),
    ("Scen_Quadrant_by_Sector", bundle_quadrant_by_sector,
     "Cost/emissions quadrant classification of facility MACs by subsector per bundle"),
]

# ── Figures ──────────────────────────────────────────────────────────────
_stage_labels = [f"Stage {s}\n({STAGE_YEARS_SENS[s]}, {STAGE_TIER_SCOPE[s]})" for s in (1, 2, 3)]


def _grouped_bar(ax, df, x_col, x_order, y_col, x_labels, ylabel,
                  rotation=0, ha="center", label_fontsize=10, ylabel_fontsize=None,
                  ytick_fontsize=None, yerr_lo_col=None, yerr_hi_col=None):
    """Grouped bar chart, one cluster of BUNDLE_ORDER bars per x_order
    category. If yerr_lo_col/yerr_hi_col are given (individual
    facility-level percentile offsets already computed by
    _attach_errorbars), draws error-bar whiskers on every bar. No top
    title -- callers add a bottom letter caption via _panel_caption()
    instead."""
    x = np.arange(len(x_order))
    n = len(BUNDLE_ORDER)
    width = 0.8 / n
    for i, bundle in enumerate(BUNDLE_ORDER):
        sub = df[df["bundle"] == bundle].set_index(x_col).reindex(x_order)
        xpos = x + (i - (n - 1) / 2) * width
        ax.bar(xpos, sub[y_col].values, width,
               color=_BUNDLE_COLORS[bundle], edgecolor="black", linewidth=0.6,
               label=bundle)
        if yerr_lo_col is not None and yerr_hi_col is not None:
            ax.errorbar(xpos, sub[y_col].values,
                        yerr=[sub[yerr_lo_col].values, sub[yerr_hi_col].values],
                        fmt="none", ecolor="black", elinewidth=0.9, capsize=2, alpha=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels(x_labels, fontsize=label_fontsize, rotation=rotation, ha=ha)
    ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
    ax.set_ylabel(ylabel, fontsize=ylabel_fontsize or label_fontsize)
    ax.tick_params(axis="y", labelsize=ytick_fontsize or label_fontsize)
    ax.grid(axis="y", alpha=0.3)


# FigS1 — national cumulative MAC (all tiers) by stage, 4 bundles (top-left,
# unchanged data/logic from before), paired in the top row with the
# temperature-tier decomposition (top-right) -- so the headline comparison
# sits right next to which temperature tier is driving it. The bottom row
# keeps the sector and province disaggregation panels. Every panel carries
# individual facility-level 25th-75th percentile error bars (see
# _facility_level_bounds above), and panel labels sit as "a./b./c./d."
# captions below each subplot instead of a title above it. Sector/province
# category names wrap onto two lines (_wrap_label) rather than rotating
# tick labels.
_final_stage_year = STAGE_YEARS_SENS[_FINAL_STAGE]
fig = plt.figure(figsize=(16, 12), layout="constrained")
gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1])

ax_main = fig.add_subplot(gs[0, 0])
_grouped_bar(ax_main, scenario_national, "stage", [1, 2, 3], "MAC_CAD_per_tCO2e",
             _stage_labels, r"MAC (CAD/t CO$_2$e)", label_fontsize=14,
             yerr_lo_col="yerr_lo", yerr_hi_col="yerr_hi")
ax_main.legend(frameon=True, fontsize=17, loc="upper left")
_panel_caption(ax_main, "a", "Scenario bundle comparison, national cumulative MAC",
               fontsize=17)

ax_tier = fig.add_subplot(gs[0, 1])
_grouped_bar(ax_tier, scenario_tier_all, "tier", _TIER_ORDER, "MAC_CAD_per_tCO2e",
             _TIER_ORDER, r"MAC (CAD/t CO$_2$e)", label_fontsize=14,
             yerr_lo_col="yerr_lo", yerr_hi_col="yerr_hi")
_panel_caption(ax_tier, "b", "By temperature tier", fontsize=17)

ax_sector = fig.add_subplot(gs[1, 0])
_sector_labels = [_wrap_label(SECTOR_DISPLAY.get(s, s.title())) for s in _SECTOR_ORDER]
_grouped_bar(ax_sector, scenario_sector_s3, "sector", _SECTOR_ORDER, "MAC_CAD_per_tCO2e",
             _sector_labels, r"MAC (CAD/t CO$_2$e)", label_fontsize=14,
             yerr_lo_col="yerr_lo", yerr_hi_col="yerr_hi")
_panel_caption(ax_sector, "c", f"By sector (Stage 3, {_final_stage_year})", fontsize=17)

ax_province_container = gs[1, 1]
_ab_key = next(p for p in _PROVINCE_ORDER if str(p).strip().upper() == "ALBERTA")
_rest_provinces = [p for p in _PROVINCE_ORDER if p != _ab_key]
# Alberta's MAC magnitude swamps every other province's bars on a shared
# y-axis (see note below), so panel d is split into two sub-subplots on
# independent y-scales instead of one axis: a narrow one for Alberta,
# a wider one for the other five provinces, sharing only the x-grouping
# logic (_grouped_bar) and the panel caption underneath.
_province_gs = ax_province_container.subgridspec(1, 2, width_ratios=[1, 7], wspace=0.08)
ax_province_ab   = fig.add_subplot(_province_gs[0, 0])
ax_province_rest = fig.add_subplot(_province_gs[0, 1])

_rest_labels = ["SK" if str(p).strip().upper() == "SASKATCHEWAN" else _wrap_label(str(p).title())
                 for p in _rest_provinces]
_grouped_bar(ax_province_rest, scenario_province_s3, "province", _rest_provinces, "MAC_CAD_per_tCO2e",
             _rest_labels, r"MAC (CAD/t CO$_2$e)", label_fontsize=13,
             yerr_lo_col="yerr_lo", yerr_hi_col="yerr_hi")

_grouped_bar(ax_province_ab, scenario_province_s3, "province", [_ab_key], "MAC_CAD_per_tCO2e",
             ["Alberta"], r"MAC (CAD/t CO$_2$e)", label_fontsize=13,
             yerr_lo_col="yerr_lo", yerr_hi_col="yerr_hi")
ax_province_ab.set_title("Separate scale", fontsize=11, style="italic", pad=6)

# Caption sits under the wider (5-province) axis; it still labels the
# whole d panel -- Alberta's own axis is read as part of the same panel,
# just rescaled so it doesn't compress the other five provinces' bars
# into an unreadable band near zero.
_panel_caption(ax_province_rest, "d", f"By province (Stage 3, {_final_stage_year})", fontsize=17)
# Alberta shows up as a large negative-MAC outlier here across every
# bundle. This is a real feature of the province, not a data artifact:
# Alberta's electricity is comparatively cheap (so switching off NG lowers
# cost -- the numerator, delta_cost_total, goes negative) while its grid
# is still one of the most carbon-intensive in Canada (so the emissions
# reduction from switching -- the denominator, delta_em_total -- is small,
# or even negative in the earliest stage/years, i.e. electrifying can
# briefly make Alberta facilities' emissions WORSE before the grid cleans
# up). A negative-over-small-or-negative division produces exactly this:
# a MAC that is very large in magnitude and can flip sign, rather than the
# well-behaved "cheap decarbonization" story a large negative MAC usually
# tells elsewhere. compute_facility_mac() flags this class of row (see its
# "Perverse (cost up AND emissions worse)" sanity-check print) -- this
# panel is where that shows up visually. It is expected to shrink under
# Global Net-Zero (Alberta's grid EF trajectory decarbonizes faster
# there). Pessimistic runs on Current Measures' grid EF, so it is not
# expected to shrink this panel further relative to the plain Current
# Measures baseline; Optimistic, on Global Net-Zero's EF, is the
# bundle expected to shrink it instead.

plt.savefig(OUTPUT_DIR / "FigS1_Scenario_Sensitivity_MAC_by_Stage.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigS1_Scenario_Sensitivity_MAC_by_Stage.png "
      "(a = national cumulative MAC by stage, 4 bundles; b = Stage 3 "
      "temperature-tier decomposition; c = Stage 3 disaggregation by "
      "sector; d = Stage 3 disaggregation by province, Alberta split "
      "onto its own y-scale sub-panel; all panels carry individual "
      "facility-level 25th-75th percentile error bars)")

# FigS2 — facility-level MAC distribution (boxplot) for the same 4 bundles
# FigS1 panel a summarizes as a bar with a facility-level percentile whisker: one box per
# (bundle x stage), color-coded by stage, x-axis grouped by bundle. Mirrors
# plot_mac_boxplots()'s style in 07_electrification_and_mac_stage7_8.py,
# including its hatching convention for boxes where a majority of
# facilities see electrification INCREASE net emissions
# (delta_em_t_CO2e < 0), and the same principle of fencing outliers with
# _iqr_filter_mac() on the SAME grouping the box itself is drawn from
# (bundle, stage) -- at ~450 facilities per box here, the same 3.0x fence
# used everywhere else in this pipeline is well-supported, and without it
# a single extreme-magnitude facility (see the Alberta note on FigS1
# panel d) would set the axis scale and flatten every other box to an
# unreadable sliver near zero.
bundle_mac_df_filt, _n_s2_outliers, _ = _iqr_filter_mac(bundle_mac_df, group_cols=("bundle", "stage"))
print(f"  FigS2 boxplot MAC IQR filter: removed {_n_s2_outliers} facility-stage rows "
      f"({100*_n_s2_outliers/max(len(bundle_mac_df),1):.1f}%) before plotting.")

_stage_palette_s2 = {1: "#9ecae1", 2: "#4C72B0", 3: "#084594"}
_box_w_s2 = 0.6 / 3
_spacing_s2 = _box_w_s2 * 1.15
_stage_offset_s2 = {s: (i - 1) * _spacing_s2 for i, s in enumerate((1, 2, 3))}

fig, ax = plt.subplots(figsize=(13, 7), layout="constrained")
for stage in (1, 2, 3):
    s_sub = bundle_mac_df_filt[bundle_mac_df_filt["stage"] == stage]
    positions, grp_data, agg_macs, pct_perverse = [], [], [], []
    for i, bundle in enumerate(BUNDLE_ORDER):
        b_sub = s_sub[s_sub["bundle"] == bundle]
        vals = b_sub["MAC_CAD_per_tCO2e"].dropna().values
        if len(vals) == 0:
            continue
        positions.append(i + _stage_offset_s2[stage])
        grp_data.append(vals)
        # The diamond's position is the SAME value FigS1's bar for this
        # bundle/stage shows -- looked up from scenario_national (built
        # off the unfiltered bundle_mac_df) rather than recomputed from
        # b_sub, since b_sub is IQR-fenced for the box/whiskers here and
        # scenario_national is not: recomputing sum(delta_cost)/sum(delta_em)
        # from the fenced subset would silently drift from FigS1's number.
        agg_macs.append(scenario_national.loc[
            (scenario_national["bundle"] == bundle) & (scenario_national["stage"] == stage),
            "MAC_CAD_per_tCO2e"].iloc[0])
        pct_perverse.append((b_sub["delta_em_t_CO2e"] < 0).mean())
    bp = ax.boxplot(
        grp_data, positions=positions, widths=_box_w_s2, patch_artist=True,
        showfliers=False, showmeans=False,
        medianprops={"color": "white", "linewidth": 1.5},
        boxprops={"facecolor": _stage_palette_s2[stage], "alpha": 0.85},
        whiskerprops={"color": "black"}, capprops={"color": "black"},
    )
    for box_patch, pos, agg_mac, pct in zip(bp["boxes"], positions, agg_macs, pct_perverse):
        if pd.notna(agg_mac):
            ax.plot(pos, agg_mac, marker="D", markerfacecolor="gold",
                    markeredgecolor="black", markersize=6, zorder=4)
        if pct >= 0.5:
            box_patch.set_hatch("///")
ax.set_xticks(range(len(BUNDLE_ORDER)))
ax.set_xticklabels([_BUNDLE_TICK_LABELS[b] for b in BUNDLE_ORDER], fontsize=12)
ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
ax.set_ylabel(r"Facility MAC (CAD/t CO$_2$e)", fontsize=13)
ax.grid(axis="y", alpha=0.3)
_stage_legend_s2 = [
    mpatches.Patch(facecolor=_stage_palette_s2[s], edgecolor="black",
                   label=f"Stage {s} ({STAGE_YEARS_SENS[s]})")
    for s in (1, 2, 3)
] + [
    plt.Line2D([0], [0], marker="D", color="none", markerfacecolor="gold",
               markeredgecolor="black", markersize=6, label="Aggregate MAC"),
]
ax.legend(handles=_stage_legend_s2, fontsize=9, loc="upper left", framealpha=0.9)
plt.savefig(OUTPUT_DIR / "FigS2_Scenario_Sensitivity_MAC_Boxplot.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigS2_Scenario_Sensitivity_MAC_Boxplot.png "
      "(facility-level MAC distribution, 4 bundles x 3 stages -- the "
      "boxplot companion to FigS1 panel a's mean-bar view)")

# ═════════════════════════════════════════════════════════════════════════
# STAGE 8c — One-at-a-time (OAT) individual-parameter sensitivity
# ═════════════════════════════════════════════════════════════════════════
# Run separately per baseline scenario (Current Measures, Global Net-Zero)
# rather than against a single pooled baseline: each scenario's own
# unmodified Stage 3 MAC (already computed by Stage 8, in mac_df -- no
# re-run needed) is the reference point for that scenario's own sweep, so
# every bar/box here is read against a real, concrete baseline rather than
# an average of two different price/EF/GDP trajectories. Price, grid EF,
# and GDP are therefore NOT swept here -- they're what distinguishes the
# two scenarios in the first place, not an input to vary within one.
#
# The three levers swept, in both scenarios: Med/High CAPEX and Med/High
# efficiency reuse the same bound values as the Optimistic/Pessimistic
# bundles above (0.75x/1.5x, 60%/90%). Discount rate has no existing bound
# pair to reuse -- 4%/9% is an illustrative +/-2.5pp-ish band around the
# 6.5% baseline (a fairly standard range in industrial decarbonization
# techno-economic studies, e.g. NREL ATB's low/high WACC scenarios for
# capital-intensive tech), not a value sourced elsewhere in this pipeline.
# Adjust if a more specific range is preferred.
print("\n" + "=" * 70)
print("STAGE 8c – One-at-a-Time Parameter Sensitivity (per baseline scenario)")
print("=" * 70)

OAT_SCENARIOS = [("Current", "Current Measures"), ("Global_Net_Zero", "Global Net-Zero")]
OAT_LEVER_PARAMS = {
    "Med/High CAPEX":      [(0.75, _BASE_MED_HIGH_ELEC_EFF, _BASE_DISCOUNT_RATE, "0.75x"),
                             (1.5,  _BASE_MED_HIGH_ELEC_EFF, _BASE_DISCOUNT_RATE, "1.5x")],
    "Med/High Efficiency": [(_BASE_ELEC_CAPEX_SCALE, 0.60, _BASE_DISCOUNT_RATE, "60%"),
                             (_BASE_ELEC_CAPEX_SCALE, 0.90, _BASE_DISCOUNT_RATE, "90%")],
    "Discount Rate":       [(_BASE_ELEC_CAPEX_SCALE, _BASE_MED_HIGH_ELEC_EFF, 0.04, "4%"),
                             (_BASE_ELEC_CAPEX_SCALE, _BASE_MED_HIGH_ELEC_EFF, 0.09, "9%")],
}
OAT_PARAM_ORDER = ["Med/High CAPEX", "Med/High Efficiency", "Discount Rate"]


def _run_oat_lever(elec_capex_scale, med_high_elec_eff, discount_rate, scenario_key, tag, param):
    """One compute_facility_mac() call with CAPEX/efficiency/discount rate
    overridden (whichever one `param` doesn't test stays at its base
    value), keeping only `scenario_key`'s rows (the other scenario's rows
    from the same call are computed but discarded, same pattern as
    _run_bundle() above). Globals restored in `finally`."""
    global ELEC_CAPEX_SCALE, MED_HIGH_ELEC_EFF, DISCOUNT_RATE
    try:
        ELEC_CAPEX_SCALE  = elec_capex_scale
        MED_HIGH_ELEC_EFF = med_high_elec_eff
        DISCOUNT_RATE     = discount_rate
        _df = compute_facility_mac(sizing_df, ef_cur, ef_nz, gdp_cur, gdp_nz)
        _df = _df[_df["scenario"] == scenario_key].copy()
        _df["oat_scenario"] = scenario_key
        _df["oat_group"] = tag
        _df["oat_parameter"] = param
        return _df
    finally:
        ELEC_CAPEX_SCALE  = _BASE_ELEC_CAPEX_SCALE
        MED_HIGH_ELEC_EFF = _BASE_MED_HIGH_ELEC_EFF
        DISCOUNT_RATE     = _BASE_DISCOUNT_RATE


_oat_frames = []
for _scenario_key, _scenario_label in OAT_SCENARIOS:
    _baseline_s = mac_df[mac_df["scenario"] == _scenario_key].copy()
    _baseline_s["oat_scenario"] = _scenario_key
    _baseline_s["oat_group"] = "Baseline"
    _baseline_s["oat_parameter"] = "Baseline"
    _oat_frames.append(_baseline_s)
    for _param, _bounds in OAT_LEVER_PARAMS.items():
        for _capex, _eff, _disc, _tag in _bounds:
            print(f"  Running OAT sweep: [{_scenario_label}] {_param} = {_tag}")
            _oat_frames.append(_run_oat_lever(_capex, _eff, _disc, _scenario_key, _tag, _param))
oat_mac_df = pd.concat(_oat_frames, ignore_index=True)
print(f"  Baseline restored: ELEC_CAPEX_SCALE={ELEC_CAPEX_SCALE:.2f}, "
      f"MED_HIGH_ELEC_EFF={MED_HIGH_ELEC_EFF:.2f}, DISCOUNT_RATE={DISCOUNT_RATE:.3f}.")

# ── National cumulative-stage MAC, per (scenario, parameter, group, stage) ─
# Each scenario's Baseline is computed once (its own row/whisker), not
# merged into every parameter's slice -- a scenario's baseline value
# doesn't depend on which parameter it's being read alongside, so there's
# nothing to relabel or duplicate.
_oat_agg_frames = []
for _scenario_key, _scenario_label in OAT_SCENARIOS:
    for _slice in (
        oat_mac_df[(oat_mac_df["oat_scenario"] == _scenario_key) & (oat_mac_df["oat_parameter"] == "Baseline")],
        *[oat_mac_df[(oat_mac_df["oat_scenario"] == _scenario_key) & (oat_mac_df["oat_parameter"] == _param)]
          for _param in OAT_PARAM_ORDER],
    ):
        _agg = aggregate_mac(_slice, ["oat_scenario", "oat_parameter", "oat_group", "stage"])
        _bnd = _facility_level_bounds(_slice, ["oat_scenario", "oat_parameter", "oat_group", "stage"])
        _agg = _attach_errorbars(_agg, _bnd, ["oat_scenario", "oat_parameter", "oat_group", "stage"])
        _oat_agg_frames.append(_agg)
oat_national = pd.concat(_oat_agg_frames, ignore_index=True)


def _scenario_baseline(scenario_key, stage=3):
    """(MAC value, yerr_lo, yerr_hi) for one scenario's own unmodified
    baseline at the given stage."""
    row = oat_national[(oat_national["oat_scenario"] == scenario_key) &
                        (oat_national["oat_parameter"] == "Baseline") &
                        (oat_national["stage"] == stage)]
    return row["MAC_CAD_per_tCO2e"].iloc[0], row["yerr_lo"].iloc[0], row["yerr_hi"].iloc[0]


# ── Assumptions table (bound definitions, for the Excel export) ──────────
_oat_assumptions_rows = []
for _scenario_key, _scenario_label in OAT_SCENARIOS:
    _oat_assumptions_rows.append({
        "scenario": _scenario_label, "parameter": "Baseline", "group": "Baseline",
        "detail": f"{_scenario_label}, every other parameter at its pipeline-default value",
    })
    for _param, _bounds in OAT_LEVER_PARAMS.items():
        for _capex, _eff, _disc, _tag in _bounds:
            _oat_assumptions_rows.append({
                "scenario": _scenario_label, "parameter": _param, "group": _tag,
                "detail": (f"{_scenario_label}, Med/High CAPEX scale={_capex}, "
                           f"Med/High efficiency={_eff:.0%}, discount rate={_disc:.1%}"),
            })
oat_assumptions = pd.DataFrame(_oat_assumptions_rows)

write_multisheet_workbook(OUTPUT_DIR / "sensitivity_results.xlsx", _sensitivity_sheets + [
    ("OAT_Assumptions", oat_assumptions,
     "One-at-a-time sensitivity: bound definitions for each parameter (CAPEX scale, efficiency, discount rate)"),
    ("OAT_National_by_Stage", oat_national,
     "Cumulative all-tier national MAC per scenario, parameter, bound and stage"),
    ("OAT_Facility_MAC", oat_mac_df,
     "Full facility-level MAC rows behind FigS3"),
])
print("  Saved: sensitivity_results.xlsx "
      "(Scen_* = scenario-bundle tables; OAT_* = one-at-a-time tables, "
      "OAT_Facility_MAC = full facility-level rows behind FigS3)")

# ── Shared tornado-row helpers for FigS3 (one row per swept parameter,
# sorted by sensitivity range, bars/boxes drawn from that scenario's OWN
# baseline -- so a parameter's two bounds landing on the same side of the
# reference line genuinely means something (e.g. CAPEX direction not
# fully offsetting a large efficiency swing), not an artifact of comparing
# against a different scenario's mix. ────────────────────────────────────
_BOUND_ROLE_COLORS = ("#4C78A8", "#E4762C")  # first-listed bound (blue) / second-listed (orange)


def _oat_bounds(scenario_key, param, oat_df):
    """[(bound_tag, MAC value, yerr_lo, yerr_hi), ...] for one scenario's
    one parameter, in definition order (first entry = blue, second =
    orange)."""
    sub = oat_df[(oat_df["oat_scenario"] == scenario_key) & (oat_df["oat_parameter"] == param)]
    tags = list(dict.fromkeys(sub["oat_group"]))
    return [(t, *sub.loc[sub["oat_group"] == t, ["MAC_CAD_per_tCO2e", "yerr_lo", "yerr_hi"]].iloc[0])
            for t in tags]


def _tornado_rows_for(scenario_key):
    rows = []
    for param in OAT_PARAM_ORDER:
        bounds = _oat_bounds(scenario_key, param, oat_national[oat_national["stage"] == 3])
        rng = abs(bounds[-1][1] - bounds[0][1])
        rows.append((param, bounds, rng))
    rows.sort(key=lambda r: r[2])  # ascending, since barh row 0 plots at the bottom
    return rows


# FigS3: a tornado diagram, one panel per baseline scenario, one row per
# swept parameter (Med/High CAPEX, Med/High efficiency), each bound drawn
# as a horizontal box (25th-75th percentile of facility-level MAC) rather
# than a single mean bar. Same IQR-fencing rationale as FigS2 -- fenced on
# the (baseline + this parameter's two bounds) slice together, so a single
# extreme facility can't set the axis scale. The gold diamond is the
# aggregate MAC (sum(delta_cost)/sum(delta_em)) for that bound, pulled
# from oat_national rather than recomputed from the fenced box data --
# see the note on this pattern elsewhere in this file.
# Y-tick labels wrapped onto two lines (mirroring FigJ's/FigM's two-line
# treatment for labels that don't fit at this figure's larger font size).
_FIGS3_TWO_LINE_LABELS = {"Med/High CAPEX": "Med/High\nCAPEX",
                          "Med/High Efficiency": "Med/High\nEfficiency",
                          "Discount Rate": "Discount\nRate"}
fig, axes = plt.subplots(1, 2, figsize=(18, 7), layout="constrained")
_oat_stage3_raw = oat_mac_df[oat_mac_df["stage"] == 3]
_n_s4_total, _n_s4_outliers = 0, 0
for ax, (scenario_key, scenario_label) in zip(axes, OAT_SCENARIOS):
    tornado_rows = _tornado_rows_for(scenario_key)
    baseline_val, _, _ = _scenario_baseline(scenario_key)
    for i, (param, bounds, _rng) in enumerate(tornado_rows):
        sub_raw = _oat_stage3_raw[(_oat_stage3_raw["oat_scenario"] == scenario_key) &
                                   (_oat_stage3_raw["oat_parameter"].isin(["Baseline", param]))]
        sub, _n_out, _ = _iqr_filter_mac(sub_raw, group_cols=("oat_group",))
        _n_s4_total += len(sub_raw)
        _n_s4_outliers += _n_out
        for j, (tag, val, _lo, _hi) in enumerate(bounds):
            color = _BOUND_ROLE_COLORS[j]
            y_pos = i + (0.16 if j == 0 else -0.16)
            grp = sub.loc[sub["oat_group"] == tag]
            vals = grp["MAC_CAD_per_tCO2e"].dropna().values
            pct_perverse = (grp["delta_em_t_CO2e"] < 0).mean() if len(vals) else 0.0
            bp = ax.boxplot(
                [vals], positions=[y_pos], widths=0.26, vert=False, patch_artist=True,
                showfliers=False, showmeans=False,
                medianprops={"color": "white", "linewidth": 1.4},
                whiskerprops={"color": "black"}, capprops={"color": "black"},
            )
            ax.plot(val, y_pos, marker="D", markerfacecolor="gold",
                    markeredgecolor="black", markersize=6, zorder=4)
            bp["boxes"][0].set_facecolor(color)
            bp["boxes"][0].set_alpha(0.85)
            if pct_perverse >= 0.5:
                bp["boxes"][0].set_hatch("///")
            _cap_x = bp["caps"][1].get_xdata()[0] if len(vals) else baseline_val
            ax.text(_cap_x + 8, y_pos, tag, ha="left", va="center", fontsize=10)
    ax.axvline(baseline_val, color="black", linewidth=1.2, linestyle="--", zorder=1)
    ax.set_ylim(-0.6, len(tornado_rows) - 1 + 0.85)  # headroom so the baseline label clears the title
    ax.text(baseline_val, len(tornado_rows) - 1 + 0.62, f"Baseline: {baseline_val:.0f}",
            ha="center", va="bottom", fontsize=11, fontweight="bold")
    ax.set_yticks(range(len(tornado_rows)))
    ax.set_yticklabels([_FIGS3_TWO_LINE_LABELS.get(r[0], r[0]) for r in tornado_rows], fontsize=14)
    ax.set_xlabel(_bold_caption_xlabel(r"Facility MAC (CAD/t CO$_2$e), Stage 3", f"{chr(97 + [_k for _k, _ in OAT_SCENARIOS].index(scenario_key))}. {scenario_label}"),
                  fontsize=13)
    ax.tick_params(axis="x", labelsize=12)
    ax.grid(axis="x", alpha=0.3)
print(f"  FigS3 boxplot MAC IQR filter: removed {_n_s4_outliers} facility rows total across "
      f"both panels ({100*_n_s4_outliers/max(_n_s4_total,1):.1f}%) before plotting "
      "(Baseline rows are counted once per row, since each row fences its own "
      "Baseline+parameter slice together).")
plt.savefig(OUTPUT_DIR / "FigS3_OAT_Sensitivity_MAC_Boxplot.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: FigS3_OAT_Sensitivity_MAC_Boxplot.png "
      "(tornado diagram, one panel per baseline scenario: Med/High CAPEX "
      "and efficiency swept one at a time against that scenario's own "
      "Stage 3 MAC, sorted by sensitivity range; each bound shown as its "
      "facility-level MAC distribution)")

print("✓ Stage 8c (one-at-a-time parameter sensitivity) complete.")

print(f"  Baseline restored: ELEC_CAPEX_SCALE={ELEC_CAPEX_SCALE:.2f}, "
      f"MED_HIGH_ELEC_EFF={MED_HIGH_ELEC_EFF:.2f}.")
print("✓ Stage 8b (scenario-bundle sensitivity: Optimistic/Pessimistic) complete.")
