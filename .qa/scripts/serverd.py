"""Run a scratch NeoForge server with the SetHome jar and feed it console commands from files.

usage: serverd.py <server dir> <mod jar> [--config FILE] [--port N]
The jar is copied into mods/ (the exact candidate, replacing any older SetHome jar); --config FILE is written to
config/sethome/sethome-common.toml before boot so a scenario controls the storage backend and limits.
Write a console command into <server dir>/cmdq/<anything>.txt (one per file); it is sent to stdin and the file is
removed. `stop` stops the server and ends the daemon. Output is mirrored to <server dir>/serverd.log.
"""
import argparse
import pathlib
import shutil
import subprocess
import threading
import time

import qa_env

ap = argparse.ArgumentParser()
ap.add_argument("server")
ap.add_argument("jar")
ap.add_argument("--config")
ap.add_argument("--port", type=int, default=qa_env.PORT)
a = ap.parse_args()
d = pathlib.Path(a.server)
mods = d / "mods"
mods.mkdir(exist_ok=True)
for old in mods.glob("sethome-*.jar"):
    old.unlink()
shutil.copy(a.jar, mods)
(d / "eula.txt").write_text("eula=true\n")
(d / "server.properties").write_text(qa_env.server_properties(a.port))
(d / "ops.json").write_text(qa_env.OPS)
if a.config:
    target = d / "config/sethome/sethome-common.toml"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(a.config, target)
args = next(iter((d / "libraries/net/neoforged/neoforge").glob("*/win_args.txt")), None) or \
    next((d / "libraries/net/neoforged/neoforge").glob("*/unix_args.txt"))
p = subprocess.Popen([qa_env.java(), "-Xmx3G", "@user_jvm_args.txt", "@" + str(args.relative_to(d)).replace("\\", "/"),
                      "nogui"], cwd=d, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                     text=True, errors="replace")
logf = (d / "serverd.log").open("w", buffering=1)
state = {"done": False}


def pump():
    for line in p.stdout:
        logf.write(line)
        if "Done (" in line:
            state["done"] = True


threading.Thread(target=pump, daemon=True).start()
while not state["done"] and p.poll() is None:
    time.sleep(1)
(d / "cmdq").mkdir(exist_ok=True)
print("READY" if state["done"] else f"FAILED exit={p.poll()}", flush=True)
while p.poll() is None:
    for f in sorted((d / "cmdq").glob("*.txt")):
        cmd = f.read_text().strip()
        f.unlink()
        p.stdin.write(cmd + "\n")
        p.stdin.flush()
        if cmd == "stop":
            p.wait(120)
    time.sleep(0.3)
print("EXITED", p.returncode, flush=True)
