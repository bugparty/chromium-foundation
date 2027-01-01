#!/usr/bin/env python3
"""Stage and validate a pinned NaïveProxy update without replacing active sources."""
import argparse
import base64
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
LICENSES = ("third_party/protobuf/LICENSE", "third_party/protobuf/README.chromium",
            "third_party/perfetto/LICENSE", "third_party/perfetto/README.chromium",
            "third_party/compiler-rt/README.chromium", "third_party/compiler-rt/src/LICENSE.TXT")
HSTS = "net/http/transport_security_state_static.json"
SYSROOTS = "build/linux/sysroot_scripts/sysroots.json"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", help="exact NaïveProxy release tag available in the local repository")
    parser.add_argument("commit", help="exact 40-character commit SHA")
    parser.add_argument("--archive", type=Path, help="already downloaded official Chromium source archive")
    parser.add_argument("--destination", type=Path, required=True, help="new staging directory; never replaced")
    args = parser.parse_args()
    if not re.fullmatch(r"v[0-9][0-9A-Za-z._-]*", args.tag) or not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        parser.error("invalid tag or commit")
    repo = Path(os.environ.get("FOUNDATION_UPSTREAM_REPO", ROOT / "references/naiveproxy")).resolve()
    dest = args.destination.resolve()
    # A destination may not contain the active project or be the active source.
    active = Path(os.environ.get("FOUNDATION_WORKTREE", ROOT / "work/foundation")).resolve()
    if dest == ROOT or dest in ROOT.parents or dest == active or dest in active.parents or active in dest.parents:
        parser.error("destination overlaps the active project or active source tree")
    dest.mkdir(parents=True, exist_ok=False)
    report = dest / "UPDATE_REPORT.md"
    log = dest / "update.log"
    status = "FAILED"
    reason = "Interrupted before completion"
    try:
        if git(ROOT, "status", "--porcelain").strip():
            raise RuntimeError("project working tree must be clean for a reviewable staged snapshot")
        actual = git(repo, "rev-parse", f"refs/tags/{args.tag}^{{commit}}").strip()
        if actual != args.commit:
            raise RuntimeError(f"tag resolves to {actual}, not requested commit")
        version = git(repo, "show", f"{args.commit}:CHROMIUM_VERSION").strip()
        if not re.fullmatch(r"\d+\.\d+\.\d+\.\d+", version):
            raise RuntimeError("invalid Chromium version")
        deps = git(repo, "show", f"{args.commit}:src/DEPS")
        update = git(repo, "show", f"{args.commit}:src/tools/clang/scripts/update.py")
        def match(pattern, text, name):
            found = re.search(pattern, text, re.MULTILINE)
            if not found:
                raise RuntimeError(f"could not identify {name}")
            return found.group(1)
        clang_source_revision = match(r"^CLANG_REVISION = '([^']+)'", update, "Clang revision")
        clang = clang_source_revision + "-" + match(r"^CLANG_SUB_REVISION = (\d+)", update, "Clang subrevision")
        clang_sha = match(r"'object_name': 'Linux_x64/clang-" + re.escape(clang) + r"\.tar\.xz',\s*'sha256sum': '([0-9a-f]{64})'", deps, "Clang digest")
        gn = match(r"'gn_version': 'git_revision:([0-9a-f]{40})'", deps, "GN revision")
        spec = importlib.util.spec_from_file_location("icu", ROOT / "tools/icu.py")
        icu = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(icu)
        icu_commit = icu.deps_commit(deps)
        with tempfile.TemporaryDirectory(prefix="foundation-icu-") as temp:
            icu.fetch(icu_commit, temp)
            icu_sha = icu.digest(temp)
        with urllib.request.urlopen(f"https://chrome-infra-packages.appspot.com/dl/gn/gn/linux-amd64/+/git_revision:{gn}", timeout=60) as response:
            gn_sha = hashlib.sha256(response.read()).hexdigest()
        with urllib.request.urlopen(f"https://chromium.googlesource.com/chromium/src/+/refs/tags/{version}?format=JSON", timeout=60) as response:
            chromium_commit = json.loads(response.read().decode().split("\n", 1)[1])["commit"]
        if not re.fullmatch(r"[a-f0-9]{40}", chromium_commit):
            raise RuntimeError("invalid Chromium commit")
        clang_license_url = ("https://chromium.googlesource.com/external/github.com/llvm/llvm-project/+/%s/llvm/LICENSE.TXT?format=TEXT"
                             % clang_source_revision)
        gn_license_url = f"https://gn.googlesource.com/gn/+/{gn}/LICENSE?format=TEXT"
        def fetch_gitiles_license(url):
            with urllib.request.urlopen(url, timeout=60) as response:
                return base64.b64decode(response.read(), validate=True)
        clang_license = fetch_gitiles_license(clang_license_url)
        gn_license = fetch_gitiles_license(gn_license_url)
        url = f"https://commondatastorage.googleapis.com/chromium-browser-official/chromium-{version}.tar.xz"
        request = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(request, timeout=60) as response:
            expected_size = int(response.headers["Content-Length"])
            hashes = response.headers.get_all("x-goog-hash", [])
        md5_b64 = next((v.split("md5=", 1)[1].split(",", 1)[0].strip()
                        for v in hashes if "md5=" in v), None)
        if not md5_b64:
            raise RuntimeError("no archive MD5 in Google Storage metadata")
        expected_md5 = base64.b64decode(md5_b64, validate=True).hex()
        archive = args.archive.resolve() if args.archive else dest / "chromium.tar.xz"
        if not args.archive:
            with urllib.request.urlopen(url, timeout=60) as response, archive.open("xb") as stream:
                shutil.copyfileobj(response, stream, 1024 * 1024)
        if archive.stat().st_size != expected_size:
            raise RuntimeError("source archive size mismatch")
        digest = hashlib.md5()
        with archive.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected_md5:
            raise RuntimeError("source archive MD5 does not match storage metadata")
        archive_sha = sha256_file(archive)
        wanted = set(LICENSES) | {HSTS, SYSROOTS}
        extracted = {}
        with tarfile.open(archive, "r|xz") as tar:
            for member in tar:
                parts = Path(member.name).parts
                if not member.isfile() or not parts or parts[0] != f"chromium-{version}":
                    continue
                rel = "/".join(parts[1:])
                if rel in wanted:
                    if rel in extracted or member.size > 20_000_000:
                        raise RuntimeError(f"duplicate or oversized archive entry: {rel}")
                    extracted[rel] = tar.extractfile(member).read()
        if set(extracted) != wanted:
            raise RuntimeError(f"missing archive inputs: {sorted(wanted - set(extracted))}")
        project = dest / "project"
        project.mkdir()
        tracked = subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "-z"]).split(b"\0")
        for raw in tracked:
            if not raw:
                continue
            relative = Path(os.fsdecode(raw))
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / relative, target)
        for relative, data in (("licenses/clang/LLVM-LICENSE.TXT", clang_license),
                               ("licenses/gn/LICENSE", gn_license)):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        for rel in LICENSES:
            target = project / "src" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(extracted[rel])
        hsts_sha = hashlib.sha256(extracted[HSTS]).hexdigest()
        sysroots = json.loads(extracted[SYSROOTS])
        sysroot_sha = sysroots["bullseye_amd64"]["Sha256Sum"]
        sysroot_arm64_sha = sysroots["bullseye_arm64"]["Sha256Sum"]
        (project / "CHROMIUM_VERSION").write_text(version + "\n")
        (project / "UPSTREAM.lock").write_text(
            f"# Candidate generated by staged updater; inspect before adoption.\n"
            f"chromium_version={version}\nnaiveproxy_release={args.tag}\nnaiveproxy_commit={args.commit}\n"
            f"chromium_source_url={url}\nchromium_source_sha256={archive_sha}\n"
            f"chromium_source_md5={expected_md5}\nchromium_source_verification=md5_matches_google_storage_metadata_sha256_locally_computed\n"
            f"clang_revision={clang}\nclang_linux_x64_sha256={clang_sha}\n"
            f"gn_revision={gn}\ngn_linux_x64_sha256={gn_sha}\nimport_date_utc={datetime.datetime.now(datetime.timezone.utc).date()}\n"
            f"chromium_git_commit={chromium_commit}\nhsts_preload_sha256={hsts_sha}\n"
            f"clang_license_url={clang_license_url.split('?')[0]}\nclang_license_sha256={hashlib.sha256(clang_license).hexdigest()}\n"
            f"gn_license_url={gn_license_url.split('?')[0]}\ngn_license_sha256={hashlib.sha256(gn_license).hexdigest()}\n"
            f"linux_sysroot_arch=amd64\nlinux_sysroot_sha256={sysroot_sha}\n"
            f"linux_sysroot_arm64_sha256={sysroot_arm64_sha}\n"
            f"icu_git_commit={icu_commit}\nicu_tree_sha256={icu_sha}\n")
        env = {**os.environ, "FOUNDATION_UPSTREAM_REPO": str(repo),
               "FOUNDATION_WORKTREE": str(dest / "source")}
        with log.open("w") as output:
            for cmd in (["./tools/bootstrap.sh"], ["./tools/build.sh", "debug"],
                        ["./tools/test.sh", "debug"], ["./tools/audit-deps.py", "debug"],
                        ["./tools/build.sh", "release"], ["./tools/test.sh", "release"],
                        ["./tools/audit-deps.py", "release"]):
                output.write("\n$ " + " ".join(cmd) + "\n")
                output.flush()
                subprocess.run(cmd, cwd=project, env=env, stdout=output, stderr=subprocess.STDOUT, check=True)
        status = "VALIDATED"
        reason = "Both configurations, integration tests and GN dependency audits passed. Review security, licenses and freshness before adoption."
    except Exception as exc:
        reason = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        report.write_text(f"# Staged update: {status}\n\nTag: `{args.tag}`\n\nCommit: `{args.commit}`\n\n{reason}\n\nThe active source tree was not replaced. See `update.log` if present.\n")
        print(f"{status}: {reason}; report: {report}", flush=True)


if __name__ == "__main__":
    main()
