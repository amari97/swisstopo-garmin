"""Regression: columns must be paired by the names the reader reports."""

from pathlib import Path

import numpy as np
import pyogrio.raw
import shapely

from swisstopo_garmin.layers.gpkg import LayerSpec, _chunks
from swisstopo_garmin.tags import road_tags


def test_columns_follow_layer_order_not_request_order(tmp_path: Path) -> None:
    path = tmp_path / "t.gpkg"
    geom = shapely.to_wkb(np.array([shapely.LineString([(2600000, 1200000), (2600100, 1200050)])]))
    # layer order: objektart, kunstbaute, wanderwege
    pyogrio.raw.write(
        path,
        layer="tlm_strassen_strasse",
        geometry=geom,
        field_data=[
            np.array(["1m Weg"], dtype=object),
            np.array(["Treppe"], dtype=object),
            np.array(["Bergwanderweg"], dtype=object),
        ],
        fields=["objektart", "kunstbaute", "wanderwege"],
        geometry_type="LineString",
        crs="EPSG:2056",
    )
    # request them in a different order than the layer stores them
    spec = LayerSpec(
        "tlm_strassen_strasse", "line", ("wanderwege", "objektart", "kunstbaute"), road_tags
    )
    (_, cols), *_ = list(_chunks(path, spec, None))
    assert cols["wanderwege"] == ["Bergwanderweg"]
    assert cols["kunstbaute"] == ["Treppe"]
    assert cols["objektart"] == ["1m Weg"]
