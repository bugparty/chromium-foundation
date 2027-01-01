#!/usr/bin/env python3
"""Build a relocatable prebuilt Foundation package from one or more built GN output directories.

Usage: tools/make-package.py PACKAGE_DIR CONFIG=GN_OUT_DIR [CONFIG=GN_OUT_DIR ...]

CONFIG is Release or Debug (the name the consumer selects with CMAKE_BUILD_TYPE); GN_OUT_DIR
(e.g. work/snapshot/src/out/Release, or .../out/DebugStatic for Debug) must contain a build
of //foundation:foundation_lib and foundation_smoke_test, made with is_component_build=false.
PACKAGE_DIR must not exist. All GN output directories must come from the same source tree and
target the same CPU (x86-64, or arm64 when args.gn sets target_cpu = "arm64").

Contents: one set of static libraries (full archives) per CONFIG under lib/<CONFIG>/, the
headers (source headers shared in include/, generated headers per config in
include-<CONFIG>/), FoundationConfig.cmake (imported target foundation::foundation, picks
the Debug set when CMAKE_BUILD_TYPE is Debug and Release otherwise),
FoundationToolchain.cmake (downloads the pinned Clang and Debian sysroot by SHA-256), the
project and third-party notices. Consumers must build with that Clang and sysroot; see
docs/build.md.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import foundation_flags

ROOT = Path(__file__).resolve().parent.parent
pkg = Path(sys.argv[1]).resolve()
outs = {}
for arg in sys.argv[2:]:
    name, _, path = arg.partition("=")
    if name not in ("Release", "Debug") or not path or name in outs:
        sys.exit(f"bad or repeated CONFIG=DIR argument: {arg}")
    outs[name] = Path(path).resolve()
if not outs:
    sys.exit(__doc__)
src = next(iter(outs.values())).parent.parent
for o in outs.values():
    if o.parent.parent != src:
        sys.exit("all output directories must belong to the same source tree")

def target_cpu(out):
    args = re.sub(r"#.*", "", (out / "args.gn").read_text())  # GN comments
    values = re.findall(r'\btarget_cpu\s*=\s*"(\w*)"', args)
    return values[-1] if values and values[-1] else "x64"

ARCHES = {
    "x64": {"name": "x86-64", "triple": "x86_64-unknown-linux-gnu",
            "sysroot_key": "linux_sysroot_sha256", "toolchain": ""},
    "arm64": {"name": "arm64", "triple": "aarch64-unknown-linux-gnu",
              "sysroot_key": "linux_sysroot_arm64_sha256",
              "toolchain": "# Cross-compile: the pinned Clang runs on x86-64 and produces arm64 programs.\n"
                           "set(CMAKE_SYSTEM_NAME Linux)\nset(CMAKE_SYSTEM_PROCESSOR aarch64)\n"},
}
cpus = {target_cpu(o) for o in outs.values()}
if len(cpus) != 1 or not cpus <= set(ARCHES):
    sys.exit(f"output directories must all target one of {sorted(ARCHES)}; got {sorted(cpus)}")
arch = ARCHES[cpus.pop()]
ar = src / "third_party/llvm-build/Release+Asserts/bin/llvm-ar"
if pkg.exists():
    sys.exit(f"{pkg} exists; refusing to overwrite")

def lock(key):
    for line in (ROOT / "UPSTREAM.lock").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1]
    sys.exit(f"UPSTREAM.lock has no {key}")

HDR = {".h", ".hpp", ".hh", ".inc", ".inl", ".def", ".tcc", ".ipp"}
count = 0

# Foundation's own code has no RTTI, so a class that derives from one of its polymorphic
# classes cannot be compiled with RTTI (its base has no typeinfo to link). -fno-rtti is
# therefore the default for consumers; set the target property FOUNDATION_RTTI to ON to
# allow RTTI in a target that does not derive from Foundation classes.
RTTI_SWITCH = "$<$<NOT:$<BOOL:$<TARGET_PROPERTY:FOUNDATION_RTTI>>>:-fno-rtti>"

def cm(items):
    return ";".join(items).replace('"', '\\"')

def package_config(name, out):
    """Copies the libraries and generated headers of one configuration; returns its CMake block."""
    global count
    gen = out / "gen"
    flags = foundation_flags.read_flags(out)
    lib = pkg / "lib" / name
    lib.mkdir(parents=True)
    shutil.copy2(out / "obj/foundation/libfoundation_lib.a", lib / "libfoundation_lib.a")
    for libname, rel in (("libc++.a", "obj/buildtools/third_party/libc++/libc++.a"),
                         ("libc++abi.a", "obj/buildtools/third_party/libc++abi/libc++abi.a")):
        thin = out / rel
        members = subprocess.run([str(ar), "t", str(thin)], capture_output=True, text=True, check=True).stdout.split()
        resolved = []
        for m in members:
            for base in (out, src, thin.parent):
                if (base / m).is_file():
                    resolved.append(str((base / m).resolve()))
                    break
            else:
                sys.exit(f"cannot find archive member {m} of {thin}")
        subprocess.run([str(ar), "crs", str(lib / libname), *resolved], check=True)
    for a in lib.glob("*.a"):
        if a.read_bytes()[:8] == b"!<thin>\n":
            sys.exit(f"{a} is a thin archive")
    genroot = pkg / f"include-{name}"
    for dirpath, dirs, files in os.walk(gen):
        rel = Path(dirpath).relative_to(gen)
        for f in files:
            if Path(f).suffix in HDR:
                (genroot / rel).mkdir(parents=True, exist_ok=True)
                shutil.copy2(Path(dirpath) / f, genroot / rel / f)
                count += 1

    def mapped(p):
        try:
            rel = Path(p).relative_to(gen).as_posix()
            return "${_f_root}/include-%s" % name + ("" if rel == "." else "/" + rel)
        except ValueError:
            pass
        try:
            rel = Path(p).relative_to(src).as_posix()
            return "${_f_root}/include" + ("" if rel == "." else "/" + rel)
        except ValueError:
            sys.exit(f"include path outside the tree: {p}")

    inc_dirs = [mapped(p) for p in flags["includes"]]
    options = list(flags["options"]) + ["-isystem" + mapped(p) for p in flags["isystem"]] + [RTTI_SWITCH]
    libs = [f"${{_f_root}}/lib/{name}/libfoundation_lib.a", f"${{_f_root}}/lib/{name}/libc++.a",
            f"${{_f_root}}/lib/{name}/libc++abi.a", *flags["sys_libs"]]
    return f'''  set_target_properties(foundation::foundation PROPERTIES
    INTERFACE_INCLUDE_DIRECTORIES "{cm(inc_dirs)}"
    INTERFACE_COMPILE_DEFINITIONS "{cm(flags["defines"])}"
    INTERFACE_COMPILE_OPTIONS "$<$<COMPILE_LANGUAGE:CXX>:{cm(options)}>"
    INTERFACE_LINK_OPTIONS "{cm(flags["link_opts"])}"
    INTERFACE_LINK_LIBRARIES "{cm(libs)}")'''

blocks = {name: package_config(name, out) for name, out in outs.items()}

# ---- source headers (shared by all configurations) -------------------------
inc = pkg / "include"
SKIP_TOP = {"out", ".git"}
SKIP_PREFIX = ("third_party/llvm-build", "build/linux/debian_bullseye_")
for dirpath, dirs, files in os.walk(src):
    rel = Path(dirpath).relative_to(src).as_posix()
    dirs[:] = [d for d in dirs if not (rel == "." and d in SKIP_TOP)
               and not f"{rel}/{d}".lstrip("./").startswith(SKIP_PREFIX)]
    for f in files:
        if Path(f).suffix in HDR:
            dst = inc / rel / f if rel != "." else inc / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(dirpath) / f, dst)
            count += 1
# libc++ headers have no file extension: copy those directories whole.
for d in ("third_party/libc++/src/include", "third_party/libc++abi/src/include", "buildtools/third_party/libc++"):
    shutil.copytree(src / d, inc / d, dirs_exist_ok=True)

# ---- CMake package file ----------------------------------------------------
default = "Release" if "Release" in blocks else "Debug"
chain = ""
if "Debug" in blocks and "Release" in blocks:
    chain = f"if(CMAKE_BUILD_TYPE STREQUAL \"Debug\")\n{blocks['Debug']}\nelse()\n{blocks['Release']}\nendif()"
else:
    chain = blocks[default].replace("\n  ", "\n")
cfg = pkg / "lib/cmake/Foundation"
cfg.mkdir(parents=True)
(cfg / "FoundationConfig.cmake").write_text(f'''# Generated by tools/make-package.py. Use with cmake/FoundationToolchain.cmake.
# Configurations in this package: {", ".join(blocks)}. CMAKE_BUILD_TYPE=Debug selects the Debug
# libraries (if present); anything else selects Release. Single-config generators only.
get_filename_component(_f_root "${{CMAKE_CURRENT_LIST_DIR}}/../../.." ABSOLUTE)
if(NOT CMAKE_CXX_COMPILER_ID STREQUAL "Clang" OR NOT CMAKE_SYSROOT)
  message(FATAL_ERROR "Foundation needs its pinned Clang and Debian sysroot. Configure with -DCMAKE_TOOLCHAIN_FILE=${{_f_root}}/cmake/FoundationToolchain.cmake")
endif()
if(NOT TARGET foundation::foundation)
  add_library(foundation::foundation INTERFACE IMPORTED)
{chain}
endif()
set(Foundation_FOUND TRUE)
''')

# ---- toolchain file --------------------------------------------------------
clang_rev, clang_sha = lock("clang_revision"), lock("clang_linux_x64_sha256")
sysroot_sha = lock(arch["sysroot_key"])
(pkg / "cmake").mkdir()
(pkg / "cmake/FoundationToolchain.cmake").write_text(f'''# Generated by tools/make-package.py.
# Downloads the pinned Clang and Debian sysroot (checked by SHA-256) and selects them.
# Pass as -DCMAKE_TOOLCHAIN_FILE=... on the first configure. Needs network access once.
if(NOT CMAKE_HOST_SYSTEM_PROCESSOR MATCHES "^(x86_64|AMD64)$")
  message(FATAL_ERROR "Foundation's pinned Clang runs only on x86-64; this machine is ${{CMAKE_HOST_SYSTEM_PROCESSOR}}. Build on x86-64 (the arm64 package cross-compiles).")
endif()
set(FOUNDATION_TOOLCHAIN_DIR "$ENV{{HOME}}/.cache/foundation-toolchain" CACHE PATH "Download location")
# try_compile projects re-read this file; pass the location through to them.
list(APPEND CMAKE_TRY_COMPILE_PLATFORM_VARIABLES FOUNDATION_TOOLCHAIN_DIR)
set(_clang_dir "${{FOUNDATION_TOOLCHAIN_DIR}}/clang-{clang_rev}")
set(_sysroot_dir "${{FOUNDATION_TOOLCHAIN_DIR}}/sysroot-{sysroot_sha}")
if(NOT EXISTS "${{_clang_dir}}/bin/clang++")
  file(MAKE_DIRECTORY "${{_clang_dir}}")
  file(DOWNLOAD "https://commondatastorage.googleapis.com/chromium-browser-clang/Linux_x64/clang-{clang_rev}.tar.xz"
       "${{FOUNDATION_TOOLCHAIN_DIR}}/clang.tar.xz" EXPECTED_HASH SHA256={clang_sha} SHOW_PROGRESS)
  file(ARCHIVE_EXTRACT INPUT "${{FOUNDATION_TOOLCHAIN_DIR}}/clang.tar.xz" DESTINATION "${{_clang_dir}}")
  file(REMOVE "${{FOUNDATION_TOOLCHAIN_DIR}}/clang.tar.xz")
endif()
if(NOT EXISTS "${{_sysroot_dir}}/usr/include")
  file(MAKE_DIRECTORY "${{_sysroot_dir}}")
  file(DOWNLOAD "https://commondatastorage.googleapis.com/chrome-linux-sysroot/{sysroot_sha}"
       "${{FOUNDATION_TOOLCHAIN_DIR}}/sysroot.tar.xz" EXPECTED_HASH SHA256={sysroot_sha} SHOW_PROGRESS)
  file(ARCHIVE_EXTRACT INPUT "${{FOUNDATION_TOOLCHAIN_DIR}}/sysroot.tar.xz" DESTINATION "${{_sysroot_dir}}")
  file(REMOVE "${{FOUNDATION_TOOLCHAIN_DIR}}/sysroot.tar.xz")
endif()
{arch["toolchain"]}set(CMAKE_C_COMPILER "${{_clang_dir}}/bin/clang")
set(CMAKE_CXX_COMPILER "${{_clang_dir}}/bin/clang++")
set(CMAKE_SYSROOT "${{_sysroot_dir}}")
set(CMAKE_C_COMPILER_TARGET {arch["triple"]})
set(CMAKE_CXX_COMPILER_TARGET {arch["triple"]})
# The Debian sysroot needs LLD (the host's ld.bfd cannot link against it).
foreach(_kind EXE SHARED MODULE)
  set(CMAKE_${{_kind}}_LINKER_FLAGS_INIT "-fuse-ld=lld")
endforeach()
''')

# ---- notices and info ------------------------------------------------------
for name in ("THIRD_PARTY_NOTICES", "LICENSE", "NAIVEPROXY-LICENSE"):
    shutil.copy2(ROOT / name, pkg / name)
head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
(pkg / "PACKAGE-INFO.txt").write_text(
    f"Chromium Foundation prebuilt package\nproject commit: {head}\n"
    f"chromium: {lock('chromium_version')}\nnaiveproxy commit: {lock('naiveproxy_commit')}\n"
    f"clang: {clang_rev}\nsysroot sha256: {sysroot_sha}\nconfigurations: {', '.join(blocks)}\n"
    f"Target: Linux {arch['name']}. Consumers build on x86-64 and must use FoundationToolchain.cmake (pinned Clang and sysroot).\n")
size = sum(p.stat().st_size for p in pkg.rglob("*") if p.is_file())
print(f"package {pkg}: {count} headers, {size/1048576:.0f} MiB")
