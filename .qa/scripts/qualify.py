"""Runtime qualification of one release candidate in a real game; writes the record release.py verifies.

usage: qualify.py --jar JAR --commit SHA --version V --out FILE [--neo VER --klf VER --scenarios A,B]
Scenarios run against the exact candidate jar on a scratch dedicated server with a real client. Mandatory scenarios
are listed in .qa/required-scenarios.txt; any FAIL or BLOCKED among them makes the record status FAIL or BLOCKED.
"""
import argparse
import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys
import time

import qa_env
import qalib
from qalib import Client, Scenario, Server, ROOT

PLAYER_KEY = f"[players.{qalib.PLAYER_UUID}"
DEFAULT_NEO, DEFAULT_KLF = "26.4.0.33-beta", "2.20.2-k2.5.0-3.1+neoforge"


def config(mode="FILE", max_homes=5, migrate=False):
    return (f"[general]\n\tmaxHomesPerPlayer = {max_homes}\n[storage]\n\tstorageMode = \"{mode}\"\n"
            f"\tmigrateFromFile = {str(migrate).lower()}\n")


def fresh(server_dir):
    for name in ("world", "config/sethome", "scenario-config.toml", "serverd.log", "cmdq"):
        target = server_dir / name
        for _ in range(60):  # a just-stopped JVM can still hold the SQLite file for a moment
            try:
                shutil.rmtree(target) if target.is_dir() else target.unlink(missing_ok=True)
                break
            except OSError:
                time.sleep(2)
        if target.exists():
            raise RuntimeError(f"cannot reset {target}")


def near(a, b, tol=0.01):
    return a is not None and b is not None and len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


def session(server_dir, jar, cfg, task="runClientConnect"):
    server = Server(server_dir, jar, cfg)
    server.start()
    client = Client(server, task=task)
    if not client.start():
        server.stop()
        raise RuntimeError("client did not join")
    server.cmd(f"gamemode spectator {qalib.PLAYER}")  # no gravity: positions stay comparable
    return server, client


def place(server, x, z, yaw=90, pitch=15, dim=None):
    where = f"execute in {dim} run " if dim else ""
    server.cmd(f"{where}tp {qalib.PLAYER} {x} 100 {z} {yaw} {pitch}")
    time.sleep(4)


def saved(server, name):
    toml = server.toml_homes()
    return re.search(rf"\[players\.{qalib.PLAYER_UUID}\.{name}\]", toml) is not None


def smoke(s, ctx):
    server, client = session(ctx["server_dir"], ctx["jar"], config())
    try:
        place(server, -120.5, -160.5)
        p1, r1 = server.position(), server.rotation()
        client.chat("/sethome base")
        shot = client.shot(s, "sethome")
        s.check("sethome-persisted-to-file", "home base in sethome.toml", saved(server, "base"), saved(server, "base"), [shot])
        place(server, -240.5, -300.5, 0, 0)
        far = server.position()
        client.chat("/home base", 3)
        p2, r2 = server.position(), server.rotation()
        s.check("home-teleports-to-exact-position", p1, p2, near(p1, p2) and not near(far, p2), [client.shot(s, "home")])
        s.check("home-restores-rotation", r1, r2, near(r1, r2))
        client.chat("/homes", 1)
        client.shot(s, "homes-list")
        client.stop(); server.stop()
        server, client = session(ctx["server_dir"], ctx["jar"], None)
        place(server, -300.5, -300.5, 0, 0)
        client.chat("/home base", 3)
        s.check("home-survives-restart", p1, server.position(), near(p1, server.position()), [client.shot(s, "after-restart")])
        client.chat("/delhome base", 2)
        s.check("delhome-removes-file-entry", "base absent", saved(server, "base"), not saved(server, "base"))
        before = server.position()
        client.chat("/home base", 2)
        s.check("home-after-delete-does-not-move", before, server.position(), near(before, server.position()),
                [client.shot(s, "after-delete")])
    finally:
        client.stop(); server.stop()


