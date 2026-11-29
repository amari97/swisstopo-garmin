"""The preview renderer on a tiny hand-written map: load, gate detail by zoom, shade, sheet."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image, ImageChops
from pyproj import Transformer
from rasterio.transform import from_origin

from swisstopo_garmin.garmin.style import LINES, POLYGONS
from swisstopo_garmin.preview import PX, VIEWS, render_views
from swisstopo_garmin.preview.osmdata import Osm, load
from swisstopo_garmin.preview.render import render_panel
from swisstopo_garmin.preview.rules import (
    LINE_ORDER,
    LINE_RULES,
    POLY_ORDER,
    POLY_RULES,
)

CENTER = (9.0, 46.8)
WINDOW = (8.9, 46.7, 9.1, 46.9)
HALF_M = 400.0  # what the sheet's closest zoom shows

OSM_XML = """<?xml version="1.0" encoding="UTF-8"?>
<osm version="0.6">
 <node id="1" lat="46.8" lon="8.996"/><node id="2" lat="46.8" lon="9.004"/>
 <node id="3" lat="46.801" lon="9.001"/><node id="4" lat="46.801" lon="9.0014"/>
 <node id="5" lat="46.8014" lon="9.0014"/><node id="6" lat="46.8014" lon="9.001"/>
 <node id="7" lat="46.797" lon="8.997"/><node id="8" lat="46.797" lon="9.003"/>
 <node id="9" lat="46.795" lon="9.003"/><node id="10" lat="46.795" lon="8.997"/>
 <node id="11" lat="46.803" lon="9.002"><tag k="natural" v="peak"/>
  <tag k="name" v="Piz Test"/><tag k="ele" v="3000"/></node>
 <node id="12" lat="46.799" lon="8.998"><tag k="place" v="village"/>
  <tag k="name" v="Dorf"/></node>
 <node id="13" lat="47.5" lon="9.5"><tag k="natural" v="peak"/><tag k="name" v="Far"/></node>
 <way id="1"><nd ref="1"/><nd ref="2"/><tag k="highway" v="primary"/></way>
 <way id="2"><nd ref="3"/><nd ref="4"/><nd ref="5"/><nd ref="6"/><nd ref="3"/>
  <tag k="building" v="yes"/></way>
 <way id="3"><nd ref="7"/><nd ref="8"/><nd ref="9"/><nd ref="10"/><nd ref="7"/>
  <tag k="landuse" v="forest"/></way>
</osm>
"""


def write_osm(tmp_path: Path) -> Path:
    path = tmp_path / "area.osm"
    path.write_text(OSM_XML, encoding="utf-8")
    return path


def without_detail(osm: Osm) -> Osm:
    """The same map with only what is already drawn at the zoomed-out resolution."""
    ways = [(r, t) for r, t in osm.ways if t.get("highway") == "primary"]
    return replace(osm, ways=ways, pois=[])


def differs(a: Image.Image, b: Image.Image) -> bool:
    return ImageChops.difference(a, b).getbbox() is not None


def test_loader_reads_nodes_ways_and_only_the_pois_inside_the_window(tmp_path: Path) -> None:
    osm = load(write_osm(tmp_path), WINDOW)
    assert len(osm.nodes) == 13 and len(osm.ways) == 3 and osm.rels == []
    names = {t.get("name") for _, t in osm.pois}
    assert names == {"Piz Test", "Dorf"}  # the far peak is outside the window
    assert any(t.get("highway") == "primary" for _, t in osm.ways)


def test_rules_only_name_styles_that_exist_and_are_all_drawn() -> None:
    line_names, poly_names = {s.name for s in LINES}, {s.name for s in POLYGONS}
    assert {r.style for r in LINE_RULES} <= line_names
    assert {r.style for r in POLY_RULES} <= poly_names
    # a style missing from the draw order would silently never be painted
    assert {r.style for r in LINE_RULES} <= set(LINE_ORDER)
    assert {r.style for r in POLY_RULES} <= set(POLY_ORDER)


def test_zooming_out_drops_detail_and_zooming_in_adds_it(tmp_path: Path) -> None:
    osm = load(write_osm(tmp_path), WINDOW)
    out = render_panel(osm, CENTER, HALF_M, 18)
    close = render_panel(osm, CENTER, HALF_M, 24)
    assert out.size == close.size == (PX, PX)
    # at resolution 18 only the road is drawn: it matches the map with the detail removed
    assert not differs(out, render_panel(without_detail(osm), CENTER, HALF_M, 24))
    assert differs(out, close)  # buildings, forest, labels and the summit show up zoomed in
    empty = render_panel(Osm({}, [], [], []), CENTER, HALF_M, 24)
    assert differs(out, empty)  # and the road itself is drawn at the coarse level


def test_hill_shading_changes_the_picture(tmp_path: Path) -> None:
    osm = load(write_osm(tmp_path), WINDOW)
    cx, cy = Transformer.from_crs(4326, 2056, always_xy=True).transform(*CENTER)
    size = 400  # 4 km of 10 m cells around the centre
    z = 1000.0 + np.add.outer(np.arange(size) * 4.0, np.sin(np.arange(size) / 9.0) * 30.0)
    dem = tmp_path / "dem.tif"
    with rasterio.open(
        dem, "w", driver="GTiff", height=size, width=size, count=1, dtype="float32",
        crs="EPSG:2056", transform=from_origin(cx - 2000, cy + 2000, 10, 10),
    ) as ds:  # fmt: skip
        ds.write(z.astype("float32"), 1)
    flat = render_panel(osm, CENTER, HALF_M, 24)
    shaded = render_panel(osm, CENTER, HALF_M, 24, dem=dem)
    assert differs(flat, shaded)


def test_sheet_has_one_panel_per_zoom_level_at_the_watch_size(tmp_path: Path) -> None:
    out = render_views(write_osm(tmp_path), CENTER, tmp_path / "sheet.png")
    sheet = Image.open(out)
    scale, pad, head = 2, 8, 22
    assert sheet.size == (len(VIEWS) * (PX * scale + pad) + pad, PX * scale + head + pad)
    assert sheet.getbbox() is not None
    assert len(sheet.getcolors(maxcolors=1_000_000) or []) > 5  # drawn, not a blank sheet
