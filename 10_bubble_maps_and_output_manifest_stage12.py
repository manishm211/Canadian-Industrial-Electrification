"""
10_bubble_maps_and_output_manifest_stage12.py

STAGE 12 — Electricity-increase bubble maps (static PNG via matplotlib +
interactive Folium HTML) by sector/province, plus the final printed manifest of
every output file the pipeline produces.

CORE LOGIC: mostly presentation logic — the Folium marker radius/color scaling
that translates electricity-increase values into map visuals.

This file is one of the 14 stage files (01-10, with 03 and 08 split into a/b
parts, plus the 11_ and 12_ analysis stages). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
below allows it to be run directly by automatically executing predecessor stages
into the same namespace.
"""

# ═════════════════════════════════════════════════════════════════════════
# AUTO-CHAIN — makes this file independently runnable.
#
# Executes only the immediate predecessor ('09_us_native_and_comparison_stage10_11.py') via exec(), directly
# into THIS module's globals() dict (not runpy.run_path, which would build a
# separate globals dict per stage — that breaks any function defined in an
# earlier stage that reads a name only assigned in a later one, e.g.
# resolve_bp_shares_for_tier() [Stage 2] reading can_bp_lookup [Stage 3], a
# forward reference, valid because Python resolves function globals at
# call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   Path, SC_LABELS, OUTPUT_DIR, STAGE_TERMINAL_YEAR, _find_col, ca_naics_col, ca_name_col, em_col, ff_all, folium, gpd, mpatches, np, pd, plt, prov_col, scale, sizing_df, stage
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '09_us_native_and_comparison_stage10_11.py'

_REQUIRED_NAMES = [
    'Path',
    'SC_LABELS',
    'OUTPUT_DIR',
    'STAGE_TERMINAL_YEAR',
    '_find_col',
    'ca_naics_col',
    'ca_name_col',
    'em_col',
    'ff_all',
    'folium',
    'gpd',
    'mpatches',
    'np',
    'pd',
    'plt',
    'prov_col',
    'scale',
    'sizing_df',
    'stage',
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
        f"Auto-chain for 10_bubble_maps_and_output_manifest_stage12.py did not produce required name(s): {_missing}. "
        f"Check 09_us_native_and_comparison_stage10_11.py and its ancestors."
    )
del _missing
# ═════════════════════════════════════════════════════════════════════════

import io
import os
from PIL import Image

# CARTO Basemaps API key — required as of 2026 for the raster (PNG) tile
# service used by the Folium maps below, or a "API KEY REQUIRED" watermark
# is stamped across every tile (see https://carto.com/basemaps/apikey).
# The key itself is NEVER hardcoded here — this file only knows how to look
# for it, in two places, first match wins:
#   1. The CARTO_API_KEY environment variable.
#   2. A local carto_api_key.txt file (just the key, nothing else) sitting
#      next to this script. That file is listed in .gitignore, so it never
#      gets committed even if it exists on disk.
# If neither is found, the maps still render, just with the watermark.
# See README.md ("CARTO basemap key") for how to get a free key and set
# either option up. Free tier is 5,000,000 tile requests/month across every
# key on the account.
CARTO_API_KEY = os.environ.get("CARTO_API_KEY", "").strip()
if not CARTO_API_KEY:
    _carto_key_file = _STAGE_DIR / "carto_api_key.txt"
    if _carto_key_file.exists():
        CARTO_API_KEY = _carto_key_file.read_text(encoding="utf-8").strip()
    del _carto_key_file
# CARTO's raster tile template for the "positron" style (matches the
# original tiles="CartoDB positron"); {z}/{x}/{y} are filled in by Folium/Leaflet.
_CARTO_POSITRON_TILES = (
    "https://basemaps.cartocdn.com/rastertiles/light_all/{z}/{x}/{y}.png"
    f"?key={CARTO_API_KEY}"
) if CARTO_API_KEY else "CartoDB positron"
# CARTO requires this attribution to stay visible on the rendered map
# (https://carto.com/attributions/) whenever the custom tile URL is used.
_CARTO_ATTR = (
    '&copy; <a href="https://carto.com/attributions">CARTO</a>, '
    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
)

# STAGE 12 – ELECTRICITY INCREASE BUBBLE MAPS
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STAGE 12 – Electricity Increase Bubble Maps (static PNG + interactive HTML)")
if not CARTO_API_KEY:
    print("  [WARNING] No CARTO_API_KEY env var or carto_api_key.txt found — "
          "the Folium HTML maps will render with an 'API KEY REQUIRED' "
          "watermark over the basemap. See README.md ('CARTO basemap key') "
          "to get a free key; nothing else in the pipeline is affected.")
else:
    print("  [INFO] A CARTO key is in use. Folium writes it into the tile URL of every "
          "HTML file in Elec_Increase_Maps/, so do not publish or share those files; "
          "the PNG maps and the GIF contain no key.")
print("=" * 70)

PROVINCE_SHP = "Canada_Provinces/lpr_000b21a_e.shp"

try:
    provinces_gdf = gpd.read_file(PROVINCE_SHP)
    provinces_gdf = provinces_gdf.to_crs("EPSG:4326")
    provinces_gdf = provinces_gdf[
        ~provinces_gdf["PRUID"].astype(str).isin(["60", "61", "62"])].copy()
    # Simplify once and repair any invalid geometry rings up front. The raw StatCan
    # lpr_000b21a_e file is very high-resolution (dense coastline vertices),
    # and this geometry gets drawn 6x per map x 6 maps = 36 times below.
    # Simplifying once here (tolerance in degrees, ~1km) cuts GEOS work and
    # peak memory on every subsequent .plot() call dramatically, avoiding
    # the intermittent "GEOSException: bad allocation" this can otherwise
    # trigger on dense, unsimplified geometry.
    provinces_gdf["geometry"] = provinces_gdf.geometry.buffer(0).simplify(
        0.01, preserve_topology=True)
    _HAS_SHP = True
    print("  Province shapefile loaded.")
except Exception as _e:
    provinces_gdf = None
    _HAS_SHP      = False
    print(f"  Province shapefile not found ({_e}); maps render without borders.")

