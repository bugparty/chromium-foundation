// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.
#include <memory>
#include <string>
#include <vector>

#include "base/at_exit.h"
#include "foundation/allocator/foundation_allocator.h"
#include "base/check.h"
#include "base/command_line.h"
#include "base/feature_list.h"
#include "base/functional/bind.h"
#include "base/memory/scoped_refptr.h"
#include "base/run_loop.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/single_thread_task_runner.h"
#include "base/task/thread_pool/thread_pool_instance.h"
#include "base/time/time.h"
#include "net/base/io_buffer.h"
#include "net/base/net_errors.h"
#include "net/base/network_handle.h"
#include "net/base/request_priority.h"
#include "net/log/net_log.h"
#include "net/proxy_resolution/configured_proxy_resolution_service.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "net/url_request/url_request.h"
#include "net/url_request/url_request_context.h"
#include "net/url_request/url_request_context_builder.h"
#include "url/gurl.h"

class Request final : public net::URLRequest::Delegate {
 public:
  Request(net::URLRequestContext* context, const std::string& url,
          base::OnceClosure done)
      : done_(std::move(done)), buffer_(base::MakeRefCounted<net::IOBufferWithSize>(1024)),
        request_(context->CreateRequest(GURL(url), net::DEFAULT_PRIORITY, this,
            net::DefineNetworkTrafficAnnotation("foundation_lifecycle_test", ""),
            net::handles::kInvalidNetworkHandle)) {}
  void Start() { request_->Start(); }
  void Cancel() {
    CHECK(!finished_);
    request_->Cancel();
    Finish();
  }
  void OnResponseStarted(net::URLRequest*, int error) override {
    CHECK_EQ(error, net::OK);
    CHECK_EQ(request_->GetResponseCode(), 200);
    Read();
  }
  void OnReadCompleted(net::URLRequest*, int count) override {
    CHECK(!finished_);
    if (Consume(count)) Read();
  }
  const std::string& body() const { return body_; }
 private:
  void Finish() {
    if (finished_) return;
    finished_ = true;
    std::move(done_).Run();
  }
  bool Consume(int count) {
    CHECK_GE(count, 0);
    if (count == 0) { Finish(); return false; }
    body_.append(buffer_->data(), count);
    return true;
  }
  void Read() {
    for (;;) {
      int count = request_->Read(buffer_.get(), 1024);
      if (count == net::ERR_IO_PENDING) return;
      if (!Consume(count)) return;
    }
  }
  base::OnceClosure done_;
  scoped_refptr<net::IOBufferWithSize> buffer_;
  std::unique_ptr<net::URLRequest> request_;
  std::string body_;
  bool finished_ = false;
};

int main(int argc, char** argv) {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  const auto& args = base::CommandLine::ForCurrentProcess()->GetArgs();
  CHECK_EQ(args.size(), 1u);
  base::FeatureList::InitInstance("", "");
  base::SingleThreadTaskExecutor executor(base::MessagePumpType::IO);
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("lifecycle");
  {
    net::URLRequestContextBuilder builder;
    builder.set_net_log(net::NetLog::Get());
    builder.set_proxy_resolution_service(net::ConfiguredProxyResolutionService::CreateDirect());
    builder.DisableHttpCache();
    auto context = builder.Build();
    std::string first;
    for (int i = 0; i < 2; ++i) {
      base::RunLoop loop;
      Request request(context.get(), args[0] + "/reuse", loop.QuitClosure());
      request.Start();
      loop.Run();
      CHECK(!request.body().empty());
      if (i == 0) first = request.body();
      else CHECK_EQ(first, request.body());
    }
    {
      base::RunLoop loop;
      int completed = 0;
      std::vector<std::unique_ptr<Request>> requests;
      for (int i = 0; i < 3; ++i) {
        requests.push_back(std::make_unique<Request>(context.get(), args[0] + "/concurrent", base::BindOnce(
            [](int* completed, base::RunLoop* loop) { if (++*completed == 3) loop->Quit(); }, &completed, &loop)));
        requests.back()->Start();
      }
      loop.Run();
      for (const auto& request : requests) CHECK_EQ(request->body(), "concurrent");
    }
    for (const char* path : {"/cancel", "/timeout"}) {
      base::RunLoop loop;
      Request request(context.get(), args[0] + path, loop.QuitClosure());
      request.Start();
      CHECK(base::SingleThreadTaskRunner::GetCurrentDefault()->PostDelayedTask(
          FROM_HERE, base::BindOnce(&Request::Cancel, base::Unretained(&request)),
          base::Milliseconds(200)));
      loop.Run();
      CHECK(request.body().empty());
    }
  }
  base::ThreadPoolInstance::Get()->Shutdown();
}
