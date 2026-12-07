# Experimental Linux build

The current scripts require Linux x86-64, a pinned commit present in a local NaïveProxy Git repository, Git, curl, SHA-256 utilities, tar with xz, unzip, Python 3, OpenSSL CLI, GNU timeout, Ninja and pkg-config. Set `FOUNDATION_UPSTREAM_REPO` to a different local repository or `FOUNDATION_WORKTREE` to a new destination if needed.

`tools/bootstrap.sh` clones the pinned commit to a staging directory, applies three build patches and two network patches, copies the Foundation overlay and restored license metadata, verifies the Clang archive using the SHA-256 in pinned upstream DEPS, downloads GN at its pinned CIPD Git revision, then installs the amd64 Debian Bullseye sysroot using the Chromium installer and the checksum in pinned `sysroots.json`. It checks the sysroot digest against `UPSTREAM.lock`, verifies the pinned Clang/GN license texts, and regenerates `THIRD_PARTY_NOTICES` from the retained source tree. The notices file is an explicit review draft with unresolved toolchain/sysroot obligations, not distribution clearance. Bootstrap retains staging archives and failed stages for inspection and will not overwrite an existing destination. The GN digest is locally derived and locked, not independently authenticated. It does not download or verify the Chromium source archive: the selected NaïveProxy Git snapshot already contains its reduced source tree.

The prepared tree is a snapshot of the overlay and patches at bootstrap time. The build refuses a changed overlay; prepare a new destination to pick up changes. Patch modifications likewise require preparing a new destination. These scripts are not an update mechanism and do not replace a working tree.

`tools/build.sh debug|release` generates GN, checks the eight Foundation targets' header dependencies, and builds them. `tools/test.sh [debug|release]` runs the executables and bounded local HTTP streaming and TLS fixtures. The TLS fixture creates a temporary root/intermediate/server chain, checks rejection without the root, and checks success when the root is loaded through `SSL_CERT_FILE` and `SSL_CERT_DIR`. Release here is a non-official, non-PGO configuration and is distinct from the upstream baseline Release build. Debug uses component libraries; its executable size does not include those libraries.

For faster incremental developer builds, set `FOUNDATION_CCACHE=1` on `tools/build.sh` or the extracted build script to ask Chromium GN to use `cc_wrapper="ccache"`. The default is off, and the cache program/version is a host tool rather than a pinned SDK dependency. Clean-build acceptance measurements should use the default with a fresh output directory; cached and uncached results are both valid for routine development, but report them separately.

GN uses the pinned sysroot (`use_sysroot=true`) for target headers and libraries. A clean Debug experiment found no `/usr/include` entries in Ninja's generated header dependencies; the host still supplies the OS, Python, Ninja, pkg-config and other build execution environment, which is not fully pinned. The configuration also carries upstream settings including disabled file protocol support, BackupRefPtr and dangling pointer checks; these remain unresolved security decisions, not recommended production defaults. Device-bound sessions are disabled; their enabled build is unvalidated. Running tests establishes only the capabilities explicitly exercised in STATUS.md.

The experimental Linux process runner is described in [process.md](process.md).

The build restores the pinned Chromium HSTS list and enables its generator. Chromium ignores stale preloaded data after 70 days; the selected revision was already stale at the recorded 2026-12-06 test date. See [security.md](security.md).

Before building, `tools/verify-source.py` reconstructs the pinned tracked files with the maintained patches in a temporary directory and compares them to the prepared tree. It also checks the Foundation overlay, selected restored license files, HSTS input digest and sysroot checksum against the locked value. It rejects unexpected tracked source edits. This check does not comprehensively verify untracked files, downloaded toolchain bytes after extraction, host tools or the GN archive.

## CMake wrapper

`CMakeLists.txt` drives the GN/Ninja build from CMake; it does not compile Chromium itself and cannot link Foundation as a library (GN produces object files, not an installable library). To use Foundation in your own program, add a GN target in the snapshot as described in [architecture.md](architecture.md); `foundation_add_gn_target(NAME)` then builds it from CMake and exposes it as an imported executable.

```sh
cmake -S . -B build -DFOUNDATION_ROOT=/path/to/snapshot -DCMAKE_BUILD_TYPE=Release
cmake --build build          # runs GN and Ninja (incremental)
ctest --test-dir build --output-on-failure
```

`FOUNDATION_ROOT` is an extracted snapshot (the first build downloads the pinned sysroot, so it needs network access) or a prepared work tree. `CMAKE_BUILD_TYPE` must be `Debug` or `Release`. Tested 2026-12-06 with CMake 4.3.0 against a snapshot (Debug and Release) and a work tree (Release): the builds were no-ops because everything was already built, and the suite passed. `foundation_add_gn_target` was exercised only on an already-built default program from a consumer project that `include()`s this file. A first build from nothing through CMake was not tested.

## Prebuilt package for CMake consumers

`tools/make-package.py GN_OUT_DIR PACKAGE_DIR` makes a relocatable package from a built `//foundation:foundation_lib`: three full static archives (`libfoundation_lib.a`, `libc++.a`, `libc++abi.a`), the headers (about 12,000 files, 132 MB uncompressed, about 34 MB compressed with the libraries), `FoundationConfig.cmake` and `FoundationToolchain.cmake`. The release workflow publishes it as `foundation-prebuilt-<tag>-linux-x86_64.tar.zst`.

```sh
cmake -S your-app -B build \
  -DCMAKE_TOOLCHAIN_FILE=/path/to/package/cmake/FoundationToolchain.cmake \
  -DCMAKE_PREFIX_PATH=/path/to/package
# in your CMakeLists.txt: find_package(Foundation REQUIRED CONFIG)
#                         target_link_libraries(app PRIVATE foundation::foundation)
```

The toolchain file downloads the pinned Clang and Debian sysroot once into `~/.cache/foundation-toolchain` (override with `-DFOUNDATION_TOOLCHAIN_DIR`), checks both against SHA-256, and links with LLD. Your program must call `foundation::InitializeAllocator()` first in `main`. See `examples/cmake-package-consumer`. Tested 2026-12-06: built and run (HTTP 200, BackupRefPtr active) from a clean directory, then again after moving the package. Linux x86-64 only; Release configuration only; a Debug package was not tried; not tested on another distribution or a machine without a recent CMake (3.20 or newer is required, 3.18 for the archive extraction it uses).

`examples/cmake-consumer` is the other route: it builds the snapshot itself on first configure (`cmake/Foundation.cmake`), which takes much longer.

## C++ runtime: exceptions and RTTI

NaïveProxy's commit b8d81e7ebd ("libc++: Disable exceptions and RTTI") builds libc++abi without exception support on non-Apple platforms. Foundation reverts it with `patches/build/0004-restore-libcxx-exceptions-rtti.patch`, so the bundled `libc++.a`/`libc++abi.a` behave like Chromium's own. Foundation's own code is still compiled with `-fno-exceptions -fno-rtti`; a consumer that wants to throw or use `dynamic_cast` compiles its own code with `-fexceptions -frtti`. `//foundation:exceptions_test` (run by `tools/test.sh`) checks throw/catch through several frames, rethrow, `dynamic_cast`, `typeid` and `std::bad_cast`; it passed on 2026-12-06 in a Release build. Not measured: binary size and speed change from the extra runtime objects, whether Debug builds and the sanitizer builds still pass, and whether prebuilt C++ libraries from other toolchains link (the `__Cr` namespace still prevents that).