_facility_name_col = ca_name_col
if not _facility_name_col:
    _facility_name_col = _find_col(sizing_df, "facility name", "english")
if not _facility_name_col:
    _facility_name_col = _find_col(sizing_df, "facility name")
if _facility_name_col is None:
    print("  [WARNING] No facility-name column found — map popups will show 'N/A'. "
          f"Name-like columns available: {[c for c in sizing_df.columns if 'name' in c.lower()]}")

_META_COLS = ["facility_id", "Latitude", "Longitude", prov_col, ca_naics_col, "Sector", "sector", em_col]
if _facility_name_col:
    _META_COLS.append(_facility_name_col)
_META_COLS = [c for c in _META_COLS if c in sizing_df.columns]
_meta_df = sizing_df[_META_COLS].drop_duplicates("facility_id").copy()

_rename_map = {ca_naics_col: "naics_code", em_col: "total_co2eq_t", prov_col: "prov_full"}
if _facility_name_col and _facility_name_col in _meta_df.columns:
    _rename_map[_facility_name_col] = "facility_name"
_meta_df = _meta_df.rename(columns=_rename_map)
if "facility_name" not in _meta_df.columns:
    _meta_df["facility_name"] = "N/A"

_stage_dfs = {}
for _sc in ["Current", "Global_Net_Zero"]:
    _frames = []
    for _stage_num, _elec_col in [
        (1, "Stage1_Elec_Increase_PJ"),
        (2, "Stage2_Elec_Increase_PJ"),
        (3, "Stage3_Elec_Increase_PJ"),
    ]:
        _year = STAGE_TERMINAL_YEAR[_stage_num]  # shared (05_merge_reconciliation_shared_constants.py); ff_all's Stage{n}_* columns are vintage-year-fixed and identical across every `year` row, so this just needs a `year` guaranteed to exist
        _sub = (
            ff_all[
                (ff_all["scenario"] == _sc) &
                (ff_all["year"]     == _year)
            ][["facility_id", "sector", "province", _elec_col]]
            .copy().rename(columns={_elec_col: "Elec_Increase_TWh"})
        )
        _sub["Elec_Increase_TWh"] = _sub["Elec_Increase_TWh"] / 3.6
        _sub["stage"]      = _stage_num
        _sub["stage_year"] = _year
        _frames.append(_sub)
    _merged = (
        pd.concat(_frames, ignore_index=True)
        .merge(_meta_df, on="facility_id", how="left", suffixes=("", "_meta"))
    )
    for dup_col in ["province_meta", "sector_meta"]:
        base = dup_col.replace("_meta", "")
        if dup_col in _merged.columns:
            _merged[base] = _merged[base].fillna(_merged[dup_col])
            _merged.drop(columns=[dup_col], inplace=True)
    _stage_dfs[_sc] = _merged
    print(f"  [{_sc}] Map rows: {len(_merged)}  "
          f"with coords: {_merged['Latitude'].notna().sum()}")

_overall_max = max(
    _stage_dfs[sc]["Elec_Increase_TWh"].clip(lower=0).max()
    for sc in _stage_dfs)
if _overall_max == 0 or pd.isna(_overall_max):
    _overall_max = 1.0
print(f"  Overall max electricity increase: {_overall_max:.4f} TWh")

_LEGEND_VALS = [round(_overall_max * f, 3) for f in [0.005, 0.05, 0.25, 1.0]]

MAP_SECTORS = [
    "cement", "chemicals", "iron and steel",
    "other manufacturing", "pulp and paper", "smelting and refining",
]
SECTOR_COLORS_HEX = {
    "cement":               "#E63946",
    "chemicals":            "#F4A261",
    "iron and steel":       "#2A9D8F",
    "other manufacturing":  "#457B9D",
    "pulp and paper":       "#6A994E",
    "smelting and refining":"#9B5DE5",
}
STAGE_META = {
    1: {"title": "Stage 1 (2030) – Low-Heat Electrification",    "file_suffix": "Stage1_2030"},
    2: {"title": "Stage 2 (2040) – Medium-Heat Electrification", "file_suffix": "Stage2_2040"},
    3: {"title": "Stage 3 (2050) – High-Heat Electrification",   "file_suffix": "Stage3_2050"},
}
_LEGEND_SCALE = 4000

def _bubble_size(values, overall_max, scale=4000):
    return (np.sqrt(values.clip(lower=0) / overall_max) * scale).clip(lower=0)

def _folium_radius(elec_twh, overall_max, min_r=4, max_r=40):
    if elec_twh <= 0 or overall_max <= 0:
        return min_r
    return float(np.clip(np.sqrt(elec_twh / overall_max) * max_r, min_r, max_r))

