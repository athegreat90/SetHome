# Minecraft 26.4, autonomous QA, SonarQube and continuous GitHub releases
Branch: `feature/minecraft-26.4-autonomous-qa-sonar-release` (from `main` @ `1a47467`). Reference (read-only): AutoPickup `b404984dd5470a230913823388c8d38ade307b98`.
Delivery: ask-on-risk; no push/merge without owner approval. Runner: `.\gradlew.bat test`, `python -m unittest discover -s .github\scripts\tests -v`.

## Specs

- S1: "Upgrade SetHome to Minecraft 26.4, modernize its dependencies". Target 26.1.2, 26.2, 26.3, 26.4; advertise only what has runtime evidence. Keep `modLoader="klf"`, mod id, commands, packages, storage formats, config paths.
- S2: "Kotlin unit tests", JaCoCo XML at `build/reports/jacoco/test/jacocoTestReport.xml`, GameTests; test code never in the production jar.
- S3: "Autonomous gameplay QA" ported from AutoPickup `.qa/`; scenarios SH-COMMANDS, SH-NAMES, SH-TELEPORT, SH-LIMITS, SH-PERMISSIONS, SH-FILE, SH-SQLITE, SH-MONGODB, SH-MIGRATION, SH-LIFECYCLE, SH-VERSION-SMOKE; statuses PASS/FAIL/BLOCKED/NOT_APPLICABLE.
- S4: "run the sonar (https://sonarqube.alexandermora.de) before each commit"; project key `sethome`; token from env only; never `--no-verify`.
- S5: "Every new mainline commit that lands on SetHome's main branch must automatically receive a unique GitHub Release"; artifacts `sethome-${RELEASE_VERSION}.jar` + `.jar.sha512` (SHA-512); no version-bump commits.
- S6: "Remove the publish to Modrinth" and "Only publish on the Release (GitHub)".
- S7: "Create a CHANGELOG.md, check the all historic commits and update the CHANGELOG.md".
- S8: Release automation tests (initial, patch/minor/major, multi-commit push, tag/draft collisions, partial upload, recovery, no loops, no Modrinth).
- S9: Docs: README, CHANGELOG, MEMORY, CLAUDE, AGENTS, docs/qa/*, docs/ci/*, docs/MIGRATION_26.4.md, dependabot.

## Tasks

- T1 | S1 | inline | baseline build on unchanged tree | pending
- T2 | S1 | inline | 26.4 upgrade (Risk 5) | pending
- T3 | S2 | inline | unit tests + JaCoCo | pending
- T4 | S4 | inline | local Sonar pre-commit gate | pending
- T5 | S2 | inline | GameTests + link check | pending
- T6 | S3 | inline | QA infrastructure + scenarios | pending
- T7 | S5,S6,S8 | inline | continuous releases, Modrinth removal (Risk 5) | pending
- T8 | S7 | inline | CHANGELOG audit over all 46 commits | pending
- T9 | S9 | inline | docs + dependabot | pending
- T10 | S1,S3 | inline | real-client qualification | pending

## Log

- L1 (2026-12-15): user request, verbatim in the originating `/plan` prompt: "Upgrade SetHome to Minecraft 26.4 with autonomous QA, SonarQube and automatic continuous releases" (sections 1-20; text truncated at the Definition of done).
- L2: "Remove the publish to Modrinth"
- L3: "Only publish on the Release (GitHub) and run the sonar (https://sonarqube.alexandermora.de) before each commit"
- L4: "Create a CHANGELOG.md, check the all historic commits and update the CHANGELOG.md"
- L5: Facts: NeoForge 26.4 is beta only (`26.4.0.33-beta`); Gradle current 9.9.4; AutoPickup needed KLF 2.20.2/Kotlin 2.5.0.
