"""The pipeline end to end, with a fake source: no swisstopo data needed."""

import re
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import shapely

from swisstopo_garmin.convert import ConvertOptions, build_sources, convert_with
from swisstopo_garmin.features import Batch
from swisstopo_garmin.geometry import BBox
from swisstopo_garmin.layers.tlm import TLM_LAYERS

# LV95 coordinates near Davos (metres)
E0, N0 = 2_783_000.0, 1_187_000.0


class FakeSource:
    name = "fake"

    def batches(self, bbox: BBox | None) -> Iterator[Batch]:
        road = shapely.LineString([(E0, N0), (E0 + 100, N0 + 50), (E0 + 200, N0)])
        crossing = shapely.LineString([(E0 + 100, N0 + 50), (E0 + 100, N0 + 150)])  # shares a node
        yield Batch(
            "roads",
            "line",
            np.array([road, crossing, None], dtype=object),
            [{"highway": "path"}, {"highway": "track"}, {"highway": "path"}],
        )
        ring = shapely.Polygon(
            [(E0, N0), (E0 + 400, N0), (E0 + 400, N0 + 400), (E0, N0 + 400)],
            holes=[[(E0 + 100, N0 + 100), (E0 + 300, N0 + 100), (E0 + 300, N0 + 300)]],
        )
        yield Batch("wood", "polygon", np.array([ring], dtype=object), [{"landuse": "forest"}])
        yield Batch(
            "peaks",
            "point",
            np.array([shapely.Point(E0 + 50, N0 + 50)], dtype=object),
            [{"natural": "peak", "name": "Piz & <Test>"}],
        )


def test_fake_source_produces_a_dense_valid_osm_file(tmp_path: Path) -> None:
    out = tmp_path / "out.osm"
    opts = ConvertOptions(gpkg=tmp_path / "unused.gpkg", out=out)
    counts = convert_with(opts, sources=[FakeSource()])
    assert counts["roads"] == 2  # the None geometry was skipped
    assert counts["wood"] == 1 and counts["peaks"] == 1

    xml = out.read_text(encoding="utf-8")
    node_ids = [int(i) for i in re.findall(r'<node id="(\d+)"', xml)]
    assert node_ids == sorted(node_ids)
    assert node_ids[0] == 1 and len(set(node_ids)) == len(node_ids)  # dense, unique
    refs = {int(r) for r in re.findall(r'<nd ref="(\d+)"', xml)}
    assert refs <= set(node_ids)  # every way refers to an existing node
    assert 'k="name" v="Piz &amp; &lt;Test&gt;"' in xml  # special characters escaped
    assert "<relation" in xml and 'role="inner"' in xml  # the polygon with a hole
    assert counts["nodes"] == len(node_ids) - 1  # the point's own node is counted separately


def test_touching_features_share_a_node(tmp_path: Path) -> None:
    out = tmp_path / "out.osm"
    convert_with(ConvertOptions(gpkg=tmp_path / "x.gpkg", out=out), sources=[FakeSource()])
    xml = out.read_text(encoding="utf-8")
    ways = re.findall(r"<way [^>]*>((?:<nd [^>]*/>)+)", xml)
    first, second = ({int(r) for r in re.findall(r'ref="(\d+)"', w)} for w in ways[:2])
    assert len(first & second) == 1  # the crossing road meets the first at its middle vertex


def test_workdir_is_cleaned_up(tmp_path: Path) -> None:
    out = tmp_path / "out.osm"
    work = tmp_path / "work"
    convert_with(
        ConvertOptions(gpkg=tmp_path / "x.gpkg", out=out, workdir=work), sources=[FakeSource()]
    )
    assert not work.exists()


def test_sources_are_ordered_tlm_then_winter_then_dem(tmp_path: Path) -> None:
    dem = tmp_path / "dem.tif"
    dem.touch()
    opts = ConvertOptions(
        gpkg=tmp_path / "x.gpkg",
        out=tmp_path / "o.osm",
        winter_dir=tmp_path,
        dem=dem,
        contour_interval=20,
        slope_classes=True,
    )
    names = [s.name for s in build_sources(opts)]
    n = len(TLM_LAYERS)
    assert names[0] == "tlm_strassen_strasse" and names[n - 1] == "tlm_oev_haltestelle"
    assert names[n:] == ["ski_routes_2056", "snowshoe_routes_2056", "contours", "slope_zones"]


def test_dem_layers_need_the_dem(tmp_path: Path) -> None:
    import pytest

    opts = ConvertOptions(
        gpkg=tmp_path / "x.gpkg",
        out=tmp_path / "o.osm",
        slope_classes=True,
        dem=tmp_path / "no.tif",
    )
    with pytest.raises(FileNotFoundError, match="fetch --dem"):
        build_sources(opts)
