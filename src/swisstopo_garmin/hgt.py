"""Convert the swissALTIRegio GeoTIFF (LV95, 10 m) into SRTM-style ``.hgt`` tiles.

mkgmap embeds DEM data from ``.hgt`` files so that Garmin devices can draw hill shading.
Each file covers 1 x 1 degree as 3601 x 3601 big-endian int16 samples (1 arc second),
north to south, with -32768 for voids.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import numpy.typing as npt
import rasterio
from pyproj import Transformer
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

log = logging.getLogger(__name__)

SIZE = 3601
VOID = -32768
_TO_WGS84 = Transformer.from_crs(2056, 4326, always_xy=True)

BBox = tuple[float, float, float, float]  # LV95: min_e, min_n, max_e, max_n
SWISS_LV95 = (2_480_000.0, 1_070_000.0, 2_840_000.0, 1_300_000.0)


def tile_name(lat: int, lon: int) -> str:
    return f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}{'E' if lon >= 0 else 'W'}{abs(lon):03d}.hgt"


def tiles_for(bbox: BBox) -> Iterator[tuple[int, int]]:
    """(lat, lon) south-west corners of the 1-degree tiles touching an LV95 bbox."""
    xs, ys = _TO_WGS84.transform(
        [bbox[0], bbox[2], bbox[0], bbox[2]], [bbox[1], bbox[1], bbox[3], bbox[3]]
    )
    for lat in range(math.floor(min(ys)), math.floor(max(ys)) + 1):
        for lon in range(math.floor(min(xs)), math.floor(max(xs)) + 1):
            yield lat, lon


def to_int16(z: npt.NDArray[np.float32]) -> npt.NDArray[np.int16]:
    """Round metres to int16, mapping NaN / nodata to the HGT void value."""
    out = np.full(z.shape, VOID, dtype=np.int16)
    ok = np.isfinite(z) & (z > -1000) & (z < 9000)
    out[ok] = np.rint(z[ok]).astype(np.int16)
    return out


def build_tile(dem: Path, lat: int, lon: int, out_dir: Path) -> Path | None:
    """Resample the DEM onto one 1-degree grid; returns None if it has no data there."""
    step = 1.0 / (SIZE - 1)
    # HGT samples sit on the grid points, so shift the raster by half a pixel
    dst_transform = from_origin(lon - step / 2, lat + 1 + step / 2, step, step)
    dst = np.full((SIZE, SIZE), np.nan, dtype=np.float32)
    with rasterio.open(dem) as ds:
        reproject(
            source=rasterio.band(ds, 1),
            destination=dst,
            dst_transform=dst_transform,
            dst_crs="EPSG:4326",
            resampling=Resampling.bilinear,
            src_nodata=ds.nodata,
            dst_nodata=np.nan,
        )
    data = to_int16(dst)
    if (data == VOID).all():
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / tile_name(lat, lon)
    data.astype(">i2").tofile(path)
    return path


def build_hgt(dem: Path, out_dir: Path, bbox: BBox | None = None) -> list[Path]:
    out: list[Path] = []
    for lat, lon in tiles_for(bbox or SWISS_LV95):
        path = build_tile(dem, lat, lon, out_dir)
        log.info("%s: %s", tile_name(lat, lon), "written" if path else "no data")
        if path:
            out.append(path)
    return out
