import hashlib
import importlib.util
import json
import os
import re
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location("release", ROOT / ".github/scripts/release.py")
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


def sha(n):
    return f"{n:040x}"


def published(tag):
    return {"tag_name": tag, "draft": False, "assets": []}


def draft(tag, target=""):
    return {"tag_name": tag, "draft": True, "target_commitish": target, "assets": []}


class FakeRepo:
    """Mainline commits, oldest first, each with its mod_version and runtime inputs."""

    def __init__(self, versions, tags=None, digests=None):
        self.versions = versions
        self.shas = [sha(i + 1) for i in range(len(versions))]
        self._tags = tags or {}
        self.digests = digests or {}

    def mainline(self, tip):
        return list(self.shas)

    def read(self, commit_sha, path):
        return f"mod_version={self.versions[self.shas.index(commit_sha)]}\n"

    def tags(self):
        return dict(self._tags)

    def runtime_digest(self, commit_sha):
        return self.digests.get(commit_sha, commit_sha)  # every commit changes the runtime unless a test says otherwise


def run_plan(repo, releases=()):
    return release.plan(repo, repo.shas[-1], list(releases))


class AllocationTests(unittest.TestCase):
    def test_initial_release_uses_new_mod_version(self):
        self.assertEqual(run_plan(FakeRepo(["3.1.0"], tags={"3.0.2": sha(99)}))[0]["version"], "3.1.0")

    def test_unchanged_mod_version_increments_patch(self):
        repo = FakeRepo(["3.1.0", "3.1.0", "3.1.0"])
        self.assertEqual([p["version"] for p in run_plan(repo)], ["3.1.0", "3.1.1", "3.1.2"])

    def test_explicit_minor_then_patch(self):
        repo = FakeRepo(["3.1.0", "3.1.0", "3.2.0", "3.2.0"])
        self.assertEqual([p["version"] for p in run_plan(repo)], ["3.1.0", "3.1.1", "3.2.0", "3.2.1"])

    def test_explicit_major(self):
        repo = FakeRepo(["3.1.0", "4.0.0", "4.0.0"])
        self.assertEqual([p["version"] for p in run_plan(repo)], ["3.1.0", "4.0.0", "4.0.1"])

    def test_never_decrements_when_mod_version_lags_behind(self):
        repo = FakeRepo(["3.1.0"], tags={"3.4.2": sha(99)})
        self.assertEqual(run_plan(repo)[0]["version"], "3.4.3")

    def test_reserved_draft_version_is_not_reused_for_another_commit(self):
        repo = FakeRepo(["3.1.0"])
        self.assertEqual(run_plan(repo, [draft("3.1.0", sha(99))])[0]["version"], "3.1.1")

    def test_prerelease_and_non_semver_tags_are_ignored(self):
        repo = FakeRepo(["3.1.0"])
        self.assertEqual(run_plan(repo, [published("3.1.0-main.4"), published("nightly")])[0]["version"], "3.1.0")

    def test_invalid_mod_version_is_rejected(self):
        with self.assertRaises(ValueError):
            run_plan(FakeRepo(["3.1.0-rc1"]))

    def test_every_commit_kind_gets_a_release(self):
        # Documentation, dependency and configuration commits are indistinguishable to the planner on purpose.
        self.assertEqual(len(run_plan(FakeRepo(["3.1.0"] * 4))), 4)


