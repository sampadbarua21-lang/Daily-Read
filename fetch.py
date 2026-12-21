import calendar, html, json, re
from datetime import datetime, timezone
from urllib.parse import urljoin
from urllib.request import Request, urlopen

import feedparser


def get(url):
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 (personal reader)"})
    return urlopen(request, timeout=30).read()


def load(site):
    """Accepts a feed address or a normal page that links to its feed."""
    page = get(site)
    feed = feedparser.parse(page)
    if feed.entries:
        return feed
    for tag in re.findall(rb"<link[^>]+>", page):
        if re.search(rb"application/(rss|atom)\+xml", tag):
            href = re.search(rb"""href=["']([^"']+)""", tag)
            if href:
                return feedparser.parse(get(urljoin(site, href[1].decode())))
    raise ValueError("no feed found")


def plain(markup):
    markup = re.sub(r"(?is)<(script|style).*?</\1>", "", markup)
    markup = re.sub(r"(?i)</(p|div|li|h\d|blockquote)>|<br\s*/?>", "\n", markup)
    text = html.unescape(re.sub(r"<[^>]+>", "", markup))
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


with open("sites.txt") as f:
    sites = [s.strip() for s in f if s.strip() and not s.startswith("#")]
try:
    with open("articles.json") as f:
        items = {a["url"]: a for a in json.load(f)["articles"]}
except (OSError, ValueError):
    items = {}

now = datetime.now(timezone.utc).replace(microsecond=0)
failed = []
for site in sites:
    if not site.startswith("http"):
        site = "https://" + site
    try:
        feed = load(site)
        for e in feed.entries[:15]:
            url = e.get("link", "")
            if not url.startswith(("http://", "https://")) or url in items:
                continue
            t = e.get("published_parsed") or e.get("updated_parsed")
            date = datetime.fromtimestamp(calendar.timegm(t), timezone.utc) if t else now
            body = e.content[0].value if e.get("content") else e.get("summary", "")
            items[url] = {
                "url": url,
                "title": plain(e.get("title", "Untitled")),
                "source": feed.feed.get("title", site),
                "date": date.isoformat(),
                "body": plain(body),
            }
    except Exception as error:
        print(site, error)
        failed.append(site)

articles = sorted(items.values(), key=lambda a: a["date"], reverse=True)[:300]
with open("articles.json", "w") as f:
    json.dump({"articles": articles, "failed": failed}, f, ensure_ascii=False)
print(len(articles), "articles,", len(failed), "sites failed")
