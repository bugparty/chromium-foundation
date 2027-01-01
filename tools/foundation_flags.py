"""Read the compile and link settings GN uses for //foundation:foundation_smoke_test.

Shared by tools/gen-cmake-package.py (package pointing into a build tree) and
tools/make-package.py (relocatable package). Paths are returned absolute.
"""
import shlex
import subprocess
from pathlib import Path

# -fno-exceptions and -fno-rtti are deliberately not passed on: they describe how Foundation
# itself is compiled, and consumers (appended later on the command line) could not undo them.
KEEP = ("-std=", "-nostdinc++", "-fPIC", "-pthread", "-msse3",
        "-fvisibility-inlines-hidden", "-fno-strict-aliasing", "-fno-strict-overflow",
        "-fno-delete-null-pointer-checks", "-fno-math-errno", "-ffp-contract=off",
        "-funwind-tables", "-fstack-protector", "-ftrivial-auto-var-init=pattern",
        "-fno-omit-frame-pointer", "-fcomplete-member-pointers", "-mbranch-protection=", "--target=")
LINK_KEEP = ("-nostdlib++", "-fuse-ld=lld", "-Wl,--gc-sections", "-Wl,-z,defs", "-Wl,--as-needed",
             "-Wl,-z,noexecstack", "-Wl,-z,relro", "-Wl,-z,now", "-Wl,--undefined-version")


def _commands(out, target):
    r = subprocess.run(["ninja", "-C", str(out), "-t", "commands", target],
                       capture_output=True, text=True, check=True)
    return shlex.split(r.stdout.strip().splitlines()[-1])


def read_flags(out):
    out = Path(out).resolve()
    defines, includes, isystem, options = [], [], [], []
    cmd = _commands(out, "obj/foundation/foundation_smoke_test/foundation_smoke_test.o")
    i = 1
    while i < len(cmd):
        t = cmd[i]
        if t in ("-Xclang", "-mllvm"):
            i += 2
            continue
        if t.startswith("-D") and not t.startswith(("-D__DATE__", "-D__TIME__", "-D__TIMESTAMP__")):
            defines.append(t[2:])
        elif t.startswith("-I"):
            includes.append((out / t[2:]).resolve())
        elif t.startswith("-isystem"):
            isystem.append((out / t[8:]).resolve())
        elif t.startswith("--sysroot="):
            pass  # supplied by the consumer's toolchain
        elif t.startswith(KEEP):
            options.append(t)
        i += 1
    link_opts, sys_libs = [], []
    for t in _commands(out, "foundation_smoke_test"):
        if t in LINK_KEEP:
            link_opts.append(t)
        elif t in ("-ldl", "-lpthread", "-lrt", "-lresolv"):
            sys_libs.append(t[2:])
    return {"defines": defines, "includes": includes, "isystem": isystem, "options": options,
            "link_opts": list(dict.fromkeys(link_opts)), "sys_libs": list(dict.fromkeys(sys_libs))}
