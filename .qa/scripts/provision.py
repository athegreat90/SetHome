"""Install a scratch NeoForge dedicated server plus KotlinLangForge, outside the repository.

usage: provision.py <neoforge version> <klf version> [dest]
Example: provision.py 26.4.0.33-beta 2.20.2-k2.5.0-3.1+neoforge
Downloads the official installer from maven.neoforged.net and KotlinLangForge from repo.nyon.dev (both HTTPS).
"""
import pathlib
import subprocess
import sys
import urllib.parse
import urllib.request

import qa_env

neo, klf = sys.argv[1], sys.argv[2]
dest = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else qa_env.HOME / neo / "server"
cache = qa_env.HOME / "downloads"
cache.mkdir(parents=True, exist_ok=True)
dest.mkdir(parents=True, exist_ok=True)


def fetch(url, target):
    if not target.exists():
        print("GET", url, flush=True)
        with urllib.request.urlopen(url, timeout=120) as response:
            target.write_bytes(response.read())
    return target


installer = fetch(f"https://maven.neoforged.net/releases/net/neoforged/neoforge/{neo}/neoforge-{neo}-installer.jar",
                  cache / f"neoforge-{neo}-installer.jar")
if not any((dest / "libraries/net/neoforged/neoforge").glob("*/win_args.txt")) and \
        not any((dest / "libraries/net/neoforged/neoforge").glob("*/unix_args.txt")):
    subprocess.run([qa_env.java(), "-jar", str(installer), "--installServer", str(dest)], check=True)
(dest / "mods").mkdir(exist_ok=True)
fetch(f"https://repo.nyon.dev/releases/dev/nyon/KotlinLangForge/{urllib.parse.quote(klf)}/"
      f"KotlinLangForge-{urllib.parse.quote(klf)}.jar", dest / "mods" / f"KotlinLangForge-{klf}.jar")
print("PROVISIONED", dest)
