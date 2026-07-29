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
- The 2035 Initiative, *The Clean Heat Climate Opportunity* report -
  electrification technology assumptions (electrode boilers, EAF proxy),
  LCOH methodology, and breakeven-grid-intensity analysis.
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

1. Estimates fuel use and useful heat demand by temperature tier (Low
   <200°C, Medium 200-700°C, High >700°C) and by end-use (boiler,
   process heat, and CHP), using facility-level stationary
   combustion emissions plus industry-specific emission factors and
   NREL/NRCan boiler, process heat, and CHP share data.
2. Estimates the LCOH for a natural-gas boiler baseline vs. an electrode-
   boiler alternative, and the breakeven grid carbon intensity at which
   electrification emits lower greenhouse gas emissions (GHGs) than fossil
   fuel boilers.
3. Builds MAC curves for a phased electrification
   pathway: Stage 1 (Low-temperature heat in 2030) → Stage 2 (Low- and Medium
   -temperature heat in 2040) → Stage 3 (Low-, Medium-, and High-temperature
   heat in 2050), under both "Current Measures" (baseline) and "Canada
   Net-zero" (aggressive grid decarbonization) scenarios.
4. Produces load-profile and peak-electricity-demand estimates for grid
   planning purposes.
5. Produces a matching US-native analysis (US facilities analyzed on their
   own terms, not as a stand-in for Canadian facilities) for direct
   Canada-vs-US comparison.

## Getting started

Follow these steps in order to get the pipeline running from scratch.

### 0. Open a terminal

All the commands below are typed into a terminal (a text window you type
commands into), not double-clicked. Pick whichever of the two options
below is easier for you - both work fine.

**Option A: Anaconda Prompt (recommended, handles Python + `geopandas`'s
non-Python dependencies for you)**

1. Download the Anaconda installer for your OS from
   https://www.anaconda.com/download (free, no account required to
   download - you can skip the sign-up form).
2. Run the installer with the default options.
3. Open **Anaconda Prompt**:
   - **Windows**: click the Start menu, type "Anaconda Prompt", and open it.
   - **macOS/Linux**: open a normal terminal - Anaconda adds `conda` to it
     automatically.
