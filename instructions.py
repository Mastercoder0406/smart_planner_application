"""instructions.py - turn-by-turn steps built from the SAME edges A* costed (pass edge_getter=cost_func.best_edge).
Pure functions, no Flask: unit-tested in tests/test_instructions.py. Bearings come from edge geometry, not node-to-node lines."""
import math

KIND_LABEL = {"footway": "the footpath", "pedestrian": "the pedestrian street", "path": "the path",
              "steps": "the steps", "living_street": "the lane", "cycleway": "the cycle path"}
CARDINALS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]


def bearing(lat1, lng1, lat2, lng2):
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lng2 - lng1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def turn_delta(b_in, b_out):
    """Signed turn in degrees, -180..180. Positive = right."""
    return (b_out - b_in + 540) % 360 - 180


def classify_turn(delta):
    a = abs(delta)
    side = "right" if delta > 0 else "left"
    if a < 20: return "straight", "Continue straight"
    if a < 60: return f"slight_{side}", f"Bear {side}"
    if a < 120: return side, f"Turn {side}"
    if a < 165: return f"sharp_{side}", f"Turn sharp {side}"
    return "uturn", "Make a U-turn"


def _name(e):
    n = e.get("name")
    n = n[0] if isinstance(n, list) and n else n
    return str(n) if n else None


def _label(e):
    if e.get("is_steps"): return "the steps"
    return _name(e) or KIND_LABEL.get(str(e.get("highway_type", "")), "the road")


def _points(G, u, v, e):
    g = e.get("geometry")
    if g is not None and hasattr(g, "coords"):
        return [(lat, lng) for lng, lat in g.coords]
    return [(G.nodes[u]["y"], G.nodes[u]["x"]), (G.nodes[v]["y"], G.nodes[v]["x"])]


def build_instructions(G, route, edge_getter, steep_pct=6.0, turn_split_deg=35):
    legs = []
    for u, v in zip(route[:-1], route[1:]):
        e = edge_getter(G, u, v)
        if not e:
            continue
        pts = _points(G, u, v, e)
        if len(pts) < 2:
            continue
        b_in, b_out = bearing(*pts[0], *pts[1]), bearing(*pts[-2], *pts[-1])
        label, slope = _label(e), e.get("slope")
        last = legs[-1] if legs else None
        if last and last["label"] == label and abs(turn_delta(last["b_out"], b_in)) < turn_split_deg:
            last["b_out"] = b_out
            last["length"] += float(e.get("length", 0))
            last["end"] = pts[-1]
        else:
            legs.append({"label": label, "named": _name(e), "start": pts[0], "end": pts[-1], "b_in": b_in,
                         "b_out": b_out, "length": float(e.get("length", 0)), "steps": False, "slope": 0.0})
            last = legs[-1]
        last["steps"] = last["steps"] or bool(e.get("is_steps"))
        if slope is not None:
            last["slope"] = max(last["slope"], abs(float(slope)))
    out, cum = [], 0.0
    for i, leg in enumerate(legs):
        if i == 0:
            maneuver = "depart"
            compass = CARDINALS[int((leg["b_in"] + 22.5) // 45) % 8]
            text = f"Head {compass} on {leg['label']}"
        else:
            maneuver, verb = classify_turn(turn_delta(legs[i - 1]["b_out"], leg["b_in"]))
            text = f"{verb} onto {leg['label']}" if maneuver != "straight" else f"Continue onto {leg['label']}"
        warn = []
        if leg["steps"]: warn.append("Steps on this section. Not step-free.")
        if leg["slope"] >= steep_pct: warn.append(f"Steep section, up to {leg['slope']:.0f}% slope.")
        out.append({"text": text, "maneuver": maneuver, "street": leg["named"], "distance_m": round(leg["length"]),
                    "cum_m": round(cum), "lat": leg["start"][0], "lng": leg["start"][1], "warnings": warn})
        cum += leg["length"]
    if legs:
        end = legs[-1]["end"]
        out.append({"text": "You have arrived", "maneuver": "arrive", "street": None, "distance_m": 0,
                    "cum_m": round(cum), "lat": end[0], "lng": end[1], "warnings": []})
    return out