class ReconciliationTests(unittest.TestCase):
    def test_published_commits_are_skipped_and_the_rest_resume_in_order(self):
        repo = FakeRepo(["3.1.0"] * 3, tags={"3.1.0": sha(1)})
        pending = run_plan(repo, [published("3.1.0")])
        self.assertEqual([(p["sha"], p["version"]) for p in pending], [(sha(2), "3.1.1"), (sha(3), "3.1.2")])

    def test_everything_released_means_nothing_to_do(self):
        repo = FakeRepo(["3.1.0"] * 2, tags={"3.1.0": sha(1), "3.1.1": sha(2)})
        self.assertEqual(run_plan(repo, [published("3.1.0"), published("3.1.1")]), [])

    def test_overlapping_runs_plan_identically(self):
        repo = FakeRepo(["3.1.0"] * 3)
        self.assertEqual(run_plan(repo), run_plan(repo))

    def test_canceled_run_is_recovered_by_the_next_plan_with_the_same_versions(self):
        repo = FakeRepo(["3.1.0"] * 3, tags={"3.1.0": sha(1)})
        first = run_plan(repo, [published("3.1.0")])
        repo._tags["3.1.1"] = sha(2)  # the canceled run got as far as tagging commit 2
        again = run_plan(repo, [published("3.1.0")])
        self.assertEqual([p["version"] for p in again], [p["version"] for p in first])

    def test_existing_tag_without_release_is_recovered_not_reallocated(self):
        repo = FakeRepo(["3.1.0"] * 2, tags={"3.1.0": sha(1)})
        self.assertEqual(run_plan(repo)[0], {"sha": sha(1), "version": "3.1.0"})

    def test_existing_draft_for_the_same_commit_is_recovered(self):
        repo = FakeRepo(["3.1.0"])
        self.assertEqual(run_plan(repo, [draft("3.1.0", sha(1))])[0]["version"], "3.1.0")

    def test_two_published_releases_on_one_commit_is_a_conflict(self):
        repo = FakeRepo(["3.1.0"], tags={"3.1.0": sha(1), "3.1.1": sha(1)})
        with self.assertRaises(release.Conflict):
            run_plan(repo, [published("3.1.0"), published("3.1.1")])

    def test_two_unpublished_versions_on_one_commit_is_a_conflict(self):
        repo = FakeRepo(["3.1.0"], tags={"3.1.0": sha(1), "3.1.1": sha(1)})
        with self.assertRaises(release.Conflict):
            run_plan(repo)

    def test_commits_that_do_not_change_the_runtime_inputs_get_no_release_and_no_version(self):
        repo = FakeRepo(["3.1.0"] * 4, tags={"3.1.0": sha(1)},
                        digests={sha(1): "A", sha(2): "A", sha(3): "B", sha(4): "B"})
        pending = run_plan(repo, [published("3.1.0")])
        self.assertEqual([(p["sha"], p["version"]) for p in pending], [(sha(3), "3.1.1")])

    def test_docs_only_history_after_a_release_plans_nothing(self):
        repo = FakeRepo(["3.1.0"] * 3, tags={"3.1.0": sha(1)}, digests={sha(i): "A" for i in (1, 2, 3)})
        self.assertEqual(run_plan(repo, [published("3.1.0")]), [])

    def test_a_mod_version_bump_alone_is_a_release(self):
        # mod_version lives in gradle.properties, which is a runtime input, so its digest changes.
        repo = FakeRepo(["3.1.0", "3.2.0"], tags={"3.1.0": sha(1)}, digests={sha(1): "A", sha(2): "B"})
        self.assertEqual([p["version"] for p in run_plan(repo, [published("3.1.0")])], ["3.2.0"])

    def test_first_release_never_skips_the_first_commit(self):
        repo = FakeRepo(["3.1.0"] * 2, digests={sha(1): "A", sha(2): "A"})
        self.assertEqual([p["version"] for p in run_plan(repo)], ["3.1.0"])

    def test_an_unpublished_tag_is_recovered_even_when_the_runtime_did_not_change(self):
        repo = FakeRepo(["3.1.0"] * 2, tags={"3.1.0": sha(1), "3.1.1": sha(2)}, digests={sha(1): "A", sha(2): "A"})
        self.assertEqual([p["version"] for p in run_plan(repo, [published("3.1.0")])], ["3.1.1"])


class RealGitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.addCleanup(self.tmp.cleanup)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.invalid")
        self.git("config", "user.name", "t")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.root, *args], text=True).strip()

    def commit(self, files, message):
        for name, text in files.items():
            path = Path(self.root, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def test_only_commits_since_the_policy_marker_are_released(self):
        self.commit({"gradle.properties": "mod_version=3.0.2\n"}, "old")
        first = self.commit({release.POLICY_MARKER: release.POLICY_LINE, "gradle.properties": "mod_version=3.1.0\n"}, "adopt")
        second = self.commit({"README.md": "docs"}, "docs")
        repo = release.Repo(self.root)
        self.assertEqual(repo.mainline(second), [first, second])

    def test_commits_under_an_older_policy_version_are_never_released(self):
        self.commit({release.POLICY_MARKER: "policy-version: 1\n", "gradle.properties": "mod_version=3.1.0\n"}, "old model")
        current = self.commit({release.POLICY_MARKER: release.POLICY_LINE + "\n"}, "new model")
        self.assertEqual(release.Repo(self.root).mainline(current), [current])

    def test_merged_feature_commits_are_not_released_individually(self):
        base = self.commit({release.POLICY_MARKER: release.POLICY_LINE, "gradle.properties": "mod_version=3.1.0\n"}, "adopt")
        self.git("checkout", "-q", "-b", "feature")
        self.commit({"a.txt": "1"}, "feature one")
        self.commit({"a.txt": "2"}, "feature two")
        self.git("checkout", "-q", "main")
        self.git("merge", "--no-ff", "-q", "-m", "merge feature", "feature")
        merge = self.git("rev-parse", "HEAD")
        self.assertEqual(release.Repo(self.root).mainline(merge), [base, merge])

    def test_runtime_digest_ignores_docs_but_not_code_or_mod_version(self):
        a = self.commit({release.POLICY_MARKER: release.POLICY_LINE, "gradle.properties": "mod_version=3.1.0\nx=1\n",
                         "src/Main.kt": "1"}, "a")
        b = self.commit({"README.md": "docs", ".github/workflows/x.yml": "ci"}, "b")
        c = self.commit({"src/Main.kt": "2"}, "c")
        d = self.commit({"gradle.properties": "mod_version=3.2.0\nx=1\n"}, "d")
        repo = release.Repo(self.root)
        self.assertEqual(repo.runtime_digest(a), repo.runtime_digest(b))
        self.assertNotEqual(repo.runtime_digest(b), repo.runtime_digest(c))
        self.assertNotEqual(repo.runtime_digest(c), repo.runtime_digest(d))


def make_candidate(directory, version="3.1.0", metadata_version=None, corrupt_checksum=False):
    jar = Path(directory, release.jar_name(version))
    with zipfile.ZipFile(jar, "w") as archive:
        archive.writestr("META-INF/neoforge.mods.toml", f'version="{metadata_version or version}"\n')
    data = jar.read_bytes()
    text = release.checksum_text(version, data)
    Path(directory, f"{jar.name}.sha512").write_text(("0" * 128 + text[128:]) if corrupt_checksum else text)
    return data


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_valid_candidate_yields_jar_and_checksum(self):
        make_candidate(self.tmp.name)
        self.assertEqual(sorted(release.read_candidate(self.tmp.name, "3.1.0")),
                         ["sethome-3.1.0.jar", "sethome-3.1.0.jar.sha512"])

    def test_missing_artifact(self):
        with self.assertRaises(FileNotFoundError):
            release.read_candidate(self.tmp.name, "3.1.0")

    def test_checksum_mismatch(self):
        make_candidate(self.tmp.name, corrupt_checksum=True)
        with self.assertRaisesRegex(ValueError, "SHA-512"):
            release.read_candidate(self.tmp.name, "3.1.0")

    def test_embedded_version_must_match(self):
        make_candidate(self.tmp.name, metadata_version="3.0.9")
        with self.assertRaisesRegex(ValueError, "metadata"):
            release.read_candidate(self.tmp.name, "3.1.0")


class FakeGitHub:
    def __init__(self):
        self.tags, self.items, self.assets, self.next_id = {}, {}, {}, 1
        self.fail_upload_at = None
        self.uploads = 0
        self.log = []

    def releases(self):
        return [self.view(item) for item in self.items.values()]

    def view(self, item):
        return {**item, "assets": [{"id": i, "name": n} for i, (n, _) in
                                   ((i, self.assets[i]) for i in item["asset_ids"])]}

    def tag_commit(self, version):
        return self.tags.get(version)

    def create_draft(self, version, sha_, notes, files):
        item = {"id": self.next_id, "tag_name": version, "draft": True, "target_commitish": sha_, "asset_ids": []}
        self.items[self.next_id] = item
        self.next_id += 1
        self.log.append(("draft", version))
        for name, data in files.items():
            self.upload(item, name, data)
        return self.view(item)

    def upload(self, rel, name, data):
        self.uploads += 1
        if self.fail_upload_at == self.uploads:
            raise RuntimeError("network failure")
        self.assets[self.next_id] = (name, data)
        self.items[rel["id"]]["asset_ids"].append(self.next_id)
        self.next_id += 1

    def download(self, asset_id):
        return self.assets[asset_id][1]

    def delete_asset(self, asset_id):
        for item in self.items.values():
            if asset_id in item["asset_ids"]:
                item["asset_ids"].remove(asset_id)
        del self.assets[asset_id]

    def release(self, release_id):
        return self.view(self.items[release_id])

    def publish(self, release_id):
        item = self.items[release_id]
        item["draft"] = False
        self.tags.setdefault(item["tag_name"], item["target_commitish"])  # GitHub tags the target on publication
        self.log.append(("publish", item["tag_name"]))


EXPECTED = {"sethome-3.1.0.jar": b"jar", "sethome-3.1.0.jar.sha512": b"sum"}


class PublishTests(unittest.TestCase):
    def test_creates_draft_with_assets_and_publishes_last(self):
        gh = FakeGitHub()
        self.assertEqual(release.ensure_release(gh, "3.1.0", sha(1), EXPECTED, "notes"), "published")
        self.assertEqual([step for step, _ in gh.log], ["draft", "publish"])
        self.assertEqual(gh.tags, {"3.1.0": sha(1)})
        self.assertEqual(sorted(name for name, _ in gh.assets.values()), sorted(EXPECTED))

    def test_published_release_with_verified_assets_is_skipped(self):
        gh = FakeGitHub()
        release.ensure_release(gh, "3.1.0", sha(1), EXPECTED, "notes")
        self.assertEqual(release.ensure_release(gh, "3.1.0", sha(1), EXPECTED, "notes"), "already-published")
        self.assertEqual(len(gh.items), 1)

    def test_published_release_with_different_bytes_is_a_conflict_and_untouched(self):
        gh = FakeGitHub()
        release.ensure_release(gh, "3.1.0", sha(1), EXPECTED, "notes")
        with self.assertRaises(release.Conflict):
            release.ensure_release(gh, "3.1.0", sha(1), {**EXPECTED, "sethome-3.1.0.jar": b"other"}, "notes")
        self.assertFalse(gh.items[1]["draft"])

    def test_tag_on_another_commit_is_never_moved(self):
        gh = FakeGitHub()
        gh.tags["3.1.0"] = sha(9)
        with self.assertRaises(release.Conflict):
            release.ensure_release(gh, "3.1.0", sha(1), EXPECTED, "notes")
        self.assertEqual(gh.tags["3.1.0"], sha(9))

    def test_draft_missing_an_asset_is_completed_without_duplicates(self):
        gh = FakeGitHub()
        gh.create_draft("3.1.0", sha(1), "", {"sethome-3.1.0.jar": b"jar"})  # a run that died after the first upload
        self.assertEqual(release.ensure_release(gh, "3.1.0", sha(1), EXPECTED, "notes"), "published")
        self.assertEqual(len(gh.items), 1)
        self.assertEqual(sorted(name for name, _ in gh.assets.values()), sorted(EXPECTED))

    def test_draft_with_a_corrupt_asset_is_repaired_before_publishing(self):
        gh = FakeGitHub()
        gh.create_draft("3.1.0", sha(1), "", {"sethome-3.1.0.jar": b"corrupt"})
        self.assertEqual(release.ensure_release(gh, "3.1.0", sha(1), EXPECTED, "notes"), "published")
        self.assertIn(b"jar", [data for _, data in gh.assets.values()])
        self.assertNotIn(b"corrupt", [data for _, data in gh.assets.values()])

    def test_draft_with_an_unexpected_asset_is_a_conflict(self):
        gh = FakeGitHub()
        gh.create_draft("3.1.0", sha(1), "", {"surprise.bin": b"?"})
        with self.assertRaises(release.Conflict):
            release.ensure_release(gh, "3.1.0", sha(1), EXPECTED, "notes")
        self.assertTrue(gh.items[1]["draft"])

    def test_failed_publication_is_retried_by_the_next_run(self):
        gh = FakeGitHub()
        with patch.object(gh, "publish", side_effect=RuntimeError("api down")):
            with self.assertRaises(RuntimeError):
                release.ensure_release(gh, "3.1.0", sha(1), EXPECTED, "notes")
        self.assertEqual(release.ensure_release(gh, "3.1.0", sha(1), EXPECTED, "notes"), "published")
        self.assertEqual(len(gh.items), 1)


class GitHubApiTests(unittest.TestCase):
    def test_booleans_are_sent_as_json_literals_and_strings_as_strings(self):
        calls = []

        def fake_run(args, **kwargs):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0, stdout="{}", stderr="")

        with patch.object(release.subprocess, "run", fake_run):
            release.GitHub("o/r").api("repos/o/r/releases", "POST",
                                      {"draft": True, "prerelease": False, "name": "True", "make_latest": "true"})
        args = calls[0]
        self.assertIn("-F", args)
        self.assertIn("draft=true", args)
        self.assertIn("prerelease=false", args)
        self.assertIn("name=True", args)
        self.assertEqual(args[args.index("name=True") - 1], "-f")


