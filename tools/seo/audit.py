"""Static SEO checks for canonical sitemap pages and local resources."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, unquote
import json, re, sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = "https://tipsyplay.com"
errors, warnings = [], []
def report(path, message, hard=True):
    (errors if hard else warnings).append(f"{path}: {message}")

def read_page(path):
    raw = path.read_bytes()
    try:
        return Page(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        for bom, encoding in ((b"\xff\xfe\x00\x00", "utf-32"), (b"\x00\x00\xfe\xff", "utf-32"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16")):
            if raw.startswith(bom):
                try:
                    source = raw.decode(encoding)
                except UnicodeDecodeError:
                    break
                report(path.relative_to(ROOT), f"HTML uses {encoding}; normalize to UTF-8", False)
                return Page(source)
        report(path.relative_to(ROOT), "Invalid UTF-8 HTML without a supported BOM; normalize encoding")
        return None

class Page(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.title, self.description, self.canonical = [], [], []
        self.robots, self.links, self.images, self.schemas = [], [], [], []
        self.h1 = 0
        self.capture = None
        self.buffer = ""
        self.feed(source)
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self.capture, self.buffer = "title", ""
        if tag == "h1":
            self.h1 += 1
        if tag == "meta":
            name = (a.get("name") or "").lower()
            if name == "description": self.description.append(a.get("content") or "")
            if name in ("robots", "googlebot"): self.robots.append(a.get("content") or "")
        if tag == "link" and "canonical" in (a.get("rel") or "").lower().split():
            self.canonical.append(a.get("href") or "")
        if tag == "a" and a.get("href"): self.links.append(a["href"])
        if tag == "img" and a.get("src"): self.images.append(a["src"])
        if tag == "script" and a.get("type") == "application/ld+json":
            self.capture, self.buffer = "script", ""
    def handle_data(self, data):
        if self.capture: self.buffer += data
    def handle_endtag(self, tag):
        if tag == self.capture:
            (self.title if tag == "title" else self.schemas).append(self.buffer.strip())
            self.capture = None

def local(url):
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or u.netloc not in ("tipsyplay.com", "www.tipsyplay.com"):
        return None
    path = ROOT / unquote(u.path).lstrip("/")
    if not path.resolve().is_relative_to(ROOT): return None
    if path.is_dir() or u.path.endswith("/"): path /= "index.html"
    return path

def main():
    tree = ET.parse(ROOT / "sitemap.xml")
    urls = [e.text.strip() for e in tree.findall("./{*}url/{*}loc") if e.text]
    if not urls: report("sitemap.xml", "No URLs")
    if len(urls) != len(set(urls)): report("sitemap.xml", "Duplicate URLs")
    titles = {}
    for url in urls:
        p = local(url)
        if not p or not p.is_file():
            report(url, "Sitemap target missing"); continue
        if not url.startswith(ORIGIN + "/") or url.endswith("/index.html"):
            report(url, "Non-preferred sitemap URL")
        page = read_page(p)
        if page is None: continue
        if len(page.title) != 1 or not page.title[0]: report(url, "Missing or multiple titles")
        else:
            key = page.title[0].casefold()
            if key in titles: report(url, f"Duplicate title also used by {titles[key]}", False)
            titles[key] = url
        if len(page.description) != 1 or not page.description[0].strip(): report(url, "Missing or multiple descriptions")
        if page.canonical != [url]: report(url, f"Canonical mismatch: {page.canonical}")
        if any(re.search(r"\b(noindex|none)\b", v, re.I) for v in page.robots): report(url, "Indexable sitemap page has noindex")
        if page.h1 != 1: report(url, f"Expected one H1; found {page.h1}", False)
        if not page.schemas: report(url, "No JSON-LD", False)
        for schema in page.schemas:
            try: json.loads(schema)
            except ValueError as e: report(url, f"Invalid JSON-LD: {e}")
        for href in set(page.links + page.images):
            target = urljoin(url, href)
            f = local(target)
            if f is not None and not f.is_file():
                report(url, f"Missing local target: {href}", False)
            if href in page.links and urlsplit(target).path.endswith("/index.html"):
                report(url, f"Noncanonical internal link: {href}", False)
    sw = (ROOT / "sw.js").read_text()
    m = re.search(r"const FILES\s*=\s*(\[[^\n]*\])", sw)
    if m:
        for asset in json.loads(m.group(1)):
            f = local(urljoin(ORIGIN + "/", asset))
            if f is None or not f.is_file(): report("sw.js", f"Missing precache asset: {asset}")
    else: report("sw.js", "Could not inspect precache list", False)
    for p in sorted(ROOT.rglob("*.html")):
        if any(part in (".git", "tools", "docs", "tests", "private") for part in p.relative_to(ROOT).parts): continue
        canonical_url = ORIGIN + "/" + p.relative_to(ROOT).as_posix()
        if canonical_url.endswith("/index.html"): canonical_url = canonical_url[:-len("index.html")]
        if canonical_url in urls: continue
        page = read_page(p)
        if page is None: continue
        if page.canonical == [canonical_url] and not any("noindex" in v.lower() for v in page.robots):
            report(p.relative_to(ROOT), "Self-canonical page absent from sitemap", False)
    for w in sorted(set(warnings)): print("WARN", w)
    for e in sorted(set(errors)): print("ERROR", e)
    print(f"Checked {len(urls)} sitemap URLs: {len(set(errors))} errors, {len(set(warnings))} warnings")
    return bool(errors)

if __name__ == "__main__":
    sys.exit(main())
