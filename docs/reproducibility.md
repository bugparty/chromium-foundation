# Reproducibility evidence

Run `tools/verify-pins.py` (network needed unless `--offline`; the Chromium archive and a prepared worktree are expected under `work/`). On 2026-12-06 every check passed on the Fedora 44 host.

## Where each pin comes from

| Pin in `UPSTREAM.lock` | Class | What was compared |
|---|---|---|
| Clang archive SHA-256 | Authoritative upstream digest | Same value as in the pinned NaïveProxy commit's `DEPS` |
| GN revision | Authoritative | `gn_version` in the same `DEPS` |
| Sysroot SHA-256 | Authoritative | `sysroots.json` in the source tree (Chromium's own record) |
| Chromium git commit | Authoritative | The Chromium release tag on Gitiles |
| Chromium archive MD5 | Authoritative but weak | Google Storage object metadata. MD5 only, no signature |
| Chromium archive SHA-256 | Local | Computed once from the downloaded file; detects later change only |
| GN archive SHA-256 | Local | Re-downloaded from CIPD and recomputed; CIPD offers no digest here |
| HSTS preload JSON SHA-256 | Local | Recomputed from the extracted file when it is present |
| Clang and GN license SHA-256 | Local | Recomputed from the committed files; the texts come from exact-revision Gitiles URLs |

"Local" means the digest proves the bytes are unchanged since someone downloaded them, not that they are the bytes upstream intended. `verify-pins.py` prints that class on every line.

## Host prerequisites (not pinned)

The scripts need `git curl sha256sum tar unzip python3 ninja pkg-config diff base64` (bootstrap), plus `openssl` and `timeout` (tests) and optionally `ccache`. None of these are version-pinned or hash-checked, and `ninja` came from a conda environment on the recorded host. The versions seen are printed at the end of `verify-pins.py`: Fedora 44, kernel 7.2.11, glibc 2.43, Python 3.13.12, git 2.56.1, curl 8.18.0, OpenSSL 3.6.2, ninja 1.13.0, GNU tar 1.35, UnZip 6.00, pkg-config 2.5.1, ccache 4.12.3. The built binaries link against the pinned Debian Bullseye sysroot's glibc (2.31) but run against whatever glibc is on the machine; the extracted-snapshot builds that use `use_sysroot=false` compile against host headers. Neither independent builds on a second host nor bit-for-bit output comparison has been done, so builds are not shown to be reproducible.

## Known gaps

- Chromium's source archive has no signature; MD5 is the only published digest.
- GN is trusted from CIPD at a pinned revision without an upstream hash.
- Host tool versions above are observations, not requirements.
- No second-host or repeated-build comparison of binary output exists.
