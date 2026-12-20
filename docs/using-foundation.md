Foundation overlay {#using_foundation}
==================

The overlay is the only API this repository adds on top of Chromium.

Allocator
---------

`foundation/allocator/foundation_allocator.h`

`foundation::InitializeAllocator()` configures PartitionAlloc-as-malloc
with BackupRefPtr. Call it first in `main()`, at most once, before other
threads start. It traps if BackupRefPtr cannot be enabled. When the
build does not support BackupRefPtr it does nothing and
`BackupRefPtrActive()` returns false.

Linux process helper
--------------------

`foundation/process/run_process_linux.h`

`foundation::RunProcess` is a blocking helper around
`base::LaunchProcess`. Call it on a `MayBlock` sequence. It takes a
`base::CommandLine` and `foundation::ProcessOptions` (working directory,
environment, timeout, termination grace, per-stream output cap) and
returns `foundation::ProcessResult`.

On timeout it signals the launched process group with `SIGTERM`, waits
the grace period, then `SIGKILL`. Descendants that leave that group are
outside this API’s control. This is not a sandbox or a cgroup adapter.
See `docs/process.md`.

Check `launched`, `timed_out`, `exit_code`, `termination_signal`,
`system_error` and the truncation flags. A successful POSIX spawn can
still produce child exit 127 if `exec` fails.
