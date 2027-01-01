# Chromium Foundation

Use Chromium’s C++ libraries in your own program without building or shiping the whole Chromium. For example, a command-line tool can use Chromium’s HTTP stack to fetch a URL and read the response as it arrives.

## what is included

- `base` provides task scheduling, thread pools, file I/O, subprocesses, and JSON.
- `net` provides HTTP, HTTPS, TLS, and incremental response reads.
- `url` provides URL parsing and canonicalization through `GURL`, including internationalized domain names.
- `crypto` provides cryptographic primitives backed by BoringSSL.

## what is not included
The build excludes the browser, Blink, V8, and the browser UI.


# how to use it
Your code calls Chromium’s C++ APIs directly. The build keeps the dependencies those libraries need and bundles them behind one CMake link target, `foundation::foundation`.

Documentation: [https://bugparty.github.io/chromium-foundation/](https://bugparty.github.io/chromium-foundation/)
## Use Foundation in your CMake project

CMake downloads the current release package from its URL. Fetch it before `project()`, because the package toolchain selects the pinned Clang and Linux sysroot. The first configure also downloads that toolchain into `~/.cache/foundation-toolchain`. After that, `find_package(Foundation REQUIRED CONFIG)` supplies the headers, compiler flags, and static libraries for `foundation::foundation`. Here's a complete two-file example you can put in a new directory. It targets Linux x86-64; for arm64 see [below](#build-for-arm64).

**`CMakeLists.txt`**

```cmake
cmake_minimum_required(VERSION 3.20)

if(POLICY CMP0135)
  cmake_policy(SET CMP0135 NEW)
endif()

include(FetchContent)
FetchContent_Declare(
  foundation
  URL https://github.com/bugparty/chromium-foundation/releases/download/v0.2.1/foundation-prebuilt-v0.2.1-linux-x86_64.tar.zst
  URL_HASH SHA256=af8b2f19c7bcb917572566e0826719b2bf8f488b561636222766f9f5d4bb832b
)
FetchContent_MakeAvailable(foundation)

set(CMAKE_TOOLCHAIN_FILE "${foundation_SOURCE_DIR}/cmake/FoundationToolchain.cmake")
list(APPEND CMAKE_PREFIX_PATH "${foundation_SOURCE_DIR}")

project(url_demo LANGUAGES CXX)

find_package(Foundation REQUIRED CONFIG)
add_executable(url_demo main.cc)
target_link_libraries(url_demo PRIVATE foundation::foundation)
```

**`main.cc`**

```cpp
#include <cstdio>

#include "foundation/allocator/foundation_allocator.h"
#include "url/gurl.h"

int main() {
  foundation::InitializeAllocator();
  const GURL url("https://EXAMPLE.com:443");
  if (!url.is_valid())
    return 1;
  std::puts(url.spec().c_str());
}
```

From that directory:

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
./build/url_demo
```

It prints `https://example.com/`. Call `foundation::InitializeAllocator()` first in your own `main()` as shown above.

## Try the HTTP example

Clone this repository and build the included URL-fetching example. Its CMakeLists downloads the same release package:

```sh
cmake -S examples/cmake-release-consumer -B build-consumer -DCMAKE_BUILD_TYPE=Release
cmake --build build-consumer
./build-consumer/consumer https://example.com/
```

The example prints the HTTP status and response size. See the [example source](examples/cmake-consumer/main.cc) for runtime initialization and the [build guide](docs/build.md#prebuilt-package-for-cmake-consumers) for how to make a package or link your own CMake target. You can also [add a GN target](docs/architecture.md) and build alongside the Chromium libraries.

## Documentation

The published docs are at [https://bugparty.github.io/chromium-foundation/](https://bugparty.github.io/chromium-foundation/). That site has the guides, project notes, and the generated API reference.

The same pages live in this repository under [docs/README.md](docs/README.md). To rebuild the HTML API reference from packaged headers, install Doxygen and run:

```sh
python3 tools/gen-docs.py --package /path/to/foundation-prebuilt
```

Open `docs/html/index.html`. To rebuild the Pages site locally:

```sh
python3 tools/gen-site.py --api docs/html
```

## Build for arm64

From v0.3.0 each release also has a `foundation-prebuilt-<tag>-linux-aarch64.tar.zst` package. Use its URL (and its hash from the release's `SHA256SUMS`) in place of the x86-64 one. You still build on x86-64: Chromium publishes no arm64 Linux Clang, so the package's toolchain cross-compiles, and configuring it on an arm64 machine stops with an error. Copy the program to the arm64 machine to run it.

## Project status

This is an engineering preview for Linux x86-64 and arm64 (cross-compiled on x86-64). The project records clean Debug and Release source builds and a successful local build and run of the prebuilt-package example. Host dependencies are partly pinned, security and licensing reviews are ongoing, and HTTP/3 remains unvalidated. See [STATUS.md](STATUS.md) for verification details.

## Version policy

This is a frozen, reduced snapshot, not a maintained fork that tracks current Chrome. It pins NaïveProxy `v154.0.8037.49-5` (Chromium `154.0.8037.49`), which already lags upstream Chromium, so security fixes in `net`, `crypto` and BoringSSL arrive only when someone runs an update. `tools/update.py` stages and validates a candidate release, but its failure atomicity and a run against a different release are still untested. Every sync means re-auditing the downstream patches, re-running the tests and regenerating the notices. Do not assume it is current.

## Build the prepared Foundation worktree

With the pinned NaïveProxy checkout at `references/naiveproxy`:

```sh
./tools/bootstrap.sh
./tools/build.sh debug
./tools/test.sh debug
./tools/build.sh release
./tools/test.sh release
```

The scripts use versions in `UPSTREAM.lock`, keep working sources under `work/foundation`, verify downloaded Clang bytes against the digest in pinned upstream DEPS, and refuse to overwrite an existing worktree. GN's local SHA-256 pin is not an upstream signature, and the build pins Chromium's Bullseye amd64 target sysroot while still relying on host build tools and OS packages. See [build instructions](docs/build.md).

## Experimental source snapshot

After preparing a source tree with the complete current patch set and both GN argument files, set `FOUNDATION_WORKTREE` explicitly when running `tools/extract.py`. Older prepared trees can be missing newer patches and are rejected. The extraction snapshot retains the broad dependency and toolchain closure, omits generated build outputs, and removes only the NaïveProxy application target and directory. See [the extraction guide](docs/extraction.md) for commands and the latest clean Debug/Release validation.

The source snapshot retains Chromium’s GN build. The CMake integration links the static library produced by that build. See [security](docs/security.md) and [upstream patches](docs/upstream-patches.md) for details on the pinned source and downstream changes.
