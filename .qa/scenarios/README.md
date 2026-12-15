# Scenarios

Each `SH-*` scenario is implemented in `.qa/scripts/qualify.py` (function names in lower case) and listed with its
status in `docs/qa/TEST_MATRIX.md`. Scenario IDs: SH-COMMANDS, SH-NAMES, SH-TELEPORT, SH-LIMITS, SH-PERMISSIONS,
SH-FILE, SH-SQLITE, SH-MONGODB, SH-MIGRATION, SH-LIFECYCLE, SH-VERSION-SMOKE.

SH-VERSION-SMOKE (the release smoke test): start the candidate jar on a fresh server, join, `/sethome base`, move away,
`/home base` and compare exact coordinates and rotation, `/homes`, restart server and client, `/home base` again,
`/delhome base`, then `/home base` must not move the player.
