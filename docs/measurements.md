# Measurements (experimental Linux host)

Host: Fedora Linux 44 x86-64, Intel Core Ultra 7 270K Plus, 24 logical CPUs. These numbers are local observations, not comparative performance claims. Configuration: non-official Release, component build disabled, PGO disabled, host libraries unpinned, pinned Chromium/NaïveProxy and Clang described in `UPSTREAM.lock`.

For `work/foundation-h2-clean/src/out/Release/foundation_smoke_test`, a copy was stripped with the pinned `llvm-strip --strip-all`: original 15,264,368 bytes, stripped copy 11,148,280 bytes. The original was not modified.

Twenty sequential invocations were timed around `/usr/bin/time` plus process startup and normal shutdown. Median elapsed time was 8.27 ms (minimum 7.66 ms, maximum 16.94 ms); median maximum resident set was 9,872 KiB (range 9,580–10,360 KiB). This includes wrapper overhead and is peak process RSS, not idle resident memory. A no-change `ninja -C out/Release foundation_smoke_test` run reported no work and took 0.27 seconds. These are not isolated benchmarks, and background compilation and host load were not controlled.

Clean-build timings and directory sizes from separate worktrees are recorded in `STATUS.md`. Idle RSS, concurrent-request memory, streaming throughput and source/download size breakdown remain unmeasured.
