#!/usr/bin/env python3
"""Build the GitHub Pages site from the repository's existing Markdown docs.

Usage:
  tools/gen-site.py [--output DIR] [--api DIR]

The site homepage is README.md. Every docs/*.md file, plus STATUS.md and
PLAN.md, is rendered to HTML. Pass --api with a Doxygen HTML directory to
publish the API reference under /api/.
"""
from __future__ import annotations

import argparse
import html
import os
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
GITHUB = "https://github.com/bugparty/chromium-foundation"
BLOB = GITHUB + "/blob/main/"
MD_LINK = re.compile(r'href="([^"]+)"')


def die(message: str) -> None:
    sys.exit(message)


def markdown_renderer():
    try:
        from markdown_it import MarkdownIt
    except ImportError:
        die("markdown-it-py is required: python3 -m pip install markdown-it-py")
    return MarkdownIt("commonmark", {"html": True}).enable("table")


def source_pages() -> list[tuple[Path, Path]]:
    pages = [
        (ROOT / "README.md", Path("index.html")),
        (ROOT / "STATUS.md", Path("STATUS.html")),
        (ROOT / "PLAN.md", Path("PLAN.html")),
    ]
    for path in sorted((ROOT / "docs").glob("*.md")):
        pages.append((path, Path("docs") / (path.stem + ".html")))
    return pages


def html_for_source(path: Path) -> Path | None:
    path = path.resolve()
    if path == (ROOT / "README.md").resolve():
        return Path("index.html")
    if path == (ROOT / "STATUS.md").resolve():
        return Path("STATUS.html")
    if path == (ROOT / "PLAN.md").resolve():
        return Path("PLAN.html")
    try:
        rel = path.relative_to((ROOT / "docs").resolve())
    except ValueError:
        return None
    if rel.suffix == ".md" and rel.parent == Path("."):
        return Path("docs") / (rel.stem + ".html")
    return None


def rewrite_href(href: str, source: Path, dest: Path, output: Path) -> str:
    parsed = urlparse(href)
    if parsed.scheme or href.startswith(("#", "mailto:")):
        return href
    target = (source.parent / unquote(parsed.path)).resolve()
    mapped = html_for_source(target) if parsed.path else None
    if mapped is not None:
        relative = Path(os.path.relpath(output / mapped, dest.parent)).as_posix()
        if parsed.fragment:
            relative += "#" + parsed.fragment
        return relative
    try:
        repo_rel = target.relative_to(ROOT.resolve())
    except ValueError:
        return href
    if not repo_rel.parts or repo_rel.parts[0] in {".git"}:
        return href
    url = BLOB + repo_rel.as_posix()
    if parsed.fragment:
        url += "#" + parsed.fragment
    return url


def rewrite_links(body: str, source: Path, dest: Path, output: Path) -> str:
    def replace(match: re.Match[str]) -> str:
        href = html.unescape(match.group(1))
        return 'href="' + html.escape(rewrite_href(href, source, dest, output), quote=True) + '"'

    return MD_LINK.sub(replace, body)


def page_title(markdown: str, fallback: str) -> str:
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
        if stripped and not stripped.startswith("#") and set(stripped) <= {"=", "-"}:
            continue
        if stripped.endswith("{#mainpage}"):
            return stripped.split("{#", 1)[0].strip()
    # Setext title used by some of the Doxygen-oriented pages.
    lines = markdown.splitlines()
    if len(lines) >= 2 and set(lines[1].strip()) <= {"="} and lines[1].strip():
        return lines[0].split("{#", 1)[0].strip()
    return fallback


def nav_html(dest: Path, output: Path) -> str:
    def rel(target: Path) -> str:
        return Path(os.path.relpath(output / target, dest.parent)).as_posix()

    items = [
        ("Home", Path("index.html")),
        ("Docs", Path("docs/README.html")),
        ("API", Path("api/index.html")),
        ("Status", Path("STATUS.html")),
    ]
    links = []
    for label, target in items:
        if target == Path("api/index.html") and not (output / target).is_file():
            continue
        links.append(f'<a href="{rel(target)}">{label}</a>')
    links.append(f'<a href="{GITHUB}">GitHub</a>')
    links.append(f'<a href="{GITHUB}/releases">Releases</a>')
    return "\n        ".join(links)


LAYOUT = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} · Chromium Foundation</title>
  <link rel="stylesheet" href="{css}">