class CreateDraftTests(unittest.TestCase):
    def test_draft_is_created_with_gh_release_create_and_its_assets(self):
        calls = []

        def fake_run(args, **kwargs):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0, stdout="[[]]", stderr="")

        gh = release.GitHub("o/r")
        draft = {"tag_name": "3.2.0", "draft": True, "id": 7, "assets": []}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"RUNNER_TEMP": tmp}), \
                patch.object(release.subprocess, "run", fake_run), patch.object(gh, "releases", lambda: [draft]):
            self.assertEqual(gh.create_draft("3.2.0", sha(1), "notes", {"a.jar": b"1", "a.jar.sha512": b"2"}), draft)
        args = calls[0]
        self.assertEqual(args[:4], ["gh", "release", "create", "3.2.0"])
        for flag in ("--draft", "--target", sha(1), "--notes", "notes"):
            self.assertIn(flag, args)
        self.assertEqual(sorted(Path(a).name for a in args if a.endswith((".jar", ".sha512"))), ["a.jar", "a.jar.sha512"])


class UploadTests(unittest.TestCase):
    def test_assets_are_uploaded_to_the_draft_by_release_id(self):
        calls = []
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"RUNNER_TEMP": tmp}), \
                patch.object(release.subprocess, "run", lambda args, **kw: calls.append(args)):
            release.GitHub("o/r").upload({"id": 42, "tag_name": "3.2.0"}, "sethome-3.2.0.jar", b"jar")
        args = calls[0]
        self.assertEqual(args[:3], ["gh", "api", "--method"])
        self.assertIn("https://uploads.github.com/repos/o/r/releases/42/assets?name=sethome-3.2.0.jar", args)
        self.assertNotIn("release", args[:2])


