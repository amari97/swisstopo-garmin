"""Geometry helpers shared by the conversion pipeline (swisstopo works in LV95, EPSG:2056)."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt
import shapely
from pyproj import Transformer

BBox = tuple[float, float, float, float]  # LV95 metres: min_e, min_n, max_e, max_n
GeomArray = npt.NDArray[np.object_]

LV95_TO_WGS84 = Transformer.from_crs(2056, 4326, always_xy=True)


def simplify(geoms: GeomArray, tolerance_m: float, *, preserve_topology: bool = True) -> GeomArray:
    """Douglas-Peucker simplification in LV95 metres. ``None`` entries pass through."""
    out: GeomArray = shapely.simplify(geoms, tolerance_m, preserve_topology=preserve_topology)
    return out


def to_wgs84(geoms: shapely.Geometry | GeomArray) -> GeomArray:
    """Reproject LV95 geometries to WGS84 (lon, lat). ``None`` entries pass through."""
    out: GeomArray = shapely.transform(
        geoms, lambda c: np.column_stack(LV95_TO_WGS84.transform(c[:, 0], c[:, 1]))
    )
    return out
