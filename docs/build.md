# Experimental Linux build

The current scripts require Linux x86-64, a pinned commit present in a local NaïveProxy Git repository, Git, curl, SHA-256 utilities, tar with xz, unzip, Python 3, OpenSSL CLI, GNU timeout, Ninja and pkg-config. Set `FOUNDATION_UPSTREAM_REPO` to a different local repository or `FOUNDATION_WORKTREE` to a new destination if needed.

`tools/bootstrap.sh` clones the pinned commit to a staging directory, applies five build patches and two network patches, fetches the pinned ICU, copies the Foundation overlay and restored license metadata, verifies the Clang archive using the SHA-256 in pinned upstream DEPS, downloads GN at its pinned CIPD Git revision, then installs the amd64 Debian Bullseye sysroot using the Chromium installer and the checksum in pinned `sysroots.json`. It checks the sysroot digest against `UPSTREAM.lock`, verifies the pinned Clang/GN license texts, and regenerates `THIRD_PARTY_NOTICES` from the retained source tree. The notices file is an explicit review draft with unresolved toolchain/sysroot obligations, not distribution clearance. Bootstrap retains staging archives and failed stages for inspection and will not overwrite an existing destination. The GN digest is locally derived and locked, not independently authenticated. It does not download or verify the Chromium source archive: the selected NaïveProxy Git snapshot already contains its reduced source tree.

The prepared tree is a snapshot of the overlay and patches at bootstrap time. The build refuses a changed overlay; prepare a new destination to pick up changes. Patch modifications likewise require preparing a new destination. These scripts are not an update mechanism and do not replace a working tree.

`tools/build.sh debug|release` generates GN, checks the eight Foundation targets' header dependencies, and builds them. `tools/test.sh [debug|release]` runs the executables and bounded local HTTP streaming and TLS fixtures. The TLS fixture creates a temporary root/intermediate/server chain, checks rejection without the root, and checks success when the root is loaded through `SSL_CERT_FILE` and `SSL_CERT_DIR`. Release here is a non-official, non-PGO configuration and is distinct from the upstream baseline Release build. Debug uses component libraries; its executable size does not include those libraries.

`FOUNDATION_GEN_ONLY=1` makes `tools/build.sh` stop after `gn gen`. The release workflow uses it to write the GN arguments that `tools/extract.py` copies, and compiles only the extracted snapshot: static Debug and Release. It does not build or test the component Debug configuration.

For faster incremental developer builds, set `FOUNDATION_CCACHE=1` on `tools/build.sh` or the extracted build script to ask Chromium GN to use `cc_wrapper="ccache"`. The default is off, and the cache program/version is a host tool rather than a pinned SDK dependency. Clean-build acceptance measurements should use the default with a fresh output directory; cached and uncached results are both valid for routine development, but report them separately.

GN uses the pinned sysroot (`use_sysroot=true`) for target headers and libraries. A clean Debug experiment found no `/usr/include` entries in Ninja's generated header dependencies; the host still supplies the OS, Python, Ninja, pkg-config and other build execution environment, which is not fully pinned. The configuration also carries upstream settings including disabled file protocol support, BackupRefPtr and dangling pointer checks; these remain unresolved security decisions, not recommended production defaults. Device-bound sessions are disabled; their enabled build is unvalidated. Running tests establishes only the capabilities explicitly exercised in STATUS.md.

### arm64

`build.sh`, `extracted-build.sh` and `test.sh` take an optional second argument, `x64` (default) or `arm64`. An arm64 build is a cross build on x86-64 (`target_cpu="arm64"`) into `out/<Config>-arm64`, with the same pinned Clang plus the pinned Bullseye arm64 sysroot (`linux_sysroot_arm64_sha256`), which `tools/fetch-sysroot.sh` downloads on first use. Chromium publishes no arm64 Linux Clang, so building on an arm64 machine is not supported.

```sh
./tools/build.sh release arm64
./tools/test.sh release arm64   # on an arm64 machine, or under an emulator
```

