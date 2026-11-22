"""Convert swissTLM3D (GeoPackage, LV95) into one OSM XML file for mkgmap."""

from __future__ import annotations

import logging
import re
import shutil
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
import numpy.typing as npt
import pyogrio.raw
import shapely
from pyproj import Transformer

from swisstopo_garmin import cliffs, contours, slopes
from swisstopo_garmin import tags as T
from swisstopo_garmin.osmwriter import (
    POI_BASE,
    decode_nodes,
    encode_nodes,
    write_multipolygon,
    write_node,
    write_way,
)

log = logging.getLogger(__name__)

Kind = Literal["line", "polygon", "point", "centroid"]
TagFn = Callable[[Mapping[str, object]], T.Tags | None]
BBox = tuple[float, float, float, float]  # LV95: min_e, min_n, max_e, max_n

_CHUNK = 50_000
_COMPACT_REFS = 20_000_000  # node refs buffered before de-duplicating
_TO_WGS84 = Transformer.from_crs(2056, 4326, always_xy=True)


@dataclass(frozen=True, slots=True)
class LayerSpec:
    layer: str
    kind: Kind
    columns: tuple[str, ...]
    tag_fn: TagFn
    where: str | None = None
    simplify_m: float = 1.5  # Douglas-Peucker tolerance in metres (LV95)
    min_area_m2: float = 0.0


BUILDING_MIN_AREA_M2 = 50.0  # ~ small chalets and huts; smaller sheds are dropped

LAYERS: tuple[LayerSpec, ...] = (
    LayerSpec(
        "tlm_strassen_strasse",
        "line",
        (
            "objektart",
            "wanderwege",
            "belagsart",
            "befahrbarkeit",
            "kunstbaute",
            "stufe",
            "name",
            "strassenname",
            "verkehrsbedeutung",
        ),
        T.road_tags,
        where="objektart <> 'Autozug'",
    ),
    LayerSpec(
        "tlm_gewaesser_fliessgewaesser",
        "line",
        ("objektart", "name", "verlauf"),
        T.waterway_tags,
        where=(
            "objektart IN ('Fliessgewaesser','Bisse Suone') "
            "AND verlauf IN ('Oberirdisch','Wasserfall')"
        ),
        simplify_m=4.0,
    ),
    LayerSpec(
        "tlm_oev_uebrige_bahn",
        "line",
        ("objektart", "name", "ausser_betrieb"),
        T.aerialway_tags,
        simplify_m=3.0,
    ),
    LayerSpec(
        "tlm_oev_eisenbahn",
        "line",
        (
            "objektart",
            "verkehrsmittel",
            "standseilbahn",
            "kunstbaute",
            "ausser_betrieb",
            "name",
        ),
        T.railway_tags,
        simplify_m=2.0,
    ),
    LayerSpec(
        "tlm_bb_bodenbedeckung",
        "polygon",
        ("objektart",),
        T.landcover_tags,
        simplify_m=5.0,
        min_area_m2=2_500,
    ),
    LayerSpec(
        "tlm_bauten_gebaeude_footprint",
        "polygon",
        ("objektart",),
        T.building_tags,
        simplify_m=1.5,
        min_area_m2=BUILDING_MIN_AREA_M2,
    ),
    LayerSpec(
        "tlm_bauten_gebaeude_footprint",
        "centroid",
        ("objektart", "nutzung", "name"),
        T.building_poi_tags,
        where=(
            "nutzung IS NOT NULL OR name LIKE '%hütte%' OR name LIKE '%huette%' "
            "OR name LIKE '%cabane%' OR name LIKE '%capanna%' OR name LIKE '%rifugio%' "
            "OR name LIKE '%chamona%'"
        ),
    ),
    LayerSpec("tlm_namen_name_pkt", "point", ("objektart", "hoehe", "name"), T.name_point_tags),
    LayerSpec("tlm_eo_einzelobjekt", "point", ("objektart", "name"), T.poi_tags),
    LayerSpec("tlm_oev_haltestelle", "point", ("objektart", "name"), T.stop_tags),
)

# Winter layers live in their own GeoPackages (see ``fetch --winter``).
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

IntArray = npt.NDArray[np.int64]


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


def _to_wgs84(
    geoms: shapely.Geometry | npt.NDArray[np.object_],
) -> npt.NDArray[np.object_]:
    out: npt.NDArray[np.object_] = shapely.transform(
        geoms, lambda c: np.column_stack(_TO_WGS84.transform(c[:, 0], c[:, 1]))
    )
    return out


def _ring_ids(coords: npt.NDArray[np.float64]) -> IntArray:
    ids = encode_nodes(coords[:, 0], coords[:, 1])
    keep = np.concatenate(([True], ids[1:] != ids[:-1]))
    return ids[keep]


