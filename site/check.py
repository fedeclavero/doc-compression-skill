"""Fail a Pages deployment if a public link, example or language variant is missing."""
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

OUT = Path(__file__).resolve().parents[1] / "_site"
BASE = "/doc-compression-skill/"
ORIGIN = "https://fedeclavero.github.io"
urls = {e.text for e in ET.parse(OUT / "sitemap.xml").iterfind(".//{*}loc")}
assert len(urls) == 8
titles = set()
descriptions = set()


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def values(self, tag, key, **where):
        return [a[key] for t, a in self.tags if t == tag and key in a and
                all(a.get(k) == v for k, v in where.items())]


for url in urls:
    assert url.startswith(ORIGIN + BASE)
    file = OUT / url.removeprefix(ORIGIN + BASE) / "index.html"
    text = file.read_text()
    page = Page()
    page.feed(text)
    assert text.count("<h1>") == 1
    titles.add(text.split("<title>")[1].split("</title>")[0])
    descriptions.add(page.values("meta", "content", name="description")[0])
    assert page.values("link", "href", rel="canonical") == [url]
    assert set(page.values("link", "hreflang")) == {"en", "es", "x-default"}
    assert set(page.values("link", "href", rel="alternate")) <= urls
    assert len(page.values("img", "src")) == len(page.values("img", "alt"))
    graph = json.loads(text.split('type="application/ld+json">')[1].split("</script>")[0])
    assert graph["@graph"][0]["url"] == url
    if url.endswith("commands/"):
        assert len(page.values("article", "id")) == 28
    refs = [a[key] for tag,a in page.tags for key in ("href","src") if key in a]
    for ref in refs + page.values("meta", "content", property="og:image"):
        loc = urlsplit(ref)
        if loc.netloc and loc.netloc != urlsplit(ORIGIN).netloc:
            continue
        if loc.path:
            assert loc.path.startswith(BASE), ref
            target = OUT / loc.path.removeprefix(BASE)
            if target.is_dir():
                target /= "index.html"
        else:
            target = file
        assert target.is_file(), (url, target)
        if loc.fragment:
            assert f'id="{loc.fragment}"' in target.read_text(), ref
assert len(titles) == len(descriptions) == len(urls)
print("Checked all eight HTML pages, links, structured data, translations and command counts.")
