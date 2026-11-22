"""The conversion pipeline: sources -> simplify and reproject -> OSM sink -> one OSM XML file.

The pipeline only knows the ``Source`` contract (see ``features``). Which sources exist, and
in what order, is decided in ``build_sources``; order matters because it fixes the way ids,
and so the exact bytes of the output.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from swisstopo_garmin.features import Batch, Source
from swisstopo_garmin.geometry import BBox, GeomArray, simplify, to_wgs84
from swisstopo_garmin.layers.dem import ContourSource, SlopeSource
from swisstopo_garmin.layers.tlm import tlm_sources
from swisstopo_garmin.layers.winter import winter_sources
from swisstopo_garmin.osm.assemble import assemble
from swisstopo_garmin.osm.sink import OsmSink

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ConvertOptions:
    gpkg: Path  # swissTLM3D GeoPackage
    out: Path  # OSM XML to write
    bbox: BBox | None = None  # restrict to an area (LV95 metres)
    workdir: Path | None = None
    contour_interval: int | None = None  # metres; needs ``dem``
    dem: Path | None = None
    winter_dir: Path | None = None
    slope_classes: bool = False  # needs ``dem``


def build_sources(opts: ConvertOptions) -> list[Source]:
    """The enabled sources, in output order: swissTLM3D, winter routes, then DEM layers."""
    sources = tlm_sources(opts.gpkg)
    if opts.winter_dir:
        sources += winter_sources(opts.winter_dir)
    if opts.contour_interval or opts.slope_classes:
        if opts.dem is None or not opts.dem.exists():
            msg = f"DEM not found: {opts.dem} (run `swisstopo-garmin fetch --dem`)"
            raise FileNotFoundError(msg)
        if opts.contour_interval:
            sources.append(ContourSource(opts.dem, opts.contour_interval))
        if opts.slope_classes:
            sources.append(SlopeSource(opts.dem))
    return sources


def project(batch: Batch) -> GeomArray:
    """Simplify a batch in LV95 metres, then reproject it to WGS84."""
    geoms = batch.geoms
    if batch.simplify_m:
        geoms = simplify(geoms, batch.simplify_m, preserve_topology=batch.preserve_topology)
    return to_wgs84(geoms)


def run_sources(sources: Sequence[Source], sink: OsmSink, bbox: BBox | None) -> None:
    for source in sources:
        for batch in source.batches(bbox):
            sink.write(batch.kind, list(project(batch)), batch.tags, batch.layer)


def convert_with(opts: ConvertOptions, sources: Sequence[Source] | None = None) -> dict[str, int]:
    """Run the pipeline; pass ``sources`` to override the ones built from ``opts``."""
    workdir = opts.workdir or opts.out.parent / f".{opts.out.stem}-work"
    chosen = build_sources(opts) if sources is None else list(sources)
    sink = OsmSink(workdir)
    try:
        run_sources(chosen, sink, opts.bbox)
    finally:
        sink.close()
    nodes = assemble(sink, opts.out)
    return {**sink.counts, "nodes": nodes}


def convert(
    gpkg: Path,
    out: Path,
    *,
    bbox: BBox | None = None,
    workdir: Path | None = None,
    contour_interval: int | None = None,
    dem: Path | None = None,
    winter_dir: Path | None = None,
    slope_classes: bool = False,
) -> dict[str, int]:
    """Write ``out`` (OSM XML) from ``gpkg`` and the optional extra layers."""
    return convert_with(
        ConvertOptions(
            gpkg=gpkg,
            out=out,
            bbox=bbox,
            workdir=workdir,
            contour_interval=contour_interval,
            dem=dem,
            winter_dir=winter_dir,
            slope_classes=slope_classes,
        )
    )
