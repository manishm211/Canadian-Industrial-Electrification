#!/usr/bin/env python3
"""
run_archetypes.py -- run every ``archetype_*.py`` model from ISAL's archetypes
repo and export, for each one, the three CSVs documented in ISAL's *User
manual archetypes.ipynb* plus one sidecar:

    archetype_outputs/<archetype>/baseline_results_flows.csv
    archetype_outputs/<archetype>/baseline_results_units.csv
    archetype_outputs/<archetype>/baseline_results_utilites.csv      (sic: ISAL's spelling)
    archetype_outputs/<archetype>/baseline_results_unit_temps.csv    (sidecar, this repo)

WHY THE SIDECAR EXISTS
----------------------
``unit_recap_to_file()`` writes each flow's temperature from
``Flow.attributes['temperature']``. Most archetype files, however, set a steam
flow's temperature under the key ``'Temperature'`` (capital T), which the CSV
writer never reads, so the *_units.csv column shows the Flow() constructor
default of 25 degC for those flows (78 of the 132 steam/hot-water flows across
the 29 archetype_ files). Fuel/steam *demands* are correct in the CSVs; the
*temperatures* are only reliable on the live Python objects. This script
therefore reads temperatures from the objects (via extract_tiers.py) and
writes them to ``baseline_results_unit_temps.csv`` next to the three standard
CSVs, so everything downstream can be rebuilt from CSV files alone.

SCOPE
-----
Only the ``archetype_*.py`` files are run. ISAL's kraft/sulfite pulp, paper and
paperboard mill files, market_pulp_recycling.py, paper_forming.py and
paperboard_forming.py are deliberately NOT run: for Pulp & Paper NAICS
(322110/322121/322130) this pipeline keeps its NRCan/NREL-based approach.

USAGE
-----
    python run_archetypes.py --isal-dir /path/to/archetypes [--out archetype_outputs]

(or set ISAL_ARCHETYPES_DIR). ``--isal-dir`` is a clone of
https://github.com/Industrial-Sustainability-Analysis-Lab/archetypes (MIT).
Nothing from that repo is copied; only the numerical outputs are stored.

Three engine-level adaptations, none of which alters any model value:
  * ``archetypes_base.main()`` has no iteration cap; it is wrapped with one
    (the 29 archetype_ files all converge well inside it).
  * archetype_cane_sugar_manufacturing.py has an interactive ``breakpoint()``,
    neutralised so the run is unattended.
  * ``flows_to_file()`` raises on archetypes that add keys such as
    'Temperature'/'Pressure' to Flow.attributes; the flows CSV is written
    with the same columns but extras ignored.
"""
import argparse, builtins, contextlib, csv, glob, io, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import extract_tiers as et   # temperature heuristics + MANUAL_TEMP_OVERRIDES

FLOW_FIELDS = ['name', 'components', 'flow_type', 'temperature', 'pressure', 'composition',
               'origin', 'destination', 'mass_flow_rate', 'elec_flow_rate', 'heat_flow_rate',
               'combustion_energy_content', 'Set shear', 'In or out', 'Set calc']