class _Sink:
    def __init__(self, workdir: Path) -> None:
        self.ways = (workdir / "ways.part").open("w", encoding="utf-8")
        self.rels = (workdir / "rels.part").open("w", encoding="utf-8")
        self.pois = (workdir / "pois.part").open("w", encoding="utf-8")
        self._pending: list[IntArray] = []
        self._pending_refs = 0
        self._merged: IntArray = np.empty(0, np.int64)
        self.way_id = 0
        self.rel_id = 0
        self.poi_id = POI_BASE
        self.counts: dict[str, int] = {}

    def close(self) -> None:
        for f in (self.ways, self.rels, self.pois):
            f.close()

    def add_nodes(self, ids: IntArray) -> None:
        """Remember node ids; compact periodically so memory stays bounded."""
        self._pending.append(ids)
        self._pending_refs += len(ids)
        if self._pending_refs >= _COMPACT_REFS:
            self._compact()

    def _compact(self) -> None:
        self._merged = np.unique(np.concatenate([self._merged, *self._pending]))
        self._pending = []
        self._pending_refs = 0

    def unique_nodes(self) -> IntArray:
        self._compact()
        return self._merged

    def new_way(self) -> int:
        self.way_id += 1
        return self.way_id


def _emit_lines(
    sink: _Sink, geoms: Sequence[object], tags: Sequence[T.Tags | None], name: str
) -> None:
    for g, tg in zip(geoms, tags, strict=True):
        if tg is None or g is None:
            continue
        for part in shapely.get_parts(g):
            ids = _ring_ids(shapely.get_coordinates(part))
            if len(ids) < 2:
                continue
            sink.add_nodes(ids)
            write_way(sink.ways, sink.new_way(), ids.tolist(), tg)
            sink.counts[name] = sink.counts.get(name, 0) + 1


def _emit_polygons(
    sink: _Sink, geoms: Sequence[object], tags: Sequence[T.Tags | None], name: str
) -> None:
    for g, tg in zip(geoms, tags, strict=True):
        if tg is None or g is None:
            continue
        for poly in shapely.get_parts(g):
            rings = [poly.exterior, *poly.interiors]
            ids_list = [_ring_ids(shapely.get_coordinates(r)) for r in rings]
            if len(ids_list[0]) < 4:
                continue
            ids_list = [ids_list[0], *[i for i in ids_list[1:] if len(i) >= 4]]
            for ids in ids_list:
                sink.add_nodes(ids)
            if len(ids_list) == 1:
                write_way(sink.ways, sink.new_way(), ids_list[0].tolist(), tg)
            else:
                outer = sink.new_way()
                write_way(sink.ways, outer, ids_list[0].tolist(), {})
                inner_ids = []
                for ids in ids_list[1:]:
                    wid = sink.new_way()
                    write_way(sink.ways, wid, ids.tolist(), {})
                    inner_ids.append(wid)
                sink.rel_id += 1
                write_multipolygon(sink.rels, sink.rel_id, outer, inner_ids, tg)
            sink.counts[name] = sink.counts.get(name, 0) + 1


def _emit_points(
    sink: _Sink, geoms: Sequence[object], tags: Sequence[T.Tags | None], name: str
) -> None:
    for g, tg in zip(geoms, tags, strict=True):
        if tg is None or g is None:
            continue
        for pt in shapely.get_parts(g):
            sink.poi_id += 1
            write_node(sink.pois, sink.poi_id, pt.x, pt.y, tg)
            sink.counts[name] = sink.counts.get(name, 0) + 1


def _process(path: Path, spec: LayerSpec, bbox: BBox | None, sink: _Sink) -> None:
    done = 0
    for geoms, cols in _chunks(path, spec, bbox):
        arr = shapely.force_2d(np.array(geoms, dtype=object))
        rows = [{c: cols[c][i] for c in spec.columns} for i in range(len(arr))]
        tags = [spec.tag_fn(r) for r in rows]
        keep = np.array([t is not None for t in tags])
        if spec.kind == "polygon" and spec.min_area_m2:
            keep &= shapely.area(arr) >= spec.min_area_m2
        if spec.kind == "centroid":
            arr = shapely.centroid(arr)
        elif spec.simplify_m and spec.kind != "point":
            arr = shapely.simplify(arr, spec.simplify_m, preserve_topology=True)
        arr = np.where(keep, arr, None)
        arr = _to_wgs84(arr)
        emit = {
            "line": _emit_lines,
            "polygon": _emit_polygons,
            "point": _emit_points,
            "centroid": _emit_points,
        }[spec.kind]
        emit(sink, list(arr), tags, spec.layer)
        done += len(rows)
        log.info("%s: %d features read", spec.layer, done)


CONTOUR_SIMPLIFY_M = 3.0


