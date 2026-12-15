# Test matrix

Status is what was actually executed; `NOT RUN` is never a pass. Scenario code: `.qa/scripts/qualify.py`.

| Scenario | Covers | Automated | Required before merge (manual) |
| --- | --- | --- | --- |
| SH-VERSION-SMOKE | `/sethome`, `/home` (exact position + rotation), `/homes`, restart persistence, `/delhome` | yes | yes |
| SH-NAMES | case-insensitive names, duplicate rejection | yes | yes |
| SH-LIMITS | `maxHomesPerPlayer`, slot freed by `/delhome` | yes | yes |
| SH-TELEPORT | `/home` into the Nether and the End | yes | yes |
| SH-SQLITE | SQLite row content, restart persistence, FILE unused | yes | yes |
| SH-MIGRATION | FILE -> SQLite, idempotent, source untouched | yes | yes |
| SH-MONGODB | MongoDB document content, unique index, restart persistence, `/delhome` (disposable `mongo:8` container) | yes (needs Docker) | yes |
| SH-PERMISSIONS | player without operator rights can use all four commands (single client; no multi-player interaction) | yes | yes |
| Unit tests | repositories, config, migration, storage service, command registration | `./gradlew test` | yes (build) |
| GameTests | `sethome:save_and_delete`, `sethome:duplicate_and_case` via `./gradlew runGameTestServer` (mutation-checked: a broken assertion fails the run) | yes | no |
| SH-SERVER-ONLY | client without SetHome plays on the modded server (client still has KotlinLangForge on its dev classpath; a launcher-based vanilla client was not used) | yes | yes |
| Independent QA agent | Codex ran 21 exploratory checks through the broker (`.qa/results/independent-qa.json`, not versioned): 19 PASS, 1 FAIL (Unicode name gives a generic parser error, pre-existing, low), 1 BLOCKED (200-char name refused by the broker; 191 chars passed) | manual | no |

Latest recorded results are in `.qa/results/` (not versioned) and summarized in [COMPATIBILITY_MATRIX](COMPATIBILITY_MATRIX.md).
