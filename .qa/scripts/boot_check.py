"""Boot the packaged jar on a scratch server of another NeoForge version and report load errors.

usage: boot_check.py <jar> <neoforge version> <klf version>
Server-side proof only (mod loads, config and storage initialise, commands register without exception); gameplay needs a
client of the same Minecraft version, which this script does not provide.
"""
import pathlib
import re
import sys
import subprocess

import qa_env
import qalib
from qalib import Server

jar, neo, klf = sys.argv[1:4]
subprocess.run([sys.executable, str(qalib.SCRIPTS / "provision.py"), neo, klf], check=True)
d = qa_env.HOME / neo / "server"
for name in ("world", "config/sethome", "serverd.log"):
    p = d / name
    subprocess.run(["powershell", "-NoProfile", "-Command", f"Remove-Item -Recurse -Force -ErrorAction SilentlyContinue '{p}'"])
server = Server(d, pathlib.Path(jar).resolve(), "[general]\n\tmaxHomesPerPlayer = 5\n")
try:
    server.start()
    done = server.wait_for(r"Done \([\d.]+s\)", 0, 5)
    log = server.log()
    mods = re.findall(r"sethome[^\n]*", log, re.I)[:3]
    bad = [l for l in log.splitlines() if re.search(r"Exception|Invalid argument|Failed to load|\[MISSING\]", l)
           and not re.search(r"epoll|kqueue|Only supported on|ExceptionInInitializerError|netty", l, re.I)]
    print("RESULT", "PASS" if done and not bad else "FAIL", neo)
    print("done:", bool(done), "| sethome lines:", mods[:2])
    print("errors:", bad[:5])
finally:
    server.stop()
