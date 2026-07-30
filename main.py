"""
main.py — Canada/US Industrial Heat Decarbonization Pipeline
=============================================================

Single entry point for the full analysis. Run with:

    python main.py

This executes all 12 pipeline stages in order, from raw data loading
through final figures and the output manifest. Each stage script can
also be run independently (it will auto-chain through its predecessors);
this file simply runs all of them in sequence from one place.

Stages
------
  Stage 0        Load Canadian GHGRP stationary-combustion data
  Stage 1a       Load US EPA GHGRP
  Stage 1b/1c    CHP identification + GHG scope decisions
  Stage 1d       "Other" emissions disentanglement (US EPA EFs)
  Stage 2        US-proxy NREL temperature split + breakeven (CA facilities)
  Stage 3a–3c    Canada-only allocation (provincial workbooks, NREL, 3c post-hoc)
  Stage 3d       Scenario/year LCOH columns (real 2025 CAD)
  Stage 4        Merge US-proxy + CA-only results
  Stage 4b       Province × sector × fuel reconciliation report
  Stage 5        LCOH figures (combined dataset)
  Stage 6        Fossil-fuel baseline figures
  Stage 7        Electrification potential
  Stage 8        Marginal abatement cost (MAC) curves
  Stage 9        Load-profile integration (NREL heat load shapes)
  Stage 10       US-native facility analysis
  Stage 11       Canada vs. US comparison figures
  Stage 12       Electricity-increase bubble maps + output manifest

Files
-----
  01_setup_constants_and_price_lookups.py
  02_data_loading_and_ca_us_matching.py
  03a_us_proxy_model_functions_stage2.py
  03b_us_proxy_model_pricing_execution_stage2.py
  04_canada_only_model_stage3.py
  05_merge_reconciliation_shared_constants.py
  06_lcoh_and_fossil_fuel_figures_stage5_6.py
  07_electrification_and_mac_stage7_8.py
  08a_load_profile_setup_naics_matching_stage9.py
  08b_load_profile_peak_demand_output_stage9.py
  09_us_native_and_comparison_stage10_11.py
  10_bubble_maps_and_output_manifest_stage12.py
"""

import sys
import time
import pathlib

# ── Stage file order ──────────────────────────────────────────────────────────
PIPELINE = [
    ("01_setup_constants_and_price_lookups.py",         "Setup — constants, price lookups, scope"),
    ("02_data_loading_and_ca_us_matching.py",           "Stages 0–1d — data loading & CA/US matching"),
    ("03a_us_proxy_model_functions_stage2.py",          "Stage 2 — US-proxy model functions"),
    ("03b_us_proxy_model_pricing_execution_stage2.py",  "Stage 2 — US-proxy pricing & execution"),
    ("04_canada_only_model_stage3.py",                  "Stage 3 — Canada-only model (a/b/c)"),
    ("05_merge_reconciliation_shared_constants.py",     "Stages 3d/4/4b — merge & reconciliation"),
    ("06_lcoh_and_fossil_fuel_figures_stage5_6.py",     "Stages 5/6 — LCOH & fossil-fuel figures"),
    ("07_electrification_and_mac_stage7_8.py",          "Stages 7/8 — electrification & MAC"),
    ("08a_load_profile_setup_naics_matching_stage9.py", "Stage 9a — load-profile setup & NAICS matching"),
    ("08b_load_profile_peak_demand_output_stage9.py",   "Stage 9b — peak demand & output"),
    ("09_us_native_and_comparison_stage10_11.py",       "Stages 10/11 — US-native & comparison"),
    ("10_bubble_maps_and_output_manifest_stage12.py",   "Stage 12 — bubble maps & output manifest"),
]

# ── Helpers ───────────────────────────────────────────────────────────────────
_WIDTH = 70
_ROOT  = pathlib.Path(__file__).resolve().parent


