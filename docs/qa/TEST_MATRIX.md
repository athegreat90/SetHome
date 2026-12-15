# Test matrix

Status is what was actually executed; `NOT RUN` is never a pass. Scenario code: `.qa/scripts/qualify.py`.

| Scenario | Covers | Automated | Required for release |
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
| GameTests | none defined, `runGameTestServer` verifies nothing | no | no |
| Vanilla (mod-less) client | server-only install | **NOT RUN** (only the dev client is available) | no |
| Independent QA agent | exploratory second opinion | **BLOCKED** (no second provider in the build session) | no |

Latest recorded results are in `.qa/results/` (not versioned) and summarized in [COMPATIBILITY_MATRIX](COMPATIBILITY_MATRIX.md).
