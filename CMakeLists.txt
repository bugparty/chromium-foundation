cmake_minimum_required(VERSION 3.20)
project(chromium_foundation NONE)

# This file does not compile Chromium. Chromium's base/net/url/crypto build only with
# GN and Ninja and the pinned Clang. This wrapper drives that build from CMake and
# exposes the resulting programs and the test suite. It cannot link Foundation as a
# library: GN produces object files from source_sets, not an installable library.
# To use Foundation in your own program, add a GN target in the snapshot (see
# docs/architecture.md) and build it with foundation_add_gn_target() below.
#
# Usage:
#   cmake -S . -B build -DFOUNDATION_ROOT=/path/to/snapshot -DCMAKE_BUILD_TYPE=Release
#   cmake --build build
#   ctest --test-dir build --output-on-failure
#
# FOUNDATION_ROOT is either an extracted snapshot (contains tools/extracted-build.sh;
# the first build downloads the pinned sysroot) or a prepared work tree made by
# tools/bootstrap.sh (contains src/ and is built with this repository's tools/build.sh).

set(FOUNDATION_ROOT "" CACHE PATH "Extracted snapshot or prepared Foundation work tree")
if(NOT FOUNDATION_ROOT)
  message(FATAL_ERROR "Set -DFOUNDATION_ROOT=/path/to/snapshot (see the comments in CMakeLists.txt)")
endif()
get_filename_component(FOUNDATION_ROOT "${FOUNDATION_ROOT}" ABSOLUTE)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
if(CMAKE_BUILD_TYPE STREQUAL "Debug")
  set(_mode debug-static)   # the static (non-component) debug build
  set(_gn_out DebugStatic)
elseif(CMAKE_BUILD_TYPE STREQUAL "Release")
  set(_mode release)
  set(_gn_out Release)
else()
  message(FATAL_ERROR "CMAKE_BUILD_TYPE must be Debug or Release (Foundation has only those two GN configurations)")
endif()

if(EXISTS "${FOUNDATION_ROOT}/tools/extracted-build.sh")
  set(_build_script "${FOUNDATION_ROOT}/tools/extracted-build.sh")
  set(_test_script "${FOUNDATION_ROOT}/tools/test.sh")
elseif(EXISTS "${FOUNDATION_ROOT}/src/out")
  set(_build_script "${CMAKE_CURRENT_LIST_DIR}/tools/build.sh")
  set(_test_script "${CMAKE_CURRENT_LIST_DIR}/tools/test.sh")
else()
  message(FATAL_ERROR "${FOUNDATION_ROOT} is neither an extracted snapshot nor a prepared work tree")
endif()
set(FOUNDATION_OUT "${FOUNDATION_ROOT}/src/out/${_gn_out}")

# Builds all Foundation programs with GN and Ninja (incremental).
add_custom_target(foundation_gn ALL
  COMMAND ${CMAKE_COMMAND} -E env "FOUNDATION_WORKTREE=${FOUNDATION_ROOT}" "${_build_script}" ${_mode}
  WORKING_DIRECTORY "${FOUNDATION_ROOT}"
  USES_TERMINAL
  COMMENT "Building Foundation with GN and Ninja (${_mode})")

# Imported executables for the programs the default build produces.
foreach(_name foundation_smoke_test base_io_test http_stream_test runtime_test process_test
              watcher_test http_lifecycle_test hsts_test public_tls_test brp_probe
              structured_headers_test process_edge_test http_edge_test icu_test)
  add_executable(foundation::${_name} IMPORTED GLOBAL)
  set_target_properties(foundation::${_name} PROPERTIES IMPORTED_LOCATION "${FOUNDATION_OUT}/${_name}")
endforeach()

# Build an extra GN target you added to the snapshot, e.g. //my_app:my_app.
# The target must already be in the snapshot's GN files and in root_extra_deps.
function(foundation_add_gn_target ninja_name)
  add_custom_target(${ninja_name}_gn
    COMMAND ninja -C "${FOUNDATION_OUT}" ${ninja_name}
    DEPENDS foundation_gn
    USES_TERMINAL)
  # The default programs are already imported above; only add a new name once.
  if(NOT TARGET foundation::${ninja_name})
    add_executable(foundation::${ninja_name} IMPORTED GLOBAL)
    set_target_properties(foundation::${ninja_name} PROPERTIES IMPORTED_LOCATION "${FOUNDATION_OUT}/${ninja_name}")
  endif()
endfunction()

# FoundationConfig.cmake: the imported target foundation::foundation (flags and the
# static library) for external CMake projects. See examples/cmake-consumer.
add_custom_target(foundation_package ALL
  COMMAND python3 "${CMAKE_CURRENT_LIST_DIR}/tools/gen-cmake-package.py" "${FOUNDATION_OUT}"
          "${CMAKE_CURRENT_BINARY_DIR}/FoundationConfig.cmake"
  DEPENDS foundation_gn
  COMMENT "Writing FoundationConfig.cmake")

enable_testing()
add_test(NAME foundation_suite
  COMMAND ${CMAKE_COMMAND} -E env "FOUNDATION_WORKTREE=${FOUNDATION_ROOT}" "${_test_script}" ${_mode})
set_tests_properties(foundation_suite PROPERTIES TIMEOUT 900)
