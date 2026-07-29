"""
10_bubble_maps_and_output_manifest_stage12.py

STAGE 12 — Electricity-increase bubble maps (static PNG via matplotlib +
interactive Folium HTML) by sector/province, plus the final printed manifest of
every output file the pipeline produces.

CORE LOGIC: mostly presentation logic — the Folium marker radius/color scaling
that translates electricity-increase values into map visuals.

This file is one stage in a 12-file pipeline (01-10, with 03/08 split into
a/b parts). Normally it is executed by main.py. However, the AUTO-CHAIN mechanism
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
# forward reference that is perfectly valid in the original single-file
# script since Python resolves function globals at call time). Using the
# same dict object throughout — and cascading via exec at every link — means
# every function ends up bound to this one namespace, exactly like the
# original monolithic script. Full accumulated namespace threads forward
# automatically. Names this file specifically relies on:
#   Path, SC_LABELS, _find_col, ca_naics_col, ca_name_col, em_col, ff_all, folium, gpd, np, pd, plt, prov_col, scale, sizing_df, stage
# ═════════════════════════════════════════════════════════════════════════
import pathlib as _pathlib

_STAGE_DIR = _pathlib.Path(__file__).resolve().parent
_PREV_STAGE = _STAGE_DIR / '09_us_native_and_comparison_stage10_11.py'

_REQUIRED_NAMES = [
    'Path',
    'SC_LABELS',
    '_find_col',
    'ca_naics_col',
    'ca_name_col',
    'em_col',
    'ff_all',
    'folium',
    'gpd',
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
# original monolithic script (e.g. loop/helper variables inside def bodies),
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

# STAGE 12 – ELECTRICITY INCREASE BUBBLE MAPS
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STAGE 12 – Electricity Increase Bubble Maps (static PNG + interactive HTML)")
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
for _sc in ["Current", "Canada_Net_Zero"]:
    _frames = []
    for _stage_num, _year, _elec_col in [
        (1, 2030, "Stage1_Elec_Increase_PJ"),
        (2, 2040, "Stage2_Elec_Increase_PJ"),
        (3, 2050, "Stage3_Elec_Increase_PJ"),
    ]:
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

# Grid/spacing layout for the 2x3 sector panel. Every panel uses a fixed
# (non-1:1, geographically-corrected — see _MAP_LON_ASPECT_CORRECTION below)
# aspect ratio over a fixed lon/lat extent, so matplotlib's default
# adjustable="box" behavior SHRINKS each axes' bounding box to match that
# aspect ratio whenever the grid cell it's handed isn't already that shape,
# then centers the shrunken box inside the leftover space. Relying on
# plt.subplots()/subplots_adjust's fractional hspace to control the resulting
# gap is unreliable — it can flip from "too much whitespace between rows" to
# "row-2 titles overlapping row-1 bubbles" for a small change in fig size,
# because hspace is a fraction of the (variable, shrink-adjusted) axes height
# rather than a fixed amount of room. Instead every axes here is placed with
# fig.add_axes() at an explicit position computed in inches, so the title
# band above each row and the row-to-row gap are fixed physical sizes
# regardless of how the aspect-driven box-shrink plays out.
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

_MAP_NCOLS, _MAP_NROWS   = 3, 2
_MAP_FIG_WIDTH           = 16.0
_MAP_LEFT_MARGIN_IN      = 0.05
_MAP_RIGHT_MARGIN_IN     = 0.05
_MAP_COL_GAP_IN          = 0.25   # horizontal gap between adjacent sector panels
_MAP_TITLE_BAND_IN       = 0.34   # room reserved above EVERY row for its sector titles
_MAP_TOP_MARGIN_IN       = 0.06   # thin pad above the row-1 titles
_MAP_ROW_GAP_IN          = 0.10   # breathing room between row-1 axes bottom and row-2's title band
_MAP_BOTTOM_PAD_IN       = 0.10   # pad between row-2 axes bottom and the legend block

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
_MAP_LEGEND_TOP_PAD_IN   = 0.16   # gap between row-2 axes bottom and the legend title text
_MAP_LEGEND_TITLE_H_IN   = 0.26   # "Electricity Increase (TWh)" text row
_MAP_LEGEND_TITLE_GAP_IN = 0.10   # gap between the title text and the marker row
_MAP_LEGEND_ROW_PAD_IN   = 0.12   # breathing room above/below the largest circle
_MAP_LEGEND_ROW_H_IN     = _MAP_LEGEND_MAX_DIAM_IN + 2 * _MAP_LEGEND_ROW_PAD_IN
_MAP_LEGEND_BLOCK_IN     = (_MAP_LEGEND_TOP_PAD_IN + _MAP_LEGEND_TITLE_H_IN
                             + _MAP_LEGEND_TITLE_GAP_IN + _MAP_LEGEND_ROW_H_IN)

_map_axwidth_in  = (_MAP_FIG_WIDTH - _MAP_LEFT_MARGIN_IN - _MAP_RIGHT_MARGIN_IN
                     - (_MAP_NCOLS - 1) * _MAP_COL_GAP_IN) / _MAP_NCOLS
_map_axheight_in = _map_axwidth_in * _MAP_DATA_ASPECT
_MAP_FIG_HEIGHT  = (_MAP_TOP_MARGIN_IN + _MAP_TITLE_BAND_IN + _map_axheight_in
                     + _MAP_ROW_GAP_IN + _MAP_TITLE_BAND_IN + _map_axheight_in
                     + _MAP_BOTTOM_PAD_IN + _MAP_LEGEND_BLOCK_IN)

def _map_axes_rect(row, col):
    """Figure-fraction [x0, y0, width, height] for panel (row, col), row 0 = top."""
    x0_in = _MAP_LEFT_MARGIN_IN + col * (_map_axwidth_in + _MAP_COL_GAP_IN)
    row1_y0_in = _MAP_FIG_HEIGHT - _MAP_TOP_MARGIN_IN - _MAP_TITLE_BAND_IN - _map_axheight_in
    if row == 0:
        y0_in = row1_y0_in
    else:
        y0_in = row1_y0_in - _MAP_ROW_GAP_IN - _MAP_TITLE_BAND_IN - _map_axheight_in
    return [x0_in / _MAP_FIG_WIDTH, y0_in / _MAP_FIG_HEIGHT,
            _map_axwidth_in / _MAP_FIG_WIDTH, _map_axheight_in / _MAP_FIG_HEIGHT]

def _draw_size_legend(fig):
    """Hand-built size legend: title text row + a row of circles/labels, each
    on its own fixed physical band so nothing can overlap regardless of how
    big the largest (1.0x overall max) marker is. Entries are sized from
    their actual content width (marker radius + label text) and the whole
    row is centered as a compact block, rather than being stretched to span
    the full figure width. A border box is drawn tightly around the title +
    entries (not the full figure width) so the legend reads as one unit."""
    legend_ax = fig.add_axes([0, 0, 1, _MAP_LEGEND_BLOCK_IN / _MAP_FIG_HEIGHT])
    legend_ax.set_xlim(0, _MAP_FIG_WIDTH); legend_ax.set_ylim(0, 1)  # x in inches for exact spacing
    legend_ax.axis("off")
    title_y = 1 - (_MAP_LEGEND_TOP_PAD_IN + _MAP_LEGEND_TITLE_H_IN / 2) / _MAP_LEGEND_BLOCK_IN
    legend_ax.text(_MAP_FIG_WIDTH / 2, title_y, "Electricity Increase (TWh)",
                    ha="center", va="center", fontsize=12, color="black",
                    transform=legend_ax.transData)
    row_y = (_MAP_LEGEND_ROW_H_IN / 2) / _MAP_LEGEND_BLOCK_IN

    n = len(_LEGEND_VALS)
    sizes_leg = _bubble_size(pd.Series(_LEGEND_VALS), _overall_max, _LEGEND_SCALE).values
    diam_in   = 2 * np.sqrt(np.asarray(sizes_leg) / np.pi) / 72     # true marker diameter, per entry
    label_in  = [0.11 * (len(f"{v:.1f} TWh" if v >= 1 else f"{v:.2f} TWh")) for v in _LEGEND_VALS]
    entry_gap_in = 0.35   # gap between one entry's label and the next entry's circle
    # each slot only needs to be as wide as its own marker + a little pad
    # before the label, the label itself, then the gap to the next entry
    slot_w_in = [max(d, 0.18) + 0.12 + lw + entry_gap_in for d, lw in zip(diam_in, label_in)]
    total_w_in = sum(slot_w_in)
    start_x_in = (_MAP_FIG_WIDTH - total_w_in) / 2

    x_in = start_x_in
    for v, s, d, sw in zip(_LEGEND_VALS, sizes_leg, diam_in, slot_w_in):
        cx_in = x_in + max(d, 0.18) / 2
        legend_ax.scatter([cx_in], [row_y], s=[s], color="grey", edgecolors="white",
                           alpha=0.8, transform=legend_ax.transData, clip_on=False)
        label = f"{v:.1f} TWh" if v >= 1 else f"{v:.2f} TWh"
        legend_ax.text(x_in + max(d, 0.18) + 0.12, row_y, label, ha="left", va="center",
                        fontsize=11, transform=legend_ax.transData)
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

def plot_elec_increase_map(df_sc, stage, scenario_key, out_path):
    stage_df = df_sc[df_sc["stage"] == stage].dropna(subset=["Latitude", "Longitude"]).copy()
    fig = plt.figure(figsize=(_MAP_FIG_WIDTH, _MAP_FIG_HEIGHT))
    axes = [fig.add_axes(_map_axes_rect(i // _MAP_NCOLS, i % _MAP_NCOLS))
            for i in range(_MAP_NROWS * _MAP_NCOLS)]
    for ax, sector in zip(axes, MAP_SECTORS):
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
                       alpha=0.72, edgecolors="white", linewidths=0.6, zorder=10)
        ax.set_xlim(*_MAP_XLIM); ax.set_ylim(*_MAP_YLIM)
        ax.set_aspect(_MAP_LON_ASPECT_CORRECTION)
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_frame_on(False)
        ax.set_title(sector.replace("_", " ").title(), fontsize=14,
                     fontweight="bold", color=color, pad=4)
    _draw_size_legend(fig)
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved: {out_path}")

def build_folium_map(df_sc, stage, scenario_key, out_path):
    stage_df = (df_sc[(df_sc["stage"] == stage) & (df_sc["Elec_Increase_TWh"] > 0)]
                .dropna(subset=["Latitude", "Longitude"]).copy())
    m = folium.Map(location=[56.0, -96.0], zoom_start=4,
                   tiles="CartoDB positron", control_scale=True)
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

for _sc_key in ["Current", "Canada_Net_Zero"]:
    for _stage_num in [1, 2, 3]:
        _suffix = STAGE_META[_stage_num]["file_suffix"]
        plot_elec_increase_map(
            df_sc=_stage_dfs[_sc_key], stage=_stage_num, scenario_key=_sc_key,
            out_path=str(_map_dir / f"ElecIncrease_{_suffix}_{_sc_key}.png"))
        build_folium_map(
            df_sc=_stage_dfs[_sc_key], stage=_stage_num, scenario_key=_sc_key,
            out_path=str(_map_dir / f"ElecIncrease_{_suffix}_{_sc_key}.html"))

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
print("  --- Stage 6 ---")
print("  fossil_fuel_change_results.xlsx")
print("    Sheets: National_FF_Summary, Province_FF_Summary,")
print("            Facility_FF_Changes, Fossil_Intensity_Reference")
print("  FigA_FF_Displaced_vs_Added.png")
print("  --- Stage 7 ---")
print("  electrification_potential.xlsx")
print("    Sheets: National_Summary, Province_Breakdown, Sector_Breakdown")
print("  FigE_Electrification_Potential.png")
print("  FigF_CA_Heat_Demand_by_Temperature.png")
print("  --- Stage 8 ---")
print("  mac_results.xlsx")
print("    Sheets: Facility_MAC, Sector_MAC, Province_MAC,")
print("            Quadrant_by_Province, Quadrant_by_Sector")
print("  FigM1_MAC_by_Subsector.png          (IQR-filtered grouped bar chart)")
print("  FigM2_MAC_by_Province.png           (IQR-filtered grouped bar chart)")
print("  FigM3_MAC_Boxplot_Subsector.png     (facility-level boxplots)")
print("  FigM4_MAC_Boxplot_Province.png      (facility-level boxplots)")
print("  FigM5_MAC_Curve_Sector_Current.png  (aggregated MAC curves, reference style)")
print("  FigM6_MAC_Curve_Sector_NetZero.png")
print("  FigM7_MAC_Curve_Province_Current.png")
print("  FigM8_MAC_Curve_Province_NetZero.png")
print("  FigL_Electricity_Demand_vs_Increase_Province.png  (baseline demand vs. electrification increase)")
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
print("  Fig_PeakDemand_Province.png")
print("  Fig_PeakDemand_Canada.png")
print("  Fig_ElecIncrease_Province.png")
print("  Fig_ElecIncrease_Canada.png")
print("  Fig_ElecIncrease_Subsector_Canada.png")
print("  Fig_LoadProfile_Monthly.png")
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
print("  fig2_breakeven_margin_heatmap.png  (produced if breakeven columns present)")
print("  --- Stage 12 ---")
print("  Elec_Increase_Maps/")
print("    ElecIncrease_{stage}_{scenario}.png  (static maps, 3 stages x 2 scenarios)")
print("    ElecIncrease_{stage}_{scenario}.html (interactive Folium maps)")
print("=" * 70)
print("✓ All done.")