def safe_flows_to_file(filename, flowlist):
    with open(filename + '_flows.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=FLOW_FIELDS, extrasaction='ignore')
        w.writeheader()
        for fl in flowlist:
            w.writerow(fl.attributes)


def unit_temperature_rows(fname, mod):
    """One row per unit: every temperature candidate plus the resolved value.
    Resolution = max(unit/coeff temperature, steam/hot-water inflow temperature),
    then MANUAL_TEMP_OVERRIDES where the archetype specifies none."""
    overrides = {u: (t, why) for (f, u), (t, why) in et.MANUAL_TEMP_OVERRIDES.items() if f == fname}
    rows = []
    for unit in mod.processunits:
        t_unit = et.unit_process_temp(unit)
        steam_real, steam_csv, gen_kj, gen_t = [], [], 0.0, []
        for fn in unit.input_flows:
            f = et.find_flow(mod.allflows, fn)
            if f is None:
                continue
            a = f.attributes
            if a['flow_type'] in ('Steam', 'Hot water'):
                t_real = et.get_flow_temp(a)                  # capital-'Temperature' aware
                if t_real is not None and t_real != 25:       # 25 == untouched Flow() default
                    steam_real.append(float(t_real))
                if a.get('temperature') is not None:
                    steam_csv.append(float(a['temperature']))  # what units.csv shows
        for fn in unit.output_flows:                          # steam raised INSIDE the process
            f = et.find_flow(mod.allflows, fn)
            if f is None:
                continue
            a = f.attributes
            if a['flow_type'] in ('Steam', 'Hot water'):
                gen_kj += abs(a.get('heat_flow_rate', 0) or 0)
                t = et.get_flow_temp(a)
                if t is not None:
                    gen_t.append(float(t))
        cands = ([float(t_unit)] if t_unit is not None else []) + steam_real
        t_res = max(cands) if cands else None
        source = ('unit/coefficient' if (t_unit is not None and (not steam_real or t_unit >= max(steam_real)))
                  else 'steam_inflow' if steam_real else 'none')
        if unit.name in overrides:
            t_res, source = float(overrides[unit.name][0]), 'MANUAL_OVERRIDE'
        rows.append({
            'unit': unit.name,
            'unit_or_coeff_temp_C': '' if t_unit is None else t_unit,
            'steam_inflow_temp_C_python': max(steam_real) if steam_real else '',
            'steam_inflow_temp_C_units_csv': max(steam_csv) if steam_csv else '',
            'resolved_temp_C': '' if t_res is None else t_res,
            'temp_source': source,
            'steam_generated_in_unit_kJ_hr': gen_kj,
            'steam_generated_temp_C': max(gen_t) if gen_t else '',
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--isal-dir', default=os.environ.get('ISAL_ARCHETYPES_DIR'),
                    help='clone of the ISAL archetypes repo')
    ap.add_argument('--out', default=os.path.join(HERE, 'archetype_outputs'))
    args = ap.parse_args()
    if not args.isal_dir:
        sys.exit('Provide --isal-dir (or ISAL_ARCHETYPES_DIR): a clone of the ISAL archetypes repo.')
    isal = os.path.abspath(args.isal_dir)
    sys.path.insert(0, os.path.join(isal, 'base'))
    sys.path.insert(0, os.path.join(isal, 'archetypes_list'))
    import archetypes_base as ab
    builtins.breakpoint = lambda *a, **k: None

    state = {}
    def capped_main(flowlist, unitlist, f_print=False, max_iter=800):
        it = 0
        while not ab.are_units_calced(unitlist) and it < max_iter:
            for u in unitlist:
                u.attach_available_flow(flowlist); u.calc(flowlist, unitlist)
            it += 1
        state['uncalced'] = [u.name for u in unitlist if not u.is_calc]
        return flowlist, unitlist
    ab.main = capped_main

    files = sorted(glob.glob(os.path.join(isal, 'archetypes_list', 'archetype_*.py')))
    os.makedirs(args.out, exist_ok=True)
    cwd0, bad = os.getcwd(), []
    for path in files:
        fname = os.path.basename(path)
        odir = os.path.join(os.path.abspath(args.out), fname[:-3])
        os.makedirs(odir, exist_ok=True)
        os.chdir(odir)   # some archetypes write their own CSV into the cwd
        g = {'__name__': '__archetype__'}
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                exec(compile(open(path, encoding='utf-8').read(), path, 'exec'), g)
            fl, ul = g['allflows'], g['processunits']
            safe_flows_to_file('baseline_results', fl)
            ab.unit_recap_to_file('baseline_results', fl, ul)
            ab.utilities_recap('baseline_results', fl, ul)
            class _M:  # minimal module-like view for the temperature helpers
                allflows, processunits = fl, ul
            rows = unit_temperature_rows(fname, _M)
            with open('baseline_results_unit_temps.csv', 'w', newline='') as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
            # remove any stray CSV the archetype itself wrote (we keep only the standard names)
            for stray in glob.glob('*.csv'):
                if not stray.startswith('baseline_results_'):
                    os.remove(stray)
            msg = f"OK   {fname:55s} {len(ul):3d} units"
            if state.get('uncalced'):
                msg += f"  UNCALCULATED: {state['uncalced']}"; bad.append(fname)
            print(msg)
        except Exception as e:
            print(f"ERR  {fname}: {e!r}"); bad.append(fname)
        finally:
            os.chdir(cwd0)
    print(f"\n{len(files)-len(bad)}/{len(files)} archetypes exported to {args.out}")
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
