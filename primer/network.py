import ipaddress
import json
import socket
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser


MAX_BYTES = 2_000_000


def public_url(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Only public HTTP(S) URLs without credentials are allowed")
    if parsed.port not in (None, 80, 443):
        raise ValueError("Nonstandard port blocked")
    addresses = socket.getaddrinfo(parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("Non-public address blocked")
    return url


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def http_error_308(self, req, fp, code, msg, headers):
        if req.get_method() not in ('GET', 'HEAD'):
            raise urllib.error.HTTPError(req.full_url, code, 'Refusing to replay a side-effecting request', headers, fp)
        return self.http_error_302(req, fp, 301, msg, headers)

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.parts.append(data.strip())


def fetch_document(url):
    public_url(url)
    request = urllib.request.Request(url, headers={"User-Agent": "InvestorPrimer/0.1 (research prototype)",
                                                   "Accept": "text/html,text/plain,application/xhtml+xml"})
    with urllib.request.build_opener(SafeRedirect()).open(request, timeout=25) as response:
        mime = response.headers.get_content_type()
        if mime not in ("text/html", "text/plain", "application/xhtml+xml"):
            raise ValueError("Unsupported document format: " + mime)
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("Document exceeds 2 MB limit")
        raw = body.decode(response.headers.get_content_charset() or "utf-8", errors="replace")
    if mime == "text/plain":
        text = " ".join(raw.split())
    else:
        parser = TextParser()
        parser.feed(raw)
        text = " ".join(" ".join(parser.parts).split())
    if len(text) < 100:
        raise ValueError("Insufficient readable content (possibly JavaScript-only)")
    return text, raw


def notify(url, message):
    if not url:
        return False
    public_url(url)
    payload = json.dumps({"text": message}).encode()
    request = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.build_opener(SafeRedirect()).open(request, timeout=15) as response:
        response.read(1024)
    return True


def heartbeat(url):
    if url:
        public_url(url)
        with urllib.request.build_opener(SafeRedirect()).open(url, timeout=15) as response:
            response.read(1024)