# Use Chromium Foundation from a standalone CMake application.
#
#   cmake_minimum_required(VERSION 3.20)
#   include(/path/to/miniswecpp/cmake/Foundation.cmake)
#   foundation_prepare(ROOT /path/to/snapshot)      # BEFORE project()
#   project(myapp CXX)
#   foundation_import()
#   add_executable(myapp main.cc)
#   target_link_libraries(myapp PRIVATE foundation::foundation)
#
# foundation_prepare builds the snapshot if it has not been built (the first time this
# takes many minutes and downloads the pinned sysroot, so it needs network access),
# selects the pinned Clang as the compiler, and generates the package file.
# foundation_import makes the imported target foundation::foundation available.
#
# Limits: Foundation is a source snapshot built with GN, not a system library. Your
# program needs the pinned Clang, Chromium's libc++ and the flags in the package; it
# must call foundation::InitializeAllocator() first in main. Release and Debug only (Debug = static debug build).

set(_FOUNDATION_CMAKE_DIR "${CMAKE_CURRENT_LIST_DIR}")

function(foundation_prepare)
  cmake_parse_arguments(F "" "ROOT;CONFIG" "" ${ARGN})
  if(NOT F_ROOT)
    message(FATAL_ERROR "foundation_prepare: ROOT is required")
  endif()
  if(NOT F_CONFIG)
    # Follow CMAKE_BUILD_TYPE (Debug selects Debug; anything else, or unset, selects Release).
    if(CMAKE_BUILD_TYPE STREQUAL "Debug")
      set(F_CONFIG Debug)
    else()
      set(F_CONFIG Release)
    endif()
  endif()
  if(NOT F_CONFIG STREQUAL "Release" AND NOT F_CONFIG STREQUAL "Debug")
    message(FATAL_ERROR "foundation_prepare: CONFIG must be Release or Debug")
  endif()
  # Debug is the static (non-component) debug build, GN output directory DebugStatic.
  if(F_CONFIG STREQUAL "Debug")
    set(_mode debug-static)
    set(_gn_config DebugStatic)
  else()
    set(_mode release)
    set(_gn_config Release)
  endif()
  get_filename_component(_root "${F_ROOT}" ABSOLUTE)
  if(NOT EXISTS "${_root}/tools/extracted-build.sh")
    message(FATAL_ERROR "${_root} is not an extracted Foundation snapshot (tools/extracted-build.sh is missing)")
  endif()
  set(_out "${_root}/src/out/${_gn_config}")
  if(NOT EXISTS "${_out}/obj/foundation/libfoundation_lib.a")
    message(STATUS "Foundation: building ${_root} (${F_CONFIG}); this can take many minutes")
    execute_process(
      COMMAND ${CMAKE_COMMAND} -E env "FOUNDATION_WORKTREE=${_root}" "${_root}/tools/extracted-build.sh" ${_mode}
      RESULT_VARIABLE _rc
      OUTPUT_FILE "${CMAKE_BINARY_DIR}/foundation-build.log"
      ERROR_FILE "${CMAKE_BINARY_DIR}/foundation-build.log")
    if(NOT _rc EQUAL 0)
      message(FATAL_ERROR "Foundation build failed; see ${CMAKE_BINARY_DIR}/foundation-build.log")
    endif()
  endif()
  set(_clang "${_root}/src/third_party/llvm-build/Release+Asserts/bin/clang++")
  if(NOT EXISTS "${_clang}")
    message(FATAL_ERROR "Pinned Clang not found at ${_clang}")
  endif()
  # Allowed before project(): selects the compiler for this configure run.
  set(CMAKE_CXX_COMPILER "${_clang}" CACHE FILEPATH "Foundation's pinned Clang" FORCE)
  set(_pkg "${CMAKE_BINARY_DIR}/FoundationConfig.cmake")
  execute_process(
    COMMAND python3 "${_FOUNDATION_CMAKE_DIR}/../tools/gen-cmake-package.py" "${_out}" "${_pkg}"
    RESULT_VARIABLE _rc OUTPUT_QUIET)
  if(NOT _rc EQUAL 0)
    message(FATAL_ERROR "Could not generate ${_pkg} from ${_out}")
  endif()
  set(FOUNDATION_PACKAGE_FILE "${_pkg}" PARENT_SCOPE)
endfunction()

macro(foundation_import)
  if(NOT FOUNDATION_PACKAGE_FILE)
    message(FATAL_ERROR "Call foundation_prepare() before project(), then foundation_import() after it")
  endif()
  include("${FOUNDATION_PACKAGE_FILE}")
endmacro()
