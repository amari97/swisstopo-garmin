"""Steep-terrain ("cliff") zones derived from the 10 m elevation model.

swissTLM3D has no cliff-edge layer, so zones where the slope exceeds a threshold are
polygonised from the DEM. They approximate rock faces; steep forest slopes can show up
too, which is why the default threshold is high.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import contourpy
import numpy as np
import numpy.typing as npt
import rasterio
import shapely
from rasterio.windows import Window

from swisstopo_garmin.contours import BBox, map_blocks, split_rings

MIN_AREA_M2 = 2_500.0  # 25 pixels
NODATA_BELOW = -1000.0

FloatArray = npt.NDArray[np.float64]


def slope_degrees(z: FloatArray, step: float) -> FloatArray:
    """Slope in degrees, lightly smoothed (3x3 mean) to suppress single-pixel noise."""
    gy, gx = np.gradient(z, step)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    pad = np.pad(slope, 1, mode="edge")
    h, w = slope.shape
    shifted = [pad[i : i + h, j : j + w] for i in range(3) for j in range(3)]
    out: FloatArray = np.mean(shifted, axis=0)
    return out


def _zones(dem: Path, window: Window, min_slope: float) -> list[shapely.Geometry]:
    with rasterio.open(dem) as ds:
        z = ds.read(1, window=window).astype("float64")
        transform = ds.window_transform(window)
        step = float(ds.res[0])
        nodata = ds.nodata
    bad = z < NODATA_BELOW
    if nodata is not None:
        bad |= z == nodata
    if z.shape[0] < 3 or z.shape[1] < 3 or bad.all():
        return []
    z[bad] = np.nan
    slope = slope_degrees(np.where(np.isnan(z), np.nanmean(z), z), step)
    slope[bad] = np.nan
    if not (slope >= min_slope).any():
        return []
    xs = transform.c + (np.arange(z.shape[1]) + 0.5) * transform.a
    ys = transform.f + (np.arange(z.shape[0]) + 0.5) * transform.e
    gen = contourpy.contour_generator(
        xs, ys, np.ma.masked_invalid(slope), fill_type=contourpy.FillType.OuterCode
    )
    filled = gen.filled(min_slope, 91.0)
    points, codes = filled[0], filled[1]  # OuterCode: (points, codes)
    out: list[shapely.Geometry] = []
    for pts, cds in zip(points, codes, strict=True):
        rings = split_rings(np.asarray(pts), np.asarray(cds))
        if len(rings[0]) < 4:
            continue
        poly = shapely.Polygon(rings[0], [r for r in rings[1:] if len(r) >= 4])
        if poly.is_valid and poly.area >= MIN_AREA_M2:
            out.append(poly)
    return out


def cliff_zones(
    dem: Path, bbox: BBox | None = None, *, min_slope: float = 50.0, workers: int = 4
) -> Iterator[list[shapely.Geometry]]:
    """Yield, per DEM block, polygons (LV95) where the slope is at least ``min_slope``."""
    yield from map_blocks(dem, bbox, lambda d, w: _zones(d, w, min_slope), workers=workers)
