"""Shared HTTP for the fetch scripts: a disk cache, retries, and per-host pacing.

Every response is kept under tools/.cache/ (git ignores it), so re-running a script,
or a later session, doesn't download the same thing again. `ttl` says how long a
cached copy is good for: None means forever (a filed 10-K or a past year's PDF
doesn't change), a number of seconds suits index pages and APIs that revise.

    from _fetch import get, get_json, get_text
    get_json(url, ttl=7 * 86400)

Set ATLAS_NO_CACHE=1 to bypass the cache for a run. Set ATLAS_USER_AGENT to send
your own User-Agent (SEC asks automated clients to include a contact).
"""
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".cache")
UA = os.environ.get("ATLAS_USER_AGENT", "supply-chain-atlas research script")
# Seconds between calls. GDELT asks for one call per 5 s and answers 429 otherwise.
MIN_GAP = {"comtradeapi.un.org": 1.5, "www.sec.gov": 0.2, "data.sec.gov": 0.2,
           "api.gdeltproject.org": 6.0}
DEFAULT_GAP = 1.0
_last = {}


class FetchError(Exception):
    pass


def _path(url, data=None):
    # A POST body is part of what was asked, so it's part of the key.
    h = hashlib.sha1(url.encode() + (b"\0" + data if data else b"")).hexdigest()
    host = urllib.parse.urlparse(url).netloc or "local"
    return os.path.join(CACHE, host, h[:2], h)


def cached(url):
    """Path of the cached copy of url, or None."""
    p = _path(url)
    return p if os.path.exists(p) else None


def get(url, ttl=None, headers=None, retries=5, quota_wait=0, empty_ok=False, data=None):
    """Bytes at url, from the cache when fresh enough.

    quota_wait: seconds to keep waiting (5 minutes at a time) on HTTP 403/429 that
    mean "out of quota" before giving up. empty_ok: by default an empty body is
    retried, since some APIs (INFORM) send one for a valid request under load.
    """
    # Some image URLs carry non-ASCII file names (TrendForce's Chinese ones).
    url = urllib.parse.quote(url, safe=":/?&=%#+,;@~!$'()*[]")
    p = _path(url, data)
    if os.environ.get("ATLAS_NO_CACHE") != "1" and os.path.exists(p):
        if ttl is None or time.time() - os.path.getmtime(p) < ttl:
            with open(p, "rb") as f:
                return f.read()
    host = urllib.parse.urlparse(url).netloc
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})})
    waited, attempt, err = 0, 0, None
    while attempt < retries:
        gap = MIN_GAP.get(host, DEFAULT_GAP) - (time.time() - _last.get(host, 0))
        if gap > 0:
            time.sleep(gap)
        _last[host] = time.time()
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                body = r.read()
            if body or empty_ok:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p + ".tmp", "wb") as f:
                    f.write(body)
                os.replace(p + ".tmp", p)
                return body
            err = "empty body"
        except urllib.error.HTTPError as e:
            err = "HTTP {}".format(e.code)
            # Python 3.9's urllib doesn't follow 308 (permanent redirect); follow it once.
            if e.code == 308 and e.headers.get("Location") and data is None:
                loc = urllib.parse.urljoin(url, e.headers["Location"])
                req = urllib.request.Request(loc, headers={"User-Agent": UA, **(headers or {})})
                attempt += 1
                continue
            if e.code in (403, 429) and waited < quota_wait:
                print("  {}: {}, waiting 5 minutes".format(host, err), flush=True)
                time.sleep(300)
                waited += 300
                continue
            if e.code in (401, 403, 404):
                break          # not transient: retrying only hammers the server
        except Exception as e:          # noqa: BLE001  (timeouts, resets)
            err = str(e)
        time.sleep(2 + 2 * attempt)
        attempt += 1
    raise FetchError("{}: {}".format(url, err))


def get_text(url, **kw):
    return get(url, **kw).decode("utf-8", "replace")


def get_json(url, **kw):
    return json.loads(get(url, **kw))


def download(url, **kw):
    """Fetch url into the cache and return the local path (for PDFs and images)."""
    get(url, **kw)
    return _path(urllib.parse.quote(url, safe=":/?&=%#+,;@~!$'()*[]"))