To run the tests on x86-64, register QEMU to run arm64 programs and point `QEMU_LD_PREFIX` at a real arm64 root filesystem (for example one exported from a `debian:bullseye-slim` arm64 image). The Chromium sysroot does not work for this: its `ld.so` is only usable for linking, and every program segfaults with it. The release workflow runs the arm64 tests on a real arm64 runner. Not tested: kernels with 16 KiB or 64 KiB pages (PartitionAlloc reads the page size at run time on Linux arm64).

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

## Continuous integration

`.github/workflows/ci.yml` runs on pull requests and on `main` (not for documentation-only changes): a Release build for x86-64 with the tests, and a Release cross build for arm64, each packaged and used from CMake. It does not build static Debug or run anything on arm64; the release workflow does.

## Publishing a release

`tools/tag-release.sh vX.Y.Z "summary"` tags `origin/main` and pushes the tag, which makes the release workflow publish a public release. It refuses a version that exists or is older than the latest tag, and asks before pushing. The release notes come from `.github/release-notes.md` (the workflow fills in the tag, the Chromium version and the package hashes), followed by GitHub's list of merged pull requests.

## Prebuilt package for CMake consumers

The release has one package per target CPU, `linux-x86_64` and `linux-aarch64`. `make-package.py` reads the CPU from each output directory's `args.gn`. The aarch64 toolchain file sets `CMAKE_SYSTEM_NAME` and cross-compiles on x86-64.

`tools/make-package.py PACKAGE_DIR Release=GN_OUT [Debug=GN_OUT]` makes a relocatable package from built `//foundation:foundation_lib` outputs. Both configurations are non-component (static) builds: Release is `out/Release`, Debug is `out/DebugStatic` (`tools/build.sh debug-static`: `is_debug=true is_component_build=false`; the ordinary `out/Debug` is a component build of shared libraries and cannot be packaged this way). The package holds `lib/<Config>/` with `libfoundation_lib.a`, `libc++.a`, `libc++abi.a` (full archives), the headers (`include/` shared, `include-<Config>/` generated headers per configuration, about 12,400 files), `FoundationConfig.cmake` and `FoundationToolchain.cmake`. The release workflow publishes it as `foundation-prebuilt-<tag>-linux-x86_64.tar.zst`. Measured on a local build (2026-12-06): 713 MiB unpacked, 76 MiB compressed; the Debug libraries are 533 MiB of that because they carry full debug information. The include paths and definitions, ICU’s among them, are the ones GN gives `//foundation:foundation_smoke_test`, so a consumer can include `unicode/…` headers and gets the bundled ICU rather than the sysroot’s; `examples/cmake-consumer/icu_check.cc` checks that, and the release workflow runs it against the package.

```sh
cmake -S your-app -B build -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_TOOLCHAIN_FILE=/path/to/package/cmake/FoundationToolchain.cmake \
  -DCMAKE_PREFIX_PATH=/path/to/package
# in your CMakeLists.txt: find_package(Foundation REQUIRED CONFIG)
#                         target_link_libraries(app PRIVATE foundation::foundation)
```

`CMAKE_BUILD_TYPE=Debug` selects the Debug libraries and anything else (including unset, `RelWithDebInfo`, `MinSizeRel`) selects Release; this happens in `find_package`, so only single-configuration generators (Ninja, Makefiles) work, not Visual Studio or Ninja Multi-Config. The toolchain file downloads the pinned Clang and Debian sysroot once into `~/.cache/foundation-toolchain` (override with `-DFOUNDATION_TOOLCHAIN_DIR`), checks both against SHA-256, and links with LLD. Your program must call `foundation::InitializeAllocator()` first in `main`. Examples: `examples/cmake-package-consumer` (a package on disk) and `examples/cmake-release-consumer` (downloads a release).

