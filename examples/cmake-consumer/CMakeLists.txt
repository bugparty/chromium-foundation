cmake_minimum_required(VERSION 3.20)

# Standalone application using Foundation. Configure with:
#   cmake -S examples/cmake-consumer -B build -DFOUNDATION_ROOT=/path/to/snapshot
# The first configure builds the snapshot (many minutes, needs network for the sysroot).
set(FOUNDATION_ROOT "" CACHE PATH "Extracted Foundation snapshot")
set(FOUNDATION_CONFIG "" CACHE STRING "Release or Debug; empty follows CMAKE_BUILD_TYPE")
if(NOT FOUNDATION_ROOT)
  message(FATAL_ERROR "Set -DFOUNDATION_ROOT=/path/to/snapshot")
endif()

include(${CMAKE_CURRENT_LIST_DIR}/../../cmake/Foundation.cmake)
if(FOUNDATION_CONFIG)
  set(FOUNDATION_CONFIG_ARGS CONFIG ${FOUNDATION_CONFIG})
endif()
foundation_prepare(ROOT ${FOUNDATION_ROOT} ${FOUNDATION_CONFIG_ARGS})  # before project()

project(foundation_consumer CXX)
foundation_import()

add_executable(consumer main.cc)
target_link_libraries(consumer PRIVATE foundation::foundation)
add_executable(icu_check icu_check.cc)
target_link_libraries(icu_check PRIVATE foundation::foundation)
