"""A layer of a GeoPackage (swissTLM3D, winter routes) as a ``Source``."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
import pyogrio.raw
import shapely

from swisstopo_garmin.features import Batch, Kind
from swisstopo_garmin.geometry import BBox, GeomArray
from swisstopo_garmin.tags import Tags

log = logging.getLogger(__name__)

SpecKind = Literal["line", "polygon", "point", "centroid"]
TagFn = Callable[[Mapping[str, object]], Tags | None]

_CHUNK = 50_000


@dataclass(frozen=True, slots=True)
class LayerSpec:
    """How one GeoPackage layer becomes OSM features."""

    layer: str
    kind: SpecKind  # "centroid": polygons turned into one point each
    columns: tuple[str, ...]
    tag_fn: TagFn
    where: str | None = None  # SQL filter applied while reading
    simplify_m: float = 1.5  # Douglas-Peucker tolerance in metres (LV95)
    min_area_m2: float = 0.0  # polygons smaller than this are dropped


def _chunks(
    path: Path, spec: LayerSpec, bbox: BBox | None
) -> Iterator[tuple[list[object], dict[str, list[object]]]]:
    skip = 0
    while True:
        meta, _, geoms, fields = pyogrio.raw.read(
            path,
            layer=spec.layer,
            columns=list(spec.columns),
            where=spec.where,
            bbox=bbox,
            skip_features=skip,
            max_features=_CHUNK,
        )
        if len(geoms) == 0:
            return
        # pyogrio returns columns in the layer's own order, NOT the requested
        # order, so always pair values with the names it reports.
        names = [str(n) for n in meta["fields"]]
        yield (
            list(shapely.from_wkb(geoms)),
            dict(zip(names, (list(f) for f in fields), strict=True)),
        )
        skip += len(geoms)


class GpkgSource:
    def __init__(self, path: Path, spec: LayerSpec) -> None:
        self.path = path
        self.spec = spec
        self.name = spec.layer

    def batches(self, bbox: BBox | None) -> Iterator[Batch]:
        spec = self.spec
        kind: Kind = "point" if spec.kind == "centroid" else spec.kind
        done = 0
        for geoms, cols in _chunks(self.path, spec, bbox):
            arr = shapely.force_2d(np.array(geoms, dtype=object))
            rows = [{c: cols[c][i] for c in spec.columns} for i in range(len(arr))]
            tags = [spec.tag_fn(r) for r in rows]
            keep = np.array([t is not None for t in tags])
            if spec.kind == "polygon" and spec.min_area_m2:
                keep &= shapely.area(arr) >= spec.min_area_m2
            if spec.kind == "centroid":
                arr = shapely.centroid(arr)
            masked: GeomArray = np.asarray(
                np.where(keep, arr, None), dtype=object
            )  # None = dropped
            simplify = 0.0 if kind == "point" else spec.simplify_m
            yield Batch(spec.layer, kind, masked, tags, simplify_m=simplify)
            done += len(rows)
            log.info("%s: %d features read", spec.layer, done)
