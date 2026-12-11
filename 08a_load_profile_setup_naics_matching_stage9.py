"""
08a_load_profile_setup_naics_matching_stage9.py

STAGE 9 (part 1/2) — Load-profile integration setup and NAICS-to-load-shape
matching: maps each facility to representative boiler/process-heat load shapes
from the NREL load-shape dataset.

CORE LOGIC: the NAICS matching/fallback logic, which assigns a default load
shape to facilities with no exact NAICS match; the unmatched cases are listed
in the Unmatched_NAICS sheet of load_profile_results.xlsx.

This file is one of the 14 stage files (01-10, with 03 and 08 split into a/b
parts, plus the 11_ and 12_ analysis stages). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('07_electrification_and_mac_stage7_8.py') via exec(), directly
# into THIS module's globals() dict (not runpy.run_path, which would build a
# separate globals dict per stage — that breaks any function defined in an
# earlier stage that reads a name only assigned in a later one, e.g.
# resolve_bp_shares_for_tier() [Stage 2] reading can_bp_lookup [Stage 3], a
# forward reference, valid because Python resolves function globals at
# call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   ANALYSIS_SECTORS, BOILER_EFFICIENCY, Counter, MED_HIGH_ELEC_EFF, ELECTRODE_EFF, OUTPUT_DIR, PROCESS_HEAT_EFFICIENCY, STAGE_TERMINAL_YEAR, STEAM_DIST_EFF, TEMP_FUELS, ax, ca_naics, ca_naics_col, calendar, ff_all, ghgrp, gzip, np, pd, resolve_bp_shares, resolve_bp_shares_for_tier, sizing_df, x, y
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '07_electrification_and_mac_stage7_8.py'

_REQUIRED_NAMES = [
    'ANALYSIS_SECTORS',
    'BOILER_EFFICIENCY',
    'Counter',
    'MED_HIGH_ELEC_EFF',
    'ELECTRODE_EFF',
    'OUTPUT_DIR',
    'PROCESS_HEAT_EFFICIENCY',
    'STAGE_TERMINAL_YEAR',
    'STEAM_DIST_EFF',
    'TEMP_FUELS',
    'ax',
    'ca_naics',
    'ca_naics_col',
    'calendar',
    'ff_all',
    'ghgrp',
    'gzip',
    'np',
    'pd',
    'resolve_bp_shares',
    'resolve_bp_shares_for_tier',
    'sizing_df',
    'x',
    'y',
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
        f"Auto-chain for 08a_load_profile_setup_naics_matching_stage9.py did not produce required name(s): {_missing}. "
        f"Check 07_electrification_and_mac_stage7_8.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

# STAGE 9 – LOAD PROFILE INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STAGE 9 – Load Profile Integration (NREL Heat Load Shapes)")
print("=" * 70)
print("\nLoading NREL load shape files...")
with gzip.open("all_load_shapes_boiler.gzip", "rt", encoding="utf-8") as f:
    boiler_profiles = pd.read_csv(f)
with gzip.open("all_load_shapes_process_heat.gzip", "rt", encoding="utf-8") as f:
    process_profiles = pd.read_csv(f)

boiler_profiles  = boiler_profiles[
    boiler_profiles["Emp_Size"].astype(str).str.lower() == "ghgrp"].copy()
process_profiles = process_profiles[
    process_profiles["Emp_Size"].astype(str).str.lower() == "ghgrp"].copy()

for df in [boiler_profiles, process_profiles]:
    df.columns = [str(c).strip() for c in df.columns]
    df["naics"] = df["naics"].astype(str).str.replace(".0", "", regex=False)

def build_profile_lookup(df):
    lookup = {}
    for naics, grp in df.groupby("naics"):
        profile = grp.copy()
        weights = []
        for _, r in profile.iterrows():
            month         = int(r["month"])
            dow           = int(r["dayofweek"])
            days_in_month = calendar.monthrange(2023, month)[1]
            weekday_count = sum(
                1 for d in range(1, days_in_month + 1)
                if calendar.weekday(2023, month, d) == dow)
            weights.append(weekday_count)
        profile["calendar_weight"] = weights
        profile["annual_load"]     = profile["Weekly_op_hours"] * profile["calendar_weight"]
        total = profile["annual_load"].sum()
        if total <= 0:
            continue
        profile["fraction"] = profile["annual_load"] / total
        lookup[naics] = profile[["month", "dayofweek", "hour",
                                  "fraction", "calendar_weight"]]
    return lookup

boiler_lookup  = build_profile_lookup(boiler_profiles)
process_lookup = build_profile_lookup(process_profiles)

def resolve_load_profile(naics_original_str, naics_crosswalk_str, lookup):
    for naics_candidate in [naics_original_str, naics_crosswalk_str]:
        if not naics_candidate:
            continue
        n = str(naics_candidate).split(".")[0]
        if n in lookup:
            return lookup[n], n
        for length in (5, 4, 3):
            key = n[:length]
            if key in lookup:
                return lookup[key], key
    return None, None

# Collects facilities where no process load profile was found and the boiler
# profile was substituted. Populated by blend_facility_profile.
_process_profile_fallback_log = []
def blend_facility_profile(naics_original_str, naics_crosswalk_str, total_heat_pj,
                            ca_naics="", is_us_matched=False,
                            tier_heat_pj=None):
    """Blend boiler and process load profiles weighted by the boiler/process split.

    For UNMATCHED (CA-only) facilities the boiler/process split is resolved via
    the NRCan-first cascade (resolve_bp_shares_for_tier), using a heat-weighted
    average across Low/Med/High temperature tiers and all TEMP_FUELS.
    For MATCHED facilities the NREL-only split (resolve_bp_shares) is used,
    consistent with how those facilities are handled in Stages 3b, 6, and 8.

    Parameters
    ----------
    naics_original_str : str   CA facility NAICS (original, pre-crosswalk)
    naics_crosswalk_str: str   US-crosswalked NAICS (for profile lookup)
    total_heat_pj      : float Total useful heat (PJ) across all tiers
    ca_naics           : str   CA NAICS for NRCan bp lookup (unmatched only)
    is_us_matched      : bool  True → use NREL-only bp; False → NRCan-first bp
    tier_heat_pj       : dict  Optional {"Low": pj, "Medium": pj, "High": pj}
                               Per-tier useful heat for heat-weighted bp averaging.
                               When provided (Stage 9), the aggregate boiler/process
                               share is weighted by each tier's actual heat rather
                               than using an unweighted mean across tiers.
    """
    # Resolve boiler/process split consistent with Stage 3b, 6, and 8 MAC.
    # Use heat-weighted averaging when per-tier PJ is available; fall back to
    # unweighted mean otherwise.
    _tier_weights = tier_heat_pj or {}
    _total_weight = sum(_tier_weights.get(t, 0.0) for t in ("Low", "Medium", "High"))
    _use_weights  = _total_weight > 0

    if is_us_matched:
        _bp_by_tier = {tier: resolve_bp_shares(naics_crosswalk_str, tier)
                       for tier in ("Low", "Medium", "High")}
        if _use_weights:
            boiler_share  = sum(_tier_weights.get(t, 0.0) * _bp_by_tier[t]["Boiler_Share"]
                                for t in ("Low", "Medium", "High")) / _total_weight
            process_share = sum(_tier_weights.get(t, 0.0) * _bp_by_tier[t]["Process_Share"]
                                for t in ("Low", "Medium", "High")) / _total_weight
        else:
            boiler_share  = float(np.mean([s["Boiler_Share"]  for s in _bp_by_tier.values()]))
            process_share = float(np.mean([s["Process_Share"] for s in _bp_by_tier.values()]))
        bp_source = "NREL"
    else:
        # Unmatched: resolve per (fuel, tier) then aggregate with heat weights.
        # When per-tier PJ is available, weight by tier; otherwise use equal weights.
        _bp_by_fuel_tier = {
            (fuel, tier): resolve_bp_shares_for_tier(ca_naics, naics_crosswalk_str, fuel, tier)
            for fuel in TEMP_FUELS
            for tier in ("Low", "Medium", "High")
        }
        if _use_weights:
            # Weight each (fuel, tier) equally within a tier, then weight tiers by PJ.
            n_fuels = len(TEMP_FUELS)
            boiler_sum = process_sum = 0.0
            for tier in ("Low", "Medium", "High"):
                w = _tier_weights.get(tier, 0.0)
                if w <= 0: continue
                tier_b = sum(_bp_by_fuel_tier[(f, tier)]["Boiler_Share"]  for f in TEMP_FUELS) / n_fuels
                tier_p = sum(_bp_by_fuel_tier[(f, tier)]["Process_Share"] for f in TEMP_FUELS) / n_fuels
                boiler_sum  += w * tier_b
                process_sum += w * tier_p
            boiler_share  = boiler_sum  / _total_weight
            process_share = process_sum / _total_weight
        else:
            _all = list(_bp_by_fuel_tier.values())
            boiler_share  = float(np.mean([s["Boiler_Share"]  for s in _all]))
            process_share = float(np.mean([s["Process_Share"] for s in _all]))
        bp_source = next(iter(_bp_by_fuel_tier.values()))["bp_source"]  # representative
    boiler_profile,  boiler_match  = resolve_load_profile(
        naics_original_str, naics_crosswalk_str, boiler_lookup)
    process_profile, process_match = resolve_load_profile(
        naics_original_str, naics_crosswalk_str, process_lookup)
    if boiler_profile is None:
        return None, {}
    if process_profile is None:
        process_profile = boiler_profile.copy()
        process_match   = boiler_match
        _process_profile_fallback_log.append({
            "naics_original":   naics_original_str,
            "naics_crosswalk":  naics_crosswalk_str,
            "boiler_match":     boiler_match,
        })
    merged = boiler_profile[["month", "dayofweek", "hour",
                              "fraction", "calendar_weight"]].merge(
        process_profile[["month", "dayofweek", "hour", "fraction"]],
        on=["month", "dayofweek", "hour"], suffixes=("_boiler", "_process"))
    merged["fraction"] = (boiler_share  * merged["fraction_boiler"]
                          + process_share * merged["fraction_process"])
    total = merged["fraction"].sum()
    if total > 0:
        merged["fraction"] /= total
    merged["heat_PJ"] = total_heat_pj * merged["fraction"]
    return merged, {"Boiler_Matched_NAICS":  boiler_match,
                    "Process_Matched_NAICS": process_match,
                    "Boiler_Share":          boiler_share,
                    "Process_Share":         process_share,
                    "BP_Source":             bp_source}
PJ_TO_MWH = 1e12 / 3.6e6
def _facility_total_heat_pj(row):
    """Return total useful heat (PJ) = Low + Medium + High process heat."""
    low  = pd.to_numeric(row.get("Low_Process_Heat_PJ",    0), errors="coerce")
    med  = pd.to_numeric(row.get("Medium_Process_Heat_PJ", 0), errors="coerce")
    high = pd.to_numeric(row.get("High_Process_Heat_PJ",   0), errors="coerce")
    return (0.0 if pd.isna(low)  else float(low)) \
         + (0.0 if pd.isna(med)  else float(med)) \
         + (0.0 if pd.isna(high) else float(high))
print("\nStage 9 heat check")
print("  Low heat (PJ):       ", sizing_df["Low_Process_Heat_PJ"].sum())
print("  Medium heat (PJ):    ", sizing_df["Medium_Process_Heat_PJ"].sum())
print("  High heat (PJ):      ", sizing_df["High_Process_Heat_PJ"].sum())
print("  Total useful heat (PJ):", sizing_df.apply(_facility_total_heat_pj, axis=1).sum())
# naics_str_lookup: maps naics_original -> crosswalked naics_str
naics_str_lookup = ghgrp.set_index("naics_original")["naics_str"].to_dict()
records_calendar = []
records_monthly  = []
records_summary  = []
unmatched_counts = Counter()
no_profile_naics = set()
print(f"\nProcessing {len(sizing_df)} facilities for load profiles ...")
for _, row in sizing_df.iterrows():
    fac_id   = str(row.get("facility_id", ""))
    province = str(row.get("province", ""))
    sector   = str(row.get("Sector", "")).strip()
    if sector not in ANALYSIS_SECTORS:
        continue
    naics_original  = str(row.get("naics_original", "")).split(".")[0].strip()
    naics_crosswalk = str(naics_str_lookup.get(naics_original,
                                               naics_original)).split(".")[0].strip()
    ca_naics_s9     = str(row.get(ca_naics_col, "")).split(".")[0].strip()
    is_matched_s9   = bool(row.get("is_us_matched", False))
    total_heat_pj = _facility_total_heat_pj(row)
    if total_heat_pj == 0:
        continue
    # Pass per-tier PJ so blend_facility_profile can heat-weight the
    # aggregate boiler/process share rather than applying an unweighted mean.
    _tier_pj_s9 = {
        "Low":    float(pd.to_numeric(row.get("Low_Process_Heat_PJ",    0), errors="coerce") or 0.0),
        "Medium": float(pd.to_numeric(row.get("Medium_Process_Heat_PJ", 0), errors="coerce") or 0.0),
        "High":   float(pd.to_numeric(row.get("High_Process_Heat_PJ",   0), errors="coerce") or 0.0),
    }
    profile, match_info = blend_facility_profile(naics_original, naics_crosswalk,
                                                 total_heat_pj,
                                                 ca_naics=ca_naics_s9,
                                                 is_us_matched=is_matched_s9,
                                                 tier_heat_pj=_tier_pj_s9)
    if profile is None:
        no_profile_naics.add(naics_original)
        unmatched_counts[naics_original] += 1
        continue
    total_heat_mwh = total_heat_pj * PJ_TO_MWH
    profile        = profile.copy()
    profile["heat_MWh"]    = profile["fraction"] * total_heat_mwh
    profile["occurrences"] = profile["calendar_weight"]
    profile["heat_MW"]     = profile["heat_MWh"] / profile["occurrences"]
    profile["heat_PJ"]     = profile["fraction"] * total_heat_pj
    for _, prow in profile.iterrows():
        records_calendar.append({
            "facility_id":           fac_id,
            "province":              province,
            "sector":                sector.lower(),
            "naics":                 naics_original,
            "profile_naics_boiler":  match_info.get("Boiler_Matched_NAICS"),
            "profile_naics_process": match_info.get("Process_Matched_NAICS"),
            "month":                 int(prow["month"]),
            "dayofweek":             int(prow["dayofweek"]),
            "hour":                  int(prow["hour"]),
            "fraction":              float(prow["fraction"]),
            "heat_MW":               float(prow["heat_MW"]),
            "heat_PJ":               float(prow["heat_PJ"]),
        })
    monthly = profile.groupby("month")[["heat_MWh", "heat_PJ"]].sum().reset_index()
    monthly["fraction_of_annual"] = monthly["heat_PJ"] / total_heat_pj
    for _, mrow in monthly.iterrows():
        records_monthly.append({
            "facility_id":        fac_id,
            "province":           province,
            "sector":             sector.lower(),
            "naics":              naics_original,
            "month":              int(mrow["month"]),
            "heat_MWh":           float(mrow["heat_MWh"]),
            "heat_PJ":            float(mrow["heat_PJ"]),
            "fraction_of_annual": float(mrow["fraction_of_annual"]),
        })
    # Use bp from match_info (already resolved via NRCan-first cascade for
    # unmatched facilities) rather than calling resolve_bp_shares again.
    # Default mirrors TIER_BP_DEFAULT["Low"]; in practice this key is always
    # set by blend_facility_profile so the default is never reached.
    _boiler_share_s9  = match_info.get("Boiler_Share",  1.0)
    _process_share_s9 = match_info.get("Process_Share", 0.0)
    boiler_heat_pj    = total_heat_pj * _boiler_share_s9
    process_heat_pj   = total_heat_pj * _process_share_s9
    peak_mw           = float(profile["heat_MW"].max())
    mean_mw           = float(profile["heat_MW"].mean())
    load_factor       = (mean_mw / peak_mw if peak_mw > 0 else np.nan)
    winter_pj         = float(profile[profile["month"].isin([12, 1, 2])]["heat_PJ"].sum())
    summer_pj         = float(profile[profile["month"].isin([6, 7, 8])]["heat_PJ"].sum())
    records_summary.append({
        "facility_id":           fac_id,
        "province":              province,
        "sector":                sector.lower(),
        "naics":                 naics_original,
        "total_annual_heat_PJ":  total_heat_pj,
        "total_annual_heat_MWh": total_heat_mwh,
        "peak_demand_MW":        peak_mw,
        "mean_demand_MW":        mean_mw,
        "load_factor":           load_factor,
        "winter_heat_PJ":        winter_pj,
        "summer_heat_PJ":        summer_pj,
        "winter_share":          winter_pj / total_heat_pj if total_heat_pj > 0 else np.nan,
        "summer_share":          summer_pj / total_heat_pj if total_heat_pj > 0 else np.nan,
        "boiler_share":          _boiler_share_s9,
        "process_share":         _process_share_s9,
        "bp_source":             match_info.get("BP_Source", "unknown"),
        "boiler_heat_pj":        boiler_heat_pj,
        "process_heat_pj":       process_heat_pj,
        "profile_naics_boiler":  match_info.get("Boiler_Matched_NAICS"),
        "profile_naics_process": match_info.get("Process_Matched_NAICS"),
    })
print(f"  Facilities with profiles:    {len(records_summary)}")
print(f"  Facilities without profiles: {len(no_profile_naics)} unique NAICS unmatched")
if _process_profile_fallback_log:
    _fb_naics = sorted(set(r["naics_original"] for r in _process_profile_fallback_log))
    print(f"  [INFO] {len(_process_profile_fallback_log)} facilities used boiler load profile "
          f"as fallback for process heat (no process profile found). "
          f"Unique NAICS: {_fb_naics[:10]}{'...' if len(_fb_naics) > 10 else ''}")
    print("  These are predominantly high-temp process heating facilities "
          "(Iron & Steel, Cement, high-temp Chemicals) where the boiler shape "
          "may underestimate seasonal peaking. Review NAICS list above.")
if no_profile_naics:
    print(f"  Unmatched NAICS: {sorted(no_profile_naics)[:20]}")
df_calendar = pd.DataFrame(records_calendar)
df_monthly  = pd.DataFrame(records_monthly)
df_summary  = pd.DataFrame(records_summary)
if not df_calendar.empty:
    df_national_hourly  = (df_calendar.groupby(["month", "dayofweek", "hour"])
                           [["heat_MW", "heat_PJ"]].sum().reset_index())
    df_national_monthly = (df_monthly.groupby("month")[["heat_MWh", "heat_PJ"]]
                           .sum().reset_index())
    df_national_monthly["fraction_of_annual"] = (
        df_national_monthly["heat_PJ"] / df_national_monthly["heat_PJ"].sum())
else:
    df_national_hourly  = pd.DataFrame()
    df_national_monthly = pd.DataFrame()
df_prov_monthly = (df_monthly.groupby(["province", "month"])[["heat_MWh", "heat_PJ"]]
                   .sum().reset_index() if not df_monthly.empty else pd.DataFrame())
df_prov_hourly  = (df_calendar.groupby(["province", "month", "dayofweek", "hour"])
                   [["heat_MW", "heat_PJ"]].sum().reset_index()
                   if not df_calendar.empty else pd.DataFrame())
df_sector_monthly = (df_monthly.groupby(["sector", "month"])[["heat_MWh", "heat_PJ"]]
                     .sum().reset_index() if not df_monthly.empty else pd.DataFrame())
_lp_sheets = [
    ("Facility_Monthly", df_monthly,
     "Monthly heat load (MWh, PJ) per facility from the NREL load shapes"),
    ("National_Monthly", df_national_monthly,
     "Monthly heat load, national total"),
    ("Province_Monthly", df_prov_monthly,
     "Monthly heat load by province"),
    ("Sector_Monthly", df_sector_monthly,
     "Monthly heat load by subsector"),
    ("Facility_Summary", df_summary,
     "Per-facility annual heat, peak and load factor"),
]
if not df_prov_hourly.empty:
    prov_peak = (df_prov_hourly.groupby("province")
                 .agg(peak_MW=("heat_MW", "max"),
                      mean_MW=("heat_MW", "mean"),
                      total_PJ=("heat_PJ", "sum")).reset_index())
    prov_peak["load_factor"] = np.where(prov_peak["peak_MW"] > 0,
                                         prov_peak["mean_MW"] / prov_peak["peak_MW"],
                                         np.nan)
    _lp_sheets.append(("Province_Peak_Summary", prov_peak,
                       "Peak, mean and load factor of the province heat load (MW)"))
if not df_national_hourly.empty:
    nat_peak_mw = df_national_hourly["heat_MW"].max()
    nat_mean_mw = df_national_hourly["heat_MW"].mean()
    _lp_sheets.append(("National_Peak_Summary", pd.DataFrame([{
        "peak_MW":         nat_peak_mw,
        "mean_MW":         nat_mean_mw,
        "load_factor":     (nat_mean_mw / nat_peak_mw if nat_peak_mw > 0 else np.nan),
        "total_annual_PJ": df_calendar["heat_PJ"].sum(),
    }]), "Peak, mean and load factor of the national heat load (MW)"))
_lp_sheets.append(("Unmatched_NAICS",
                   pd.DataFrame(sorted(unmatched_counts.items(), key=lambda x: x[1], reverse=True),
                                columns=["NAICS", "Facility_Count"]),
                   "NAICS codes with no matching NREL load shape and the number of facilities affected"))
if not any(not d.empty for n, d, _ in _lp_sheets if n != "Unmatched_NAICS"):
    _lp_sheets.insert(0, ("Empty", pd.DataFrame({"Message": ["No load profiles generated"]}),
                          "Placeholder: no load profiles were generated"))
write_multisheet_workbook(OUTPUT_DIR / "load_profile_results.xlsx", _lp_sheets)
print("  Saved: load_profile_results.xlsx")
if not df_summary.empty:
    print(df_summary["load_factor"].describe())
print("\nLoad profile summary:")
if not df_summary.empty:
    print(f"  Total annual heat covered: {df_summary['total_annual_heat_PJ'].sum():.3f} PJ")
    if not df_national_hourly.empty:
        nat_pk = df_national_hourly["heat_MW"].max()
        nat_mn = df_national_hourly["heat_MW"].mean()
        print(f"  National peak demand:      {nat_pk:.1f} MW")
        print(f"  National mean demand:      {nat_mn:.1f} MW")
        lf = nat_mn / nat_pk if nat_pk > 0 else np.nan
        if not np.isnan(lf):
            print(f"  National load factor:      {lf:.3f}")
analysis_heat = sizing_df.apply(_facility_total_heat_pj, axis=1).sum()
profile_heat  = df_summary["total_annual_heat_PJ"].sum() if not df_summary.empty else 0.0
coverage      = (100 * profile_heat / analysis_heat if analysis_heat > 0 else np.nan)
print(f"  Heat coverage:             {coverage:.1f}%")
print(f"  Profile heat = {profile_heat:.3f} PJ | Analysis heat = {analysis_heat:.3f} PJ")

print("✓ Stage 9 complete.")

# ── Peak-demand methodology notes (Stage 9 part 2, continued in
#    08b_load_profile_peak_demand_output_stage9.py) ─────────────────────────
# Requires these objects, produced above / by earlier auto-chained stages:
#   sizing_df        : facility-level DataFrame with heat PJ columns
#   df_calendar      : hourly load profile records (from Stage 9a above)
#                      columns: facility_id, province, sector, month,
#                               dayofweek, hour, fraction, heat_MW, heat_PJ
#   df_monthly       : monthly load profile records (from Stage 9a above)
#   df_summary       : per-facility load profile summary (from Stage 9a above)
#   TEMP_FUELS       : list of fuel names
#   BOILER_EFFICIENCY: dict fuel -> efficiency
#   ELECTRODE_EFF    : float (low-heat electrode boiler efficiency)
#   MED_HIGH_ELEC_EFF : float (medium/high-temp direct electrification efficiency)
#   PJ_TO_MWH        : float conversion constant (= 1e12 / 3.6e6)
#   PROVINCE_TO_ABBR_SAFE : dict {"Alberta": "AB", ...}
#
# How peak demand increase is computed
# -------------------------------------
# For each facility that has a load profile in df_calendar:
#
#   1. Compute annual electricity needed to replace its fossil heat (PJ)
#      per stage — same GDP-scaled, scenario-specific figure already
#      computed for FigL in Stage 6 (ff_all), read via elec_df below.
#   2. The facility's CURRENT heat_MW profile in df_calendar already
#      represents its total useful heat demand at each representative hour.
#      The scale factor for electrification is simply:
#          scale = Elec_Increase_PJ / total_heat_PJ_in_profile
#      Because electricity demand follows the same operating schedule as
#      the heat being replaced, the scaled profile gives the NEW electric
#      load shape for that facility. (Implemented in build_peak_profile(),
#      08b_load_profile_peak_demand_output_stage9.py.)
#   3. Sum scaled profiles across all facilities at each
#      (month, dayofweek, hour) slot -> stacked electric load shape.
#   4. The MAXIMUM of that stacked shape is the coincident peak demand
#      increase (GW). No assumptions about peak fractions needed.
#
# Facilities without a load profile in df_calendar get an annual-average
# fallback (Elec_Increase_PJ / 8760h converted to MW) which is conservative
# and flagged separately.
#
# Outputs (written in 08b_load_profile_peak_demand_output_stage9.py)
# --------------------------------------------------------------------
#   electricity_demand_and_peak_results.xlsx
#   Fig_PeakDemand_Province.png
#   Fig_PeakDemand_Canada.png
#   Fig_ElecIncrease_Combined.png
#   FigLit_ElecIncrease_vs_Literature.png
#   Fig_LoadProfile_DayOfWeek.png
# ── colour palette ─────────────────────────────────────────────────────────
STAGE_COLORS = {1: "#2196F3", 2: "#FF9800", 3: "#4CAF50"}
MONTH_LABELS = ["Jan","Feb","Mar","Apr","May","Jun",
                "Jul","Aug","Sep","Oct","Nov","Dec"]
DOW_LABELS   = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
PROVINCE_TO_ABBR_SAFE = {
    "Alberta": "AB", "British Columbia": "BC", "Manitoba": "MB",
    "Ontario": "ON", "Quebec": "QC", "Saskatchewan": "SK",
}

def mw_to_gw(v):   return v / 1e3
def gwh_to_twh(v): return v / 1e3

def _panel_label(ax, letter, x=0.5, y=-0.18, fontsize=11):
    ax.text(x, y, f"({letter})", transform=ax.transAxes,
            ha="center", va="top", fontsize=fontsize, fontstyle="italic")

# ══════════════════════════════════════════════════════════════════════════════
# SECTION A — Existing load profile peak (baseline, pre-electrification)
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("PEAK DEMAND REPORT — Section A: Baseline Load Profile Peak")
print("="*70)

if not df_calendar.empty:
    # national representative-hour totals
    nat_hourly = (df_calendar
                  .groupby(["month", "dayofweek", "hour"])["heat_MW"]
                  .sum().reset_index())
    nat_peak_mw = nat_hourly["heat_MW"].max()
    nat_mean_mw = nat_hourly["heat_MW"].mean()
    nat_p95_mw  = nat_hourly["heat_MW"].quantile(0.95)
    nat_lf      = nat_mean_mw / nat_peak_mw if nat_peak_mw > 0 else np.nan

    # province representative-hour totals
    prov_hourly = (df_calendar
                   .groupby(["province", "month", "dayofweek", "hour"])["heat_MW"]
                   .sum().reset_index())
    prov_peak = (prov_hourly.groupby("province")
                 .agg(peak_MW =("heat_MW", "max"),
                      mean_MW =("heat_MW", "mean"),
                      p95_MW  =("heat_MW", lambda x: x.quantile(0.95)))
                 .reset_index())
    prov_peak["load_factor"]   = (prov_peak["mean_MW"] / prov_peak["peak_MW"]
                                  ).where(prov_peak["peak_MW"] > 0)
    prov_peak["province_abbr"] = prov_peak["province"].map(PROVINCE_TO_ABBR_SAFE)

    print(f"  National peak  : {mw_to_gw(nat_peak_mw):.2f} GW")
    print(f"  National P95   : {mw_to_gw(nat_p95_mw):.2f} GW")
    print(f"  National mean  : {mw_to_gw(nat_mean_mw):.2f} GW")
    print(f"  Load factor    : {nat_lf:.3f}")
else:
    nat_hourly  = pd.DataFrame()
    prov_hourly = pd.DataFrame()
    prov_peak   = pd.DataFrame()
    print("  [WARNING] df_calendar is empty.")

# ══════════════════════════════════════════════════════════════════════════════
# SECTION B — Annual electricity increase per facility (PJ and GWh)
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("PEAK DEMAND REPORT — Section B: Annual Electricity Increase")
print("="*70)

# total heat PJ already in df_calendar per facility (used as denominator)
if not df_calendar.empty:
    fac_total_heat_pj = (df_calendar.groupby("facility_id")["heat_PJ"]
                         .sum().to_dict())
else:
    fac_total_heat_pj = {}

# Electricity increase per facility, by scenario and stage, sourced directly
# from ff_all (06_lcoh_and_fossil_fuel_figures_stage5_6.py's
# compute_stage6_results) rather than recomputed independently here — this
# is the same GDP-scaled, scenario-specific calculation used by FigL, so
# every electricity-increase figure in the pipeline (province, national,
# subsector) is consistent with FigL rather than each maintaining its own
# copy of the electrification/efficiency logic. Each stage's Stage{n}_*
# columns in ff_all are VINTAGE-YEAR values (Low tier always at its own
# 2030 vintage, Medium at 2040, High at 2050 — see STAGE_LEVELS/LEVEL_YEAR
# in 05_merge_reconciliation_shared_constants.py and compute_stage6_results'
# _LEVEL_SCALE_S6), and are identical across every year-row for a given
# facility/scenario, so which ff_all `year` row is read from doesn't affect
# correctness — STAGE_TERMINAL_YEAR (each stage's own terminal/latest-
# active-tier year) is used here only to pick a row that's guaranteed to
# exist, not because it changes the values read.
elec_rows = []
for _scenario_s9 in ["Current", "Global_Net_Zero"]:
    for _stage_s9, _year_s9 in STAGE_TERMINAL_YEAR.items():
        _sub_s9 = ff_all[(ff_all["scenario"] == _scenario_s9) & (ff_all["year"] == _year_s9)]
        _col_s9 = f"Stage{_stage_s9}_Elec_Increase_PJ"
        for _, _r_s9 in _sub_s9.iterrows():
            _fac_id_s9 = str(_r_s9["facility_id"])
            _ei_pj_s9  = float(_r_s9[_col_s9])
            elec_rows.append({
                "scenario":          _scenario_s9,
                "facility_id":       _fac_id_s9,
                "province":          _r_s9["province"],
                "sector":            _r_s9["sector"],
                "stage":             _stage_s9,
                "Elec_Increase_PJ":  round(_ei_pj_s9, 8),
                "Elec_Increase_GWh": round(_ei_pj_s9 * 277.778, 4),
                "has_profile":       _fac_id_s9 in fac_total_heat_pj,
            })

elec_df = pd.DataFrame(elec_rows)
print(f"  Facility-stage rows: {len(elec_df)}")
print(f"  Facilities with load profiles: "
      f"{elec_df[elec_df['has_profile']]['facility_id'].nunique()} / "
      f"{elec_df['facility_id'].nunique()}")