def names(s, ctx):
    server, client = session(ctx["server_dir"], ctx["jar"], config())
    try:
        place(server, -120.5, -160.5)
        p1 = server.position()
        client.chat("/sethome Base")
        place(server, -180.5, -220.5, 0, 0)
        client.chat("/sethome base")
        toml = server.toml_homes()
        s.check("duplicate-name-not-stored-twice", 1, toml.count(PLAYER_KEY), toml.count(PLAYER_KEY) == 1, [client.shot(s, "duplicate")])
        place(server, -300.5, -300.5, 0, 0)
        client.chat("/home BASE", 3)
        s.check("original-location-kept-and-case-insensitive", p1, server.position(), near(p1, server.position()))
    finally:
        client.stop(); server.stop()


def limits(s, ctx):
    server, client = session(ctx["server_dir"], ctx["jar"], config(max_homes=2))
    try:
        place(server, -120.5, -160.5)
        for name in ("a", "b", "c"):
            client.chat(f"/sethome {name}")
        s.check("limit-blocks-third-home", "a,b only", [n for n in "abc" if saved(server, n)],
                saved(server, "a") and saved(server, "b") and not saved(server, "c"), [client.shot(s, "limit")])
        client.chat("/delhome a")
        client.chat("/sethome c")
        s.check("deleting-frees-a-slot", "b,c", [n for n in "abc" if saved(server, n)],
                not saved(server, "a") and saved(server, "b") and saved(server, "c"))
    finally:
        client.stop(); server.stop()


def teleport(s, ctx):
    server, client = session(ctx["server_dir"], ctx["jar"], config())
    try:
        for label, dim in (("nether", "minecraft:the_nether"), ("end", "minecraft:the_end")):
            place(server, 10.5, 10.5, 45, 10, dim)
            client.chat(f"/sethome {label}")
            place(server, 0.5, 0.5, 0, 0, "minecraft:overworld")
            s.check(f"{label}-fixture-left", "minecraft:overworld", server.dimension(), server.dimension() == "minecraft:overworld")
            client.chat(f"/home {label}", 6)
            s.check(f"home-crosses-to-{label}", dim, server.dimension(), server.dimension() == dim, [client.shot(s, label)])
    finally:
        client.stop(); server.stop()


def sqlite(s, ctx):
    db = ctx["server_dir"] / "config/sethome/sethome.db"
    server, client = session(ctx["server_dir"], ctx["jar"], config("SQLITE"))
    try:
        place(server, -120.5, -160.5)
        p1 = server.position()
        client.chat("/sethome base")
        rows = qalib.sqlite_rows(db) if db.exists() else []
        s.check("sethome-writes-sqlite-row", "one base row", rows, len(rows) == 1 and rows[0][0] == "base" and near(list(rows[0][2:5]), p1), [client.shot(s, "sqlite")])
        s.check("file-backend-unused", "no sethome.toml homes", server.toml_homes()[:60], PLAYER_KEY not in server.toml_homes())
        client.stop(); server.stop()
        server, client = session(ctx["server_dir"], ctx["jar"], None)
        place(server, -300.5, -300.5, 0, 0)
        client.chat("/home base", 3)
        s.check("sqlite-home-survives-restart", p1, server.position(), near(p1, server.position()))
    finally:
        client.stop(); server.stop()


def migration(s, ctx):
    seed = ("[players.380df991-f603-344c-a090-369bad2a924a.base]\n\tdimension = \"minecraft:the_nether\"\n"
            "\tx = 8.5\n\ty = 70.0\n\tz = -8.5\n\tyaw = 135.0\n\tpitch = 20.0\n"
            "[players.00000000-0000-0000-0000-00000000000b.home]\n\tdimension = \"minecraft:overworld\"\n"
            "\tx = 1.25\n\ty = 64.0\n\tz = 2.5\n\tyaw = 0.0\n\tpitch = 0.0\n")
    seeded = ctx["server_dir"] / "config/sethome"
    seeded.mkdir(parents=True, exist_ok=True)
    (seeded / "sethome.toml").write_text(seed)
    original = (seeded / "sethome.toml").read_bytes()
    counts = []
    for _ in range(2):  # the second boot proves the migration is idempotent
        server = Server(ctx["server_dir"], ctx["jar"], config("SQLITE", migrate=True))
        server.start(); server.stop()
        counts.append(qalib.sqlite_rows(seeded / "sethome.db"))
    rows = {r[0]: r for r in counts[0]}
    s.check("migrates-every-home", "base, home", sorted(rows), sorted(rows) == ["base", "home"])
    s.check("preserves-dimension-and-orientation", "nether 135/20", rows.get("base"), rows.get("base", [0] * 7)[1:] == ("minecraft:the_nether", 8.5, 70.0, -8.5, 135.0, 20.0))
    s.check("repeat-migration-is-idempotent", counts[0], counts[1], counts[0] == counts[1])
    s.check("source-file-untouched", "same bytes", "unchanged" if (seeded / "sethome.toml").read_bytes() == original else "changed",
            (seeded / "sethome.toml").read_bytes() == original)


