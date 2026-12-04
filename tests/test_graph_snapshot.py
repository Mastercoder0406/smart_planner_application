import networkx as nx
from shapely.geometry import LineString
from graph_snapshot import load_snapshot, save_snapshot

def test_roundtrip_keeps_geometry_and_unknown_slope(tmp_path):
    G = nx.MultiDiGraph(); G.add_node(1, y=18.94, x=72.83); G.add_node(2, y=18.95, x=72.84)
    G.add_edge(1, 2, 0, length=10.0, slope=None, geometry=LineString([(72.83, 18.94), (72.84, 18.95)]))
    p = str(tmp_path / "g.pkl"); sig = {"center": [18.94, 72.83], "dist": 1800}
    save_snapshot(p, sig, G=G, annot={"a": 1}, elev={"b": 2})
    snap = load_snapshot(p, sig)
    e = snap["G"].get_edge_data(1, 2)[0]
    assert e["slope"] is None and e["geometry"].equals(G.get_edge_data(1, 2)[0]["geometry"])
    assert snap["annot"] == {"a": 1}

def test_other_region_or_missing_or_corrupt_file_returns_none(tmp_path):
    p = str(tmp_path / "g.pkl"); assert load_snapshot(p, {}) is None
    save_snapshot(p, {"dist": 1800}, G=nx.MultiDiGraph(), annot={}, elev={})
    assert load_snapshot(p, {"dist": 3000}) is None
    open(p, "wb").write(b"not a pickle"); assert load_snapshot(p, {"dist": 1800}) is None
