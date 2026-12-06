// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

#include "foundation/allocator/foundation_allocator.h"

#include "partition_alloc/buildflags.h"
#include "partition_alloc/internal/partition_root_internal.h"
#include "partition_alloc/partition_root.h"
#include "partition_alloc/shim/allocator_shim_default_dispatch_to_partition_alloc.h"

namespace foundation {

void InitializeAllocator() {
#if PA_BUILDFLAG(USE_PARTITION_ALLOC_AS_MALLOC) && \
    PA_BUILDFLAG(ENABLE_BACKUP_REF_PTR_SUPPORT)
  // This is PartitionAlloc's embedder entry point (the name says "ForTesting"
  // but it is the supported helper for embedders); it enables BRP.
  allocator_shim::ConfigurePartitionsForTesting();
  if (!BackupRefPtrActive()) __builtin_trap();
#endif
}

bool BackupRefPtrActive() {
#if PA_BUILDFLAG(USE_PARTITION_ALLOC_AS_MALLOC) && \
    PA_BUILDFLAG(ENABLE_BACKUP_REF_PTR_SUPPORT)
  using allocator_shim::internal::PartitionAllocMalloc;
  return PartitionAllocMalloc::AllocatorConfigurationFinalized() &&
         PartitionAllocMalloc::Allocator() &&
         PartitionAllocMalloc::Allocator()->brp_enabled();
#else
  return false;
#endif
}

}  // namespace foundation
