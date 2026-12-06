// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

#ifndef FOUNDATION_ALLOCATOR_FOUNDATION_ALLOCATOR_H_
#define FOUNDATION_ALLOCATOR_FOUNDATION_ALLOCATOR_H_

namespace foundation {

// Configures the process malloc partition (PartitionAlloc as malloc) with
// BackupRefPtr enabled. Compiling with enable_backup_ref_ptr_support=true is
// not enough: until this runs the malloc partition is "not finalized" and
// raw_ptr<T> gets no use-after-free protection. Call it first in main(),
// before any other thread starts, and at most once. It aborts if BRP cannot
// be enabled. When the build does not support BRP it does nothing and
// BackupRefPtrActive() returns false.
void InitializeAllocator();

// True iff the malloc partition has been configured with BRP enabled.
bool BackupRefPtrActive();

}  // namespace foundation

#endif  // FOUNDATION_ALLOCATOR_FOUNDATION_ALLOCATOR_H_
