# Experimental source extraction

`tools/extract.py` makes a conservative snapshot from an already prepared and verified Foundation source worktree. It removes only generated output/cache directories and the pinned NaïveProxy application directory/target. It retains Chromium's source layout, GN files, toolchain binaries, host tools, and the current broad dependency closure. This is not an aggressive size-reduction pass or a distributable SDK archive.

The source worktree must have validated Debug and Release GN arguments and match the current locked commit, patch set, Foundation overlay, selected restored license metadata and HSTS input. Select it explicitly because old prepared worktrees can predate a maintained patch:

```sh
FOUNDATION_WORKTREE="$PWD/work/foundation-h2-clean" \
  python3 tools/extract.py work/foundation-extracted
python3 work/foundation-extracted/tools/verify-extraction.py
work/foundation-extracted/tools/extracted-build.sh debug
FOUNDATION_WORKTREE="$PWD/work/foundation-extracted" \
  work/foundation-extracted/tools/test.sh debug
work/foundation-extracted/tools/extracted-build.sh release
FOUNDATION_WORKTREE="$PWD/work/foundation-extracted" \
  work/foundation-extracted/tools/test.sh release
```

The extraction manifest records hashes for copied inputs and symlink targets. It detects accidental changes against that local manifest; it is not signed and does not establish provenance against a hostile edit to both files and manifest. `verify-source.py` separately validates tracked patches and selected restored inputs before extraction. Build outputs are excluded from the source snapshot and generated on first build.

## Latest clean-snapshot validation

On the recorded Fedora Linux 44 x86-64 host (24 logical CPUs), the current snapshot contained 35,179 manifest entries and included the Chromium and NaïveProxy license texts. Empty-output Debug and Release builds and their full local test suites both passed. `/usr/bin/time -v` reported 1:54.28 Debug and 1:54.91 Release. The Debug output directory was 1.4 GiB; Release was 187 MiB. The Release `foundation_smoke_test` was 15,264,416 bytes as built (not stripped). The complete snapshot plus both build outputs occupied 2.1 GiB. These measurements are host-specific.

The deterministic fixtures passed direct HTTP, HTTP/2 ALPN, HTTPS certificate rejection/explicit trust, JSON POST, chunked incremental SSE, concurrent/reused connections, cancellation/deadline, base I/O/watchers and process tests. This does not validate public CA trust on a machine with a populated system trust store, arbitrary descendant containment, HTTP/3, or omitted test cases. Chromium logged that no system CA certificates were found while running the local certificate fixture; its self-signed certificate was rejected without explicit trust and accepted with explicit trust as expected.

Extraction is an engineering checkpoint only. Host system headers and libraries remain unpinned, the notice inventory is incomplete, and Chromium's pinned HSTS preload data is stale. See [security](security.md), [build](build.md), and [upstream patches](upstream-patches.md).
