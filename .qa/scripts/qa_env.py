"""Shared paths and helpers for the QA scripts. Scratch servers live outside the repository (never in OneDrive)."""
import os
import pathlib
import shutil

HOME = pathlib.Path(os.environ.get("SETHOME_QA_HOME", pathlib.Path.home() / ".sethome-qa"))
PORT = int(os.environ.get("SETHOME_QA_PORT", "25580"))  # dedicated; never the default 25565 other projects use
OPS = '[{"uuid":"380df991-f603-344c-a090-369bad2a924a","name":"Dev","level":4,"bypassesPlayerLimit":false}]'
OPS_OFFLINE_NAME = "Dev"


def java():
    found = (pathlib.Path(os.environ["JAVA_HOME"]) / "bin" / "java.exe") if os.environ.get("JAVA_HOME") else None
    return str(found) if found and found.exists() else (shutil.which("java") or "java")


def server_properties(port=PORT):
    # Offline mode is only acceptable because the server binds to loopback.
    return (f"online-mode=false\nserver-ip=127.0.0.1\nserver-port={port}\nlevel-name=world\nmax-tick-time=-1\n"
            "difficulty=peaceful\nspawn-monsters=false\nspawn-animals=false\ngamemode=survival\nview-distance=6\n"
            "enable-command-block=false\n")
