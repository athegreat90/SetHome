"""Start a scratch server, the dev client and the request broker for an independent QA agent, then wait until stopped.

usage: qa_session.py <jar> [--neo VER]    (stop it with Ctrl+C or by creating .qa/queue/STOP)
The agent only talks to the game through mcreq.py (broker allow-list) and reads <server>/serverd.log.
"""
import pathlib
import subprocess
import sys
import time

import qa_env
import qalib
import qualify

jar = pathlib.Path(sys.argv[1]).resolve()
d = qa_env.HOME / qualify.DEFAULT_NEO / "server"
subprocess.run([sys.executable, str(qalib.SCRIPTS / "provision.py"), qualify.DEFAULT_NEO, qualify.DEFAULT_KLF], check=True)
qualify.fresh(d)
server, client = qualify.session(d, jar, qualify.config())
queue = qalib.ROOT / ".qa" / "queue"
queue.mkdir(exist_ok=True)
(queue / "STOP").unlink(missing_ok=True)
broker = subprocess.Popen([qalib.venv_python(), str(qalib.SCRIPTS / "mcbroker.py")])
server.cmd(f"tp {qalib.PLAYER} -120.5 100 -160.5 90 15")
print("SESSION READY", d / "serverd.log", flush=True)
try:
    while not (queue / "STOP").exists():
        time.sleep(2)
finally:
    broker.terminate(); client.stop(); server.stop()
    print("SESSION STOPPED", flush=True)
