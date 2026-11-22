"""Assemble the sink's part files into one OSM XML file with dense ids.

The splitter and mkgmap need dense, ascending ids, but the sink writes coordinate-derived
ones. So: shared nodes first (numbered by rank), then the tagged points, then ways with their
node refs rewritten through a sorted lookup, then relations.
"""

from __future__ import annotations

import logging
import re
import shutil
from pathlib import Path

import numpy as np
import numpy.typing as npt

from swisstopo_garmin.osm.sink import OsmSink
from swisstopo_garmin.osm.writer import POI_BASE, decode_nodes

log = logging.getLogger(__name__)

IntArray = npt.NDArray[np.int64]

_ND = re.compile(r'<nd ref="(\d+)"/>')
_NODE_ID = re.compile(r'<node id="(\d+)"')
_NODE_CHUNK = 1_000_000


def renumber_way_line(line: str, node_ids: IntArray) -> str:
    """Rewrite a way's coordinate-derived node refs to compact 1-based ids."""
    refs = np.fromiter((int(m) for m in _ND.findall(line)), dtype=np.int64)
    new = iter((np.searchsorted(node_ids, refs) + 1).tolist())
    return _ND.sub(lambda _m: f'<nd ref="{next(new)}"/>', line)


def assemble(sink: OsmSink, out_path: Path) -> int:
    """Write ``out_path`` from a closed sink and delete its work files; returns the node count."""
    node_ids = sink.unique_nodes()
    n = len(node_ids)
    log.info("writing %d shared nodes", n)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        fh.write(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<osm version="0.6" generator="swisstopo-garmin">\n'
        )
        for start in range(0, n, _NODE_CHUNK):
            ids = node_ids[start : start + _NODE_CHUNK]
            lon, lat = decode_nodes(ids)
            fh.write(
                "".join(
                    f'<node id="{start + k + 1}" version="1" lat="{y:.6f}" lon="{x:.6f}"/>\n'
                    for k, (x, y) in enumerate(zip(lon.tolist(), lat.tolist(), strict=True))
                )
            )
        with (sink.workdir / "pois.part").open("r", encoding="utf-8") as src:
            for line in src:
                fh.write(
                    _NODE_ID.sub(
                        lambda m: f'<node id="{n + int(m.group(1)) - POI_BASE}"', line, count=1
                    )
                )
        with (sink.workdir / "ways.part").open("r", encoding="utf-8") as src:
            for line in src:
                fh.write(renumber_way_line(line, node_ids))
        with (sink.workdir / "rels.part").open("r", encoding="utf-8") as src:
            shutil.copyfileobj(src, fh)
        fh.write("</osm>\n")
    shutil.rmtree(sink.workdir, ignore_errors=True)
    return n
