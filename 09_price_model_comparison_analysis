"""
09_price_model_comparison_analysis.py

Add-on analysis (like 08_scenario_sensitivity_analysis.py): compares this
pipeline's post-CA_YEAR fuel-price GROWTH SOURCE across three independent
models --
  - GCAM 6.0 NGFS   (this pipeline's BASE CASE everywhere else, via
                      get_ca_fuel_price() -- Natural Gas/Electricity/Oil/
                      Coal on GCAM's Canada-native, carbon-price-bearing
                      trajectory)
  - US EIA AEO 2026 (the fallback source get_ca_fuel_price() already uses
                      for the 4 non-GCAM TEMP_FUELS buckets and High_ZTC;
                      here forced onto EVERY fuel, including the 4 GCAM
                      covers, so it stands as its own independent model)
  - CER "Canada's Energy Future 2023" (this pipeline's CA_YEAR ANCHOR
                      source elsewhere in the pipeline, which reads only the
                      single CA_YEAR-observed price point; this file instead
                      reads CER's own full multi-year FORECAST, for both
                      Current Measures and Global Net-Zero)
-- and reports how much that price-model choice moves this pipeline's MAC
and LCOH outputs.

Produces:
  Fig16_Price_Model_Comparison.png   (NG / Electricity price trajectories,
                                       2023-2050, GCAM vs AEO vs CER, by
                                       province, Current Measures vs
                                       Global Net-Zero)
  Fig17_ElecNG_Price_Ratio_by_Model.png    (Electricity:Natural-Gas price ratio,
                                       same 3 models x 2 scenarios x
                                       province)
  Fig18_MAC_by_Price_Model.png        (facility-level Stage 3 (2050) MAC
                                       boxplots by province, GCAM vs AEO
                                       vs CER, faceted by scenario)
  Fig19a_LCOH_NG_Boiler_by_Price_Model.png  (facility-level Stage 3 (2050)
                                       NG boiler LCOH boxplots by province,
                                       Current Measures/Global Net-Zero;
                                       diamond = heat-weighted mean, the
                                       statistic Fig19b's bars show)
  Fig19b_LCOH_Electrode_Boiler_by_Price_Model.png (heat-weighted Stage 3 (2050)
                                       electrode boiler LCOH bars by
                                       province, with facility-level 95%
                                       CI error bars)
  Fig20_MAC_vs_ElecNG_Price_Ratio.png       (facility-level Stage 3 MAC
                                       distribution per model/scenario,
                                       ordered by that combination's own
                                       elec:NG ratio, each box's own
                                       aggregate MAC marked)
  Fig21_ElecFossil_Price_Gap_by_Province.png (2050 price difference between
                                       electricity and natural gas, and
                                       between electricity and the
                                       facilities' fossil-fuel mix, by
                                       province, GCAM vs AEO vs CER,
                                       Current Measures vs Global Net-Zero)
  price_model_and_trajectory_results.xlsx (every number behind the 7 price-model
                                       figures, including facility-level
                                       LCOH, facility-level MAC underlying
                                       Fig20's boxes, a min/max elec:NG
                                       ratio-by-model/scenario/year
                                       summary, and the Fig10 price and
                                       grid-EF trajectories)

IMPORTANT: GCAM remains this pipeline's base case everywhere else (Stages
1-12, 08_scenario_sensitivity_analysis.py) -- nothing in this file changes
get_ca_fuel_price()'s own behavior or any other stage's output. This file
only adds a READ-ONLY, parallel price function (_pm_price_cad_mmbtu())
used to temporarily re-run compute_facility_mac()/the LCOH functions
under a single forced price source, purely for this comparison. Where a
monkeypatch of the module-global get_ca_fuel_price name is needed (Section
3, MAC), it is restored in a try/finally immediately after use.

This file is an add-on, like 08_scenario_sensitivity_analysis.py -- not one
of the core numbered files; main.py runs it (see PIPELINE list there). It requires the CER Global
Net-Zero End-Use-Prices workbook (CA_FUEL_PRICE_GLOBAL_NET_ZERO_FILE,
03b_us_proxy_model_pricing_execution.py) to have loaded successfully;
if it didn't (see that file's load-time warning), this file skips CER
entirely and reports GCAM vs AEO only.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('08_scenario_sensitivity_analysis.py')
# via exec(), directly into THIS module's globals() dict -- same pattern as
# every other stage file in this pipeline (see e.g. 08b's header comment
# for the full rationale). Names this file specifically relies on:
#   ABBR_TO_PROV, CA_END_USE_PRICES_GJ, CA_YEAR, FUEL_PRICE, GJ_PER_MMBTU,
#   PROVINCE_TO_ABBR_BY_UPPER, _CA_FUEL_TO_AEO_KEY, _CA_OTHER_FUEL_BASE_PRICE_MMBTU_BY_PROVINCE,
#   _CA_PRICE_FUEL_KEY, _CA_PRICE_KEY_BASE_MMBTU_BY_PROVINCE, _aeo_fuel_ratio,
#   _ca_price_scenario_key, _interp_year_series, BASE_YEAR, OTHER_FUEL_PRICE_BASE_YEAR,
#   aggregate_mac, calculate_electrode_boiler_lcoh_cad, calculate_ng_boiler_lcoh_cad,
#   compute_boiler_heat_by_fuel_ca, compute_facility_mac, ef_cur, ef_nz, gdp_cur, gdp_nz,
#   gdp_scale, get_ca_fuel_price, ghgrp, mac_df, mpatches, np, pd, plt, sizing_df,
#   STAGE_YEARS_MAC
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '08_scenario_sensitivity_analysis.py'

_REQUIRED_NAMES = [
    'figt_export_df',
    'ABBR_TO_PROV', 'CA_END_USE_PRICES_GJ', 'CA_YEAR', 'FUEL_PRICE', 'GJ_PER_MMBTU',
    'PROVINCE_TO_ABBR_BY_UPPER', 'PROVINCE_ORDER_MAC', '_CA_FUEL_TO_AEO_KEY',
    '_CA_OTHER_FUEL_BASE_PRICE_MMBTU_BY_PROVINCE', '_CA_PRICE_FUEL_KEY',
    '_CA_PRICE_KEY_BASE_MMBTU_BY_PROVINCE', '_aeo_fuel_ratio', '_ca_price_scenario_key',
    '_interp_year_series', '_iqr_filter_mac', '_bold_caption_xlabel', 'BASE_YEAR', 'OTHER_FUEL_PRICE_BASE_YEAR',
    'aggregate_mac', 'calculate_electrode_boiler_lcoh_cad', 'calculate_ng_boiler_lcoh_cad',
    'compute_boiler_heat_by_fuel_ca', 'compute_facility_mac', 'ef_cur', 'ef_nz', 'gdp_cur', 'gdp_nz',
    'gdp_scale', 'get_ca_fuel_price', 'ghgrp', 'mac_df', 'sizing_df', 'STAGE_YEARS_MAC',
]

_RUNNING_UNDER_PIPELINE = globals().get('_PIPELINE_ORCHESTRATED', False)
if not _RUNNING_UNDER_PIPELINE and not all(_n in globals() for _n in _REQUIRED_NAMES):
    with open(_PREV_STAGE, 'r', encoding='utf-8') as _f:
        exec(compile(_f.read(), str(_PREV_STAGE), 'exec'), globals())

_missing = [] if _RUNNING_UNDER_PIPELINE else [n for n in _REQUIRED_NAMES if n not in globals()]
if _missing:
    raise RuntimeError(
        f"Auto-chain for 09_price_model_comparison_analysis.py did not produce required name(s): {_missing}. "
        "Run via main.py or check 08_scenario_sensitivity_analysis.py for errors.")

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd

OUTPUT_DIR = _pathlib.Path(globals().get("OUTPUT_DIR", _STAGE_DIR / "outputs"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

print("\n" + "=" * 70)
print("PRICE MODEL COMPARISON — GCAM 6.0 NGFS vs. EIA AEO 2026 vs. CER")
print("=" * 70)

_PM_HAVE_CER = bool(CA_END_USE_PRICES_GJ.get("Global_Net_Zero"))
_PM_MODELS = ("GCAM", "AEO", "CER") if _PM_HAVE_CER else ("GCAM", "AEO")
if not _PM_HAVE_CER:
    print("  [WARNING] CER Global Net-Zero prices not loaded -- CER dropped from this "
          "comparison; showing GCAM vs AEO only.")

_PM_SCENARIOS = [("Current", "Current Measures"), ("Global_Net_Zero", "Global Net-Zero")]
_PM_PROVINCES = ["ALBERTA", "BRITISH COLUMBIA", "MANITOBA", "ONTARIO", "QUEBEC", "SASKATCHEWAN"]
_PM_YEARS = list(range(CA_YEAR, 2051))

# Same 6 provinces every other MAC/LCOH figure in this pipeline covers,
# colored to visually echo the reference comparison figure this analysis
# was modeled on (Alberta gold, BC pale blue, Manitoba teal, Ontario navy,
# Quebec rust, Saskatchewan magenta).
_PM_PROV_COLORS = {
    "ALBERTA": "#E8A33D", "BRITISH COLUMBIA": "#8FCBEA", "MANITOBA": "#1B9E77",
    "ONTARIO": "#1F5FA8", "QUEBEC": "#C0521C", "SASKATCHEWAN": "#D783B0",
}
_PM_LINESTYLE = {"GCAM": "-", "AEO": "--", "CER": ":"}
_PM_MODEL_COLORS = {"GCAM": "#1F5FA8", "AEO": "#E8A33D", "CER": "#1B9E77"}


def _pm_prov_display(prov_upper):
    return ABBR_TO_PROV.get(PROVINCE_TO_ABBR_BY_UPPER.get(prov_upper, prov_upper), prov_upper.title())


# ── Section 1: one price function, forced through a single named source ───
def _pm_price_cad_mmbtu(model, province, fuel, scenario, year):
    """CAD/MMBtu price for *fuel* (any TEMP_FUELS bucket name or the
    'Natural_Gas'/'Electricity'/'Oil' price-key aliases -- same fuel
    spellings get_ca_fuel_price() accepts) at *province*/*scenario*/*year*,
    forced through a single named source:
      'GCAM' -> get_ca_fuel_price() UNCHANGED -- this pipeline's base case
                everywhere else. Natural Gas/Electricity/Oil/Coal ride
                GCAM 6.0 NGFS's Canada-native, carbon-price-bearing ratio;
                the remaining buckets and High_ZTC fall back to AEO exactly
                as get_ca_fuel_price() already does.
      'AEO'  -> the AEO 2026 ratio for EVERY fuel, including the 4 GCAM
                covers -- i.e. what get_ca_fuel_price() would return if
                GCAM's Canada-native override didn't exist.
      'CER'  -> for Natural Gas/Electricity/Oil, CER's OWN "Canada's
                Energy Future 2023" End-Use-Prices FORECAST level read
                directly (not a ratio) from CA_END_USE_PRICES_GJ -- a
                genuine third, independently-sourced price path,
                available for both Current Measures and Global Net-Zero
                (03b_us_proxy_model_pricing_execution.py). The
                remaining buckets, and any scenario CER has no series for
                (High_ZTC), fall back to the AEO ratio, same as the 'AEO'
                model and for the same reason get_ca_fuel_price() does.
    Every model shares the exact same observed base price level for a
    given fuel -- CA_YEAR (2023, _CA_PRICE_KEY_BASE_MMBTU_BY_PROVINCE) for
    Natural Gas/Electricity/Oil, or OTHER_FUEL_PRICE_BASE_YEAR (2025,
    _CA_OTHER_FUEL_BASE_PRICE_MMBTU_BY_PROVINCE) for the remaining fuel
    buckets -- only the forward-growth PATH differs by model, exactly
    like GCAM vs AEO already differ only in growth path within
    get_ca_fuel_price() itself.
    """
    if model == "GCAM":
        return get_ca_fuel_price(province, fuel, scenario, year)
    if fuel == "Still Gas and Petroleum Coke":
        fuel = "Natural_Gas"   # priced as Natural Gas, as in get_ca_fuel_price()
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
            raise ValueError(f"Unrecognized fuel bucket {fuel!r} for province {prov!r}.")
    aeo_key = _CA_FUEL_TO_AEO_KEY.get(fuel)
    if aeo_key is None:
        raise ValueError(f"Unrecognized fuel bucket {fuel!r} in _pm_price_cad_mmbtu().")
    base_year = CA_YEAR if price_key is not None else OTHER_FUEL_PRICE_BASE_YEAR

    if model == "CER" and price_key is not None:
        # CA_END_USE_PRICES_GJ's own keys are "Current"/"Global_Net_Zero" (the
        # CER workbook-file naming), NOT _ca_price_scenario_key()'s normalized
        # "Current"/"Net_Zero" (the _AEO_PRICES convention) -- "Current"
        # happens to match either way, but "Net_Zero" must be remapped to
        # "Global_Net_Zero" or this lookup silently misses and falls through
        # to AEO for every Net-Zero-scenario call, making the CER model
        # indistinguishable from AEO under Global Net-Zero.
        _cer_sc_key = "Global_Net_Zero" if sc == "Net_Zero" else sc
        series_gj = CA_END_USE_PRICES_GJ.get(_cer_sc_key, {}).get(prov, {}).get(price_key)
        if series_gj:
            p_gj = _interp_year_series(series_gj, year)
            if p_gj is not None:
                return p_gj * GJ_PER_MMBTU
        # No CER series for this (scenario, fuel) -- e.g. High_ZTC, which
        # CER doesn't report on its own -- fall through to AEO below.

    ratio = _aeo_fuel_ratio(aeo_key, scenario, year, base_year=base_year)
    if ratio is None:
        raise ValueError(f"No AEO price ratio for fuel {aeo_key!r}, scenario {sc!r}.")
    return base_mmbtu * ratio


# ── Build the full NG/Electricity price-trajectory table (long form) ──────
print("\nSection 1 — building NG / Electricity price trajectories "
      f"({_PM_YEARS[0]}-{_PM_YEARS[-1]}) for {len(_PM_MODELS)} models...")
_pm_price_rows = []
for _model in _PM_MODELS:
    for _sc_key, _sc_label in _PM_SCENARIOS:
        for _prov in _PM_PROVINCES:
            for _fuel_label, _fuel_key in (("Natural Gas", "Natural_Gas"), ("Electricity", "Electricity")):
                for _yr in _PM_YEARS:
                    _p_mmbtu = _pm_price_cad_mmbtu(_model, _prov, _fuel_key, _sc_key, _yr)
                    _pm_price_rows.append({
                        "model": _model, "scenario": _sc_key, "scenario_label": _sc_label,
                        "province": _prov, "province_display": _pm_prov_display(_prov),
                        "fuel": _fuel_label, "year": _yr,
                        "price_CAD_per_GJ": _p_mmbtu / GJ_PER_MMBTU,
                    })
pm_price_df = pd.DataFrame(_pm_price_rows)
print(f"  Built {len(pm_price_df):,} price points "
      f"({len(_PM_MODELS)} models x {len(_PM_SCENARIOS)} scenarios x "
      f"{len(_PM_PROVINCES)} provinces x 2 fuels x {len(_PM_YEARS)} years).")
# Confirms the design: CER is the genuine trajectory value; GCAM/AEO are
# CER's own CA_YEAR (2023) observed level scaled forward by each model's
# growth ratio -- so all three should coincide at CA_YEAR and only diverge
# afterward. Prints one example (Ontario, Natural Gas, Current Measures).
_pm_check = pm_price_df[(pm_price_df["province"] == "ONTARIO") & (pm_price_df["fuel"] == "Natural Gas")
                         & (pm_price_df["scenario"] == "Current") & (pm_price_df["year"] == CA_YEAR)]
print(f"  Check (Ontario, Natural Gas, Current Measures, {CA_YEAR} — all 3 models should match, "
      "since GCAM/AEO both scale off this same CER-observed level):")
print("    " + ", ".join(f"{r.model}={r.price_CAD_per_GJ:.2f}" for r in _pm_check.itertuples()))

# ── Fig16: NG / Electricity price trajectories, GCAM vs AEO vs CER ────────
fig, axes = plt.subplots(2, 2, figsize=(15, 11))
_pm_panel_specs = [
    (axes[0, 0], "Natural Gas", "Current", "a. Natural Gas Price (Current Measures)"),
    (axes[0, 1], "Natural Gas", "Global_Net_Zero", "b. Natural Gas Price (Global Net-Zero)"),
    (axes[1, 0], "Electricity", "Current", "c. Electricity Price (Current Measures)"),
    (axes[1, 1], "Electricity", "Global_Net_Zero", "d. Electricity Price (Global Net-Zero)"),
]
for _ax, _fuel_label, _sc_key, _title in _pm_panel_specs:
    _sub = pm_price_df[(pm_price_df["fuel"] == _fuel_label) & (pm_price_df["scenario"] == _sc_key)]
    for _prov in _PM_PROVINCES:
        for _model in _PM_MODELS:
            _s = _sub[(_sub["province"] == _prov) & (_sub["model"] == _model)].sort_values("year")
            if _s.empty:
                continue
            _ax.plot(_s["year"], _s["price_CAD_per_GJ"], color=_PM_PROV_COLORS[_prov],
                      linestyle=_PM_LINESTYLE[_model], linewidth=1.6)
    _ax.set_xlabel(_title, fontsize=12, fontweight="bold", labelpad=10)
    _ax.set_ylabel("CAD / GJ")
    _ax.grid(alpha=0.3)
    _ax.set_xlim(_PM_YEARS[0], _PM_YEARS[-1])

_pm_model_handles = [plt.Line2D([0], [0], color="black", lw=1.8, linestyle=_PM_LINESTYLE[m], label=m)
                      for m in _PM_MODELS]
_pm_prov_handles = [plt.Line2D([0], [0], color=_PM_PROV_COLORS[p], lw=2.4, label=_pm_prov_display(p))
                     for p in _PM_PROVINCES]
# No suptitle -- the 4 panel titles plus the model/province legends
# already say what this is. subplots_adjust pins the axes grid close
# under the legend row, same layout as Fig17.
fig.subplots_adjust(top=0.90, bottom=0.10)
fig.legend(handles=_pm_model_handles, loc="upper center", ncol=len(_PM_MODELS),
           bbox_to_anchor=(0.5, 0.965), frameon=True, fontsize=11)
fig.legend(handles=_pm_prov_handles, loc="lower center", ncol=6,
           bbox_to_anchor=(0.5, -0.02), frameon=True, fontsize=10)
plt.savefig(OUTPUT_DIR / "Fig16_Price_Model_Comparison.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: Fig16_Price_Model_Comparison.png")

# ── Section 2: Electricity : Natural Gas price ratio, by model ────────────
print("\nSection 2 — Electricity:Natural-Gas price ratio by model...")
_pm_ng   = pm_price_df[pm_price_df["fuel"] == "Natural Gas"].rename(columns={"price_CAD_per_GJ": "ng_CAD_per_GJ"})
_pm_elec = pm_price_df[pm_price_df["fuel"] == "Electricity"].rename(columns={"price_CAD_per_GJ": "elec_CAD_per_GJ"})
pm_ratio_df = _pm_ng.merge(
    _pm_elec, on=["model", "scenario", "scenario_label", "province", "province_display", "year"])
pm_ratio_df["elec_to_ng_ratio"] = pm_ratio_df["elec_CAD_per_GJ"] / pm_ratio_df["ng_CAD_per_GJ"]
pm_ratio_df = pm_ratio_df.drop(columns=["fuel_x", "fuel_y"], errors="ignore")

fig, axes = plt.subplots(1, len(_PM_SCENARIOS), figsize=(14, 6), sharey=True)
for _ax, (_sc_key, _sc_label) in zip(np.atleast_1d(axes), _PM_SCENARIOS):
    _sub = pm_ratio_df[pm_ratio_df["scenario"] == _sc_key]
    for _prov in _PM_PROVINCES:
        for _model in _PM_MODELS:
            _s = _sub[(_sub["province"] == _prov) & (_sub["model"] == _model)].sort_values("year")
            if _s.empty:
                continue
            _ax.plot(_s["year"], _s["elec_to_ng_ratio"], color=_PM_PROV_COLORS[_prov],
                      linestyle=_PM_LINESTYLE[_model], linewidth=1.6)
    _ax.set_xlabel(_bold_caption_xlabel("Year", f"{chr(97 + [_k for _k, _ in _PM_SCENARIOS].index(_sc_key))}. {_sc_label}"), fontsize=11)
    _ax.grid(alpha=0.3)
    _ax.set_xlim(_PM_YEARS[0], _PM_YEARS[-1])
    # sharey=True hides tick labels on every axis but the first by default;
    # both panels' y-axis is the same units/scale, but each panel's own
    # numbers are still useful to read directly rather than eyeballing
    # across from the left panel.
    _ax.tick_params(axis="y", labelleft=True)
axes_0 = np.atleast_1d(axes)[0]
axes_0.set_ylabel("Electricity price / Natural Gas price")
# No suptitle here -- the two panel titles (scenario names) plus the
# model/province legends already say what this is; subplots_adjust pins
# the axes grid close under the model-linestyle legend instead of leaving
# it floating in an oversized gap, same layout as Fig16.
fig.subplots_adjust(top=0.82, bottom=0.20)
fig.legend(handles=_pm_model_handles, loc="upper center", ncol=len(_PM_MODELS),
           bbox_to_anchor=(0.5, 0.965), frameon=True, fontsize=11)
fig.legend(handles=_pm_prov_handles, loc="lower center", ncol=6,
           bbox_to_anchor=(0.5, -0.035), frameon=True, fontsize=10)
plt.savefig(OUTPUT_DIR / "Fig17_ElecNG_Price_Ratio_by_Model.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: Fig17_ElecNG_Price_Ratio_by_Model.png")
print("  2050 elec:NG ratio by model/scenario (national mean across the 6 provinces):")
print(pm_ratio_df[pm_ratio_df["year"] == 2050]
      .groupby(["model", "scenario_label"])["elec_to_ng_ratio"].mean().round(2).to_string())

# ── Section 3: Stage 3 (2050) facility-level MAC by province, price model ──
# Boxplots (individual facility-level distribution), not bars -- same
# reasoning as Fig13->Fig14 elsewhere in this pipeline: a
# single number per (model, scenario, province) hides how much facilities
# within that group actually differ, and a facility-level box is the more
# informative -- and more honest -- way to show spread than a single
# aggregate value can be, the same reasoning Fig08/09 (07_electrification_and_mac.py)
# apply to their own error-bar whiskers. This file's
# own gold-diamond markers on Fig18/Fig20 make the point directly: each
# diamond is a single aggregate (sum(delta_cost)/sum(delta_em)) plotted
# against the full facility-level box it summarizes, and the two need not
# coincide. GCAM = mac_df (already computed in Stage 7/8, unmodified).
print("\nSection 3 — recomputing facility-level MAC under AEO-only and "
      "CER-only pricing (GCAM = mac_df, already computed in Stage 7/8)...")
_pm_mac_dfs = {"GCAM": mac_df}
_orig_get_ca_fuel_price = get_ca_fuel_price
for _pm_model in [m for m in _PM_MODELS if m != "GCAM"]:
    def _pm_patched_price_fn(province, fuel, scenario, year, _model=_pm_model):
        return _pm_price_cad_mmbtu(_model, province, fuel, scenario, year)
    globals()["get_ca_fuel_price"] = _pm_patched_price_fn
    try:
        _pm_mac_dfs[_pm_model] = compute_facility_mac(sizing_df, ef_cur, ef_nz, gdp_cur, gdp_nz)
    finally:
        globals()["get_ca_fuel_price"] = _orig_get_ca_fuel_price
    print(f"  {_pm_model}: {len(_pm_mac_dfs[_pm_model]):,} facility x stage x scenario rows recomputed.")

# National aggregate (sum(delta_cost)/sum(delta_em)) per model/scenario --
# used for the summary printout, Fig20's own-box markers, and the Excel
# export. Q1_CAD_per_tCO2e/Q3_CAD_per_tCO2e are the facility-level MAC
# distribution's own box edges at this SAME (model, scenario) national
# grain -- fenced with _iqr_filter_mac exactly as Fig18's per-province
# boxes are, just grouped by (model, scenario) instead of (model, scenario,
# province) since that's this sheet's own grain (see _iqr_filter_mac's
# "match the filter's grouping to the output's grouping" note above). They
# characterize the SPREAD behind MAC_CAD_per_tCO2e's single aggregate
# number, not a province-specific box from the figure -- pooling every
# province's facilities together, so they won't equal any one of Fig18's
# per-province box edges.
_pm_mac_summary_rows = []
for _model, _mdf in _pm_mac_dfs.items():
    for _sc_key, _sc_label in _PM_SCENARIOS:
        _s3 = _mdf[(_mdf["scenario"] == _sc_key) & (_mdf["stage"] == 3) & (_mdf["delta_em_t_CO2e"] != 0)]
        _mac_val = (_s3["delta_cost_CAD"].sum() / _s3["delta_em_t_CO2e"].sum()
                    if _s3["delta_em_t_CO2e"].sum() != 0 else np.nan)
        _s3_all = _mdf[(_mdf["scenario"] == _sc_key) & (_mdf["stage"] == 3)].assign(
            model=_model, scenario=_sc_key)
        _s3_fenced, _, _ = _iqr_filter_mac(_s3_all, group_cols=("model", "scenario"))
        _mac_vals_fenced = _s3_fenced["MAC_CAD_per_tCO2e"].dropna()
        _q1 = _mac_vals_fenced.quantile(0.25) if len(_mac_vals_fenced) else np.nan
        _q3 = _mac_vals_fenced.quantile(0.75) if len(_mac_vals_fenced) else np.nan
        _pm_mac_summary_rows.append({"model": _model, "scenario": _sc_key,
                                      "scenario_label": _sc_label, "MAC_CAD_per_tCO2e": _mac_val,
                                      "Q1_CAD_per_tCO2e": round(_q1, 4) if pd.notna(_q1) else np.nan,
                                      "Q3_CAD_per_tCO2e": round(_q3, 4) if pd.notna(_q3) else np.nan,
                                      "N_facilities": int(len(_mac_vals_fenced))})
pm_mac_summary_df = pd.DataFrame(_pm_mac_summary_rows)

_pm_box_w = 0.8 / len(_PM_MODELS)
_pm_model_offsets = {m: (i - (len(_PM_MODELS) - 1) / 2) * _pm_box_w for i, m in enumerate(_PM_MODELS)}

_pm_mac_boxplot_rows = []  # every province's box values, for the Excel export


def _record_boxplot_stats(vals, prov_abbr, model, scenario_key, scenario_label, diamond):
    """Q1/median/Q3 plus the whisker ends matplotlib's boxplot() itself draws
    (default whis=1.5, same rule _iqr_filter_mac already used upstream to
    fence *vals*) -- so these numbers are exactly what's on the page, not a
    re-derivation with a different convention."""
    vals = np.asarray(vals, dtype=float)
    vals = vals[~np.isnan(vals)]
    if len(vals) == 0:
        return
    q1, med, q3 = np.percentile(vals, [25, 50, 75])
    iqr = q3 - q1
    lo_fence, hi_fence = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    in_fence = vals[(vals >= lo_fence) & (vals <= hi_fence)]
    whisker_lo = in_fence.min() if len(in_fence) else q1
    whisker_hi = in_fence.max() if len(in_fence) else q3
    _pm_mac_boxplot_rows.append({
        "province": prov_abbr, "model": model, "scenario": scenario_key,
        "scenario_label": scenario_label,
        "whisker_low_CAD_per_tCO2e": round(whisker_lo, 4),
        "Q1_CAD_per_tCO2e": round(q1, 4),
        "median_CAD_per_tCO2e": round(med, 4),
        "Q3_CAD_per_tCO2e": round(q3, 4),
        "whisker_high_CAD_per_tCO2e": round(whisker_hi, 4),
        "Aggregate_MAC_CAD_per_tCO2e": round(diamond, 4) if pd.notna(diamond) else np.nan,
        "N_facilities": len(vals),
    })


fig, axes = plt.subplots(1, len(_PM_SCENARIOS) + 1, figsize=(19, 7))
_PM_NON_AB_ABBR = [p for p in PROVINCE_ORDER_MAC if p != "AB"]
# Alberta's facility-level MAC runs into the thousands CAD/tonne (both
# directions) while every other province sits within a few hundred
# CAD/tonne either way -- sharing one y-axis would compress those 5
# provinces into a sliver at the middle, so Alberta gets its own 3rd
# column with its own y-scale instead, same layout as Fig17's Alberta
# panel.
for _ax, (_sc_key, _sc_label) in zip(axes[:2], _PM_SCENARIOS):
    for _model in _PM_MODELS:
        _s3 = _pm_mac_dfs[_model]
        _s3 = _s3[(_s3["scenario"] == _sc_key) & (_s3["stage"] == 3)].copy()
        _s3["province_abbr"] = _s3["province"].str.upper().map(PROVINCE_TO_ABBR_BY_UPPER)
        _s3_filt, _, _ = _iqr_filter_mac(_s3, group_cols=("province_abbr",))
        _grp_data, _positions, _diamonds = [], [], []
        for _prov_abbr in _PM_NON_AB_ABBR:
            _g = _s3_filt[_s3_filt["province_abbr"] == _prov_abbr]
            if _g.empty:
                continue
            _vals = _g["MAC_CAD_per_tCO2e"].dropna().values
            _grp_data.append(_vals)
            _positions.append(_PM_NON_AB_ABBR.index(_prov_abbr) + _pm_model_offsets[_model])
            _g_valid = _g[_g["delta_em_t_CO2e"] != 0]
            _diamond = (_g_valid["delta_cost_CAD"].sum() / _g_valid["delta_em_t_CO2e"].sum()
                        if len(_g_valid) and _g_valid["delta_em_t_CO2e"].sum() != 0 else np.nan)
            _diamonds.append(_diamond)
            _record_boxplot_stats(_vals, _prov_abbr, _model, _sc_key, _sc_label, _diamond)
        if not _grp_data:
            continue
        _bp = _ax.boxplot(_grp_data, positions=_positions, widths=_pm_box_w * 0.9, patch_artist=True,
                           showfliers=False, showmeans=False,
                           medianprops={"color": "white", "linewidth": 1.3},
                           boxprops={"facecolor": _PM_MODEL_COLORS[_model], "alpha": 0.85},
                           whiskerprops={"color": "black"}, capprops={"color": "black"})
        for _pos, _d in zip(_positions, _diamonds):
            if not np.isnan(_d):
                _ax.plot(_pos, _d, marker="D", markerfacecolor="gold", markeredgecolor="black",
                          markersize=6, zorder=4)
    _ax.set_xticks(range(len(_PM_NON_AB_ABBR)))
    _ax.set_xticklabels(_PM_NON_AB_ABBR, fontsize=13)
    _ax.axhline(0, color="black", linewidth=0.8)
    _ax.set_xlabel(f"{chr(97 + [_k for _k, _ in _PM_SCENARIOS].index(_sc_key))}. {_sc_label}", fontsize=14, fontweight="bold", labelpad=10)
    _ax.grid(axis="y", alpha=0.3)
axes[0].set_ylabel("Facility-level MAC (CAD/t CO$_2$e), Stage 3 (2050)", fontsize=13)

_ax_ab = axes[2]
for _sc_i, (_sc_key, _sc_label) in enumerate(_PM_SCENARIOS):
    for _model in _PM_MODELS:
        _s3 = _pm_mac_dfs[_model]
        _s3 = _s3[(_s3["scenario"] == _sc_key) & (_s3["stage"] == 3)].copy()
        _s3["province_abbr"] = _s3["province"].str.upper().map(PROVINCE_TO_ABBR_BY_UPPER)
        _s3_filt, _, _ = _iqr_filter_mac(_s3, group_cols=("province_abbr",))
        _g = _s3_filt[_s3_filt["province_abbr"] == "AB"]
        if _g.empty:
            continue
        _pos = _sc_i + _pm_model_offsets[_model]
        _g_valid = _g[_g["delta_em_t_CO2e"] != 0]
        _diamond = (_g_valid["delta_cost_CAD"].sum() / _g_valid["delta_em_t_CO2e"].sum()
                    if len(_g_valid) and _g_valid["delta_em_t_CO2e"].sum() != 0 else np.nan)
        _record_boxplot_stats(_g["MAC_CAD_per_tCO2e"].dropna().values, "AB", _model, _sc_key, _sc_label, _diamond)
        _bp = _ax_ab.boxplot([_g["MAC_CAD_per_tCO2e"].dropna().values], positions=[_pos],
                              widths=_pm_box_w * 0.9, patch_artist=True, showfliers=False, showmeans=False,
                              medianprops={"color": "white", "linewidth": 1.3},
                              boxprops={"facecolor": _PM_MODEL_COLORS[_model], "alpha": 0.85},
                              whiskerprops={"color": "black"}, capprops={"color": "black"})
        _g_valid = _g[_g["delta_em_t_CO2e"] != 0]
        if len(_g_valid) and _g_valid["delta_em_t_CO2e"].sum() != 0:
            _d = _g_valid["delta_cost_CAD"].sum() / _g_valid["delta_em_t_CO2e"].sum()
            _ax_ab.plot(_pos, _d, marker="D", markerfacecolor="gold", markeredgecolor="black",
                        markersize=6, zorder=4)
_ax_ab.set_xticks(range(len(_PM_SCENARIOS)))
_ax_ab.set_xticklabels([lbl for _, lbl in _PM_SCENARIOS], fontsize=13)
_ax_ab.axhline(0, color="black", linewidth=0.8)
_ax_ab.set_xlabel("c. (Alberta)", fontsize=14, fontweight="bold", labelpad=10)
_ax_ab.tick_params(axis="y", labelleft=True)  # own y-scale (off-scale vs. the other provinces)
_ax_ab.grid(axis="y", alpha=0.3)

_pm_model_bar_handles = [mpatches.Patch(facecolor=_PM_MODEL_COLORS[m], edgecolor="black", label=m)
                         for m in _PM_MODELS]
_pm_model_box_handles = [mpatches.Patch(facecolor=_PM_MODEL_COLORS[m], edgecolor="black", alpha=0.85, label=m)
                          for m in _PM_MODELS]
_pm_diamond_handle = [plt.Line2D([0], [0], marker="D", color="none", markerfacecolor="gold",
                                   markeredgecolor="black", markersize=7, label="Aggregate MAC (Σcost/Σabatement)")]
# No caption line and no title -- fig.subplots_adjust pins the axes grid
# close under the legend, same layout as Fig16/Fig17.
fig.subplots_adjust(top=0.90, bottom=0.10, wspace=0.18)
fig.legend(handles=_pm_model_box_handles + _pm_diamond_handle, loc="upper center",
           ncol=len(_PM_MODELS) + 1, bbox_to_anchor=(0.5, 0.965), frameon=True, fontsize=12)
plt.savefig(OUTPUT_DIR / "Fig18_MAC_by_Price_Model.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: Fig18_MAC_by_Price_Model.png")

# ── Aggregate Stage 3 (2050) MAC by province and price model ──────────────────
# Aggregate MAC = sum(delta_cost)/sum(delta_em) over a province's IQR-fenced
# facilities (the same number Fig18 marks with its gold diamond), with the
# facility-level 25th/75th percentile MAC of those same fenced facilities.
# `net emissions increase` flags provinces where sum(delta_em) < 0, so the
# "MAC" is not a real abatement cost. These statistics feed the aggregate-MAC
# columns of the price_gap_by_province sheet.
_pm_bar_stats = {}  # (model, scenario, province_abbr) -> (aggregate, p25, p75, net_emissions_increase)
for _model in _PM_MODELS:
    for _sc_key, _sc_label in _PM_SCENARIOS:
        _s3 = _pm_mac_dfs[_model]
        _s3 = _s3[(_s3["scenario"] == _sc_key) & (_s3["stage"] == 3)].copy()
        _s3["province_abbr"] = _s3["province"].str.upper().map(PROVINCE_TO_ABBR_BY_UPPER)
        _s3_filt, _, _ = _iqr_filter_mac(_s3, group_cols=("province_abbr",))
        for _prov_abbr, _g in _s3_filt.groupby("province_abbr"):
            _vals = _g["MAC_CAD_per_tCO2e"].dropna()
            _g_valid = _g[_g["delta_em_t_CO2e"] != 0]
            _den = _g_valid["delta_em_t_CO2e"].sum()
            if _vals.empty or len(_g_valid) == 0 or _den == 0:
                continue
            _pm_bar_stats[(_model, _sc_key, _prov_abbr)] = (
                _g_valid["delta_cost_CAD"].sum() / _den,
                _vals.quantile(0.25), _vals.quantile(0.75), _den < 0)


print(pm_mac_summary_df.pivot(index="scenario_label", columns="model", values="MAC_CAD_per_tCO2e").round(1).to_string())

pm_mac_boxplot_by_province_df = pd.DataFrame(_pm_mac_boxplot_rows)

# ── Section 4: facility-level LCOH by province, price model, across
# 2030/2040/2050 ────────────────────────────────────────────────────────
print("\nSection 4 — recomputing facility-level LCOH (NG boiler vs. "
      "Electrode boiler) under each price model, for 2030/2040/2050...")
_PM_LCOH_YEARS = [2030, 2040, 2050]  # same three years as Fig02/Fig03's LCOH grid
_PM_LCOH_YEAR = 2050  # single year used by Fig19a and Fig19b below


def _pm_facility_lcoh(model, scenario, year, gdp):
    """Per-facility NG-boiler and electrode-boiler LCOH (CAD/GJ) at
    *scenario*/*year* under a single forced price *model* -- same
    per-facility loop 05_merge_reconciliation_shared_constants.py uses to
    write ghgrp's own NG_Boiler_LCOH_CAD_GJ_{scenario}_{year} columns,
    just parametrized by price model (calculate_ng_boiler_lcoh_cad's
    price_fn=, calculate_electrode_boiler_lcoh_cad's elec_price_override=)
    and returning every facility's own value instead of only a
    heat-weighted national average, so Fig19 can box the individual
    facility-level distribution the same way Fig18 does for MAC."""
    def _price_fn(province, fuel, sc, yr):
        return _pm_price_cad_mmbtu(model, province, fuel, sc, yr)
    scale = gdp_scale(gdp, BASE_YEAR, year)
    rows = []
    for _, _row in ghgrp.iterrows():
        _prov = str(_row.get("province", "")).upper().strip()
        if _prov not in FUEL_PRICE:
            continue
        _cap_kw = float(_row.get("Boiler_Capacity_kW", 0) or 0) * scale
        _heat_by_fuel = {f: v * scale for f, v in compute_boiler_heat_by_fuel_ca(_row).items()}
        _heat_pj = sum(_heat_by_fuel.values())
        if _cap_kw <= 0 or _heat_pj <= 0:
            continue
        _eb_price = _price_fn(_prov, "Electricity", scenario, year)
        _ng_lcoh = calculate_ng_boiler_lcoh_cad(_heat_by_fuel, _cap_kw, _prov,
                                                  scenario=scenario, year=year, price_fn=_price_fn)
        _eb_lcoh = calculate_electrode_boiler_lcoh_cad(_heat_pj, _cap_kw, _prov,
                                                         elec_price_override=_eb_price)
        rows.append({"province": _prov, "heat_pj": _heat_pj,
                      "ng_lcoh_CAD_per_GJ": _ng_lcoh / GJ_PER_MMBTU if not np.isnan(_ng_lcoh) else np.nan,
                      "eb_lcoh_CAD_per_GJ": _eb_lcoh / GJ_PER_MMBTU if not np.isnan(_eb_lcoh) else np.nan})
    return pd.DataFrame(rows)


_pm_lcoh_facility = {}
_pm_lcoh_rows = []
for _model in _PM_MODELS:
    for _sc_key, _sc_label in _PM_SCENARIOS:
        _gdp = gdp_cur if _sc_key == "Current" else gdp_nz
        for _year in _PM_LCOH_YEARS:
            _fdf = _pm_facility_lcoh(_model, _sc_key, _year, _gdp)
            _pm_lcoh_facility[(_model, _sc_key, _year)] = _fdf
            _ng_w = np.average(_fdf["ng_lcoh_CAD_per_GJ"].dropna(),
                                weights=_fdf.loc[_fdf["ng_lcoh_CAD_per_GJ"].notna(), "heat_pj"]) if _fdf["ng_lcoh_CAD_per_GJ"].notna().any() else np.nan
            _eb_w = np.average(_fdf["eb_lcoh_CAD_per_GJ"].dropna(),
                                weights=_fdf.loc[_fdf["eb_lcoh_CAD_per_GJ"].notna(), "heat_pj"]) if _fdf["eb_lcoh_CAD_per_GJ"].notna().any() else np.nan
            _pm_lcoh_rows.append({"model": _model, "scenario": _sc_key, "scenario_label": _sc_label,
                                   "year": _year,
                                   "NG_Boiler_LCOH_CAD_per_GJ": _ng_w, "Electrode_Boiler_LCOH_CAD_per_GJ": _eb_w})
            print(f"  {_model:<5} {_sc_label:<18} {_year}  NG boiler: {_ng_w:6.2f} CAD/GJ   "
                  f"Electrode boiler: {_eb_w:6.2f} CAD/GJ")
pm_lcoh_summary_df = pd.DataFrame(_pm_lcoh_rows)

# ── Fig19a: NG boiler LCOH, 2050 -- boxplots, one panel per scenario,
# boxes grouped by province and price model (a single Stage 3 (2050)
# snapshot rather than a 2030/2040/2050 grid). Facility-level spread is real and worth
# showing: NG boiler LCOH varies meaningfully by facility, since each
# facility's own fuel mix differs.
fig, axes = plt.subplots(1, len(_PM_SCENARIOS), figsize=(14, 6.5), sharey=False)
for _ax, (_sc_key, _sc_label) in zip(np.atleast_1d(axes), _PM_SCENARIOS):
    for _model in _PM_MODELS:
        _fdf = _pm_lcoh_facility[(_model, _sc_key, _PM_LCOH_YEAR)]
        _grp_data, _positions, _wmeans = [], [], []
        for _prov_abbr in PROVINCE_ORDER_MAC:
            _prov_full = ABBR_TO_PROV.get(_prov_abbr, _prov_abbr).upper()
            _vals = _fdf.loc[_fdf["province"] == _prov_full, "ng_lcoh_CAD_per_GJ"].dropna().values
            if len(_vals) == 0:
                continue
            _grp_data.append(_vals)
            _positions.append(PROVINCE_ORDER_MAC.index(_prov_abbr) + _pm_model_offsets[_model])
            _sub_ng = _fdf.loc[(_fdf["province"] == _prov_full) & _fdf["ng_lcoh_CAD_per_GJ"].notna()]
            _wsum = _sub_ng["heat_pj"].sum()
            _wmeans.append(np.average(_sub_ng["ng_lcoh_CAD_per_GJ"], weights=_sub_ng["heat_pj"])
                           if _wsum > 0 else _sub_ng["ng_lcoh_CAD_per_GJ"].mean())
        if not _grp_data:
            continue
        _ax.boxplot(_grp_data, positions=_positions, widths=_pm_box_w * 0.9, patch_artist=True,
                    showfliers=False, showmeans=False,
                    medianprops={"color": "white", "linewidth": 1.3},
                    boxprops={"facecolor": _PM_MODEL_COLORS[_model], "alpha": 0.85},
                    whiskerprops={"color": "black"}, capprops={"color": "black"})
        _ax.scatter(_positions, _wmeans, marker="D", s=34, color="gold", edgecolor="black",
                    linewidth=0.9, zorder=5)
    _ax.set_xticks(range(len(PROVINCE_ORDER_MAC)))
    _ax.set_xticklabels(PROVINCE_ORDER_MAC, fontsize=12)
    _ax.tick_params(axis="y", labelleft=True)
    _ax.set_xlabel(f"{chr(97 + [_k for _k, _ in _PM_SCENARIOS].index(_sc_key))}. {_sc_label}", fontsize=13, fontweight="bold", labelpad=10)
    _ax.grid(axis="y", alpha=0.3)
np.atleast_1d(axes)[0].set_ylabel("NG boiler LCOH (CAD/GJ)", fontsize=12)
fig.subplots_adjust(top=0.90, bottom=0.14, wspace=0.10)
_pm_wmean_handle = [plt.Line2D([0], [0], marker="D", color="none", markerfacecolor="gold",
                                markeredgecolor="black", markersize=7, label="Heat-weighted mean")]
fig.legend(handles=_pm_model_box_handles + _pm_wmean_handle, loc="upper center",
           ncol=len(_PM_MODELS) + 1, bbox_to_anchor=(0.5, 0.965), frameon=True, fontsize=11)
plt.savefig(OUTPUT_DIR / "Fig19a_LCOH_NG_Boiler_by_Price_Model.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: Fig19a_LCOH_NG_Boiler_by_Price_Model.png")

# ── Fig19b: Electrode boiler LCOH, 2050 -- a GROUPED BAR chart, not a
# boxplot (contrast Fig19a, NG boiler LCOH, which IS a boxplot). Facility-
# level electrode LCOH barely varies within a (province, model) group --
# it's driven almost entirely by that province's own electricity price
# plus fixed CAPEX/efficiency assumptions, not each facility's own fuel
# mix the way NG boiler LCOH does -- so a boxplot here would show only a
# near-invisible flat sliver per group, uselessly hard to compare model
# to model at a glance. A bar (height = each group's own heat-weighted
# mean, which equals the aggregate PV-cost/PV-heat ratio) makes the
# actual differences between models plainly visible.
# Error bars are the facility-level 25th-75th percentile spread of each
# group's own electrode LCOH values around that weighted-mean bar height
# -- same convention Fig08/09 use for facility-level MAC spread around
# their aggregate bars, rather than a CI on the mean (which would shrink
# with sample size instead of showing the real facility-level spread).
fig, axes = plt.subplots(1, len(_PM_SCENARIOS), figsize=(14, 6.5), sharey=True)
for _ax, (_sc_key, _sc_label) in zip(np.atleast_1d(axes), _PM_SCENARIOS):
    for _i, _model in enumerate(_PM_MODELS):
        _fdf = _pm_lcoh_facility[(_model, _sc_key, _PM_LCOH_YEAR)]
        _vals, _lo_errs, _hi_errs, _positions = [], [], [], []
        for _prov_abbr in PROVINCE_ORDER_MAC:
            _prov_full = ABBR_TO_PROV.get(_prov_abbr, _prov_abbr).upper()
            _sub = _fdf[_fdf["province"] == _prov_full]
            _lcoh_vals = _sub["eb_lcoh_CAD_per_GJ"].dropna()
            if _lcoh_vals.empty:
                continue
            _w_mean = np.average(_lcoh_vals, weights=_sub.loc[_lcoh_vals.index, "heat_pj"])
            _p25, _p75 = _lcoh_vals.quantile(0.25), _lcoh_vals.quantile(0.75)
            _vals.append(_w_mean)
            _lo_errs.append(max(_w_mean - _p25, 0.0))
            _hi_errs.append(max(_p75 - _w_mean, 0.0))
            _positions.append(PROVINCE_ORDER_MAC.index(_prov_abbr) + _pm_model_offsets[_model])
        if not _vals:
            continue
        _bars = _ax.bar(_positions, _vals, _pm_box_w * 0.9, color=_PM_MODEL_COLORS[_model],
                         edgecolor="black", linewidth=0.6)
        _ax.errorbar(_positions, _vals, yerr=[_lo_errs, _hi_errs],
                     fmt="none", color="black", capsize=3, linewidth=1.0, zorder=5)
        for _b, _v, _e in zip(_bars, _vals, _hi_errs):
            _label_y = _v + _e + 0.6
            _ax.text(_b.get_x() + _b.get_width() / 2, _label_y, f"{_v:.0f}",
                       ha="center", va="bottom", fontsize=8)
    _ax.set_xticks(range(len(PROVINCE_ORDER_MAC)))
    _ax.set_xticklabels(PROVINCE_ORDER_MAC, fontsize=12)
    _ax.set_xlabel(f"{chr(97 + [_k for _k, _ in _PM_SCENARIOS].index(_sc_key))}. {_sc_label}", fontsize=13, fontweight="bold", labelpad=10)
    _ax.grid(axis="y", alpha=0.3)
np.atleast_1d(axes)[0].set_ylabel("Eboiler LCOH (CAD/GJ)", fontsize=12)
fig.subplots_adjust(top=0.85, bottom=0.14, wspace=0.08)
fig.legend(handles=_pm_model_bar_handles, loc="upper center", ncol=len(_PM_MODELS),
           bbox_to_anchor=(0.5, 0.975), frameon=True, fontsize=11)
plt.savefig(OUTPUT_DIR / "Fig19b_LCOH_Electrode_Boiler_by_Price_Model.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: Fig19b_LCOH_Electrode_Boiler_by_Price_Model.png")

# ── Section 5 (new): MAC variation vs. elec:NG ratio ────────────────────
# Ties Sections 2-3 together directly: one box per (model, scenario),
# ordered along the x-axis by that combination's own 2050 national-mean
# elec:NG ratio (Section 2), showing the facility-level Stage 3 MAC
# distribution each one produces. Each box also marks its own aggregate
# MAC (gold diamond, sum(delta_cost)/sum(delta_em) -- the same ratio-of-
# sums statistic pm_mac_summary_df/Fig18 use, NOT the same statistic as
# the box's median line, so the two are not expected to coincide).
print("\nSection 5 — MAC distribution vs. elec:NG ratio, by model/scenario...")
_pm_ratio_2050 = (pm_ratio_df[pm_ratio_df["year"] == 2050]
                   .groupby(["model", "scenario", "scenario_label"])["elec_to_ng_ratio"].mean().reset_index())
_pm_combo_order = _pm_ratio_2050.sort_values("elec_to_ng_ratio").reset_index(drop=True)

fig, ax = plt.subplots(figsize=(10.5, 7.5))
_grp_data, _positions, _labels, _colors = [], [], [], []
_pm_fig5_facility_rows = []  # facility-level rows actually plotted in each box, for export
for _i, _r in _pm_combo_order.iterrows():
    _s3 = _pm_mac_dfs[_r["model"]]
    _s3 = _s3[(_s3["scenario"] == _r["scenario"]) & (_s3["stage"] == 3)]
    _s3_filt, _, _ = _iqr_filter_mac(_s3, group_cols=("scenario",))
    _vals = _s3_filt["MAC_CAD_per_tCO2e"].dropna().values
    if len(_vals) == 0:
        continue
    _grp_data.append(_vals)
    _positions.append(_i)
    _labels.append(f"{_r['model']}\n{_r['scenario_label']}\n(Spark Gap={_r['elec_to_ng_ratio']:.1f})")
    _colors.append(_PM_MODEL_COLORS[_r["model"]])
    _pm_fig5_facility_rows.append(_s3_filt.assign(scenario_label=_r["scenario_label"],
                                                     elec_to_ng_ratio_2050=_r["elec_to_ng_ratio"]))
pm_fig5_facility_df = (pd.concat(_pm_fig5_facility_rows, ignore_index=True)
                        if _pm_fig5_facility_rows else pd.DataFrame())
_bp = ax.boxplot(_grp_data, positions=_positions, widths=0.4, patch_artist=True, showfliers=False,
                  medianprops={"color": "white", "linewidth": 1.3},
                  whiskerprops={"color": "black"}, capprops={"color": "black"})
for _patch, _c in zip(_bp["boxes"], _colors):
    _patch.set_facecolor(_c); _patch.set_alpha(0.85)
for _pos, _r in zip(_positions, _pm_combo_order.itertuples()):
    # This box's OWN aggregate MAC (sum(delta_cost)/sum(delta_em), same
    # ratio-of-sums pm_mac_summary_df uses for Fig18's bars) -- NOT the
    # same statistic as the box's median (a median of the facility-level
    # distribution), so the two are not expected to coincide.
    _own_ref = pm_mac_summary_df.loc[(pm_mac_summary_df["model"] == _r.model) &
                                       (pm_mac_summary_df["scenario"] == _r.scenario), "MAC_CAD_per_tCO2e"]
    if not _own_ref.empty:
        ax.plot(_pos, _own_ref.iloc[0], marker="D", markerfacecolor="gold",
                markeredgecolor="black", markersize=7, zorder=6)
ax.set_xticks(_positions)
ax.set_xticklabels(_labels, fontsize=12)
ax.axhline(0, color="black", linewidth=0.8)
ax.set_ylabel("Facility-level MAC (CAD/t CO$_2$e), Stage 3 (2050)", fontsize=13)
ax.grid(axis="y", alpha=0.3)
_pm_gcam_line_handle = [
    plt.Line2D([0], [0], marker="D", color="none", markerfacecolor="gold",
               markeredgecolor="black", markersize=7, label="Aggregate marginal abatement cost"),
]
ax.legend(handles=_pm_gcam_line_handle, loc="upper left", frameon=True, fontsize=12)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "Fig20_MAC_vs_ElecNG_Price_Ratio.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: Fig20_MAC_vs_ElecNG_Price_Ratio.png")

# ── Section 6: electricity-minus-fossil-fuel price difference by province and
# price model (Fig21), alongside the provincial aggregate MAC ─────────────
# The spark-gap RATIO (Sections 1-2, Fig20) ranks the three price models
# well at the national level, but the cost of electrifying a unit of heat
# follows the absolute DIFFERENCE between the electricity price and the
# price of the fossil fuel it replaces: provinces with different price
# levels can share a ratio and still differ in cost. Fig21 shows that
# difference by province, price model and scenario (2050), against natural
# gas and against the facilities' actual baseline fuel mix; the price_gap_by_province
# sheet lists each province's aggregate MAC next to it.
# Fuel-mix price = sum over fuels of (province's baseline fuel PJ x that
# fuel's 2050 price under the model and scenario shown) / province's total
# baseline fuel PJ. Baseline fuel PJ = the Low + Medium + High tier columns
# of every facility in sizing_df, summed over all non-electricity fuels
# (TEMP_FUELS); the weights are fixed per province and identical across
# models and scenarios (sheet fossil_mix_weights in
# price_model_and_trajectory_results.xlsx).
print("\nSection 6 — electricity vs. fossil-fuel price difference by province and model (2050)...")
_PM_GAP_YEAR = 2050
_pm_mix_w = {}  # province (upper) -> {fuel: baseline fuel PJ}
for _prov_name, _g in sizing_df.groupby(sizing_df["province"].astype(str).str.upper().str.strip()):
    _pm_mix_w[_prov_name] = {
        _f: float(sum(pd.to_numeric(_g[f"{_f}_{_lv}"], errors="coerce").fillna(0.0).sum()
                      for _lv in ("Low", "Medium", "High") if f"{_f}_{_lv}" in _g.columns))
        for _f in TEMP_FUELS}

_pm_gap_rows = []
for _model in _PM_MODELS:
    for _sc_key, _sc_label in _PM_SCENARIOS:
        for _prov in _PM_PROVINCES:
            _abbr = PROVINCE_TO_ABBR_BY_UPPER[_prov]
            _elec = _pm_price_cad_mmbtu(_model, _prov, "Electricity", _sc_key, _PM_GAP_YEAR) / GJ_PER_MMBTU
            _ng = _pm_price_cad_mmbtu(_model, _prov, "Natural_Gas", _sc_key, _PM_GAP_YEAR) / GJ_PER_MMBTU
            _w = _pm_mix_w.get(_prov, {})
            _w_tot = sum(_w.values())
            _mix = (sum(_w[_f] * _pm_price_cad_mmbtu(_model, _prov, _f, _sc_key, _PM_GAP_YEAR) / GJ_PER_MMBTU
                        for _f in _w) / _w_tot) if _w_tot > 0 else np.nan
            _st = _pm_bar_stats.get((_model, _sc_key, _abbr))
            _pm_gap_rows.append({
                "model": _model, "scenario": _sc_key, "scenario_label": _sc_label,
                "province": _abbr, "year": _PM_GAP_YEAR,
                "electricity_CAD_per_GJ": _elec, "natural_gas_CAD_per_GJ": _ng,
                "fossil_fuel_mix_CAD_per_GJ": _mix,
                "gap_vs_NG_CAD_per_GJ": _elec - _ng,
                "gap_vs_fossil_mix_CAD_per_GJ": _elec - _mix,
                "elec_to_ng_ratio": _elec / _ng if _ng else np.nan,
                "aggregate_MAC_CAD_per_tCO2e": _st[0] if _st else np.nan,
                "MAC_p25_CAD_per_tCO2e": _st[1] if _st else np.nan,
                "MAC_p75_CAD_per_tCO2e": _st[2] if _st else np.nan,
                "net_emissions_increase": _st[3] if _st else np.nan,
            })
pm_gap_df = pd.DataFrame(_pm_gap_rows)
pm_mix_weights_df = pd.DataFrame(
    [{"province": PROVINCE_TO_ABBR_BY_UPPER.get(_p, _p), "fuel": _f, "baseline_fuel_PJ": _pj,
      "share_of_province_fuel": (_pj / sum(_w.values()) if sum(_w.values()) else np.nan)}
     for _p, _w in _pm_mix_w.items() for _f, _pj in _w.items()])
_pm_gap_lookup = {(r.model, r.scenario, r.province): r for r in pm_gap_df.itertuples()}

# ── Fig21: electricity minus fossil-fuel mix price by province, model and
# scenario (panel a = Current Measures, panel b = Global Net-Zero) ─────────
_PM_ABBR_ALL = list(PROVINCE_ORDER_MAC)
fig, axes = plt.subplots(1, len(_PM_SCENARIOS), figsize=(14, 7), sharey=True)
for _c_i, (_ax, (_sc_key, _sc_label)) in enumerate(zip(axes, _PM_SCENARIOS)):
    for _model in _PM_MODELS:
        _vals = [_pm_gap_lookup[(_model, _sc_key, _a)].gap_vs_fossil_mix_CAD_per_GJ for _a in _PM_ABBR_ALL]
        _ax.bar([_i + _pm_model_offsets[_model] for _i in range(len(_PM_ABBR_ALL))], _vals,
                _pm_box_w * 0.9, color=_PM_MODEL_COLORS[_model], edgecolor="black", linewidth=0.8)
    _ax.set_xticks(range(len(_PM_ABBR_ALL)))
    _ax.set_xticklabels(_PM_ABBR_ALL, fontsize=14)
    _ax.set_xlim(-0.5, len(_PM_ABBR_ALL) - 0.5)
    _ax.tick_params(axis="y", labelsize=14)
    _ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
    _ax.grid(axis="y", alpha=0.3)
    _ax.set_xlabel(f"{chr(97 + _c_i)}. {_sc_label}", fontsize=15, fontweight="bold", labelpad=10)
axes[0].set_ylabel(f"Electricity minus fossil-fuel mix price (CAD/GJ), {_PM_GAP_YEAR}", fontsize=15)
fig.subplots_adjust(top=0.92, bottom=0.11, wspace=0.06)
fig.legend(handles=_pm_model_bar_handles, loc="upper center", ncol=len(_PM_MODELS),
           bbox_to_anchor=(0.5, 0.995), frameon=True, fontsize=14)
plt.savefig(OUTPUT_DIR / "Fig21_ElecFossil_Price_Gap_by_Province.png", dpi=300, bbox_inches="tight")
plt.close()
print("  Saved: Fig21_ElecFossil_Price_Gap_by_Province.png")

# ── Min/max elec:NG ratio (the "spark gap" ratio) across the 6 provinces,
# for each model x scenario x stage year -- len(_PM_MODELS) x
# len(_PM_SCENARIOS) x len(_PM_REPORT_YEARS) combinations x 2 (min, max).
# Uses the same stage terminal years (2030/2040/2050) every other MAC/LCOH
# figure in this pipeline reports on, rather than every year in _PM_YEARS.
_PM_REPORT_YEARS = sorted(set(STAGE_YEARS_MAC.values()))
_pm_ratio_minmax_rows = []
for _model in _PM_MODELS:
    for _sc_key, _sc_label in _PM_SCENARIOS:
        for _yr in _PM_REPORT_YEARS:
            _sub = pm_ratio_df[(pm_ratio_df["model"] == _model)
                                & (pm_ratio_df["scenario"] == _sc_key)
                                & (pm_ratio_df["year"] == _yr)]
            if _sub.empty:
                continue
            _min_row = _sub.loc[_sub["elec_to_ng_ratio"].idxmin()]
            _max_row = _sub.loc[_sub["elec_to_ng_ratio"].idxmax()]
            _pm_ratio_minmax_rows.append({
                "model": _model, "scenario": _sc_label, "year": _yr,
                "min_elec_to_ng_ratio": _min_row["elec_to_ng_ratio"],
                "min_ratio_province": _min_row["province_display"],
                "max_elec_to_ng_ratio": _max_row["elec_to_ng_ratio"],
                "max_ratio_province": _max_row["province_display"],
            })
pm_ratio_minmax_df = pd.DataFrame(_pm_ratio_minmax_rows)

# ── Export every number behind the price-model figures (Fig16-Fig21), plus Fig10 ─────────────────
_pm_lcoh_facility_export = pd.concat(
    [df.assign(model=m, scenario=sc, year=yr) for (m, sc, yr), df in _pm_lcoh_facility.items()], ignore_index=True)
write_multisheet_workbook(OUTPUT_DIR / "price_model_and_trajectory_results.xlsx", [
    ("price_trajectories", pm_price_df,
     "Fig16: fuel and electricity price trajectories by province, price model (GCAM / AEO / CER) and scenario"),
    ("elec_to_ng_ratio", pm_ratio_df,
     "Fig17: electricity-to-natural-gas price ratio by province, model, scenario and year"),
    ("elec_to_ng_ratio_min_max", pm_ratio_minmax_df,
     "Min and max provincial elec:NG ratio per model, scenario and stage year"),
    ("MAC_national_by_model", pm_mac_summary_df,
     "Fig18: national aggregate Stage 3 MAC per price model and scenario"),
    ("MAC_boxplot_by_province", pm_mac_boxplot_by_province_df,
     "Fig18: boxplot statistics of facility-level Stage 3 MAC by province, model and scenario"),
    ("LCOH_national_by_model", pm_lcoh_summary_df,
     "Fig19: national heat-weighted LCOH per price model, scenario and technology"),
    ("LCOH_facility_level", _pm_lcoh_facility_export,
     "Fig19: facility-level LCOH per price model, scenario and year"),
    ("MAC_vs_ElecNG_facility_level", pm_fig5_facility_df,
     "Fig20: facility-level Stage 3 MAC against each model/scenario's elec:NG ratio"),
    ("price_gap_by_province", pm_gap_df,
     "Fig21: 2050 electricity minus natural-gas and minus fossil-fuel-mix price by province, with the province's aggregate MAC"),
    ("fossil_mix_weights", pm_mix_weights_df,
     "Baseline fossil-fuel mix (PJ by fuel) per province used to build the fossil-fuel-mix price"),
    ("Fig10_Price_EF_Trajectories", figt_export_df,
     "Fig10: fuel/electricity price and grid emission-factor trajectories, Current Measures vs Global Net-Zero"),
])
print("\n  Saved: price_model_and_trajectory_results.xlsx")

print("\n" + "=" * 70)
print("STAGE 8d — PRICE MODEL COMPARISON OUTPUTS")
print("  Fig16_Price_Model_Comparison.png")
print("  Fig17_ElecNG_Price_Ratio_by_Model.png")
print("  Fig18_MAC_by_Price_Model.png")
print("  Fig19a_LCOH_NG_Boiler_by_Price_Model.png")
print("  Fig19b_LCOH_Electrode_Boiler_by_Price_Model.png")
print("  Fig20_MAC_vs_ElecNG_Price_Ratio.png")
print("  Fig21_ElecFossil_Price_Gap_by_Province.png")
print("  price_model_and_trajectory_results.xlsx")
print("=" * 70)
print("✓ Price model comparison analysis complete.")
