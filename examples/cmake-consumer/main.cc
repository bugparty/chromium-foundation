// Minimal external consumer of Foundation: fetch a URL with Chromium's network stack
// and print the status. Built by CMake against the packaged static library.
#include <cstdio>
#include <memory>
#include <string>

#include "base/at_exit.h"
#include "base/command_line.h"
#include "base/feature_list.h"
#include "base/run_loop.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/thread_pool/thread_pool_instance.h"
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

class Fetch final : public net::URLRequest::Delegate {
 public:
  Fetch(net::URLRequestContext* ctx, const std::string& url, base::OnceClosure done)
      : done_(std::move(done)),
        buffer_(base::MakeRefCounted<net::IOBufferWithSize>(16 * 1024)),
        request_(ctx->CreateRequest(GURL(url), net::DEFAULT_PRIORITY, this,
                                    net::DefineNetworkTrafficAnnotation("cmake_consumer", ""),
                                    net::handles::kInvalidNetworkHandle)) {}
  void Start() { request_->Start(); }
  void OnResponseStarted(net::URLRequest* r, int error) override {
    status_ = error == net::OK ? r->GetResponseCode() : error;
    if (error != net::OK) return Finish();
    Read(r);
  }
  void OnReadCompleted(net::URLRequest* r, int n) override {
    if (Consume(n)) Read(r);
  }
  int status() const { return status_; }
  size_t bytes() const { return bytes_; }

 private:
  void Finish() { if (done_) std::move(done_).Run(); }
  bool Consume(int n) {
    if (n <= 0) { Finish(); return false; }
    bytes_ += n;
    return true;
  }
  void Read(net::URLRequest* r) {
    for (;;) {
      int n = r->Read(buffer_.get(), 16 * 1024);
      if (n == net::ERR_IO_PENDING) return;
      if (!Consume(n)) return;
    }
  }
  base::OnceClosure done_;
  scoped_refptr<net::IOBufferWithSize> buffer_;
  std::unique_ptr<net::URLRequest> request_;
  int status_ = 0;
  size_t bytes_ = 0;
};

}  // namespace

int main(int argc, char** argv) {
  foundation::InitializeAllocator();  // must be first: turns BackupRefPtr on
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  const auto& args = base::CommandLine::ForCurrentProcess()->GetArgs();
  if (args.empty()) {
    fprintf(stderr, "usage: %s URL\n", argv[0]);
    return 2;
  }
  base::FeatureList::InitInstance("", "");
  base::SingleThreadTaskExecutor executor(base::MessagePumpType::IO);
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("consumer");
  int status = 0;
  size_t bytes = 0;
  {
    net::URLRequestContextBuilder builder;
    builder.set_proxy_resolution_service(net::ConfiguredProxyResolutionService::CreateDirect());
    builder.DisableHttpCache();
    auto ctx = builder.Build();
    base::RunLoop loop;
    Fetch fetch(ctx.get(), args[0], loop.QuitClosure());
    fetch.Start();
    loop.Run();
    status = fetch.status();
    bytes = fetch.bytes();
  }
  base::ThreadPoolInstance::Get()->Shutdown();
  printf("status=%d bytes=%zu brp=%d\n", status, bytes, foundation::BackupRefPtrActive());
  return status == 200 ? 0 : 1;
}
