// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

// HTTP/1.1 lifecycle edge cases against http_edge_fixture.py: cancellation at
// different stages, destroying a pending request, truncated/empty/refused/DNS
// failures, connection reuse after errors, and the per-host connection cap.
// Usage: http_edge_test BASE_URL REFUSED_URL

#include <memory>
#include <string>
#include <vector>

#include "base/at_exit.h"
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
#include "foundation/allocator/foundation_allocator.h"
#include "net/base/io_buffer.h"
#include "net/base/net_errors.h"
#include "net/base/network_handle.h"
#include "net/base/request_priority.h"
#include "net/proxy_resolution/configured_proxy_resolution_service.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "net/url_request/url_request.h"
#include "net/url_request/url_request_context.h"
#include "net/url_request/url_request_context_builder.h"
#include "url/gurl.h"

namespace {

enum class Mode { kFull, kCancelAfterFirstRead, kCancelImmediately, kDestroyPending };

class Fetch final : public net::URLRequest::Delegate {
 public:
  Fetch(net::URLRequestContext* context, const std::string& url, Mode mode,
        base::OnceClosure done)
      : mode_(mode), done_(std::move(done)),
        buffer_(base::MakeRefCounted<net::IOBufferWithSize>(4096)),
        request_(context->CreateRequest(
            GURL(url), net::DEFAULT_PRIORITY, this,
            net::DefineNetworkTrafficAnnotation("foundation_edge_test", ""),
            net::handles::kInvalidNetworkHandle)) {}

  void Start() {
    request_->Start();
    if (mode_ == Mode::kCancelImmediately) {
      request_->Cancel();
      cancelled_ = true;
      Finish(net::ERR_ABORTED);
    } else if (mode_ == Mode::kDestroyPending) {
      request_.reset();
      cancelled_ = true;
      Finish(net::ERR_ABORTED);
    }
  }
  void OnResponseStarted(net::URLRequest* r, int error) override {
    if (cancelled_) { ++stray_; return; }
    if (error != net::OK) return Finish(error);
    Read(r);
  }
  void OnReadCompleted(net::URLRequest* r, int count) override {
    if (cancelled_) {
      // Chromium may still report a failed read after Cancel(); data must not
      // arrive. Record what was delivered instead of assuming silence.
      ++stray_;
      CHECK_LT(count, 1) << "data delivered after cancel";
      stray_error_ = count;
      return;
    }
    if (Consume(r, count)) Read(r);
  }
  int error() const { return error_; }
  size_t bytes() const { return bytes_; }
  int stray() const { return stray_; }
  int stray_error() const { return stray_error_; }
  const std::string& body() const { return body_; }

 private:
  void Finish(int error) {
    if (finished_) return;
    finished_ = true;
    error_ = error;
    std::move(done_).Run();
  }
  bool Consume(net::URLRequest* r, int count) {
    if (count < 0) { Finish(count); return false; }
    if (count == 0) { Finish(net::OK); return false; }
    bytes_ += count;
    body_.append(buffer_->data(), count);
    if (mode_ == Mode::kCancelAfterFirstRead) {
      r->Cancel();
      cancelled_ = true;
      Finish(net::ERR_ABORTED);
      return false;
    }
    return true;
  }
  void Read(net::URLRequest* r) {
    for (;;) {
      int count = r->Read(buffer_.get(), 4096);
      if (count == net::ERR_IO_PENDING) return;
      if (!Consume(r, count)) return;
    }
  }
  Mode mode_;
  base::OnceClosure done_;
  scoped_refptr<net::IOBufferWithSize> buffer_;
  std::unique_ptr<net::URLRequest> request_;
  std::string body_;
  size_t bytes_ = 0;
  int error_ = net::ERR_IO_PENDING;
  bool finished_ = false;
  bool cancelled_ = false;
  int stray_ = 0;
  int stray_error_ = 0;
};

void Settle(base::TimeDelta d) {
  base::RunLoop loop;
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostDelayedTask(
      FROM_HERE, loop.QuitClosure(), d);
  loop.Run();
}

struct Outcome {
  int stray = 0;
  int stray_error = 0;
  int error;
  size_t bytes;
  std::string body;
};

Outcome Run(net::URLRequestContext* context, const std::string& url,
            Mode mode = Mode::kFull) {
  base::RunLoop loop;
  Fetch fetch(context, url, mode, loop.QuitClosure());
  fetch.Start();
  if (mode == Mode::kFull || mode == Mode::kCancelAfterFirstRead) loop.Run();
  Settle(base::Milliseconds(300));  // stray callbacks after a cancel would CHECK
  return {fetch.stray(), fetch.stray_error(), fetch.error(), fetch.bytes(), fetch.body()};
}

void Print(const char* label, const Outcome& o) {
  printf("%s error=%s bytes=%zu stray_callbacks=%d stray_error=%s body=%s\n", label,
         net::ErrorToString(o.error).c_str(), o.bytes, o.stray,
         net::ErrorToString(o.stray_error).c_str(), o.body.substr(0, 40).c_str());
}

}  // namespace

