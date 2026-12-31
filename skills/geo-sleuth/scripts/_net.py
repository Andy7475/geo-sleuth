"""HTTP helpers shared by service clients, and the list of hosts this skill may contact.

Every request goes through check_url() first. A host that is not listed below is refused, so a new or changed
endpoint has to be added here, where it can be reviewed. Services are in the UK, Europe or the US only.
"""
from __future__ import annotations

import os
import subprocess
from urllib.parse import urlsplit

PROXY_HELP = "proxy URL or 'direct'"

# Exact host names the scripts may fetch from: host -> operator
ALLOWED_HOSTS = {
    "overpass.atownsend.org.uk": "Overpass, Britain and Ireland only (UK, OSM volunteer)",
    "overpass-api.de": "Overpass (Germany, FOSSGIS)",
    "overpass.private.coffee": "Overpass (Austria, Private.coffee)",
    "nominatim.openstreetmap.org": "place search (OpenStreetMap Foundation, UK)",
    "photon.komoot.io": "place search (Germany, komoot)",
    "mt1.google.com": "satellite tiles (US, Google)",
    "maps.googleapis.com": "Street View lookup (US, Google)",
    "streetviewpixels-pa.googleapis.com": "Street View images (US, Google)",
    "www.google.com": "Street View coverage (US, Google)",
    "server.arcgisonline.com": "satellite tiles (US, Esri)",
    "s3.amazonaws.com": "elevation tiles (US, Amazon)",
    "huggingface.co": "model weights (US, Hugging Face)",
    "www.bing.com": "image and keyword search (US, Microsoft)",
    "www.qwant.com": "keyword image search (France, Qwant)",
    "www.mojeek.com": "keyword search (UK, Mojeek)",
    "en.wikipedia.org": "lookup table source, refresh.py only (US, Wikimedia)",
    "zh.wikipedia.org": "lookup table source, refresh.py only (US, Wikimedia)",
    "raw.githubusercontent.com": "lookup table source, refresh.py only (US, GitHub)",
}

# Domains the reverse-search browser may load from, subdomains included; everything else is blocked
BROWSER_DOMAINS = ("bing.com", "bing.net", "qwant.com", "mojeek.com")

# Offline tests put a loopback "host:port" here; empty in normal use
_TEST_HOSTS: set[str] = set()


class BlockedHost(RuntimeError):
    """The URL is not https, or its host is not on the list."""


def check_url(url: str) -> str:
    """Return url if the skill may fetch it, else raise BlockedHost. Call this before every request."""
    try:
        u = urlsplit(url)
        host, port = (u.hostname or "").lower(), u.port
    except ValueError:
        raise BlockedHost("refused a malformed URL") from None
    if u.netloc in _TEST_HOSTS:
        return url
    if u.scheme != "https" or u.username is not None or port not in (None, 443) or host not in ALLOWED_HOSTS:
        raise BlockedHost(f"refused {u.scheme or '?'}://{host or '?'}: not an approved https host (see ALLOWED_HOSTS in _net.py)")
    return url


def browser_may_load(url: str) -> bool:
    """True for https/wss URLs on BROWSER_DOMAINS and for the page's own data:/blob: URLs."""
    try:
        u = urlsplit(url)
    except ValueError:
        return False
    if u.scheme in ("data", "blob", "about"):
        return True
    host = (u.hostname or "").lower()
    return u.scheme in ("https", "wss") and any(host == d or host.endswith("." + d) for d in BROWSER_DOMAINS)


def resolve_proxy(proxy: str | None = None) -> str | None:
    value = (os.environ.get("GEO_PROXY", "") if proxy is None else proxy).strip()
    return None if value.lower() in ("", "direct") else value


def curl_args(proxy: str | None = None) -> list[str]:
    value = resolve_proxy(proxy)
    # Clear NO_PROXY for an explicit proxy; ignore ambient proxies for direct mode.
    return ["--proxy", value, "--noproxy", ""] if value else ["--noproxy", "*"]


def fetch_bytes(url: str, proxy: str | None = None, timeout: int = 20,
                headers: dict[str, str] | None = None) -> bytes:
    # No -L: a redirect could lead to a host that is not on the list
    cmd = ["curl", "-q", "-fsS", "--max-time", str(timeout), *curl_args(proxy)]
    for name, value in (headers or {}).items():
        cmd += ["-H", f"{name}: {value}"]
    result = subprocess.run(cmd + [check_url(url)], capture_output=True, timeout=timeout + 5)
    if result.returncode:
        raise RuntimeError(f"Request failed (curl exit {result.returncode}); run doctor.py --network to check connectivity.")
    return result.stdout


def model_proxy_env(proxy: str | None = None) -> None:
    """Set the model downloader's process environment before importing its HTTP client."""
    value = resolve_proxy(proxy)
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
                "http_proxy", "https_proxy", "all_proxy", "no_proxy"):
        os.environ.pop(key, None)
    if value:
        os.environ.update(HTTP_PROXY=value, HTTPS_PROXY=value, ALL_PROXY=value)
    else:
        os.environ["NO_PROXY"] = "*"
    os.environ["HF_ENDPOINT"] = "https://huggingface.co"      # ignore an ambient mirror
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["DISABLE_SAFETENSORS_CONVERSION"] = "1"        # don't ask a third-party Space to convert the model
