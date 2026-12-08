# Canadian Industrial Heat Electrification Analysis

Facility-level estimates of industrial boiler- and process-heat
demand, combined heat and power (CHP) demand, fuel use, and electrification
economics (levelized cost of heat (LCOH), breakeven grid intensity,
marginal abatement cost) for manufacturing facilities in Canada and the US.

The methodology is grounded in two published sources:
- Saad, D. M., Brandt, A. R., & Azevedo, I. M. L. (2026). *Facility-level
  estimates of demand for industrial process heat in California*.
  Environmental Research Letters, 21, 094023.
  https://doi.org/10.1088/1748-9326/ae65ac
- The 2035 Initiative, *The Clean Heat Climate Opportunity* report.
  https://www.2035initiative.com/reports/clean-manufacturing.pdf

This repository implements the analysis on facility-level Canadian GHGRP data,
matches Canadian facilities to US EPA GHGRP proxies where possible, and adds
LCOH, breakeven, marginal abatement cost (MAC), and load-profile analysis on
top of the underlying heat-demand estimates.

## What it does

For every in-scope facility (NAICS 31-33 manufacturing subsectors, including
pulp and paper, smelting and refining, chemicals, other manufacturing, iron
and steel, and cement) reporting to the Canadian or US GHG reporting programs,
the pipeline:

1. Allocates each facility's fuel use (9 fuels, provincial totals reconciled to
   NRCan), then splits it into CHP/non-process fuel and Low (<200°C) / Medium
   (200-700°C) / High (>700°C) process heat, and each tier into boiler and
   process-heat shares. The split uses, in priority order: ISAL's archetype
   process models for the 28 NAICS they cover (chemicals and food/beverage
   and sanitary-paper "Other Manufacturing"), then NRCan (unmatched Canadian
   facilities only), then NREL/MECS. CHP is always taken from NREL/MECS.
   See "End-use and temperature source" below.
2. Estimates the LCOH for a natural-gas boiler baseline vs. an electrode-
   boiler alternative, and the breakeven grid carbon intensity at which
   electrification emits lower greenhouse gas emissions (GHGs) than fossil
   fuel boilers.
3. Builds MAC curves for a phased electrification
   pathway: Stage 1 (Low-temperature heat in 2030) → Stage 2 (Low- and Medium
   -temperature heat in 2040) → Stage 3 (Low-, Medium-, and High-temperature
   heat in 2050), under both "Current Measures" (baseline) and "Global
   Net-Zero" (aggressive grid decarbonization) scenarios.
4. Produces load-profile and peak-electricity-demand estimates for grid
   planning purposes.
5. Produces a matching US-native analysis (US facilities analyzed on their
   own terms, not as a stand-in for Canadian facilities) for direct
   Canada-vs-US comparison.
6. Runs a scenario-bundle sensitivity analysis (Optimistic / Pessimistic,
   alongside the Current Measures and Global Net-Zero baselines already
   produced in step 3 — four bundles total). Optimistic pairs Current
   Measures' fuel-price trajectory (cheap, flat) with Global Net-Zero's
   grid-EF/GDP trajectory (cleaner grid, so every unit of heat electrified
   abates more), plus a 0.75x Medium/High-tier CAPEX scale and a 90%
   Medium/High-tier efficiency assumption — both cost and abatement pushing
   toward "electrification looks good" at once. Pessimistic is the mirror
   image: Global Net-Zero's fuel-price trajectory (expensive, rising) paired
   with Current Measures' grid-EF/GDP trajectory (dirtier grid, so
   electrification abates less), plus a 1.5x Medium/High-tier CAPEX scale
   and a 60% Medium/High-tier efficiency assumption. Both CAPEX/efficiency
   levers are scoped to Medium/High-tier technology only — Low-tier
   electrification tech (electrode boiler, resistance oven) is left at its
   baseline cost/efficiency in every bundle, since it's considered already
   commercially established. The discount rate is also left unchanged in
   every bundle, since its effect on MAC flips sign depending on whether
   electrification's opex is a net cost or a net saving in a given
   scenario/stage, so a single direction can't be labeled as consistently
   raising or lowering cost.
7. Runs a one-at-a-time (OAT) parameter sensitivity, per baseline scenario
   (Current Measures, Global Net-Zero): Medium/High-tier CAPEX and
   efficiency are each swept independently between the same bounds used in
   the bundles above, against that scenario's own unmodified MAC — isolating
   which single lever moves MAC the most, rather than the bundles'
   all-levers-at-once view.
8. Compares this pipeline's post-2023 fuel-price growth assumption against
   two independent price models — US EIA AEO 2026 and Canada Energy
   Regulator "Canada's Energy Future 2023" — to show how much that choice
   moves the pipeline's MAC and LCOH outputs, alongside the electricity-to-
   natural-gas price ratio each model implies.
9. Reports Canadian useful heat demand by temperature tier and, separately,
   by province and subsector (figure plus the
   `provincial_industrial_heat_by_subsector.xlsx` workbook).

## Getting started

Follow these steps in order to get the pipeline running from scratch.

### 0. Open a terminal

All the commands below are typed into a terminal. Pick whichever of the two options
below is easier for you - both work fine.

**Option A: Anaconda Prompt (recommended, handles Python + `geopandas`'s
non-Python dependencies)**

