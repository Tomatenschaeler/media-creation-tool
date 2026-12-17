"""Web research for the chat assistant (only when the user switched it on): a search and a page reader, stdlib only.

Search goes to DuckDuckGo's HTML page (no API key), with Wikipedia as fallback. Pages are fetched as text only;
addresses in the local network are refused, so a prompt (e.g. through the WebUI) cannot make the assistant read
the router or other devices at home."""
import ipaddress, json, re, socket, urllib.parse, urllib.request
from html.parser import HTMLParser

import models

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) media-creation-tool"
MAX_BYTES = 1_500_000
PAGE_CHARS = 5000

TOOLS = {
    "web_search": ("Sucht im Internet und liefert Titel, Adresse und Auszug der besten Treffer. Für aktuelle Fakten, "
                   "Songtexte-Themen, Personen, Ereignisse, Preise oder alles, was du nicht sicher weißt.",
                   {"type": "object", "properties": {"query": {"type": "string", "description": "Suchanfrage, kurz und präzise"}},
                    "required": ["query"]}),
    "read_webpage": ("Liest den Text einer Webseite (Adresse aus web_search), um Details nachzulesen.",
                     {"type": "object", "properties": {"url": {"type": "string", "description": "http(s)-Adresse"}},
                      "required": ["url"]}),
}


def _public(host: str) -> bool:
    """True only if every address the host resolves to is on the public internet."""
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if not ip.is_global:
            return False
    return bool(infos)


def _get(url: str, data: bytes | None = None) -> tuple[bytes, str]:
    """Body (capped) and content type. Redirects are followed by urllib; each target is checked again."""
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname or not _public(u.hostname):
        raise ValueError(models.t("Adresse nicht erlaubt (nur öffentliche http/https-Seiten): ",
                                  "Address not allowed (public http/https pages only): ") + url)
    if models.SSL_ERROR:  # same fallback as the model downloads
        args = ["-sS", "--max-filesize", str(MAX_BYTES), "--proto", "=http,https", "-m", "30"]
        return models._curl(*args, *(["--data-binary", data.decode()] if data else []), url), "text/html"
    req = urllib.request.Request(url, data, {"User-Agent": UA, "Accept-Language": "de,en;q=0.8"})
    opener = urllib.request.build_opener(_CheckedRedirect)
    with opener.open(req, timeout=30) as r:
        return r.read(MAX_BYTES), r.headers.get("Content-Type", "")


class _CheckedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = urllib.parse.urlparse(newurl).hostname or ""
        if not _public(host):
            raise ValueError("redirect to a non-public address: " + newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _decode(body: bytes, ctype: str) -> str:
    m = re.search(r"charset=([\w-]+)", ctype or "") or re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', body[:4000])
    enc = m.group(1) if m else "utf-8"
    enc = enc.decode() if isinstance(enc, bytes) else enc
    try:
        return body.decode(enc, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


# ---------- search ----------

class _DdgParser(HTMLParser):
    """Collects (title, url, snippet) from html.duckduckgo.com result markup."""

    def __init__(self):
        super().__init__()
        self.results, self._field = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class") or ""
        if tag == "a" and "result__a" in cls:
            self.results.append({"title": "", "url": _unwrap(a.get("href", "")), "snippet": ""})
            self._field = "title"
        elif "result__snippet" in cls and self.results:
            self._field = "snippet"

    def handle_endtag(self, tag):
        if tag in ("a", "td", "div"):
            self._field = None

    def handle_data(self, data):
        if self._field and self.results:
            self.results[-1][self._field] += data


def _unwrap(href: str) -> str:
    """DuckDuckGo wraps result links as //duckduckgo.com/l/?uddg=<target>."""
    q = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
    return q["uddg"][0] if "uddg" in q else ("https:" + href if href.startswith("//") else href)


def _ddg(query: str) -> list:
    body, ctype = _get("https://html.duckduckgo.com/html/", urllib.parse.urlencode({"q": query}).encode())
    p = _DdgParser()
    p.feed(_decode(body, ctype))
    return [r for r in p.results if r["url"].startswith("http") and "duckduckgo.com/y.js" not in r["url"]]


def _wikipedia(query: str) -> list:
    lang = "en" if models.EN else "de"
    url = f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": 6})
    body, _ = _get(url)
    hits = json.loads(body)["query"]["search"]
    return [{"title": h["title"], "url": f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(h["title"].replace(" ", "_")),
             "snippet": re.sub(r"<[^>]+>", "", h.get("snippet", ""))} for h in hits]


def search(query: str, n: int = 6) -> str:
    results, errors = [], []
    for engine in (_ddg, _wikipedia):
        try:
            results = engine(query)
        except Exception as e:  # blocked, offline, changed markup: try the next one
            errors.append(f"{engine.__name__.strip('_')}: {e}")
            continue
        if results:
            break
    if not results:
        return models.t("Keine Treffer.", "No results.") + (" (" + "; ".join(errors) + ")" if errors else "")
    return "\n\n".join(f"[{i}] {' '.join(r['title'].split())}\n{r['url']}\n{' '.join(r['snippet'].split())[:300]}"
                       for i, r in enumerate(results[:n], 1))


# ---------- page text ----------

class _TextParser(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "aside", "template"}
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "section", "article", "pre", "blockquote"}

    def __init__(self):
        super().__init__()
        self.parts, self.title, self._skip, self._in_title = [], "", 0, False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)


def read(url: str) -> str:
    body, ctype = _get(url)
    if ctype and not any(t in ctype for t in ("html", "text/plain", "xml")):
        return models.t(f"Kein Text ({ctype}).", f"Not text ({ctype}).")
    text = _decode(body, ctype)
    if "html" in (ctype or "html"):
        p = _TextParser()
        p.feed(text)
        title = " ".join(p.title.split())
        text = (title + "\n\n" if title else "") + "".join(p.parts)
    lines = [" ".join(line.split()) for line in text.splitlines()]
    text = "\n".join(line for line in lines if len(line) > 1)
    return text[:PAGE_CHARS] + (" …" if len(text) > PAGE_CHARS else "")


def run(name: str, args: dict) -> str:
    return search(str(args.get("query", ""))) if name == "web_search" else read(str(args.get("url", "")))
