Cryptography {#using_crypto}
============

`crypto` wraps BoringSSL. New hashing code should use `crypto/hash.h`:

```cpp
#include "crypto/hash.h"

std::array<uint8_t, crypto::hash::kSha256Size> digest =
    crypto::hash::Sha256("abc");
```

`crypto::hash::Sha256` and `Sha512` accept a `base::span<const uint8_t>`
or a `std::string_view`. `crypto::hash::Hash` takes a
`crypto::hash::HashKind` when the algorithm is chosen at runtime.
SHA-1 is deprecated.

`crypto/sha2.h` still exists in this snapshot and is marked deprecated
in favour of `crypto/hash.h`.

TLS for HTTPS is handled by `net`, not by calling BoringSSL from
application code. Do not disable certificate verification.

This page is an index of the hashing entry points Foundation’s smoke
program uses. Other `crypto/` headers are in the API reference; follow
each header’s comments.
