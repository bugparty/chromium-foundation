#!/usr/bin/env python3
"""Generate Chromium Foundation HTML documentation with Doxygen.

Usage:
  tools/gen-docs.py [--package DIR] [--worktree DIR] [--output DIR]

The generator reads public headers from a prebuilt package or a prepared
work tree, converts Chromium // comments, and writes Doxygen HTML.
Markdown guides in docs/ become the narrative pages.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILTER = ROOT / "tools" / "doxygen-chromium-filter.py"
LIBS = ("foundation", "base", "net", "url", "crypto")
GUIDES = (
    "library-main.md",
    "getting-started.md",
    "runtime.md",
    "using-url.md",
    "using-net.md",
    "using-base.md",
    "using-crypto.md",
    "using-foundation.md",
    "library-api.md",
    "README.md",
)


def die(message: str) -> None:
    sys.exit(message)


def is_package(path: Path) -> bool:
    return (path / "include" / "url" / "gurl.h").is_file() and (
        (path / "include-Release").is_dir() or (path / "include-Debug").is_dir()
        or (path / "include" / "build" / "build_config.h").is_file()
    )


def is_worktree(path: Path) -> bool:
    src = path / "src" if (path / "src" / "url" / "gurl.h").is_file() else path
    return (src / "url" / "gurl.h").is_file() and (src / "base").is_dir()


def worktree_src(path: Path) -> Path:
    if (path / "src" / "url" / "gurl.h").is_file():
        return path / "src"
    return path


def generated_dir_for_worktree(src: Path) -> Path | None:
    for name in ("Release", "DebugStatic", "Debug"):
        gen = src / "out" / name / "gen"
        if (gen / "build" / "build_config.h").is_file():
            return gen
    return None


def candidate_packages() -> list[Path]:
    found: list[Path] = []
    env = os.environ.get("FOUNDATION_PACKAGE")
    if env:
        found.append(Path(env))
    downloads = Path.home() / "Downloads"
    if downloads.is_dir():
        found.extend(sorted(downloads.glob("foundation-prebuilt*/foundation-prebuilt")))
        found.extend(sorted(downloads.glob("foundation-prebuilt*")))
    for extra in (
        ROOT / "package" / "foundation-prebuilt",
        ROOT / "foundation-prebuilt",
    ):
        found.append(extra)
    return found


def candidate_worktrees() -> list[Path]:
    found: list[Path] = []
    env = os.environ.get("FOUNDATION_WORKTREE")
    if env:
        found.append(Path(env))
    work = ROOT / "work"
    if work.is_dir():
        found.extend(sorted(p for p in work.iterdir() if p.is_dir()))
    return found


def resolve_inputs(package: Path | None, worktree: Path | None) -> tuple[list[Path], list[Path], Path]:
    """Return (documented roots, include paths, strip path)."""
    if package and worktree:
        die("pass only one of --package or --worktree")

    if package is None and worktree is None:
        packages = [cand for cand in candidate_packages() if cand.exists() and is_package(cand)]
        complete = [cand for cand in packages
                    if (cand / "include-Release").is_dir() or (cand / "include-Debug").is_dir()]
        if complete:
            package = complete[0]
        elif packages:
            package = packages[0]
        if package is None:
            for cand in candidate_worktrees():
                if is_worktree(cand):
                    worktree = cand
                    break

    if package is not None:
        package = package.resolve()
        if not is_package(package):
            die(f"{package} is not a Foundation prebuilt package with public headers")
        include = package / "include"
        generated = None
        for name in ("include-Release", "include-Debug"):
            if (package / name).is_dir():
                generated = package / name
                break
        roots = [include / lib for lib in LIBS if (include / lib).is_dir()]
        overlay = ROOT / "src" / "foundation"
        if overlay.is_dir() and overlay not in roots:
            # Prefer the repository overlay so Foundation's own comments stay current.
            roots = [overlay if r.name == "foundation" else r for r in roots]
            if overlay not in roots:
                roots.insert(0, overlay)
        includes = [include]
        if generated is not None:
            includes.append(generated)
        else:
            print(f"warning: {package} has no include-Release or include-Debug; "
                  "BUILDFLAG headers may be missing", file=sys.stderr)
        if not roots:
            die(f"no documentable headers under {include}")
        return roots, includes, include

    if worktree is not None:
        worktree = worktree.resolve()
        if not is_worktree(worktree):
            die(f"{worktree} is not a Foundation work tree with Chromium headers")
        src = worktree_src(worktree)
        gen = generated_dir_for_worktree(src)
        if gen is None:
            die(f"{src} has no generated headers; build Foundation first")
        roots = []
        overlay = src / "foundation"
        repo_overlay = ROOT / "src" / "foundation"
        if repo_overlay.is_dir():
            roots.append(repo_overlay)
        elif overlay.is_dir():
            roots.append(overlay)
        for lib in ("base", "net", "url", "crypto"):
            if (src / lib).is_dir():
                roots.append(src / lib)
        return roots, [src, gen], src

    die(
        "no Foundation headers found. Pass --package DIR or --worktree DIR, "
        "or set FOUNDATION_PACKAGE / FOUNDATION_WORKTREE"
    )
    raise AssertionError


def write_doxyfile(path: Path, roots: list[Path], includes: list[Path],
                   strip: Path, output: Path) -> None:
    input_paths = [ROOT / "docs" / name for name in GUIDES]
    input_paths.append(ROOT / "docs" / "api-namespaces.dox")
    input_paths.extend(roots)
    exclude_patterns = [
        "*/test/*",
        "*/tests/*",
        "*/testing/*",
        "*/test_tools/*",
        "*/fuzzing/*",
        "*_unittest.h",
        "*_test.h",
        "*_tests.h",
        "*_test_*.h",
        "*_test_util.h",
        "*_test_helpers.h",
        "*test_init*",
        "*_fuzzer.h",
        "*_shim.h",
        "*.pb.h",
        "*_win.h",
        "*_mac.h",
        "*_ios.h",
        "*_android.h",
        "*_fuchsia.h",
        "*_chromeos.h",
        "*/win/*",
        "*/mac/*",
        "*/ios/*",
        "*/android/*",
        "*/fuchsia/*",
        "*/chromeos/*",
        "*/third_party/*",
        "*/quiche/*",
        "*/root_store_proto_*",
    ]
    predefined = [
        "OS_LINUX=1",
        "OS_POSIX=1",
        "__linux__=1",
        "COMPONENT_EXPORT(x)=",
        "BASE_EXPORT=",
        "NET_EXPORT=",
        "CRYPTO_EXPORT=",
    ]
    lines = [
        "PROJECT_NAME           = \"Chromium Foundation\"",
        "PROJECT_BRIEF          = \"Chromium base, net, url and crypto as a Linux C++ library\"",
        f"OUTPUT_DIRECTORY       = {output}",
        "CREATE_SUBDIRS         = NO",
        "OUTPUT_LANGUAGE        = English",
        "BRIEF_MEMBER_DESC      = YES",
        "REPEAT_BRIEF           = YES",
        "JAVADOC_AUTOBRIEF      = YES",
        "QT_AUTOBRIEF           = YES",
        "FULL_PATH_NAMES        = YES",
        f"STRIP_FROM_PATH        = {strip} {ROOT}",
        "MARKDOWN_SUPPORT       = YES",
        f"USE_MDFILE_AS_MAINPAGE = {ROOT / 'docs' / 'library-main.md'}",
        "EXTRACT_ALL            = YES",
        "EXTRACT_PRIVATE        = NO",
        "EXTRACT_STATIC         = YES",
        "HIDE_UNDOC_MEMBERS     = NO",
        "HIDE_UNDOC_CLASSES     = NO",
        "CASE_SENSE_NAMES       = YES",
        "HIDE_SCOPE_NAMES       = NO",
        "SHOW_INCLUDE_FILES     = YES",
        "INLINE_INFO            = YES",
        "SORT_MEMBER_DOCS       = YES",
        "GENERATE_TODOLIST      = NO",
        "GENERATE_TESTLIST      = NO",
        "GENERATE_BUGLIST       = NO",
        "GENERATE_DEPRECATEDLIST= YES",
        "QUIET                  = YES",
        "WARNINGS               = YES",
        "WARN_IF_UNDOCUMENTED   = NO",
        "WARN_IF_DOC_ERROR      = YES",
        f"WARN_LOGFILE           = {output / 'doxygen-warnings.log'}",
        "INPUT_ENCODING         = UTF-8",
        "FILE_PATTERNS          = *.h *.md",
        "RECURSIVE              = YES",
        "EXCLUDE_SYMLINKS       = NO",
        "EXAMPLE_RECURSIVE      = NO",
        "FILTER_SOURCE_FILES    = NO",
        f'FILTER_PATTERNS        = *.h="{sys.executable} {FILTER}"',
        "SOURCE_BROWSER         = NO",
        "INLINE_SOURCES         = NO",
        "VERBATIM_HEADERS       = NO",
        "REFERENCED_BY_RELATION = NO",
        "REFERENCES_RELATION    = NO",
        "GENERATE_HTML          = YES",
        "HTML_OUTPUT            = html",
        "HTML_COLORSTYLE        = LIGHT",
        "GENERATE_TREEVIEW      = YES",
        "DISABLE_INDEX          = NO",
        "GENERATE_LATEX         = NO",
        "GENERATE_XML           = NO",
        "SEARCHENGINE           = YES",
        "ENABLE_PREPROCESSING   = YES",
        "MACRO_EXPANSION        = YES",
        "EXPAND_ONLY_PREDEF     = NO",
        "SKIP_FUNCTION_MACROS   = YES",
        "HAVE_DOT               = NO",
        "EXCLUDE                = " + str(ROOT / "src" / "foundation" / "tests"),
        "INPUT                  = " + " ".join(str(p) for p in input_paths),
        "INCLUDE_PATH           = " + " ".join(str(p) for p in includes),
        "EXCLUDE_PATTERNS       = " + " ".join(exclude_patterns),
        "PREDEFINED             = " + " ".join(predefined),
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, help="Foundation prebuilt package directory")
    parser.add_argument("--worktree", type=Path, help="Prepared Foundation work tree")
    parser.add_argument("--output", type=Path, default=ROOT / "docs",
                        help="Doxygen OUTPUT_DIRECTORY (HTML goes in OUTPUT/html)")
    args = parser.parse_args()

    doxygen = shutil.which("doxygen")
    if not doxygen:
        die("doxygen is not on PATH")
    if not FILTER.is_file():
        die(f"missing {FILTER}")

    roots, includes, strip = resolve_inputs(args.package, args.worktree)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    html = output / "html"
    if html.exists():
        shutil.rmtree(html)

    doxyfile = output / "Doxyfile"
    write_doxyfile(doxyfile, roots, includes, strip, output)
    print(f"headers: {', '.join(str(p) for p in roots)}")
    print(f"doxyfile: {doxyfile}")
    result = subprocess.run([doxygen, str(doxyfile)], cwd=ROOT)
    if result.returncode != 0:
        die(f"doxygen failed with exit {result.returncode}")
    index = html / "index.html"
    if not index.is_file():
        die(f"doxygen did not write {index}")
    print(f"wrote {index}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
