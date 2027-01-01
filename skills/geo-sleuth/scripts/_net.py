"""HTTP helpers shared by service clients, and the check on which sites this skill may contact.

Every request goes through check_url() first. The block and allow lists are in config/network.json. An entry covers
a domain and its subdomains, block wins over allow, and a site in neither list is refused.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

PROXY_HELP = "proxy URL or 'direct'"
CONFIG = Path(__file__).resolve().parent.parent / "config" / "network.json"
_ENTRY = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)*")


def load_config(path: Path = CONFIG) -> tuple[frozenset[str], frozenset[str], tuple[str, ...]]:
    """(block, allow, browser) domains. A missing file, list or a malformed entry stops the script: a typo must not open or drop a rule."""
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
        lists = [[str(k).strip().lower() for k in cfg[name] if not k.startswith("_")] for name in ("block", "allow", "browser")]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise SystemExit(f"Cannot read {path}: {type(e).__name__}: {e}. It needs the lists block, allow and browser.") from None
    for name, entries in zip(("block", "allow", "browser"), lists):
        bad = [e for e in entries if not (_ENTRY.fullmatch(e) or (e == "*" and name == "allow"))]
        if bad:
            raise SystemExit(f"{path}: {name} has entries that are not domains: {', '.join(bad)}. Write ru or example.com, without https://, *. or a path.")
    return frozenset(lists[0]), frozenset(lists[1]), tuple(lists[2])


BLOCK, ALLOW, BROWSER_DOMAINS = load_config()


def _listed(host: str, domains) -> bool:
    """True if host is one of the domains or a subdomain of one."""
    parts = host.split(".")
    return any(".".join(parts[i:]) in domains for i in range(len(parts)))


def is_blocked(host: str) -> bool:
    return _listed(host.lower().rstrip("."), BLOCK)


def is_allowed(host: str) -> bool:
    """Block wins. "*" in allow covers public host names only, never an IP address or a local name."""
    host = host.lower()
    if not _ENTRY.fullmatch(host) or is_blocked(host):
        return False
    public = "." in host and not host.rsplit(".", 1)[1].isdigit() and not host.endswith((".local", ".internal", ".localhost", ".lan"))
    return _listed(host, ALLOW) or ("*" in ALLOW and public)


# Offline tests put a loopback "host:port" here; empty in normal use
_TEST_HOSTS: set[str] = set()


class BlockedHost(RuntimeError):
    """The URL is not https, or its host is blocked or not allowed."""


def check_url(url: str) -> str:
    """Return url if the skill may fetch it, else raise BlockedHost. Call this before every request."""
    try:
        u = urlsplit(url)
        host, port = (u.hostname or "").lower(), u.port
    except ValueError:
        raise BlockedHost("refused a malformed URL") from None
    if u.netloc in _TEST_HOSTS:
        return url
    if u.scheme != "https" or u.username is not None or port not in (None, 443) or not is_allowed(host):
        why = "on the block list" if is_blocked(host) else "not an approved https host"
        raise BlockedHost(f"refused {u.scheme or '?'}://{host or '?'}: {why} (see config/network.json)")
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
    return u.scheme in ("https", "wss") and _listed(host, BROWSER_DOMAINS) and not is_blocked(host)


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