class GuardTests(unittest.TestCase):
    def test_only_main_may_release(self):
        for ref in ("refs/heads/feature/x", "refs/pull/1/merge", "refs/tags/3.1.0", None):
            env = {"GITHUB_REPOSITORY": "o/r"}
            if ref:
                env["GITHUB_REF"] = ref
            with patch.dict(os.environ, env, clear=True), self.assertRaises(release.Conflict):
                release.main("plan")

    def test_commit_and_version_validation(self):
        with self.assertRaises(ValueError):
            release.commit("abc")
        with self.assertRaises(ValueError):
            release.mod_version("mod_version=1.0\n")
        with self.assertRaises(ValueError):
            release.mod_version("a=1\n")

    def test_release_notes_list_changes_and_verification(self):
        class Notes(FakeRepo):
            def read(self, commit_sha, path):
                return ("minecraft_version_range=[26.1.2,26.5)\nneo_version_range=[26.1.2.109,)\n"
                        "kotlinlangforge_version=2.20.2-k2.5.0-3.1+neoforge\n")

            def subjects(self, previous, commit_sha):
                return ["docs: update readme"]

        text = release.release_notes(Notes(["3.1.1"]), "3.1.1", sha(1), "3.1.0")
        for needle in ("[26.1.2,26.5)", "docs: update readme", "sha512sum --check sethome-3.1.1.jar.sha512",
                       "gh attestation verify sethome-3.1.1.jar"):
            self.assertIn(needle, text)


