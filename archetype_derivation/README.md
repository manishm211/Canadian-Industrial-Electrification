# Archetype end-use and temperature derivation

Supplies the boiler / process-heat / CHP and Low / Medium / High temperature splits for the 28 NAICS covered by an
[ISAL archetype](https://github.com/Industrial-Sustainability-Analysis-Lab/archetypes) model (MIT licence; the models were
built for The 2035 Initiative's *The Clean Heat Climate Opportunity*). Only numerical results of running the models
are stored here; none of ISAL's code is copied.

## Reproducing the results

```bash
git clone https://github.com/Industrial-Sustainability-Analysis-Lab/archetypes
python run_archetypes.py --isal-dir ../archetypes      # writes archetype_outputs/<archetype>/*.csv
python build_archetype_enduse_shares.py                # writes the shares read by the pipeline
```

`run_archetypes.py` runs the 29 `archetype_*.py` files and, for each, writes ISAL's
`baseline_results_flows.csv`, `baseline_results_units.csv` and `baseline_results_utilites.csv`, plus
`baseline_results_unit_temps.csv` (temperatures from the Unit/Flow objects). ISAL's units CSV writes
`Flow.attributes['temperature']`, which is the 25 °C default for most steam flows (the real value is stored under
`'Temperature'`), so temperatures cannot be taken from that CSV alone. Two runner details do not change any model
value: the engine loop is capped at 800 iterations (all 29 files converge well inside it), and an interactive
`breakpoint()` in the cane-sugar file is disabled.

Which CSVs are read: the builder reads `baseline_results_utilites.csv` (fuel and steam demand),
`baseline_results_unit_temps.csv` (temperatures) and `baseline_results_flows.csv` (only to recover fuel flows whose energy is
stored in `heat_flow_rate`, which affects `archetype_meat_byproducts`). `baseline_results_units.csv` is exported for
completeness and auditing but is not read. The pipeline itself (`03a_...`) reads only `archetype_naics_shares.csv`, so you
never need ISAL's code or the CSVs to run `main.py`.

**Running an archetype by hand.** In ISAL's notebook, `flows_to_file()` raises
`ValueError: dict contains fields not in fieldnames: 'Temperature'` for archetypes that store a flow's temperature under
the key `'Temperature'` (for example `archetype_animal_slaughtering`). The error occurs on the first export line, so the
other two exports in the same cell never run. Use `run_archetypes.py`, which writes the flows CSV with extra keys ignored,
instead of calling the three export functions yourself; no edit to ISAL's files is needed.

`build_archetype_enduse_shares.py` writes:

| File | Content |
|---|---|
| `archetype_naics_shares.csv` | per NAICS: Low/Medium/High fuel shares, boiler vs. process share per tier (read by `03a_us_proxy_model_functions_stage2.py`) |
| `archetype_enduse_temp_fuel.csv` | NAICS x end use x tier fuel (kJ/hr) |
| `archetype_unit_detail.csv` | unit-level audit trail (fuel, steam, temperature, source of temperature) |
| `archetype_build_report.txt` | parameters, flagged units, totals |

## Method

| End use | Source | Conversion |
|---|---|---|
| Process heat (direct-fired) | `Heat demand (Fuel kJ)` | used as is (fuel burned in the unit) |
| Boiler | `Heat demand (Steam kJ)` (heat delivered by steam / hot water; negative values set to 0) | boiler fuel = steam / (0.80 boiler efficiency x 0.80 steam-distribution efficiency, a 20% distribution loss) |
| CHP | none | the archetypes contain no CHP or on-site generation |

- Tiers: Low < 200 °C, Medium 200-700 °C, High > 700 °C. Steam is tiered by its supply temperature; fuel by the unit's
  process temperature (the larger of the unit/coefficient temperature and any steam inflow temperature).
- Units with no temperature in the archetype use `MANUAL_TEMP_OVERRIDES` in `extract_tiers.py`
  (`MANUAL_OVERRIDE` in `archetype_unit_detail.csv`).
- Fuel flows that carry their energy in `heat_flow_rate` instead of `combustion_energy_content` are read from the flows CSV
  (`archetype_meat_byproducts`, rendering fuel).
- Archetypes of the same NAICS are summed in kJ/hr (`archetype_cornmeal_snacks_manufacturing` and `archetype_potatoe_snacks_manufacturing` both map to 311919).
- Steam raised inside a process is not netted against steam demand by default; `--net-internal-steam` does this.
  `--boiler-eff` and `--dist-eff` change the efficiencies.

## CHP

The archetypes are demand-side process models. None contains a CHP unit; the "heat/fuel/electricity produced"
columns of every `baseline_results_utilites.csv` are zero, and heat-recovery units only emit "Waste heat" flows.
The 2035 Initiative's report removes CHP on the supply side, by classifying GHGRP units and using the ORNL/DOE CHP
database. The pipeline therefore removes NREL/MECS's CHP share of each NAICS from the facility fuel first and applies the
archetype split to the remaining fuel (`ARCHETYPE_APPLY_NREL_CHP` in `03a_us_proxy_model_functions_stage2.py`).

## Scope

Only `archetype_*.py` files are used. ISAL's kraft/sulfite pulp, paper and paperboard mill files,
`market_pulp_recycling.py`, `paper_forming.py` and `paperboard_forming.py` are not used, so NAICS 322110, 322121 and
322130 use the NRCan/NREL path. NAICS 322291 (sanitary paper products, 2 Canadian facilities) comes from
`archetype_sanitary_product_manufacturing.py` and is used. `crosswalk.py` lists the archetype-to-NAICS mapping.