def _process_contours(dem: Path, bbox: BBox | None, interval: int, sink: _Sink) -> None:
    for lines in contours.contour_lines(dem, bbox, interval=interval):
        if not lines:
            continue
        geoms = np.array([shapely.LineString(ln.coords) for ln in lines], dtype=object)
        geoms = shapely.simplify(geoms, CONTOUR_SIMPLIFY_M, preserve_topology=False)
        geoms = _to_wgs84(geoms)
        _emit_lines(sink, list(geoms), [contours.tags_for(ln.level) for ln in lines], "contours")


CLIFF_SIMPLIFY_M = 8.0


def _process_cliffs(dem: Path, bbox: BBox | None, min_slope: float, sink: _Sink) -> None:
    tag = {"swisstopo:zone": "cliff"}
    for zones in cliffs.cliff_zones(dem, bbox, min_slope=min_slope):
        if not zones:
            continue
        geoms = shapely.simplify(np.array(zones, dtype=object), CLIFF_SIMPLIFY_M)
        geoms = _to_wgs84(geoms)
        _emit_polygons(sink, list(geoms), [tag] * len(geoms), "cliff_zones")


SLOPE_SIMPLIFY_M = 6.0


def _process_slopes(dem: Path, bbox: BBox | None, sink: _Sink) -> None:
    for pairs in slopes.slope_bands(dem, bbox):
        if not pairs:
            continue
        geoms = shapely.simplify(np.array([g for _, g in pairs], dtype=object), SLOPE_SIMPLIFY_M)
        geoms = _to_wgs84(geoms)
        tags = [{"swisstopo:slope": str(label)} for label, _ in pairs]
        _emit_polygons(sink, list(geoms), tags, "slope_zones")


_ND = re.compile(r'<nd ref="(\d+)"/>')
_NODE_ID = re.compile(r'<node id="(\d+)"')


def renumber_way_line(line: str, node_ids: IntArray) -> str:
    """Rewrite a way's coordinate-derived node refs to compact 1-based ids."""
    refs = np.fromiter((int(m) for m in _ND.findall(line)), dtype=np.int64)
    new = iter((np.searchsorted(node_ids, refs) + 1).tolist())
    return _ND.sub(lambda _m: f'<nd ref="{next(new)}"/>', line)


def convert(
    gpkg: Path,
    out: Path,
    *,
    bbox: BBox | None = None,
    workdir: Path | None = None,
    contour_interval: int | None = None,
    dem: Path | None = None,
    cliff_slope: float | None = None,
    winter_dir: Path | None = None,
    slope_classes: bool = False,
) -> dict[str, int]:
    """Write ``out`` (OSM XML) from ``gpkg``; ``bbox`` is in LV95 metres."""
    workdir = workdir or out.parent / f".{out.stem}-work"
    workdir.mkdir(parents=True, exist_ok=True)
    sink = _Sink(workdir)
    try:
        for spec in LAYERS:
            _process(gpkg, spec, bbox, sink)
        if winter_dir:
            for filename, spec in WINTER_LAYERS:
                _process(winter_dir / filename, spec, bbox, sink)
        if contour_interval or cliff_slope or slope_classes:
            if dem is None or not dem.exists():
                msg = f"DEM not found: {dem} (run `swisstopo-garmin fetch --dem`)"
                raise FileNotFoundError(msg)
            if contour_interval:
                _process_contours(dem, bbox, contour_interval, sink)
            if cliff_slope:
                _process_cliffs(dem, bbox, cliff_slope, sink)
            if slope_classes:
                _process_slopes(dem, bbox, sink)
    finally:
        sink.close()

    node_ids = sink.unique_nodes()
    log.info("writing %d shared nodes", len(node_ids))
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        fh.write(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<osm version="0.6" generator="swisstopo-garmin">\n'
        )
        for start in range(0, len(node_ids), 1_000_000):
            ids = node_ids[start : start + 1_000_000]
            lon, lat = decode_nodes(ids)
            fh.write(
                "".join(
                    f'<node id="{start + k + 1}" version="1" lat="{y:.6f}" lon="{x:.6f}"/>\n'
                    for k, (x, y) in enumerate(zip(lon.tolist(), lat.tolist(), strict=True))
                )
            )
        # splitter/mkgmap need dense ids: POIs follow the shared nodes, and way
        # refs are rewritten through a sorted lookup of the coordinate ids.
        n = len(node_ids)
        with (workdir / "pois.part").open("r", encoding="utf-8") as src:
            for line in src:
                fh.write(
                    _NODE_ID.sub(
                        lambda m: f'<node id="{n + int(m.group(1)) - POI_BASE}"',
                        line,
                        count=1,
                    )
                )
        with (workdir / "ways.part").open("r", encoding="utf-8") as src:
            for line in src:
                fh.write(renumber_way_line(line, node_ids))
        with (workdir / "rels.part").open("r", encoding="utf-8") as src:
            shutil.copyfileobj(src, fh)
        fh.write("</osm>\n")
    shutil.rmtree(workdir, ignore_errors=True)
    return {**sink.counts, "nodes": len(node_ids)}
