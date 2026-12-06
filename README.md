# Chromium Foundation (early development)

This repository is an incomplete Chromium-based C++ foundation experiment. It has a pinned NaïveProxy baseline, an independent GN smoke executable and initial JSON, filesystem and local HTTP streaming tests. It is not an SDK release: security review, network integration, complete test coverage, reproducible host dependencies, update tooling and the third-party license inventory remain outstanding. See [STATUS.md](STATUS.md) and [PLAN.md](PLAN.md).

On Linux x86-64, with the pinned NaïveProxy Git repository available at `references/naiveproxy`:

```sh
./tools/bootstrap.sh
./tools/build.sh debug
./tools/test.sh debug
./tools/build.sh release
./tools/test.sh release
```

The scripts prepare a separate tree under `work/foundation` and refuse to overwrite it. They verify the downloaded Clang archive against the pinned upstream `DEPS` SHA-256. The build still uses host system dependencies; the GN archive checksum is locally derived rather than independently authenticated. The inherited build configuration disables some security features and has not been approved for production. Details and prerequisites are in [docs/build.md](docs/build.md).

The files under `src/foundation` are an overlay, not a standalone Chromium checkout. There is no supported consumer integration or staged upgrade mechanism yet. Do not use upstream `tools/import-upstream.sh` as an update mechanism: it rewrites Git history and removes the source tree. The full third-party license inventory and notices are outstanding; upstream licenses must accompany any distribution.

The fixed Chromium revision has exceeded Chromium’s 70-day HSTS preload freshness window on the tested host; see [security.md](docs/security.md).
