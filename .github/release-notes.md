Chromium's `base`, `net`, `url` and `crypto` libraries (Chromium @CHROMIUM@) as prebuilt static libraries for CMake projects. No Chrome build needed.

## Which file do I need?

| File | Use it for |
| --- | --- |
| `foundation-prebuilt-@TAG@-linux-x86_64.tar.zst` | programs that run on x86-64 Linux |
| `foundation-prebuilt-@TAG@-linux-aarch64.tar.zst` | programs that run on arm64 Linux (Raspberry Pi 3 or newer with a 64-bit OS, AWS Graviton, Ampere). **You compile on x86-64** and copy the program over |
| `foundation-snapshot-@TAG@-source.tar.zst` | building the libraries yourself |

## Quick start

You do not need to download anything by hand: CMake does it.

`CMakeLists.txt`

```cmake
cmake_minimum_required(VERSION 3.20)
if(POLICY CMP0135)
  cmake_policy(SET CMP0135 NEW)
endif()

set(FOUNDATION_ARCH "x86_64" CACHE STRING "Target CPU: x86_64 or aarch64")
set(hash_x86_64 @SHA_X86_64@)
set(hash_aarch64 @SHA_AARCH64@)

include(FetchContent)
FetchContent_Declare(foundation
  URL https://github.com/bugparty/chromium-foundation/releases/download/@TAG@/foundation-prebuilt-@TAG@-linux-${FOUNDATION_ARCH}.tar.zst
  URL_HASH SHA256=${hash_${FOUNDATION_ARCH}})
FetchContent_MakeAvailable(foundation)

# Before project(): the toolchain file selects the pinned Clang and sysroot.
set(CMAKE_TOOLCHAIN_FILE "${foundation_SOURCE_DIR}/cmake/FoundationToolchain.cmake")
list(APPEND CMAKE_PREFIX_PATH "${foundation_SOURCE_DIR}")

project(url_demo CXX)
find_package(Foundation REQUIRED CONFIG)
add_executable(url_demo main.cc)
target_link_libraries(url_demo PRIVATE foundation::foundation)
```

`main.cc`

```cpp
#include <cstdio>

#include "foundation/allocator/foundation_allocator.h"
#include "url/gurl.h"

int main() {
  foundation::InitializeAllocator();  // must be first
  const GURL url("https://EXAMPLE.com:443/a/../b");
  if (!url.is_valid())
    return 1;
  std::puts(url.spec().c_str());  // https://example.com/b
}
```

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release     # arm64: add -DFOUNDATION_ARCH=aarch64
cmake --build build
./build/url_demo
```

For an HTTP request, start from [examples/cmake-consumer/main.cc](https://github.com/bugparty/chromium-foundation/blob/@TAG@/examples/cmake-consumer/main.cc). Documentation: https://bugparty.github.io/chromium-foundation/

## What is in it

- HTTP/1.1 and HTTP/2 client with TLS (BoringSSL) and streaming reads, through `net::URLRequest`
- `GURL`, including internationalized domain names (ICU and its data are linked in)
- Tasks, thread pools, files, JSON and subprocesses from `base`; hashing and other primitives from `crypto`
- Release and Debug libraries (`-DCMAKE_BUILD_TYPE=Debug`)

## Requirements

- **To build:** Linux x86-64, CMake 3.20 or newer, Ninja or Make. The first configure downloads the pinned Clang and Debian sysroot into `~/.cache/foundation-toolchain`. The package is about 95 MB to download and 800 MB unpacked.
- **To run:** glibc 2.17 or newer and `libgcc_s`. A stripped HTTP client is about 22 MB.
- **C++ ABI:** your code is built with that Clang and Chromium's libc++, so C++ libraries built against libstdc++ cannot be linked in. C libraries are fine.

## Before you write code

- Call `foundation::InitializeAllocator()` first in `main()`.
- `base` tasks and `net` need process-wide objects set up first: see [runtime setup](https://github.com/bugparty/chromium-foundation/blob/@TAG@/docs/runtime.md).
- Your code may use exceptions. RTTI is off by default, which you need for classes that derive from Foundation types such as `net::URLRequest::Delegate`.
- TLS reads the system's CA certificates; `SSL_CERT_FILE` and `SSL_CERT_DIR` override them.

## Limitations

- A frozen snapshot: Chromium security fixes arrive only with a new release here.
- Certificate revocation is not checked online. The HSTS preload list is older than Chromium accepts, so it has no effect.
- HTTP/3 is compiled in but untested.
- arm64 is tested on a GitHub arm64 runner, not on a physical Raspberry Pi. Kernels with 16 KiB or 64 KiB pages (the Raspberry Pi 5 default) are untested.

## License

`THIRD_PARTY_NOTICES` lists the components and their licenses. The project owner reviewed it; a lawyer has not ([details](https://github.com/bugparty/chromium-foundation/blob/@TAG@/docs/license-review.md)).