</head>
<body>
  <header class="site-header">
    <div class="wrap header-row">
      <a class="brand" href="{home}">Chromium Foundation</a>
      <nav>
        {nav}
      </nav>
    </div>
  </header>
  <main class="wrap content">
    {body}
  </main>
  <footer class="wrap site-footer">
    Existing repository documentation. API pages are generated from the packaged headers.
  </footer>
</body>
</html>
"""

CSS = """\
:root {
  color-scheme: light dark;
  --bg: #f7f6f3;
  --fg: #1b1b1b;
  --muted: #5c5c5c;
  --card: #ffffff;
  --border: #ddd8ce;
  --link: #0b57d0;
  --code: #f0eee8;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #161616;
    --fg: #ececec;
    --muted: #b0b0b0;
    --card: #1f1f1f;
    --border: #333;
    --link: #8ab4f8;
    --code: #2a2a2a;
  }
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  background: var(--bg);
  color: var(--fg);
  font: 16px/1.55 system-ui, -apple-system, Segoe UI, sans-serif;
}
a { color: var(--link); }
.wrap { width: min(920px, calc(100% - 32px)); margin: 0 auto; }
.site-header {
  border-bottom: 1px solid var(--border);
  background: var(--card);
}
.header-row {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: baseline;
  padding: 16px 0;
}
.brand { color: var(--fg); font-weight: 650; text-decoration: none; }
nav { display: flex; flex-wrap: wrap; gap: 14px; }
nav a { color: var(--muted); text-decoration: none; }
.content { padding: 28px 0 40px; }
.content h1, .content h2, .content h3 { line-height: 1.25; }
.content pre, .content code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.92em;
}
.content code { background: var(--code); padding: 0.1em 0.35em; border-radius: 4px; }
.content pre {
  background: var(--code);
  padding: 14px 16px;
  overflow-x: auto;
  border-radius: 8px;
}
.content pre code { background: none; padding: 0; }
.content table { border-collapse: collapse; width: 100%; margin: 1em 0; }
.content th, .content td {
  border: 1px solid var(--border);
  padding: 6px 8px;
  text-align: left;
  vertical-align: top;
}
.content img { max-width: 100%; }
.site-footer {
  color: var(--muted);
  font-size: 14px;
  padding: 0 0 32px;
}
"""


def inject_api_banner(api_dir: Path) -> None:
    index = api_dir / "index.html"
    if not index.is_file():
        return
    text = index.read_text(encoding="utf-8", errors="replace")
    banner = (
        '<p style="margin:12px 16px;font:14px system-ui,sans-serif">'
        '<a href="../index.html">Chromium Foundation</a> · '
        '<a href="../docs/README.html">Docs</a></p>\n'
    )
    if "Chromium Foundation</a> ·" in text:
        return
    if "<body>" in text:
        text = text.replace("<body>", "<body>\n" + banner, 1)
        index.write_text(text, encoding="utf-8")


def build(output: Path, api: Path | None) -> None:
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    (output / ".nojekyll").write_text("", encoding="utf-8")
    (output / "site.css").write_text(CSS, encoding="utf-8")

    if api is not None:
        if not (api / "index.html").is_file():
            die(f"{api} is not a Doxygen HTML directory")
        shutil.copytree(api, output / "api")
        crawl = output / "api" / "doxygen_crawl.html"
        if crawl.exists():
            crawl.unlink()
        inject_api_banner(output / "api")

    md = markdown_renderer()
    for source, rel in source_pages():
        if not source.is_file():
            die(f"missing {source}")
        markdown = source.read_text(encoding="utf-8")
        dest = output / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        body = rewrite_links(md.render(markdown), source, dest, output)
        css = Path(os.path.relpath(output / "site.css", dest.parent)).as_posix()
        home = Path(os.path.relpath(output / "index.html", dest.parent)).as_posix()
        dest.write_text(
            LAYOUT.format(
                title=html.escape(page_title(markdown, source.stem)),
                css=css,
                home=home,
                nav=nav_html(dest, output),
                body=body,
            ),
            encoding="utf-8",
        )
    print(f"wrote {output / 'index.html'}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "_site")
    parser.add_argument("--api", type=Path, help="Doxygen HTML directory to publish at /api/")
    args = parser.parse_args()
    api = args.api.resolve() if args.api else None
    build(args.output.resolve(), api)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
