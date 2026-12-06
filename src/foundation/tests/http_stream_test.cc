// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

#include <memory>
#include <string>

#include "base/at_exit.h"
#include "base/check.h"
#include "base/command_line.h"
#include "base/feature_list.h"
#include "base/files/file_path.h"
#include "base/files/file_util.h"
#include "base/functional/callback.h"
#include "base/memory/scoped_refptr.h"
#include "base/run_loop.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/thread_pool/thread_pool_instance.h"
#include "net/base/io_buffer.h"
#include "net/base/net_errors.h"
#include "net/base/network_handle.h"
#include "net/base/request_priority.h"
#include "net/http/http_response_headers.h"
#include "net/log/net_log.h"
#include "net/proxy_resolution/configured_proxy_resolution_service.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "net/url_request/url_request.h"
#include "net/url_request/url_request_context.h"
#include "net/url_request/url_request_context_builder.h"
#include "url/gurl.h"

class StreamDelegate final : public net::URLRequest::Delegate {
 public:
  StreamDelegate(base::FilePath marker, base::OnceClosure quit)
      : marker_(std::move(marker)), quit_(std::move(quit)),
        buffer_(base::MakeRefCounted<net::IOBufferWithSize>(1024)) {}

  void OnResponseStarted(net::URLRequest* request, int error) override {
    CHECK_EQ(error, net::OK);
    CHECK_EQ(request->GetResponseCode(), 200);
    CHECK(request->response_headers()->GetNormalizedHeader("content-type") ==
          "text/event-stream");
    Read(request);
  }

  void OnReadCompleted(net::URLRequest* request, int count) override {
    if (Consume(count)) Read(request);
  }

  const std::string& body() const { return body_; }

 private:
  bool Consume(int count) {
    CHECK_GE(count, 0);
    if (count == 0) {
      std::move(quit_).Run();
      return false;
    }
    body_.append(buffer_->data(), count);
    if (!marked_) {
      CHECK(base::WriteFile(marker_, "read"));
      marked_ = true;
    }
    return true;
  }
  void Read(net::URLRequest* request) {
    for (;;) {
      int count = request->Read(buffer_.get(), 1024);
      if (count == net::ERR_IO_PENDING) return;
      if (!Consume(count)) return;
    }
  }
  base::FilePath marker_;
  base::OnceClosure quit_;
  scoped_refptr<net::IOBufferWithSize> buffer_;
  std::string body_;
  bool marked_ = false;
};

int main(int argc, char** argv) {
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  const auto& args = base::CommandLine::ForCurrentProcess()->GetArgs();
  CHECK_EQ(args.size(), 2u);
  base::FeatureList::InitInstance("", "");
  base::SingleThreadTaskExecutor executor(base::MessagePumpType::IO);
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("foundation-http-test");
  {
    net::URLRequestContextBuilder builder;
    builder.set_net_log(net::NetLog::Get());
    builder.set_proxy_resolution_service(
        net::ConfiguredProxyResolutionService::CreateDirect());
    auto context = builder.Build();
    base::RunLoop loop;
    StreamDelegate delegate(base::FilePath(args[1]), loop.QuitClosure());
    auto request = context->CreateRequest(
        GURL(args[0]), net::DEFAULT_PRIORITY, &delegate,
        net::DefineNetworkTrafficAnnotation("foundation_stream_test", ""),
        net::handles::kInvalidNetworkHandle);
    request->Start();
    loop.Run();
    CHECK_EQ(delegate.body(), "data: 雪\n\ndata: done\n\n");
  }
  base::ThreadPoolInstance::Get()->Shutdown();
}
