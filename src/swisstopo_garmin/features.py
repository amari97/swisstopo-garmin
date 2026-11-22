"""The seam of the conversion pipeline: every data source yields uniform batches of features.

A *source* knows where data comes from (a GeoPackage layer, the DEM, ...) and how to turn it
into LV95 geometries plus OSM tags. The pipeline in ``convert`` knows nothing about sources
beyond this contract, so adding a layer means adding one ``Source``.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from swisstopo_garmin.geometry import BBox, GeomArray
from swisstopo_garmin.tags import Tags

Kind = Literal["line", "polygon", "point"]


@dataclass(frozen=True, slots=True)
class Batch:
    """A group of features of one kind, in LV95, ready for simplification and output."""

    layer: str  # name used for counters and logs
    kind: Kind
    geoms: GeomArray  # shapely geometries; a ``None`` entry means "skip this feature"
    tags: Sequence[Tags | None]  # one per geometry; ``None`` drops the feature
    simplify_m: float = 0.0  # Douglas-Peucker tolerance in metres; 0 = leave as is
    preserve_topology: bool = True


class Source(Protocol):
    name: str

    def batches(self, bbox: BBox | None) -> Iterator[Batch]:
        """Yield the source's features, restricted to ``bbox`` (LV95) when given."""
        ...