**Exceptions and RTTI in your code.** `foundation::foundation` does not pass `-fno-exceptions`, so your code may throw. It passes `-fno-rtti` by default, because Foundation's own classes are built without RTTI: a class of yours that derives from one (for example `net::URLRequest::Delegate`) compiled with RTTI fails to link with `undefined symbol: typeinfo for ...`. A target that does not derive from Foundation classes can turn RTTI on with `set_target_properties(app PROPERTIES FOUNDATION_RTTI ON)`. Tested 2026-12-06 with a consumer that throws and uses `dynamic_cast`: with the property it builds and runs; without it `dynamic_cast` is rejected at compile time ("requires -frtti"); and the HTTP example (which derives from `URLRequest::Delegate`) builds and runs in both Release and Debug.

Tested 2026-12-06 on the build machine (Fedora, local build, not the published release): the HTTP example built and ran (status 200, BackupRefPtr active) in Release and in Debug from the two-configuration package, and the Release package built and ran after being moved to another directory. Not tested: the two-configuration package as published by CI, other distributions, CMake older than 3.20 (3.18 is needed for the archive extraction), AddressSanitizer or other sanitizer builds of a consumer, and a Debug consumer mixed with the Release libraries (do not do this: the configurations differ in DCHECKs and libc++ hardening).

`examples/cmake-consumer` is the other route: it builds the snapshot itself on first configure through `cmake/Foundation.cmake`, which takes much longer. `foundation_prepare` follows `CMAKE_BUILD_TYPE` (Debug builds `out/DebugStatic`) unless `CONFIG` is given; verified on 2026-12-06 with a Debug and a Release configure from an extracted snapshot. The repository's root `CMakeLists.txt` wrapper uses the same mapping, which was not run after this change.

## ICU

NaïveProxy removes ICU and compiles `net` and `url` against stubs that always fail: internationalized host names were invalid URLs, and a `WWW-Authenticate` challenge with a `realm` was rejected. Foundation builds with `use_platform_icu_alternatives=false` and `icu_use_data_file=false`, so Chromium's ICU implementations are used and the ICU data is linked into the binary.

`tools/bootstrap.sh` runs `tools/icu.py fetch`, which takes ICU from `chromium/deps/icu.git` at `icu_git_commit` in `UPSTREAM.lock` (checked against the tree's `DEPS`) and installs only the build files, `source/common`, `source/i18n`, `source/stubdata` and `common/icudtl.dat`. `tools/verify-source.py` checks that subset against `icu_tree_sha256`.

`patches/build/0005-add-base-i18n-for-net-and-url.patch` defines a `//base:i18n` with only what `net` and `url` need. Upstream's other `base/i18n` code (locale-aware formatting, break iteration, RTL, time zones) needs Rust and ICU4X and is not built.

The full data file is linked. In a Release build on 2026-12-13, `foundation_smoke_test` went from 15.6 MB without ICU to 27.2 MB (unstripped). Filtering the data to what is used would shrink this; it has not been done.

`//foundation:icu_test` (run by `tools/test.sh`) checks IDN hosts, Content-Disposition file names in UTF-8 and GBK, and Basic and Digest challenges with a realm.

## C++ runtime: exceptions and RTTI

NaïveProxy's commit b8d81e7ebd ("libc++: Disable exceptions and RTTI") builds libc++abi without exception support on non-Apple platforms. Foundation reverts it with `patches/build/0004-restore-libcxx-exceptions-rtti.patch`, so the bundled `libc++.a`/`libc++abi.a` behave like Chromium's own. Foundation's own code is still compiled with `-fno-exceptions -fno-rtti`; a consumer that wants to throw or use `dynamic_cast` compiles its own code with `-fexceptions -frtti`. `//foundation:exceptions_test` (run by `tools/test.sh`) checks throw/catch through several frames, rethrow, `dynamic_cast`, `typeid` and `std::bad_cast`; it passed on 2026-12-06 in a Release build. Not measured: binary size and speed change from the extra runtime objects, whether Debug builds and the sanitizer builds still pass, and whether prebuilt C++ libraries from other toolchains link (the `__Cr` namespace still prevents that).

