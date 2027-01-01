# License review worksheet (engineering evidence, not legal advice)

Status 2026-12-06: the engineering evidence below is gathered. **No lawyer or other qualified human has reviewed it**, so `THIRD_PARTY_NOTICES` keeps its "review draft" label and the P0 item "Human/legal review" stays open. The questions in the last section are the ones that need a decision.

## What was established

- **Notice bundle.** `tools/generate-third-party-notices.py` builds `THIRD_PARTY_NOTICES` from the 36 `README.chromium` records and 44 license paths in the retained source (38 distinct texts, including Chromium, NaïveProxy, Clang and GN). It lists some components that may not be compiled into Foundation binaries (for example Darwin, Android and Windows-certificate code). Over-inclusion is safe but unchecked: nobody compared the list with the link closure.
- **What enters a binary from the Debian sysroot.** `-Wl,--trace` of all eight executables in `work/foundation-extracted-sysroot` (Release, `use_sysroot=true`) shows the same 15 inputs each: `ld-linux-x86-64.so.2`, `libc.so.6`, `libm.so.6`, `libmvec.so.1`, `libgcc_s.so.1`, `libdl`, `libpthread`, `libresolv`, `librt` (shared, resolved on the host at run time) and `crti.o`, `crtn.o`, `Scrt1.o`, `libc_nonshared.a`, `crtbeginS.o`, `crtendS.o` (copied into the executable). These belong to glibc 2.31-13+deb11u5 and gcc-10 10.2.1-6. The four newer test programs were not traced separately.
- **Copyright data for the sysroot.** Debian's `debian/copyright` for glibc and gcc-10 is in `licenses/debian-sysroot/` and embedded in `THIRD_PARTY_NOTICES`. `tools/fetch-sysroot-copyrights.py` fetched copyright files for 262 of the sysroot's 265 source packages into `licenses/debian-sysroot/packages/` (digests in `index.tsv`). Three are missing: `libpthread-stubs`, `libxcb` (their copyright is assembled at build time from upstream `COPYING` and `debian/copyright.debian`) and `libxcrypt`. None of the three is linked.
- **What the license texts say.** The glibc file is LGPL-2.1-or-later with per-file exceptions. The gcc-10 file puts libgcc and the other runtime libraries under GPL-3.0-or-later with the GCC Runtime Library Exception 3.1 (text included in that file).
- **Distribution forms.** The extracted snapshot contains the entire 640-package sysroot (215 MB) as a build input; the built executables contain only the pieces above.

## Distribution policy (owner decision, 2026-12-06)

The project distributes **source only**, no built binaries. Questions 1 and 2 concern shipped executables, so they do not apply while that holds; they must be answered before any binary is distributed. The owner also answered question 1 as "sufficient" (everything is open source). These are owner decisions, not legal opinions.

Question 2: not applicable while distribution is source-only (see above); no owner answer is needed until binaries are released.

Question 3 decision (owner, 2026-12-06): option A. The distributed snapshot will not contain the Debian sysroot; it is a build-time input (pinned headers and libraries, not needed at run time) and is fetched from Chromium storage by digest at bootstrap. **Implemented 2026-12-06:** `tools/extract.py` excludes `src/build/linux/debian_bullseye_amd64-sysroot` (and ignores it in the manifest); `tools/extracted-build.sh` downloads it by the digest in `UPSTREAM.lock` on first build. A fresh snapshot verified 35,479 entries, built Release with the downloaded sysroot, passed `tools/test.sh release`, and still verified afterwards. Debug was not re-run on this snapshot.

## Prebuilt package decision (owner, 2026-12-06)

The owner decided to publish a prebuilt static-library package (`tools/make-package.py`) in addition to the source snapshot, which is binary distribution. Engineering findings for that package (not legal advice):

