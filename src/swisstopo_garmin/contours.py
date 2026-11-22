"""Contour lines from the swissALTIRegio 10 m elevation model (one local GeoTIFF).

The raster is processed in 5 km blocks that overlap by one pixel, so contour lines
join exactly across block edges (no seams).
"""

from __future__ import annotations

import itertools
import logging
from collections import deque
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import contourpy
import numpy as np
import numpy.typing as npt
import rasterio
from rasterio.windows import Window

log = logging.getLogger(__name__)

BLOCK = 500  # pixels per block side (5 km at 10 m)
MIN_LENGTH_M = 80.0  # drop tiny loops (noise)
NODATA_BELOW = -1000.0
# Switzerland's envelope in LV95; the DEM also covers parts of neighbouring countries.
SWISS_LV95 = (2_480_000.0, 1_070_000.0, 2_840_000.0, 1_300_000.0)

Coords = npt.NDArray[np.float64]
BBox = tuple[float, float, float, float]  # LV95: min_e, min_n, max_e, max_n


@dataclass(frozen=True, slots=True)
class ContourLine:
    level: int
    coords: Coords  # LV95 (E, N)


def tags_for(level: int) -> dict[str, str]:
    if level % 500 == 0:
        ext = "elevation_major"
    elif level % 100 == 0:
        ext = "elevation_medium"
    else:
        ext = "elevation_minor"
    return {"contour": "elevation", "contour_ext": ext, "ele": str(level)}


def _blocks(dem: Path, bbox: BBox) -> list[Window]:
    with rasterio.open(dem) as ds:
        west, south = max(bbox[0], ds.bounds.left), max(bbox[1], ds.bounds.bottom)
        east, north = min(bbox[2], ds.bounds.right), min(bbox[3], ds.bounds.top)
        if west >= east or south >= north:
            return []
        row0, col0 = ds.index(west, north)
        row1, col1 = ds.index(east, south)
        height, width = ds.height, ds.width
    out: list[Window] = []
    for row in range(max(row0, 0), min(row1 + 1, height), BLOCK):
        for col in range(max(col0, 0), min(col1 + 1, width), BLOCK):
            # +1 pixel overlap with the next block so lines meet at the edge
            out.append(Window(col, row, min(BLOCK + 1, width - col), min(BLOCK + 1, height - row)))
    return out


def _contours(dem: Path, window: Window, interval: int) -> list[ContourLine]:
    with rasterio.open(dem) as ds:
        z = ds.read(1, window=window).astype("float64")
        transform = ds.window_transform(window)
        nodata = ds.nodata
    z[z < NODATA_BELOW] = np.nan
    if nodata is not None:
        z[z == nodata] = np.nan
    if z.shape[0] < 2 or z.shape[1] < 2 or np.isnan(z).all():
        return []
    xs = transform.c + (np.arange(z.shape[1]) + 0.5) * transform.a
    ys = transform.f + (np.arange(z.shape[0]) + 0.5) * transform.e
    gen = contourpy.contour_generator(
        xs, ys, np.ma.masked_invalid(z), line_type=contourpy.LineType.Separate
    )
    lo = int(np.ceil(np.nanmin(z) / interval)) * interval
    hi = int(np.floor(np.nanmax(z) / interval)) * interval
    out: list[ContourLine] = []
    for level in range(lo, hi + 1, interval):
        for line in gen.lines(float(level)):
            seg = np.asarray(line)
            length = float(np.hypot(*np.diff(seg, axis=0).T).sum())
            if length >= MIN_LENGTH_M:
                out.append(ContourLine(level, seg))
    return out


_MOVETO = 1


def split_rings(points: Coords, codes: npt.NDArray[np.uint8]) -> list[Coords]:
    """Split a contourpy ``OuterCode`` polygon into its rings (outer first, then holes)."""
    starts = [*np.flatnonzero(codes == _MOVETO).tolist(), len(codes)]
    return [points[a:b] for a, b in itertools.pairwise(starts)]


def map_blocks[T](
    dem: Path, bbox: BBox | None, fn: Callable[[Path, Window], T], *, workers: int = 4
) -> Iterator[T]:
    """Apply ``fn`` to each DEM block, in order, with a bounded look-ahead.

    Workers are far faster than the consumer, and an unbounded ``pool.map()`` would
    buffer the results of every block in memory.
    """
    windows = _blocks(dem, bbox or SWISS_LV95)
    log.info("%d blocks of %d x %d px", len(windows), BLOCK, BLOCK)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        todo = iter(windows)
        pending: deque[Future[T]] = deque(
            pool.submit(fn, dem, w) for w in itertools.islice(todo, workers * 2)
        )
        done = 0
        while pending:
            result = pending.popleft().result()
            if (nxt := next(todo, None)) is not None:
                pending.append(pool.submit(fn, dem, nxt))
            done += 1
            if done % 200 == 0:
                log.info("%d/%d blocks", done, len(windows))
            yield result


def contour_lines(
    dem: Path, bbox: BBox | None = None, *, interval: int = 20, workers: int = 4
) -> Iterator[list[ContourLine]]:
    """Yield the contour lines of each block of the DEM inside ``bbox`` (LV95)."""
    yield from map_blocks(dem, bbox, lambda d, w: _contours(d, w, interval), workers=workers)
