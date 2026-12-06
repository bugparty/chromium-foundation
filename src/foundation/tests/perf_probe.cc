// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

// Measurement helper, not a correctness test. Modes (first argument):
//   idle SECONDS            create a request context, idle, print RSS
//   requests URL N CONC     N GETs with CONC in flight, print rate and peak RSS
//   download URL            read one large body, print MiB/s and peak RSS
// Prints "key=value" lines. RSS values come from /proc/self/status (kB).

#include <algorithm>
#include <cstdio>
#include <fstream>
#include <memory>
#include <string>
#include <vector>

#include "base/at_exit.h"
#include "base/check.h"
#include "base/command_line.h"
#include "base/feature_list.h"
#include "base/functional/bind.h"
#include "base/run_loop.h"
#include "base/strings/string_number_conversions.h"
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

long StatusKb(const char* key) {
  std::ifstream f("/proc/self/status");
  std::string line;
  while (std::getline(f, line)) {
    if (line.rfind(key, 0) == 0) return std::atol(line.c_str() + std::string(key).size() + 1);
  }
  return -1;
}

class Fetch final : public net::URLRequest::Delegate {
 public:
  Fetch(net::URLRequestContext* ctx, const std::string& url, std::function<void(Fetch*)> done)
      : done_(std::move(done)), buffer_(base::MakeRefCounted<net::IOBufferWithSize>(64 * 1024)),
        request_(ctx->CreateRequest(GURL(url), net::DEFAULT_PRIORITY, this,
                                    net::DefineNetworkTrafficAnnotation("foundation_perf", ""),
                                    net::handles::kInvalidNetworkHandle)) {}
  void Start() { request_->Start(); }
  void OnResponseStarted(net::URLRequest* r, int error) override {
    if (error != net::OK || r->GetResponseCode() != 200) return Finish(false);
    Read(r);
  }
  void OnReadCompleted(net::URLRequest* r, int n) override { if (Consume(n)) Read(r); }
  size_t bytes() const { return bytes_; }
  bool ok() const { return ok_; }
  bool done() const { return finished_; }

 private:
  void Finish(bool ok) { if (finished_) return; finished_ = true; ok_ = ok; done_(this); }
  bool Consume(int n) {
    if (n < 0) { Finish(false); return false; }
    if (n == 0) { Finish(true); return false; }
    bytes_ += n;
    return true;
  }
  void Read(net::URLRequest* r) {
    for (;;) {
      int n = r->Read(buffer_.get(), 64 * 1024);
      if (n == net::ERR_IO_PENDING) return;
      if (!Consume(n)) return;
    }
  }
  std::function<void(Fetch*)> done_;
  scoped_refptr<net::IOBufferWithSize> buffer_;
  std::unique_ptr<net::URLRequest> request_;
  size_t bytes_ = 0;
  bool ok_ = false, finished_ = false;
};

}  // namespace

int main(int argc, char** argv) {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  const auto& args = base::CommandLine::ForCurrentProcess()->GetArgs();
  CHECK(!args.empty());
  base::FeatureList::InitInstance("", "");
  base::SingleThreadTaskExecutor executor(base::MessagePumpType::IO);
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("perf");
  {
    net::URLRequestContextBuilder builder;
    builder.set_proxy_resolution_service(net::ConfiguredProxyResolutionService::CreateDirect());
    builder.DisableHttpCache();
    auto ctx = builder.Build();
    if (args[0] == "idle") {
      int secs = 0;
      CHECK(base::StringToInt(args[1], &secs));
      base::RunLoop loop;
      base::SingleThreadTaskRunner::GetCurrentDefault()->PostDelayedTask(
          FROM_HERE, loop.QuitClosure(), base::Seconds(secs));
      loop.Run();
      printf("rss_kb=%ld\nhwm_kb=%ld\nthreads=%ld\n", StatusKb("VmRSS:"), StatusKb("VmHWM:"),
             StatusKb("Threads:"));
    } else if (args[0] == "requests") {
      int total = 0, conc = 0;
      CHECK(base::StringToInt(args[2], &total) && base::StringToInt(args[3], &conc));
      base::RunLoop loop;
      int started = 0, finished = 0, failed = 0;
      size_t total_bytes = 0;
      std::vector<std::unique_ptr<Fetch>> live;
      std::function<void()> launch;
      std::function<void(Fetch*)> on_done = [&](Fetch* f) {
        ++finished;
        failed += !f->ok();
        total_bytes += f->bytes();
        // Free earlier finished requests (not f, which is still running its callback)
        // so the measured RSS reflects the in-flight set, not every request made.
        live.erase(std::remove_if(live.begin(), live.end(),
                                  [&](const std::unique_ptr<Fetch>& x) { return x.get() != f && x->done(); }),
                   live.end());
        if (started < total) launch();
        else if (finished == total) loop.Quit();
      };
      launch = [&]() {
        ++started;
        live.push_back(std::make_unique<Fetch>(ctx.get(), args[1], on_done));
        live.back()->Start();
      };
      auto t0 = base::TimeTicks::Now();
      for (int i = 0; i < conc && started < total; ++i) launch();
      loop.Run();
      double secs = (base::TimeTicks::Now() - t0).InSecondsF();
      printf("requests=%d\nfailed=%d\nbytes=%zu\nseconds=%.3f\nreq_per_s=%.1f\nhwm_kb=%ld\nrss_kb=%ld\n",
             total, failed, total_bytes, secs, total / secs, StatusKb("VmHWM:"), StatusKb("VmRSS:"));
    } else if (args[0] == "download") {
      base::RunLoop loop;
      auto t0 = base::TimeTicks::Now();
      Fetch f(ctx.get(), args[1], [&](Fetch*) { loop.Quit(); });
      f.Start();
      loop.Run();
      double secs = (base::TimeTicks::Now() - t0).InSecondsF();
      printf("ok=%d\nbytes=%zu\nseconds=%.3f\nmib_per_s=%.1f\nhwm_kb=%ld\n", f.ok(), f.bytes(), secs,
             f.bytes() / 1048576.0 / secs, StatusKb("VmHWM:"));
    }
  }
  base::ThreadPoolInstance::Get()->Shutdown();
}
