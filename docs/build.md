# Experimental Linux build

The current scripts require Linux x86-64, a pinned commit present in a local NaïveProxy Git repository, Git, curl, SHA-256 utilities, tar with xz, unzip, Python 3, OpenSSL CLI, GNU timeout, Ninja, pkg-config, and the system libraries expected by the upstream configuration. Set `FOUNDATION_UPSTREAM_REPO` to a different local repository or `FOUNDATION_WORKTREE` to a new destination if needed.

`tools/bootstrap.sh` clones the pinned commit to a staging directory, applies three build patches and two network patches, copies the Foundation overlay, verifies the Clang archive using the SHA-256 in the pinned upstream DEPS, and downloads GN at its pinned CIPD Git revision. It retains staging archives and failed stages for inspection and will not overwrite an existing destination. It verifies GN against the locally derived locked checksum, but does not independently authenticate that checksum or pin host libraries. It does not download or verify the Chromium source archive: the selected NaïveProxy Git snapshot already contains its reduced source tree.

The prepared tree is a snapshot of the overlay and patches at bootstrap time. The build refuses a changed overlay; prepare a new destination to pick up changes. Patch modifications likewise require preparing a new destination. These scripts are not an update mechanism and do not replace a working tree.

`tools/build.sh debug|release` generates GN, checks the eight Foundation targets' header dependencies, and builds them. `tools/test.sh [debug|release]` runs the executables and bounded local HTTP streaming and TLS fixtures. The TLS fixture creates a temporary self-signed certificate, checks rejection with an empty trust store and successful HTTPS with that certificate explicitly trusted. Release here is a non-official, non-PGO configuration and is distinct from the upstream baseline Release build. Debug uses component libraries; its executable size does not include those libraries.

The configuration currently carries upstream settings including disabled file protocol support, BackupRefPtr and dangling pointer checks, as well as `use_sysroot=false`. These are unresolved engineering and security decisions, not recommended production defaults. Device-bound sessions are disabled; their enabled build is unvalidated. Running tests establishes only the capabilities explicitly exercised in STATUS.md.

The experimental Linux process runner is described in [process.md](process.md).

The build restores the pinned Chromium HSTS list and enables its generator. Chromium ignores stale preloaded data after 70 days; the selected revision was already stale at the recorded 2026-12-06 test date. See [security.md](security.md).

Before building, `tools/verify-source.py` reconstructs the pinned tracked files with the maintained patches in a temporary directory and compares them to the prepared tree. It also checks the Foundation overlay, selected restored license files and HSTS input digest. It rejects unexpected tracked source edits. This check does not comprehensively verify untracked files, downloaded toolchain bytes after extraction, host libraries or the GN archive.
