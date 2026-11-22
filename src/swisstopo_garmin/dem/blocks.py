"""Block-wise processing of the swissALTIRegio 10 m elevation model (one local GeoTIFF).

The raster is cut into 5 km blocks that overlap by one pixel, so contour lines and polygons
derived block by block join exactly at the block edges (no seams). Blocks are processed by
a thread pool with a bounded look-ahead, so memory stays flat however large the area is.
"""

from __future__ import annotations

import itertools
import logging
from collections import deque
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt
import rasterio
from affine import Affine
from rasterio.windows import Window

from swisstopo_garmin.geometry import BBox

log = logging.getLogger(__name__)

BLOCK = 500  # pixels per block side (5 km at 10 m)
NODATA_BELOW = -1000.0
# Switzerland's envelope in LV95; the DEM also covers parts of neighbouring countries.
SWISS_LV95: BBox = (2_480_000.0, 1_070_000.0, 2_840_000.0, 1_300_000.0)
_MOVETO = 1

Coords = npt.NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class Block:
    """One window of the DEM: elevations in metres (NaN where there is no data)."""

    z: Coords
    transform: Affine
    step: float  # pixel size in metres

    @property
    def xs(self) -> Coords:
        """Easting of each pixel centre (LV95)."""
        cols = np.arange(self.z.shape[1], dtype=np.float64)
        return np.asarray(self.transform.c + (cols + 0.5) * self.transform.a, dtype=np.float64)

    @property
    def ys(self) -> Coords:
        """Northing of each pixel centre (LV95)."""
        rows = np.arange(self.z.shape[0], dtype=np.float64)
        return np.asarray(self.transform.f + (rows + 0.5) * self.transform.e, dtype=np.float64)

    @property
    def empty(self) -> bool:
        return bool(np.isnan(self.z).all())


def read_block(dem: Path, window: Window) -> Block:
    with rasterio.open(dem) as ds:
        z = ds.read(1, window=window).astype("float64")
        transform = ds.window_transform(window)
        step = float(ds.res[0])
        nodata = ds.nodata
    bad = z < NODATA_BELOW
    if nodata is not None:
        bad |= z == nodata
    z[bad] = np.nan
    return Block(z, transform, step)


def windows(dem: Path, bbox: BBox | None = None) -> list[Window]:
    """The overlapping block windows covering ``bbox`` (default: Switzerland)."""
    bbox = bbox or SWISS_LV95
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


def split_rings(points: Coords, codes: npt.NDArray[np.uint8]) -> list[Coords]:
    """Split a contourpy ``OuterCode`` polygon into its rings (outer first, then holes)."""
    starts = [*np.flatnonzero(codes == _MOVETO).tolist(), len(codes)]
    return [points[a:b] for a, b in itertools.pairwise(starts)]


def map_blocks[T](
    dem: Path, bbox: BBox | None, fn: Callable[[Block], T], *, workers: int = 4
) -> Iterator[T]:
    """Apply ``fn`` to each DEM block, in order, with a bounded look-ahead.

    Workers are far faster than the consumer, and an unbounded ``pool.map()`` would
    buffer the results of every block in memory.
    """
    wins = windows(dem, bbox)
    log.info("%d blocks of %d x %d px", len(wins), BLOCK, BLOCK)

    def work(window: Window) -> T:
        return fn(read_block(dem, window))

    with ThreadPoolExecutor(max_workers=workers) as pool:
        todo = iter(wins)
        pending: deque[Future[T]] = deque(
            pool.submit(work, w) for w in itertools.islice(todo, workers * 2)
        )
        done = 0
        while pending:
            result = pending.popleft().result()
            if (nxt := next(todo, None)) is not None:
                pending.append(pool.submit(work, nxt))
            done += 1
            if done % 200 == 0:
                log.info("%d/%d blocks", done, len(wins))
            yield result
