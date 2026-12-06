# Measurements (experimental Linux host)

Host: Fedora Linux 44 x86-64, Intel Core Ultra 7 270K Plus, 24 logical CPUs. These numbers are local observations, not comparative performance claims. Configuration: non-official Release, component build disabled, PGO disabled, host libraries unpinned, pinned Chromium/NaïveProxy and Clang described in `UPSTREAM.lock`.

For `work/foundation-h2-clean/src/out/Release/foundation_smoke_test`, a copy was stripped with the pinned `llvm-strip --strip-all`: original 15,264,368 bytes, stripped copy 11,148,280 bytes. The original was not modified.

Twenty sequential invocations were timed around `/usr/bin/time` plus process startup and normal shutdown. Median elapsed time was 8.27 ms (minimum 7.66 ms, maximum 16.94 ms); median maximum resident set was 9,872 KiB (range 9,580–10,360 KiB). This includes wrapper overhead and is peak process RSS, not idle resident memory. A no-change `ninja -C out/Release foundation_smoke_test` run reported no work and took 0.27 seconds. These are not isolated benchmarks, and background compilation and host load were not controlled.

Clean-build timings and directory sizes from separate worktrees are recorded in `STATUS.md`. Idle RSS, concurrent-request memory and streaming throughput are measured in the "Runtime measurements" section below; the source/download size breakdown remains unmeasured.


## Runtime measurements (2026-12-06)

Produced by `tools/measure.py BUILD_DIR` with the `perf_probe` helper (`//foundation:perf_probe`, not part of the default `build.sh` target list). Build: Release, `use_sysroot=true`, BackupRefPtr on with `foundation::InitializeAllocator()`, `symbol_level=0`, no ccache, in `work/foundation-extracted-sysroot/src/out/Measure` (hand-copied current overlay, not a fresh extraction). One host, one session.

Host: Fedora Linux 44 (Workstation Edition), kernel 7.2.11-200.fc44.x86_64, 24 logical CPUs (Intel(R) Core(TM) Ultra 7 270K Plus), governor powersave
Compiler: clang version 24.0.0git (https://chromium.googlesource.com/a/external/github.com/llvm/llvm-project 9fca3cf47d011a0af295d4252d70f16f8693d6a2)
Build dir: work/foundation-extracted-sysroot/src/out/Measure (is_debug/symbol_level/sysroot/BRP: [(is_debug, false, symbol_level, 0, use_sysroot, true, enable_backup_ref_ptr_support, true)])
Git HEAD of project: f202ce4; loopback HTTP via Python 3.13.12 server

| Measurement | Result |
|---|---|
| `foundation_smoke_test` size | 15,458,744 B as built; 11,308,664 B stripped (`llvm-strip`) |
| `perf_probe` size | 15,480,096 B as built; 11,324,856 B stripped (`llvm-strip`) |
| Startup to exit, `foundation_smoke_test` (100 runs, warm cache) | min 6.9 ms, median 7.3 ms, p95 7.8 ms |
| Idle RSS after creating a request context (5 runs) | median 9.7 MiB (HWM 9.7 MiB, 4 threads) |
| 2000 x 1 KiB GET, 1 in flight (3 runs) | median 14660 req/s; peak RSS median 10.3 MiB |
| 2000 x 1 KiB GET, 10 in flight (3 runs) | median 41565 req/s; peak RSS median 10.6 MiB |
| 2000 x 1 KiB GET, 50 in flight (3 runs) | median 43052 req/s; peak RSS median 10.7 MiB |
| Stream one 512 MiB body (5 runs) | median 11784 MiB/s (min 9086); peak RSS median 10.4 MiB |

How to read these:

- The CPU governor was `powersave`; numbers were not taken on a tuned machine and vary run to run (stream throughput ranged 8,734 to 11,784 MiB/s across runs).
- The server is a Python threaded loopback server, so request rates and throughput mix client and server work. They compare Foundation builds on this host; they say nothing about real network performance, TLS cost or HTTP/2.
- Peak RSS stays near 10 MiB while streaming 512 MiB, so the client does not buffer whole bodies in this probe. Each request reads into a 64 KiB buffer and discards it.
- Startup is process start to exit of `foundation_smoke_test` (creates a request context and exits) with a warm page cache; cold start was not measured.
- Every request is checked for completion and exact byte count; failures abort the run. A first version of the harness measured about 24 requests/s because the server wrote headers and body in two small writes and hit a Nagle/delayed-ACK stall; that was a harness bug and is fixed.
- Not measured: Debug builds, TLS or HTTP/2 load, many hosts/connections, memory under sustained load over time, the ccache-built or ASan binaries.
