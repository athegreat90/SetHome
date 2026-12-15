"""Continuous GitHub releases: every mainline commit gets exactly one release, reconciled from repository state.

Durable state is only git tags and GitHub releases: a tag `MAJOR.MINOR.PATCH` points at the commit it was built
from, and a published release for that tag means the commit is done. Nothing is committed back to main.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid
import zipfile

ARTIFACT = "sethome"
POLICY_MARKER = ".github/release-policy"
RUNTIME_PATHS = ("src", "build.gradle", "settings.gradle", "gradle.properties", "gradle")
STABLE = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", re.ASCII)


class Conflict(Exception):
    """An identity or integrity conflict that automation must not resolve by itself."""


class Blocked(Exception):
    """A mandatory gate has no verifiable result; the release must wait instead of bypassing it."""


def parse(version):
    match = STABLE.fullmatch(version)
    if not match:
        raise ValueError(f"Expected strict MAJOR.MINOR.PATCH, got {version!r}")
    return tuple(int(part) for part in match.groups())


def mod_version(text):
    values = re.findall(r"^\s*mod_version\s*=\s*(.*?)\s*$", text, re.MULTILINE)
    if len(values) != 1:
        raise ValueError("Expected exactly one mod_version property")
    parse(values[0])
    return values[0]


def commit(value):
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("Expected a full commit SHA")
    return value


def runtime_digest_of(files):
    """Digest of everything that can change packaged behavior; mod_version is excluded because it is metadata."""
    digest = hashlib.sha256()
    for name in sorted(files):
        data = files[name]
        if name == "gradle.properties":
            data = re.sub(rb"^mod_version=.*$", b"mod_version=", data, flags=re.MULTILINE)
        digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    return digest.hexdigest()


class Repo:
    """The git operations release planning needs; tests substitute an in-memory double."""

    def __init__(self, root="."):
        self.root = root

    def git(self, *args, raw=False):
        out = subprocess.check_output(["git", "-C", self.root, *args])
        return out if raw else out.decode().strip()

    def head(self):
        return self.git("rev-parse", "HEAD")

    def mainline(self, tip):
        """First-parent commits that carry the release policy marker, oldest first."""
        shas = self.git("rev-list", "--first-parent", tip).split()
        selected = []
        for sha in shas:
            if subprocess.run(["git", "-C", self.root, "cat-file", "-e", f"{sha}:{POLICY_MARKER}"],
                              capture_output=True).returncode:
                break
            selected.append(sha)
        return selected[::-1]

    def read(self, sha, path):
        return self.git("show", f"{sha}:{path}", raw=True).decode()

    def tags(self):
        names = self.git("tag", "--list").split()
        return {name: self.git("rev-list", "-n1", name) for name in names if STABLE.fullmatch(name)}

    def runtime_digest(self, sha):
        names = self.git("ls-tree", "-r", "--name-only", sha, "--", *RUNTIME_PATHS).split()
        return runtime_digest_of({name: self.git("show", f"{sha}:{name}", raw=True) for name in names})

    def subjects(self, previous, sha):
        span = f"{previous}..{sha}" if previous else sha
        return self.git("log", "--first-parent", "--pretty=%s", span).splitlines()


def plan(repo, tip, releases, qualification_digest):
    """Return the pending mainline commits, oldest first, each with its version and qualification-reuse source.

    `releases` is the GitHub release list (drafts included). `qualification_digest(tag)` returns the runtime digest a
    published release was qualified with, or None.
    """
    published = {item["tag_name"] for item in releases if not item["draft"] and STABLE.fullmatch(item["tag_name"])}
    drafts = {item["tag_name"]: item for item in releases if item["draft"] and STABLE.fullmatch(item["tag_name"])}
    tags = repo.tags()
    reserved = set(tags) | published | set(drafts)
    at_commit = {}
    for name, sha in tags.items():
        at_commit.setdefault(sha, []).append(name)
    previous = max(published, key=parse, default=None)
    previous_digest = qualification_digest(previous) if previous else None
    pending = []
    for sha in repo.mainline(tip):
        names = at_commit.get(sha, [])
        done = [name for name in names if name in published]
        if len(done) > 1:
            raise Conflict(f"Commit {sha} has several published releases: {sorted(done)}")
        if done:
            previous, previous_digest = done[0], qualification_digest(done[0])
            continue
        owned = names or [name for name, draft in drafts.items() if draft.get("target_commitish") == sha]
        if len(owned) > 1:
            raise Conflict(f"Commit {sha} is claimed by several unpublished versions: {sorted(owned)}")
        version = owned[0] if owned else allocate(mod_version(repo.read(sha, "gradle.properties")), reserved)
        reserved.add(version)
        digest = repo.runtime_digest(sha)
        pending.append({"sha": sha, "version": version,
                        "reuse_from": previous if previous and digest == previous_digest else ""})
        previous, previous_digest = version, digest
    return pending


def allocate(base, reserved):
    """mod_version when it is new and highest; otherwise the next patch above every version ever reserved."""
    highest = max((parse(name) for name in reserved), default=(0, 0, 0))
    if parse(base) > highest:
        return base
    return "{}.{}.{}".format(highest[0], highest[1], highest[2] + 1)


def jar_name(version):
    return f"{ARTIFACT}-{version}.jar"


def checksum_text(version, data):
    return f"{hashlib.sha512(data).hexdigest()}  {jar_name(version)}\n"


def read_candidate(directory, version):
    """Verify the candidate directory and return {asset name: bytes} for the jar and its SHA-512 file."""
    folder = Path(directory)
    jar = folder / jar_name(version)
    if not jar.is_file():
        raise FileNotFoundError(f"Expected packaged mod JAR: {jar}")
    data = jar.read_bytes()
    with zipfile.ZipFile(jar) as archive:
        metadata = archive.read("META-INF/neoforge.mods.toml").decode()
    if not re.search(rf'^version="{re.escape(version)}"', metadata, re.MULTILINE):
        raise ValueError("Jar metadata does not carry the release version")
    checksum = folder / f"{jar_name(version)}.sha512"
    if not checksum.is_file() or checksum.read_text() != checksum_text(version, data):
        raise ValueError("SHA-512 file does not match the jar")
    return {jar.name: data, checksum.name: checksum.read_bytes()}


def qualification_name(version):
    return f"{ARTIFACT}-{version}.qualification.json"


def check_qualification(record, version, sha, jar_sha512, digest):
    """A release needs a PASS record for exactly this commit, version, artifact and runtime inputs."""
    if record.get("status") != "PASS":
        raise Blocked(f"Runtime qualification is {record.get('status', 'missing')}, not PASS")
    expected = {"sha": sha, "version": version, "jar_sha512": jar_sha512, "runtime_digest": digest}
    wrong = sorted(key for key, value in expected.items() if record.get(key) != value)
    if wrong:
        raise Blocked(f"Qualification record does not match this candidate: {wrong}")
    if not record.get("reused_from") and not record.get("scenarios"):
        raise Blocked("Qualification record lists no executed scenarios")


def reuse_record(previous, version, sha, jar_sha512, digest, source):
    """Carry a PASS record forward when the runtime inputs are provably unchanged."""
    if previous.get("status") != "PASS" or previous.get("runtime_digest") != digest:
        raise Blocked("Runtime inputs changed since the last qualified release; a real qualification is required")
    return {**previous, "sha": sha, "version": version, "jar_sha512": jar_sha512, "runtime_digest": digest,
            "reused_from": source, "scenarios": previous.get("scenarios", [])}


class GitHub:
    """gh CLI wrapper; every mutation goes through the runner's GITHUB_TOKEN."""

    def __init__(self, repository):
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository, re.ASCII):
            raise ValueError("Invalid repository")
        self.repository = repository

    def api(self, endpoint, method="GET", fields=None, paginate=False):
        args = ["gh", "api", "--method", method]
        if paginate:
            args += ["--paginate", "--slurp"]
        for key, value in (fields or {}).items():
            args += ["-f" if isinstance(value, str) else "-F", f"{key}={value}"]
        result = subprocess.run([*args, endpoint], capture_output=True, text=True)
        if result.returncode:
            if "HTTP 404" in result.stderr:
                return None
            raise RuntimeError(f"GitHub API failed for {endpoint}: {result.stderr}")
        data = json.loads(result.stdout) if result.stdout.strip() else None
        return [item for page in data for item in page] if paginate else data

    def releases(self):
        return self.api(f"repos/{self.repository}/releases?per_page=100", paginate=True) or []

    def tag_commit(self, version):
        ref = self.api(f"repos/{self.repository}/git/ref/tags/{version}")
        if ref is None:
            return None
        obj = ref["object"]
        if obj["type"] == "tag":
            obj = self.api(f"repos/{self.repository}/git/tags/{obj['sha']}")["object"]
        return obj["sha"]

    def create_tag(self, version, sha):
        self.api(f"repos/{self.repository}/git/refs", "POST", {"ref": f"refs/tags/{version}", "sha": sha})

    def create_draft(self, version, sha, notes):
        return self.api(f"repos/{self.repository}/releases", "POST",
                        {"tag_name": version, "target_commitish": sha, "name": version, "body": notes,
                         "draft": True, "prerelease": False})

    def upload(self, release, name, data):
        path = Path(os.environ.get("RUNNER_TEMP", ".")) / uuid.uuid4().hex / name
        path.parent.mkdir(parents=True)
        path.write_bytes(data)
        subprocess.run(["gh", "release", "upload", release["tag_name"], str(path), "--repo", self.repository],
                       check=True)

    def download(self, asset_id):
        return subprocess.check_output(
            ["gh", "api", "-H", "Accept: application/octet-stream",
             f"repos/{self.repository}/releases/assets/{asset_id}"])

    def delete_asset(self, asset_id):
        self.api(f"repos/{self.repository}/releases/assets/{asset_id}", "DELETE")

    def release(self, release_id):
        return self.api(f"repos/{self.repository}/releases/{release_id}")

    def publish(self, release_id):
        self.api(f"repos/{self.repository}/releases/{release_id}", "PATCH", {"draft": False, "make_latest": "true"})