# Grid/spacing layout for the merged figure: for a given scenario, one
# LANDSCAPE PNG with 3 rows (Stage 1 top, Stage 2 middle, Stage 3 bottom)
# x 6 columns (one per sector). Sector names are labelled once, above row 0
# only (repeating them per row would be redundant since every row has the
# same 6 columns); each row instead gets a rotated "Stage N (year)" label in
# a reserved band on the left. ONE shared bubble-size legend sits at the
# bottom of the whole figure (bubble sizing is already normalized to a
# single _overall_max across both scenarios and all stages, so one shared
# legend is a valid size key for every panel in both figures). No scenario
# name is drawn anywhere on the figure — that distinction is carried by the
# output file name.
# Every panel uses a fixed (non-1:1, geographically-corrected — see
# _MAP_LON_ASPECT_CORRECTION below) aspect ratio over a fixed lon/lat extent,
# so matplotlib's default adjustable="box" behavior SHRINKS each axes'
# bounding box to match that aspect ratio whenever the grid cell it's handed
# isn't already that shape, then centers the shrunken box inside the
# leftover space. Relying on plt.subplots()/subplots_adjust's fractional
# hspace to control the resulting gap is unreliable — it can flip from "too
# much whitespace between rows" to "titles overlapping bubbles" for a small
# change in fig size, because hspace is a fraction of the (variable,
# shrink-adjusted) axes height rather than a fixed amount of room. Instead
# every axes here is placed with fig.add_axes() at an explicit position
# computed in inches, so every title/label band and gap is a fixed physical
# size regardless of how the aspect-driven box-shrink plays out.
_MAP_XLIM = (-136, -52)
# The latitude limits are padded beyond the true data range so that province
# shapes and large boundary-hugging bubbles aren't clipped by the axes edge.
# The true north-south span of the six mapped provinces (AB, BC, MB, ON, QC,
# SK) runs from ~41.7°N (Ontario's southern tip, Point Pelee) to ~62.6°N
# (Quebec's northern tip on Ungava Bay/Killiniq Island) — Quebec reaches
# noticeably farther north than the other five provinces, so a cap much
# below ~63°N clips the top of Quebec's Ungava peninsula.
_MAP_YLIM = (39.5, 64.5)
# Longitude and latitude degrees are NOT equal physical distances: at
# latitude phi, one degree of longitude spans cos(phi) times the real-world
# distance of one degree of latitude (the meridians converge toward the
# poles). Treating them as literally equal ("aspect='equal'" on raw lon/lat
# degrees) stretches the country horizontally — visibly so for a
# country spanning Canada's latitudes. The panels instead use
# ax.set_aspect(1 / cos(mean_latitude)) below, which is the standard
# equirectangular/Plate-Carrée correction: it makes one degree of longitude
# render at cos(mean_latitude) times the width of one degree of latitude, so
# the coastline shapes come out geographically proportioned. (Scatter marker
# sizes are unaffected either way, since matplotlib specifies them in points,
# not data units.)
_MAP_MEAN_LAT_RAD = np.radians((_MAP_YLIM[0] + _MAP_YLIM[1]) / 2)
_MAP_LON_ASPECT_CORRECTION = 1 / np.cos(_MAP_MEAN_LAT_RAD)
_MAP_DATA_ASPECT = ((_MAP_YLIM[1] - _MAP_YLIM[0])
                     / ((_MAP_XLIM[1] - _MAP_XLIM[0]) * np.cos(_MAP_MEAN_LAT_RAD)))

_MAP_STAGES              = [1, 2, 3]           # row 0 (top) -> row 2 (bottom)
_MAP_NROWS               = len(_MAP_STAGES)
_MAP_NCOLS               = len(MAP_SECTORS)    # one column per sector (6)
_MAP_FIG_WIDTH           = 30.0   # Wide enough for large, legible panels.
                                    # Note: this does NOT make the overall figure closer to
                                    # square — with 6 sector-columns x 3 stage-rows, panel
                                    # size and figure shape scale together (Canada's true
                                    # geographic aspect + fixed-size overhead like the legend
                                    # block stay proportionally similar), so the figure stays
                                    # about as landscape-shaped at any width, just bigger.
_MAP_ROWLABEL_W_IN       = 0.55   # reserved left band for the rotated "Stage N (year)" row label
_MAP_LEFT_MARGIN_IN      = 0.05   # additional pad between the row-label band and column 0
_MAP_RIGHT_MARGIN_IN     = 0.05
_MAP_COL_GAP_IN          = 0.18   # horizontal gap between adjacent sector columns
_MAP_TITLE_BAND_IN       = 0.34   # room reserved above ROW 0 ONLY, for sector-name column headers
_MAP_TOP_MARGIN_IN       = 0.06   # thin pad above the sector-name headers
_MAP_ROW_GAP_IN          = 0.30   # breathing room between one stage row's axes and the next
_MAP_BOTTOM_PAD_IN       = 0.55   # pad between the last stage row's axes and the legend block —
                                    # generous on purpose: scatter markers default to clip_on=True,
                                    # which clips at the AXES rectangle edge, not the data (ylim)
                                    # edge, so a large bubble whose center is well inside the map's
                                    # data range can still get visually chopped if its rendered
                                    # radius (in points) extends past that rectangle — most visible
                                    # on the bottom row, right above the legend, for the largest
                                    # bubbles near the south edge of the mapped area.

# The legend markers use the exact same _bubble_size()/_LEGEND_SCALE mapping
# as the real map bubbles (so the legend is a true size key, not just a
# decoration), and the largest legend entry is always the full _LEGEND_SCALE
# (the "1.0x overall max" entry) — matplotlib's scatter `s` is marker AREA in
# points^2, so that circle is ~1 inch across regardless of scenario/stage.
# matplotlib's automatic fig.legend(..., title=...) does NOT expand its
# handle box to fit an oversized scatter marker like that; it just draws the
# circle at true size inside a fixed-height row, so a ~1in circle overflows
# the row and collides with the title text above it. To avoid depending on
# matplotlib's internal legend layout at all, the legend below is built by
# hand on its own axes, sized from the actual marker diameter up front.
_MAP_LEGEND_MAX_DIAM_IN  = 2 * np.sqrt(_LEGEND_SCALE / np.pi) / 72
_MAP_LEGEND_TOP_PAD_IN   = 0.16   # gap between the last stage row's axes and the legend title text
_MAP_LEGEND_TITLE_H_IN   = 0.26   # "Electricity Increase (TWh)" text row
_MAP_LEGEND_TITLE_GAP_IN = 0.10   # gap between the title text and the marker row
_MAP_LEGEND_ROW_PAD_IN   = 0.12   # breathing room above/below the largest circle
_MAP_LEGEND_ROW_H_IN     = _MAP_LEGEND_MAX_DIAM_IN + 2 * _MAP_LEGEND_ROW_PAD_IN
_MAP_LEGEND_BLOCK_IN     = (_MAP_LEGEND_TOP_PAD_IN + _MAP_LEGEND_TITLE_H_IN
                             + _MAP_LEGEND_TITLE_GAP_IN + _MAP_LEGEND_ROW_H_IN)

_map_axwidth_in  = (_MAP_FIG_WIDTH - _MAP_ROWLABEL_W_IN - _MAP_LEFT_MARGIN_IN
                     - _MAP_RIGHT_MARGIN_IN - (_MAP_NCOLS - 1) * _MAP_COL_GAP_IN) / _MAP_NCOLS
_map_axheight_in = _map_axwidth_in * _MAP_DATA_ASPECT
_MAP_FIG_HEIGHT  = (_MAP_TOP_MARGIN_IN + _MAP_TITLE_BAND_IN
                     + _MAP_NROWS * _map_axheight_in
                     + (_MAP_NROWS - 1) * _MAP_ROW_GAP_IN
                     + _MAP_BOTTOM_PAD_IN + _MAP_LEGEND_BLOCK_IN)

