"""
01_setup_constants_and_price_lookups.py

SETUP — imports, file paths, NAICS/sector mappings, scope definition (IN_SCOPE_SECTORS),
US grid emission-factor table (US_GRID_EF_2023_KG_KWH), US natural-gas and electricity
price tables, and the state/ISO-region lookup functions (us_grid_ef_2023,
us_ng_price_usd_mmbtu, us_elec_price_usd_kwh).

CORE LOGIC: the STATE_TO_ISO_REGION mapping, the EF/price tables themselves
(hardcoded reference data), and _state_lookup_key(), which resolves both
full state names and abbreviations to the same lookup key.

This file is one of the 14 stage files (01-10, with 03 and 08 split into a/b
parts, plus the 11_ and 12_ analysis stages). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

"""
US EPA GHGRP FUEL-BASED MATCHING + US-PROXY LCOH/ELECTRIFICATION PIPELINE
==========================================================================
Merges the US-proxy model, the Canada-only model, and the LCOH/MAC/
electrification-potential/load-profile analysis into a single pipeline, so
that ALL Canadian facilities — both those matched to a US proxy facility
and those estimated via the Canada-only methodology — flow into every
downstream stage.

Facility matching and scope notes
----------------------------------
Canadian facilities are matched (by NAICS + emissions) to a US GHGRP
facility where possible, to borrow that facility's fuel mix. A CA facility
matched to a US facility that itself has no fuel-level detail (no heat-only
units reported in FUEL_DATA) is reclassified as unmatched (US_Match_Status =
"MATCHED_NO_FUEL_DATA", is_us_matched = False) and flows through the
Canada-only model like any other unmatched facility, deriving fuel use from
Canadian emission factors and its Applicable/non-Applicable status. This
reclassification happens once, immediately after US_Match_Status is first
assigned, so every downstream stage sees a consistent is_us_matched flag,
and the standalone match_df / "Facility_Match" audit sheet reflects the same
reclassification.

Required input files
----------------------------------
  PDGES-GHGRP-GHGEmissionsSourcesGES-2022-Present.xlsx   (Canadian GHGRP)
  ghgp_data_2023.xlsx                                    (US direct emitters)
  emissions_by_unit_and_fuel_type_c_d_aa.xlsb            (US unit+fuel data)
  chp_installations.xlsx                                 (ICF CHP database)
  energy-mapping-canada.xlsx                             (NRCan temperature data)
  NAICS_EndUse_TempSummary.xlsx                          (NREL temperature data)
  agg_ab_e.xlsx, agg_bct_e.xlsx, agg_mb_e.xlsx,
  agg_on_e.xlsx, agg_qc_e.xlsx, agg_sk_e.xlsx            (provincial energy-balance
                                                          workbooks)
  End_-_Use_Prices_Current.xlsx                          (CER CA fuel/electricity 2023
                                                          price anchor only -- see
                                                          get_ca_fuel_price() in 03b)
  Macro_Indicators_Current.xlsx                          (CER 2023-vintage)
  Macro_Indicators_Global_Net_Zero.xlsx                  (CER 2023-vintage)
  Macro_Indicators_Lower_Scenario.xlsx                   (CER 2026-vintage --
                                                          not read anywhere in
                                                          this pipeline; kept
                                                          in the data folder only
                                                          for provenance/reference)
  Table_1__Total_Energy_Supply_Disposition_and_Price_Summary.csv
                                                          (US EIA AEO 2026:
                                                          https://www.eia.gov/outlooks/aeo/data/browser/#/?id=1-AEO2026&region=0-0&cases=cb2026~lowZTC&start=2025&end=2050&f=A&sourcekey=0
                                                          --
                                                          PROVENANCE ONLY, not read at
                                                          runtime.)
  Table_3__Energy_Prices_by_Sector_and_Source.csv
                                                          (US EIA AEO 2026:
                                                          https://www.eia.gov/outlooks/aeo/data/browser/#/?id=3-AEO2026&region=1-0&cases=cb2026~lowZTC&start=2025&end=2050&f=A&sourcekey=0
                                                          Industrial sector rows --
                                                          PROVENANCE ONLY, not read at
                                                          runtime: its Natural Gas/
                                                          Electricity/Oil/Heavy Fuel Oil/
                                                          Coal/LPG values are hand-
                                                          extracted into _AEO_PRICES in
                                                          03a; kept in the repo so those
                                                          numbers stay traceable to a
                                                          source)
  ngfs_snapshot (NGFS Phase 5 Scenario Explorer, IIASA, model "GCAM 6.0
                                                          NGFS", region "Canada", Secondary Energy price
                                                          variables for Natural Gas/Electricity/Oil/Coal, scenarios
                                                          "Current Policies"/"Net Zero 2050" -- PROVENANCE ONLY,
                                                          not read at runtime: hand-extracted into
                                                          _GCAM_NGFS_CA_PRICES_USD2010_GJ in 03b, which supplies
                                                          the post-CA_YEAR growth RATIO for those 4 fuels in
                                                          get_ca_fuel_price(), replacing AEO for those fuels only --
                                                          the other 5 TEMP_FUELS buckets and the High_ZTC scenario
                                                          are AEO-ratio-based. Converted US$2010/GJ ->
                                                          CAD2025/MMBtu using a 2010->2025 USD factor of 1.48 and
                                                          USD_2025_TO_CAD below, both supplied directly rather than
                                                          independently verified against FRED/BoC in this pipeline)
  Macroeconomic_Indicators_Real_Gross_Domestic_Product_USA.csv  (US GDP, AEO)
  intensity_multiregion_2023_Current_AR6_kgco2e_per_kwh.csv
  intensity_multiregion_2023_Global_Net_Zero_AR6_kgco2e_per_kwh.csv
  electricity-generation-2023.csv
  end-use-demand-2023.csv
  all_load_shapes_boiler.gzip
  all_load_shapes_process_heat.gzip
