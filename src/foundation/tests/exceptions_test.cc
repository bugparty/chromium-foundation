// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

// Checks that the C++ runtime Foundation links (Chromium's libc++ and libc++abi) supports
// exceptions and RTTI. This file is compiled with -fexceptions -frtti; the rest of
// Foundation keeps Chromium's usual -fno-exceptions -fno-rtti.

#include <cstdio>
#include <memory>
#include <stdexcept>
#include <string>
#include <typeinfo>

#include "foundation/allocator/foundation_allocator.h"

namespace {

struct Base {
  virtual ~Base() = default;
};
struct Derived : Base {};
struct Other : Base {};

int Thrower(int depth) {
  if (depth == 0)
    throw std::runtime_error("boom");
  std::unique_ptr<int> guard(new int(depth));  // must be released while unwinding
  return Thrower(depth - 1) + *guard;
}

}  // namespace

int main() {
  foundation::InitializeAllocator();
  int failures = 0;
  auto check = [&](bool ok, const char* what) {
    if (!ok) {
      std::fprintf(stderr, "FAILED: %s\n", what);
      ++failures;
    }
  };

  bool caught = false;
  std::string message;
  try {
    Thrower(5);
  } catch (const std::exception& e) {
    caught = true;
    message = e.what();
  }
  check(caught && message == "boom", "std::runtime_error thrown through 5 frames is caught");

  caught = false;
  try {
    throw 42;
  } catch (int v) {
    caught = v == 42;
  }
  check(caught, "int thrown and caught");

  caught = false;
  try {
    try {
      throw std::logic_error("inner");
    } catch (const std::logic_error&) {
      throw;  // rethrow
    }
  } catch (const std::exception& e) {
    caught = std::string(e.what()) == "inner";
  }
  check(caught, "rethrow keeps the exception");

  std::unique_ptr<Base> object = std::make_unique<Derived>();
  check(dynamic_cast<Derived*>(object.get()) != nullptr, "dynamic_cast to the real type succeeds");
  check(dynamic_cast<Other*>(object.get()) == nullptr, "dynamic_cast to an unrelated type fails");
  check(typeid(*object) == typeid(Derived), "typeid sees the dynamic type");

  caught = false;
  try {
    (void)dynamic_cast<Other&>(*object);
  } catch (const std::bad_cast&) {
    caught = true;
  }
  check(caught, "failed reference dynamic_cast throws std::bad_cast");

  if (failures == 0)
    std::puts("exceptions and RTTI work");
  return failures == 0 ? 0 : 1;
}