def _map_axes_rect(row, col):
    """Figure-fraction [x0, y0, width, height] for sector column `col`
    (0 = leftmost sector) in stage row `row` (0 = Stage 1, top)."""
    x0_in = (_MAP_ROWLABEL_W_IN + _MAP_LEFT_MARGIN_IN
             + col * (_map_axwidth_in + _MAP_COL_GAP_IN))
    row0_y0_in = _MAP_FIG_HEIGHT - _MAP_TOP_MARGIN_IN - _MAP_TITLE_BAND_IN - _map_axheight_in
    y0_in = row0_y0_in - row * (_map_axheight_in + _MAP_ROW_GAP_IN)
    return [x0_in / _MAP_FIG_WIDTH, y0_in / _MAP_FIG_HEIGHT,
            _map_axwidth_in / _MAP_FIG_WIDTH, _map_axheight_in / _MAP_FIG_HEIGHT]

def _draw_row_label(fig, row, text):
    """Rotated 'Stage N (year)' label in the reserved left-hand band,
    vertically centered on stage row `row`'s axes."""
    y0_in  = _map_axes_rect(row, 0)[1] * _MAP_FIG_HEIGHT
    mid_y_in = y0_in + _map_axheight_in / 2
    x_in = _MAP_ROWLABEL_W_IN / 2
    fig.text(x_in / _MAP_FIG_WIDTH, mid_y_in / _MAP_FIG_HEIGHT, text,
              rotation=90, ha="center", va="center",
              fontsize=17, fontweight="bold", color="#333333")

def _draw_size_legend(fig, fig_width=_MAP_FIG_WIDTH, fig_height=_MAP_FIG_HEIGHT):
    """Hand-built size legend: title text row + a row of circles/labels, each
    on its own fixed physical band so nothing can overlap regardless of how
    big the largest (1.0x overall max) marker is. Entries are sized from
    their actual content width (marker radius + label text) and the whole
    row is centered as a compact block, rather than being stretched to span
    the full figure width. A border box is drawn tightly around the title +
    entries (not the full figure width) so the legend reads as one unit.
    fig_width/fig_height default to the 3-row combined-figure dimensions but
    can be overridden (e.g. by the 2x3 GIF-frame figure, which is a different
    size but uses the exact same legend content/scaling)."""
    legend_ax = fig.add_axes([0, 0, 1, _MAP_LEGEND_BLOCK_IN / fig_height])
    legend_ax.set_xlim(0, fig_width); legend_ax.set_ylim(0, 1)  # x in inches for exact spacing
    legend_ax.axis("off")
    title_y = 1 - (_MAP_LEGEND_TOP_PAD_IN + _MAP_LEGEND_TITLE_H_IN / 2) / _MAP_LEGEND_BLOCK_IN
    legend_ax.text(fig_width / 2, title_y, "Electricity Increase (TWh)",
                    ha="center", va="center", fontsize=17, color="black",
                    transform=legend_ax.transData)
    row_y = (_MAP_LEGEND_ROW_H_IN / 2) / _MAP_LEGEND_BLOCK_IN

    sizes_leg = _bubble_size(pd.Series(_LEGEND_VALS), _overall_max, _LEGEND_SCALE).values
    diam_in   = 2 * np.sqrt(np.asarray(sizes_leg) / np.pi) / 72     # true marker diameter, per entry
    label_in  = [0.11 * (len(f"{v:.1f} TWh" if v >= 1 else f"{v:.2f} TWh")) for v in _LEGEND_VALS]
    entry_gap_in = 0.35   # gap between one entry's label and the next entry's circle
    # each slot only needs to be as wide as its own marker + a little pad
    # before the label, the label itself, then the gap to the next entry
    slot_w_in = [max(d, 0.18) + 0.12 + lw + entry_gap_in for d, lw in zip(diam_in, label_in)]
    total_w_in = sum(slot_w_in)
    start_x_in = (fig_width - total_w_in) / 2

    x_in = start_x_in
    for v, s, d, sw in zip(_LEGEND_VALS, sizes_leg, diam_in, slot_w_in):
        cx_in = x_in + max(d, 0.18) / 2
        legend_ax.scatter([cx_in], [row_y], s=[s], color="grey", edgecolors="white",
                           alpha=0.8, transform=legend_ax.transData, clip_on=False)
        label = f"{v:.1f} TWh" if v >= 1 else f"{v:.2f} TWh"
        legend_ax.text(x_in + max(d, 0.18) + 0.12, row_y, label, ha="left", va="center",
                        fontsize=14, transform=legend_ax.transData)
        x_in += sw
    entries_right_in = x_in - entry_gap_in   # drop the trailing gap after the last entry

    # Border box around the whole legend (title + entries), sized to content
    # rather than the full figure width, with a small uniform margin.
    _box_pad_in = 0.20
    _box_left_in  = start_x_in - _box_pad_in
    _box_right_in = entries_right_in + _box_pad_in
    _box_top_y    = 1 - 0.04 / _MAP_LEGEND_BLOCK_IN
    _box_bottom_y = 0.04 / _MAP_LEGEND_BLOCK_IN
    legend_ax.add_patch(mpatches.FancyBboxPatch(
        (_box_left_in, _box_bottom_y),
        _box_right_in - _box_left_in, _box_top_y - _box_bottom_y,
        boxstyle="square,pad=0", linewidth=1.0, edgecolor="#888888",
        facecolor="none", transform=legend_ax.transData, clip_on=False))

