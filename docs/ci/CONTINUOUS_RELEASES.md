# Continuous releases

Every first-parent commit on `main` that contains [`.github/release-policy`](../../.github/release-policy) gets exactly
one GitHub Release. Older commits are never released retroactively; the marker file is the adoption point, so do not
delete it. Nothing is published to Modrinth or any other marketplace.

## Triggers

`release.yml` runs on every push to `main`, hourly (`17 * * * *`) and on manual dispatch. All three do the same thing:
`release.py plan` lists the first-parent commits on `main` that carry the marker and have no published release, oldest
first. Because the plan is derived from tags and releases, not from the event payload, a canceled or replaced run
(GitHub keeps only one pending run per concurrency group) loses nothing: the next run finds the commit still pending.
Pull requests and other branches never release; `release.py` itself refuses any ref but `refs/heads/main`.

## Version allocation

State is only git tags and GitHub releases. A tag `X.Y.Z` points at the commit it was built from.

1. A commit that already owns a tag or a draft keeps that version (recovery).
2. Otherwise `mod_version` is used when it is higher than every version ever reserved (tags, releases, drafts).
3. Otherwise the next patch above the highest reserved version is used.

No bump commits are made, versions never decrease, a tag is never moved, and a version is never reused for another
commit. Example with `mod_version=3.1.0` on every commit: `3.1.0`, `3.1.1`, `3.1.2`; after a deliberate bump to
`3.2.0`: `3.2.0`, `3.2.1`. Commits merged through a merge or squash commit count once (first parent), not once per
feature-branch commit.

## Pipeline per commit

`release.yml` runs one commit at a time (`max-parallel: 1`, `fail-fast: true`, workflow concurrency group `release`
without cancellation). A failure stops the chain; the next run resumes at the failed commit with the same version.
For each commit `release-commit.yml`:

1. `build`: `./gradlew build -Pmod_version=<version>` (tests + JaCoCo), SHA-512 file, embedded-metadata check. The jar
   is built once; everything below uses these exact bytes.
2. `sonar`: Quality Gate of that commit (see [SONARQUBE.md](SONARQUBE.md)).
3. `runtime-qa` or `reuse-qualification`: a real-game qualification of this jar on a self-hosted Windows runner, or a
   verified carry-forward when the runtime inputs (`src/`, `build.gradle`, `settings.gradle`, `gradle.properties`
   without `mod_version`, `gradle/`) are byte-identical to the last qualified release.
4. `publish` (the only job with `contents: write`): provenance attestation, draft release, upload of the jar, its
   `.sha512` and `sethome-<version>.qualification.json`, byte-for-byte download verification, then publish.

## Failure and recovery

| Situation | Behavior |
| --- | --- |
| Run canceled or replaced | Next run re-plans the same pending commits and versions. |
| Tag exists, no release | Version reused; the release is created for the same commit. |
| Draft exists with partial assets | Missing assets uploaded, differing ones replaced, unknown ones are a conflict. |
| Published release, assets verified | Skipped. A published release whose bytes differ is a conflict and is never touched. |
| Tag points at another commit | Conflict; nothing is moved or overwritten. |
| Quality Gate or tests fail | Chain stops before publishing; hourly schedule retries. |
| Runtime qualification FAIL/BLOCKED or record mismatch | `release.py` exits with `BLOCKED`; nothing is published. |

## Unattended runtime qualification

Fully unattended releases need a self-hosted Windows runner with the labels `self-hosted, windows, minecraft-qa`, JDK 25,
a graphical desktop session that stays logged in (the client is driven through desktop automation), Python 3 with
`python -m venv .qa/venv && .qa/venv/Scripts/python.exe -m pip install mss`, and outbound HTTPS to Maven/NeoForge/Mojang.
The runner executes `.qa/scripts/qualify.py`, which provisions a scratch server under `~/.sethome-qa`, runs the mandatory
scenarios in `.qa/required-scenarios.txt` and writes the record. **Without such a runner the `runtime-qa` job never
starts and releases stay unpublished by design** (they are not bypassed). Registering a runner on a personal machine
exposes that machine to workflow code from this repository; restrict it to `main` and keep the repository private to
untrusted contributors.

Known gaps in the automated gate (documented, not hidden): SH-MONGODB (no disposable MongoDB provisioned) and
SH-PERMISSIONS (needs two clients) are not yet in `required-scenarios.txt`; see [TEST_MATRIX](../qa/TEST_MATRIX.md).

## Rollback

Releases are immutable. To withdraw a bad release, mark it as a pre-release or delete it in the GitHub UI and fix
forward: the next commit gets the next patch. Never delete the tag of a published version that others may have used.
