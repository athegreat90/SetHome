# SonarQube

Project key `sethome` on the private server `https://sonarqube.alexandermora.de` (reachable only inside the tailnet).
Configuration: [`sonar-project.properties`](../../sonar-project.properties), `sonar.qualitygate.wait=true`.

## Before every commit (local)

`git config core.hooksPath .githooks` enables `.githooks/pre-commit`, which runs `.qa/scripts/sonar_local.py`: unit tests
with JaCoCo, then SonarScanner `8.5.0.16571` (downloaded to `~/.sonar-scanner-*`) with the Quality Gate wait. The token
is read from the `SONAR_TOKEN` environment variable only; `SONAR_HOST_URL` defaults to the server above. A failing gate,
a missing token or an unreachable server blocks the commit. A pass is cached per exact content of the analysed inputs in
`.git/sonar-gate-ok`, so a documentation-only commit does not repeat the scan. Do not bypass with `--no-verify`.

## In CI

- `build.yml` builds pull requests without any credentials and uploads the coverage and compiled classes.
- `sonar-pull-request.yml` (`workflow_run`, default-branch code) analyses the pull request in the privileged
  `sonar-trusted` environment, never executing pull-request code with Sonar or Tailscale credentials, and reports a
  commit status. It only runs for pull requests from this repository and not for Dependabot.
- Releases do not run Sonar: the pull request check and the local pre-commit gate are the gates. Consequence: `main` is no
  longer analysed after a merge, so the SonarQube main-branch view stops updating. To restore it, re-add a `sonar` job
  calling `sonar-scan.yml` to `release-commit.yml` (the build job must upload `sonar-inputs-<version>` with
  `sonar-metadata.json` `{sha, pr: ""}`) and put it in publish's `needs`.
- `sonar-scan.yml` joins the tailnet as an ephemeral `tag:ci-sonar` node and verifies the scanner archive checksum.

## One-time setup the owner must do

`workflow_run` workflows only register once they exist on the default branch, so `sonar-pull-request.yml` starts working
after the first merge. In GitHub, create the environment `sonar-trusted` with the secrets `SONAR_TOKEN`,
`TS_SONAR_OAUTH_CLIENT_ID`, `TS_SONAR_AUDIENCE` and the variable `SONAR_HOST_URL`, and grant the Tailscale OAuth client
only the `tag:ci-sonar` tag with an ACL allowing access to the SonarQube host and port. The repository's own secrets were
not inspected or assumed to match another project's.

## Limits to know

Branch and pull-request analysis, decoration and per-branch Quality Gates depend on the server edition (Developer or
higher, or a compatible community plugin). This was not verified for this server; the local gate analyses the working
tree as the project's main branch. Do not install plugins or restart the production server from automation.
