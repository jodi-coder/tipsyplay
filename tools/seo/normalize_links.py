"""Normalize local links to existing canonical directory indexes; dry run by default."""
import argparse
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit, unquote

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = "https://tipsyplay.com"
EXCLUDED = {".git", ".github", "tools", "docs", "tests", "private"}
LINK = re.compile(r'(<a\b[^>]*?\bhref\s*=\s*)(["\'])(.*?)\2', re.I | re.S)

def normalize(path, source):
    rel = path.relative_to(ROOT).as_posix()
    base = ORIGIN + "/" + rel
    if rel.endswith("index.html"):
        base = base[:-len("index.html")]
    def replace(m):
        href = m.group(3)
        u = urlsplit(urljoin(base, href))
        if u.netloc != "tipsyplay.com" or u.scheme not in ("http", "https"):
            return m.group(0)
        if not u.path.endswith("/index.html"):
            return m.group(0)
        target = ROOT / unquote(u.path).lstrip("/")
        if not target.resolve().is_relative_to(ROOT) or not target.is_file():
            return m.group(0)
        updated = re.sub(r'index\.html(?=[?#]|$)', '', href, count=1)
        if updated == href:
            return m.group(0)
        if not updated or updated.startswith(("?", "#")):
            updated = "./" + updated
        # Preserve absolute URLs including the slash at the origin.
        return m.group(1) + m.group(2) + updated + m.group(2)
    return LINK.sub(replace, source)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    count = 0
    for path in sorted(ROOT.rglob("*.html")):
        if EXCLUDED.intersection(path.relative_to(ROOT).parts):
            continue
        raw = path.read_bytes()
        try:
            source = raw.decode("utf-8")
        except UnicodeDecodeError:
            print("Skipping non-UTF-8:", path.relative_to(ROOT))
            continue
        updated = normalize(path, source)
        if updated != source:
            count += 1
            print(path.relative_to(ROOT))
            if args.write:
                path.write_bytes(updated.encode("utf-8"))
    print(f"{count} HTML files {'updated' if args.write else 'would change'}")

if __name__ == "__main__":
    main()
