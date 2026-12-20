# Chromium Foundation

Use Chromium’s C++ libraries in your own Linux x86-64 program without building or running Chrome. For example, a command-line tool can use Chromium’s HTTP stack to fetch a URL and read the response as it arrives. The build excludes the browser, Blink, V8, and the browser UI.

- `base` provides task scheduling, thread pools, file I/O, subprocesses, and JSON.
- `net` provides HTTP, HTTPS, TLS, and incremental response reads.
- `url` provides URL parsing and canonicalization through `GURL`, including internationalized domain names.
- `crypto` provides cryptographic primitives backed by BoringSSL.

ICU is linked in with its data, so there is no data file to ship or load. `net` uses it for legacy charsets such as GBK. `net::GetSuggestedFilename` and `net::GenerateFileName` need a `base::AtExitManager`, and on Linux a UTF-8 process locale (`setlocale(LC_ALL, "")`) to return non-ASCII names.

Your code calls Chromium’s C++ APIs directly. The build keeps the dependencies those libraries need and bundles them behind one CMake link target, `foundation::foundation`.

## Use Foundation in your CMake project

Download `foundation-prebuilt-<tag>-linux-x86_64.tar.zst` from [GitHub Releases](https://github.com/bugparty/chromium-foundation/releases) and unpack it. In the commands below, `/path/to/foundation-prebuilt` is the extracted directory containing `cmake/`, `include/`, and `lib/`.

For an existing executable, add `find_package(Foundation REQUIRED CONFIG)` and link its target to `foundation::foundation`. The imported target supplies the headers, compiler flags, and static libraries. Here's a complete two-file example you can put in a new directory.

**`CMakeLists.txt`**

```cmake
cmake_minimum_required(VERSION 3.20)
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

From that directory, configure a fresh build directory with the package's toolchain file. It selects the pinned Clang and Linux sysroot, downloading them on first use. `CMAKE_PREFIX_PATH` tells `find_package` where to look for Foundation.

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE=/path/to/foundation-prebuilt/cmake/FoundationToolchain.cmake \
  -DCMAKE_PREFIX_PATH=/path/to/foundation-prebuilt
cmake --build build
./build/url_demo
```

It prints `https://example.com/`. Call `foundation::InitializeAllocator()` first in your own `main()` as shown above.

## Try the HTTP example

If you have a Foundation prebuilt package unpacked at `/path/to/package`, build the included URL-fetching example from this repository:

```sh
cmake -S examples/cmake-package-consumer -B build-consumer \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE=/path/to/package/cmake/FoundationToolchain.cmake \
  -DCMAKE_PREFIX_PATH=/path/to/package
cmake --build build-consumer
./build-consumer/consumer https://example.com/
```

The example prints the HTTP status and response size. The package includes a static library and headers, and the toolchain file fetches the pinned Clang and Linux sysroot on first use. See the [example source](examples/cmake-consumer/main.cc) for runtime initialization and the [build guide](docs/build.md#prebuilt-package-for-cmake-consumers) for how to make a package or link your own CMake target. You can also [add a GN target](docs/architecture.md) and build alongside the Chromium libraries.

## Documentation

Consumer guides are in [docs/README.md](docs/README.md): getting started, runtime setup, URLs, HTTP, Base, crypto, and the Foundation overlay. They follow Chromium’s Markdown documentation style.

To compile an HTML API reference from the packaged headers, install Doxygen and run:

```sh
python3 tools/gen-docs.py --package /path/to/foundation-prebuilt
```

Open `docs/html/index.html`. The generator converts Chromium’s `//` header comments so Doxygen can publish them, and includes the Markdown guides as the narrative pages.

The same documents are published at [GitHub Pages](https://bugparty.github.io/chromium-foundation/). Build that site locally with `python3 tools/gen-site.py --api docs/html`.

## Project status

This is an engineering preview for Linux x86-64. The project records clean Debug and Release source builds and a successful local build and run of the prebuilt-package example. Host dependencies are partly pinned, security and licensing reviews are ongoing, and HTTP/3 remains unvalidated. See [STATUS.md](STATUS.md) for verification details.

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