"""
import re
import warnings
import numpy as np
import pandas as pd
from pathlib import Path
import gzip
import calendar
from collections import Counter
import datetime, sys, importlib.metadata
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
import math
import geopandas as gpd
import folium
warnings.filterwarnings("ignore")

# ── Reproducibility header ────────────────────────────────────────────────────
_RUN_TIMESTAMP = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
print("=" * 70)
print("CANADIAN INDUSTRIAL ELECTRIFICATION PIPELINE")
print(f"  Run timestamp : {_RUN_TIMESTAMP}")
print(f"  Python        : {sys.version.split()[0]}")
for _pkg in ("numpy", "pandas", "matplotlib", "seaborn", "openpyxl"):
    try:
        print(f"  {_pkg:<12}: {importlib.metadata.version(_pkg)}")
    except importlib.metadata.PackageNotFoundError:
        print(f"  {_pkg:<12}: version unknown")
print("=" * 70)
# Note: USD_2025_TO_CAD = 1.41 (Bank of Canada average, 2025 annual)
# Update this value if re-running with a different exchange rate baseline.
# ─────────────────────────────────────────────────────────────────────────────
# ═════════════════════════════════════════════════════════════════════════
# OUTPUT PATHS
# ═════════════════════════════════════════════════════════════════════════
# All pipeline outputs (Excel workbooks, figures, maps)
# are written here — kept separate from the input data files and the
# pipeline code itself, which stay in the script directory. Every stage
# file references this same OUTPUT_DIR (it's defined once here, in Stage
# 01, which every later stage auto-chains through).
OUTPUT_DIR = Path(__file__).resolve().parent / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ── Multi-sheet results workbooks ────────────────────────────────────────
# Related result tables are grouped into one workbook per topic. Every such
# workbook opens on a "Contents" sheet listing each sheet, what it holds and
# its size, so a reader can navigate without opening every tab.
_EXCEL_SHEET_NAME_MAX = 31

def province_label(value):
    """Canonical province label for result tables: full Title Case name
    ("Alberta", "British Columbia", ...). Accepts the two-letter code or an
    UPPERCASE / lowercase name; anything else is returned unchanged."""
    if not isinstance(value, str):
        return value
    key = value.strip().upper()
    full = {n.upper(): n for n in ABBR_TO_PROV.values()}
    return ABBR_TO_PROV.get(key) or full.get(key) or value

def standardize_province_labels(df):
    """Return a copy of df whose 'province' / 'Province' column(s) use
    province_label(), so every workbook spells provinces the same way."""
    cols = [c for c in df.columns if str(c).lower() == "province"]
    if not cols:
        return df
    df = df.copy()
    for c in cols:
        df[c] = df[c].map(province_label)
    return df

def _contents_frame(sheets):
    return pd.DataFrame({
        "Sheet":       [n for n, _, _ in sheets],
        "Description": [d for _, _, d in sheets],
        "Rows":        [len(df) for _, df, _ in sheets],
        "Columns":     [df.shape[1] for _, df, _ in sheets],
    })

def _format_contents_sheet(ws):
    from openpyxl.styles import Font
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 110
    ws.freeze_panes = "A2"

def _format_data_sheet(ws, df):
    """Bold header, frozen header row, filter buttons and readable widths."""
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.freeze_panes = "A2"
    if df.shape[1]:
        ws.auto_filter.ref = f"A1:{get_column_letter(df.shape[1])}{len(df) + 1}"
    for j, col in enumerate(df.columns, start=1):
        ws.column_dimensions[get_column_letter(j)].width = min(max(len(str(col)) + 2, 10), 45)

def write_multisheet_workbook(path, sheets):
    """Write one workbook from `sheets`, a list of (sheet_name, DataFrame,
    description). Tables that are None or empty are skipped. A 'Contents'
    sheet listing every sheet is written first."""
    kept = [(n, standardize_province_labels(d), desc)
            for n, d, desc in sheets if d is not None and not d.empty]
    for n, _, _ in kept:
        if len(n) > _EXCEL_SHEET_NAME_MAX:
            raise ValueError(f"Excel sheet name too long ({len(n)} > 31): {n!r}")
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        _contents_frame(kept).to_excel(xw, sheet_name="Contents", index=False)
        _format_contents_sheet(xw.sheets["Contents"])
        for n, d, _ in kept:
            d.to_excel(xw, sheet_name=n, index=False)
            _format_data_sheet(xw.sheets[n], d)
    return [n for n, _, _ in kept]

def append_sheet_to_workbook(path, sheet_name, df, description):
    """Add (or replace) one sheet in a workbook created by
    write_multisheet_workbook() and register it on the Contents sheet. Used
    for tables that only become final in a later stage."""
    if df is None or df.empty:
        return
    df = standardize_province_labels(df)
    if len(sheet_name) > _EXCEL_SHEET_NAME_MAX:
        raise ValueError(f"Excel sheet name too long ({len(sheet_name)} > 31): {sheet_name!r}")
    with pd.ExcelWriter(path, engine="openpyxl", mode="a", if_sheet_exists="replace") as xw:
        df.to_excel(xw, sheet_name=sheet_name, index=False)
        _format_data_sheet(xw.sheets[sheet_name], df)
        ws = xw.book["Contents"]
        row = next((r for r in range(2, ws.max_row + 1) if ws.cell(r, 1).value == sheet_name), ws.max_row + 1)
        ws.cell(row, 1, sheet_name); ws.cell(row, 2, description)
        ws.cell(row, 3, len(df));    ws.cell(row, 4, df.shape[1])

# ═════════════════════════════════════════════════════════════════════════
# FILE PATHS
# ═════════════════════════════════════════════════════════════════════════
GHGRP_CA_FILE    = "PDGES-GHGRP-GHGEmissionsSourcesGES-2022-Present.xlsx"
US_DIRECT_FILE   = "ghgp_data_2023.xlsx"
US_UNIT_FILE     = "emissions_by_unit_and_fuel_type_c_d_aa.xlsb"
CHP_INSTALL_FILE = "chp_installations.xlsx"
# Canada Energy Regulator, Canada's Energy Future 2023 — Industrial sector
# "End-Use Prices" appendix (2025-real C$/GJ, by province, 2005-2050).
# Only the "Current" scenario workbook is read anywhere in this pipeline,
# and only for its CA_YEAR (2023) row — a real, historical/observed
# Canadian Electricity/Natural Gas/Oil price per province, used as the
# base level get_ca_fuel_price() (03b) escalates forward using AEO 2026
# growth ratios. No CER price FORECAST is used anywhere in this pipeline:
# Every price scenario the pipeline uses — Current Measures, Global
# Net-Zero, and Stage 8b's Optimistic/Pessimistic bundles — takes its
# post-2023 trajectory from AEO-based growth ratios (see
# get_ca_fuel_price() in 03b and 11_scenario_sensitivity_analysis.py).
CA_FUEL_PRICE_CURRENT_FILE  = "End_-_Use_Prices_Current.xlsx"
CA_YEAR          = 2023
US_YEAR          = 2023
# Tiered emission tolerance for CA→US facility matching.
# Large facilities (≥100 kt CO2e/yr) use a tighter ±10% band; smaller
# facilities use ±15% to compensate for greater relative uncertainty and
# sparser US comparators.
EMISSION_TOL_LARGE     = 0.10   # for ca_em >= EMISSION_TOL_THRESHOLD
EMISSION_TOL_SMALL     = 0.15   # for ca_em <  EMISSION_TOL_THRESHOLD
EMISSION_TOL_THRESHOLD = 100_000   # 100 kt CO2e
def _emission_tol(ca_em):
    return EMISSION_TOL_LARGE if ca_em >= EMISSION_TOL_THRESHOLD else EMISSION_TOL_SMALL

PROVINCE_FILES = {
    "ALBERTA":          "agg_ab_e.xlsx",
    "BRITISH COLUMBIA": "agg_bct_e.xlsx",
    "MANITOBA":         "agg_mb_e.xlsx",
    "ONTARIO":          "agg_on_e.xlsx",
    "QUEBEC":           "agg_qc_e.xlsx",
    "SASKATCHEWAN":     "agg_sk_e.xlsx",
}
# ============================================================
# MAPPINGS
# ============================================================
TABLE_MAP = {
    "Construction":                                         "Table 3",
    "Pulp and Paper":                                       "Table 4",
    "Smelting and Refining":                                "Table 5",
    "Petroleum Refining":                                   "Table 6",
    "Cement":                                               "Table 7",
    "Chemicals":                                            "Table 8",
    "Iron and Steel":                                       "Table 9",
    "Other Manufacturing":                                  "Table 10",
    "Forestry":                                             "Table 11",
    "Mining, Quarrying, and Oil and Gas Extraction":        "Table 12",
}
# Subset of TABLE_MAP restricted to IN_SCOPE_SECTORS (defined just below).
# Used by Stage 3 allocation and Stage 4b reconciliation so that out-of-scope
# sectors (Construction, Petroleum Refining, Forestry, Mining) are never
# allocated fuel or included in any reconciliation / results output.
# Built after IN_SCOPE_SECTORS is defined — see line below.

# ═════════════════════════════════════════════════════════════════════════
# SCOPE DEFINITION
# ═════════════════════════════════════════════════════════════════════════
IN_SCOPE_SECTORS = {
    "Pulp and Paper", "Cement", "Chemicals", "Iron and Steel",
    "Smelting and Refining", "Other Manufacturing",
}
# TABLE_MAP filtered to in-scope sectors only.  Stage 3 and Stage 4b iterate
# over this rather than the full TABLE_MAP so out-of-scope sectors are never
# allocated fuel and never appear in reconciliation outputs.
IN_SCOPE_TABLE_MAP = {k: v for k, v in TABLE_MAP.items() if k in IN_SCOPE_SECTORS}
# ANALYSIS_SECTORS used by Stages 7 & 10
ANALYSIS_SECTORS = IN_SCOPE_SECTORS
def map_sector(naics):
    s = str(naics).split(".")[0].strip()
    if s.startswith("21"):
        return "Mining, Quarrying, and Oil and Gas Extraction"
    if s.startswith("23"):
        return "Construction"
    if s.startswith("113") or s.startswith("1153"):
        return "Forestry"
    if s.startswith("322"):
        return "Pulp and Paper"
    if s == "324110":
        return "Petroleum Refining"
    if s == "327310":
        return "Cement"
    if s.startswith("325"):
        return "Chemicals"
    if s.startswith(("3311", "3312", "33151")):
        return "Iron and Steel"
    if s.startswith(("3313", "3314", "33152")):
        return "Smelting and Refining"
    if s.startswith(("31", "32", "33")):
        return "Other Manufacturing"
    return None
def map_sector_in_scope(naics):
    sec = map_sector(naics)
    return sec if sec in IN_SCOPE_SECTORS else None
# ═════════════════════════════════════════════════════════════════════════
# CANADIAN EMISSION FACTORS (t CO2e / PJ) - used ONLY for unmatched facilities
# ═════════════════════════════════════════════════════════════════════════
# SOURCE: Environment and Climate Change Canada (ECCC)
#         "Emission factors and reference values", Version 3.0, October 2025
#         https://www.canada.ca/en/environment-climate-change/services/
#         climate-change/pricing-pollution-how-it-will-work/
#         output-based-pricing-system/federal-greenhouse-gas-offset-system/
#         emission-factors-reference-values.html#toc5
#
# YEAR:   Calendar year 2023 tables
#           - Natural gas CO2:   Table 1.1 (g CO2/m3) — Alberta (default)
#           - Natural gas CH4/N2O: Table 2.1 (g GHG/m3) — source "Industrial"
#           - NGL/LPG:           Table 3.1 (g GHG/L)
#           - Refined petroleum: Table 4.1 (g GHG/L)
#
# SECTOR: "Industrial" sub-category used throughout.
#
# GWPs:   CH4 = 28, N2O = 265  (IPCC AR5 / Canada GGPPA Schedule 3)
#
# NATURAL GAS: Alberta province-specific CO2 EF used as default (1962.0 g/m3),
#   with uniform CH4 (0.037 g/m3) and N2O (0.033 g/m3) for "Industrial".
#   Energy density: 37.3 MJ/m3.
#
# UNIT CONVERSION:
#   EF [t CO2e / PJ] = Σ_GHG  (EF_raw [g GHG / unit]
#                               × (1 PJ / energy_density [MJ/unit]) × 1e9 MJ/PJ
#                               / 1e6 g/t  × GWP)
#
# ENERGY DENSITIES (LHV, ECCC NIR standard):
#   Natural gas:     37.3  MJ/m3
#   Light fuel oil:  42.2  MJ/L
#   Heavy fuel oil:  41.0  MJ/L
#   Still gas:       39.3  MJ/m3
#   Petroleum coke:  32.5  MJ/L
#   Propane/LPG:     26.5  MJ/L
#   Coal (bitumin):  30.2  MJ/kg
#   Met coke:        26.0  MJ/kg
#   Wood waste:      16.2  MJ/kg  (50% moisture, typical pulp/paper)
#
# "Still Gas and Petroleum Coke" is a blended category (70% still gas /
#   30% petroleum coke by energy, based on approximate Canadian energy balance).
#
# Coal and Coke EFs from ECCC NIR 1990-2021 Part 2, Table A6.1-5
#   (industrial combustion sub-category).
#
# Wood Waste / Pulping Liquor EFs from ECCC NIR biomass combustion factors
#   (Annex 6, Table A6.6-1); biogenic CO2 included.
#
# "Other2" is an unweighted mean of the six fossil fuel EFs above, used as
#   a proxy for unspecified fuels.
# ═════════════════════════════════════════════════════════════════════════

_CA_GWP_CH4 = 28
_CA_GWP_N2O = 265

# ── Natural gas: Alberta default (Table 1.1, 2023/2024, Marketable) ──────────
_CA_NG_CO2_g_m3  = 1962.0
_CA_NG_CH4_g_m3  =    0.037   # Table 2.1, Industrial
_CA_NG_N2O_g_m3  =    0.033   # Table 2.1, Industrial
_CA_NG_MJ_m3     =   37.3
_ca_ng_m3_pj     = 1e9 / _CA_NG_MJ_m3
_CA_NG_EF = ((_CA_NG_CO2_g_m3 + _CA_NG_CH4_g_m3 * _CA_GWP_CH4 + _CA_NG_N2O_g_m3 * _CA_GWP_N2O)
             * _ca_ng_m3_pj / 1e6)

# ── Diesel / Light Fuel Oil / Kerosene (Table 4.1, Industrial) ───────────────
_CA_LFO_CO2_g_L  = 2753.0
_CA_LFO_CH4_g_L  =    0.006
_CA_LFO_N2O_g_L  =    0.031
_CA_LFO_MJ_L     =   42.2
_ca_lfo_L_pj     = 1e9 / _CA_LFO_MJ_L
_CA_LFO_EF = ((_CA_LFO_CO2_g_L + _CA_LFO_CH4_g_L * _CA_GWP_CH4 + _CA_LFO_N2O_g_L * _CA_GWP_N2O)
              * _ca_lfo_L_pj / 1e6)

# ── Heavy Fuel Oil (Table 4.1, Industrial) ───────────────────────────────────
_CA_HFO_CO2_g_L  = 3156.0
_CA_HFO_CH4_g_L  =    0.12
_CA_HFO_N2O_g_L  =    0.064
_CA_HFO_MJ_L     =   41.0
_ca_hfo_L_pj     = 1e9 / _CA_HFO_MJ_L
_CA_HFO_EF = ((_CA_HFO_CO2_g_L + _CA_HFO_CH4_g_L * _CA_GWP_CH4 + _CA_HFO_N2O_g_L * _CA_GWP_N2O)
              * _ca_hfo_L_pj / 1e6)

# ── Still Gas (Table 4.1, Refineries & Others; EFs in g/m3) ─────────────────
_CA_SG_CO2_g_m3  = 1755.0
_CA_SG_CH4_g_m3  =    0.032
_CA_SG_N2O_g_m3  =    0.00002
_CA_SG_MJ_m3     =   39.3
_ca_sg_m3_pj     = 1e9 / _CA_SG_MJ_m3
_CA_SG_EF = ((_CA_SG_CO2_g_m3 + _CA_SG_CH4_g_m3 * _CA_GWP_CH4 + _CA_SG_N2O_g_m3 * _CA_GWP_N2O)
             * _ca_sg_m3_pj / 1e6)

# ── Petroleum Coke (Table 4.1; CO2/CH4 in g/L, N2O in g/m3) ─────────────────
_CA_PC_CO2_g_L   = 3877.0
_CA_PC_CH4_g_L   =    0.12
_CA_PC_N2O_g_m3  =   27.5
_CA_PC_MJ_L      =   32.5
_ca_pc_L_pj      = 1e9 / _CA_PC_MJ_L
_CA_PC_EF = ((_CA_PC_CO2_g_L + _CA_PC_CH4_g_L * _CA_GWP_CH4 + (_CA_PC_N2O_g_m3 / 1000) * _CA_GWP_N2O)
             * _ca_pc_L_pj / 1e6)

# ── Blended "Still Gas and Petroleum Coke" (70% SG, 30% PC by energy) ────────
_CA_SGPC_EF = 0.70 * _CA_SG_EF + 0.30 * _CA_PC_EF

# ── LPG / Propane (Table 3.1, All Other Uses) ────────────────────────────────
_CA_LPG_CO2_g_L  = 1515.0
_CA_LPG_CH4_g_L  =    0.024
_CA_LPG_N2O_g_L  =    0.108
_CA_LPG_MJ_L     =   26.5
_ca_lpg_L_pj     = 1e9 / _CA_LPG_MJ_L
_CA_LPG_EF = ((_CA_LPG_CO2_g_L + _CA_LPG_CH4_g_L * _CA_GWP_CH4 + _CA_LPG_N2O_g_L * _CA_GWP_N2O)
              * _ca_lpg_L_pj / 1e6)

# ── Coal – bituminous industrial (Annex 6, Table A6.1-10) ────────────────────
_CA_COAL_CO2_g_kg  = 2212.0
_CA_COAL_CH4_g_kg  =    0.03
_CA_COAL_N2O_g_kg  =    0.02
_CA_COAL_MJ_kg     =   30.2
_ca_coal_kg_pj     = 1e9 / _CA_COAL_MJ_kg
_CA_COAL_EF = ((_CA_COAL_CO2_g_kg + _CA_COAL_CH4_g_kg * _CA_GWP_CH4 + _CA_COAL_N2O_g_kg * _CA_GWP_N2O)
               * _ca_coal_kg_pj / 1e6)

# ── Metallurgical coke (Annex 6, Table A6.1-11) ──────────────────────────────
_CA_COKE_CO2_g_kg  = 3173.0
_CA_COKE_CH4_g_kg  =    0.03
_CA_COKE_N2O_g_kg  =    0.02
_CA_COKE_MJ_kg     =   26.0
_ca_coke_kg_pj     = 1e9 / _CA_COKE_MJ_kg
_CA_COKE_EF = ((_CA_COKE_CO2_g_kg + _CA_COKE_CH4_g_kg * _CA_GWP_CH4 + _CA_COKE_N2O_g_kg * _CA_GWP_N2O)
               * _ca_coke_kg_pj / 1e6)

# ── Wood Waste / Pulping Liquor (Annex 6, Table A6.6-1) ──────────────────────
_CA_WOOD_CO2_g_kg  = 1715.0
_CA_WOOD_CH4_g_kg  =    0.1
_CA_WOOD_N2O_g_kg  =    0.07
_CA_WOOD_MJ_kg     =   16.2
_ca_wood_kg_pj     = 1e9 / _CA_WOOD_MJ_kg
_CA_WOOD_EF = ((_CA_WOOD_CO2_g_kg + _CA_WOOD_CH4_g_kg * _CA_GWP_CH4 + _CA_WOOD_N2O_g_kg * _CA_GWP_N2O)
               * _ca_wood_kg_pj / 1e6)

# ── "Other2" – unweighted mean of fossil fuels as proxy ──────────────────────
_CA_OTHER2_EF = (_CA_NG_EF + _CA_LFO_EF + _CA_HFO_EF + _CA_SGPC_EF + _CA_LPG_EF + _CA_COAL_EF) / 6

# ── Final dict (t CO2e / PJ) ─────────────────────────────────────────────────
# NOTE: Natural Gas uses the Alberta default EF here. Province-specific NG EFs
#       are applied in 04_canada_only_model_stage3.py via _get_ng_ef_for_province_s3().
#       In this model, CA EFs are used only for unmatched facilities where
#       province-level resolution is unavailable, so the Alberta default is
#       an appropriate national proxy.
CA_EMISSION_FACTORS_T_PJ = {
    # Default NG EF (Alberta marketable gas, Table 1.1 + Table 2.1, 2023/2024)
    "Natural Gas":                                  round(_CA_NG_EF,   1),
    # ECCC Table 4.1 (2023): Light Fuel Oil, Industrial
    "Diesel Fuel Oil, Light Fuel Oil and Kerosene": round(_CA_LFO_EF,  1),
    # ECCC Table 4.1 (2023): Heavy Fuel Oil, Industrial
    "Heavy Fuel Oil":                               round(_CA_HFO_EF,  1),
    # ECCC Table 4.1 (2023): Still Gas + Petroleum Coke, weighted blend (70/30)
    "Still Gas and Petroleum Coke":                 round(_CA_SGPC_EF, 1),
    # ECCC Table 3.1 (2023): Propane, All Other Uses
    "LPG and Gas Plant NGL":                        round(_CA_LPG_EF,  1),
    # ECCC NIR Part 2, Table A6.1-5: Bituminous coal, Industrial
    "Coal":                                         round(_CA_COAL_EF, 1),
    # ECCC NIR Part 2, Table A6.1-5: Metallurgical coke
    "Coke and Coke Oven Gas":                       round(_CA_COKE_EF, 1),
    # ECCC NIR biomass combustion factors (Annex 6, Table A6.6-1); biogenic CO2 included
    "Wood Waste and Pulping Liquor":                round(_CA_WOOD_EF, 1),
    # Proxy: unweighted mean of above fossil fuels
    "Other2":                                       round(_CA_OTHER2_EF, 1),
}
# ═════════════════════════════════════════════════════════════════════════
# US EPA EMISSION FACTORS (t CO2e / PJ)
# ═════════════════════════════════════════════════════════════════════════
_MMBTU_PER_PJ = 947817.0
EPA_EF_KG_MMBTU = {
    # Coal / Coke
    "Anthracite":              103.69 + 11.0*28/1000 + 1.6*265/1000,
    "Bituminous":               93.28 + 11.0*28/1000 + 1.6*265/1000,
    "Subbituminous":            97.17 + 11.0*28/1000 + 1.6*265/1000,
    "Lignite":                  97.72 + 11.0*28/1000 + 1.6*265/1000,
    "Coal Coke":               113.67 + 11.0*28/1000 + 1.6*265/1000,
    "Coke":                     46.85 + 0.48*28/1000 + 0.10*265/1000,
    # Mixed Coal categories
    "Mixed (Commercial sector)":    94.27 + 11.0*28/1000 + 1.6*265/1000,
    "Mixed (Electric Power sector)":95.52 + 11.0*28/1000 + 1.6*265/1000,
    "Mixed (Industrial coking)":    93.90 + 11.0*28/1000 + 1.6*265/1000,
    "Mixed (Industrial sector)":    94.67 + 11.0*28/1000 + 1.6*265/1000,
    # Solid fuels
    "Municipal Solid Waste":    90.70 + 32.0*28/1000 + 4.2*265/1000,
    "Petroleum Coke":          102.41 + 32.0*28/1000 + 4.2*265/1000,
    "Plastics":                 75.00 + 32.0*28/1000 + 4.2*265/1000,
    "Tires":                    85.97 + 32.0*28/1000 + 4.2*265/1000,
    # Biomass solids
    "Agricultural Byproducts": 118.17 + 32.0*28/1000 + 4.2*265/1000,
    "Peat":                    111.84 + 32.0*28/1000 + 4.2*265/1000,
    "Solid Byproducts":        105.51 + 32.0*28/1000 + 4.2*265/1000,
    "Wood and Wood Residuals": 93.80 + 7.2*28/1000 + 3.6*265/1000,
    "Wood and Wood Residuals (dry basis)": 93.80 + 7.2*28/1000 + 3.6*265/1000,
    "Kraft Pulping Liquor":    94.40 + 1.9*28/1000 + 0.42*265/1000,
    "spent liquor solids":     94.40 + 1.9*28/1000 + 0.42*265/1000,
    # Natural gas
    "Natural Gas (Weighted U.S. Average)":53.06 + 1.0*28/1000 + 0.10*265/1000,
    # Gaseous fuels
    "Blast Furnace Gas":        274.32 + 0.022*28/1000 + 0.10*265/1000,
    "Coke Oven Gas":            46.85 + 0.48*28/1000 + 0.10*265/1000,
    "Fuel Gas":                 59.00 + 3.0*28/1000 + 0.60*265/1000,
    "Propane Gas":              61.46 + 3.0*28/1000 + 0.60*265/1000,
    "Landfill Gas":             52.07 + 3.2*28/1000 + 0.63*265/1000,
    "Other Biomass Gases":      52.07 + 3.2*28/1000 + 0.63*265/1000,
    "Biogas (Captured methane)":52.07 + 3.2*28/1000 + 0.63*265/1000,
    # Petroleum products
    "Asphalt and Road Oil":     75.36 + 3.0*28/1000 + 0.60*265/1000,
    "Aviation Gasoline":        69.25 + 3.0*28/1000 + 0.60*265/1000,
    "Butane":                   64.77 + 3.0*28/1000 + 0.60*265/1000,
    "Butylene":                 68.72 + 3.0*28/1000 + 0.60*265/1000,
    "Crude Oil":                74.54 + 3.0*28/1000 + 0.60*265/1000,
    "Distillate Fuel Oil No. 1":73.25 + 3.0*28/1000 + 0.60*265/1000,
    "Distillate Fuel Oil No. 2":73.96 + 3.0*28/1000 + 0.60*265/1000,
    "Distillate Fuel Oil No. 4":75.04 + 3.0*28/1000 + 0.60*265/1000,
    "Ethane":                   59.60 + 3.0*28/1000 + 0.60*265/1000,
    "Ethylene":                 65.96 + 3.0*28/1000 + 0.60*265/1000,
    "Heavy Gas Oils":           74.92 + 3.0*28/1000 + 0.60*265/1000,
    "Isobutane":                64.94 + 3.0*28/1000 + 0.60*265/1000,
    "Isobutylene":              68.86 + 3.0*28/1000 + 0.60*265/1000,
    "Kerosene":                 75.20 + 3.0*28/1000 + 0.60*265/1000,
    "Kerosene-Type Jet Fuel":   72.22 + 3.0*28/1000 + 0.60*265/1000,
    "Liquefied petroleum gases (LPG)": 61.71 + 3.0*28/1000 + 0.60*265/1000,
    "Lubricants":               74.27 + 3.0*28/1000 + 0.60*265/1000,
    "Motor Gasoline":           70.22 + 3.0*28/1000 + 0.60*265/1000,
    "Naphtha (<401 deg F)":     68.02 + 3.0*28/1000 + 0.60*265/1000,
    "Natural Gasoline":         66.88 + 3.0*28/1000 + 0.60*265/1000,
    "Other Oil (>401 deg F)":   76.22 + 3.0*28/1000 + 0.60*265/1000,
    "Pentanes Plus":            70.02 + 3.0*28/1000 + 0.60*265/1000,
    "Petrochemical Feedstocks": 71.02 + 3.0*28/1000 + 0.60*265/1000,
    "Propane":                  62.87 + 3.0*28/1000 + 0.60*265/1000,
    "Propylene":                67.77 + 3.0*28/1000 + 0.60*265/1000,
    "Residual Fuel Oil No. 5":  72.93 + 3.0*28/1000 + 0.60*265/1000,
    "Residual Fuel Oil No. 6":  75.10 + 3.0*28/1000 + 0.60*265/1000,
    "Special Naphtha":          72.34 + 3.0*28/1000 + 0.60*265/1000,
    "Unfinished Oils":          74.54 + 3.0*28/1000 + 0.60*265/1000,
    "Used Oil":                 74.00 + 3.0*28/1000 + 0.60*265/1000,

    # Biomass liquids
    "Biodiesel":                73.84 + 1.1*28/1000 + 0.11*265/1000,
    "Biodiesel (100%)":         73.84 + 1.1*28/1000 + 0.11*265/1000,
    "Ethanol":                  68.44 + 1.1*28/1000 + 0.11*265/1000,
    "Ethanol (100%)":           68.44 + 1.1*28/1000 + 0.11*265/1000,
    "Rendered Animal Fat":      71.06 + 1.1*28/1000 + 0.11*265/1000,
    "Vegetable Oil":            81.55 + 1.1*28/1000 + 0.11*265/1000,
}
US_EPA_EF_T_PJ = {f: kg * _MMBTU_PER_PJ / 1000.0 for f, kg in EPA_EF_KG_MMBTU.items()}
FUELS = [
    "Electricity", "Natural Gas", "Diesel Fuel Oil, Light Fuel Oil and Kerosene",
    "Heavy Fuel Oil", "Still Gas and Petroleum Coke", "LPG and Gas Plant NGL",
    "Coal", "Coke and Coke Oven Gas", "Wood Waste and Pulping Liquor", "Other2",]
TEMP_FUELS = [f for f in FUELS if f != "Electricity"]

# ── Chemicals-sector feedstock vs. energy split ─────────────────────────────
# Chemical processes predominantly rely on fossil fuels as BOTH a feedstock
# (carbon source for products, e.g. plastics/ammonia/methanol precursors)
# and an energy source (combusted for heat) -- and provincial energy-balance
# tables (agg_*.xlsx, StatCan-derived) report total sector fuel use without
# separating the two. Per Ref. (https://doi.org/10.1016/j.joule.2022.12.008-
# "Decarbonization of the chemical industry through electrification: Barriers
# and opportunities"), an estimated 58%-70% of chemical-industry fossil fuel
# is used as feedstock (not combusted for energy); we take the midpoint of
# that range, 64% (avg of 58% and 70%), as CHEMICALS_FEEDSTOCK_FRACTION.
# Only the remaining share -- CHEMICALS_ENERGY_FRACTION = 1 - 0.64 = 36% is
# fuel actually available for process-heat combustion, and is therefore the
# only share of the provincial-reported Chemicals-sector fossil fuel total
# that Stage 3 allocates to facility-level process heat demand
# (see _read_sector_fuels_s3() in 04_canada_only_model_stage3.py, used
# consistently by Stage 3 allocation, Stage 3c, and the Stage 4b reconciliation
# summary so the feedstock discount is applied once, in one place, and stays
# consistent everywhere the Chemicals-sector reported total is read). This
# split is fossil-fuel-specific and does not apply to Electricity.
CHEMICALS_FEEDSTOCK_FRACTION = 0.64          # avg of 58%-70% (https://doi.org/10.1016/j.joule.2022.12.008)
CHEMICALS_ENERGY_FRACTION    = 1.0 - CHEMICALS_FEEDSTOCK_FRACTION   # 0.36
# Subsectors whose facility-level fuel is allocated purely by reported
# emissions share (Stage 3), instead of borrowing a US-matched facility's fuel
# mix. In these subsectors much of the fuel is biomass or by-product fuel
# (wood waste and pulping liquor, coke and coke-oven gas) whose emissions are
# largely biogenic or process-related and are not captured in GHGRP totals, so
# US proxy fuel mixes do not reconcile with the provincial reported fuel use.
# Every facility in these subsectors, matched or not, receives each fuel's
# provincial reported PJ in proportion to its share of the cell's emissions.
# Set to an empty set to restore US-proxy matching for all subsectors.
EMISSION_ALLOCATED_SECTORS = {"Pulp and Paper", "Iron and Steel"}
BOILER_EFFICIENCY = {
    "Natural Gas": 0.80, "Coal": 0.81, "LPG and Gas Plant NGL": 0.82,
    "Diesel Fuel Oil, Light Fuel Oil and Kerosene": 0.83, "Heavy Fuel Oil": 0.92,
    "Coke and Coke Oven Gas": 0.88, "Still Gas and Petroleum Coke": 0.70,
    "Wood Waste and Pulping Liquor": 0.87, "Other2": 0.70,}
US_FUEL_TO_CA = {
    # Natural Gas
    "Natural Gas (Weighted U.S. Average)": "Natural Gas",
    "Fuel Gas": "Natural Gas",
    # Coal
    "Anthracite": "Coal",
    "Bituminous": "Coal",
    "Subbituminous": "Coal",
    "Lignite": "Coal",
    # Mixed Coal categories
    "Mixed (Commercial sector)": "Coal",
    "Mixed (Electric Power sector)": "Coal",
    "Mixed (Industrial coking)": "Coal",
    "Mixed (Industrial sector)": "Coal",
    # Coke / Coke Oven Gas
    "Coke": "Coke and Coke Oven Gas",
    "Coal Coke": "Coke and Coke Oven Gas",
    "Coke Oven Gas": "Coke and Coke Oven Gas",
    "Blast Furnace Gas": "Coke and Coke Oven Gas",
    # Still Gas / Petroleum Coke
    "Petroleum Coke": "Still Gas and Petroleum Coke",
    "Still Gas": "Still Gas and Petroleum Coke",
    # Diesel / Light Fuel Oil / Kerosene
    "Distillate Fuel Oil No. 1": "Diesel Fuel Oil, Light Fuel Oil and Kerosene",
    "Distillate Fuel Oil No. 2": "Diesel Fuel Oil, Light Fuel Oil and Kerosene",
    "Distillate Fuel Oil No. 4": "Diesel Fuel Oil, Light Fuel Oil and Kerosene",
    "Diesel Fuel Oil": "Diesel Fuel Oil, Light Fuel Oil and Kerosene",
    "Kerosene": "Diesel Fuel Oil, Light Fuel Oil and Kerosene",
    "Aviation Gasoline": "Diesel Fuel Oil, Light Fuel Oil and Kerosene",
    "Kerosene-Type Jet Fuel": "Diesel Fuel Oil, Light Fuel Oil and Kerosene",
    # Heavy Fuel Oil
    "Residual Fuel Oil No. 5": "Heavy Fuel Oil",
    "Residual Fuel Oil No. 6": "Heavy Fuel Oil",
    "Heavy Gas Oils": "Heavy Fuel Oil",
    "Crude Oil": "Heavy Fuel Oil",
    "Other Oil (>401 deg F)": "Heavy Fuel Oil",
    "Used Oil": "Heavy Fuel Oil",
    "Lubricants": "Heavy Fuel Oil",
    "Unfinished Oils": "Heavy Fuel Oil",
    # LPG / NGL
    "Liquefied petroleum gases (LPG)": "LPG and Gas Plant NGL",
    "LPG": "LPG and Gas Plant NGL",
    "Butane": "LPG and Gas Plant NGL",
    "Isobutane": "LPG and Gas Plant NGL",
    "Propane": "LPG and Gas Plant NGL",
    "Propane Gas": "LPG and Gas Plant NGL",
    "Ethane": "LPG and Gas Plant NGL",
    "Pentanes Plus": "LPG and Gas Plant NGL",
    "Natural Gasoline": "LPG and Gas Plant NGL",
    # Wood / Pulping Liquor
    "Wood and Wood Residuals": "Wood Waste and Pulping Liquor",
    "Wood and Wood Residuals (dry basis)": "Wood Waste and Pulping Liquor",
    "Kraft Pulping Liquor": "Wood Waste and Pulping Liquor",
    "spent liquor solids": "Wood Waste and Pulping Liquor",
    # Other biomass
    "Agricultural Byproducts": "Other2",
    "Biogas (Captured methane)": "Other2",
    "Landfill Gas": "Other2",
    "Other Biomass Gases": "Other2",
    "Municipal Solid Waste": "Other2",
    "Tires": "Other2",
    "Solid Byproducts": "Other2",
    "Rendered Animal Fat": "Other2",
    "Vegetable Oil": "Other2",
    "Biodiesel": "Other2",
    "Biodiesel (100%)": "Other2",
    "Ethanol": "Other2",
    "Ethanol (100%)": "Other2",
    # Petrochemical feedstocks / refinery streams
    "Asphalt and Road Oil": "Other2",
    "Naphtha (<401 deg F)": "Other2",
    "Special Naphtha": "Other2",
    "Petrochemical Feedstocks": "Other2",
    "Plastics": "Other2",
    "Ethylene": "Other2",
    "Propylene": "Other2",
    "Butylene": "Other2",
    # Generic / unknown
    "Motor Gasoline": "Other2",
    "(Blanks)": "Other2",}
# ═════════════════════════════════════════════════════════════════════════
# "OTHER" EMISSIONS DISENTANGLEMENT
# ═════════════════════════════════════════════════════════════════════════
OTHER_EMISSION_PARAMS = {
    "Hydrogen Production":              (0.14, 1.0, "Natural Gas",      "PRH (Process Heater)"),
    "Cement Production":                (0.40, 1.0, "Cement_Blend",     "K (Kiln)"),
    "Lime Production":                  (0.49, 1.0, "Lime_Blend",       "K (Kiln)"),
    "Glass Production":                 (0.76, 1.0, "Natural Gas",      "F (Furnace)"),
    "Miscellaneous Use of Carbonates":  (0.40, 1.0, "Natural Gas",      "K (Kiln)"),
    "Petroleum Refining":               (0.00, 1.0, "Still Gas and Petroleum Coke", "PRH (Process Heater)"),
    "Lead Production":                  (0.70, 1.0, "Natural Gas",      "F (Furnace)"),
    "Electronics Manufacture":          (0.00, 0.0, "Natural Gas",      "PRH (Process Heater)"),
    "Nitric Acid Production":           (0.00, 0.0, "Natural Gas",      "PRH (Process Heater)"),
    "Petroleum and Natural Gas Systems – Offshore Production": (0.00, 0.0, "Natural Gas", "PRH (Process Heater)"),
    "Iron and Steel Production":        (0.00, 1.0, "Natural Gas",      "F (Furnace)"),
    "Industrial Wastewater Treatment":  (0.00, 0.0, "Natural Gas",      "PRH (Process Heater)"),}
CEMENT_BLEND_EF_KG_MMBTU = 76.842
LIME_BLEND_EF_KG_MMBTU   = 81.21
US_PSEUDO_FUEL_EF_T_PJ = {
    "Cement_Blend": CEMENT_BLEND_EF_KG_MMBTU * _MMBTU_PER_PJ / 1000.0,
    "Lime_Blend":   LIME_BLEND_EF_KG_MMBTU   * _MMBTU_PER_PJ / 1000.0,}
PSEUDO_FUEL_CA_BUCKET = {"Cement_Blend": "Coal", "Lime_Blend": "Natural Gas"}
# ═════════════════════════════════════════════════════════════════════════
# UNIT CLASSIFICATION
# ═════════════════════════════════════════════════════════════════════════
PROCESS_UNIT_TYPES = {
    "FLR (Flare)", "ICI (Incinerator, commercial and industrial)",
    "TODF (Thermal oxidizer, direct fired, no heat recovery)",
    "RTO (Regenerative thermal oxidizer)", "RCO (Regenerative catalytic oxidizer)",
    "RICE (Reciprocating internal combustion engine)",
    "II (Incinerator, institutional)",}
PROCESS_UNIT_NAME_KEYWORDS = ["flare", "engine", "incinerator", "oxidizer", "ices"]
CHP_UNIT_TYPES = {
    "RICE (Reciprocating internal combustion engine)",
    "SCCT (CT (Turbine, simple cycle combustion))",
    "CCCT (CC (Turbine, combined cycle))",
    "Chemical recovery furnace", "Chemical recovery combustion unit",
    "IGCC (Integrated gasification combined cycle)",
    "Black liquor chemical recovery boilers",}
CHP_UNIT_NAME_KEYWORDS = ["engine", "cogen", "turbine", "ice", "chp"]
CHP_POWER_TO_HEAT = {
    "Reciprocating Engine": 0.85, "Gas Turbine": 0.76, "Steam Turbine": 0.85,
    "Microturbine": 0.61, "Fuel Cell": 1.06, "Other": 0.85, "Unknown": 0.85,}
CHP_ANNUAL_HOURS    = 8000
CHP_CO2_EF_KG_MMBTU = 53.06
CHP_CH4_EF_KG_MMBTU = 0.001
CHP_N2O_EF_KG_MMBTU = 0.0001
CHP_CH4_GWP, CHP_N2O_GWP = 28, 265
PROVINCES    = ["AB", "BC", "MB", "ON", "QC", "SK"]
ABBR_TO_PROV = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba",
    "ON": "Ontario", "QC": "Quebec",           "SK": "Saskatchewan",
    "NS": "Nova Scotia", "NB": "New Brunswick", "PEI": "Prince Edward Island",
    "NL": "Newfoundland and Labrador"}
def _prime_mover_bucket(pm_str):
    if pd.isna(pm_str): return "Unknown"
    pm = str(pm_str).strip().lower()
    if any(k in pm for k in ["recip", "rice", "engine", "piston", "spark", "diesel"]): return "Reciprocating Engine"
    if any(k in pm for k in ["gas turbine", "combustion turbine", "simple cycle", "combined cycle"]): return "Gas Turbine"
    if any(k in pm for k in ["steam turbine", "steam"]): return "Steam Turbine"
    if "micro" in pm: return "Microturbine"
    if "fuel cell" in pm or "fc" in pm: return "Fuel Cell"
    return "Other"
def estimate_chp_ghg(capacity_kw, prime_mover_str):
    pm = _prime_mover_bucket(prime_mover_str)
    p_to_h = CHP_POWER_TO_HEAT.get(pm, CHP_POWER_TO_HEAT["Unknown"])
    total_eff = {"Reciprocating Engine": 0.78, "Gas Turbine": 0.68, "Steam Turbine": 0.80,
                 "Microturbine": 0.66, "Fuel Cell": 0.70, "Other": 0.72, "Unknown": 0.72}[pm]
    kw_to_mmbtu_hr = 3412.14 / 1e6
    elec_mmbtu_hr  = capacity_kw * kw_to_mmbtu_hr
    heat_mmbtu_hr  = elec_mmbtu_hr / p_to_h if p_to_h > 0 else 0.0
    useful_output  = elec_mmbtu_hr + heat_mmbtu_hr
    fuel_mmbtu_hr  = useful_output / total_eff
    fuel_annual    = fuel_mmbtu_hr * CHP_ANNUAL_HOURS
    co2_t = fuel_annual * CHP_CO2_EF_KG_MMBTU / 1000.0
    ch4_t = fuel_annual * CHP_CH4_EF_KG_MMBTU / 1000.0 * CHP_CH4_GWP
    n2o_t = fuel_annual * CHP_N2O_EF_KG_MMBTU / 1000.0 * CHP_N2O_GWP
    return co2_t + ch4_t + n2o_t, fuel_annual

CA_TO_US_NAICS_CROSSWALK = {
    "322111": "322110", "322112": "322120", "322121": "322120", "322122": "322130",
    "322130": "322130", "325190": "325180", "325189": "325180", "325313": "325311",
    "325314": "325312", "325210": "325211", "325220": "325220", "324190": "324110",
    "331317": "331313", "331410": "331410", "331492": "331410",
    "327310": "327310", "327410": "327410",}
def apply_naics_crosswalk(naics_str):
    mapped = CA_TO_US_NAICS_CROSSWALK.get(naics_str)
    return (mapped, True) if (mapped and mapped != naics_str) else (naics_str, False)

def _norm_col(c): return re.sub(r'\s+', ' ', str(c).strip().lower())
def _find_col(df, *fragments):
    frags = [f.lower() for f in fragments]
    for c in df.columns:
        nc = _norm_col(c)
        if all(f in nc for f in frags): return c
    return None
def _to_numeric(series): return pd.to_numeric(series, errors='coerce').fillna(0.0)

def _unit_is_process(unit_type_str, unit_name_str):
    ut = str(unit_type_str) if pd.notna(unit_type_str) else ""
    un = str(unit_name_str).lower() if pd.notna(unit_name_str) else ""
    if any(ut.startswith(pt) for pt in PROCESS_UNIT_TYPES): return True
    if any(kw in un for kw in PROCESS_UNIT_NAME_KEYWORDS): return True
    return False

def _unit_is_chp(unit_type_str, unit_name_str):
    ut = str(unit_type_str) if pd.notna(unit_type_str) else ""
    un = str(unit_name_str).lower() if pd.notna(unit_name_str) else ""
    if any(ut.startswith(ct) for ct in CHP_UNIT_TYPES): return True
    if any(kw in un for kw in CHP_UNIT_NAME_KEYWORDS): return True
    return False
# ═════════════════════════════════════════════════════════════════════════
# US STATE GRID EF / ELECTRICITY PRICE / NG PRICE
# ═════════════════════════════════════════════════════════════════════════
STATE_NAME_TO_ABBR = {
    "ALABAMA": "AL", "ALASKA": "AK", "ARIZONA": "AZ", "ARKANSAS": "AR",
    "CALIFORNIA": "CA", "COLORADO": "CO", "CONNECTICUT": "CT", "DELAWARE": "DE",
    "FLORIDA": "FL", "GEORGIA": "GA", "HAWAII": "HI", "IDAHO": "ID",
    "ILLINOIS": "IL", "INDIANA": "IN", "IOWA": "IA", "KANSAS": "KS",
    "KENTUCKY": "KY", "LOUISIANA": "LA", "MAINE": "ME", "MARYLAND": "MD",
    "MASSACHUSETTS": "MA", "MICHIGAN": "MI", "MINNESOTA": "MN",
    "MISSISSIPPI": "MS", "MISSOURI": "MO", "MONTANA": "MT", "NEBRASKA": "NE",
    "NEVADA": "NV", "NEW HAMPSHIRE": "NH", "NEW JERSEY": "NJ",
    "NEW MEXICO": "NM", "NEW YORK": "NY", "NORTH CAROLINA": "NC",
    "NORTH DAKOTA": "ND", "OHIO": "OH", "OKLAHOMA": "OK", "OREGON": "OR",
    "PENNSYLVANIA": "PA", "RHODE ISLAND": "RI", "SOUTH CAROLINA": "SC",
    "SOUTH DAKOTA": "SD", "TENNESSEE": "TN", "TEXAS": "TX", "UTAH": "UT",
    "VERMONT": "VT", "VIRGINIA": "VA", "WASHINGTON": "WA",
    "WASHINGTON DC": "DC", "WEST VIRGINIA": "WV", "WISCONSIN": "WI",
    "WYOMING": "WY", "PUERTO RICO": "PR",}
ABBR_TO_STATE_NAME = {v: k for k, v in STATE_NAME_TO_ABBR.items()}
ISO_REGION_EF_2024_KG_KWH = {
    "CAISO":               134.1 / 1000.0,
    "ERCOT":               210.8 / 1000.0,
    "FRCC":                329.8 / 1000.0,
    "ISONE":               167.9 / 1000.0,
    "MISO_CENTRAL":        205.0 / 1000.0,
    "MISO_NORTH":          226.8 / 1000.0,
    "MISO_SOUTH":          287.7 / 1000.0,
    "NORTHERNGRID_EAST":   287.9 / 1000.0,
    "NORTHERNGRID_SOUTH":  263.9 / 1000.0,
    "NORTHERNGRID_WEST":   103.3 / 1000.0,
    "NYISO":               156.9 / 1000.0,
    "PJM_EAST":            299.5 / 1000.0,
    "PJM_WEST":            243.4 / 1000.0,
    "SERTP":               314.2 / 1000.0,
    "SPP_NORTH":           343.5 / 1000.0,
    "SPP_SOUTH":           301.8 / 1000.0,
    "WESTCONNECT_NORTH":   232.0 / 1000.0,
    "WESTCONNECT_SOUTH":   260.4 / 1000.0,}
US_NATIONAL_AVG_EF_KG_KWH = float(np.mean(list(ISO_REGION_EF_2024_KG_KWH.values())))
STATE_TO_ISO_REGION = {
    "CALIFORNIA": "CAISO",
    "TEXAS": "ERCOT",
    "FLORIDA": "FRCC",
    "CONNECTICUT": "ISONE", "MASSACHUSETTS": "ISONE", "MAINE": "ISONE",
    "NEW HAMPSHIRE": "ISONE", "RHODE ISLAND": "ISONE", "VERMONT": "ISONE",
    "ILLINOIS": "MISO_CENTRAL", "MISSOURI": "MISO_CENTRAL",
    "MINNESOTA": "MISO_NORTH", "NORTH DAKOTA": "MISO_NORTH", "SOUTH DAKOTA": "MISO_NORTH",
    "WISCONSIN": "MISO_NORTH", "IOWA": "MISO_NORTH", "MONTANA": "MISO_NORTH",
    "ARKANSAS": "MISO_SOUTH", "LOUISIANA": "MISO_SOUTH", "MISSISSIPPI": "MISO_SOUTH",
    "IDAHO": "NORTHERNGRID_EAST", "WYOMING": "NORTHERNGRID_EAST",
    "UTAH": "NORTHERNGRID_SOUTH", "NEVADA": "NORTHERNGRID_SOUTH",
    "WASHINGTON": "NORTHERNGRID_WEST", "OREGON": "NORTHERNGRID_WEST", "ALASKA": "NORTHERNGRID_WEST",
    "NEW YORK": "NYISO",
    "NEW JERSEY": "PJM_EAST", "DELAWARE": "PJM_EAST", "MARYLAND": "PJM_EAST",
    "WASHINGTON DC": "PJM_EAST", "VIRGINIA": "PJM_EAST", "PENNSYLVANIA": "PJM_EAST",
    "OHIO": "PJM_WEST", "WEST VIRGINIA": "PJM_WEST", "KENTUCKY": "PJM_WEST",
    "INDIANA": "PJM_WEST", "MICHIGAN": "PJM_WEST", "NORTH CAROLINA": "PJM_WEST",
    "ALABAMA": "SERTP", "GEORGIA": "SERTP", "SOUTH CAROLINA": "SERTP", "TENNESSEE": "SERTP",
    "KANSAS": "SPP_NORTH", "NEBRASKA": "SPP_NORTH",
    "OKLAHOMA": "SPP_SOUTH", "NEW MEXICO": "SPP_SOUTH",
    "COLORADO": "WESTCONNECT_NORTH",
    "ARIZONA": "WESTCONNECT_SOUTH",
    "HAWAII": None, "PUERTO RICO": None,}
# Build state-keyed dict from ISO mapping so lookup functions work.
# "US" key added for national-average fallback.
US_GRID_EF_2023_KG_KWH = {
    state: (ISO_REGION_EF_2024_KG_KWH[iso] if iso else US_NATIONAL_AVG_EF_KG_KWH)
    for state, iso in STATE_TO_ISO_REGION.items()}
US_GRID_EF_2023_KG_KWH["US"] = US_NATIONAL_AVG_EF_KG_KWH
US_NG_PRICE_USD_MMBTU = {
    "ALABAMA": 7.82, "ALASKA": 7.57, "ARIZONA": 4.09, "ARKANSAS": 10.37,
    "CALIFORNIA": 14.05, "COLORADO": 7.96, "CONNECTICUT": 9.14, "DELAWARE": 10.26,
    "FLORIDA": 6.84, "GEORGIA": 9.48, "HAWAII": 33.97, "IDAHO": 4.25,
    "ILLINOIS": 7.91, "INDIANA": 6.61, "IOWA": 8.38, "KANSAS": 7.58,
    "KENTUCKY": 5.51, "LOUISIANA": 6.43, "MAINE": 9.38, "MARYLAND": 15.01,
    "MASSACHUSETTS": 18.86, "MICHIGAN": 8.25, "MINNESOTA": 9.31,
    "MISSISSIPPI": 8.27, "MISSOURI": 9.41, "MONTANA": 6.97, "NEBRASKA": 7.99,
    "NEVADA": 3.87, "NEW HAMPSHIRE": 13.40, "NEW JERSEY": 13.48,
    "NEW MEXICO": 5.54, "NEW YORK": 15.09, "NORTH CAROLINA": 8.05,
    "NORTH DAKOTA": 6.15, "OHIO": 11.08, "OKLAHOMA": 5.96, "OREGON": 6.26,
    "PENNSYLVANIA": 11.24, "RHODE ISLAND": 10.18, "SOUTH CAROLINA": 8.04,
    "SOUTH DAKOTA": 8.33, "TENNESSEE": 6.90, "TEXAS": 4.86, "UTAH": 6.54,
    "VERMONT": 6.71, "VIRGINIA": 7.50, "WASHINGTON": 13.83, "WEST VIRGINIA": 4.55,
    "WISCONSIN": 8.64, "WYOMING": 3.96, "US_AVERAGE": 6.98,}
US_ELEC_PRICE_USD_KWH_BY_ABBR = {
    "AK": 0.1931, "AL": 0.0725, "AR": 0.0661, "AZ": 0.0790, "CA": 0.2068,
    "CO": 0.0863, "CT": 0.1388, "DE": 0.1144, "FL": 0.0850, "GA": 0.0721,
    "HI": 0.3413, "IA": 0.0680, "ID": 0.0769, "IL": 0.0833, "IN": 0.0815,
    "KS": 0.0774, "KY": 0.0650, "LA": 0.0561, "MA": 0.1622, "MD": 0.1184,
    "ME": 0.1681, "MI": 0.0853, "MN": 0.0915, "MO": 0.0787, "MS": 0.0681,
    "MT": 0.0886, "NC": 0.0777, "ND": 0.0725, "NE": 0.0766, "NH": 0.1733,
    "NJ": 0.0997, "NM": 0.0543, "NV": 0.0958, "NY": 0.0864, "OH": 0.1013,
    "OK": 0.0584, "OR": 0.0793, "PA": 0.0975, "RI": 0.2447, "SC": 0.0684,
    "SD": 0.0828, "TN": 0.0621, "TX": 0.0627, "UT": 0.0786, "VA": 0.0920,
    "VT": 0.1158, "WA": 0.0653, "WI": 0.0854, "WV": 0.0781, "WY": 0.0796,}
# _state_lookup_key relies on US_GRID_EF_2023_KG_KWH, which is built above.
def _state_lookup_key(state_raw):
    s = str(state_raw).strip().upper()
    if s in ABBR_TO_STATE_NAME:
        return ABBR_TO_STATE_NAME[s]
    if s in US_GRID_EF_2023_KG_KWH:
        return s
    return None

def us_grid_ef_2023(state_raw):
    key = _state_lookup_key(state_raw)
    return US_GRID_EF_2023_KG_KWH.get(key, US_GRID_EF_2023_KG_KWH["US"])

def us_ng_price_usd_mmbtu(state_raw):
    key = _state_lookup_key(state_raw)
    return US_NG_PRICE_USD_MMBTU.get(key, US_NG_PRICE_USD_MMBTU["US_AVERAGE"])

def us_elec_price_usd_kwh(state_raw):
    s = str(state_raw).strip().upper()
    if s in US_ELEC_PRICE_USD_KWH_BY_ABBR:
        return US_ELEC_PRICE_USD_KWH_BY_ABBR[s]
    key = _state_lookup_key(state_raw)
    abbr = STATE_NAME_TO_ABBR.get(key)
    if abbr in US_ELEC_PRICE_USD_KWH_BY_ABBR:
        return US_ELEC_PRICE_USD_KWH_BY_ABBR[abbr]
    return float(np.mean(list(US_ELEC_PRICE_USD_KWH_BY_ABBR.values())))

def _interp_year_series(series: dict, year: int) -> float:
    """Piecewise-linear interpolation of a {year: value} series at *year*,
    clamped to the series' endpoints outside its range (i.e. no
    extrapolation — years before the first entry or after the last just
    return that endpoint's value unchanged). Shared by every year-keyed
    lookup in this pipeline that escalates a price or emission-factor
    trajectory to an arbitrary year from a handful of tabulated sample
    years (e.g. CER's 2005-2050 grid, or AEO's 2025/2030/2040/2050 grid) --
    see get_ca_fuel_price(), _aeo_fuel_ratio(), get_price_ratio(),
    get_us_fuel_price_ratio(), get_us_ca_bucket_fuel_price() (all in
    03b_us_proxy_model_pricing_execution_stage2.py) and
    us_grid_ef_scenario() below."""
    if year in series:
        return series[year]
    yrs = sorted(series.keys())
    if year <= yrs[0]:
        return series[yrs[0]]
    if year >= yrs[-1]:
        return series[yrs[-1]]
    lo = max(y for y in yrs if y <= year)
    hi = min(y for y in yrs if y >= year)
    if lo == hi:
        return series[lo]
    frac = (year - lo) / (hi - lo)
    return series[lo] + frac * (series[hi] - series[lo])

US_GRID_EF_DECLINE = {
    "Current":  {2023: 1.00, 2030: 0.88, 2040: 0.75, 2050: 0.65},
    "Net_Zero": {2023: 1.00, 2030: 0.65, 2040: 0.30, 2050: 0.05},}

def us_grid_ef_scenario(state_raw, year, scenario):
    base  = us_grid_ef_2023(state_raw)
    curve = US_GRID_EF_DECLINE[scenario]
    factor = _interp_year_series(curve, year)
    return base * factor

PROVINCE_TO_ABBR = {"Alberta": "AB", "British Columbia": "BC", "Manitoba": "MB",
                    "Ontario": "ON", "Quebec": "QC", "Saskatchewan": "SK"}