def plot_elec_increase_map_combined(df_sc, scenario_key, out_path):
    """One landscape PNG per scenario: 3 rows (Stage 1 top, Stage 2 middle,
    Stage 3 bottom) x 6 columns (one per sector). Sector-name column headers
    are drawn once, above row 0 only; each row instead gets a rotated
    'Stage N (year)' label in a reserved band on the left. A single shared
    bubble-size legend sits at the bottom of the whole figure. No scenario
    name is drawn on the figure itself — that distinction is carried by the
    output file name.
    """
    fig = plt.figure(figsize=(_MAP_FIG_WIDTH, _MAP_FIG_HEIGHT))
    for row, stage in enumerate(_MAP_STAGES):
        stage_df = df_sc[df_sc["stage"] == stage].dropna(subset=["Latitude", "Longitude"]).copy()
        axes = [fig.add_axes(_map_axes_rect(row, col)) for col in range(_MAP_NCOLS)]
        for col, (ax, sector) in enumerate(zip(axes, MAP_SECTORS)):
            sub   = stage_df[stage_df["sector"].astype(str).str.lower() == sector].copy()
            color = SECTOR_COLORS_HEX.get(sector, "#457B9D")
            if _HAS_SHP and provinces_gdf is not None:
                try:
                    # Single .plot() call with both facecolor and edgecolor,
                    # rather than a separate fill pass plus a
                    # provinces_gdf.boundary.plot() pass, halves the GEOS
                    # geometry traversals per subplot and avoids a GEOSException
                    # some environments raise on the separate .boundary.plot()
                    # call.
                    provinces_gdf.plot(ax=ax, facecolor="#F0F0F0",
                                        edgecolor="#555555", linewidth=0.5, zorder=1)
                except Exception as _map_e:
                    # Degrade gracefully for this one subplot instead of taking
                    # down the whole Stage 12 loop.
                    print(f"  [WARNING] Province boundary draw failed for "
                          f"{scenario_key} stage {stage} sector '{sector}': {_map_e}")
                    ax.set_facecolor("#F0F0F0")
            else:
                ax.set_facecolor("#F0F0F0")
            if not sub.empty:
                sizes = _bubble_size(sub["Elec_Increase_TWh"], _overall_max, _LEGEND_SCALE)
                ax.scatter(sub["Longitude"], sub["Latitude"], s=sizes, color=color,
                           alpha=0.72, edgecolors="white", linewidths=0.6, zorder=10,
                           clip_on=False)
            ax.set_xlim(*_MAP_XLIM); ax.set_ylim(*_MAP_YLIM)
            ax.set_aspect(_MAP_LON_ASPECT_CORRECTION)
            ax.set_xticks([]); ax.set_yticks([])
            ax.set_frame_on(False)
            if row == 0:
                ax.set_title(sector.replace("_", " ").title(), fontsize=20,
                             fontweight="bold", color=color, pad=4)
        _draw_row_label(fig, row,
                        f"Stage {stage} ({STAGE_META[stage]['title'].split('(')[1].split(')')[0]})")
    _draw_size_legend(fig)
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved: {out_path}")


# ── Single-stage frame layout, for the animated GIF ──────────────────────
# 2 rows x 3 sector columns per frame (rather than 1 row x 6, which was too
# narrow/small to read on a presentation slide). Row 1 = first 3 sectors
# (Cement, Chemicals, Iron and Steel), Row 2 = last 3 (Other Manufacturing,
# Pulp and Paper, Smelting and Refining) — MAP_SECTORS' existing order,
# just split in half. Panel size (_map_axwidth_in/_map_axheight_in) is
# reused as-is from the combined-figure layout above so a GIF frame's
# individual panels look identical to the static combined figure's, just
# re-arranged into a more compact, presentation-friendly grid.
_GIF_NCOLS = 3
_GIF_SECTOR_ROWS = [MAP_SECTORS[0:3], MAP_SECTORS[3:6]]
_GIF_NROWS = len(_GIF_SECTOR_ROWS)
_GIF_FIG_WIDTH        = (_MAP_LEFT_MARGIN_IN + _GIF_NCOLS * _map_axwidth_in
                          + (_GIF_NCOLS - 1) * _MAP_COL_GAP_IN + _MAP_RIGHT_MARGIN_IN)
_GIF_TITLE_BAND_IN    = 0.50   # "Stage N (year) – ..." banner across the top of the frame
_GIF_SECTOR_HEADER_IN = _MAP_TITLE_BAND_IN   # sector-name headers, drawn above EVERY row here
                                               # (unlike the combined figure, each GIF-frame row
                                               # has different sectors, so headers can't be shared)
_GIF_FIG_HEIGHT       = (_MAP_TOP_MARGIN_IN + _GIF_TITLE_BAND_IN
                          + _GIF_NROWS * (_GIF_SECTOR_HEADER_IN + _map_axheight_in)
                          + (_GIF_NROWS - 1) * _MAP_ROW_GAP_IN
                          + _MAP_BOTTOM_PAD_IN + _MAP_LEGEND_BLOCK_IN)


def _gif_axes_rect(row, col):
    """Figure-fraction [x0, y0, width, height] for sector grid position
    (row, col) in the 2x3 GIF-frame figure (row 0 = top)."""
    x0_in = _MAP_LEFT_MARGIN_IN + col * (_map_axwidth_in + _MAP_COL_GAP_IN)
    row0_y0_in = (_GIF_FIG_HEIGHT - _MAP_TOP_MARGIN_IN - _GIF_TITLE_BAND_IN
                  - _GIF_SECTOR_HEADER_IN - _map_axheight_in)
    y0_in = row0_y0_in - row * (_GIF_SECTOR_HEADER_IN + _map_axheight_in + _MAP_ROW_GAP_IN)
    return [x0_in / _GIF_FIG_WIDTH, y0_in / _GIF_FIG_HEIGHT,
            _map_axwidth_in / _GIF_FIG_WIDTH, _map_axheight_in / _GIF_FIG_HEIGHT]


