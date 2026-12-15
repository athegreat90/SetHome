# Compatibility matrix

Declared range: Minecraft `[26.1.2,26.5)`. Only rows marked VERIFIED have runtime evidence; the rest are declared, not proven.

| Minecraft | NeoForge | KotlinLangForge | Evidence | Status |
| --- | --- | --- | --- | --- |
| 26.4 | 26.4.0.33-beta | 2.20.2-k2.5.0-3.1+neoforge | Packaged jar 3.1.0 on a real dedicated server with the real (dev) client, scenarios SH-VERSION-SMOKE, SH-NAMES, SH-LIMITS, SH-TELEPORT, SH-SQLITE, SH-MIGRATION all PASS | VERIFIED (beta loader) |
| 26.3 | 26.3.0.118 | 2.20.2-k2.5.0-3.1+neoforge | Verified on 3.0.2 with a real client. For 3.1.0: server boot only (`boot_check.py`): mod loads, config and `sethome.toml` created, no load or command-registration error. No client run | SERVER BOOT ONLY |
| 26.2 | 26.2.0.95 | 2.20.2-k2.5.0-3.1+neoforge | 3.1.0 server boot only, same checks as 26.3. No client run | SERVER BOOT ONLY |
| 26.1.2 | 26.1.2.130 | 2.20.2-k2.5.0-3.1+neoforge | 3.1.0 server boot only, same checks as 26.3. No client run; the declared loader floor 26.1.2.109 was not booted | SERVER BOOT ONLY |

Notes:
- 26.4 has no stable NeoForge yet; the claim holds only for the beta build above.
- The client used is the NeoForge dev client, which carries the mod; a mod-less vanilla client was not exercised.
- Gameplay on 26.1.2-26.3 needs a client built for that version (`-Pneo_version`); not run for 3.1.0.
- MongoDB and non-operator permissions were not run on any version.
