"""Fail a Pages deployment if a public link, example, structured data or language variant is missing."""
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

OUT = Path(__file__).resolve().parents[1] / "_site"
BASE = "/doc-compression-skill/"
ORIGIN = "https://fedeclavero.github.io"
sitemap_tree = ET.parse(OUT / "sitemap.xml")
url_nodes = list(sitemap_tree.iterfind(".//{*}url"))
urls = {node.find("{*}loc").text for node in url_nodes}
assert len(urls) == 8
for node in url_nodes:
    lastmod = node.find("{*}lastmod")
    assert lastmod is not None and lastmod.text, "Missing <lastmod> in sitemap.xml"

robots_text = (OUT / "robots.txt").read_text(encoding="utf-8")
assert f"Sitemap: {ORIGIN}{BASE}sitemap.xml" in robots_text
for bot in ["Googlebot", "Google-Extended", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "GPTBot", "PerplexityBot", "ClaudeBot", "Claude-SearchBot", "anthropic-ai", "Applebot-Extended"]:
    assert f"User-agent: {bot}" in robots_text, f"Missing bot rule: {bot}"

assert (OUT / "llms.txt").is_file() and (OUT / "llms-full.txt").is_file()
llms_text = (OUT / "llms.txt").read_text(encoding="utf-8")
assert llms_text.startswith("# DocPress\n") and "\n> " in llms_text and "\n## " in llms_text

titles = set()
descriptions = set()


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self._in_details = False
        self._capture = None
        self._buf = []
        self._current_q = None
        self.faqs = []

    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        self.tags.append((tag, attr_dict))
        if tag == "details":
            self._in_details = True
            self._current_q = None
        elif self._in_details and tag in ("summary", "p"):
            self._capture = tag
            self._buf = []

    def handle_data(self, data):
        if self._capture:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if self._capture == tag:
            text = "".join(self._buf).strip()
            if tag == "summary":
                self._current_q = text
            elif tag == "p" and self._current_q is not None:
                self.faqs.append((self._current_q, text))
            self._capture = None
            self._buf = []
        elif tag == "details":
            self._in_details = False

    def values(self, tag, key, **where):
        return [a[key] for t, a in self.tags if t == tag and key in a and
                all(a.get(k) == v for k, v in where.items())]


for url in urls:
    assert url.startswith(ORIGIN + BASE)
    file = OUT / url.removeprefix(ORIGIN + BASE) / "index.html"
    text = file.read_text(encoding="utf-8")
    page = Page()
    page.feed(text)
    assert text.count("<h1>") == 1
    titles.add(text.split("<title>")[1].split("</title>")[0])
    descriptions.add(page.values("meta", "content", name="description")[0])
    assert page.values("meta", "content", name="google-site-verification")
    assert page.values("meta", "content", name="robots")
    assert page.values("link", "href", rel="canonical") == [url]
    assert set(page.values("link", "hreflang")) == {"en", "es", "x-default"}
    hreflang_urls = {a["href"] for t, a in page.tags if t == "link" and a.get("rel") == "alternate" and "hreflang" in a}
    assert hreflang_urls <= urls
    assert len(page.values("img", "src")) == len(page.values("img", "alt"))
    graph = json.loads(text.split('type="application/ld+json">')[1].split("</script>")[0])
    nodes = graph["@graph"]
    assert nodes[0]["url"] == url
    assert nodes[0].get("dateModified")
    types = {n["@type"] for n in nodes}
    assert {"WebSite", "Person", "SoftwareApplication", "SoftwareSourceCode"} <= types
    if url in (ORIGIN + BASE, ORIGIN + BASE + "es/"):
        faq_nodes = [n for n in nodes if n["@type"] == "FAQPage"]
        assert len(faq_nodes) == 1
        schema_faqs = [(q["name"], q["acceptedAnswer"]["text"]) for q in faq_nodes[0]["mainEntity"]]
        assert len(schema_faqs) >= 4
        assert schema_faqs == page.faqs, f"FAQPage mismatch on {url}"
    if url.endswith("commands/"):
        assert len(page.values("article", "id")) == 28
    refs = [a[key] for tag,a in page.tags for key in ("href","src") if key in a]
    for ref in refs + page.values("meta", "content", property="og:image") + page.values("meta", "content", name="twitter:image"):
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
            assert f'id="{loc.fragment}"' in target.read_text(encoding="utf-8"), ref
assert len(titles) == len(descriptions) == len(urls)
print("Checked all eight HTML pages, links, robots.txt, sitemap.xml, llms.txt, structured data, FAQ sync, translations and command counts.")