def _banner(text: str, char: str = "═") -> None:
    print(f"\n{char * _WIDTH}")
    print(f"  {text}")
    print(f"{char * _WIDTH}")


def _check_files() -> None:
    """Abort early with a clear message if any stage file is missing."""
    missing = [f for f, _ in PIPELINE if not (_ROOT / f).exists()]
    if missing:
        print("ERROR — the following pipeline stage files are missing:")
        for f in missing:
            print(f"  {f}")
        print(f"\nAll stage files must be in the same directory as main.py:\n  {_ROOT}")
        sys.exit(1)


def _fmt_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    m, s = divmod(int(seconds), 60)
    return f"{m}m {s:02d}s"


# ── Main ──────────────────────────────────────────────────────────────────────
def main() -> None:
    _banner("Canada/US Industrial Heat Electrification Pipeline", char="═")
    print(f"  Root directory : {_ROOT}")
    print(f"  Stage files    : {len(PIPELINE)}")

    _check_files()

    # The pipeline accumulates state in a SINGLE shared namespace dict that is
    # reused, in place, across all 12 stages via exec() — not runpy.run_path().
    #
    # This matters for correctness, not just style: runpy.run_path() builds a
    # brand-new globals dict for every stage (only pre-populated/copied from
    # the previous one). A function defined in an early stage keeps a
    # permanent reference to *that stage's own* dict as its __globals__. If a
    # later stage calls that function, and the function looks up a name that
    # is only assigned for the first time in that later stage (a legitimate,
    # correct forward reference in the original single-file script — Python
    # only resolves function globals at call time, not definition time), the
    # lookup would fail with a NameError, because it would be checking a
    # different dict than the one the later stage populated.
    # (Concretely: resolve_bp_shares_for_tier() is defined in Stage 2 but
    # reads can_bp_lookup, which isn't built until Stage 3 — this only works
    # if both stages share the same namespace object.)
    #
    # Using exec(code, pipeline_ns) for every stage, with the *same*
    # pipeline_ns object throughout, makes every function's __globals__ point
    # to this one dict, so later stages' names are visible to earlier-defined
    # functions exactly as they would be in the original monolithic script.
    pipeline_ns: dict = {"__name__": "__pipeline__", "__builtins__": __builtins__}

    pipeline_start = time.perf_counter()
    timings: list[tuple[str, float]] = []

    for i, (filename, description) in enumerate(PIPELINE, start=1):
        _banner(f"[{i}/{len(PIPELINE)}]  {description}")
        stage_path = _ROOT / filename
        t0 = time.perf_counter()

        try:
            source = stage_path.read_text(encoding="utf-8")
            code = compile(source, str(stage_path), "exec")
            # __file__ must be set explicitly — exec() does not populate it
            # automatically the way running a script normally does, and each
            # stage's AUTO-CHAIN preamble reads __file__ unconditionally
            # (to locate its own directory) before it even checks whether
            # chaining is actually needed.
            pipeline_ns["__file__"] = str(stage_path)
            exec(code, pipeline_ns)
        except Exception as exc:
            print(f"\n{'!' * _WIDTH}")
            print(f"  PIPELINE FAILED at stage {i}: {filename}")
            print(f"  {type(exc).__name__}: {exc}")
            print(f"{'!' * _WIDTH}\n")
            raise

        elapsed = time.perf_counter() - t0
        timings.append((filename, elapsed))
        print(f"\n  ✓ {filename}  [{_fmt_duration(elapsed)}]")

    # ── Summary ───────────────────────────────────────────────────────────────
    total = time.perf_counter() - pipeline_start
    _banner("Pipeline complete", char="═")
    print(f"  Total runtime: {_fmt_duration(total)}\n")
    print("  Stage timings:")
    for fname, t in timings:
        print(f"    {fname:<55}  {_fmt_duration(t):>7}")
    print(f"\n  {'TOTAL':<55}  {_fmt_duration(total):>7}")
    _banner("All done", char="═")


if __name__ == "__main__":
    main()