def plot_elec_increase_map_gif_frame(df_sc, scenario_key, stage, dpi=150):
    """One landscape image frame: 2 rows x 3 sector columns (all 6
    subsectors), for a single stage — one frame of the animated
    electricity-increase GIF. A large 'Stage N (year) – ...' banner sits
    across the top (standing in for the combined figure's row label, since a
    lone frame has no other stage-rows around it to distinguish it from).
    Uses the exact same panel size, bubble-size scaling (_overall_max is
    shared across scenarios/stages, so bubbles are directly comparable
    frame-to-frame), sector colors, and legend as
    plot_elec_increase_map_combined() above, so the GIF reads as a moving
    version of that same static figure, just re-gridded 3-wide instead of
    6-wide. Rendered at a lower dpi than the print-quality combined PNG (150
    vs. 300) to keep the final GIF file size reasonable for e.g. dropping
    straight into presentation slides. Returns an in-memory PIL Image rather
    than writing a frame file to disk, since individual frames aren't
    needed as standalone outputs."""
    stage_df = df_sc[df_sc["stage"] == stage].dropna(subset=["Latitude", "Longitude"]).copy()
    fig = plt.figure(figsize=(_GIF_FIG_WIDTH, _GIF_FIG_HEIGHT))
    fig.text(0.5, 1 - (_MAP_TOP_MARGIN_IN + _GIF_TITLE_BAND_IN / 2) / _GIF_FIG_HEIGHT,
              STAGE_META[stage]["title"], ha="center", va="center",
              fontsize=22, fontweight="bold", color="#222222")
    for row, sector_row in enumerate(_GIF_SECTOR_ROWS):
        axes = [fig.add_axes(_gif_axes_rect(row, col)) for col in range(_GIF_NCOLS)]
        for col, (ax, sector) in enumerate(zip(axes, sector_row)):
            sub   = stage_df[stage_df["sector"].astype(str).str.lower() == sector].copy()
            color = SECTOR_COLORS_HEX.get(sector, "#457B9D")
            if _HAS_SHP and provinces_gdf is not None:
                try:
                    provinces_gdf.plot(ax=ax, facecolor="#F0F0F0",
                                        edgecolor="#555555", linewidth=0.5, zorder=1)
                except Exception as _map_e:
                    print(f"  [WARNING] Province boundary draw failed for GIF frame "
                          f"{scenario_key} stage {stage} sector '{sector}': {_map_e}")
                    ax.set_facecolor("#F0F0F0")
            else:
                ax.set_facecolor("#F0F0F0")
            if not sub.empty:
                sizes = _bubble_size(sub["Elec_Increase_TWh"], _overall_max, _LEGEND_SCALE)
                ax.scatter(sub["Longitude"], sub["Latitude"], s=sizes, color=color,
                           alpha=0.72, edgecolors="white", linewidths=0.6, zorder=10,
                           clip_on=False)
            ax.set_xlim(*_MAP_XLIM); ax.set_ylim(*_MAP_YLIM)
            ax.set_aspect(_MAP_LON_ASPECT_CORRECTION)
            ax.set_xticks([]); ax.set_yticks([])
            ax.set_frame_on(False)
            ax.set_title(sector.replace("_", " ").title(), fontsize=20,
                         fontweight="bold", color=color, pad=4)
    _draw_size_legend(fig, fig_width=_GIF_FIG_WIDTH, fig_height=_GIF_FIG_HEIGHT)
    _buf = io.BytesIO()
    plt.savefig(_buf, dpi=dpi, bbox_inches="tight")
    plt.close()
    _buf.seek(0)
    return Image.open(_buf).convert("RGB")


def build_folium_map(df_sc, stage, scenario_key, out_path):
    stage_df = (df_sc[(df_sc["stage"] == stage) & (df_sc["Elec_Increase_TWh"] > 0)]
                .dropna(subset=["Latitude", "Longitude"]).copy())
    m = folium.Map(location=[56.0, -96.0], zoom_start=4, tiles=None, control_scale=True)
    # Add the basemap as its own named TileLayer rather than passing the raw
    # tile URL straight to folium.Map(tiles=...): Folium defaults to using
    # that URL (key and all) as the layer's visible label in the layer
    # control otherwise, which both leaks the API key on-screen and eats a
    # huge amount of space. control=False additionally drops it from the
    # layer-control panel entirely — with only one basemap there's nothing
    # useful to toggle it against, so no radio button is needed at all.
    folium.TileLayer(tiles=_CARTO_POSITRON_TILES, attr=_CARTO_ATTR,
                      name="CARTO Positron", control=False).add_to(m)
    for sector in MAP_SECTORS:
        sub   = stage_df[stage_df["sector"].astype(str).str.lower() == sector].copy()
        if sub.empty:
            continue
        color = SECTOR_COLORS_HEX.get(sector, "#457B9D")
        fg    = folium.FeatureGroup(name=sector.replace("_", " ").title(), show=True)
        for _, row in sub.iterrows():
            lat      = float(row["Latitude"])
            lon      = float(row["Longitude"])
            fac_name = str(row.get("facility_name", "N/A"))
            prov     = str(row.get("province", str(row.get("prov_full", "N/A"))))
            fac_id   = str(row.get("facility_id", "N/A"))
            co2_t    = row.get("total_co2eq_t", np.nan)
            elec_twh = float(row["Elec_Increase_TWh"])
            co2_str  = f"{co2_t:,.0f} t CO\u2082e" if pd.notna(co2_t) else "N/A"
            elec_str = f"{elec_twh:.4f} TWh"
            popup_html = f"""
            <div style="font-family:Arial,sans-serif;font-size:13px;
                        min-width:260px;max-width:340px;line-height:1.55">
              <b style="font-size:15px;color:{color}">{fac_name}</b><br>
              <hr style="margin:4px 0">
              <b>GHGRP ID:</b> {fac_id}<br>
              <b>Province:</b> {prov}<br>
              <b>Sector:</b> {sector.replace("_"," ").title()}<br>
              <b>Lat / Lon:</b> {lat:.4f} / {lon:.4f}<br>
              <hr style="margin:4px 0">
              <b>Total CO&#8322;e emissions:</b> {co2_str}<br>
              <b style="color:{color}">Electricity increase
              ({STAGE_META[stage]['title'].split('–')[0].strip()}):</b>
              {elec_str}
            </div>
            """
            folium.CircleMarker(
                location=[lat, lon],
                radius=_folium_radius(elec_twh, _overall_max),
                color="white", weight=0.8, fill=True,
                fill_color=color, fill_opacity=0.78,
                tooltip=folium.Tooltip(
                    f"<b>{fac_name}</b><br>{prov}<br>Elec ↑ {elec_twh:.4f} TWh",
                    sticky=True),
                popup=folium.Popup(popup_html, max_width=360),
            ).add_to(fg)
        fg.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    legend_html = """
    <div style="position:fixed;bottom:30px;right:15px;z-index:1000;
                background:white;padding:10px 14px;border-radius:8px;
                box-shadow:0 2px 6px rgba(0,0,0,.3);font-family:Arial;font-size:13px">
      <b>Sector</b><br>
    """
    for sec in MAP_SECTORS:
        c = SECTOR_COLORS_HEX.get(sec, "#888")
        legend_html += (
            f'<span style="display:inline-block;width:13px;height:13px;'
            f'border-radius:50%;background:{c};margin-right:5px;'
            f'vertical-align:middle"></span>{sec.replace("_"," ").title()}<br>')
    legend_html += "</div>"
    m.get_root().html.add_child(folium.Element(legend_html))
    m.save(out_path)
    print(f"  Saved: {out_path}")


