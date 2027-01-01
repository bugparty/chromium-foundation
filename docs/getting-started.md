Getting started {#getting_started}
===============

Use a Foundation prebuilt package, or add a GN target inside a prepared
Chromium Foundation tree. Both routes compile with the pinned Clang and
Debian sysroot. Other compilers and standard libraries are not ABI
compatible.

CMake package
-------------

The example below targets x86-64. From v0.3.0 there is also a
`...-linux-aarch64.tar.zst` package for arm64: use its URL and hash
instead. Build it on x86-64, where it cross-compiles; the pinned Clang does
not run on arm64.

CMake downloads the current release package from its URL. Fetch it
before `project()`, because the package toolchain selects the pinned
Clang and Linux sysroot. The first configure also downloads that
toolchain into `~/.cache/foundation-toolchain`.

```cmake
cmake_minimum_required(VERSION 3.20)

if(POLICY CMP0135)
  cmake_policy(SET CMP0135 NEW)
endif()

include(FetchContent)
FetchContent_Declare(
  foundation
  URL https://github.com/bugparty/chromium-foundation/releases/download/v0.3.0/foundation-prebuilt-v0.3.0-linux-x86_64.tar.zst
  URL_HASH SHA256=e1c79bceb8f2e490a1fc7c6f11cc466b878aa58f97851a69f46319f301cee5e5
)
FetchContent_MakeAvailable(foundation)

set(CMAKE_TOOLCHAIN_FILE "${foundation_SOURCE_DIR}/cmake/FoundationToolchain.cmake")
list(APPEND CMAKE_PREFIX_PATH "${foundation_SOURCE_DIR}")

project(url_demo LANGUAGES CXX)

find_package(Foundation REQUIRED CONFIG)
add_executable(url_demo main.cc)
target_link_libraries(url_demo PRIVATE foundation::foundation)
```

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

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
./build/url_demo
```

Call `foundation::InitializeAllocator()` first in `main()`. A program that
uses `base` singletons, tasks or `net` also needs the objects described in
@ref runtime.

`foundation::foundation` does not pass `-fno-exceptions`, so your code may
throw. It passes `-fno-rtti` by default. A class that derives from a
Foundation polymorphic type, such as `net::URLRequest::Delegate`, must be
compiled without RTTI. A target that does not derive from those types can
set `FOUNDATION_RTTI` to `ON`.

`CMAKE_BUILD_TYPE=Debug` selects the Debug libraries. Any other value
selects Release. Use a single-configuration generator (Ninja or
Makefiles). Do not mix a Debug consumer with Release libraries.

GN target
---------

Prepare the Chromium source root, put your target under that root, and
depend on `//base`, `//net`, `//url`, `//crypto` and
`//foundation:allocator`. Add the target to `root_extra_deps`. See
`docs/architecture.md` in the repository.

Headers
-------

Include paths are the ones GN uses for Foundation’s smoke program, so
`#include "url/gurl.h"` and `#include "unicode/utypes.h"` resolve against
the packaged tree. Generated headers such as `build/build_config.h` live
in `include-<Config>/`.

API reference
-------------

Generate the HTML reference with `tools/gen-docs.py`. It reads public
headers from a prebuilt package or a built work tree and runs Doxygen.
Chromium header comments are ordinary `//` comments; the generator
converts them so Doxygen can publish them.
