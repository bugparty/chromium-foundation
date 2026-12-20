# Architecture and GN consumer integration

Consumer guides for URLs, HTTP, Base and process setup are indexed in [README.md](README.md). Generate the header API reference with `tools/gen-docs.py`.


Chromium Foundation is a pinned Chromium source tree plus a small `//foundation` GN overlay and a reviewed patch set. Chromium's `//base`, `//net`, `//url`, `//crypto` and transitive third-party targets remain the implementation. The smoke executable demonstrates these targets; it is not a runtime library or an API wrapper. There is no stable binary ABI.

## Add a consumer target

Use the Chromium `src` directory as the GN source root, so the existing `.gn`, `//build`, `//build_overrides`, `//third_party` and generated configuration stay in their expected locations. Prepare it with `tools/bootstrap.sh`; then place the application GN target under that same root (or a GN-visible subdirectory) and declare direct target dependencies:

```gn
executable("my_app") {
  sources = [ "main.cc" ]
  deps = [
    "//base",
    "//crypto",
    "//net",
    "//url",
  ]
}
```

Generate the app with the same pinned Clang, GN, sysroot, GN arguments and source revision used by `tools/build.sh`. Add `"//my_app"` to the `root_extra_deps` list passed to GN so the root `gn_all` target includes it. Do not copy Chromium headers or compile them outside GN's generated configuration. Avoid independently updating Chromium, its generated headers, or the Clang/sysroot versions.

A parent GN workspace that is not Chromium cannot simply `import()` this repository as an ordinary third-party library: Chromium GN configuration and toolchain assumptions apply at the source root. The practical integration is to make the Foundation Chromium source tree the GN root and add the consuming target there (or maintain a reproducible overlay that does so). A generic external-workspace import target is not provided.

## Initialize the runtime

The following is the minimum shape used by the smoke target. Keep `AtExitManager` alive until objects using Base singletons are destroyed; initialize the process command line before APIs that inspect it; create the I/O message pump before using I/O watchers; stop the ThreadPool after task-using objects have been destroyed.

```cpp
#include "base/at_exit.h"
#include "base/command_line.h"
#include "base/feature_list.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/thread_pool/thread_pool_instance.h"
#include "net/log/net_log.h"
#include "net/proxy_resolution/configured_proxy_resolution_service.h"
#include "net/url_request/url_request_context_builder.h"

int main(int argc, char** argv) {
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  base::FeatureList::InitInstance("", "");
  base::SingleThreadTaskExecutor io_executor(base::MessagePumpType::IO);
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("my_app");
  {
    net::URLRequestContextBuilder builder;
    builder.set_net_log(net::NetLog::Get());
    builder.set_proxy_resolution_service(
        net::ConfiguredProxyResolutionService::CreateDirect());
    auto context = builder.Build();
    // Keep |context| alive while URLRequests use it.
  }
  base::ThreadPoolInstance::Get()->Shutdown();
}
```

`CreateDirect()` deliberately bypasses proxy resolution for direct requests. Pick a proxy configuration explicitly when the application needs one. Keep the RunLoop and I/O executor alive while asynchronous URLRequests are active, and destroy requests/context before shutting down their task infrastructure. See `src/foundation/foundation_smoke_test.cc` and `src/foundation/tests/http_stream_test.cc` for runnable examples.

## Current limits

The consumer inherits this pinned Chromium revision's GN API, compile flags and security decisions. Browser, Blink, V8 and UI targets are not part of the Foundation executable's dependency graph. The target graph and build/test details are recorded in `STATUS.md`. Do not treat this source integration as a portable binary SDK or a stable ABI.