_map_dir = OUTPUT_DIR / "Elec_Increase_Maps"
_map_dir.mkdir(exist_ok=True)

for _sc_key in ["Current", "Global_Net_Zero"]:
    plot_elec_increase_map_combined(
        df_sc=_stage_dfs[_sc_key], scenario_key=_sc_key,
        out_path=str(_map_dir / f"ElecIncrease_AllStages_{_sc_key}.png"))
    for _stage_num in [1, 2, 3]:
        _suffix = STAGE_META[_stage_num]["file_suffix"]
        build_folium_map(
            df_sc=_stage_dfs[_sc_key], stage=_stage_num, scenario_key=_sc_key,
            out_path=str(_map_dir / f"ElecIncrease_{_suffix}_{_sc_key}.html"))

# ── Animated GIF: 2 rows x 3 sector panels per frame, cycling
# Stage 1 -> Stage 2 -> Stage 3. Only ONE scenario is rendered -- Current
# Measures and Global Net-Zero produce near-identical bubble PATTERNS at
# this sector/geography resolution (their difference shows up in grid
# emission factors and MAC, not in WHERE the electricity increase happens),
# so a second near-duplicate GIF wouldn't add much for a presentation.
# Global Net-Zero is used since it's the scenario under which Stage 2/3
# electrification becomes cost-competitive (see Stage 8b's
# scenario_sensitivity_results.xlsx), so the growing bubbles across frames
# tell a more complete adoption story. Frames are built in memory (never
# written to disk individually) and assembled directly into the GIF.
_GIF_SCENARIO = "Global_Net_Zero"
_gif_frames = [
    plot_elec_increase_map_gif_frame(df_sc=_stage_dfs[_GIF_SCENARIO],
                                      scenario_key=_GIF_SCENARIO, stage=_stage_num)
    for _stage_num in [1, 2, 3]
]
_gif_out_path = OUTPUT_DIR / "FigMap_ElecIncrease_AllStages_AllSectors.gif"
_gif_frames[0].save(
    _gif_out_path, format="GIF", save_all=True,
    append_images=_gif_frames[1:], duration=2000, loop=0, optimize=True)
for _f in _gif_frames:
    _f.close()
print(f"  Saved: {_gif_out_path.name}  "
      f"(animated Stage 1 -> 2 -> 3, {_GIF_SCENARIO} scenario, 3x2 sector grid per frame, "
      f"2s/frame, loops)")

print(f"  All maps saved to: {_map_dir}/")
print("✓ Stage 12 complete.")

