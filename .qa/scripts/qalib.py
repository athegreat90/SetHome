"""Harness for the SetHome runtime scenarios: a scratch dedicated server, the real game client and evidence.

Authoritative state comes from the server (console `data get`, the TOML file, the SQLite database); chat feedback is
captured as screenshots. Gameplay input goes through mcctl.py (desktop automation of the one `Minecraft*` window).
"""
import contextlib
import hashlib
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import sys
import time

import qa_env

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / ".qa" / "scripts"
EVIDENCE = ROOT / ".qa" / "evidence"
PLAYER = qa_env.OPS_OFFLINE_NAME
PLAYER_UUID = "380df991-f603-344c-a090-369bad2a924a"


def venv_python():
    candidate = ROOT / ".qa" / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return str(candidate) if candidate.exists() else sys.executable


def sha512(path):
    return hashlib.sha512(pathlib.Path(path).read_bytes()).hexdigest()


class Scenario:
    """Collects checks (id, expected, actual, status, evidence) for one scenario report."""

    def __init__(self, scenario_id):
        self.id, self.checks, self.started = scenario_id, [], time.time()
        (EVIDENCE / "screenshots" / scenario_id).mkdir(parents=True, exist_ok=True)

    def check(self, check_id, expected, actual, ok, evidence=()):
        self.checks.append({"id": check_id, "expected": str(expected), "actual": str(actual),
                            "status": "PASS" if ok else "FAIL", "evidence": [str(e) for e in evidence]})
        print(f"  [{'PASS' if ok else 'FAIL'}] {self.id}/{check_id}: expected {expected}, got {actual}", flush=True)
        return ok

    def blocked(self, check_id, reason):
        self.checks.append({"id": check_id, "expected": "executed", "actual": reason, "status": "BLOCKED",
                            "evidence": []})
        print(f"  [BLOCKED] {self.id}/{check_id}: {reason}", flush=True)

    def status(self):
        states = {c["status"] for c in self.checks}
        for state in ("FAIL", "BLOCKED"):
            if state in states:
                return state
        return "PASS" if states else "NOT_APPLICABLE"


class Server:
    def __init__(self, directory, jar, config=None):
        self.dir, self.jar, self.config, self.proc = pathlib.Path(directory), jar, config, None

    def start(self):
        args = [sys.executable, str(SCRIPTS / "serverd.py"), str(self.dir), str(self.jar)]
        config = self.dir / "scenario-config.toml"
        if self.config is not None:
            config.write_text(self.config)
            args += ["--config", str(config)]
        self.proc = subprocess.Popen(args, stdout=subprocess.PIPE, text=True)
        first = self.proc.stdout.readline().strip()
        if first != "READY":
            raise RuntimeError(f"server did not start: {first}")

    def log(self):
        return (self.dir / "serverd.log").read_text(errors="replace")

    def cmd(self, command):
        (self.dir / "cmdq").mkdir(exist_ok=True)
        (self.dir / "cmdq" / f"{time.time_ns()}.txt").write_text(command)

    def wait_for(self, pattern, since=0, timeout=60):
        end = time.time() + timeout
        while time.time() < end:
            match = re.search(pattern, self.log()[since:])
            if match:
                return match
            time.sleep(0.4)
        return None

    def query(self, what):
        """Run `data get entity Dev <what>` on the console and return the bracketed data."""
        mark = len(self.log())
        self.cmd(f"data get entity {PLAYER} {what}")
        match = self.wait_for(r"following entity data: (.+)", mark, 15)
        return match.group(1).strip() if match else None

    def position(self):
        raw = self.query("Pos")
        return [float(v) for v in re.findall(r"(-?\d+(?:\.\d+)?)d", raw)] if raw else None

    def rotation(self):
        raw = self.query("Rotation")
        return [float(v) for v in re.findall(r"(-?\d+(?:\.\d+)?)f", raw)] if raw else None

    def dimension(self):
        raw = self.query("Dimension")
        return raw.strip('"') if raw else None

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.cmd("stop")
            try:
                self.proc.wait(150)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def toml_homes(self):
        path = self.dir / "config/sethome/sethome.toml"
        return path.read_text() if path.exists() else ""


class Client:
    """The dev client joins 127.0.0.1 as offline user Dev. Only processes started from this repo are touched."""

    def __init__(self, server, port=qa_env.PORT, task="runClientConnect"):
        self.server, self.port, self.task = server, port, task

    def _processes(self):
        cmd = ("Get-CimInstance Win32_Process -Filter \"Name='java.exe'\" | Where-Object "
               "{ $_.CommandLine -like '*moddev*RunVmArgs.txt*' -and $_.CommandLine -like '*SetHome*' } "
               "| Select-Object -ExpandProperty ProcessId")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True).stdout
        return [int(p) for p in out.split()]

    def minecraft_windows(self):
        cmd = "(Get-Process | Where-Object { $_.MainWindowTitle -like 'Minecraft*' }).Count"
        return int(subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True,
                                  text=True).stdout.strip() or 0)

    def start(self, timeout=240):
        if self.minecraft_windows():
            raise RuntimeError("another Minecraft window is open; refusing to drive the wrong game")
        mark = len(self.server.log())
        gradlew = str(ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew"))
        subprocess.Popen([gradlew, self.task, f"-Pqa_port={self.port}", "--console=plain",
                          *os.environ.get("QA_GRADLE_ARGS", "").split()], cwd=ROOT,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not self.server.wait_for(rf"{PLAYER}\[/127\.0\.0\.1:\d+\] logged in", mark, timeout):
            return False
        time.sleep(12)  # let the world render before the first chat input
        return True

    def stop(self):
        for pid in self._processes():
            subprocess.run(["powershell", "-NoProfile", "-Command", f"Stop-Process -Id {pid} -Force"])
        time.sleep(4)

    def ctl(self, *args):
        subprocess.run([venv_python(), str(SCRIPTS / "mcctl.py"), *args], check=True,
                       env={**os.environ, "MSYS_NO_PATHCONV": "1"})

    def chat(self, text, wait=2.0):
        self.ctl("chat", text)
        time.sleep(wait)

    def shot(self, scenario, name):
        path = EVIDENCE / "screenshots" / scenario.id / f"{name}.png"
        self.ctl("shot", str(path))
        return path.relative_to(ROOT)


def sqlite_rows(db_path):
    with contextlib.closing(sqlite3.connect(db_path)) as db:  # `with connect()` alone never closes the file
        return db.execute("SELECT home_name, dimension, x, y, z, yaw, pitch FROM homes ORDER BY home_name").fetchall()


def report(scenario, environment):
    return {"runId": f"{scenario.id}-{int(scenario.started)}", "testId": scenario.id, "agent": "qalib.py",
            "environment": environment,
            "startedAt": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(scenario.started)),
            "finishedAt": time.strftime("%Y-%m-%dT%H:%M:%S"), "checks": scenario.checks,
            "status": scenario.status(),
            "defects": [c["id"] for c in scenario.checks if c["status"] == "FAIL"],
            "blockers": [c["actual"] for c in scenario.checks if c["status"] == "BLOCKED"]}


def save_report(data):
    out = ROOT / ".qa" / "results"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{data['testId']}.json"
    path.write_text(json.dumps(data, indent=2) + "\n")
    return path
