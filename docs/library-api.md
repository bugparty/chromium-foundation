Generate the API reference {#library_api}
==========================

Chromium documents public C++ APIs with comments in the headers. This
repository compiles those comments, plus the Markdown guides, with
Doxygen.

Requirements
------------

- Doxygen 1.9 or later (`doxygen` on `PATH`)
- Public headers from one of:
  - a Foundation prebuilt package (`include/` and `include-Release/` or
    `include-Debug/`)
  - a prepared work tree with generated headers under `src/out/`

Build
-----

```sh
python3 tools/gen-docs.py
# or:
python3 tools/gen-docs.py --package /path/to/foundation-prebuilt
python3 tools/gen-docs.py --worktree /path/to/worktree
```

The generator writes HTML to `docs/html/`. Open `docs/html/index.html`.
That directory is generated output and is not committed.

What is included
----------------

- Markdown guides under `docs/` that describe how to consume the library
- Non-test headers from `foundation/`, `base/`, `net/`, `url/` and
  `crypto/`
- Generated buildflag headers needed to parse those files

Test headers, protobuf output, Windows/macOS/Android/iOS files and the
bulk of `third_party/` are omitted from the class list. Third-party
headers remain on the include path so types such as BoringSSL can
resolve.

Chromium’s `//` comments are rewritten to Doxygen `//!` comments by
`tools/doxygen-chromium-filter.py`. License banners and TODOs stay as
ordinary comments.

Chromium’s own documentation for a full checkout is Markdown, previewed
with `tools/md_browser`. This repository does not ship that Chromium
tool. The guides here follow the same Markdown style and can be read as
plain files.