4. Create and activate a dedicated environment for this project (optional
   but recommended, keeps this project's packages separate from everything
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
   https://www.python.org/downloads/ - during setup, check the box labeled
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

### 2. (Recommended) create a virtual environment

Skip this step if you already created and activated a `conda` environment
in step 0 (Option A) - that's the same thing, and you shouldn't create a
second one on top of it.

```bash
python -m venv venv
source venv/bin/activate      # on Windows: venv\Scripts\activate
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
the maps.

### 4. Add the required input data

All required input files (listed in the table below) are already included in
the repository, so no manual download is needed to reproduce the base
results. The one optional exception is the provincial boundary shapefile
used only for map borders - see the "Optional" note below the table.

### 5. Run the pipeline

```bash
python main.py
```

This runs all 12 stages in order and prints a timing summary at the end.
Outputs (Excel workbooks and PNG/HTML figures) are written to `./outputs`,
created automatically on first run. See "Running the pipeline" further down
for more detail on running individual stages.

## Required input data

Place these files in the directory you run the pipeline from (already available in the folder above):

| File | Source |
|---|---|
| `PDGES-GHGRP-GHGEmissionsSourcesGES-2022-Present.xlsx` | [ECCC GHGRP facility data](https://https://open.canada.ca/data/en/dataset/a8ba14b7-7f23-462a-bdbb-83b0ef629823) |
| `ghgp_data_2023.xlsx` | [US EPA GHGRP facility-level data](https://www.epa.gov/ghgreporting/data-sets) |
| `emissions_by_unit_and_fuel_type_c_d_aa.xlsb` | US EPA GHGRP unit-level data (same source as above) |
| `chp_installations.xlsx` | [DOE/ICF CHP Installation Database](https://www.onsite-energy-installations.ornl.gov/content/dl/xlsx/chp_installations.xlsx) |
| `End_-_Use_Prices_Current.xlsx`, `End_-_Use_Prices_Net_Zero.xlsx` | Canada Energy Regulator, *Canada's Energy Future 2026*, Industrial "End-Use Prices" appendix (2025-real C$/GJ, by province) - source for Canadian Electricity/Natural Gas/Oil prices used in this pipeline (https://apps.cer-rec.gc.ca/ftrppndc/dflt.aspx?GoCTemplateCulture=en-CA) |
| `energy-mapping-canada.xlsx` | NRCan sub-process fossil fuel mapping (https://open.canada.ca/data/en/dataset/a9409f3b-e00e-4b95-bc33-510ad8eb25d2) |
| `agg_ab_e.xlsx`, `agg_bct_e.xlsx`, `agg_mb_e.xlsx`, `agg_on_e.xlsx`, `agg_qc_e.xlsx`, `agg_sk_e.xlsx` | Provincial energy-balance workbooks (Alberta, British Columbia, Manitoba, Ontario, Quebec, Saskatchewan): StatCan-derived, sector x fuel x year PJ tables. These are the reported-total source for the Canada-only facility-level fuel allocation (https://oee.nrcan.gc.ca/corporate/statistics/neud/dpa/menus/trends/comprehensive_tables/list.cfm) |
| `NAICS_EndUse_TempSummary.xlsx` | NREL industrial process-heat temperature data (Generated from McMillan et al., NREL MTEU/IPHDC) (https://data.nlr.gov/submissions/118) |
| `Macro_Indicators_Current.xlsx`, `Macro_Indicators_Canada_Net_Zero.xlsx` | Canada Energy Regulator, *Canada's Energy Future* (https://apps.cer-rec.gc.ca/ftrppndc/dflt.aspx?GoCTemplateCulture=en-CA) |
| `intensity_multiregion_2023_Current_AR6_kgco2e_per_kwh.csv`, `intensity_multiregion_2023_Canada_Net_Zero_AR6_kgco2e_per_kwh.csv` | Provincial grid emission-intensity trajectories (Generated from CanGrid Project- https://github.com/Sleep-Group/CanGrid/tree/main) |
| `electricity-generation-2026.csv`, `end-use-demand-2026.csv` | Canada Energy Regulator, *Canada's Energy Future* (https://apps.cer-rec.gc.ca/ftrppndc/dflt.aspx?GoCTemplateCulture=en-CA) |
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

## Running the pipeline

`python main.py` (see "Getting started" above) runs all 12 stages in order.
Each numbered stage file can also be run on its own - it will automatically
execute its predecessors first (see the auto-chain docstring at the top of
each file) - but running `main.py` once is the normal way to reproduce a
full result set.

## Repository structure

```
main.py                                          entry point - runs all 12 stages in order
01_setup_constants_and_price_lookups.py          constants, emission factors, price tables, scope
02_data_loading_and_ca_us_matching.py            load CA/US GHGRP data, CHP scope, CA-US matching
03a_us_proxy_model_functions_stage2.py           US-proxy model: temperature/boiler-process split
03b_us_proxy_model_pricing_execution_stage2.py   US-proxy model: LCOH, breakeven, execution
04_canada_only_model_stage3.py                   Canada-only fuel allocation (unmatched facilities)
05_merge_reconciliation_shared_constants.py      scenario/year LCOH, merge US-proxy + Canada-only, reconciliation
06_lcoh_and_fossil_fuel_figures_stage5_6.py       LCOH figures, fossil-fuel-change figures
07_electrification_and_mac_stage7_8.py           electrification potential, marginal abatement cost
08a_load_profile_setup_naics_matching_stage9.py  load-profile setup, NAICS/load-shape matching
08b_load_profile_peak_demand_output_stage9.py    peak electricity demand, load-profile output
09_us_native_and_comparison_stage10_11.py        US-native analysis, Canada-vs-US comparison
10_bubble_maps_and_output_manifest_stage12.py    bubble maps, output manifest
```

## Methodology notes (detailed methodology available in the paper that will be published soon)

**Temperature tiers.** Facility heat demand is split into Low (<200°C),
Medium (200–700°C), and High (>700°C) tiers.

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
intensity) and "Canada Net-Zero" (aggressive decarbonization towards 2050
net-zero emissions future).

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
