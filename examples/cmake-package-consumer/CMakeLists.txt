cmake_minimum_required(VERSION 3.20)
# Uses a prebuilt Foundation package (no Foundation source tree needed). Configure with:
#   cmake -S examples/cmake-package-consumer -B build \
#     -DCMAKE_TOOLCHAIN_FILE=/path/to/package/cmake/FoundationToolchain.cmake \
#     -DCMAKE_PREFIX_PATH=/path/to/package
# The toolchain file downloads the pinned Clang and sysroot on the first configure.
project(foundation_package_consumer CXX)
find_package(Foundation REQUIRED CONFIG)
add_executable(consumer ../cmake-consumer/main.cc)
target_link_libraries(consumer PRIVATE foundation::foundation)
add_executable(icu_check ../cmake-consumer/icu_check.cc)
target_link_libraries(icu_check PRIVATE foundation::foundation)