MONGO_CONTAINER, MONGO_URI = "sethome-qa-mongo", "mongodb://127.0.0.1:27099"


def mongo_docs():
    """Homes straight from the disposable MongoDB container, as JSON lines."""
    js = "JSON.stringify(db.getSiblingDB('sethome').homes.find({}, {_id: 0}).sort({homeName: 1}).toArray())"
    out = subprocess.run(["docker", "exec", MONGO_CONTAINER, "mongosh", "--quiet", "--eval", js],
                         capture_output=True, text=True, timeout=60)
    return json.loads(out.stdout.strip() or "[]")


def mongodb(s, ctx):
    if subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", MONGO_CONTAINER], capture_output=True,
                      text=True).stdout.strip() != "true":
        s.blocked("mongo-available", f"container {MONGO_CONTAINER} is not running (docker run -p 127.0.0.1:27099:27017 mongo:8)")
        return
    subprocess.run(["docker", "exec", MONGO_CONTAINER, "mongosh", "--quiet", "--eval", "db.getSiblingDB('sethome').dropDatabase()"],
                   capture_output=True)
    cfg = config("MONGODB") + f'\t[storage.mongodb]\n\t\turi = "{MONGO_URI}"\n\t\tdatabase = "sethome"\n\t\tcollection = "homes"\n'
    server, client = session(ctx["server_dir"], ctx["jar"], cfg)
    try:
        place(server, -120.5, -160.5)
        p1 = server.position()
        client.chat("/sethome base")
        docs = mongo_docs()
        s.check("sethome-writes-mongo-document", "one base document at the player position", docs,
                len(docs) == 1 and docs[0]["homeName"] == "base" and near([docs[0]["x"], docs[0]["y"], docs[0]["z"]], p1),
                [client.shot(s, "mongo")])
        place(server, -180.5, -220.5, 0, 0)
        client.chat("/sethome base")
        s.check("duplicate-rejected-by-unique-index", 1, len(mongo_docs()), len(mongo_docs()) == 1)
        s.check("file-backend-unused", "no homes in sethome.toml", PLAYER_KEY in server.toml_homes(), PLAYER_KEY not in server.toml_homes())
        client.stop(); server.stop()
        server, client = session(ctx["server_dir"], ctx["jar"], None)
        place(server, -300.5, -300.5, 0, 0)
        client.chat("/home base", 3)
        s.check("mongo-home-survives-restart", p1, server.position(), near(p1, server.position()))
        client.chat("/delhome base", 2)
        s.check("delhome-removes-document", 0, len(mongo_docs()), len(mongo_docs()) == 0)
    finally:
        client.stop(); server.stop()


def permissions(s, ctx):
    server, client = session(ctx["server_dir"], ctx["jar"], config())
    try:
        server.cmd(f"deop {qalib.PLAYER}")
        time.sleep(2)
        server.cmd(f"gamemode survival {qalib.PLAYER}")
        server.cmd(f"effect give {qalib.PLAYER} minecraft:levitation 1000000 255 true")  # hold still without op rights
        place(server, -120.5, -160.5)
        p1 = server.position()
        client.chat("/sethome base")
        s.check("non-operator-can-sethome", "base saved", saved(server, "base"), saved(server, "base"), [client.shot(s, "non-op")])
        place(server, -240.5, -300.5, 0, 0)
        client.chat("/home base", 3)
        s.check("non-operator-can-home", p1[:1] + p1[2:], server.position(), near(p1[:1] + p1[2:], [server.position()[0], server.position()[2]]))
        client.chat("/delhome base", 2)
        s.check("non-operator-can-delhome", "base absent", saved(server, "base"), not saved(server, "base"))
        s.check("player-is-not-op", "no ops entry for Dev", "deop executed",
                "Made Dev no longer a server operator" in server.log())
    finally:
        client.stop(); server.stop()