- `libfoundation_lib.a`, `libc++.a` and `libc++abi.a` contain no glibc, `libgcc` or crt objects (checked with `llvm-ar t`), and the package does not contain the Debian sysroot or the compiler. Questions 1 and 2 are about parts that enter an executable at link time; here the consumer's own link pulls them from the sysroot it downloads itself, so the package does not redistribute them.
- Question 5 for BoringSSL: see the re-examination under question 5 (Apache-2.0; ship the notices). The package includes `THIRD_PARTY_NOTICES`, `LICENSE` and `NAIVEPROXY-LICENSE` at its top level.
- Not done: the other components were not checked one by one for binary-distribution terms, and no lawyer reviewed anything. `THIRD_PARTY_NOTICES` still carries its "REVIEW DRAFT" heading; the owner can remove it when satisfied.

## arm64 package (2026-12-31)

From v0.3.0 the release also publishes an aarch64 package, on the same terms as the x86-64 one: three static libraries, headers and notices, with no sysroot and no compiler. `llvm-ar t` on its Release and Debug archives found no glibc, `libgcc` or crt objects. A `-Wl,--trace` of the arm64 Release `foundation_smoke_test` shows glibc 2.31-13+deb11u5 and gcc-10 10.2.1-6, the same versions as amd64, with one difference: objects from `libgcc.a` are also copied into the executable (GPL-3.0-or-later with the GCC Runtime Library Exception; the gcc-10 copyright file already in `THIRD_PARTY_NOTICES` covers that source package). The notices' sysroot section describes the amd64 trace only and was not changed. No human has reviewed this.

## Questions for counsel

1. Binaries link the glibc shared libraries dynamically (replaceable on the host) but statically include `Scrt1.o`, `crti.o`, `crtn.o` and `libc_nonshared.a`. Is shipping them without the glibc source, and with only Debian's copyright file, enough under LGPL-2.1+? The embedded copyright file does not discuss these start-up files.
   **Answer (project owner, 2026-12-06): sufficient.** The owner's reasoning is that everything involved is open source. This is the owner's decision, not a legal opinion.
2. `crtbeginS.o`, `crtendS.o` and `libgcc_s.so.1` come from GCC but the program is compiled by Clang. Does the GCC Runtime Library Exception 3.1 cover that ("Eligible Compilation Process"), or must the GPL-3.0 terms be met?
3. If the extracted snapshot, with its 640-package sysroot, is ever redistributed, what is required for the packages not linked into binaries (source offers for GPL parts, the three missing copyright files)? The alternative recorded in the project plan is to not redistribute the sysroot and fetch it from Chromium storage at bootstrap.
4. Which of the 36 listed components are actually compiled into which artifact, and does the notice file need to be trimmed or split per artifact?
   **Answer (owner, 2026-12-06): keep as is** (notices are not trimmed). Related owner question: can Android support be trimmed? Android components are not compiled into Linux builds, so their notices could be dropped by generating `THIRD_PARTY_NOTICES` from the Linux link closure; source files are not removed (see the size breakdown in `docs/measurements.md`).
5. Is the BoringSSL notice set complete for binary redistribution?
   **Answer (owner, 2026-12-06): not considered; binaries are not distributed.** Must be answered before any binary release.
   **Re-examined 2026-12-06 against the shipped tree (engineering finding, not legal advice):** the original wording of this question assumed the old OpenSSL/SSLeay/ISC licence mix. That does not match this revision (`ac39ea68`). `third_party/boringssl/src/LICENSE` is Apache-2.0, plus a note that the Go-licensed TLS test code is not part of the compiled library; the fiat-crypto sub-directory is Apache-2.0 as well. No source file credits Eric Young; 336 files carry "The OpenSSL Project Authors ... Licensed under the Apache License". There is no `NOTICE` file in the retained source (outside the compiler), so Apache-2.0's NOTICE-propagation clause has nothing to propagate. Both LICENSE files are embedded in `THIRD_PARTY_NOTICES` (lines for `third_party/boringssl/src/LICENSE` and `.../fiat/LICENSE`). What remains for a binary release is the generic Apache-2.0 requirement to ship the licence text and keep copyright notices with the binary, which the bundled notices file would do. This applies to the other 35 components too and was not checked per component.

## How to refresh

`python3 tools/fetch-sysroot-copyrights.py SYSROOT licenses/debian-sysroot/packages`, then `python3 tools/generate-third-party-notices.py SRC_TREE THIRD_PARTY_NOTICES`.
