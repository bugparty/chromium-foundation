# Chromium Foundation (early development)

This repository is an incomplete Chromium-based C++ foundation experiment. The pinned upstream Release build and its own proxy smoke tests pass on one Linux host. A small independent Foundation executable also builds and runs under inherited upstream Release settings. No SDK release, security audit, reproducible bootstrap, or Foundation networking validation is available yet. See [STATUS.md](STATUS.md) and [PLAN.md](PLAN.md).

The files under `src/foundation` are an overlay for the pinned NaïveProxy source tree, not a standalone Chromium checkout. The root build patch allows GN's existing `root_extra_deps` argument to include the target. The recorded local procedure is in STATUS.md; it assumes the upstream toolchain and a pre-existing baseline build and is not a supported bootstrap or update mechanism. Do not use upstream `tools/import-upstream.sh` as an update mechanism: it rewrites Git history and removes the source tree.

The full third-party license inventory and notices are outstanding. Upstream licenses must accompany any distribution.
