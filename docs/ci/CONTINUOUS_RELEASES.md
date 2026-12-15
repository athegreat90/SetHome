# Continuous releases

Every first-parent commit on `main` that contains [`.github/release-policy`](../../.github/release-policy) **and changes
what ships** gets exactly one GitHub Release. What ships is `src/`, `build.gradle`, `settings.gradle`,
`gradle.properties` (including `mod_version`) and `gradle/`; documentation, CI and QA-tooling commits release nothing and
consume no version, the same rule AutoPickup uses. Older commits are never released retroactively; the marker file is the adoption point, so do not
delete it. The marker also carries `policy-version: 3`: a commit whose marker lacks that exact line is never released,
so when the release model changes, bump the number (in `release.py` and the marker) to start a new adoption point
instead of releasing history that older scripts cannot publish. Nothing is published to Modrinth or any other marketplace.

## Triggers

`release.yml` runs on every push to `main`, hourly (`17 * * * *`) and on manual dispatch. All three do the same thing:
`release.py plan` lists the first-parent commits on `main` that carry the marker, have no published release and whose
runtime inputs differ from the previous released or planned commit, oldest first. Because the plan is derived from tags and releases, not from the event payload, a canceled or replaced run
(GitHub keeps only one pending run per concurrency group) loses nothing: the next run finds the commit still pending.
Pull requests and other branches never release; `release.py` itself refuses any ref but `refs/heads/main`.

## Version allocation

State is only git tags and GitHub releases. A tag `X.Y.Z` points at the commit it was built from.

1. A commit that already owns a tag or a draft keeps that version (recovery).
2. Otherwise `mod_version` is used when it is higher than every version ever reserved (tags, releases, drafts).
3. Otherwise the next patch above the highest reserved version is used.

No bump commits are made, versions never decrease, a tag is never moved, and a version is never reused for another
commit. Example with `mod_version=3.1.0` on three code commits: `3.1.0`, `3.1.1`, `3.1.2`; after a deliberate bump to
`3.2.0`: `3.2.0`, `3.2.1`. A docs-only commit in between gets no version. Commits merged through a merge or squash commit count once (first parent), not once per
feature-branch commit.

## Pipeline per commit

`release.yml` runs one commit at a time (`max-parallel: 1`, `fail-fast: true`, workflow concurrency group `release`
without cancellation). A failure stops the chain; the next run resumes at the failed commit with the same version.
For each commit `release-commit.yml`:

1. `build`: `./gradlew build -Pmod_version=<version>` (tests + JaCoCo), SHA-512 file, embedded-metadata check. The jar
   is built once; everything below uses these exact bytes.
2. `sonar`: Quality Gate of that commit (see [SONARQUBE.md](SONARQUBE.md)).
3. `publish` (the only job with `contents: write`): provenance attestation, draft release, upload of the jar and its
   `.sha512`, byte-for-byte download verification, then publish.

## Failure and recovery

| Situation | Behavior |
| --- | --- |
| Run canceled or replaced | Next run re-plans the same pending commits and versions. |
| Tag exists, no release | Version reused; the release is created for the same commit. |
| Draft exists with partial assets | Missing assets uploaded, differing ones replaced, unknown ones are a conflict. |
| Published release, assets verified | Skipped. A published release whose bytes differ is a conflict and is never touched. |
| Tag points at another commit | Conflict; nothing is moved or overwritten. |
| Quality Gate or tests fail | Chain stops before publishing; hourly schedule retries. |

## Real-game QA is manual

CI never launches Minecraft: every job runs on `ubuntu-latest`, as in AutoPickup, and a release depends only on the
unit tests and the SonarQube Quality Gate. Before merging a gameplay change, run `.qa/scripts/qualify.py` on a machine
with a desktop (see [AUTONOMOUS_RUNTIME_TESTING](../qa/AUTONOMOUS_RUNTIME_TESTING.md)) and read its report. A
previous design gated releases on a self-hosted `minecraft-qa` runner; it was removed because no runner existed and
hosted runners cannot run a game client.

## Rollback

Releases are immutable. To withdraw a bad release, mark it as a pre-release or delete it in the GitHub UI and fix
forward: the next commit gets the next patch. Never delete the tag of a published version that others may have used.
