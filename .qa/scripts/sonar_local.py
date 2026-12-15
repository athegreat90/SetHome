#!/usr/bin/env python3
"""Local SonarQube gate, run by .githooks/pre-commit before every commit.

Runs the unit tests with JaCoCo, then the SonarScanner CLI with sonar.qualitygate.wait=true, so a failing Quality
Gate (or an unreachable server) exits non-zero and blocks the commit. SONAR_TOKEN comes from the environment only;
SONAR_HOST_URL defaults to the project's private server. A pass is remembered per exact input content (not per
commit) in .git/, so a commit that changes no analysed file does not repeat a multi-minute scan.
"""
import hashlib
import io
import os
import platform
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

SCANNER = "8.5.0.16571"
DEFAULT_HOST = "https://sonarqube.alexandermora.de"
INPUTS = ["src", "build.gradle", "settings.gradle", "gradle.properties", "sonar-project.properties"]
ROOT = Path(__file__).resolve().parents[2]


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def inputs_digest():
    digest = hashlib.sha256()
    for name in git("ls-files", "-z", "--", *INPUTS).split("\0"):
        if name:
            digest.update(name.encode())
            path = ROOT / name
            digest.update(path.read_bytes() if path.is_file() else b"<deleted>")
    return digest.hexdigest()


def scanner_command():
    system = {"Windows": "windows", "Darwin": "macosx", "Linux": "linux"}[platform.system()]
    arch = "aarch64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
    home = Path.home() / f".sonar-scanner-{SCANNER}-{system}-{arch}"
    binary = home / "bin" / ("sonar-scanner.bat" if system == "windows" else "sonar-scanner")
    if not binary.exists():
        url = (f"https://binaries.sonarsource.com/Distribution/sonar-scanner-cli/"
               f"sonar-scanner-cli-{SCANNER}-{system}-{arch}.zip")
        print(f"Downloading SonarScanner {SCANNER} ...", flush=True)
        with urllib.request.urlopen(url, timeout=120) as response:
            archive = zipfile.ZipFile(io.BytesIO(response.read()))
        extracted = home.parent / f"sonar-scanner-{SCANNER}-{system}-{arch}"
        archive.extractall(home.parent)
        extracted.rename(home)
        binary.chmod(0o755)
    return str(binary)


def main():
    if not os.environ.get("SONAR_TOKEN"):
        sys.exit("SONAR_TOKEN is not set: the SonarQube gate cannot run, so the commit is blocked.")
    host = os.environ.get("SONAR_HOST_URL", DEFAULT_HOST)
    stamp = Path(git("rev-parse", "--absolute-git-dir").strip()) / "sonar-gate-ok"
    digest = inputs_digest()
    if stamp.exists() and stamp.read_text().strip() == digest:
        print("SonarQube gate already passed for these exact inputs; skipping.")
        return
    gradlew = str(ROOT / ("gradlew.bat" if platform.system() == "Windows" else "gradlew"))
    subprocess.run([gradlew, "test", "jacocoTestReport", "--console=plain"], cwd=ROOT, check=True)
    subprocess.run([scanner_command(), f"-Dsonar.host.url={host}"], cwd=ROOT, check=True)
    stamp.write_text(digest)
    print("SonarQube Quality Gate passed.")


if __name__ == "__main__":
    main()
