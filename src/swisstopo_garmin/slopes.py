"""Avalanche-style slope classes from the 10 m DEM, in swisstopo's five bands.

The bands are 30-35, 35-40, 40-45, 45-50 and 50+ degrees (swisstopo's "slope over 30
degrees" layer shows the last one in dark grey). Slope uses Horn's 3x3 method. Checked pixel
by pixel against swisstopo's layer in four regions (Davos, Saentis, Aletsch, Zermatt), the
steep zones overlap with IoU 0.84-0.94 and the total steep area matches within a few
percent. It is still an approximation for orientation, NOT a substitute for the official
layer or the avalanche bulletin.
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

BANDS: tuple[tuple[int, float, float], ...] = (
    (30, 30.0, 35.0),
    (35, 35.0, 40.0),
    (40, 40.0, 45.0),
    (45, 45.0, 50.0),
    (50, 50.0, 91.0),
)
MIN_AREA_M2 = 2_000.0
NODATA_BELOW = -1000.0

FloatArray = npt.NDArray[np.float64]


def horn_slope(z: FloatArray, step: float) -> FloatArray:
    """Slope in degrees by Horn's method (edge-padded, so the output keeps its shape)."""
    p = np.pad(z, 1, mode="edge")
    dzdx = (
        (p[:-2, 2:] + 2 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[1:-1, :-2] + p[2:, :-2])
    ) / (8 * step)
    dzdy = (
        (p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:])
    ) / (8 * step)
    out: FloatArray = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))
    return out


def band_of(slope_deg: float) -> int:
    """Band label (30/35/40/45/50) for a slope, or 0 below 30 degrees."""
    for label, lo, hi in BANDS:
        if lo <= slope_deg < hi:
            return label
    return 0


def _block(dem: Path, window: Window) -> list[tuple[int, shapely.Geometry]]:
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
    slope = horn_slope(np.where(bad, np.nanmean(np.where(bad, np.nan, z)), z), step)
    slope[bad] = np.nan
    if not (slope >= BANDS[0][1]).any():
        return []
    xs = transform.c + (np.arange(z.shape[1]) + 0.5) * transform.a
    ys = transform.f + (np.arange(z.shape[0]) + 0.5) * transform.e
    gen = contourpy.contour_generator(
        xs, ys, np.ma.masked_invalid(slope), fill_type=contourpy.FillType.OuterCode
    )
    out: list[tuple[int, shapely.Geometry]] = []
    for label, lo, hi in BANDS:
        filled = gen.filled(lo, hi)
        for pts, cds in zip(filled[0], filled[1], strict=True):
            rings = split_rings(np.asarray(pts), np.asarray(cds))
            if len(rings[0]) < 4:
                continue
            poly = shapely.Polygon(rings[0], [r for r in rings[1:] if len(r) >= 4])
            if poly.is_valid and poly.area >= MIN_AREA_M2:
                out.append((label, poly))
    return out


def slope_bands(
    dem: Path, bbox: BBox | None = None, *, workers: int = 4
) -> Iterator[list[tuple[int, shapely.Geometry]]]:
    """Yield, per DEM block, ``(band, polygon)`` pairs in LV95."""
    yield from map_blocks(dem, bbox, _block, workers=workers)