class WorkflowPolicyTests(unittest.TestCase):
    workflows = {path.name: path.read_text() for path in (ROOT / ".github/workflows").glob("*.yml")}

    def test_no_modrinth_publication_anywhere(self):
        for name, text in self.workflows.items():
            self.assertNotIn("modrinth", text.lower(), name)
        self.assertNotIn("modrinth", (ROOT / ".github/scripts/release.py").read_text().lower())
        self.assertNotIn("publish.yml", self.workflows)

    def test_release_triggers_are_main_dispatch_and_schedule_only(self):
        text = self.workflows["release.yml"]
        self.assertIn("branches: [main]", text)
        self.assertIn("workflow_dispatch:", text)
        self.assertIn("cron: '17 * * * *'", text)
        self.assertNotIn("pull_request", text)
        self.assertNotIn("paths:", text)

    def test_releases_never_push_commits_so_they_cannot_loop(self):
        for name, text in self.workflows.items():
            self.assertNotRegex(text, r"git (push|commit)", name)

    def test_release_runs_are_serialized_and_never_canceled(self):
        text = self.workflows["release.yml"]
        self.assertRegex(text, r"concurrency:\s+group: release\s+cancel-in-progress: false")
        self.assertIn("max-parallel: 1", text)

    def test_pull_requests_get_no_write_or_secret_access(self):
        text = self.workflows["build.yml"]
        self.assertNotIn("secrets", text)
        self.assertNotIn("write", text)

    def test_actions_are_pinned_to_commit_shas(self):
        for name, text in self.workflows.items():
            for use in re.findall(r"^\s*(?:-\s*)?uses:\s*(\S+)", text, re.MULTILINE):
                if use.startswith("./"):
                    continue
                self.assertRegex(use, r"@[0-9a-f]{40}$", f"{name}: {use}")

    def test_contents_write_is_limited_to_the_release_chain(self):
        for name, text in self.workflows.items():
            expected = 1 if name in ("release.yml", "release-commit.yml") else 0
            self.assertEqual(text.count("contents: write"), expected, name)

    def test_releases_need_no_self_hosted_runner_and_publish_waits_for_build_and_sonar_runs_only_on_pull_requests(self):
        for name, text in self.workflows.items():
            self.assertNotIn("self-hosted", text, name)
            self.assertNotIn("minecraft-qa", text, name)
            self.assertNotIn("qualification", text, name)
        text = self.workflows["release-commit.yml"]
        self.assertRegex(text[text.index("  publish:"):], r"needs: \[build\]")
        self.assertNotIn("sonar", text.lower())
        self.assertIn("./.github/workflows/sonar-scan.yml", self.workflows["sonar-pull-request.yml"])
        self.assertNotIn("runtime-qa", text)
        self.assertFalse((ROOT / ".github/actionlint.yaml").exists())

    def test_release_tooling_comes_from_the_workflow_commit_not_the_released_commit(self):
        text = self.workflows["release-commit.yml"]
        self.assertGreaterEqual(text.count("ref: ${{ github.sha }}"), 2)
        for call in re.findall(r"python3 (\S*release\.py) ", text):
            self.assertEqual(call, ".release-tools/.github/scripts/release.py")

    def test_only_the_publish_job_writes_contents(self):
        text = self.workflows["release-commit.yml"]
        publish = text[text.index("  publish:"):]
        self.assertIn("contents: write", publish)


if __name__ == "__main__":
    unittest.main()