1. Download the Anaconda installer for your OS from
   https://www.anaconda.com/download (free, no account required to
   download - you can skip the sign-up form).
2. Run the installer with the default options.
3. Open **Anaconda Prompt**:
   - **Windows**: click the Start menu, type "Anaconda Prompt", and open it.
   - **macOS/Linux**: open a normal terminal - Anaconda adds `conda` to it
     automatically.
4. Create and activate a dedicated environment for this project (optional
   but recommended; keeps this project's packages separate from everything
   else):
   ```bash
   conda create -n canoe python=3.11
   conda activate canoe
   ```
   You'll need to run `conda activate canoe` again each time you open a new
   Anaconda Prompt to work on this project.

**Option B: Windows Command Prompt (cmd) - no extra download if you
already have Python and Git**

1. Click the Start menu, type "cmd" (or "Command Prompt"), and open it.
2. Check that Python and `pip` are available:
   ```bash
   python --version
   pip --version
   ```
   If either is not recognized, install Python from
   https://www.python.org/downloads/ - during setup, check the box labelled
   "Add python.exe to PATH" - then close and reopen Command Prompt.
3. Check that `git` is available:
   ```bash
   git --version
   ```
   If it's not recognized, install Git from https://git-scm.com/downloads
   (default options are fine), then close and reopen Command Prompt.
4. Note: with plain cmd, the `conda install` fallback mentioned in step 3
   below won't be available if `geopandas` fails to install via `pip` - if
   that happens, switch to Option A instead.

(macOS/Linux users can use the built-in Terminal app the same way as
Command Prompt - Python 3 and `git` are usually preinstalled or available
via your OS package manager, e.g. `brew install python git` on macOS.)

All commands below should be run inside this same terminal window (whichever
option you chose).

### 1. Clone the repository

```bash
git clone https://github.com/manishm211/Canadian-Industrial-Electrification.git
cd Canadian-Industrial-Electrification
```

### 2. (Recommended) Create a virtual environment

Skip this step if you already created and activated a `conda` environment
in Step 0 (Option A)—that's the same thing, and you shouldn't create a
second one on top of it.

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS/Linux
# source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

`geopandas` has non-Python system dependencies (GDAL, GEOS, PROJ). If `pip`
has trouble building it, installing via conda is usually more reliable:

```bash
conda install -c conda-forge geopandas folium
pip install -r requirements.txt   # remaining pure-Python packages
```

`geopandas` and `folium` are only used for the Stage 12 bubble maps; every
other stage runs without them, but both are imported unconditionally at the
top of the pipeline, so they need to be installed even if you don't need
the maps. The Folium (interactive HTML) maps also need a free CARTO
basemap key to avoid a watermark - see "CARTO basemap key" below.

### 4. Add the required input data

All required input files (listed in the table below) are already included in
the repository, so no manual download is needed to reproduce the base
results. The one optional exception is the provincial boundary shapefile
used only for map borders - see the "Optional" note below the table.

### 5. Run the pipeline

```bash
python main.py
```

This runs all 14 pipeline stage files in order and prints a timing summary
at the end.
Outputs (Excel workbooks and PNG/HTML figures) are written to `./outputs`,
created automatically on first run. See "Running the pipeline" further down
for more detail on running individual stages.

## Required input data

Place these files in the directory you run the pipeline from (already available in the folder above):

