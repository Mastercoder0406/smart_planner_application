import networkx as nx
from instructions import build_instructions, bearing, turn_delta, classify_turn

def _g():
    G = nx.MultiDiGraph()
    # A Rd runs north (2 edges), then B Rd east, then steps north
    for n, (y, x) in enumerate([(18.9400, 72.8300), (18.9410, 72.8300), (18.9420, 72.8300),
                                (18.9420, 72.8310), (18.9425, 72.8310)]):
        G.add_node(n, y=y, x=x)
    G.add_edge(0, 1, 0, length=111, name="A Road", highway_type="residential", slope=2.0)
    G.add_edge(1, 2, 0, length=111, name="A Road", highway_type="residential", slope=7.5)
    G.add_edge(2, 3, 0, length=105, name="B Road", highway_type="residential", slope=1.0)
    G.add_edge(3, 4, 0, length=55, highway_type="footway", is_steps=True, slope=None)
    return G

get = lambda G, u, v: G.get_edge_data(u, v)[0]

def test_bearing_and_turns():
    assert round(bearing(0, 0, 1, 0)) == 0 and round(bearing(0, 0, 0, 1)) == 90
    assert turn_delta(350, 10) == 20 and turn_delta(10, 350) == -20
    assert classify_turn(90)[0] == "right" and classify_turn(-90)[0] == "left"
    assert classify_turn(10)[0] == "straight" and classify_turn(180)[0] == "uturn"

def test_merges_same_street_and_turns():
    s = build_instructions(_g(), [0, 1, 2, 3, 4], get)
    assert [x["maneuver"] for x in s] == ["depart", "right", "left", "arrive"]
    assert s[0]["text"] == "Head north on A Road" and s[0]["distance_m"] == 222
    assert s[1]["text"] == "Turn right onto B Road"
    assert s[2]["text"] == "Turn left onto the steps"

def test_accessibility_warnings():
    s = build_instructions(_g(), [0, 1, 2, 3, 4], get)
    assert any("Steep" in w for w in s[0]["warnings"])
    assert any("Steps" in w for w in s[2]["warnings"])
    assert s[-1]["cum_m"] == 382

def test_empty_route():
    assert build_instructions(_g(), [0], get) == []
