"""Contour lines from the DEM, one block at a time."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import contourpy
import numpy as np

from swisstopo_garmin.dem.blocks import Block, Coords, map_blocks
from swisstopo_garmin.geometry import BBox

MIN_LENGTH_M = 80.0  # drop tiny loops (noise)


@dataclass(frozen=True, slots=True)
class ContourLine:
    level: int
    coords: Coords  # LV95 (E, N)


def block_contours(block: Block, interval: int) -> list[ContourLine]:
    z = block.z
    if z.shape[0] < 2 or z.shape[1] < 2 or block.empty:
        return []
    gen = contourpy.contour_generator(
        block.xs, block.ys, np.ma.masked_invalid(z), line_type=contourpy.LineType.Separate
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


def contour_lines(
    dem: Path, bbox: BBox | None = None, *, interval: int = 20, workers: int = 4
) -> Iterator[list[ContourLine]]:
    """Yield the contour lines of each block of the DEM inside ``bbox`` (LV95)."""
    yield from map_blocks(dem, bbox, lambda b: block_contours(b, interval), workers=workers)
