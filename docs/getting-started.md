Getting started {#getting_started}
===============

Use a Foundation prebuilt package, or add a GN target inside a prepared
Chromium Foundation tree. Both routes compile with the pinned Clang and
Debian sysroot. Other compilers and standard libraries are not ABI
compatible.

CMake package
-------------

Unpack `foundation-prebuilt-<tag>-linux-x86_64.tar.zst`. The directory
contains `cmake/`, `include/`, `include-<Config>/` and `lib/`.

```cmake
cmake_minimum_required(VERSION 3.20)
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
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE=/path/to/foundation-prebuilt/cmake/FoundationToolchain.cmake \
  -DCMAKE_PREFIX_PATH=/path/to/foundation-prebuilt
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
