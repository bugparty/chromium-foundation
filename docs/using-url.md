URLs {#using_url}
====

`GURL` is Chromium’s parsed, canonicalized URL. Include `url/gurl.h`.

```cpp
#include "url/gurl.h"

GURL url("https://EXAMPLE.com:443/a?b=c");
if (!url.is_valid())
  return;
// spec() asserts if the URL is invalid.
std::string canonical = url.spec();  // https://example.com/a?b=c
```

A valid `GURL` is UTF-8. Non-ASCII input is UTF-8 encoded and
percent-escaped. The default constructor and a failed parse produce an
invalid URL; test with `is_valid()`.

Existence is not the same as being non-empty. `http://www.google.com/?`
has a query, so `has_query()` is true and `query()` is empty.

Prefer `ReplaceComponents` over string edits when you change part of a
URL. String concatenation can turn a path `#` into a fragment.

Internationalized host names need ICU, which Foundation links in. After
ICU was restored, IDN hosts parse as valid URLs. See `docs/build.md`.

Related types live under `url/`, including `url/origin.h` and the
canonicalization helpers in `url/url_canon.h`. Read those headers for
the exact contracts.