def server_only(s, ctx):
    """A client that does not have SetHome (or KotlinLangForge) installed plays on the modded server."""
    server, client = session(ctx["server_dir"], ctx["jar"], config(), "runClientVanilla")
    try:
        s.check("server-has-mod", "SetHome on server", "present", "sethome" in server.log().lower())
        place(server, -120.5, -160.5)
        p1 = server.position()
        client.chat("/sethome base")
        s.check("sethome-works-without-client-mod", "base saved", saved(server, "base"), saved(server, "base"), [client.shot(s, "vanilla-sethome")])
        place(server, -240.5, -300.5, 0, 0)
        client.chat("/home base", 3)
        s.check("home-works-without-client-mod", p1, server.position(), near(p1, server.position()), [client.shot(s, "vanilla-home")])
        log = qalib.ROOT / "run/logs/latest.log"
        text = log.read_text(errors="replace") if log.exists() else ""
        mod_list = text[text.find("Mod List:"):][:400] if "Mod List:" in text else ""
        s.check("client-did-not-load-sethome", "client mod list without sethome", mod_list.replace("\n", " ").strip()[:160],
                bool(mod_list) and "(sethome)" not in mod_list.lower() and "sethome" not in mod_list.lower())
    finally:
        client.stop(); server.stop()


SCENARIOS = {"SH-VERSION-SMOKE": smoke, "SH-NAMES": names, "SH-LIMITS": limits, "SH-TELEPORT": teleport,
             "SH-SQLITE": sqlite, "SH-MIGRATION": migration, "SH-MONGODB": mongodb,
             "SH-PERMISSIONS": permissions, "SH-SERVER-ONLY": server_only}
PENDING = {}


def load_release():
    spec = importlib.util.spec_from_file_location("release", ROOT / ".github/scripts/release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jar", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--neo", default=DEFAULT_NEO)
    ap.add_argument("--klf", default=DEFAULT_KLF)
    ap.add_argument("--scenarios", default=",".join(SCENARIOS))
    ap.add_argument("--client-gradle-args", default="", help="extra Gradle args for the dev client, e.g. -Pneo_version=...")
    a = ap.parse_args()
    import os
    os.environ["QA_GRADLE_ARGS"] = a.client_gradle_args
    jar = pathlib.Path(a.jar).resolve()
    server_dir = qa_env.HOME / a.neo / "server"
    subprocess.run([sys.executable, str(qalib.SCRIPTS / "provision.py"), a.neo, a.klf], check=True)
    required = [l.strip() for l in (ROOT / ".qa/required-scenarios.txt").read_text().splitlines() if l.strip() and not l.startswith("#")]
    env = {"minecraft": re.match(r"(\d+\.\d+(?:\.\d+)?)", a.neo).group(1), "neoforge": a.neo, "klf": a.klf,
           "modVersion": a.version, "artifactSha512": qalib.sha512(jar), "player": qalib.PLAYER,
           "java": subprocess.run([qa_env.java(), "-version"], capture_output=True, text=True).stderr.splitlines()[0]}
    results = []
    for sid in a.scenarios.split(","):
        s = Scenario(sid)
        fresh(server_dir)
        print(f"== {sid}", flush=True)
        try:
            SCENARIOS[sid](s, {"server_dir": server_dir, "jar": jar})
        except Exception as exc:  # noqa: BLE001 - an harness error is a FAIL with its reason, never a silent pass
            s.check("scenario-completed", "no error", f"{type(exc).__name__}: {exc}", False)
        data = qalib.report(s, env)
        qalib.save_report(data)
        results.append({"id": sid, "status": data["status"]})
    states = {r["status"] for r in results if r["id"] in required}
    missing = [r for r in required if r not in {x["id"] for x in results}]
    status = "FAIL" if "FAIL" in states else "BLOCKED" if ("BLOCKED" in states or missing) else "PASS"
    release = load_release()
    record = {"schema": 1, "status": status, "sha": a.commit, "version": a.version, "jar_sha512": env["artifactSha512"],
              "runtime_digest": release.Repo(str(ROOT)).runtime_digest(a.commit), "minecraft": env["minecraft"],
              "neoforge": a.neo, "scenarios": results, "not_executed": PENDING, "required": required}
    pathlib.Path(a.out).write_text(json.dumps(record, indent=2) + "\n")
    print(f"QUALIFICATION {status}: {results}")
    sys.exit(0 if status == "PASS" else 1)


if __name__ == "__main__":
    main()