print("\n" + "=" * 70)
print("ALL OUTPUTS — COMPLETE MANIFEST")
print(f"  All files below are written to: {OUTPUT_DIR}")
print("  us_proxy_breakeven_results.xlsx  (Stage 2d: CA-proxy, ISO-region grid EF)")
print("  final_ca_facility_results.xlsx")
print("    Sheets: Facility_LCOH_Combined, Facility_Breakeven_CA_EF,")
print("            US_Proxy_Breakeven_US_EF, NAICS_BoilerProcess_Reference,")
print("            Fuel_Allocation_Report, Stage3_Provincial_Recon")
print("  ca_us_matched_facilities.xlsx")
print("    Sheets: Facility_Match, CHP_Scope_Decisions,")
print("            Other_Emissions_Disentangled")
print("  --- Stage 4b ---")
print("  fuel_reconciliation_provincial.xlsx")
print("  Fig_Provincial_Reconciliation.png")
print("  --- Stage 5 ---")
print("  FigJ_LCOH_NGvsElectrode_Canada_Grid.png  (2 scenarios x 3 years, shared legend)")
print("  FigJ_LCOH_mean_values.xlsx  (heat-weighted mean + facility p25/p75 behind FigJ)")
print("  FigJ_LCOH_NGvsElectrode_Canada_Grid_UnweightedMean.png / FigJ_LCOH_mean_values_UnweightedMean.xlsx  (unweighted-mean variant)")
print("  FigJ2_LCOH_Boxplot_by_Sector.png  (2 scenarios x 3 years, facility-level spread; diamond = heat-weighted mean)")
print("  FigJ2_LCOH_facility_values.xlsx")
print("    Sheets: Facility_LCOH_by_Subsector, Median_Mean_LCOH_by_Subsector")
print("  fig2_breakeven_margin_heatmap.png  (Canadian breakeven grid-EF margin by province and year)")
print("  --- Stage 6 ---")
print("  fossil_fuel_change_results.xlsx")
print("    Sheets: National_FF_Summary, Province_FF_Summary,")
print("            Facility_FF_Changes, Fossil_Intensity_Reference")
print("  FigA_FF_Displaced_vs_Added.png")
print("  --- Stage 7 ---")
print("  electrification_potential.xlsx")
print("    Sheets: National_Summary, Province_Breakdown, Sector_Breakdown")
print("  FigF_CA_Heat_Demand_by_Temperature.png")
print("  FigF_Heat_Demand_by_Temperature_data.xlsx")
print("  Fig_CA_Heat_Demand_by_Subsector_and_Province.png  (subsector bars stacked by province)")
print("  Fig_CA_Heat_Demand_by_Subsector_and_Province_data.xlsx")
print("  provincial_industrial_heat_by_subsector.xlsx  (Sheets: Heat by Province, Tier Detail, Notes)")
print("  --- Stage 8 ---")
print("  mac_results.xlsx")
print("    Sheets: Facility_MAC (unfiltered), Sector_MAC / Province_MAC (IQR-filtered, matches FigM1-M6),")
print("            Sector_MAC_Raw / Province_MAC_Raw (unfiltered aggregates),")
print("            Quadrant_by_Province, Quadrant_by_Sector, IQR_Filter_Summary")
print("  FigM1_MAC_by_Subsector.png          (IQR-filtered grouped bar chart)")
print("  FigM2_MAC_by_Province.png           (IQR-filtered grouped bar chart)")
print("  FigM3_MAC_Boxplot_Subsector.png     (facility-level boxplots)")
print("  FigM4_MAC_Boxplot_Province.png      (facility-level boxplots)")
print("  FigM5_MAC_Curve_Sector.png          (aggregated MAC curves, Current top row / Net-Zero bottom row)")
print("  FigM6_MAC_Curve_Province.png        (aggregated MAC curves, Current top row / Net-Zero bottom row)")
print("  --- Stage 8b (scenario-bundle sensitivity: Optimistic/Pessimistic) ---")
print("  scenario_sensitivity_results.xlsx")
print("    Sheets: Assumptions, National_by_Stage, MedHigh_Tier_Isolated, Electrification_Potential")
print("  FigS1_Scenario_Sensitivity_MAC_by_Stage.png            (national cumulative all-tier MAC, 4 bundles)")
print("  FigS2_Scenario_Sensitivity_MAC_Boxplot.png             (facility-level MAC distribution, 4 bundles)")
print("  --- Stage 8c (one-at-a-time parameter sensitivity) ---")
print("  oat_sensitivity_results.xlsx")
print("    Sheets: Assumptions, National_by_Stage, Facility_MAC")
print("  FigS4_OAT_Sensitivity_MAC_Boxplot.png                  (tornado diagram, facility-level Stage 3 MAC distribution, one panel per baseline scenario, Med/High CAPEX/efficiency/discount rate swept one at a time)")
print("  --- Stage 8d (price-model comparison: GCAM vs. AEO vs. CER) ---")
print("  FigP1_Price_Model_Comparison.png       (NG/Electricity price trajectories, GCAM vs. AEO vs. CER)")
print("  FigP2_ElecNG_Ratio_by_Model.png        (Electricity:Natural-Gas price ratio, GCAM vs. AEO vs. CER)")
print("  FigP3_MAC_by_PriceModel.png            (national Stage 3 MAC, GCAM vs. AEO vs. CER)")
print("  FigP3b_MAC_by_PriceModel_Bars.png      (aggregate Stage 3 MAC bars by province with facility-level 25th-75th pctile error bars, GCAM vs. AEO vs. CER)")
print("  FigP4a_LCOH_NGBoiler_by_PriceModel.png  (facility-level Stage 3 NG boiler LCOH boxplots, GCAM vs. AEO vs. CER)")
print("  FigP4b_LCOH_Electrode_by_PriceModel.png (heat-weighted Stage 3 electrode boiler LCOH bars, GCAM vs. AEO vs. CER)")
print("  FigP5_MAC_vs_ElecNGRatio.png           (facility-level MAC distribution vs. elec:NG ratio, each box's own aggregate MAC marked)")
print("  FigP6_ElecFossil_PriceGap_by_Province.png (2050 electricity-minus-fossil-fuel price difference by province, GCAM vs. AEO vs. CER)")
print("  FigP7_MAC_vs_ElecFossil_PriceGap.png    (provincial aggregate Stage 3 MAC vs. that price difference)")
print("  FigP_PriceModel_data.xlsx")
print("    Sheets: price_trajectories, elec_to_ng_ratio, elec_to_ng_ratio_min_max,")
print("            MAC_national_by_model, LCOH_national_by_model, LCOH_facility_level")
print("  --- Stage 9 ---")
print("  peak_demand_increase_report.xlsx")
print("    Sheets: Baseline_National_Peak, Baseline_Province_Peak,")
print("            National_Peak_Increase, Province_Peak_Increase,")
print("            Subsector_Peak_Increase, Facility_Elec_Increase,")
print("            Province_Monthly_Load, Facility_Summary")
print("  load_profiles_monthly.xlsx")
print("    Sheets: Facility_Monthly, National_Monthly, Province_Monthly,")
print("            Sector_Monthly, Facility_Summary,")
print("            Province_Peak_Summary, National_Peak_Summary")
print("  load_profiles_unmatched_naics.xlsx")
print("  Fig_PeakDemand_Canada.png")
print("  Fig_ElecIncrease_Combined.png")
print("  FigL_Electricity_Demand_vs_Increase_Province.png  (baseline demand vs. electrification increase)")
print("  FigL_Electricity_Demand_by_Province_data.xlsx")
print("  FigLit_ElecTotal_vs_Literature.png     (our total industrial electricity demand vs. O'Keefe et al. 2025)")
print("  Fig_LoadProfile_DayOfWeek.png")
print("  --- Stage 10 ---")
print("  us_native_breakeven_results.xlsx")
print("  us_native_mac_results.xlsx")
print("    Sheets: Facility_MAC, Sector_MAC, State_MAC, Region_MAC,")
print("            Sector_MAC_Mean, State_MAC_Mean, Region_MAC_Mean")
print("  us_native_electrification_potential.xlsx")
print("    Sheets: National_Summary, Sector_Breakdown")
print("  --- Stage 11 ---")
print("  FigI_LCOH_Context_All.png  (CA vs US LCOH comparison)")
print("  FigG_Electrification_Potential_CA_vs_US.png")
print("  FigH_MAC_US_by_Region.png")
print("  --- Stage 12 ---")
print("  Elec_Increase_Maps/")
print("    ElecIncrease_AllStages_{scenario}.png  (static maps, 1 file per scenario: Stage 1 top / Stage 2 middle / Stage 3 bottom)")
print("    ElecIncrease_{stage}_{scenario}.html   (interactive Folium maps, 3 stages x 2 scenarios)")
print("  FigMap_ElecIncrease_AllStages_AllSectors.gif  (animated, Stage 1 -> 2 -> 3, Global Net-Zero scenario, 3x2 sector grid per frame)")
print("=" * 70)
print("✓ All done.")
