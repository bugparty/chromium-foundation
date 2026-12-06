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
#include "base/files/file_path.h"
#include "base/files/file_util.h"
#include "base/functional/callback.h"
#include "base/memory/scoped_refptr.h"
#include "base/run_loop.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/single_thread_task_runner.h"
#include "base/time/time.h"
#include "base/task/thread_pool/thread_pool_instance.h"
#include "net/base/elements_upload_data_stream.h"
#include "net/base/io_buffer.h"
#include "net/base/upload_bytes_element_reader.h"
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
  StreamDelegate(base::FilePath marker, bool reject_bad_cert, bool post, bool http2, bool proxy, bool cancel_h2,
                 base::OnceClosure quit)
      : marker_(std::move(marker)), reject_bad_cert_(reject_bad_cert), post_(post), http2_(http2), proxy_(proxy), cancel_h2_(cancel_h2), quit_(std::move(quit)),
        buffer_(base::MakeRefCounted<net::IOBufferWithSize>(1024)) {}

  void OnSSLCertificateError(net::URLRequest* request, int error,
                             const net::SSLInfo&, bool) override {
    CHECK(reject_bad_cert_);
    CHECK_EQ(error, net::ERR_CERT_AUTHORITY_INVALID);
    saw_bad_cert_ = true;
    request->Cancel();
    std::move(quit_).Run();
  }

  void OnResponseStarted(net::URLRequest* request, int error) override {
    CHECK(!reject_bad_cert_);
    CHECK_EQ(error, net::OK);
    CHECK_EQ(request->GetResponseCode(), post_ ? 201 : 200);
    CHECK(request->response_headers()->GetNormalizedHeader("content-type") ==
          ((post_ || http2_ || proxy_) ? "application/json" : "text/event-stream"));
    if (http2_) CHECK(request->was_fetched_via_spdy());
    if (cancel_h2_) {
      request->Cancel();
      CHECK(base::SingleThreadTaskRunner::GetCurrentDefault()->PostDelayedTask(
          FROM_HERE, std::move(quit_), base::Milliseconds(200)));
      return;
    }
    Read(request);
  }

  void OnReadCompleted(net::URLRequest* request, int count) override {
    if (cancel_h2_ && count == net::ERR_ABORTED) return;
    if (Consume(count)) Read(request);
  }

  const std::string& body() const { return body_; }
  bool saw_bad_cert() const { return saw_bad_cert_; }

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
  bool reject_bad_cert_;
  bool post_;
  bool http2_;
  bool proxy_;
  bool cancel_h2_;
  bool saw_bad_cert_ = false;
  base::OnceClosure quit_;
  scoped_refptr<net::IOBufferWithSize> buffer_;
  std::string body_;
  bool marked_ = false;
};

int main(int argc, char** argv) {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  const auto& args = base::CommandLine::ForCurrentProcess()->GetArgs();
  CHECK(args.size() == 2u || (args.size() == 3u &&
      (args[2] == "reject-bad-cert" || args[2] == "post" || args[2] == "h2" || args[2] == "h2-cancel" || args[2] == "h2-multi")) ||
      (args.size() == 4u && args[2] == "proxy"));
  bool reject_bad_cert = args.size() == 3u && args[2] == "reject-bad-cert";
  bool post = args.size() == 3u && args[2] == "post";
  bool cancel_h2 = args.size() == 3u && args[2] == "h2-cancel";
  bool multi_h2 = args.size() == 3u && args[2] == "h2-multi";
  bool http2 = args.size() == 3u && (args[2] == "h2" || cancel_h2 || multi_h2);
  bool proxy = args.size() == 4u;
  base::FeatureList::InitInstance("", "");
  base::SingleThreadTaskExecutor executor(base::MessagePumpType::IO);
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("foundation-http-test");
  if (multi_h2) {
    // Eight simultaneous streams; the fixture server accepts only one connection.
    constexpr int kStreams = 8;
    {
      net::URLRequestContextBuilder multi_builder;
      multi_builder.set_proxy_resolution_service(
          net::ConfiguredProxyResolutionService::CreateDirect());
      auto multi_context = multi_builder.Build();
      base::RunLoop multi_loop;
      int done = 0;
      std::vector<std::unique_ptr<StreamDelegate>> delegates;
      std::vector<std::unique_ptr<net::URLRequest>> requests;
      for (int i = 0; i < kStreams; ++i) {
        delegates.push_back(std::make_unique<StreamDelegate>(
            base::FilePath(args[1]), false, false, true, false, false,
            base::BindOnce([](int* d, int n, base::RunLoop* l) { if (++*d == n) l->Quit(); },
                           &done, kStreams, &multi_loop)));
        requests.push_back(multi_context->CreateRequest(
            GURL(args[0]), net::DEFAULT_PRIORITY, delegates.back().get(),
            net::DefineNetworkTrafficAnnotation("foundation_h2_multi", ""),
            net::handles::kInvalidNetworkHandle));
        requests.back()->Start();
      }
      multi_loop.Run();
      for (const auto& d : delegates) CHECK_EQ(d->body(), R"({"received":true})");
    }
    base::ThreadPoolInstance::Get()->Shutdown();
    return 0;
  }
  {
    net::URLRequestContextBuilder builder;
    builder.set_net_log(net::NetLog::Get());
    if (proxy) {
      builder.set_proxy_resolution_service(
          net::ConfiguredProxyResolutionService::CreateFixedForTest(
              args[3], net::DefineNetworkTrafficAnnotation("foundation_proxy_test", "")));
    } else {
      builder.set_proxy_resolution_service(
          net::ConfiguredProxyResolutionService::CreateDirect());
    }
    auto context = builder.Build();
    base::RunLoop loop;
    StreamDelegate delegate(base::FilePath(args[1]), reject_bad_cert, post, http2, proxy, cancel_h2,
                            loop.QuitClosure());
    auto request = context->CreateRequest(
        GURL(args[0]), net::DEFAULT_PRIORITY, &delegate,
        net::DefineNetworkTrafficAnnotation("foundation_stream_test", ""),
        net::handles::kInvalidNetworkHandle);
    if (post) {
      request->set_method("POST");
      request->SetExtraRequestHeaderByName("Content-Type", "application/json", true);
      request->SetExtraRequestHeaderByName("Authorization", "Bearer test-token", true);
      request->SetExtraRequestHeaderByName("X-Foundation-Test", "present", true);
      request->set_upload(net::ElementsUploadDataStream::CreateWithReader(
          net::UploadOwnedBytesElementReader::CreateWithString(
              R"({"message":"hello"})")));
    }
    request->Start();
    loop.Run();
    if (reject_bad_cert) {
      CHECK(delegate.saw_bad_cert());
      CHECK(delegate.body().empty());
    } else if (cancel_h2) {
      CHECK(delegate.body().empty());
    } else if (post || http2 || proxy) {
      CHECK_EQ(delegate.body(), R"({"received":true})");
    } else {
      CHECK_EQ(delegate.body(), "data: 雪\n\ndata: done\n\n");
    }
  }
  base::ThreadPoolInstance::Get()->Shutdown();
}
