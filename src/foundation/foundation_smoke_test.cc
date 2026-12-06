// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

#include <memory>

#include "base/at_exit.h"
#include "foundation/allocator/foundation_allocator.h"
#include "base/check.h"
#include "base/command_line.h"
#include "base/feature_list.h"
#include "base/functional/bind.h"
#include "base/location.h"
#include "base/run_loop.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/thread_pool.h"
#include "base/task/thread_pool/thread_pool_instance.h"
#include "crypto/hash.h"
#include "net/log/net_log.h"
#include "net/proxy_resolution/configured_proxy_resolution_service.h"
#include "net/url_request/url_request_context.h"
#include "net/url_request/url_request_context_builder.h"
#include "url/gurl.h"

int main(int argc, char** argv) {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  base::FeatureList::InitInstance("", "");
  base::SingleThreadTaskExecutor executor(base::MessagePumpType::IO);
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("foundation");
  {
    net::URLRequestContextBuilder builder;
    builder.set_net_log(net::NetLog::Get());
    builder.set_proxy_resolution_service(
        net::ConfiguredProxyResolutionService::CreateDirect());
    std::unique_ptr<net::URLRequestContext> context = builder.Build();
    CHECK(context);
    CHECK(GURL("https://example.test/").is_valid());
    CHECK_EQ(crypto::hash::Sha256("abc")[0], 0xba);
    base::RunLoop run_loop;
    CHECK(base::ThreadPool::PostTaskAndReply(FROM_HERE, base::DoNothing(),
                                             run_loop.QuitClosure()));
    run_loop.Run();
  }
  base::ThreadPoolInstance::Get()->Shutdown();
  return 0;
}
