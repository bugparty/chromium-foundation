Chromium Foundation library documentation {#mainpage}
=====================================================

This is the consumer documentation for Chromium Foundation: Chromium’s
`base`, `net`, `url` and `crypto` libraries, plus a small `foundation`
overlay, packaged so a Linux x86-64 or arm64 program can link them without
building Chrome.

Your code includes Chromium headers and calls those C++ APIs. There is no
stable ABI and no wrapper that hides Chromium types.

Start here
----------

- @ref getting_started
- @ref runtime
- @ref using_url
- @ref using_net
- @ref using_base
- @ref using_crypto
- @ref using_foundation
- @ref library_api

The HTML class and file lists are generated from the packaged public
headers. Chromium’s own `//` comments are converted so they appear as API
descriptions. Read a header’s comments together with the matching guide:
the comments describe the type, and the guides describe Foundation’s
required process setup, limits and unvalidated paths.

What this library provides
--------------------------

| Library | Role |
| --- | --- |
| `foundation` | Process setup that Chromium normally does inside Chrome: `foundation::InitializeAllocator()`, and the Linux helper `foundation::RunProcess`. |
| `base` | Tasks, threads, files, JSON, command line, time, callbacks. |
| `url` | `GURL` parsing and canonicalization, including IDN when ICU is linked. |
| `net` | HTTP, HTTPS, TLS, HTTP/2, streaming reads through `net::URLRequest`. |
| `crypto` | Hashing and other primitives backed by BoringSSL. Prefer `crypto/hash.h`. |

ICU is linked with its data. `net` uses it for legacy charsets such as GBK.

Limits
------

This is a frozen Chromium 154 snapshot, Linux x86-64 and arm64 only, built
on x86-64. HTTP/3 is
present in the build but unvalidated. Certificate revocation is not
checked online. See the repository documents on security, networking and
process limits.
