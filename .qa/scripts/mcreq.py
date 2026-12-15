"""Sandbox-safe client for mcbroker.py. Same commands as mcctl.py: shot <png> | chat <text> | key <name> [ms] | click <btn> <ms> | look <dx> <dy>."""
import json
import pathlib
import sys
import time
import uuid

queue = pathlib.Path(__file__).resolve().parents[1] / "queue"
queue.mkdir(exist_ok=True)
rid = uuid.uuid4().hex[:8]
(queue / f"req-{rid}.json.tmp").write_text(json.dumps({"cmd": sys.argv[1], "args": sys.argv[2:]}))
(queue / f"req-{rid}.json.tmp").rename(queue / f"req-{rid}.json")
deadline = time.time() + 60
res = queue / f"res-{rid}.json"
while time.time() < deadline:
    if res.exists():
        out = json.loads(res.read_text())
        res.unlink()
        print("ok" if out["ok"] else "ERROR: " + out["error"])
        sys.exit(0 if out["ok"] else 1)
    time.sleep(0.2)
sys.exit("ERROR: broker did not answer within 60 s (is mcbroker.py running?)")
