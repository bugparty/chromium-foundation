// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

// Prints whether BackupRefPtr is active in the malloc partition before and
// after foundation::InitializeAllocator(). Exits 1 if the build supports BRP
// but it is not active afterwards. With a build that lacks BRP support it
// prints "brp-not-compiled" and exits 0.

#include <cstdint>
#include <iostream>

#include "base/memory/raw_ptr.h"
#include "foundation/allocator/foundation_allocator.h"
#include "partition_alloc/buildflags.h"

struct Slot {
  uint64_t value[4];
};

// With BRP active, deleting an object that a raw_ptr still references
// quarantines its slot: PartitionAlloc overwrites it with 0xEF and does not
// reuse it. This deliberately reads freed memory (never written, in a slot
// BRP keeps mapped) to observe that; without BRP the slot is not poisoned.
static bool FreedSlotQuarantined() {
  Slot* object = new Slot();
  raw_ptr<Slot> held = object;
  volatile uint64_t* word = &object->value[2];
  delete object;
  bool poisoned = *word == 0xEFEFEFEFEFEFEFEFull;
  held = nullptr;
  return poisoned;
}

int main() {
  bool before = foundation::BackupRefPtrActive();
  foundation::InitializeAllocator();
  bool after = foundation::BackupRefPtrActive();
#if PA_BUILDFLAG(ENABLE_BACKUP_REF_PTR_SUPPORT)
  bool quarantined = FreedSlotQuarantined();
  std::cout << "before=" << (before ? "brp-on" : "brp-off")
            << " after=" << (after ? "brp-on" : "brp-off")
            << " quarantined=" << (quarantined ? "yes" : "no") << std::endl;
  return (after && quarantined) ? 0 : 1;
#else
  std::cout << "brp-not-compiled quarantined=" << (FreedSlotQuarantined() ? "yes" : "no")
            << std::endl;
  return 0;
#endif
}