def verify_assets(gh, release, expected):
    names = sorted(asset["name"] for asset in release["assets"])
    if names != sorted(expected):
        raise Conflict(f"Release assets are {names}, expected {sorted(expected)}")
    for asset in release["assets"]:
        if gh.download(asset["id"]) != expected[asset["name"]]:
            raise Conflict(f"Uploaded asset {asset['name']} differs from the candidate")


def ensure_release(gh, version, sha, expected, notes):
    """Create or recover the draft for this exact commit and version, verify its bytes, then publish."""
    parse(version)
    tagged = gh.tag_commit(version)
    if tagged not in (None, sha):
        raise Conflict("Existing tag points at a different commit")
    existing = next((item for item in gh.releases() if item["tag_name"] == version), None)
    if existing is not None and not existing["draft"]:
        verify_assets(gh, existing, expected)
        return "already-published"
    if tagged is None:
        gh.create_tag(version, sha)
    release = existing or gh.create_draft(version, sha, notes)
    present = {asset["name"]: asset for asset in release["assets"]}
    for name in present.keys() - expected.keys():
        raise Conflict(f"Draft contains an unexpected asset {name}")
    for name, data in expected.items():
        if name in present and gh.download(present[name]["id"]) == data:
            continue
        if name in present:
            gh.delete_asset(present[name]["id"])
        gh.upload(release, name, data)
    release = gh.release(release["id"])
    verify_assets(gh, release, expected)
    gh.publish(release["id"])
    return "published"


