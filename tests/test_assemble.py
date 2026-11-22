import numpy as np

from swisstopo_garmin.osm.assemble import renumber_way_line
from swisstopo_garmin.osm.writer import decode_nodes, encode_nodes


def test_node_id_roundtrip_and_sharing() -> None:
    lon = np.array([8.5417231, 9.8355001])
    lat = np.array([47.3769002, 46.8003998])
    ids = encode_nodes(lon, lat)
    assert ids[0] != ids[1]
    lon2, lat2 = decode_nodes(ids)
    assert np.allclose(lon2, lon, atol=1e-6)
    assert np.allclose(lat2, lat, atol=1e-6)
    # a point within rounding distance maps to the same node
    assert encode_nodes(lon + 1e-8, lat - 1e-8).tolist() == ids.tolist()


def test_renumber_way_line() -> None:
    node_ids = np.array([100, 250, 900], dtype=np.int64)
    tag = '<tag k="a" v="b"/></way>\n'
    line = '<way id="7" version="1"><nd ref="900"/><nd ref="100"/><nd ref="250"/>' + tag
    out = renumber_way_line(line, node_ids)
    expected = '<way id="7" version="1"><nd ref="3"/><nd ref="1"/><nd ref="2"/>' + tag
    assert out == expected