| File | Source |
|---|---|
| `PDGES-GHGRP-GHGEmissionsSourcesGES-2022-Present.xlsx` | [ECCC GHGRP facility data](https://open.canada.ca/data/en/dataset/a8ba14b7-7f23-462a-bdbb-83b0ef629823) |
| `ghgp_data_2023.xlsx` | [US EPA GHGRP facility-level data](https://www.epa.gov/ghgreporting/data-sets) |
| `emissions_by_unit_and_fuel_type_c_d_aa.xlsb` | US EPA GHGRP unit-level data (same source as above) |
| `chp_installations.xlsx` | [DOE/ICF CHP Installation Database](https://www.onsite-energy-installations.ornl.gov/content/dl/xlsx/chp_installations.xlsx) |
| `End_-_Use_Prices_Current.xlsx` | Canada Energy Regulator, *Canada's Energy Future 2026*, Industrial "End-Use Prices" appendix (2025-real C$/GJ, by province) - used ONLY for its CA_YEAR (2023) row, a real observed price, NOT a forecast (https://apps.cer-rec.gc.ca/ftrppndc/dflt.aspx?GoCTemplateCulture=en-CA) |
| `Table_1__Total_Energy_Supply_Disposition_and_Price_Summary.csv` | US EIA AEO 2026 (id=1-AEO2026, cases cb2026~highZTC~lowZTC) - kept for provenance only; not read at runtime |
| `Table_3__Energy_Prices_by_Sector_and_Source.csv` | US EIA AEO 2026 (id=3-AEO2026, cases cb2026~highZTC~lowZTC), Industrial sector rows - source for the Natural Gas/Electricity/Oil/Heavy Fuel Oil/Coal/LPG entries in `_AEO_PRICES` (03a); kept for provenance, not read at runtime (see `03a_us_proxy_model_functions_stage2.py`) |
| `energy-mapping-canada.xlsx` | NRCan sub-process fossil fuel mapping (https://open.canada.ca/data/en/dataset/a9409f3b-e00e-4b95-bc33-510ad8eb25d2) |
| `agg_ab_e.xlsx`, `agg_bct_e.xlsx`, `agg_mb_e.xlsx`, `agg_on_e.xlsx`, `agg_qc_e.xlsx`, `agg_sk_e.xlsx` | Provincial energy-balance workbooks (Alberta, British Columbia, Manitoba, Ontario, Quebec, Saskatchewan): StatCan-derived, sector x fuel x year PJ tables. These are the reported-total source for the Canada-only facility-level fuel allocation (https://oee.nrcan.gc.ca/corporate/statistics/neud/dpa/menus/trends/comprehensive_tables/list.cfm) |
| `NAICS_EndUse_TempSummary.xlsx` | NREL industrial process-heat temperature data (Generated from McMillan et al., NREL MTEU/IPHDC) (https://data.nlr.gov/submissions/118) |
| `Macro_Indicators_Current.xlsx`, `Macro_Indicators_Global_Net_Zero.xlsx` | Canada Energy Regulator, *Canada's Energy Future* GDP by scenario, read for the Current Measures and Global Net-Zero baselines respectively (https://apps.cer-rec.gc.ca/ftrppndc/dflt.aspx?GoCTemplateCulture=en-CA) |
| `Macro_Indicators_Lower_Scenario.xlsx` | Canada Energy Regulator, *Canada's Energy Future* GDP, Lower Scenario (2026-vintage) - kept for provenance only; not read at runtime |
| `intensity_multiregion_2023_Current_AR6_kgco2e_per_kwh.csv`, `intensity_multiregion_2023_Global_Net_Zero_AR6_kgco2e_per_kwh.csv` | Provincial grid emission-intensity trajectories (Generated from CanGrid Project- https://github.com/Sleep-Group/CanGrid/tree/main) |
| `electricity-generation-2023.csv`, `end-use-demand-2023.csv` | Canada Energy Regulator, *Canada's Energy Future* (https://apps.cer-rec.gc.ca/ftrppndc/dflt.aspx?GoCTemplateCulture=en-CA) |
| `all_load_shapes_boiler.gzip`, `all_load_shapes_process_heat.gzip` | NREL industrial load-shape data (https://data.nlr.gov/submissions/118) |
| `Macroeconomic_Indicators_Real_Gross_Domestic_Product_USA.csv` | EIA Annual Energy Outlook (AEO), GDP by case (https://www.eia.gov/outlooks/aeo/) |

Optional (Since the Canada provincial boundary shapefile is big, it is not attached above; download it using the link below):

| File | Purpose |
|---|---|
| `Canada_Provinces/lpr_000b21a_e.shp` (+ associated `.dbf`/`.shx`/`.prj`) | StatCan provincial boundary shapefile, used only to draw province borders on the Stage 12 bubble maps. If absent, the maps render without borders - nothing else in the pipeline depends on this file. |

To get the boundary shapefile, download Statistics Canada's 2021 Census
boundary files ("Provinces/territories" cartographic boundary file) from
https://www12.statcan.gc.ca/census-recensement/2021/geo/sip-pis/boundary-limites/index2021-eng.cfm?year=21,
then unzip the download and put all of its files (`.shp`, `.dbf`, `.shx`,
`.prj`, etc.) into a folder named `Canada_Provinces`. That folder should sit
right next to `main.py`, the other stage scripts, and the rest of the input
files listed above - i.e. `Canada_Provinces/` is a subfolder of the same
directory you run the pipeline from, not nested inside anything else.

### CARTO basemap key (optional, avoids a watermark on the interactive maps)

Stage 12's interactive Folium HTML maps use CARTO's "Positron" tile service
for the basemap. As of 2026, CARTO requires a free API key for that raster
tile service - without one, the maps still render fully (every bubble,
popup, and layer toggle works), but the basemap underneath is stamped with
an "API KEY REQUIRED" watermark. The static PNG bubble maps (matplotlib +
the province shapefile above) are unaffected either way - the key is only
used by Folium's HTML output.

To get rid of the watermark:

1. Request a free key at https://carto.com/basemaps/apikey/. You do not need
   a CARTO account or a credit card: enter your email, the domain you will
   use the maps on, and a short description of the project, and the key is
   emailed back. The free tier is up to 5,000,000 tile requests/month for
   non-commercial use (research, teaching, personal, non-profit) and
   1,000,000/month for commercial use, counted across all your keys; check
   CARTO's current terms (https://carto.com/legal/basemap-terms/) before
   relying on this. Keep CARTO's attribution visible on the maps (the
   pipeline adds it).
2. Give the pipeline that key using **either** of the following - no code
   changes needed, and neither option puts your key in a file that gets
   committed to git:
   - **Environment variable** (works everywhere): set `CARTO_API_KEY`
     before running the pipeline, e.g. `export CARTO_API_KEY=your_key_here`
     (macOS/Linux) or `set CARTO_API_KEY=your_key_here` (Windows cmd).
   - **Local key file** (simpler for one-off local runs): create a file
     named `carto_api_key.txt` in the same directory as `main.py`,
     containing only the key itself. This filename is already listed in
     `.gitignore`, so it's never picked up by `git add`/`git commit` even
     if it's sitting right there in the repo folder.

If neither is set, Stage 12 prints a one-line warning and falls back to the
unauthenticated tiles (watermark included) rather than failing the run.

**The key is written into the generated HTML files.** Folium saves the full tile URL,
including `?key=...`, inside each `outputs/Elec_Increase_Maps/*.html` file. Those files
are not committed (`outputs/` is gitignored), but do not publish or share them if they
were generated with your key; regenerate them without a key for sharing. The static PNG
maps and the animated GIF are drawn with matplotlib and the province shapefile and contain
no key. The code never contains a key, and neither repository includes `carto_api_key.txt`.

**Don't want to use CARTO at all?** The simplest no-key option is Folium's
built-in `tiles="OpenStreetMap"` - plain OSM tiles, free, no account or key
needed (fine for occasional/personal use; see
https://operations.osmfoundation.org/policies/tiles/ for OSM's usage
policy if you're generating a lot of maps). Note that Stamen's tile styles
(Toner/Terrain/Watercolor) require their own free
Stadia Maps account/key too - they're not a way to avoid this step, just a
different key to manage. Swap the `tiles=`/`attr=` arguments in
`build_folium_map()` (`10_bubble_maps_and_output_manifest_stage12.py`) to
switch provider. Or, if you don't need the interactive HTML maps at all,
you can comment out the Folium map-building calls in that same function and
keep only the static PNG bubble maps, which don't depend on any tile
service or API key.

## Running the pipeline

`python main.py` (see "Getting started" above) runs all 14 pipeline stage
files in order (see "Repository structure" below): the core stages, the
Stage 8b/8c scenario-bundle and one-at-a-time sensitivity analysis, and the
Stage 8d price-model comparison.
Each numbered stage file can also be run on its own - it will automatically
execute its predecessors first (see the auto-chain docstring at the top of
each file) - but running `main.py` once is the normal way to reproduce a
full result set.

## Key outputs

All outputs are written to `./outputs`. The full list is printed at the end of
each run (see `10_bubble_maps_and_output_manifest_stage12.py`). Main products:

| Stage | Outputs |
|---|---|
| 4b | `fuel_reconciliation_provincial.xlsx`, `Fig_Provincial_Reconciliation.png` |
| 5 | `FigJ_LCOH_NGvsElectrode_Canada_Grid.png` (heat-weighted bars; `..._UnweightedMean.png` is the unweighted variant), `FigJ2_LCOH_Boxplot_by_Sector.png`, `fig2_breakeven_margin_heatmap.png` (+ data workbooks) |
| 6 | `fossil_fuel_change_results.xlsx`, `FigA_FF_Displaced_vs_Added.png` |
| 7 | `electrification_potential.xlsx`, `FigF_CA_Heat_Demand_by_Temperature.png`, `Fig_CA_Heat_Demand_by_Subsector_and_Province.png`, `provincial_industrial_heat_by_subsector.xlsx` |
| 8 | `mac_results.xlsx`, `FigM1`-`FigM6` (MAC by subsector/province, boxplots and MAC curves) |
| 8b / 8c | `scenario_sensitivity_results.xlsx`, `oat_sensitivity_results.xlsx`, `FigS1`, `FigS2`, `FigS4` |
| 8d | `FigP1`-`FigP7` (including `FigP3b_MAC_by_PriceModel_Bars.png`, `FigP6_ElecFossil_PriceGap_by_Province.png` and `FigP7_MAC_vs_ElecFossil_PriceGap.png`), `FigP_PriceModel_data.xlsx` |
| 9 | `peak_demand_increase_report.xlsx`, `load_profiles_monthly.xlsx`, `Fig_PeakDemand_Canada.png`, `Fig_ElecIncrease_Combined.png`, `FigL_Electricity_Demand_vs_Increase_Province.png`, `FigLit_ElecTotal_vs_Literature.png` |
| 10 / 11 | `us_native_*.xlsx`, `FigI`, `FigG`, `FigH` (Canada-vs-US comparison) |
| 12 | `Elec_Increase_Maps/` (static PNG and interactive HTML maps), `FigMap_ElecIncrease_AllStages_AllSectors.gif` |

**Weighting conventions.** Bars and aggregate values are boiler-heat-weighted (LCOH: total present-value cost / total present-value heat; MAC: Σcost/Σabatement). Boxes and whiskers show unweighted facility-level percentiles. FigJ bars and the FigP4a/FigJ2 diamonds are heat-weighted means (FigJ's whiskers are unweighted p25/p75 of the same 1.5×IQR-trimmed facilities); the `_UnweightedMean` FigJ files keep the unweighted-mean version.

## Building the `agg_industry_heat` database (optional)

After `python main.py` has produced `outputs/final_ca_facility_results.xlsx`:

```bash
python extract_pipeline_for_sqlite.py
python build_agg_industry_sqlite_2.py --schema schema.sql --overwrite
```

`extract_pipeline_for_sqlite.py` reads the facility results (including the
boiler/process split, which for archetype NAICS comes from the archetypes) and
combines them with `pipeline_price_emission_gdp.json` (price, emission-factor and GDP
trajectories) and writes `pipeline_overrides.py`, `pipeline_agg_tidy.csv`,
`pipeline_facility_tier_heat.csv`, `pipeline_heat_fuel_calibration.csv`,
`pipeline_facility_heat_fuel_reconciliation.csv` and
`pipeline_end_use_provenance.csv` (which source - archetype, NRCan, NREL or
default - set each facility tier-slot's boiler/process split).
`build_agg_industry_sqlite_2.py` combines these with `master_tidy_agg.csv`
(NRCan 2023 energy use) to write
`agg_industry_heat.sqlite`, `agg_industry_heat_validation.txt` and
`agg_industry_heat_nph_reconciliation.csv`. Non-process heat (NPH) is reported
energy use minus the modelled heat-only input, so CHP and other non-process
fuel stays outside the modelled heat service. Optional `--national-db`,
`--national-cost-variable` and `--national-cost-fixed` arguments take CANOE
national exports; run `--help` for all options.

## Repository structure

```
main.py                                          entry point - runs all 14 stage files in order
01_setup_constants_and_price_lookups.py          constants, emission factors, price tables, scope
02_data_loading_and_ca_us_matching.py            load CA/US GHGRP data, CHP scope, CA-US matching
03a_us_proxy_model_functions_stage2.py           US-proxy model: temperature/boiler-process split
03b_us_proxy_model_pricing_execution_stage2.py   US-proxy model: LCOH, breakeven, execution
04_canada_only_model_stage3.py                   Canada-only fuel allocation (unmatched facilities)
05_merge_reconciliation_shared_constants.py      scenario/year LCOH, merge US-proxy + Canada-only, reconciliation
06_lcoh_and_fossil_fuel_figures_stage5_6.py       LCOH, breakeven-margin and fossil-fuel-change figures
07_electrification_and_mac_stage7_8.py           electrification potential, heat-demand figures and province x subsector heat workbook, marginal abatement cost
11_scenario_sensitivity_analysis.py              Stage 8b/8c - scenario-bundle (Optimistic/Pessimistic) + one-at-a-time parameter sensitivity
12_price_model_comparison_analysis.py            Stage 8d - price-model comparison (GCAM vs. AEO vs. CER), incl. MAC bar chart with facility-level error bars
08a_load_profile_setup_naics_matching_stage9.py  load-profile setup, NAICS/load-shape matching
08b_load_profile_peak_demand_output_stage9.py    peak electricity demand, load-profile output, baseline-vs-increase electricity demand figure
09_us_native_and_comparison_stage10_11.py        US-native analysis, Canada-vs-US comparison
10_bubble_maps_and_output_manifest_stage12.py    bubble maps, output manifest
extract_pipeline_for_sqlite.py                   export facility results to the files the database builder reads
build_agg_industry_sqlite_2.py                   build the agg_industry_heat SQLite database
schema.sql                                       CANOE schema 4.x used by the builder
archetype_derivation/                            ISAL archetype run + end-use/temperature shares (see its README)
```

## Methodology notes (detailed methodology available in the paper that will be published soon)

**Temperature tiers.** Facility heat demand is split into Low (<200°C),
Medium (200–700°C), and High (>700°C) tiers.

**Fuel allocation, then split.** Each facility is first assigned an amount of
each of the 9 fuels (US-matched facilities from US GHGRP emissions and emission
factors; unmatched Canadian facilities by disaggregating the provincial NRCan
totals; facilities in the emission-allocated subsectors, below, by emissions
share of the provincial NRCan totals; Chemicals totals are multiplied by `CHEMICALS_ENERGY_FRACTION` = 0.36,
i.e. 64% is treated as feedstock). Only then is each fuel split into
Low/Medium/High process heat and non-process (CHP) fuel, and converted to useful
heat with the steam-distribution (0.80), boiler and process-heat efficiencies.

**Emission-allocated subsectors.** Pulp and Paper and Iron and Steel
(`EMISSION_ALLOCATED_SECTORS` in `01_setup_constants_and_price_lookups.py`)
are not US-proxied, even where a US match exists. Their fuel is largely
biomass or by-product fuel (wood waste and pulping liquor, coke and coke-oven
gas), which US proxy fuel mixes reproduce poorly and whose emissions are
largely biogenic or process-related. Instead, every facility in a province x
subsector cell receives each fuel's provincial reported PJ in proportion to its
share of the cell's GHGRP emissions (allocation method `EmShare_AllFacilities`,
US_Match_Status `EMISSION_ALLOCATED`; the original status is kept in
`US_Match_Status_Original`). Set the constant to an empty set to restore
US-proxy matching for all subsectors. These facilities are costed through the
same Canada-only path as other unmatched facilities. Because reported
emissions exclude biogenic CO2 from wood burning, emissions share is only a
proxy for how much wood a facility burns.

**Biogenic CO2.** Marginal abatement cost counts all fuel CO2e displaced by
electrification, including biogenic CO2 from wood waste and pulping liquor
(`CA_EMISSION_FACTORS_T_PJ` uses the ECCC NIR biomass factors, biogenic CO2
included), as avoided emissions.

**End-use and temperature source (priority order).**

| NAICS covered by an ISAL archetype | Unmatched Canadian facility | US-matched facility |
|---|---|---|
| Low/Medium/High split | archetype | archetype |
| Boiler vs. process share within each tier | archetype | archetype |
| CHP / non-process share | NREL/MECS | NREL/MECS |

All other NAICS use NRCan (unmatched Canadian facilities only), then NREL/MECS
(exact NAICS, then 5/4/3/2-digit prefixes), then a sector fallback and finally a generic default. NRCan carries no
CHP share, so non-process fuel comes only from NREL/MECS.

For the 28 archetype NAICS (`archetype_derivation/archetype_naics_shares.csv`),
the numbers come from the ISAL `archetype_*.py` models, run with
`archetype_derivation/run_archetypes.py`:

- *Process heat (direct-fired)* = each unit's `Heat demand (Fuel kJ)` from
  `baseline_results_utilites.csv`, tiered by the unit's process temperature.
- *Boiler heat* = each unit's `Heat demand (Steam kJ)` (steam is supplied from
  outside every archetype's model boundary; no archetype contains a boiler),
  tiered by its steam supply temperature and converted to boiler fuel as
  steam / (0.80 boiler efficiency x 0.80 steam-distribution efficiency, i.e. a
  20% distribution loss).
- *Temperatures* are read from the archetype's Unit/Flow objects, because the
  units CSV shows the 25°C default for most steam flows. A few units for which
  the archetype states no temperature use the documented engineering-judgment
  values in `MANUAL_TEMP_OVERRIDES` (`archetype_derivation/extract_tiers.py`).
- *CHP*: the archetypes are demand-side models with no CHP or on-site
  generation, so they do not provide a CHP share. NREL/MECS's CHP share for the
  NAICS is carved out of the facility's fuel first (the 2035 Initiative also
  excludes CHP on the supply side, from GHGRP unit types and the ORNL/DOE CHP
  database), and the archetype split describes the remaining fuel.
  `ARCHETYPE_APPLY_NREL_CHP` in `03a_us_proxy_model_functions_stage2.py` turns
  this carve-out off.
- Archetype waste-heat flows are not credited against heat demand (waste-heat
  recovery is not part of the archetypes' baseline demand).
- ISAL's kraft/sulfite pulp, paper and paperboard files and the other pulp and
  paper files are not used: the Pulp and Paper sector (NAICS 322110, 322121,
  322130 and others) uses NRCan/NREL. The one exception is NAICS 322291
  (sanitary paper products), covered by `archetype_sanitary_product_manufacturing.py`.

| NAICS | Archetype(s) | Low / Medium / High (non-CHP fuel) | Boiler fuel share |
|---|---|---|---|
| 311221 | wet_corn_plant_v4.0 | 100% / 0% / 0% | 82% |
| 311224 | soybean_manufacturing | 100% / 0% / 0% | 100% |
| 311225 | fats_and_oil_blending | 57% / 43% / 0% | 100% |
| 311230 | cereal_manufacturing | 100% / 0% / 0% | 63% |
| 311313 | beet_sugar | 83% / 17% / 0% | 83% |
| 311314 | cane_sugar_manufacturing | 100% / 0% / 0% | 100% |
| 311411 | frozen_vegetables_manufacturing | 100% / 0% / 0% | 70% |
| 311421 | tomatoe_processing | 100% / 0% / 0% | 100% |
| 311422 | speciality_canning | 100% / 0% / 0% | 100% |
| 311423 | dried_potatoes_manufacturing | 100% / 0% / 0% | 100% |
| 311511 | fluid_milk_manufacturing | 100% / 0% / 0% | 100% |
| 311513 | cheese_manufacturing | 100% / 0% / 0% | 32% |
| 311611 | animal_slaughtering | 100% / 0% / 0% | 100% |
| 311613 | meat_byproducts | 100% / 0% / 0% | 4% |
| 311615 | poultry_manufacturing | 100% / 0% / 0% | 100% |
| 311919 | cornmeal_snacks_manufacturing, potatoe_snacks_manufacturing | 100% / 0% / 0% | 52% |
| 311942 | salt_manufacturing | 100% / 0% / 0% | 100% |
| 312120 | breweries | 100% / 0% / 0% | 95% |
| 312140 | distilleries_v2 | 100% / 0% / 0% | 100% |
| 322291 | sanitary_product_manufacturing | 66% / 34% / 0% | 66% |
| 325110 | naphtha_petrochemicals | 19% / 10% / 71% | 29% |
| 325180 | carbon_black_manufacturing | 9% / 15% / 76% | 24% |
| 325193 | ethanol_plant_final | 100% / 0% / 0% | 100% |
| 325194 | crude_cyclic_manufacturing | 0% / 100% / 0% | 82% |
| 325211 | polyethylene_manufacturing | 100% / 0% / 0% | 100% |
| 325212 | synthetic_rubber_manufacturing | 100% / 0% / 0% | 100% |
| 325311 | ammonia_manufacturing | 2% / 50% / 48% | 19% |
| 325312 | phosphatic_fertilizers_manufacturing | 100% / 0% / 0% | 30% |

**Boiler vs. process-heat split, and technology assignment.** Within each
tier, heat is further split into boiler-share (steam/hot-water production)
and process-share (direct-fired kilns, dryers, ovens, furnaces). CHP is
ignored for electrification analysis. Technology is assigned as follows:

- Boiler-share heat, at any tier, plus Low-tier process-share heat →
  electrode-boiler-class technology.
- Medium/High-tier process-share heat → a generic direct-fired-process-heat
  electrification proxy (`MED_HIGH_ELEC_EFF` in the code). This is deliberately not named for any single named
  technology (e.g. electric-arc-furnace/EAF) - it applies across every
  in-scope sector (pulp & paper, chemicals, cement, etc.), and no single
  named electric technology fits every medium/high-temp industrial process.

**Scenarios.** Two grid-decarbonization trajectories are modelled for both
countries: "Current Measures" (a business-as-usual decline in grid carbon
intensity) and "Global Net-Zero" (aggressive decarbonization towards 2050
net-zero emissions future). A further Optimistic/Pessimistic sensitivity
bundle (Stage 8b) recombines these two trajectories' fuel-price and
grid-EF/GDP components independently rather than reusing either baseline's
full pairing — see `11_scenario_sensitivity_analysis.py`'s module docstring
for the full rationale.

**Fossil-fuel cost baseline.** The fossil-fuel cost baseline used in
LCOH/MAC reflects each facility's real reported multi-fuel mix, not a
100%-Natural-Gas assumption. `compute_facility_mac()` (Stage 8) and
`calculate_ng_boiler_lcoh_cad()`/`compute_boiler_heat_by_fuel_ca()`/
`compute_boiler_heat_by_fuel_us()` (Stage 5, LCOH) price and
efficiency-convert each of the 9 `TEMP_FUELS` buckets a facility actually
reports separately — the facility's own `BOILER_EFFICIENCY[fuel]` (+
`STEAM_DIST_EFF` for boiler-share heat) converts that fuel's useful-heat
share back to fuel-input PJ, which is then priced at that fuel's own
`get_ca_fuel_price(...)` trajectory, and the per-fuel costs are summed. A
facility whose GHGRP-reported fuel mix is coal, coke, heavy fuel oil, etc.
has its baseline cost priced using its actual fuel(s), not natural gas.
`mac_df`'s `ng_price_CAD_MMBtu`/`ng_price_ratio` columns are a
reference-only "what Natural Gas alone would cost" figure;
`baseline_fuel_price_CAD_MMBtu` is the effective/blended price that drives
`delta_cost_CAD`/MAC. Emissions use the same real-fuel-mix approach:
`baseline_em_yr` sums each of the 9 `TEMP_FUELS` buckets' actual reported
PJ by its own emission factor (province-specific for natural gas, national
`CA_EMISSION_FACTORS_T_PJ` for the rest).

Of the 9 non-electricity (`TEMP_FUELS`) buckets, Natural Gas and Oil
(Diesel/Light Fuel Oil/Kerosene) — like Electricity, which sits outside
`TEMP_FUELS` — are priced as a real, CER "Energy Futures" End-Use-Prices-
observed level at `CA_YEAR` (2023, from `End_-_Use_Prices_Current.xlsx`).
This is the only CER price file `get_ca_fuel_price()` reads, and only for
that one historical row, never a forecast — a companion
`End_-_Use_Prices_Global_Net_Zero.xlsx` file is also loaded at import time
but is not used by `get_ca_fuel_price()`, only by the Stage 8d price-model
comparison (`12_price_model_comparison_analysis.py`), which reads CER's own
full multi-year forecast from both files directly rather than going
through `get_ca_fuel_price()`. Everywhere else in the pipeline, that
CA_YEAR base level is escalated forward using a fuel-specific growth
ratio, and the ratio SOURCE differs by fuel: Natural Gas, Electricity,
Oil, and Coal prefer a Canada-native ratio from GCAM 6.0 NGFS
(`_gcam_fuel_ratio()`, Canada's Current Policies / Net Zero 2050
trajectories, a genuine carbon-price-bearing series under Global
Net-Zero) under the Current/Global Net-Zero scenarios; every other
`TEMP_FUELS` bucket, and all fuels under the (currently unused, see
below) High_ZTC scenario, fall back to a US EIA AEO 2026 growth ratio
(`_aeo_fuel_ratio()`) instead, since GCAM has no Canada-native series for
them. See `get_ca_fuel_price()`'s own docstring in
`03b_us_proxy_model_pricing_execution_stage2.py` for the full
GCAM-vs-AEO fuel list and why the two price models embed a materially
different carbon-price signal under Global Net-Zero. Still Gas & Petroleum Coke is priced
as Natural Gas (same base price and trajectory), since refinery still gas
has no independent market price reference. The remaining
6 buckets (Heavy Fuel Oil, LPG & Gas Plant
NGL, Coal, Coke & Coke Oven Gas, Wood Waste & Pulping Liquor, and Other2)
have no CER-reported price at all, so each keeps a hardcoded 2025-real
per-province base price (NRCan Petroleum Prices / similar single-point
sources), escalated using whichever ratio source (GCAM or AEO) applies to
that fuel per the paragraph above. Natural Gas, Electricity, Oil, Heavy Fuel
Oil, Coal, and LPG & Gas Plant NGL all have real AEO 2026 trajectories,
extracted from EIA's AEO2026 Table 3 ("Energy Prices by Sector and
Source", Industrial sector rows —
`Table_3__Energy_Prices_by_Sector_and_Source.csv`, kept in the repo for
provenance); the other 2 (Coke & Coke Oven
Gas, Wood Waste & Pulping Liquor) and Other2 have no AEO Industrial-sector
row of their own, so AEO's own Natural Gas trajectory is used as their best
available proxy (`_AEO_FALLBACK_FUELS`,
`03a_us_proxy_model_functions_stage2.py`).

Two of this pipeline's three price scenarios (Current Measures = AEO's
Counterfactual Baseline/CB2026, Global Net-Zero = AEO's Low Zero-Carbon
Technology Cost/LOWZTC) are grown from that SAME CA_YEAR CER level using a
different AEO scenario's ratio — see `_ca_price_scenario_key()` in
`03b_us_proxy_model_pricing_execution_stage2.py`. A third AEO ratio (High
Zero-Carbon Technology Cost/HIGHZTC, `scenario="High_ZTC"`) is implemented
in the same function and available for use, but no current stage's
scenario bundle calls it. The Stage 8b Optimistic/Pessimistic bundles
instead recombine the two scenarios already above rather than introducing
a third price path: Optimistic prices fuel under Current Measures'
trajectory while its grid-EF/GDP trajectory follows Global Net-Zero;
Pessimistic prices fuel under Global Net-Zero's trajectory while its
grid-EF/GDP trajectory follows Current Measures — see the module docstring
in `11_scenario_sensitivity_analysis.py` for the full rationale.

Note: AEO's Henry Hub Natural Gas price is a wholesale spot price and its
Electricity price is an economy-wide blended average (not Canadian, not
industrial-sector-specific) — since this pipeline only ever uses the
*ratio* between two years of an AEO series, never its absolute level, this
is a reasonable proxy for the shape of the growth path, not a claim that
AEO's own price levels apply to Canadian industrial consumers.

**Known limitations**, documented in more detail at the relevant point in
the code:

- If `rapidfuzz` is not installed, the CHP-to-ICF-database name matching in
  Stage 1b/1c is skipped entirely (not degraded to a simpler method). This
  means no facility will ever be excluded as "fully out of scope" for being
  ~100% CHP-driven, and any such facility's full reported emissions will be
  counted as heat demand for the rest of the run. The pipeline prints an
  explicit warning when this happens, but it does not stop the run - check
  the console output for "rapidfuzz not installed" before trusting results.
- The Canada-only fuel allocation reconciles facility-level emissions
  against provincial reported fuel totals. For cells where matched
  (US-proxy) facilities alone already meet or exceed the provincial reported
  total, there is no remaining budget to allocate to the unmatched facilities
  in that cell - those facilities are assigned zero fuel for that cell,
  which is flagged in the reconciliation log rather than silently dropped.
- In the emission-allocated subsectors (Pulp and Paper, Iron and Steel),
  facility fuel is proportional to reported GHGRP emissions within each
  province and fuel by construction. Reported emissions exclude biogenic CO2,
  so wood-fuel use in particular is only roughly proportional to emissions.
  These facility-level fuel values reconcile to provincial totals but are not
  facility estimates. They also carry no US-proxy unit-level detail, so the
  US-proxy comparison and breakeven analyses cover the other subsectors only.
- The medium/high-temperature electrification proxy's capital cost is an
  approximation (`MED_TEMP_CAPEX_MULTIPLIER`/`HIGH_TEMP_CAPEX_MULTIPLIER`
  applied to the electrode-boiler cost curve) rather than a dedicated cost
  curve for any specific technology, since no public facility-level cost
  data source covering this generic medium/high-temp bucket was available.
- GHGRP unit-level data (`Unit Type`/`Unit Name`) is used only to identify
  and exclude non-heat combustion sources (flares, incinerators, thermal
  oxidizers, CHP-related engines/turbines) from the heat-emissions tally.
  The boiler-vs-process share applied to the remaining heat comes from an
  industry-average (NAICS-level) lookup, not from each facility's actual
  reported unit types, even where those are unambiguous (e.g., a reported
  dryer or kiln unit).
- **CAPEX for the fossil baseline does not vary with a facility's real
  fuel mix.** LCOH and MAC cost the boiler/process capital and fixed O&M
  using the NG boiler (`NG_BOILER_PARAMS`/`NG_BOILER_PARAMS_CAD`),
  electrode boiler, and low-process-oven cost curves for every facility
  regardless of its real fuel mix, since this pipeline has no dedicated
  boiler CAPEX curve for the other 8 `TEMP_FUELS` buckets (see "Fossil-fuel
  cost baseline" above). Only the fuel/opex side is fuel-mix-specific.
- **Some archetype temperatures are engineering judgment.** For units whose
  archetype source specifies no temperature (e.g. cheese manufacturing's whey
  spray dryer, about 68% of that archetype's fuel and steam energy; salt
  manufacturing's vacuum pan evaporators, about 90%), `MANUAL_TEMP_OVERRIDES`
  in `archetype_derivation/extract_tiers.py` supplies a documented value.
- **Archetype boiler fuel is derived, not read.** The archetypes give steam
  heat, not the fuel that raises it; boiler fuel uses the 0.80 x 0.80
  conversion above (`--boiler-eff` in `build_archetype_enduse_shares.py`
  changes the boiler efficiency).
- **Tier columns and fuel totals can differ after Stage 3c.** Stage 3d
  propagates scale-downs of matched facilities into the tier columns, but
  fuel added by the Stage 3c gap correction is not re-split. With the
  emission-allocated subsectors, Stage 3c adds only about 0.01 PJ of the
  988 PJ allocated, so the effect on heat is negligible.
- **Marginal abatement cost is undefined where electrification raises
  emissions** (for example in Alberta, whose grid emission factor exceeds
  the natural-gas boiler's). Those facilities have positive cost and negative
  abatement, so sector and province MACs that include them can move sharply
  when the 3x IQR filter retains or drops a single large facility.
