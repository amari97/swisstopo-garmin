"""Streaming OSM XML writer with coordinate-derived node ids.

Node ids are a pure function of the (rounded) coordinate, so two features that
touch at the same point share a node without any global lookup table. That is
what lets mkgmap build a routable graph from independently converted layers.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TextIO
from xml.sax.saxutils import quoteattr

import numpy as np
import numpy.typing as npt

SCALE = 1_000_000  # 1e-6 degree ~ 11 cm
_LAT_BITS = 26
_LON_OFFSET = 5  # degrees; Switzerland spans 5.9..10.5 E
_LAT_OFFSET = 45
POI_BASE = 1 << 56  # ids for tagged nodes never collide with coordinate ids

IntArray = npt.NDArray[np.int64]
FloatArray = npt.NDArray[np.float64]


def encode_nodes(lon: FloatArray, lat: FloatArray) -> IntArray:
    lon_i = np.rint((lon - _LON_OFFSET) * SCALE).astype(np.int64)
    lat_i = np.rint((lat - _LAT_OFFSET) * SCALE).astype(np.int64)
    return (lon_i << _LAT_BITS) | lat_i


def decode_nodes(ids: IntArray) -> tuple[FloatArray, FloatArray]:
    lat_i = ids & ((1 << _LAT_BITS) - 1)
    lon_i = ids >> _LAT_BITS
    return lon_i / SCALE + _LON_OFFSET, lat_i / SCALE + _LAT_OFFSET


def _tags(tags: dict[str, str]) -> str:
    return "".join(f"<tag k={quoteattr(k)} v={quoteattr(v)}/>" for k, v in tags.items())


def write_way(out: TextIO, way_id: int, refs: Iterable[int], tags: dict[str, str]) -> None:
    nds = "".join(f'<nd ref="{r}"/>' for r in refs)
    out.write(f'<way id="{way_id}" version="1">{nds}{_tags(tags)}</way>\n')


def write_node(out: TextIO, node_id: int, lon: float, lat: float, tags: dict[str, str]) -> None:
    out.write(
        f'<node id="{node_id}" version="1" lat="{lat:.7f}" lon="{lon:.7f}">{_tags(tags)}</node>\n'
    )


def write_multipolygon(
    out: TextIO, rel_id: int, outer: int, inners: Iterable[int], tags: dict[str, str]
) -> None:
    members = f'<member type="way" ref="{outer}" role="outer"/>' + "".join(
        f'<member type="way" ref="{i}" role="inner"/>' for i in inners
    )
    out.write(
        f'<relation id="{rel_id}" version="1">{members}'
        f"{_tags({'type': 'multipolygon', **tags})}</relation>\n"
    )