def release_notes(repo, version, sha, previous):
    properties = repo.read(sha, "gradle.properties")

    def value(key):
        return re.search(rf"^{key}=(.*)$", properties, re.MULTILINE).group(1).strip()

    changes = "\n".join(f"- {subject}" for subject in repo.subjects(previous, sha)) or "- No changes recorded."
    name = jar_name(version)
    return (
        f"## Requirements\n\n"
        f"- Minecraft {value('minecraft_version_range')}, NeoForge {value('neo_version_range')}, Java 25.\n"
        f"- [KotlinLangForge](https://github.com/btwonion/KotlinLangForge) {value('kotlinlangforge_version')} "
        f"or newer must be installed next to this mod.\n- Server side only: players do not need the mod.\n\n"
        f"## Changes\n\n{changes}\n\nSee CHANGELOG.md for curated notes.\n\n"
        f"## Verify the download\n\n```bash\nsha512sum --check {name}.sha512\n"
        f"gh attestation verify {name} --repo OWNER/REPOSITORY\n```\n"
    )


def output(**values):
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        for key, value in values.items():
            delimiter = uuid.uuid4().hex
            stream.write(f"{key}<<{delimiter}\n{value}\n{delimiter}\n")


def load_record(gh, release, version):
    asset = next((a for a in release["assets"] if a["name"] == qualification_name(version)), None)
    return json.loads(gh.download(asset["id"])) if asset else None


def main(command):
    if os.environ.get("GITHUB_REF") != "refs/heads/main":
        raise Conflict("Releases are only produced from refs/heads/main")
    repository = os.environ["GITHUB_REPOSITORY"]
    gh = GitHub(repository)
    repo = Repo()
    by_tag = {}

    def digest_of(tag):
        release = by_tag.get(tag)
        record = load_record(gh, release, tag) if release else None
        return record.get("runtime_digest") if record else None

    if command == "plan":
        releases = gh.releases()
        by_tag.update({item["tag_name"]: item for item in releases if not item["draft"]})
        pending = plan(repo, repo.head(), releases, digest_of)
        output(matrix=json.dumps({"include": pending}), count=len(pending))
        return
    version = os.environ["VERSION"]
    sha = commit(os.environ["COMMIT"])
    if repo.head() != sha:
        raise ValueError("Checkout is not the requested commit")
    expected = read_candidate(os.environ.get("JAR_DIRECTORY", "build/libs"), version)
    if command == "candidate":
        return
    jar_sha512 = hashlib.sha512(expected[jar_name(version)]).hexdigest()
    digest = repo.runtime_digest(sha)
    qualification = Path(os.environ.get("QUALIFICATION", qualification_name(version)))
    if command == "reuse":
        source = os.environ["REUSE_FROM"]
        release = next(item for item in gh.releases() if item["tag_name"] == source and not item["draft"])
        record = reuse_record(load_record(gh, release, source) or {}, version, sha, jar_sha512, digest, source)
        qualification.write_text(json.dumps(record, indent=2) + "\n")
        return
    if command != "publish":
        raise ValueError("Unknown release command")
    record = json.loads(qualification.read_text())
    check_qualification(record, version, sha, jar_sha512, digest)
    expected[qualification_name(version)] = qualification.read_bytes()
    latest = max((t for t in repo.tags() if parse(t) < parse(version)), key=parse, default=None)
    notes = release_notes(repo, version, sha, latest).replace("OWNER/REPOSITORY", repository)
    print(ensure_release(gh, version, sha, expected, notes))


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Blocked as error:
        print(f"::error::BLOCKED: {error}")
        sys.exit(3)