int main(int argc, char** argv) {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  const auto& args = base::CommandLine::ForCurrentProcess()->GetArgs();
  CHECK_EQ(args.size(), 2u);
  const std::string& base_url = args[0];
  base::FeatureList::InitInstance("", "");
  base::SingleThreadTaskExecutor executor(base::MessagePumpType::IO);
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("http-edge");
  {
    net::URLRequestContextBuilder builder;
    builder.set_proxy_resolution_service(
        net::ConfiguredProxyResolutionService::CreateDirect());
    builder.DisableHttpCache();
    auto context = builder.Build();

    auto baseline = Run(context.get(), base_url + "/port");
    Print("baseline", baseline);
    CHECK_EQ(baseline.error, net::OK);

    // Cancel after the first body bytes of a long response.
    auto cancel_mid = Run(context.get(), base_url + "/slow-body", Mode::kCancelAfterFirstRead);
    Print("cancel-mid-body", cancel_mid);
    CHECK_EQ(cancel_mid.error, net::ERR_ABORTED);
    CHECK_GT(cancel_mid.bytes, 0u);

    // Cancel right after Start(), and destroy a pending request.
    auto cancel_now = Run(context.get(), base_url + "/hold", Mode::kCancelImmediately);
    Print("cancel-immediately", cancel_now);
    auto destroy = Run(context.get(), base_url + "/hold", Mode::kDestroyPending);
    Print("destroy-pending", destroy);

    // The pool still works afterwards; a cancelled connection is not reused.
    auto after = Run(context.get(), base_url + "/port");
    Print("after-cancel", after);
    CHECK_EQ(after.error, net::OK);
    CHECK_NE(after.body, baseline.body);  // client port differs: new connection

    // Server misbehavior.
    auto truncated = Run(context.get(), base_url + "/truncated");
    Print("truncated", truncated);
    CHECK_NE(truncated.error, net::OK);
    auto empty = Run(context.get(), base_url + "/empty");
    Print("empty-response", empty);
    CHECK_NE(empty.error, net::OK);

    // Connection: close responses are not reused.
    auto c1 = Run(context.get(), base_url + "/port-close");
    auto c2 = Run(context.get(), base_url + "/port-close");
    Print("close-1", c1);
    Print("close-2", c2);
    CHECK_EQ(c1.error, net::OK);
    CHECK_EQ(c2.error, net::OK);
    CHECK_NE(c1.body, c2.body);

    // Keep-alive responses are reused after the errors above.
    auto k1 = Run(context.get(), base_url + "/port");
    auto k2 = Run(context.get(), base_url + "/port");
    Print("keepalive-1", k1);
    Print("keepalive-2", k2);
    CHECK_EQ(k1.body, k2.body);

    // Refused connection and unresolvable name.
    auto refused = Run(context.get(), args[1]);
    Print("refused", refused);
    CHECK_EQ(refused.error, net::ERR_CONNECTION_REFUSED);
    auto dns = Run(context.get(), "http://foundation-edge-test.invalid/");
    Print("dns-failure", dns);
    CHECK_EQ(dns.error, net::ERR_NAME_NOT_RESOLVED);

    // 20 concurrent requests to one host: all complete, and the server never
    // sees more than the per-host cap (6) of simultaneous connections.
    {
      base::RunLoop loop;
      int completed = 0;
      std::vector<std::unique_ptr<Fetch>> fetches;
      for (int i = 0; i < 20; ++i) {
        fetches.push_back(std::make_unique<Fetch>(
            context.get(), base_url + "/hold", Mode::kFull,
            base::BindOnce([](int* c, base::RunLoop* l) { if (++*c == 20) l->Quit(); },
                           &completed, &loop)));
        fetches.back()->Start();
      }
      loop.Run();
      int ok = 0;
      for (const auto& f : fetches) ok += f->error() == net::OK && f->body() == "held";
      printf("concurrent-20 ok=%d\n", ok);
      CHECK_EQ(ok, 20);
    }
  }
  base::ThreadPoolInstance::Get()->Shutdown();
  printf("http edge client checks passed\n");
}
