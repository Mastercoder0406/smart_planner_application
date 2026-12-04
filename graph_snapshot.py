"""graph_snapshot.py - save/load the fully built routing graph (OSM + slopes + tags).
Why: a fresh OSM download on a server can differ from the data you tested with (OSM is edited daily).
Build once on your laptop with SAVE_GRAPH=1, commit cache/graph_snapshot.pkl, and every host serves that exact graph."""
import os, pickle


def load_snapshot(path, sig):
    if not os.path.exists(path):
        return None
    try:
        with open(path, "rb") as f:
            snap = pickle.load(f)
        return snap if snap.get("sig") == sig else None      # different region/settings -> rebuild
    except Exception as e:
        print("Graph snapshot unreadable, rebuilding:", e)
        return None


def save_snapshot(path, sig, **objs):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        pickle.dump({"sig": sig, **objs}, f, protocol=4)
    os.replace(tmp, path)
