import json, os, shutil, subprocess, pytest
HARNESS = os.path.join(os.path.dirname(__file__), "sw_harness.js")

@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_service_worker_decisions():
    out = subprocess.run(["node", HARNESS], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r["normal"] == "REAL-PAGE"                  # healthy server: untouched
    assert r["asleep503"] == "WAKING" and r["asleep502"] == "WAKING"   # server waking: friendly page, not Render's error
    assert r["slow"] == "WAKING"                       # no answer in 8 s: friendly page
    assert r["offlineCached"] == "CACHED-MAP"          # offline: last copy of the map page
    assert r["offlineNoCache"] == "WAKING"             # offline, never visited: friendly page
