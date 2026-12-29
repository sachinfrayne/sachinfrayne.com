#!/usr/bin/env python3
"""Check every link in the site's posts, reports, guides, and index.

Internal links (relative paths, #anchors, and links to sachinfrayne.com or to
this repo's main branch on GitHub) are checked against the files in the repo,
so a new post passes before it is deployed. External links are fetched.

Run all checks:
  python scripts/check_links.py

Internal links only (fast, no network):
  python scripts/check_links.py --offline

One file while writing:
  python scripts/check_links.py --file blogs/your-slug.html

Exit code 1 means at least one link is broken. Sites that block automated
clients (401, 403, 429, 999) are reported as warnings and do not fail the run.
Links to localhost are skipped, since they point at the reader's own machine.
It uses only the Python standard library.
"""

from __future__ import annotations

import argparse
import http.client
import re
import socket
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urlsplit

ROOT = Path(__file__).resolve().parent.parent
SITE_URL = "https://sachinfrayne.com/"
REPO_URLS = (
    "https://github.com/sachinfrayne/sachinfrayne.com/blob/main/",
    "https://github.com/sachinfrayne/sachinfrayne.com/tree/main/",
    "https://github.com/sachinfrayne/sachinfrayne.com/raw/main/",
)
SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "data:")
# Links to the reader's own machine, such as a local Qdrant dashboard in a guide.
LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "[::1]", "::1"}
WARN_CODES = {401, 403, 429, 999}
RETRY_CODES = {500, 502, 503, 504}
USER_AGENT = "Mozilla/5.0 (compatible; site-link-checker/1.0)"
TIMEOUT = 15
WORKERS = 8


def site_files() -> list[Path]:
    files = [ROOT / "index.html", ROOT / "404.html", *sorted(ROOT.glob("page-*.html"))]
    for folder, pattern in (("blogs", "*.html"), ("reports", "*.html"), ("guides", "*.md")):
        files += sorted((ROOT / folder).glob(pattern))
    return [f for f in files if f.exists()]


# ---------- collecting links and anchors ----------


class HtmlLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.anchors: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v for k, v in attrs if v is not None}
        for key in ("id", "name"):
            if key in a and tag != "meta":
                self.anchors.add(a[key])
        for key in ("href", "src"):
            if key in a:
                self.links.append(a[key])
        if tag == "meta" and a.get("property") == "og:image" and "content" in a:
            self.links.append(a["content"])


def strip_code(md: str) -> str:
    md = re.sub(r"^```.*?^```", "", md, flags=re.S | re.M)
    return re.sub(r"`[^`\n]*`", "", md)


def github_slug(heading: str) -> str:
    text = re.sub(r"[`*_\[\]()]", "", heading.strip().lower())
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


_cache: dict[Path, tuple[list[str], set[str]]] = {}


def parse(path: Path) -> tuple[list[str], set[str]]:
    if path not in _cache:
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".md":
            body = strip_code(text)
            links = re.findall(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)", body)
            links += re.findall(r"<(https?://[^>\s]+)>", body)
            anchors = {github_slug(h) for h in re.findall(r"^#+\s+(.+)$", body, flags=re.M)}
        else:
            parser = HtmlLinks()
            parser.feed(text)
            links, anchors = parser.links, parser.anchors
        _cache[path] = (links, anchors)
    return _cache[path]


# ---------- internal links ----------


def local_target(source: Path, url: str) -> Path | None:
    """Return the repo path a link points at, or None if it is external."""
    for prefix in REPO_URLS:
        if url.startswith(prefix):
            return ROOT / unquote(url[len(prefix):])
    if url.startswith(SITE_URL) or url.rstrip("/") == SITE_URL.rstrip("/"):
        rest = urlsplit(url).path.lstrip("/")
        return ROOT / unquote(rest or "index.html")
    if re.match(r"^[a-z][a-z0-9+.-]*:", url, flags=re.I) or url.startswith("//"):
        return None
    path = unquote(urlsplit(url).path)
    if path.startswith("/"):
        return ROOT / path.lstrip("/")
    return (source.parent / path) if path else source


def check_internal(source: Path, url: str) -> str | None:
    """Return an error message, or None if the link is fine."""
    target_url, fragment = urldefrag(url)
    target = local_target(source, target_url or "")
    assert target is not None
    target = target.resolve()
    if ROOT not in target.parents and target != ROOT:
        return "points outside the repo"
    if target.is_dir():
        if (target / "index.html").exists():
            target = target / "index.html"
        elif fragment:
            return "anchor on a folder"
        else:
            return None
    if not target.exists():
        return f"missing file {target.relative_to(ROOT)}"
    if fragment and target.suffix in (".html", ".md"):
        _, anchors = parse(target)
        if unquote(fragment) not in anchors:
            return f"no #{fragment} in {target.relative_to(ROOT)}"
    return None


# ---------- external links ----------


def fetch(url: str) -> tuple[str, str]:
    """Return (status, detail), where status is ok, warn, or broken."""
    last = ""
    for attempt in range(2):
        for method in ("HEAD", "GET"):
            req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                    return "ok", str(resp.status)
            except urllib.error.HTTPError as e:
                code = e.code
                last = f"HTTP {code}"
                if method == "HEAD" and code in {403, 404, 405, 429, 501} | RETRY_CODES:
                    continue  # some servers refuse HEAD; try GET
                if code in RETRY_CODES:
                    break
                if code in WARN_CODES:
                    return "warn", last
                return "broken", last
            except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as e:
                reason = getattr(e, "reason", e)
                last = f"{type(reason).__name__}: {reason}"
                if isinstance(reason, socket.gaierror):
                    return "broken", last
                break
        if attempt == 0:
            time.sleep(2)
    if last.startswith("HTTP ") and int(last.split()[1]) in WARN_CODES:
        return "warn", last
    return "broken", last


# ---------- main ----------


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--offline", action="store_true", help="check internal links only")
    ap.add_argument("--file", action="append", help="check only this file (repeatable)")
    args = ap.parse_args()

    files = [(ROOT / f).resolve() for f in args.file] if args.file else site_files()
    broken: list[str] = []
    warnings: list[str] = []
    external: dict[str, list[Path]] = {}
    total = 0

    for source in files:
        links, _ = parse(source)
        for url in links:
            url = url.strip()
            if not url or url.lower().startswith(SKIP_SCHEMES):
                continue
            if (urlsplit(url).hostname or "") in LOCAL_HOSTS:
                continue
            total += 1
            if local_target(source, urldefrag(url)[0] or "x") is None:
                external.setdefault(urldefrag(url)[0], []).append(source)
                continue
            error = check_internal(source, url)
            if error:
                broken.append(f"{source.relative_to(ROOT)}: {url}  ({error})")

    if not args.offline and external:
        print(f"Fetching {len(external)} external URLs...")
        with ThreadPoolExecutor(WORKERS) as pool:
            for url, (status, detail) in zip(external, pool.map(fetch, external)):
                where = ", ".join(sorted({str(s.relative_to(ROOT)) for s in external[url]}))
                line = f"{where}: {url}  ({detail})"
                if status == "broken":
                    broken.append(line)
                elif status == "warn":
                    warnings.append(line)

    for line in warnings:
        print(f"WARN  {line}")
    for line in broken:
        print(f"FAIL  {line}")
    checked = "internal only" if args.offline else f"{len(external)} external URLs fetched"
    print(f"\n{total} links in {len(files)} files ({checked}): {len(broken)} broken, {len(warnings)} warnings.")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
