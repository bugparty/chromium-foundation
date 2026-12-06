# Status

Project is at phase 0. No foundation implementation or successful baseline build has yet been established.

- Initial reference checkout: `references/naiveproxy` at master, deliberately preserved.
- Candidate release: v154.0.8037.49-5, commit d04efe1ea4477c2db24a7d0e2f068b3bee931e45, verified against the remote tag and GitHub release.
- Host: Fedora Linux 44, Linux x86-64, 24 logical CPUs; initial available workspace space approximately 137 GiB.
- Upstream `src/build.sh` uses GN/Ninja, Clang, system libraries by default, and builds `naive`. It sets `disable_file_support=true`, `use_nss_certs=false`, `enable_backup_ref_ptr_support=false` and `enable_dangling_raw_ptr_checks=false`; their suitability for Foundation is unresolved.
- Upstream `tools/import-upstream.sh` rewrites history and deletes `src`; it must not be used as the update mechanism here.
- Source archive checksum, fully pinned host sysroot/dependencies, baseline build, tests, patch inventory and measurements: pending.
- `FilePathWatcher`'s common implementation is gated on `use_blink` in `src/base/BUILD.gn`; enabling its Linux implementation independently requires investigation and a clean build, rather than assuming the source listing makes it usable.
- The pinned upstream `80305a0dcc` commit explicitly says forced tunneling breaks ordinary HTTP client sockets through HTTP/1 proxies; a later commit also changes this code. No changes have yet been made.
