# Changelog

All notable changes to SetHome are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow [Semantic Versioning](https://semver.org/).

Entries before 3.0.2 were reconstructed from the git history (commit dates and the `mod_version` recorded in
`gradle.properties` at each commit; all 46 commits before 3.1.0 were checked). Only `3.0.0-RC1` and `3.0.1` were ever tagged; other versions map to the commit
named in parentheses.

## [Unreleased]

### Changed
- SonarQube runs on pull requests only. The release workflow no longer has a `sonar` job: `publish` needs just `build`, which
  saves a second analysis of identical content per release. `main` is no longer analysed after a merge.

### Fixed
- `policy-version: 3` moves the release adoption point to the current tip: the workflow token (no `workflows` permission) cannot
  create a release for an older commit whose workflow files differ from the current ones (HTTP 403).
- The draft release is created with `gh release create --draft --target <sha>` and its assets, as AutoPickup does; the REST
  `POST /releases` got HTTP 403 ("Resource not accessible by integration") from the workflow token.
- The release tooling now always comes from the workflow's own commit, so a pending or retried older commit is published by
  the current script instead of its own (possibly broken) copy.
- Creating the draft release failed with HTTP 422 (`prerelease` "False" is not a boolean): booleans are now sent as
  JSON literals to the GitHub API.
- Draft assets are uploaded by release id through the uploads API (`gh release upload <tag>` cannot see drafts).
- The first release run after the CI rework tried to publish the previous commit with that commit's own script and
  failed. `.github/release-policy` now carries `policy-version: 2`, so only commits under the current release model are
  released.

## [3.2.0] - 2026-12-15

Minecraft 26.4 support plus new test, quality and release infrastructure. Version 3.1.0 was prepared but never
published (its release run was waiting for a real-game runner that does not exist), so its content ships here.

### Added

- Two GameTests run by `./gradlew runGameTestServer` (save/delete, name normalization and duplicates).
- Minecraft 26.4 support (compiled and run against NeoForge `26.4.0.33-beta`, the only 26.4 build published so far).
  The declared Minecraft range is now `[26.1.2,26.5)`.
- 47 offline unit tests (JUnit 6, real FILE and SQLite backends in temporary directories, the real config spec) and a
  JaCoCo XML coverage report for SonarQube. Test dependencies never reach the packaged jar.
- SonarQube Quality Gate before every commit (`.githooks/pre-commit`, `.qa/scripts/sonar_local.py`) and in CI
  (`sonar-scan.yml`, `sonar-pull-request.yml`).
- Continuous releases: every commit on `main` that changes what ships (`src/`, `build.gradle`, `settings.gradle`,
  `gradle.properties`, `gradle/`) gets its own GitHub release (`MAJOR.MINOR.PATCH`, the jar and its `.sha512`, build
  provenance attestation) after tests and the SonarQube Quality Gate; documentation-only and CI-only commits release
  nothing, as in AutoPickup. `release.yml` reconciles `main` against existing tags and releases on every push, hourly
  and on demand, so a canceled run never loses a commit. See `docs/ci/CONTINUOUS_RELEASES.md`.
- Autonomous real-game QA (`.qa/`, `docs/qa/`): scenarios for commands, names, limits, teleports, SQLite, MongoDB,
  migration, permissions and a client without the mod, run by hand with `.qa/scripts/qualify.py` before merging.

### Changed
- Kotlin 2.4.21 -> 2.5.0 with KotlinLangForge 2.20.1 -> 2.20.2 (older KotlinLangForge refuses Minecraft 26.4).
- ModDevGradle 2.0.148 -> 2.0.150, Gradle 9.9.2 -> 9.9.4 (distribution SHA-256 pinned), MongoDB driver 5.15.0 -> 5.17.0,
  sqlite-jdbc 3.54.1.0 -> 3.55.0.0.
- `mod_version` is now the base for automatic versions: an unreleased, higher value is used as is, otherwise the next
  patch is allocated. Pull requests no longer build twice on `main`.
- Python bytecode is no longer tracked (`e1c85c8`).
- Releases no longer wait for a self-hosted `minecraft-qa` runner: every CI job runs on `ubuntu-latest`, like AutoPickup.
  Real-game QA is a manual pre-merge check, so a published jar is proven by tests and Sonar, not by a game run.
- `mod_version` counts as a release input: bumping it alone releases.

### Removed
- Modrinth publishing (`publish.yml`, the Modrinth version check and `MODRINTH_TOKEN` use). GitHub Releases are the
  only distribution channel.
- Snapshot pre-releases (`<mod_version>-main.<run number>`); a code change on `main` now gets a normal release.
- The runtime qualification record asset and the `runtime-qa` / `reuse-qualification` jobs (never published a release).

### Fixed
- Release automation: the gate now accepts `refs/heads/main` (it still required the retired branch `26`, so a version
  bump on `main` never released) (#8).

## [3.0.2] - 2026-11-26

Maintenance release: dependency, Gradle and CI upgrades. No gameplay change; supported Minecraft range
(26.1.2 through 26.3) and the minimum NeoForge loader version are unchanged.

### Changed
- Gradle wrapper 9.8.1 -> 9.9.2 (distribution SHA-256 pinned; wrapper JAR checksum verified).
- NeoForge compile/run target 26.3.0.92 -> 26.3.0.118. The runtime floor `[26.1.2.109,)` is untouched.
- KotlinLangForge 2.15.0 -> 2.20.1 (still Kotlin 2.4.21 and language-provider `3.1`).
- Bundled MongoDB driver (sync, core, BSON) 5.13.0 -> 5.15.0.
- Bundled sqlite-jdbc 3.53.4.0 -> 3.54.1.0.
- GitHub Actions pinned to newer commits: `actions/setup-java` v6.1.0 -> v6.3.0, `gradle/actions/setup-gradle`
  v6.4.0 -> v6.4.1, `Kira-NT/mc-publish` v3.3.1 -> v3.3.2.

### Added
- This changelog.

## [3.0.1] - 2026-10-18

Build and CI maintenance; no gameplay change.

### Changed
- Gradle wrapper 9.2.1 -> 9.7.0 -> 9.8.1.
- GitHub Actions pinned to immutable commit SHAs (checkout v7, setup-java v6, setup-gradle v6,
  upload-artifact v7, download-artifact v8, mc-publish v3).

### Fixed
- Release automation: a missing tag is now treated as absent and releases trigger from `main` (#4).
- Release automation: the Modrinth version check is now authenticated (#5).
- Release automation: a hidden Modrinth project is treated as having no visible versions (#6).

## [3.0.0] - 2026-10-18

First stable release of the Kotlin line, qualified on stable NeoForge 26.3.

### Added
- Release automation: a version change to a stable SemVer on the release branch builds the commit, creates the
  GitHub Release and publishes the jar to Modrinth, with offline Python tests.
- Modrinth publishing workflow and project ID, plus icon, gallery assets and a README Screenshots section.

### Changed
- NeoForge target 26.3.0.37-beta -> stable 26.3.0.92.
- MongoDB driver 5.8.0 -> 5.13.0 and sqlite-jdbc 3.49.1.0 -> 3.53.4.0.
- Kotlin 2.4.20 -> 2.4.21 together with KotlinLangForge 2.14.1 -> 2.15.0.

## [3.0.0-RC1] - 2026-09-30

### Changed
- Source migrated from Java to Kotlin; error handling converted from `try`/`catch` to `runCatching`/`onFailure`.
- The Kotlin runtime now comes from KotlinLangForge (`klf` language loader), replacing the unsupported-on-26.3
  Kotlin for Forge dependency. It must be installed on the server.
- Supported Minecraft range widened to 26.1.2 through 26.3 (`[26.1.2,26.4)`), with the compile target decoupled from
  the minimum NeoForge loader version.
- CI and project toolchain moved to JDK 25.

## [2.1.0-RC4] - 2026-09-09 to 2026-09-20

### Fixed
- `ClassCastException` when reading numeric home fields from MongoDB (2026-09-09).

### Changed
- README rewritten as project documentation; NeoForge 26.1.2.77 -> 26.1.2.109 (2026-09-20).

## [2.1.0-RC3] - 2026-08-25

### Added
- Configurable storage backends: FILE (default), SQLite and MongoDB, selected in `sethome-common.toml`.
- One-way migration from the file store to a database backend (`migrateFromFile`).

## [2.0.0-RC1] - 2026-08-22

### Changed
- Updated for Minecraft 26.1.2 (NeoForge 26.1.2.77).

## [1.0.0-RC1] - 2026-07-06

### Added
- MongoDB integration.

## [1.0.0-Beta6] - 2026-05-12

### Added
- Enums for the different storage-load configurations.

## [1.0.0-Beta3] - 2026-04-12

### Added
- Initial release for Minecraft 1.21.11 (NeoForge 21.1.226): `/sethome`, `/home`, `/homes` and `/delhome`, with a
  file-based store and a configurable `maxHomesPerPlayer` limit.

[Unreleased]: https://github.com/athegreat90/SetHome/compare/3.2.0...HEAD
[3.2.0]: https://github.com/athegreat90/SetHome/compare/3.0.2...3.2.0
[3.0.2]: https://github.com/athegreat90/SetHome/compare/3.0.1...3.0.2
[3.0.1]: https://github.com/athegreat90/SetHome/compare/3.0.0-RC1...3.0.1
[3.0.0-RC1]: https://github.com/athegreat90/SetHome/releases/tag/3.0.0-RC1
