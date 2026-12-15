# Autonomous runtime testing

SetHome is validated on a real Minecraft client and a real dedicated server running the **packaged jar**, not by asking
the owner to type commands or take screenshots. A green build or passing unit tests never replaces it.

## Roles

- **Orchestrator** (the development agent): implements, builds, provisions the environment, runs the scenarios, inspects
  the evidence itself, diagnoses defects and re-tests. The only agent that edits code.
- **Independent QA agent**: for exploratory or visual checks, a different provider than the orchestrator (Claude Code ->
  Codex; Codex -> Claude Code) executes a `.qa/scenarios/*.md` task through `mcreq.py`/`mcbroker.py` and returns a JSON
  report (`.qa/schemas/report.schema.json`). It never edits code or the configuration under test. No second provider
  was available in the session that built this setup, so **independent QA was not executed there and is BLOCKED**; the
  deterministic scripts below produced the evidence instead.
- The scripted path (`qualify.py`) is deterministic. It is a manual pre-merge check: CI and releases do not run it.

## Controlling Minecraft (in priority order)

1. Deterministic scripts: `.qa/scripts/qualify.py` runs the scenarios in `qalib.py`. Gameplay input goes through
   `mcctl.py` (Windows desktop automation of the single window titled `Minecraft*`); authoritative state is read from the
   server (`data get entity Dev Pos|Rotation|Dimension` on the console, the TOML file, the SQLite database).
2. A Minecraft MCP supporting 26.4: none verified, none used.
3. `mcbroker.py` / `mcreq.py`: a restricted queue for sandboxed agents; the broker allow-lists the four commands under
   test plus `data`, `tp`, `gamemode`, `clear`, `setblock`, `kill @e[type=item]`, `forceload`. `/tp` prepares fixtures and
   never replaces `/home`.
4. Ask the owner only after documenting why 1-3 cannot work.

Setup once: `python -m venv .qa/venv && .qa/venv/Scripts/python.exe -m pip install mss`; set `MSYS_NO_PATHCONV=1` in
Git Bash. Scratch servers live in `~/.sethome-qa` (override with `SETHOME_QA_HOME`), never in the repository or OneDrive.

## Environment rules

- Dedicated port 25580 (`SETHOME_QA_PORT`), `server-ip=127.0.0.1`, `online-mode=false` only because of that binding.
- Disposable worlds and configs per scenario; offline user `Dev` (operator) with a fixed offline UUID.
- The client is the NeoForge dev client (`./gradlew runClientConnect`), started from this checkout and killed by matching
  its own command line. The harness refuses to run when any other `Minecraft*` window exists, so it never drives another
  project's game. Known limitation: this client has the mod on its dev classpath; a vanilla client without SetHome or
  KotlinLangForge (the real server-only deployment) needs a launcher-based client and is **not** covered yet.
- The candidate is the exact jar: its SHA-512 is in every report.

## Evidence

Reports follow `.qa/schemas/report.schema.json` and are written to `.qa/results/`; screenshots to
`.qa/evidence/screenshots/<scenario>/`; logs live in the scratch server directory. Runtime output is not versioned;
scripts, schema, scenarios and docs are. `BLOCKED` is never `PASS`. The orchestrator opens the screenshots and checks
server-side state rather than accepting a PASS declaration.

## Defects

Reproduce, find the root cause, make the smallest fix, add a regression test, rebuild, record the new SHA-512, rerun the
failed scenario and the affected ones. At most three cycles per defect; change the diagnostic approach before repeating.
Example: the 26.4 boot failure `Invalid argument type: string()` was reproduced with the packaged jar, traced to the
Brigadier string argument, fixed in `HomeCommands`, pinned by `HomeCommandsTest` and re-verified on a real boot.
