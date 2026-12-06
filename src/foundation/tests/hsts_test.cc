// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.
#include "base/at_exit.h"
#include "foundation/allocator/foundation_allocator.h"
#include "base/build_time.h"
#include "base/check.h"
#include "base/time/time_override.h"
#include "net/http/transport_security_state.h"

namespace {
base::Time FreshBuildTime() { return base::GetBuildTime() + base::Days(1); }
}
int main() {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  // Verify generated data with a deterministic clock. This does not override
  // production's 70-day expiration policy.
  base::subtle::ScopedTimeClockOverrides clock(&FreshBuildTime, nullptr, nullptr);
  net::TransportSecurityState state;
  net::TransportSecurityState::STSState sts;
  CHECK(state.GetStaticSTSState("paypal.com", &sts));
  CHECK(sts.ShouldUpgradeToSSL());
  CHECK(!state.GetStaticSTSState("foundation-unlisted.invalid", &sts));
}
