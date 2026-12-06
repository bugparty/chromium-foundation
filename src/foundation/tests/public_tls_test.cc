// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

// Fetches an HTTPS URL with default (strict) certificate verification against
// the system trust store and prints "OK <status>" or "CERT_ERROR <name>".
// Usage: public_tls_test URL [expected]; expected is "ok" or a net error name
// such as ERR_CERT_DATE_INVALID. Exits nonzero on mismatch. Needs network.

#include <iostream>
#include <memory>
#include <string>

#include "base/at_exit.h"
#include "foundation/allocator/foundation_allocator.h"
#include "base/check.h"
#include "base/command_line.h"
#include "base/feature_list.h"
#include "base/run_loop.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/thread_pool/thread_pool_instance.h"
#include "net/base/net_errors.h"
#include "net/base/network_handle.h"
#include "net/base/request_priority.h"
#include "net/http/http_response_headers.h"
#include "net/proxy_resolution/configured_proxy_resolution_service.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "net/url_request/url_request.h"
#include "net/url_request/url_request_context.h"
#include "net/url_request/url_request_context_builder.h"
#include "url/gurl.h"

class Delegate final : public net::URLRequest::Delegate {
 public:
  explicit Delegate(base::OnceClosure quit) : quit_(std::move(quit)) {}
  void OnSSLCertificateError(net::URLRequest* request, int error,
                             const net::SSLInfo&, bool) override {
    // Never continue past a certificate error: strict verification only.
    result_ = "CERT_ERROR " + net::ErrorToString(error);
    request->Cancel();
    std::move(quit_).Run();
  }
  void OnResponseStarted(net::URLRequest* request, int error) override {
    if (error == net::OK) {
      result_ = "OK " + std::to_string(request->GetResponseCode());
    } else {
      result_ = "ERROR " + net::ErrorToString(error);
    }
    request->Cancel();
    std::move(quit_).Run();
  }
  void OnReadCompleted(net::URLRequest*, int) override {}
  const std::string& result() const { return result_; }

 private:
  base::OnceClosure quit_;
  std::string result_;
};

int main(int argc, char** argv) {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  const auto& args = base::CommandLine::ForCurrentProcess()->GetArgs();
  CHECK(args.size() == 1u || args.size() == 2u);
  base::FeatureList::InitInstance("", "");
  base::SingleThreadTaskExecutor executor(base::MessagePumpType::IO);
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("public-tls-test");
  std::string result;
  {
    net::URLRequestContextBuilder builder;
    builder.set_proxy_resolution_service(
        net::ConfiguredProxyResolutionService::CreateDirect());
    auto context = builder.Build();
    base::RunLoop loop;
    Delegate delegate(loop.QuitClosure());
    GURL url(args[0]);
    CHECK(url.is_valid() && url.SchemeIs("https"));
    auto request = context->CreateRequest(
        url, net::DEFAULT_PRIORITY, &delegate,
        net::DefineNetworkTrafficAnnotation("foundation_public_tls_test", ""),
        net::handles::kInvalidNetworkHandle);
    request->Start();
    loop.Run();
    result = delegate.result();
  }
  base::ThreadPoolInstance::Get()->Shutdown();
  std::cout << result << std::endl;
  if (args.size() == 2u) {
    const std::string& want = args[1];
    bool ok = want == "ok" ? result.rfind("OK ", 0) == 0
                           : result == "CERT_ERROR net::" + want;
    return ok ? 0 : 1;
  }
  return 0;
}
