cmake_minimum_required(VERSION 3.20)

# Standalone application using Foundation. Configure with:
#   cmake -S examples/cmake-consumer -B build -DFOUNDATION_ROOT=/path/to/snapshot
# The first configure builds the snapshot (many minutes, needs network for the sysroot).
set(FOUNDATION_ROOT "" CACHE PATH "Extracted Foundation snapshot")
set(FOUNDATION_CONFIG Release CACHE STRING "Release or Debug")
if(NOT FOUNDATION_ROOT)
  message(FATAL_ERROR "Set -DFOUNDATION_ROOT=/path/to/snapshot")
endif()

include(${CMAKE_CURRENT_LIST_DIR}/../../cmake/Foundation.cmake)
foundation_prepare(ROOT ${FOUNDATION_ROOT} CONFIG ${FOUNDATION_CONFIG})  # before project()

project(foundation_consumer CXX)
foundation_import()

add_executable(consumer main.cc)
target_link_libraries(consumer PRIVATE foundation::foundation)
