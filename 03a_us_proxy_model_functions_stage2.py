"""
03a_us_proxy_model_functions_stage2.py

STAGE 2 (functions, part 1/2) — US-proxy model building blocks: fuel-share
resolution for US comparator facilities, NAICS/NREL temperature-tier share lookups,
boiler-vs-process heat splitting, and NG/electrode boiler LCOH calculation
functions (USD basis).

CORE LOGIC: fuel_pj_to_useful_heat / compute_total_boiler_heat_us|ca — the core
unit-conversion and heat-allocation math that everything downstream depends on.

This file is one of the 14 stage files (01-10, with 03 and 08 split into a/b
parts, plus the 11_ and 12_ analysis stages). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('02_data_loading_and_ca_us_matching.py') via exec(), directly
# into THIS module's globals() dict (not runpy.run_path, which would build a
# separate globals dict per stage — that breaks any function defined in an
# earlier stage that reads a name only assigned in a later one, e.g.
# resolve_bp_shares_for_tier() [Stage 2] reading can_bp_lookup [Stage 3], a
# forward reference, valid because Python resolves function globals at
# call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   BOILER_EFFICIENCY, TEMP_FUELS, US_EPA_EF_T_PJ, US_FUEL_TO_CA, _other_heat_idx, ca_naics, ca_naics_col, fac_id, ghgrp, np, params, pd, us_direct, us_fuel_emissions_by_fac
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '02_data_loading_and_ca_us_matching.py'

_REQUIRED_NAMES = [
    'BOILER_EFFICIENCY',
    'TEMP_FUELS',
    'US_EPA_EF_T_PJ',
    'US_FUEL_TO_CA',
    '_other_heat_idx',
    'ca_naics',
    'ca_naics_col',
    'fac_id',
    'ghgrp',
    'np',
    'params',
    'pd',
    'us_direct',
    'us_fuel_emissions_by_fac',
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
        f"Auto-chain for 03a_us_proxy_model_functions_stage2.py did not produce required name(s): {_missing}. "
        f"Check 02_data_loading_and_ca_us_matching.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

# STAGE 2: US PROXY MODEL (matched facilities only)
# ═════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70); print("STAGE 2 - US PROXY MODEL (matched facilities)"); print("=" * 70)

# Tracks facilities that fell back to 100% Natural Gas (no heat-only units
# found in UNIT_DATA). Only relevant to Stage 10's US-native dataset
# (us_scope), which iterates over ALL in-scope US facilities independent of
# CA-matching. It should NEVER be populated by the Stage 2 loop below, since
# every CA-matched facility reaching Stage 2 has already been guaranteed to
# have fuel data by the Stage 1 reclassification step.
_ng_fallback_fac_ids: set = set()

def _fuel_emissions_for_us_facility(fac_id, sc_em_t):
    """Returns each fuel's OWN reported emissions (metric tons CO2e), keyed
    by the ORIGINAL granular fuel name (e.g. 'Distillate Fuel Oil No. 2'),
    NOT the CA bucket -- bucketing must happen AFTER the EPA EF lookup,
    since EPA_EF_KG_MMBTU is keyed by granular name.

    No facility-total "share" apportionment is applied here: this is the
    actual CO2+CH4+N2O reported for that specific fuel, summed across all of
    the facility's units -- boiler, process-heater, and CHP alike (see
    us_fuel_emissions_by_fac, built in 02_data_loading_and_ca_us_matching.py,
    which apportions unit-level CO2 across a unit's fuels via each fuel's own
    CH4+N2O only where a single unit burns more than one fuel -- CH4/N2O
    themselves are already fuel-specific as reported).

    Falls back to attributing the facility's full sc_em_t to Natural Gas
    when it has no unit-level fuel records in FUEL_DATA at all. This
    fallback is tracked in _ng_fallback_fac_ids for post-hoc reporting.

    For CA-matched facilities (Stage 2) this fallback is unreachable in
    practice, because Stage 1 already excludes any CA facility whose matched
    US facility lacks fuel data from the US-proxy model. It remains reachable
    for Stage 10's independent US-native dataset (us_scope), which is not
    filtered by CA-matching."""
    fuel_ems = us_fuel_emissions_by_fac.get(fac_id)
    if fuel_ems and sum(fuel_ems.values()) > 0:
        return fuel_ems
    _ng_fallback_fac_ids.add(fac_id)
    return {"Natural Gas (Weighted U.S. Average)": sc_em_t}

def _fuel_pj_shares_for_us_facility(fac_id, sc_em_t):
    """Returns each fuel's share of the facility's TOTAL PJ (energy), keyed
    by granular fuel name, summing to 1 across the facility's fuels. This is
    for use as PRICE-BLENDING weights (get_us_blended_ng_price) ONLY -- price
    blending needs energy-share weights, not raw emissions-tonnage weights,
    since weighting by tons of CO2e would over-represent carbon-intensive
    fuels (e.g. coal) relative to their actual energy contribution.

    Derived from the same direct, no-share fuel-level emissions used for the
    PJ calculation above: each fuel's own emissions / its own EF = its PJ,
    then normalized to sum to 1."""
    fuel_ems = _fuel_emissions_for_us_facility(fac_id, sc_em_t)
    pj_by_fuel = {}
    for gen_fuel, em_t in fuel_ems.items():
        ef = US_EPA_EF_T_PJ.get(gen_fuel)
        if ef is None or ef <= 0:
            continue
        pj_by_fuel[gen_fuel] = em_t / ef
    tot_pj = sum(pj_by_fuel.values())
    if tot_pj <= 0:
        return {"Natural Gas (Weighted U.S. Average)": 1.0}
    return {k: v / tot_pj for k, v in pj_by_fuel.items()}

for fuel in TEMP_FUELS:
    ghgrp[fuel] = 0.0

us_info_lookup = us_direct.set_index("facility_id")[["sc_em_t", "state_raw"]].to_dict("index")

for idx, row in ghgrp[ghgrp["is_us_matched"]].iterrows():
    us_id = str(row["US_Facility_ID"])
    info = us_info_lookup.get(us_id)
    if info is None:
        continue
    sc_em_t = info["sc_em_t"]
    fuel_ems = _fuel_emissions_for_us_facility(us_id, sc_em_t)  # granular fuel -> that fuel's own emissions (t)
    for gen_fuel, em_t in fuel_ems.items():
        ef = US_EPA_EF_T_PJ.get(gen_fuel)
        if ef is None or ef <= 0:
            continue
        bucket = US_FUEL_TO_CA.get(gen_fuel, "Other2")  # bucket AFTER EF lookup
        if bucket not in TEMP_FUELS:
            continue
        pj_val = em_t / ef
        ghgrp.loc[idx, bucket] = ghgrp.loc[idx, bucket] + pj_val
    if _other_heat_idx is not None and us_id in _other_heat_idx.groups:
        for _, oh_row in _other_heat_idx.get_group(us_id).iterrows():
            bucket, ef_t_pj = oh_row["ca_bucket"], oh_row["ef_t_pj"]
            if ef_t_pj <= 0 or bucket not in TEMP_FUELS:
                continue
            ghgrp.loc[idx, bucket] = ghgrp.loc[idx, bucket] + (oh_row["other_heat_em_t"] / ef_t_pj)

n_matched = ghgrp["is_us_matched"].sum()
print(f"  US fuel PJ populated for {n_matched} matched facilities.")
print(f"  Total US-proxy Natural Gas PJ: {ghgrp.loc[ghgrp['is_us_matched'], 'Natural Gas'].sum():.3f}")
if _ng_fallback_fac_ids:
    # Invariant check: every facility in ghgrp["is_us_matched"] is expected
    # to have fuel data in FUEL_DATA, since Stage 1 already confirms this
    # before marking a facility as matched. A non-empty set here means that
    # invariant did not hold for at least one facility and the Stage 1
    # reclassification logic should be reviewed.
    print(f"  [WARNING] {len(_ng_fallback_fac_ids)} facilities unexpectedly fell back to 100% "
          f"Natural Gas during Stage 2 despite the Stage 1 fuel-data pre-filter. "
          f"Review the Stage 1 reclassification logic if this count is nonzero.")

# 2b. NREL-ONLY temperature split
nrel = pd.read_excel("NAICS_EndUse_TempSummary.xlsx")
nrel["naics"] = nrel["naics"].astype(str).str.replace(".0", "", regex=False).str.strip()
nrel_summary = nrel.groupby(["naics", "Temp_Range", "End_use"])["MMBtu"].sum().reset_index()

# Tier-aware NREL boiler/process lookup: keyed (naics, tier), built from the
# SAME Temp_Range bin that the rest of the pipeline uses for that tier, so the
# boiler/process split is specific to Low / Medium / High rather than a single
# NAICS-level average blended across all three temperature ranges.
_NREL_TEMP_TO_TIER = {"<200 C": "Low", "200-700 C": "Medium", ">700 C": "High"}

# TIER_BP_DEFAULT: the no-data fallback. Per facility-level physics, Low-temp
# (<200C) heat is overwhelmingly delivered by conventional boilers/steam, while
# Medium/High-temp heat is overwhelmingly direct process heat (kilns, furnaces,
# EAFs, etc.) — so the fallback should reflect that split, not an arbitrary
# 50/50 blend which has no physical basis and biases LCOH/MAC results toward
# whichever technology a facility doesn't actually use.
TIER_BP_DEFAULT = {
    "Low":    {"Boiler_Share": 1.0, "Process_Share": 0.0},
    "Medium": {"Boiler_Share": 0.0, "Process_Share": 1.0},
    "High":   {"Boiler_Share": 0.0, "Process_Share": 1.0},
}

bp_lookup = {}          # (naics, tier) -> {"Boiler_Share","Process_Share"}  -- primary, tier-aware lookup
bp_lookup_alltier = {}  # naics -> {"Boiler_Share","Process_Share"}  -- NAICS-only lookup, used only
                        # as a last-resort match step before the tier-default fallback
for naics, grp in nrel.groupby("naics"):
    boiler  = grp.loc[grp["End_use"] == "Conventional Boiler Use", "MMBtu"].sum()
    process = grp.loc[grp["End_use"] == "Process Heating", "MMBtu"].sum()
    total = boiler + process
    if total > 0:
        bp_lookup_alltier[naics] = {"Boiler_Share": boiler / total, "Process_Share": process / total}
    for tr, tier in _NREL_TEMP_TO_TIER.items():
        sub = grp[grp["Temp_Range"] == tr]
        b_t = sub.loc[sub["End_use"] == "Conventional Boiler Use", "MMBtu"].sum()
        p_t = sub.loc[sub["End_use"] == "Process Heating", "MMBtu"].sum()
        tot_t = b_t + p_t
        if tot_t > 0:
            bp_lookup[(naics, tier)] = {"Boiler_Share": b_t / tot_t, "Process_Share": p_t / tot_t}

def _archetype_bp(naics_us, tier):
    """Archetype boiler/process split for (US NAICS, tier), or None if the NAICS has no archetype.
    A covered NAICS whose archetype has no energy in this tier returns the physical tier default
    (the tier's fuel share is 0 anyway), so no NRCan/NREL number leaks into an archetype NAICS."""
    n = str(naics_us).split(".")[0].strip()
    if n not in ARCHETYPE_TEMP_SHARES:
        return None
    hit = ARCHETYPE_BP_SHARES.get((n, tier))
    if hit is not None:
        return {**hit, "match": "archetype_exact"}
    return {**TIER_BP_DEFAULT[tier], "match": "archetype_tier_empty"}

def resolve_bp_shares(naics_str, tier):
    """Return {Boiler_Share, Process_Share} for (naics, tier) using the
    tier-aware NREL lookup. tier must be one of 'Low'/'Medium'/'High'.

    Resolution order:
      1. bp_lookup[(naics_prefix, tier)] — exact then 5/4/3-digit NAICS prefix
      2. bp_lookup_alltier[naics_prefix] — NAICS-level (all tiers blended),
         exact then 5/4/3-digit prefix, as a better-than-nothing match
      3. TIER_BP_DEFAULT[tier] — physically-motivated tier default
         (Low -> 100% boiler, Medium/High -> 100% process heat)
    """
    n = str(naics_str).split(".")[0].strip()
    _arch = _archetype_bp(n, tier)
    if _arch is not None:
        return {"Boiler_Share": _arch["Boiler_Share"], "Process_Share": _arch["Process_Share"]}
    for length in (6, 5, 4, 3):
        key = (n[:length], tier)
        if key in bp_lookup:
            return bp_lookup[key]
    for length in (6, 5, 4, 3):
        key = n[:length]
        if key in bp_lookup_alltier:
            return bp_lookup_alltier[key]
    return TIER_BP_DEFAULT[tier]

def resolve_bp_shares_for_tier(ca_naics, us_naics, fuel, tier):
    """Return {Boiler_Share, Process_Share, bp_source} for a specific
    (facility, fuel, temperature tier) combination.

    Resolution order for UNMATCHED (Canadian) facilities:
      1. NRCan can_bp_lookup[(ca_naics, fuel, tier)]          — exact CA NAICS
      2. NRCan can_bp_lookup — prefix search on ca_naics      — 5→4→3 digits
      3. NREL  bp_lookup[(us_naics, tier)]                    — exact US NAICS, tier-aware
      4. NREL  bp_lookup — prefix search on (us_naics, tier)  — 5→4→3 digits, tier-aware
      5. NREL  bp_lookup_alltier[us_naics]                    — NAICS-level, exact then prefix
      6. TIER_BP_DEFAULT[tier] fallback (Low -> 100% boiler, Medium/High -> 100% process)

    For MATCHED facilities the caller should use resolve_bp_shares(us_naics, tier)
    directly (NREL only, using the US NAICS), which is unchanged.
    """
    # 0: archetype-covered NAICS (keyed on the US NAICS, like the temperature split) -- no NRCan/NREL
    _arch = _archetype_bp(us_naics, tier)
    if _arch is not None:
        return {"Boiler_Share": _arch["Boiler_Share"], "Process_Share": _arch["Process_Share"],
                "bp_source": _arch["match"]}
    # 1-2: NRCan — try exact then prefix on CA NAICS
    ca_n = str(ca_naics).split(".")[0].strip()
    for length in (len(ca_n), 5, 4, 3):
        key = (ca_n[:length], fuel, tier)
        if key in can_bp_lookup:
            return {**can_bp_lookup[key], "bp_source": f"NRCan_{'exact' if length == len(ca_n) else f'prefix_{length}'}"}
    # 3-4: NREL — try exact then prefix on US NAICS, tier-aware
    us_n = str(us_naics).split(".")[0].strip()
    for length in (len(us_n), 5, 4, 3):
        key = (us_n[:length], tier)
        if key in bp_lookup:
            return {**bp_lookup[key], "bp_source": f"NREL_{'exact' if length == len(us_n) else f'prefix_{length}'}"}
    # 5: NREL NAICS-level (all tiers blended), exact then prefix
    for length in (len(us_n), 5, 4, 3):
        key = us_n[:length]
        if key in bp_lookup_alltier:
            return {**bp_lookup_alltier[key], "bp_source": f"NREL_alltier_{'exact' if length == len(us_n) else f'prefix_{length}'}"}
    # 6: tier-physics fallback
    return {**TIER_BP_DEFAULT[tier], "bp_source": "fallback_tier_default"}

def resolve_bp_shares_meta(naics_str, tier):
    """Same as resolve_bp_shares but also returns match_type and matched_key.
    Used only for the NAICS_BoilerProcess_Reference audit sheet.
    Returns dict with keys: Boiler_Share, Process_Share, match_type, matched_key.
    """
    n = str(naics_str).split(".")[0].strip()
    _arch = _archetype_bp(n, tier)
    if _arch is not None:
        return {"Boiler_Share": _arch["Boiler_Share"], "Process_Share": _arch["Process_Share"],
                "match_type": _arch["match"], "matched_key": (n, tier)}
    for length in (len(n), 6, 5, 4, 3):
        if length > len(n):
            continue
        key = (n[:length], tier)
        if key in bp_lookup:
            match_type = "exact" if length == len(n) else f"prefix_{length}"
            return {**bp_lookup[key], "match_type": match_type, "matched_key": key}
    for length in (len(n), 6, 5, 4, 3):
        if length > len(n):
            continue
        key = n[:length]
        if key in bp_lookup_alltier:
            match_type = "alltier_exact" if length == len(n) else f"alltier_prefix_{length}"
            return {**bp_lookup_alltier[key], "match_type": match_type, "matched_key": key}
    return {**TIER_BP_DEFAULT[tier],
            "match_type": "fallback_tier_default", "matched_key": None}

def _nrel_shares_from_rows(rows_df):
    """Temperature-tier (Low/Medium/High) distribution of fuel, NOT a
    boiler/process split. This intentionally sums "Conventional Boiler Use"
    and "Process Heating" together within each Temp_Range bin because its
    only job is to answer "what fraction of this NAICS's fuel falls in each
    temperature tier" (used by nrel_temp_shares() to populate the
    {fuel}_Low/_Medium/_High raw-fuel columns). The boiler-vs-process split
    *within* each tier is a separate question, answered by resolve_bp_shares()
    / resolve_bp_shares_for_tier() via the tier-aware bp_lookup built above,
    which falls back to TIER_BP_DEFAULT (Low -> 100% boiler, Medium/High ->
    100% process heat -- a physically-motivated split, not an arbitrary
    50/50 blend) only when no tier-specific or NAICS-level share is available.

    CHP handling: the source NREL/MECS "End_use" field also carries a
    "CHP and/or Cogeneration Process" category. CHP fuel is deliberately
    kept in the denominator (it's a real share of how this NAICS combusts
    fuel nationally) but is NOT folded into Low/Medium/High — it's returned
    as a fourth key, "NonProcess", so Low+Medium+High+NonProcess == 1.0 and
    no PJ silently disappears when these shares are multiplied against a
    facility's reported fuel PJ downstream. This matters specifically
    because the GHGRP facility population this function is applied to
    (both US-matched and unmatched Canadian facilities) does not include
    CHP units, so the resulting {fuel}_NonProcess column should be read as
    "the national-average share of this NAICS's fuel that a CHP-having
    facility would route to cogeneration" — kept visible/traceable, not
    redistributed into Low/Medium/High or dropped.
    """
    bins, chp_mmbtu = {"Low": 0.0, "Medium": 0.0, "High": 0.0}, 0.0
    for _, r in rows_df.iterrows():
        tr, eu, val = r["Temp_Range"], r["End_use"], r["MMBtu"]
        if eu == "CHP and/or Cogeneration Process":
            chp_mmbtu += val
        elif eu in ("Conventional Boiler Use", "Process Heating"):
            if tr == "<200 C":   bins["Low"]    += val
            elif tr == "200-700 C": bins["Medium"] += val
            elif tr == ">700 C": bins["High"]   += val
    boiler_total = sum(bins.values())
    if boiler_total == 0:
        return None
    # CHP stays in the denominator deliberately: nationally, a meaningful
    # share of this NAICS's fuel goes to CHP/cogeneration rather than
    # conventional boilers or direct process heat, and that's a real fact
    # about how the sector combusts fuel. It's surfaced explicitly as
    # "NonProcess" so Low + Medium + High + NonProcess == 1.0 and every PJ has a home.
    total = boiler_total + chp_mmbtu
    shares = {k: v / total for k, v in bins.items()}
    shares["NonProcess"] = chp_mmbtu / total
    return shares

# ─────────────────────────────────────────────────────────────────────────
# ARCHETYPE-DERIVED END-USE + TEMPERATURE SPLIT (replaces NREL/MECS and NRCan)
#
# For every NAICS covered by an ISAL archetype_*.py model (28 NAICS: Chemicals
# and the food/beverage + sanitary-paper part of Other Manufacturing), the
# Low/Medium/High temperature split AND the Boiler-vs-Process-heat split inside
# each tier come from the archetypes' own run output rather than NREL/MECS or
# NRCan. Source CSVs: ISAL's baseline_results_utilites.csv (fuel and steam heat
# demand per unit) and temperatures read from the unit/flow objects (see
# archetype_derivation/run_archetypes.py for why the units CSV alone is not
# enough), aggregated by archetype_derivation/build_archetype_enduse_shares.py
# into archetype_derivation/archetype_naics_shares.csv, which is read here.
#
#   * fuel basis: Low+Medium+High+NonProcess == 1.0. Boiler fuel = steam heat
#     demand / (boiler combustion eff 0.80 x steam distribution eff 0.80 -- the
#     20% distribution loss); direct-fired unit fuel is taken as-is.
#   * The archetypes are DEMAND-side process models with no CHP: none of the 29
#     archetype_ files has a cogeneration unit or any on-site electricity/steam
#     production, and the 2035 Initiative report does its CHP exclusion on the
#     SUPPLY side (GHGRP unit types + ORNL/DOE CHP database), not inside the
#     archetype code. So the archetype split describes only the non-CHP fuel, and
#     the NREL/MECS CHP share of the NAICS is still carved out first
#     (ARCHETYPE_APPLY_NREL_CHP) -- see archetype_shares_with_chp() below:
#         Low/Medium/High = archetype split x (1 - NREL CHP share);  NonProcess = NREL CHP share.
#     Within each tier the Boiler-vs-Process split is the archetype's own.
#   * Pulp & Paper (322110/322121/322130) is NOT archetype-covered: kraft/sulfite
#     pulp/paper/paperboard files are not used, so those NAICS keep the
#     NRCan/NREL path. NAICS with no archetype also keep NRCan/NREL/fallbacks.
# ─────────────────────────────────────────────────────────────────────────
_ARCHETYPE_SHARES_CSV = _pathlib.Path(__file__).resolve().parent / "archetype_derivation" / "archetype_naics_shares.csv"
ARCHETYPE_APPLY_NREL_CHP = True   # carve NREL's CHP share out of archetype NAICS (False = archetype-only, no CHP exclusion)
ARCHETYPE_TEMP_SHARES = {}   # naics -> {"Low","Medium","High","NonProcess"}  archetype (non-CHP) fuel split; NonProcess is 0 here
ARCHETYPE_BP_SHARES = {}     # (naics, tier) -> {"Boiler_Share","Process_Share"} (only tiers with archetype energy)
if _ARCHETYPE_SHARES_CSV.exists():
    _arch_df = pd.read_csv(_ARCHETYPE_SHARES_CSV, dtype={"naics": str})
    for _, _r in _arch_df.iterrows():
        _n = str(_r["naics"]).strip()
        ARCHETYPE_TEMP_SHARES[_n] = {"Low": float(_r["Low"]), "Medium": float(_r["Medium"]),
                                     "High": float(_r["High"]), "NonProcess": float(_r["NonProcess"])}
        for _t in ("Low", "Medium", "High"):
            _b, _p = _r[f"Boiler_Share_{_t}"], _r[f"Process_Share_{_t}"]
            if pd.notna(_b) and pd.notna(_p):
                ARCHETYPE_BP_SHARES[(_n, _t)] = {"Boiler_Share": float(_b), "Process_Share": float(_p)}
    print(f"  Archetype end-use/temperature table loaded: {len(ARCHETYPE_TEMP_SHARES)} NAICS "
          f"({_ARCHETYPE_SHARES_CSV.name}); archetypes contain no CHP -> NREL CHP share applied on top: "
          f"{ARCHETYPE_APPLY_NREL_CHP}.")
else:
    print(f"  [WARNING] {_ARCHETYPE_SHARES_CSV} not found -- archetype override disabled; "
          f"all NAICS use NRCan/NREL. Run archetype_derivation/run_archetypes.py + build_archetype_enduse_shares.py.")

nrel_lookup = {}
for naics, grp in nrel_summary.groupby("naics"):
    s = _nrel_shares_from_rows(grp)
    if s is not None:
        nrel_lookup[naics] = s

nrel_prefix_lookups = {}
for plen in (5, 4, 3, 2):
    pool = {}
    for _, r in nrel_summary.iterrows():
        fn = str(r["naics"])
        if len(fn) < plen: continue
        pool.setdefault(fn[:plen], []).append(r)
    nrel_prefix_lookups[plen] = {k: s for k, v in pool.items()
                                 if (s := _nrel_shares_from_rows(pd.DataFrame(v))) is not None}

def _nrel_prefix_match(naics, plen):
    if len(naics) < plen: return None
    return nrel_prefix_lookups.get(plen, {}).get(naics[:plen])
def archetype_nrel_chp_share(naics):
    """NREL/MECS CHP ('NonProcess') share for this NAICS: exact, then 5/4/3/2-digit prefix; 0 if none."""
    if not ARCHETYPE_APPLY_NREL_CHP:
        return 0.0
    n = str(naics)
    if n in nrel_lookup:
        return nrel_lookup[n].get("NonProcess", 0.0)
    for plen in (5, 4, 3, 2):
        s_ = _nrel_prefix_match(n, plen)
        if s_ is not None:
            return s_.get("NonProcess", 0.0)
    return 0.0

def archetype_shares_with_chp(naics):
    """Archetype tier split for an archetype-covered NAICS (else None), with NREL's CHP share carved out:
    Low/Medium/High scaled by (1 - chp); NonProcess = chp. Sums to 1.0."""
    a = ARCHETYPE_TEMP_SHARES.get(str(naics))
    if a is None:
        return None
    chp = archetype_nrel_chp_share(naics)
    return {"Low": a["Low"] * (1 - chp), "Medium": a["Medium"] * (1 - chp),
            "High": a["High"] * (1 - chp), "NonProcess": chp}

NREL_TEMP_MATCH_LOG = []  # tracks match status for every NREL temp-split lookup
def nrel_temp_shares(naics, source_stage="Stage2/11"):
    naics = str(naics)
    if naics in ARCHETYPE_TEMP_SHARES:
        NREL_TEMP_MATCH_LOG.append({"naics": naics, "source_stage": source_stage, "match_type": "archetype_exact"})
        return archetype_shares_with_chp(naics)
    if naics in nrel_lookup:
        NREL_TEMP_MATCH_LOG.append({"naics": naics, "source_stage": source_stage, "match_type": "exact"})
        return nrel_lookup[naics]
    for plen in (5, 4, 3, 2):
        s = _nrel_prefix_match(naics, plen)
        if s is not None:
            NREL_TEMP_MATCH_LOG.append({"naics": naics, "source_stage": source_stage, "match_type": f"prefix_{plen}"})
            return s
    NREL_TEMP_MATCH_LOG.append({"naics": naics, "source_stage": source_stage, "match_type": "generic_default"})
    return {"Low": 0.30, "Medium": 0.45, "High": 0.25}

for fuel in TEMP_FUELS:
    ghgrp[f"{fuel}_Low"]    = 0.0
    ghgrp[f"{fuel}_Medium"] = 0.0
    ghgrp[f"{fuel}_High"]   = 0.0
    ghgrp[f"{fuel}_NonProcess"] = 0.0


def _print_nrel_fallback_summary(stage_label):
    """Print a one-line summary of NREL temperature-split match quality."""
    if not NREL_TEMP_MATCH_LOG:
        return
    log_df = pd.DataFrame(NREL_TEMP_MATCH_LOG)
    stage_log = log_df[log_df["source_stage"] == stage_label]
    if stage_log.empty:
        return
    total = len(stage_log)
    n_can       = (stage_log["match_type"] == "can_lookup_exact").sum()
    n_archetype = (stage_log["match_type"] == "archetype_exact").sum()
    n_exact     = (stage_log["match_type"] == "exact").sum()
    n_prefix    = stage_log["match_type"].str.startswith("prefix_").sum()
    n_sector    = (stage_log["match_type"] == "sector_fallback").sum()
    n_generic   = (stage_log["match_type"] == "generic_default").sum()
    generic_naics = sorted(stage_log.loc[
        stage_log["match_type"] == "generic_default", "naics"].unique().tolist())
    print(f"  NREL temp split [{stage_label}]: {total} lookups — "
          + (f"real CA (NRCan): {n_can}, " if n_can > 0 else "")
          + f"archetype-derived: {n_archetype}, exact (NREL/MECS): {n_exact}, prefix: {n_prefix}, "
          + (f"sector fallback: {n_sector}, " if n_sector > 0 else "")
          + f"generic fallback: {n_generic}"
          + (f" (NAICS: {generic_naics[:8]}{'...' if len(generic_naics) > 8 else ''})"
             if n_generic > 0 else ""))

def _print_nonprocess_summary(df, stage_label):
    """Print a one-line summary of total PJ surfaced into {fuel}_NonProcess
    for this stage's facility population — the CHP-attributed share that
    _nrel_shares_from_rows() keeps in the denominator but doesn't fold into
    Low/Medium/High. Lets you see the magnitude at a glance instead of
    having to query the columns yourself."""
    if df.empty:
        return
    nonprocess_total = sum(
        df[f"{fuel}_NonProcess"].fillna(0).sum()
        for fuel in TEMP_FUELS if f"{fuel}_NonProcess" in df.columns
    )
    fuel_total = sum(
        pd.to_numeric(df[fuel], errors="coerce").fillna(0).sum()
        for fuel in TEMP_FUELS if fuel in df.columns
    )
    pct = 100.0 * nonprocess_total / fuel_total if fuel_total > 0 else 0.0
    print(f"  NonProcess (CHP-attributed) PJ [{stage_label}]: "
          f"{nonprocess_total:.3f} PJ of {fuel_total:.3f} PJ total fuel ({pct:.1f}%).")

us_naics_lookup = us_direct.set_index("facility_id")["naics_str"].to_dict()
for idx, row in ghgrp[ghgrp["is_us_matched"]].iterrows():
    us_id = str(row["US_Facility_ID"])
    us_naics = us_naics_lookup.get(us_id, str(row["naics_original"]))
    shares = nrel_temp_shares(us_naics)
    for fuel in TEMP_FUELS:
        v = float(row.get(fuel, 0.0) or 0.0)
        ghgrp.loc[idx, f"{fuel}_Low"]    = v * shares.get("Low",    0.0)
        ghgrp.loc[idx, f"{fuel}_Medium"] = v * shares.get("Medium", 0.0)
        ghgrp.loc[idx, f"{fuel}_High"]   = v * shares.get("High",   0.0)
        ghgrp.loc[idx, f"{fuel}_NonProcess"] = v * shares.get("NonProcess", 0.0)

print("  NREL-only temperature split complete for US-matched facilities.")
_print_nrel_fallback_summary("Stage2/11")
_print_nonprocess_summary(ghgrp[ghgrp["is_us_matched"]], "Stage2/11")


# ═════════════════════════════════════════════════════════════════════════
# AEO 2026 FUEL PRICE ESCALATION FACTORS
# Source: AEO 2026, Industrial sector, 2025 $/MMBtu
# Columns: 2025, 2030, 2035, 2040, 2045, 2050
# Scenarios: CB2026 = "Current" / LOWZTC = "Net_Zero"
# ═════════════════════════════════════════════════════════════════════════

# 2c. LCOH for US-matched facilities — Canadian economics applied to US-derived
#     fuel PJ and temperature splits.  US price / tax constants below are kept
#     ONLY to support the Stage 2d US-grid diagnostic breakeven output; they
#     are NOT used for any downstream Canadian analysis.
PJ_TO_KW        = 1e12 / (8000 * 3600)
PJ_TO_MMBTU     = 947817
DISCOUNT_RATE   = 0.065
LIFETIME        = 30
ELECTRODE_EFF   = 0.97
# LOW_PROCESS_ELEC_EFF: efficiency for Low-tier (<200C) PROCESS-share heat
# specifically — direct-fired equipment (dryers, ovens) — as distinct from
# ELECTRODE_EFF, which is an electrode-BOILER (steam/hot-water) efficiency
# figure and should not be reused for direct-fired process heaters. Per the
# UCSB "Clean Heat Climate Opportunity" report's Table 3 ("Process-Specific
# Clean Heat Technologies", as opposed to Table 2's steam-generation
# technologies where the 95-99% electrode-boiler figure comes from):
# electric resistance dryers (~100-400C) are ~97-99% efficient, electric
# resistance ovens (~37.8-538C) are ~85-90% efficient. Both ranges straddle
# the Low/Medium tier boundary, so there's no clean temperature-based rule
# for picking one over the other -- this pipeline has no facility-level
# dryer-vs-oven distinction to resolve it more precisely (and kilns/
# furnaces have no electrification-efficiency data in either source study
# this pipeline draws on; UCSB puts high-temp direct-fired units like lime
# kilns out of scope as "not yet widely commercially available"). The wider-
# range, lower, more general oven figure (85-90%, midpoint 87.5%) is used
# here as the more conservative generic proxy, rather than the narrower
# drying-specific dryer figure.
LOW_PROCESS_ELEC_EFF = 0.875
# MED_HIGH_ELEC_EFF: this pipeline's generic proxy technology for direct-
# fired process heat at >=200C (Medium tier: 200-700C, High tier: >700C).
# No single named electric technology fits every
# medium/high-temp industrial process, so this remains a generic proxy.
MED_HIGH_ELEC_EFF = 0.70
# No dedicated capex/O&M cost curve exists for medium/high-temp direct
# electrification, so its capital cost is approximated as a multiple of the
# ELECTRODE BOILER capital cost at the same capacity, applied separately by
# temperature tier: Medium tier (200-700C) at 1.5x, High tier (>700C) at 2x
# (higher-temperature electric technology is assumed pricier). These are
# rough placeholders, not vendor quotes — replace with real cost data (e.g.
# a vendor survey or DOE/NREL industrial cost study) when available.
MED_TEMP_CAPEX_MULTIPLIER  = 1.5   # 200-700C
HIGH_TEMP_CAPEX_MULTIPLIER = 2.0   # >700C
# ELEC_CAPEX_SCALE: a multiplier on MEDIUM/HIGH-TIER electrified capex only
# (stacks multiplicatively on top of MED_TEMP_CAPEX_MULTIPLIER /
# HIGH_TEMP_CAPEX_MULTIPLIER above, inside compute_facility_mac()). Low-tier
# electrified capex (electrode-boiler Low-tier share, LOW_PROCESS_OVEN_PARAMS)
# is NOT scaled by this constant -- that tech (e-boilers, resistance ovens)
# is considered established. Left at 1.0 (no-op) for every baseline run;
# 11_scenario_sensitivity_analysis.py overrides it to represent
# Optimistic/Pessimistic cost conditions specifically for Medium/High-tier
# electrification equipment (e.g. electric arc furnaces, induction/plasma
# heating), which is the less-mature, more cost-uncertain tier.
ELEC_CAPEX_SCALE = 1.0
PROCESS_HEAT_EFFICIENCY = 0.75
STEAM_DIST_EFF  = 0.80
USD_2025_TO_CAD = 1.41
GJ_PER_MMBTU    = 1.055056

US_FEDERAL_TAX = 0.21
MACRS_7YR = {1:0.1429, 2:0.2449, 3:0.1749, 4:0.1249, 5:0.0893, 6:0.0892, 7:0.0893, 8:0.0446}

NG_BOILER_PARAMS_USD = {
    "IF": 1.8,
    "cost_min": {"C0": 58473.6,  "S0": 2543, "n": 0.8431, "maint_frac": 0.0111},
    "cost_max": {"C0": 701496.2, "S0": 1969, "n": 0.8431, "maint_frac": 0.0444},
}
ELECTRODE_BOILER_PARAMS_USD = {
    "IF": 1.8,
    "cost_min": {"C0": 130000, "S0": 1780, "n": 0.8431, "maint_frac": 0.0056},
    "cost_max": {"C0": 435000, "S0": 1700, "n": 0.8431, "maint_frac": 0.0056},
}
# LOW_PROCESS_OVEN_PARAMS: dedicated capex/O&M cost curve for Low-tier
# (<200C) PROCESS-share heat's electrified side (direct-fired ovens/dryers).
# Source: "electric resistance oven" row, Table A9 ("Capital Cost Scaling
# Parameters for Equipment in this Report") of the UCSB Clean Heat Climate Opportunity report — the same
# source LOW_PROCESS_ELEC_EFF's efficiency figure is drawn from. Note S0
# here (57.6 kW) is a small standalone-equipment reference scale, far below
# a typical facility's aggregate Low-tier process-heat capacity (median
# ~1900 kW in this pipeline's own facility data) — extrapolating this curve
# well beyond its calibration point is a real limitation, shared with every
# other power-law cost curve in this pipeline (e.g. ELECTRODE_BOILER_PARAMS'
# own S0 of ~1700-1780 kW is likewise far below or above many facilities'
# actual capacity).
LOW_PROCESS_OVEN_PARAMS_USD = {
    "IF": 1.5,
    "cost_min": {"C0": 60000, "S0": 57.6, "n": 0.6476, "maint_frac": 0.0167},
    "cost_max": {"C0": 85000, "S0": 57.6, "n": 0.6476, "maint_frac": 0.08},
}

def _depreciation(t): return MACRS_7YR.get(t, 0.0)

# MAX_UNIT_CAPACITY_KW: the largest commercially-reported unit size for the
# equipment types this pipeline costs via _scale_cost() -- 335 MMBtu/hr =
# 98,181.7 kW. Applied universally (electrode boiler, NG boiler, resistance
# oven, and the electrode-boiler-proxy costing used for Medium/High-tier
# process heat) via _scale_cost()'s max_unit_kw parameter: whenever a
# facility's required capacity for a given bucket exceeds this figure, the
# equipment is modeled as multiple parallel units of a practical size
# instead of one oversized unit, matching real-world industrial practice
# for large heat loads. Multi-unit costing keeps every facility in the
# analysis with a physically reasonable cost, rather than excluding
# oversized facilities and dropping their fuel/heat from downstream figures,
# calculations, and the Stage 4b provincial reconciliation check.
MAX_UNIT_CAPACITY_KW = 98181.7  # 335 MMBtu/hr

def _scale_cost(params, capacity_kw, max_unit_kw=MAX_UNIT_CAPACITY_KW):
    """Capital cost (installed, 2025 $) and annual fixed O&M for one
    facility's equipment of the given technology (params) at capacity_kw.

    If capacity_kw exceeds max_unit_kw, the equipment is modeled as N
    parallel units (N = ceil(capacity_kw / max_unit_kw)), each sized at
    capacity_kw/N (<= max_unit_kw by construction), with total capital/O&M
    cost = N times the per-unit cost at that reduced size -- rather than
    extrapolating a single unit's power-law cost curve far beyond the
    largest size any real unit of this technology has been built at. Pass
    max_unit_kw=None to size a single unit regardless of capacity (not used
    by any caller in this pipeline, but available if a future technology's
    cost curve shouldn't be capped this way).
    """
    if capacity_kw <= 0:
        return 0.0, 0.0
    if max_unit_kw is not None and capacity_kw > max_unit_kw:
        n_units = int(np.ceil(capacity_kw / max_unit_kw))
        unit_kw = capacity_kw / n_units
        unit_cap_cost, unit_fixed_om = _scale_cost(params, unit_kw, max_unit_kw=None)
        return unit_cap_cost * n_units, unit_fixed_om * n_units
    cmin = params["cost_min"]["C0"] * (capacity_kw / params["cost_min"]["S0"]) ** params["cost_min"]["n"]
    cmax = params["cost_max"]["C0"] * (capacity_kw / params["cost_max"]["S0"]) ** params["cost_max"]["n"]
    cap_cost = ((cmin + cmax) / 2) * params["IF"]
    fixed_om = ((cmin * params["cost_min"]["maint_frac"]) + (cmax * params["cost_max"]["maint_frac"])) / 2
    return cap_cost, fixed_om

def fuel_pj_to_useful_heat(fuel, fuel_pj, naics_str, tier):
    if fuel_pj <= 0: return 0.0
    bp = resolve_bp_shares(naics_str, tier)
    boiler_useful  = fuel_pj * bp["Boiler_Share"]  * BOILER_EFFICIENCY.get(fuel, 0.70) * STEAM_DIST_EFF
    process_useful = fuel_pj * bp["Process_Share"] * PROCESS_HEAT_EFFICIENCY
    return boiler_useful + process_useful

def fuel_pj_to_useful_heat_with_bp(fuel, fuel_pj, boiler_share, process_share):
    """Like fuel_pj_to_useful_heat but with caller-supplied boiler/process shares.
    Used for unmatched CA facilities where the split is resolved via
    resolve_bp_shares_for_tier (NRCan-first cascade) rather than NREL-only.
    """
    if fuel_pj <= 0: return 0.0
    boiler_useful  = fuel_pj * boiler_share  * BOILER_EFFICIENCY.get(fuel, 0.70) * STEAM_DIST_EFF
    process_useful = fuel_pj * process_share * PROCESS_HEAT_EFFICIENCY
    return boiler_useful + process_useful

def compute_total_boiler_heat_us(row):
    """Useful BOILER heat (PJ), summed across Low/Medium/High tiers, using the
    boiler-share of each tier's fuel (NREL/US-NAICS split via resolve_bp_shares).
    Mirrors the boiler-fuel accumulation done in compute_blended_wef_eta_us(),
    but expressed as USEFUL heat (i.e. post boiler-efficiency and steam-
    distribution loss) rather than raw fuel. Used to (a) gate the US breakeven
    on *any* tier's boiler heat rather than Low only, and (b) size the
    boiler-replacement capacity_kw / useful-heat input fed to the NG- and
    electrode-boiler LCOH calculations, so LCOH also reflects all the boiler
    fuel across tiers (e.g. a Medium-tier industrial steam boiler with zero
    Low-tier heat), not just Low-tier boiler fuel.
    """
    naics_us = str(row.get("naics_str", "")).split(".")[0].strip()
    total_boiler_heat_pj = 0.0
    for tier in ("Low", "Medium", "High"):
        bp = resolve_bp_shares(naics_us, tier)
        boiler_share = bp["Boiler_Share"]
        for fuel in TEMP_FUELS:
            qty = float(row.get(f"{fuel}_{tier}", 0.0) or 0.0)
            if qty <= 0: continue
            boiler_qty = qty * boiler_share
            if boiler_qty <= 0: continue
            total_boiler_heat_pj += boiler_qty * BOILER_EFFICIENCY.get(fuel, 0.70) * STEAM_DIST_EFF
    return total_boiler_heat_pj

def compute_total_boiler_heat_ca(row):
    """Useful BOILER heat (PJ), summed across Low/Medium/High tiers, for CA
    facilities. Mirrors the boiler-fuel accumulation in
    compute_blended_wef_eta_ca() (NRCan-first for unmatched, NREL for matched)
    but expressed as USEFUL heat. Used to (a) gate the CA breakeven on *any*
    tier's boiler heat rather than Low only, and (b) size the
    boiler-replacement capacity_kw / useful-heat input fed to the NG- and
    electrode-boiler LCOH calculations, so LCOH also reflects all the boiler
    fuel across tiers (e.g. a Medium-tier industrial steam boiler with zero
    Low-tier heat), not just Low-tier boiler fuel.
    """
    naics_ca = str(row.get(ca_naics_col, "")).split(".")[0].strip()
    naics_us = str(row.get("naics_str",   "")).split(".")[0].strip()
    is_matched = bool(row.get("is_us_matched", False))
    total_boiler_heat_pj = 0.0
    for tier in ("Low", "Medium", "High"):
        for fuel in TEMP_FUELS:
            qty = float(row.get(f"{fuel}_{tier}", 0.0) or 0.0)
            if qty <= 0: continue
            # Resolve bp per-fuel: NRCan lookup is keyed (naics, fuel, tier) so
            # each fuel gets its own boiler/process split; NREL (matched) has no
            # fuel dimension so resolve_bp_shares() is called once per (naics, tier).
            if is_matched:
                bp = resolve_bp_shares(naics_us, tier)
            else:
                bp = resolve_bp_shares_for_tier(naics_ca, naics_us, fuel, tier)
            boiler_qty = qty * bp["Boiler_Share"]
            if boiler_qty <= 0: continue
            total_boiler_heat_pj += boiler_qty * BOILER_EFFICIENCY.get(fuel, 0.70) * STEAM_DIST_EFF
    return total_boiler_heat_pj

def compute_boiler_heat_by_fuel_us(row):
    """Per-fuel version of compute_total_boiler_heat_us(): useful BOILER
    heat (PJ), by TEMP_FUELS fuel, summed across Low/Medium/High tiers,
    using the boiler-share of each tier (NREL/US-NAICS split via
    resolve_bp_shares). Returns {fuel: useful_heat_pj}.

    Used so the NG-boiler LCOH/MAC "keep burning fossil fuel" baseline can
    be costed and efficiency-converted using the facility's REAL per-fuel
    mix (see calculate_ng_boiler_lcoh_cad() in
    03b_us_proxy_model_pricing_execution_stage2.py and compute_facility_mac()
    in 07_electrification_and_mac_stage7_8.py), instead of assuming every
    facility's baseline fuel is 100% Natural Gas. CAPEX/fixed O&M are
    unaffected by this — they still use the NG boiler cost curve for every
    facility regardless of actual fuel mix (see README "Known limitations"),
    since no per-fuel boiler CAPEX curve exists for this pipeline's other
    8 TEMP_FUELS buckets.
    """
    naics_us = str(row.get("naics_str", "")).split(".")[0].strip()
    out = {fuel: 0.0 for fuel in TEMP_FUELS}
    for tier in ("Low", "Medium", "High"):
        bp = resolve_bp_shares(naics_us, tier)
        boiler_share = bp["Boiler_Share"]
        for fuel in TEMP_FUELS:
            qty = float(row.get(f"{fuel}_{tier}", 0.0) or 0.0)
            if qty <= 0: continue
            boiler_qty = qty * boiler_share
            if boiler_qty <= 0: continue
            out[fuel] += boiler_qty * BOILER_EFFICIENCY.get(fuel, 0.70) * STEAM_DIST_EFF
    return out

def compute_boiler_heat_by_fuel_ca(row):
    """Per-fuel version of compute_total_boiler_heat_ca() — see
    compute_boiler_heat_by_fuel_us() docstring for why this exists.
    Returns {fuel: useful_heat_pj}."""
    naics_ca = str(row.get(ca_naics_col, "")).split(".")[0].strip()
    naics_us = str(row.get("naics_str",   "")).split(".")[0].strip()
    is_matched = bool(row.get("is_us_matched", False))
    out = {fuel: 0.0 for fuel in TEMP_FUELS}
    for tier in ("Low", "Medium", "High"):
        for fuel in TEMP_FUELS:
            qty = float(row.get(f"{fuel}_{tier}", 0.0) or 0.0)
            if qty <= 0: continue
            # Resolve bp per-fuel: NRCan lookup is keyed (naics, fuel, tier) so
            # each fuel gets its own boiler/process split; NREL (matched) has no
            # fuel dimension so resolve_bp_shares() is called once per (naics, tier).
            if is_matched:
                bp = resolve_bp_shares(naics_us, tier)
            else:
                bp = resolve_bp_shares_for_tier(naics_ca, naics_us, fuel, tier)
            boiler_qty = qty * bp["Boiler_Share"]
            if boiler_qty <= 0: continue
            out[fuel] += boiler_qty * BOILER_EFFICIENCY.get(fuel, 0.70) * STEAM_DIST_EFF
    return out

def _lcoh_pv_components(capital_cost, fixed_om, variable_cost_yr, annual_heat_mmbtu,
                         tax_rate, lifetime=None, discount_rate=None):
    """Shared present-value engine behind every LCOH variant (NG/Electrode x
    USD/CAD). Decomposes total LCOH into three levelized ($/MMBtu) parts that
    sum EXACTLY to the original scalar LCOH:
      - capital   : upfront capital cost net of the PV of its MACRS tax
                    shield (the shield is a return on the capital investment,
                    so it's netted against capital rather than treated as a
                    fourth item)
      - fixed_om  : levelized annual fixed O&M (maint_frac of capital cost;
                    does not vary with fuel/electricity throughput)
      - variable  : levelized annual fuel or electricity cost (this is the
                    cost that scales with energy output, i.e. the "variable"
                    O&M/fuel component; the model has no separate
                    per-MMBtu variable-O&M rate distinct from fuel cost, so
                    fuel/electricity cost IS the variable component here)
    capital + fixed_om + variable == the total returned by the corresponding
    calculate_*_lcoh_* functions.

    lifetime/discount_rate default to the CURRENT value of LIFETIME/
    DISCOUNT_RATE, resolved inside the function body rather than as literal
    default-argument values -- Python evaluates a `def f(x=SOME_GLOBAL):`
    default exactly once, at definition time, so a literal default would
    freeze in whatever LIFETIME/DISCOUNT_RATE were at import and silently
    ignore any later change to those globals (e.g. a sensitivity sweep that
    mutates DISCOUNT_RATE before calling one of the calculate_*_lcoh_*
    wrappers below without passing discount_rate explicitly, as all of
    them currently do).
    """
    if lifetime is None:
        lifetime = LIFETIME
    if discount_rate is None:
        discount_rate = DISCOUNT_RATE
    if annual_heat_mmbtu <= 0:
        return np.nan, np.nan, np.nan
    pv_heat = pv_fixed_om = pv_variable = pv_tax_shield = 0.0
    for year in range(1, lifetime + 1):
        disc = (1 + discount_rate) ** year
        pv_tax_shield += (capital_cost * _depreciation(year) * tax_rate) / disc
        pv_fixed_om   += fixed_om / disc
        pv_variable   += variable_cost_yr / disc
        pv_heat       += annual_heat_mmbtu / disc
    if pv_heat == 0:
        return np.nan, np.nan, np.nan
    capital_component = (capital_cost - pv_tax_shield) / pv_heat
    return capital_component, pv_fixed_om / pv_heat, pv_variable / pv_heat

def calculate_ng_boiler_lcoh_usd(boiler_heat_by_fuel, capacity_kw, price_fn):
    """Return NG-boiler-CAPEX-curve LCOH in 2025 USD/MMBtu.

    *boiler_heat_by_fuel*: {fuel: useful_heat_pj}, CA-bucket TEMP_FUELS
    names (e.g. from compute_boiler_heat_by_fuel_us()) — the facility's
    ACTUAL boiler-share fuel mix, not a 100%-Natural-Gas assumption. A
    plain float is also accepted as a shortcut, treated as 100% Natural
    Gas. Each fuel's own useful-heat share is converted back
    to fuel-input PJ using that SAME fuel's own BOILER_EFFICIENCY (+
    STEAM_DIST_EFF), then priced via *price_fn(fuel) -> USD/MMBtu* (e.g.
    functools.partial(get_us_ca_bucket_fuel_price, state_raw=..., scenario=...,
    year=...), 03b_us_proxy_model_pricing_execution_stage2.py).

    CAPEX/fixed O&M are UNCHANGED regardless of fuel mix — still the NG
    boiler cost curve (NG_BOILER_PARAMS_USD) for every facility, since no
    per-fuel boiler CAPEX curve exists in this pipeline for the other 8
    TEMP_FUELS buckets (see README "Known limitations").
    """
    if isinstance(boiler_heat_by_fuel, dict):
        boiler_heat_by_fuel = {f: v for f, v in boiler_heat_by_fuel.items() if v}
    else:
        boiler_heat_by_fuel = {"Natural Gas": float(boiler_heat_by_fuel or 0.0)}
    total_heat_pj = sum(boiler_heat_by_fuel.values())
    if total_heat_pj <= 0 or capacity_kw <= 0: return np.nan
    capital_cost, fixed_om = _scale_cost(NG_BOILER_PARAMS_USD, capacity_kw)
    fuel_cost_yr = 0.0
    for fuel, heat_pj in boiler_heat_by_fuel.items():
        if heat_pj <= 0: continue
        eff = BOILER_EFFICIENCY.get(fuel, 0.70)
        fuel_burned_pj = heat_pj / (eff * STEAM_DIST_EFF)
        fuel_cost_yr += fuel_burned_pj * PJ_TO_MMBTU * price_fn(fuel)
    annual_heat_mmbtu = total_heat_pj * PJ_TO_MMBTU
    cap, fom, var = _lcoh_pv_components(capital_cost, fixed_om, fuel_cost_yr,
                                         annual_heat_mmbtu, US_FEDERAL_TAX)
    return np.nan if np.isnan(cap) else cap + fom + var

def calculate_ng_boiler_lcoh_usd_components(boiler_heat_by_fuel, capacity_kw, price_fn):
    """Same inputs as calculate_ng_boiler_lcoh_usd(), but returns the
    (capital, fixed_om, variable) levelized $/MMBtu breakdown instead of the
    single total."""
    if isinstance(boiler_heat_by_fuel, dict):
        boiler_heat_by_fuel = {f: v for f, v in boiler_heat_by_fuel.items() if v}
    else:
        boiler_heat_by_fuel = {"Natural Gas": float(boiler_heat_by_fuel or 0.0)}
    total_heat_pj = sum(boiler_heat_by_fuel.values())
    if total_heat_pj <= 0 or capacity_kw <= 0: return np.nan, np.nan, np.nan
    capital_cost, fixed_om = _scale_cost(NG_BOILER_PARAMS_USD, capacity_kw)
    fuel_cost_yr = 0.0
    for fuel, heat_pj in boiler_heat_by_fuel.items():
        if heat_pj <= 0: continue
        eff = BOILER_EFFICIENCY.get(fuel, 0.70)
        fuel_burned_pj = heat_pj / (eff * STEAM_DIST_EFF)
        fuel_cost_yr += fuel_burned_pj * PJ_TO_MMBTU * price_fn(fuel)
    annual_heat_mmbtu = total_heat_pj * PJ_TO_MMBTU
    return _lcoh_pv_components(capital_cost, fixed_om, fuel_cost_yr,
                                annual_heat_mmbtu, US_FEDERAL_TAX)

def calculate_electrode_boiler_lcoh_usd(useful_heat_pj, capacity_kw, elec_price_usd_kwh):
    if useful_heat_pj <= 0 or capacity_kw <= 0: return np.nan
    capital_cost, fixed_om = _scale_cost(ELECTRODE_BOILER_PARAMS_USD, capacity_kw)
    # Apply STEAM_DIST_EFF symmetrically with the NG boiler calc — both
    # technologies feed the same downstream steam distribution network, so
    # the distribution loss should not be NG-only.
    elec_needed_pj = useful_heat_pj / (ELECTRODE_EFF * STEAM_DIST_EFF)
    elec_kwh_yr = elec_needed_pj * 1e15 / 3.6e6
    elec_cost_yr = elec_kwh_yr * elec_price_usd_kwh
    annual_heat_mmbtu = useful_heat_pj * PJ_TO_MMBTU
    cap, fom, var = _lcoh_pv_components(capital_cost, fixed_om, elec_cost_yr,
                                         annual_heat_mmbtu, US_FEDERAL_TAX)
    return np.nan if np.isnan(cap) else cap + fom + var

def calculate_electrode_boiler_lcoh_usd_components(useful_heat_pj, capacity_kw, elec_price_usd_kwh):
    """Same inputs as calculate_electrode_boiler_lcoh_usd(), but returns the
    (capital, fixed_om, variable) levelized $/MMBtu breakdown instead of the
    single total."""
    if useful_heat_pj <= 0 or capacity_kw <= 0: return np.nan, np.nan, np.nan
    capital_cost, fixed_om = _scale_cost(ELECTRODE_BOILER_PARAMS_USD, capacity_kw)
    # Apply STEAM_DIST_EFF symmetrically with the NG boiler calc.
    elec_needed_pj = useful_heat_pj / (ELECTRODE_EFF * STEAM_DIST_EFF)
    elec_kwh_yr = elec_needed_pj * 1e15 / 3.6e6
    elec_cost_yr = elec_kwh_yr * elec_price_usd_kwh
    annual_heat_mmbtu = useful_heat_pj * PJ_TO_MMBTU
    return _lcoh_pv_components(capital_cost, fixed_om, elec_cost_yr,
                                annual_heat_mmbtu, US_FEDERAL_TAX)

# Raw AEO 2026 values (2025 $/MMBtu) — indexed by (scenario, fuel)
# CA-bucket fuels (used for Canada and as fallback)
_AEO_PRICES = {
    # Natural Gas — US EIA AEO 2026, Table 3 "Energy Prices by Sector and
    # Source", Industrial sector (2025 $/MMBtu), rows Counterfactual
    # Baseline case / High Zero-Carbon Technology Cost / Low Zero-Carbon
    # Technology Cost — extracted directly from
    # Table_3__Energy_Prices_by_Sector_and_Source.csv (id=3-AEO2026, cases
    # cb2026~highZTC~lowZTC). This is the INDUSTRIAL-sector delivered price
    # (not the Table 1 Henry Hub wholesale spot price) —
    # get_ca_fuel_price() (03b) only ever uses the RATIO between two years
    # of this series, never its absolute level (the level comes from
    # CER's own CA_YEAR-observed price instead), but Industrial-sector
    # data is still the more representative growth-path proxy of the two.
    ("Current",  "Natural Gas"): {2025: 4.508592, 2030: 5.414052, 2035: 5.829028, 2040: 6.009308, 2045: 5.685559, 2050: 5.404281},
    ("High_ZTC", "Natural Gas"): {2025: 4.507213, 2030: 5.308342, 2035: 6.036749, 2040: 6.080179, 2045: 5.787241, 2050: 5.440534},
    ("Net_Zero", "Natural Gas"): {2025: 4.501409, 2030: 5.35183,  2035: 5.758893, 2040: 5.760058, 2045: 5.226717, 2050: 5.054233},
    # Distillate Fuel Oil (Industrial) -> "Diesel Fuel Oil, Light Fuel Oil
    # and Kerosene". Same source/table as Natural Gas above.
    ("Current",  "Diesel Fuel Oil, Light Fuel Oil and Kerosene"): {2025: 26.29607,  2030: 21.709492, 2035: 21.241459, 2040: 22.850128, 2045: 23.93384,  2050: 25.101967},
    ("High_ZTC", "Diesel Fuel Oil, Light Fuel Oil and Kerosene"): {2025: 26.296068, 2030: 21.729866, 2035: 21.320538, 2040: 22.871113, 2045: 23.777708, 2050: 25.149437},
    ("Net_Zero", "Diesel Fuel Oil, Light Fuel Oil and Kerosene"): {2025: 26.296091, 2030: 21.74091,  2035: 21.27146,  2040: 22.804089, 2045: 23.795856, 2050: 25.072849},
    # Residual Fuel Oil (Industrial) -> "Heavy Fuel Oil". Same source/table
    # as Natural Gas above.
    ("Current",  "Heavy Fuel Oil"): {2025: 8.660579, 2030: 12.070453, 2035: 13.737623, 2040: 14.656432, 2045: 15.629511, 2050: 16.626959},
    ("High_ZTC", "Heavy Fuel Oil"): {2025: 8.660596, 2030: 12.08116,  2035: 13.770349, 2040: 14.675029, 2045: 15.539912, 2050: 16.601591},
    ("Net_Zero", "Heavy Fuel Oil"): {2025: 8.6605,   2030: 12.093631, 2035: 13.759676, 2040: 14.691369, 2045: 15.611828, 2050: 16.662466},
    # "Other Industrial Coal" (Industrial) -> "Coal". Same source/table as
    # Natural Gas above. Table 3 also has a separate "Metallurgical Coal"
    # (Industrial) row — chose "Other Industrial Coal" instead as the
    # TEMP_FUELS "Coal" bucket's proxy since it's the more general
    # industrial-process-heat coal price, not narrowly tied to steelmaking
    # coking coal the way Metallurgical Coal is (this pipeline's "Coal"
    # bucket spans multiple subsectors, not just Iron & Steel).
    ("Current",  "Coal"): {2025: 3.98497,  2030: 3.726561, 2035: 3.66431,  2040: 3.674198, 2045: 3.649496, 2050: 3.64312},
    ("High_ZTC", "Coal"): {2025: 3.993855, 2030: 3.738297, 2035: 3.669431, 2040: 3.672218, 2045: 3.646752, 2050: 3.639892},
    ("Net_Zero", "Coal"): {2025: 3.985502, 2030: 3.737411, 2035: 3.663044, 2040: 3.665066, 2045: 3.642888, 2050: 3.635128},
    # Electricity (Industrial). Same source/table as Natural Gas above —
    # the industrial-specific rate, distinct from an economy-wide
    # (residential+commercial+industrial+transportation blended) price,
    # is the more representative growth path for this pipeline's purposes.
    ("Current",  "Electricity"): {2025: 26.596338, 2030: 25.50617,  2035: 26.701748, 2040: 27.417515, 2045: 27.129839, 2050: 26.978006},
    ("High_ZTC", "Electricity"): {2025: 26.636656, 2030: 25.172838, 2035: 27.05744,  2040: 27.578947, 2045: 27.484316, 2050: 27.085876},
    ("Net_Zero", "Electricity"): {2025: 26.638134, 2030: 25.187054, 2035: 26.099073, 2040: 26.231035, 2045: 25.732645, 2050: 25.364281},
    # Propane (Industrial) -> "LPG and Gas Plant NGL". Same source/table as
    # Natural Gas above; Table 3 covers this fuel directly (see
    # _AEO_FALLBACK_FUELS below for fuels that instead ride the Natural
    # Gas ratio as a fallback proxy).
    ("Current",  "LPG and Gas Plant NGL"): {2025: 12.80323,  2030: 14.007839, 2035: 16.127661, 2040: 17.480053, 2045: 17.877142, 2050: 18.242176},
    ("High_ZTC", "LPG and Gas Plant NGL"): {2025: 12.803273, 2030: 13.869077, 2035: 16.53285,  2040: 17.535299, 2045: 17.860205, 2050: 18.216896},
    ("Net_Zero", "LPG and Gas Plant NGL"): {2025: 12.804653, 2030: 13.945072, 2035: 16.164946, 2040: 17.14584,  2045: 17.31987,  2050: 17.891138},
}

# Fuels with no Table 3 Industrial-sector row of their own inherit Natural
# Gas escalation. Table 3 has no Industrial entry for Still Gas, Petroleum
# Coke, Coke Oven Gas, Wood Waste/Pulping Liquor, or any other-fuel
# catch-all — these are unusual industrial byproduct/waste fuels AEO
# doesn't track as their own commodity, so Natural Gas remains their best
# available AEO proxy.
_AEO_FALLBACK_FUELS = [
    "Still Gas and Petroleum Coke",
    "Coke and Coke Oven Gas",
    "Wood Waste and Pulping Liquor",
    "Other2",
]
for _sc in ["Current", "Net_Zero", "High_ZTC"]:
    for _fuel in _AEO_FALLBACK_FUELS:
        _AEO_PRICES[(_sc, _fuel)] = dict(_AEO_PRICES[(_sc, "Natural Gas")])

# ── AEO 2026 granular US fuel prices (2025 $/MMBtu) ─────────────────────────
# Columns: 2025, 2030, 2035, 2040, 2045, 2050
# Used for US-native LCOH and MAC analyses ONLY (not CA analysis).
# These are absolute prices; ratio-based escalation is derived from them below.
# AEO fuel → maps to one or more EPA_EF_KG_MMBTU / US_FUEL_TO_CA granular names
_AEO_US_GRANULAR_PRICES = {
    # Propane  → "Propane", "Propane Gas", "Liquefied petroleum gases (LPG)"
    ("Current",  "Propane"): {2025: 12.80323,  2030: 14.007839, 2035: 16.127661, 2040: 17.480053, 2045: 17.877142, 2050: 18.242176},
    ("Net_Zero", "Propane"): {2025: 12.804653, 2030: 13.945072, 2035: 16.164946, 2040: 17.14584,  2045: 17.31987,  2050: 17.891138},
    # Motor Gasoline → "Motor Gasoline", "Aviation Gasoline"
    ("Current",  "Motor Gasoline"): {2025: 27.046648, 2030: 24.081358, 2035: 23.016747, 2040: 20.726614, 2045: 20.804714, 2050: 20.852392},
    ("Net_Zero", "Motor Gasoline"): {2025: 27.046648, 2030: 24.079617, 2035: 23.10302,  2040: 20.716787, 2045: 20.768074, 2050: 20.94862},
    # Distillate Fuel Oil → "Distillate Fuel Oil No. 1/2/4", "Kerosene", "Diesel Fuel Oil", "Kerosene-Type Jet Fuel"
    ("Current",  "Distillate Fuel Oil"): {2025: 26.29607,  2030: 21.709492, 2035: 21.241459, 2040: 22.850128, 2045: 23.93384,  2050: 25.101967},
    ("Net_Zero", "Distillate Fuel Oil"): {2025: 26.296091, 2030: 21.74091,  2035: 21.27146,  2040: 22.804089, 2045: 23.795856, 2050: 25.072849},
    # Residual Fuel Oil → "Residual Fuel Oil No. 5/6", "Heavy Gas Oils", "Crude Oil", "Other Oil (>401 deg F)", "Used Oil", "Lubricants", "Unfinished Oils"
    ("Current",  "Residual Fuel Oil"): {2025: 8.660579, 2030: 12.070453, 2035: 13.737623, 2040: 14.656432, 2045: 15.629511, 2050: 16.626959},
    ("Net_Zero", "Residual Fuel Oil"): {2025: 8.6605,   2030: 12.093631, 2035: 13.759676, 2040: 14.691369, 2045: 15.611828, 2050: 16.662466},
    # Asphalt and Road Oil → "Asphalt and Road Oil"
    ("Current",  "Asphalt and Road Oil"): {2025: 9.07593,  2030: 8.80879,  2035: 8.880961, 2040: 9.27175,  2045: 9.708154, 2050: 10.299854},
    ("Net_Zero", "Asphalt and Road Oil"): {2025: 9.075931, 2030: 8.818054, 2035: 8.906605, 2040: 9.330753, 2045: 9.96952,  2050: 10.264105},
    # Natural Gas → all natural gas / gaseous fuel variants
    ("Current",  "Natural Gas (AEO)"): {2025: 4.511715, 2030: 5.431238, 2035: 5.836858, 2040: 6.033617, 2045: 5.727793, 2050: 5.460365},
    ("Net_Zero", "Natural Gas (AEO)"): {2025: 4.505329, 2030: 5.370197, 2035: 5.765159, 2040: 5.785124, 2045: 5.267474, 2050: 5.092872},
    # Hydrogen → "Hydrogen" (not in standard TEMP_FUELS bucket; used for reference)
    ("Current",  "Hydrogen"): {2025: 11.561346, 2030: 12.840803, 2035: 13.321953, 2040: 13.427216, 2045: 12.976463, 2050: 12.566339},
    ("Net_Zero", "Hydrogen"): {2025: 11.612015, 2030: 12.624611, 2035: 13.233336, 2040: 13.079821, 2045: 12.351682, 2050: 12.10515},
    # Metallurgical Coal → "Coal Coke", "Coke", "Coke Oven Gas", "Blast Furnace Gas"
    ("Current",  "Metallurgical Coal"): {2025: 6.417372, 2030: 6.448687, 2035: 6.426475, 2040: 6.399161, 2045: 6.362021, 2050: 6.296271},
    ("Net_Zero", "Metallurgical Coal"): {2025: 6.417426, 2030: 6.441366, 2035: 6.424099, 2040: 6.375209, 2045: 6.328537, 2050: 6.276648},
    # Steam Coal → "Anthracite", "Bituminous", "Subbituminous", "Lignite", all Mixed coal
    ("Current",  "Steam Coal"): {2025: 3.98497,  2030: 3.726561, 2035: 3.66431,  2040: 3.674198, 2045: 3.649496, 2050: 3.64312},
    ("Net_Zero", "Steam Coal"): {2025: 3.985502, 2030: 3.737411, 2035: 3.663044, 2040: 3.665066, 2045: 3.642888, 2050: 3.635128},
    # Electricity
    ("Current",  "Electricity (AEO)"): {2025: 26.596338, 2030: 25.50617,  2035: 26.701748, 2040: 27.417515, 2045: 27.129839, 2050: 26.978006},
    ("Net_Zero", "Electricity (AEO)"): {2025: 26.638134, 2030: 25.187054, 2035: 26.099073, 2040: 26.231035, 2045: 25.732645, 2050: 25.364281},
}

# Mapping from granular EPA fuel names → AEO granular price key
# This enables get_us_fuel_price_ratio() and get_us_granular_fuel_price_mmbtu()
# (in 03b_us_proxy_model_pricing_execution_stage2.py) to look up the correct
# AEO price trajectory for each granular fuel used in the US-native analysis.
_US_GRANULAR_TO_AEO_KEY = {
    # Natural Gas variants → Natural Gas (AEO)
    "Natural Gas (Weighted U.S. Average)": "Natural Gas (AEO)",
    "Fuel Gas":                            "Natural Gas (AEO)",
    "Landfill Gas":                        "Natural Gas (AEO)",
    "Other Biomass Gases":                 "Natural Gas (AEO)",
    "Biogas (Captured methane)":           "Natural Gas (AEO)",
    # Propane / LPG variants → Propane
    "Propane":                             "Propane",
    "Propane Gas":                         "Propane",
    "Liquefied petroleum gases (LPG)":     "Propane",
    "Butane":                              "Propane",
    "Isobutane":                           "Propane",
    "Ethane":                              "Propane",
    "Pentanes Plus":                       "Propane",
    "Natural Gasoline":                    "Propane",
    # Motor Gasoline variants
    "Motor Gasoline":                      "Motor Gasoline",
    "Aviation Gasoline":                   "Motor Gasoline",
    "Naphtha (<401 deg F)":                "Motor Gasoline",
    "Special Naphtha":                     "Motor Gasoline",
    "Petrochemical Feedstocks":            "Motor Gasoline",
    "Ethylene":                            "Motor Gasoline",
    "Propylene":                           "Motor Gasoline",
    "Butylene":                            "Motor Gasoline",
    # Distillate / Diesel / Kerosene variants
    "Distillate Fuel Oil No. 1":           "Distillate Fuel Oil",
    "Distillate Fuel Oil No. 2":           "Distillate Fuel Oil",
    "Distillate Fuel Oil No. 4":           "Distillate Fuel Oil",
    "Diesel Fuel Oil":                     "Distillate Fuel Oil",
    "Kerosene":                            "Distillate Fuel Oil",
    "Kerosene-Type Jet Fuel":              "Distillate Fuel Oil",
    # Residual Fuel Oil / Heavy Oil variants
    "Residual Fuel Oil No. 5":             "Residual Fuel Oil",
    "Residual Fuel Oil No. 6":             "Residual Fuel Oil",
    "Heavy Gas Oils":                      "Residual Fuel Oil",
    "Crude Oil":                           "Residual Fuel Oil",
    "Other Oil (>401 deg F)":              "Residual Fuel Oil",
    "Used Oil":                            "Residual Fuel Oil",
    "Lubricants":                          "Residual Fuel Oil",
    "Unfinished Oils":                     "Residual Fuel Oil",
    # Asphalt and Road Oil
    "Asphalt and Road Oil":                "Asphalt and Road Oil",
    # Steam Coal (Anthracite, Bituminous, etc.)
    "Anthracite":                          "Steam Coal",
    "Bituminous":                          "Steam Coal",
    "Subbituminous":                       "Steam Coal",
    "Lignite":                             "Steam Coal",
    "Mixed (Commercial sector)":           "Steam Coal",
    "Mixed (Electric Power sector)":       "Steam Coal",
    "Mixed (Industrial coking)":           "Steam Coal",
    "Mixed (Industrial sector)":           "Steam Coal",
    # Metallurgical Coal / Coke variants
    "Coal Coke":                           "Metallurgical Coal",
    "Coke":                                "Metallurgical Coal",
    "Coke Oven Gas":                       "Metallurgical Coal",
    "Blast Furnace Gas":                   "Metallurgical Coal",
    "Petroleum Coke":                      "Metallurgical Coal",
    # Biomass / Other — inherit Natural Gas trajectory as best proxy
    "Agricultural Byproducts":             "Natural Gas (AEO)",
    "Peat":                                "Natural Gas (AEO)",
    "Solid Byproducts":                    "Natural Gas (AEO)",
    "Wood and Wood Residuals":             "Natural Gas (AEO)",
    "Wood and Wood Residuals (dry basis)": "Natural Gas (AEO)",
    "Kraft Pulping Liquor":                "Natural Gas (AEO)",
    "spent liquor solids":                 "Natural Gas (AEO)",
    "Municipal Solid Waste":               "Natural Gas (AEO)",
    "Plastics":                            "Natural Gas (AEO)",
    "Tires":                               "Natural Gas (AEO)",
    "Biodiesel":                           "Natural Gas (AEO)",
    "Biodiesel (100%)":                    "Natural Gas (AEO)",
    "Ethanol":                             "Natural Gas (AEO)",
    "Ethanol (100%)":                      "Natural Gas (AEO)",
    "Rendered Animal Fat":                 "Natural Gas (AEO)",
    "Vegetable Oil":                       "Natural Gas (AEO)",
}

# Build ratio tables for all granular AEO price keys (relative to 2025 base)
# The years available are 2025, 2030, 2035, 2040, 2045, 2050
AEO_US_GRANULAR_RATIO: dict = {}
for (_sc, _key), _yr_prices in _AEO_US_GRANULAR_PRICES.items():
    _base = _yr_prices[2025]
    AEO_US_GRANULAR_RATIO.setdefault(_sc, {}).setdefault(_key, {})
    for _yr, _p in _yr_prices.items():
        AEO_US_GRANULAR_RATIO[_sc][_key][_yr] = (_p / _base) if _base != 0 else 1.0