HTTP and TLS {#using_net}
============

Foundation exposes Chromium’s network stack. The validated client path
is `net::URLRequest` with a `net::URLRequestContext` built by
`net::URLRequestContextBuilder`. Complete @ref runtime first, including
an I/O `base::SingleThreadTaskExecutor`.

Context
-------

```cpp
net::URLRequestContextBuilder builder;
builder.set_net_log(net::NetLog::Get());
builder.set_proxy_resolution_service(
    net::ConfiguredProxyResolutionService::CreateDirect());
builder.DisableHttpCache();
std::unique_ptr<net::URLRequestContext> context = builder.Build();
```

`CreateDirect()` skips proxy resolution. Keep `context` alive until every
request that uses it is destroyed.

Request
-------

Create a request with `URLRequestContext::CreateRequest`, passing a
`net::URLRequest::Delegate`, priority, a traffic annotation and a
network handle. The consumer example in
`examples/cmake-consumer/main.cc` is a complete GET that reads the body
as it arrives:

- `Start()` begins the request.
- `OnResponseStarted` reports success or a `net::ERR_*` code.
  `GetResponseCode()` is the HTTP status when the start succeeded.
- `Read()` returns the byte count, `0` at end of body, or
  `net::ERR_IO_PENDING`. On pending, wait for `OnReadCompleted`.
- `Cancel()` aborts the request. A delegate can still see
  `net::ERR_ABORTED`.

Reads are incremental. A local fixture checks that a chunked body can be
observed before the connection closes. That is a byte-stream test, not a
built-in SSE parser.

There is no built-in request deadline. Schedule your own delayed task
and `Cancel()` if you need a timeout.

TLS
---

Certificate verification stays on. On Linux, Chromium’s trust store
reads system bundle locations and honors `SSL_CERT_FILE` and
`SSL_CERT_DIR`. If the host has no usable roots, verification fails
closed. Public-CA checks on the recorded Fedora host accepted
`example.com` and rejected several badssl.com failure cases. Online
revocation is not performed: `revoked.badssl.com` was accepted.

HTTP/2 was validated with a local TLS server (ALPN `h2`, one stream and
several streams on one connection). HTTP/3 and QUIC code is in the
build; no HTTP/3 connection has been tested. Do not assume HTTP/3 works.

See `docs/networking.md` and `docs/security.md` for the recorded
validation boundaries.
