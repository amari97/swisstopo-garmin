"""Layers derived from the elevation model: contour lines and slope bands."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import shapely

from swisstopo_garmin import tags as T
from swisstopo_garmin.dem.contours import contour_lines
from swisstopo_garmin.dem.slopes import slope_bands
from swisstopo_garmin.features import Batch
from swisstopo_garmin.geometry import BBox

CONTOUR_SIMPLIFY_M = 3.0
SLOPE_SIMPLIFY_M = 6.0


class ContourSource:
    name = "contours"

    def __init__(self, dem: Path, interval: int) -> None:
        self.dem = dem
        self.interval = interval

    def batches(self, bbox: BBox | None) -> Iterator[Batch]:
        for lines in contour_lines(self.dem, bbox, interval=self.interval):
            if not lines:
                continue
            geoms = np.array([shapely.LineString(ln.coords) for ln in lines], dtype=object)
            yield Batch(
                self.name,
                "line",
                geoms,
                [T.contour_tags(ln.level) for ln in lines],
                simplify_m=CONTOUR_SIMPLIFY_M,
                preserve_topology=False,
            )


class SlopeSource:
    name = "slope_zones"

    def __init__(self, dem: Path) -> None:
        self.dem = dem

    def batches(self, bbox: BBox | None) -> Iterator[Batch]:
        for pairs in slope_bands(self.dem, bbox):
            if not pairs:
                continue
            geoms = np.array([g for _, g in pairs], dtype=object)
            yield Batch(
                self.name,
                "polygon",
                geoms,
                [T.slope_tags(band) for band, _ in pairs],
                simplify_m=SLOPE_SIMPLIFY_M,
            )
