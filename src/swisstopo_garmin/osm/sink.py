"""Write features as OSM ways, nodes and relations into part files, tracking the nodes used.

Node ids are a pure function of the coordinate (see ``writer``), so features that touch share
a node without any lookup table. The sink only appends text and remembers which node ids it
used (in a disk-backed ``NodeSet``); ``assemble`` turns the parts into one valid OSM file.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import numpy.typing as npt
import shapely

from swisstopo_garmin.features import Kind
from swisstopo_garmin.osm.nodeset import NodeSet
from swisstopo_garmin.osm.writer import (
    POI_BASE,
    encode_nodes,
    write_multipolygon,
    write_node,
    write_way,
)
from swisstopo_garmin.tags import Tags

IntArray = npt.NDArray[np.int64]


def ring_ids(coords: npt.NDArray[np.float64]) -> IntArray:
    """Node ids of a coordinate sequence, with consecutive duplicates (after rounding) removed."""
    ids = encode_nodes(coords[:, 0], coords[:, 1])
    keep = np.concatenate(([True], ids[1:] != ids[:-1]))
    return ids[keep]


class OsmSink:
    def __init__(self, workdir: Path) -> None:
        workdir.mkdir(parents=True, exist_ok=True)
        self.workdir = workdir
        self.ways = (workdir / "ways.part").open("w", encoding="utf-8")
        self.rels = (workdir / "rels.part").open("w", encoding="utf-8")
        self.pois = (workdir / "pois.part").open("w", encoding="utf-8")
        self.nodes = NodeSet(workdir)
        self.counts: dict[str, int] = {}
        self._way_id = 0
        self._rel_id = 0
        self._poi_id = POI_BASE

    def close(self) -> None:
        for f in (self.ways, self.rels, self.pois):
            f.close()

    def unique_nodes(self) -> IntArray:
        return self.nodes.unique_sorted()

    def write(
        self, kind: Kind, geoms: Sequence[object], tags: Sequence[Tags | None], layer: str
    ) -> None:
        """Write WGS84 ``geoms`` of one kind; entries with no geometry or no tags are skipped."""
        writer = {"line": self._lines, "polygon": self._polygons, "point": self._points}[kind]
        for geom, tag in zip(geoms, tags, strict=True):
            if tag is None or geom is None:
                continue
            added = writer(geom, tag)
            if added:
                self.counts[layer] = self.counts.get(layer, 0) + added

    def _new_way(self) -> int:
        self._way_id += 1
        return self._way_id

    def _lines(self, geom: object, tags: Tags) -> int:
        written = 0
        for part in shapely.get_parts(geom):
            ids = ring_ids(shapely.get_coordinates(part))
            if len(ids) < 2:
                continue
            self.nodes.add(ids)
            write_way(self.ways, self._new_way(), ids.tolist(), tags)
            written += 1
        return written

    def _polygons(self, geom: object, tags: Tags) -> int:
        written = 0
        for poly in shapely.get_parts(geom):
            rings = [poly.exterior, *poly.interiors]
            ids_list = [ring_ids(shapely.get_coordinates(r)) for r in rings]
            if len(ids_list[0]) < 4:
                continue
            ids_list = [ids_list[0], *[i for i in ids_list[1:] if len(i) >= 4]]
            for ids in ids_list:
                self.nodes.add(ids)
            if len(ids_list) == 1:
                write_way(self.ways, self._new_way(), ids_list[0].tolist(), tags)
            else:  # polygon with holes: outer way + inner ways + a multipolygon relation
                outer = self._new_way()
                write_way(self.ways, outer, ids_list[0].tolist(), {})
                inner_ids = []
                for ids in ids_list[1:]:
                    wid = self._new_way()
                    write_way(self.ways, wid, ids.tolist(), {})
                    inner_ids.append(wid)
                self._rel_id += 1
                write_multipolygon(self.rels, self._rel_id, outer, inner_ids, tags)
            written += 1
        return written

    def _points(self, geom: object, tags: Tags) -> int:
        written = 0
        for pt in shapely.get_parts(geom):
            self._poi_id += 1
            write_node(self.pois, self._poi_id, pt.x, pt.y, tags)
            written += 1
        return written
