"""Winter layers: ski-tour and snowshoe routes (separate GeoPackages, see ``fetch --winter``)."""

from __future__ import annotations

from pathlib import Path

from swisstopo_garmin import tags as T
from swisstopo_garmin.features import Source
from swisstopo_garmin.layers.gpkg import GpkgSource, LayerSpec

WINTER_LAYERS: tuple[tuple[str, LayerSpec], ...] = (
    (
        "ski_routes_2056.gpkg",
        LayerSpec("ski_routes_2056", "line", ("difficulty",), T.skitour_tags, simplify_m=3.0),
    ),
    (
        "snowshoe_routes_2056.gpkg",
        LayerSpec("snowshoe_routes_2056", "line", ("discipline",), T.snowshoe_tags, simplify_m=3.0),
    ),
)


def winter_sources(winter_dir: Path) -> list[Source]:
    return [GpkgSource(winter_dir / filename, spec) for filename, spec in WINTER_LAYERS]
