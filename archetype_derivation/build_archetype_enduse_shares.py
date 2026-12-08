#!/usr/bin/env python3
"""
build_archetype_enduse_shares.py -- turn the CSVs written by run_archetypes.py
into the per-NAICS fuel end-use (Boiler / Process heat / CHP) x temperature-tier
(Low <200C / Medium 200-700C / High >700C) table that the pipeline uses in place
of NREL/MECS (and NRCan) for every archetype-covered NAICS.

INPUTS (all CSV, no ISAL code needed):
  archetype_outputs/<archetype>/baseline_results_utilites.csv   fuel & steam demand per unit
  archetype_outputs/<archetype>/baseline_results_unit_temps.csv temperatures (see run_archetypes.py)
  crosswalk.py                                                   archetype file -> NAICS

OUTPUTS:
  archetype_naics_shares.csv        one row per NAICS: Low/Medium/High/NonProcess fuel shares and
                                    Boiler_Share/Process_Share per tier -- read by 03a at run time
  archetype_enduse_temp_fuel.csv    tidy: naics x end_use x tier fuel kJ/hr (audit)
  archetype_unit_detail.csv         unit-level audit trail
  archetype_build_report.txt        CHP/boiler detection result, parameters, netting, caveats

METHOD
------
 * PROCESS HEAT (direct-fired): 'Heat demand (Fuel kJ)' of every unit, tiered by the unit's
   process temperature. This is fuel burned in that unit (dryers, kilns, reformers, fryers...).
 * BOILER: 'Heat demand (Steam kJ)' is heat DELIVERED by steam/hot water. The archetypes draw it
   from outside the model boundary (no archetype_ file contains a boiler unit, so the utilities
   CSV never records the fuel that makes it). It is converted to boiler fuel as
        steam_net / (BOILER_COMBUSTION_EFF * STEAM_DIST_EFF)
   STEAM_DIST_EFF = 0.80 is the 20 % steam-distribution loss; BOILER_COMBUSTION_EFF = 0.80
   (the pipeline's natural-gas boiler efficiency). Tiered by the steam supply temperature.
 * Steam raised INSIDE a process (waste-heat recovery, e.g. ammonia's Shift Converter) is netted
   off the boiler steam demand of consumers that can use it (steam T <= generated T) so the
   recovered heat is not also charged to a boiler.
 * CHP: a unit is CHP if it produces electricity/steam on site (utilities CSV 'Electricity
   produced', 'Heat produced') or its name says cogeneration/CHP/turbine. NONE of the 29
   archetype_ files does, so NonProcess (CHP) = 0 for every archetype NAICS -- and the NREL
   CHP share is NOT additionally removed for these NAICS (that would exclude CHP twice).
 * Archetypes of the same NAICS are summed in kJ/hr (energy-weighted, not a flat average).
"""
import argparse, glob, json, os, re, sys
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from crosswalk import CROSSWALK

STEAM_DIST_EFF = 0.80          # 20 % boiler-steam distribution loss (matches STEAM_DIST_EFF in 03a)
BOILER_COMBUSTION_EFF = 0.80   # = BOILER_EFFICIENCY["Natural Gas"] in 01_setup_constants_and_price_lookups.py
TIERS = ('Low', 'Medium', 'High')
CHP_NAME = re.compile(r'cogen|\bchp\b|combined heat|turbine|power gen|generator', re.I)
BOILER_NAME = re.compile(r'^(?!.*(wort|reboil)).*\b(boiler|steam generat|steam plant|steam system)\b', re.I)


def tier(t):
    if t is None or pd.isna(t):
        return None
    return 'Low' if t < 200 else ('Medium' if t <= 700 else 'High')


def naics_list(entry):
    return [entry] if isinstance(entry, tuple) else list(entry)


