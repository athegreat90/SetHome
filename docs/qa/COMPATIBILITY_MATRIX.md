# Compatibility matrix

Declared range: Minecraft `[26.1.2,26.5)`. Only rows marked VERIFIED have runtime evidence; the rest are declared, not proven.

| Minecraft | NeoForge | KotlinLangForge | Evidence | Status |
| --- | --- | --- | --- | --- |
| 26.4 | 26.4.0.33-beta | 2.20.2-k2.5.0-3.1+neoforge | Packaged jar 3.1.0 on a real dedicated server with the real (dev) client, all eight scenarios PASS (across runs: one full run plus reruns of SH-MIGRATION after a harness fix, and SH-MONGODB/SH-PERMISSIONS) | VERIFIED (beta loader) |
| 26.3 | 26.3.0.118 | 2.20.2-k2.5.0-3.1+neoforge | Packaged jar 3.1.0 on a real server (`26.3.0.118`) with a matching dev client (`-Pminecraft_version=26.3`): SH-VERSION-SMOKE PASS (6/6 checks) | VERIFIED (smoke) |
| 26.2 | 26.2.0.95 | 2.20.2-k2.5.0-3.1+neoforge | Packaged jar 3.1.0 on a real server (`26.2.0.95`) with a matching dev client (`-Pminecraft_version=26.2`): SH-VERSION-SMOKE PASS (6/6 checks) | VERIFIED (smoke) |
| 26.1.2 | 26.1.2.130 | 2.20.2-k2.5.0-3.1+neoforge | Packaged jar 3.1.0 on a real server (`26.1.2.130`) with a matching dev client (`-Pminecraft_version=26.1.2`): SH-VERSION-SMOKE PASS (6/6 checks) | VERIFIED (smoke) |

Notes:
- 26.4 has no stable NeoForge yet; the claim holds only for the beta build above.
- The client used is the NeoForge dev client, which carries the mod; a mod-less vanilla client was not exercised.
- 26.1.2-26.3 ran only the smoke scenario; the loader floor 26.1.2.109 was not booted.
- Permissions was tested with one client de-opped, not with a second player.
