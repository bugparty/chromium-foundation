cmake_minimum_required(VERSION 3.20)
# Builds an application against a published Foundation release. This CMakeLists.txt is
# the only file you need besides your sources: it downloads the prebuilt package from the
# GitHub release, selects its toolchain file (pinned Clang + Debian sysroot, downloaded on
# the first configure) and links foundation::foundation.
#
#   cmake -S . -B build && cmake --build build
#
# You build on x86-64. To cross-compile for arm64 instead, add
# -DFOUNDATION_ARCH=aarch64 (needs release v0.3.0 or newer).
#
# Override FOUNDATION_VERSION or FOUNDATION_PACKAGE_URL (any URL file(DOWNLOAD) accepts,
# for example file:///...) to use another release. Pass -DFOUNDATION_PACKAGE_SHA256=<hash>
# (from the release's SHA256SUMS) to have the download checked.
set(FOUNDATION_VERSION "v0.3.0" CACHE STRING "Foundation release tag")
set(FOUNDATION_ARCH "x86_64" CACHE STRING "Target CPU: x86_64 or aarch64")
set_property(CACHE FOUNDATION_ARCH PROPERTY STRINGS x86_64 aarch64)
set(FOUNDATION_PACKAGE_URL
    "https://github.com/bugparty/chromium-foundation/releases/download/${FOUNDATION_VERSION}/foundation-prebuilt-${FOUNDATION_VERSION}-linux-${FOUNDATION_ARCH}.tar.zst"
    CACHE STRING "Where to download the prebuilt package from")
set(FOUNDATION_PACKAGE_SHA256 "" CACHE STRING "Optional SHA-256 of the package archive")

# Must happen before project(): the toolchain file picks the compiler.
set(_pkg_root "${CMAKE_BINARY_DIR}/foundation-package-${FOUNDATION_ARCH}")
if(NOT EXISTS "${_pkg_root}/foundation-prebuilt/cmake/FoundationToolchain.cmake")
  set(_archive "${CMAKE_BINARY_DIR}/foundation-prebuilt.tar.zst")
  if(FOUNDATION_PACKAGE_SHA256)
    set(_hash EXPECTED_HASH SHA256=${FOUNDATION_PACKAGE_SHA256})
  else()
    set(_hash "")
  endif()
  message(STATUS "Downloading ${FOUNDATION_PACKAGE_URL}")
  file(DOWNLOAD "${FOUNDATION_PACKAGE_URL}" "${_archive}" ${_hash} STATUS _status SHOW_PROGRESS)
  list(GET _status 0 _code)
  if(NOT _code EQUAL 0)
    file(REMOVE "${_archive}")
    message(FATAL_ERROR "Could not download the Foundation package: ${_status}")
  endif()
  file(ARCHIVE_EXTRACT INPUT "${_archive}" DESTINATION "${_pkg_root}")
  file(REMOVE "${_archive}")
endif()
set(FOUNDATION_PACKAGE_DIR "${_pkg_root}/foundation-prebuilt")
set(CMAKE_TOOLCHAIN_FILE "${FOUNDATION_PACKAGE_DIR}/cmake/FoundationToolchain.cmake")
list(APPEND CMAKE_PREFIX_PATH "${FOUNDATION_PACKAGE_DIR}")

project(foundation_release_consumer CXX)
find_package(Foundation REQUIRED CONFIG)
add_executable(consumer ../cmake-consumer/main.cc)
target_link_libraries(consumer PRIVATE foundation::foundation)
add_executable(icu_check ../cmake-consumer/icu_check.cc)
target_link_libraries(icu_check PRIVATE foundation::foundation)