def build(out_dir, boiler_eff, dist_eff, net_internal_steam=False):
    outputs = os.path.join(HERE, 'archetype_outputs')
    rows, log = [], []
    for fname, entry in sorted(CROSSWALK.items()):
        if not fname.startswith('archetype_'):
            continue
        d = os.path.join(outputs, fname[:-3])
        if not os.path.isdir(d):
            raise SystemExit(f'missing {d} -- run run_archetypes.py first')
        u = pd.read_csv(os.path.join(d, 'baseline_results_utilites.csv'))
        t = pd.read_csv(os.path.join(d, 'baseline_results_unit_temps.csv'))
        m = u.merge(t, left_on='Unit name', right_on='unit', how='left')
        m = m.rename(columns={'Heat demand (Steam kJ)': 'steam_csv', 'Heat demand (Fuel kJ)': 'fuel',
                              'Electricity produced (kWh)': 'elec_prod', 'Heat produced (kJ)': 'heat_prod',
                              'Fuel produced (kJ)': 'fuel_prod'})
        # Fuel flows whose energy sits in heat_flow_rate while combustion_energy_content is 0 are
        # invisible to utilities_recap() (archetype_meat_byproducts 'Fuel (Cooking/Rendering)').
        fl = pd.read_csv(os.path.join(d, 'baseline_results_flows.csv'))
        fl = fl[(fl.flow_type == 'Fuel') & (fl.combustion_energy_content == 0) & (fl.heat_flow_rate.fillna(0) != 0) & fl.destination.notna()]
        m['fuel_from_heat_flow_rate'] = False
        for _, fr in fl.iterrows():
            idx = m.index[(m['Unit name'] == fr.destination) & (m.fuel == 0)]
            if len(idx):
                m.loc[idx, 'fuel'] = abs(float(fr.heat_flow_rate)); m.loc[idx, 'fuel_from_heat_flow_rate'] = True
                log.append(f"{fname}: fuel for '{fr.destination}' read from flows CSV heat_flow_rate (utilities CSV shows 0)")
        m['steam_csv'] = m['steam_csv'].clip(lower=0.0)   # condensate-typed outputs can drive a unit negative
        # ---- OPTIONAL: net internally generated steam against eligible consumers (pro rata).
        # Off by default: no archetype credits recovered heat against its own fuel/steam demand, and
        # the only candidate (ammonia 'Steam Out (Shift Converter)') is process water leaving as steam.
        # Use --net-internal-steam to see the sensitivity. ----
        m['steam_offset'] = 0.0
        gen = m[m.steam_generated_in_unit_kJ_hr > 0] if net_internal_steam else m.iloc[0:0]
        for _, g in gen.iterrows():
            tg = float(g.steam_generated_temp_C) if pd.notna(g.steam_generated_temp_C) else 0.0
            ts = m['steam_inflow_temp_C_python'].where(m['steam_inflow_temp_C_python'].notna(), m['resolved_temp_C'])
            elig = (m.steam_csv - m.steam_offset > 0) & (ts <= tg)
            pool = (m.steam_csv - m.steam_offset)[elig].sum()
            if pool > 0:
                take = min(float(g.steam_generated_in_unit_kJ_hr), pool)
                m.loc[elig, 'steam_offset'] += take * (m.steam_csv - m.steam_offset)[elig] / pool
        m['steam_net'] = m.steam_csv - m.steam_offset
        m['boiler_fuel'] = m.steam_net / (boiler_eff * dist_eff)
        m['steam_T'] = m['steam_inflow_temp_C_python'].where(m['steam_inflow_temp_C_python'].notna(), m['resolved_temp_C'])
        for _, r in m.iterrows():
            is_chp = (r.elec_prod > 0) or (r.heat_prod > 0) or (r.fuel_prod > 0) or bool(CHP_NAME.search(r['Unit name']))
            is_boiler = bool(BOILER_NAME.search(r['Unit name']))
            if is_chp or is_boiler:
                log.append(f"{fname}: unit '{r['Unit name']}' flagged {'CHP' if is_chp else 'boiler'}")
            if r.fuel > 0:
                eu = 'CHP' if is_chp else ('Boiler' if is_boiler else 'Process heat')
                rows.append(dict(archetype=fname, unit=r['Unit name'], end_use=eu, carrier='fuel',
                                 temp_C=r.resolved_temp_C, temp_source=r.temp_source, tier=tier(r.resolved_temp_C),
                                 delivered_kJ_hr=r.fuel, fuel_kJ_hr=r.fuel, fuel_from_heat_flow_rate=bool(r.fuel_from_heat_flow_rate)))
            if r.steam_csv > 0:
                rows.append(dict(archetype=fname, unit=r['Unit name'], end_use='Boiler', carrier='steam',
                                 temp_C=r.steam_T, temp_source='steam_inflow' if pd.notna(r.steam_inflow_temp_C_python) else r.temp_source,
                                 tier=tier(r.steam_T), delivered_kJ_hr=r.steam_net, fuel_kJ_hr=r.boiler_fuel,
                                 steam_csv_kJ_hr=r.steam_csv, steam_offset_kJ_hr=r.steam_offset))
    det = pd.DataFrame(rows)
    if det.tier.isna().any():
        raise SystemExit('units with energy but no temperature:\n' + det[det.tier.isna()].to_string())
    # ---- map to NAICS (an archetype may serve several NAICS; none currently do for archetype_ files) ----
    cw = {f: naics_list(e) for f, e in CROSSWALK.items() if f.startswith('archetype_')}
    det['naics'] = det.archetype.map(lambda f: cw[f][0][0])
    det['sector'] = det.archetype.map(lambda f: cw[f][0][1])
    long = det.groupby(['naics', 'sector', 'end_use', 'tier'], as_index=False)[['delivered_kJ_hr', 'fuel_kJ_hr']].sum()
    wide = []
    for naics, g in long.groupby('naics'):
        tot = g.fuel_kJ_hr.sum()
        if tot <= 0:
            print(f'WARNING: NAICS {naics} has no fuel/steam demand in its archetype CSVs; omitted (falls back to NREL/NRCan)'); continue
        rec = {'naics': naics, 'sector': g.sector.iloc[0],
               'archetypes': ';'.join(sorted(a[10:-3] for a in det[det.naics == naics].archetype.unique())),
               'total_fuel_kJ_hr': tot}
        for tr in TIERS:
            sub = g[(g.tier == tr) & (g.end_use != 'CHP')]
            rec[tr] = sub.fuel_kJ_hr.sum() / tot
        rec['NonProcess'] = g[g.end_use == 'CHP'].fuel_kJ_hr.sum() / tot
        for tr in TIERS:
            b = g[(g.tier == tr) & (g.end_use == 'Boiler')].fuel_kJ_hr.sum()
            p = g[(g.tier == tr) & (g.end_use == 'Process heat')].fuel_kJ_hr.sum()
            rec[f'Boiler_Share_{tr}'] = (b / (b + p)) if (b + p) > 0 else float('nan')
            rec[f'Process_Share_{tr}'] = (p / (b + p)) if (b + p) > 0 else float('nan')
        rec['Boiler_fuel_share_total'] = g[g.end_use == 'Boiler'].fuel_kJ_hr.sum() / tot
        wide.append(rec)
    wide = pd.DataFrame(wide).sort_values('naics')
    assert ((wide[list(TIERS)].sum(axis=1) + wide.NonProcess) - 1).abs().max() < 1e-9
    return det, long, wide, log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--boiler-eff', type=float, default=BOILER_COMBUSTION_EFF,
                    help='boiler combustion efficiency used to convert steam heat to fuel (1.0 = apply the 20%% distribution loss only)')
    ap.add_argument('--dist-eff', type=float, default=STEAM_DIST_EFF)
    ap.add_argument('--net-internal-steam', action='store_true', help='net steam raised inside a process against boiler steam demand (default: off)')
    a = ap.parse_args()
    det, long, wide, log = build(HERE, a.boiler_eff, a.dist_eff, a.net_internal_steam)
    det.round(6).to_csv(os.path.join(HERE, 'archetype_unit_detail.csv'), index=False)
    long.round(6).to_csv(os.path.join(HERE, 'archetype_enduse_temp_fuel.csv'), index=False)
    wide.round(6).to_csv(os.path.join(HERE, 'archetype_naics_shares.csv'), index=False)
    n_chp = (det.end_use == 'CHP').sum()
    with open(os.path.join(HERE, 'archetype_build_report.txt'), 'w') as f:
        f.write(f"archetype end-use / temperature build\n"
                f"  steam distribution efficiency : {a.dist_eff}  (20% loss)\n"
                f"  boiler combustion efficiency  : {a.boiler_eff}\n"
                f"  net internal steam            : {a.net_internal_steam}\n"
                f"  archetype files used          : {det.archetype.nunique()}  NAICS covered: {wide.shape[0]}\n"
                f"  notes / flagged units: {len(log)}\n")
        flagged = [l for l in log if 'flagged' in l]
        f.write(f"  CHP/boiler units detected (name or on-site production columns): {len(flagged)}\n")
        for l in log:
            f.write('    ' + l + '\n')
        f.write(f"  CHP fuel rows: {n_chp}  -> archetypes contain no CHP; NREL CHP share is applied on top in 03a\n"
                f"  fuel kJ/hr by end use: {det.groupby('end_use').fuel_kJ_hr.sum().round(0).to_dict()}\n"
                f"  steam heat netted against internal steam generation (kJ/hr): "
                f"{det.get('steam_offset_kJ_hr', pd.Series(dtype=float)).fillna(0).sum():,.0f}\n")
    print(open(os.path.join(HERE, 'archetype_build_report.txt')).read())
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
    print(wide[['naics', 'archetypes', 'Low', 'Medium', 'High', 'NonProcess', 'Boiler_fuel_share_total']].round(3).to_string(index=False))


if __name__ == '__main__':
    main()
