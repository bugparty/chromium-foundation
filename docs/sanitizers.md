# Sanitizer runs

Host: Fedora Linux 44 x86-64, 24 logical CPUs, Chromium Clang `24.0.0git` (llvm 9fca3cf4). Tree: `work/foundation-extracted-current` (hand-copied Foundation overlay, `use_sysroot=false` as in its Release args), Release-style builds (`is_debug=false is_component_build=false symbol_level=1`), all other arguments from that tree's `out/Release/args.gn`. Reproduce with `tools/sanitizer-check.sh TREE asan|tsan|ubsan`.

| Config | GN argument | Result |
|---|---|---|
| ASan + LSan | `is_asan=true` | All local tests pass with zero reports, `detect_leaks=1`. `brp_probe` is excluded: it deliberately reads a freed slot, which ASan correctly reports as heap-use-after-free. |
| TSan | `is_tsan=true` | All local tests pass, zero reports, `halt_on_error=0`. |
| UBSan (security profile) | `is_ubsan_security=true` (clang `-fsanitize=undefined,function,shift,signed-integer-overflow,vla-bound,vptr`) | All local tests pass, zero reports. |

All three set `enable_backup_ref_ptr_support=false` and `enable_dangling_raw_ptr_checks=false`: PartitionAlloc-as-malloc is off under sanitizers, so BackupRefPtr (see `docs/security.md`) and the sanitizers were not exercised together. "All local tests" means: foundation smoke, base I/O, runtime, process, process edge cases, watcher, HSTS, HTTP streaming/TLS/HTTP2 fixtures, lifecycle and edge fixtures, Structured Headers corpus. The public-CA check was built but not run (needs network). Each test was run once; none of this shows absence of races or UB outside these paths.

## What was needed to build them

- `patches/optional/0001-keep-libcxxabi-exceptions-for-sanitizers.patch`. NaïveProxy's "libc++: Disable exceptions and RTTI" commit builds libc++abi without exception support. Sanitizer builds then fail linking host tools (`protoc`, `cppgen_plugin`) with undefined `__cxa_begin_catch`/`__gxx_personality_v0` (ASan; with `is_ubsan=true`, the `vptr` check needs RTTI). The optional patch keeps the exception-enabled libc++abi when `is_asan`, `is_tsan` or `is_ubsan_security` is set. It is not applied to normal Foundation builds.
- TSan needs `tools/memory/tsan_v2/ignores.txt`, which the reduced tree lacks. It was restored from the Chromium 154.0.8037.49 source archive into the scratch tree only; it is not in the repository's overlay.
- `is_ubsan=true` (all UBSan checks including `vptr` for host tools) failed to link as described above and was not pursued; MSan was not tried.

## Limits

Debug builds were not sanitized. Only the tests above ran; the Foundation process fixtures under TSan/ASan are timing sensitive and have not been repeated. The extraction manifest and `tools/build.sh` do not know about these configurations.
