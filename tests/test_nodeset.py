from pathlib import Path

import numpy as np

from swisstopo_garmin.osm.nodeset import NodeSet
from swisstopo_garmin.osm.writer import encode_nodes


def test_nodeset_matches_np_unique(tmp_path: Path) -> None:
    rng = np.random.default_rng(0)
    lon = rng.uniform(5.9, 10.5, 400_000)
    lat = rng.uniform(45.8, 47.9, 400_000)
    ids = encode_nodes(lon, lat)
    ids = np.concatenate([ids, ids[:100_000]])  # duplicates across chunks
    ns = NodeSet(tmp_path)
    for chunk in np.array_split(ids, 37):
        ns.add(chunk)
    got = np.asarray(ns.unique_sorted())
    assert np.array_equal(got, np.unique(ids))
    assert (np.diff(got) > 0).all()  # strictly ascending: buckets are in id order


def test_empty_nodeset(tmp_path: Path) -> None:
    assert len(NodeSet(tmp_path).unique_sorted()) == 0
