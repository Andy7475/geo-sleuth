"""Shared Chrome / Playwright Chromium launch: sandboxed, and limited to the search engines in _net.BROWSER_DOMAINS."""
from __future__ import annotations

from _net import BROWSER_DOMAINS, browser_may_load, resolve_proxy

# Chrome's own resolver refuses every other name, which also covers redirects and background requests
_RESOLVER = "MAP * ~NOTFOUND , " + " , ".join(f"EXCLUDE {d} , EXCLUDE *.{d}" for d in BROWSER_DOMAINS)


async def launch_browser(playwright, proxy: str | None = None):
    value = resolve_proxy(proxy)
    # Playwright turns Chromium's sandbox off unless asked; these pages are third-party content, so keep it on
    options = {"headless": True, "timeout": 15000, "chromium_sandbox": True, "args": []}
    if value:
        options["proxy"] = {"server": value.replace("socks5h://", "socks5://")}    # the proxy resolves names; new_context still filters
    else:
        options["args"] += ["--no-proxy-server", f"--host-resolver-rules={_RESOLVER}"]
    errors = []
    for channel in ("chrome", None):
        try:
            browser = await playwright.chromium.launch(
                **({"channel": channel} if channel else {}), **options)
            return browser, "Google Chrome" if channel else "Playwright Chromium"
        except Exception as exc:
            errors.append(f"{channel or 'chromium'}: {str(exc).splitlines()[0]}")
    raise RuntimeError(
        "Neither Google Chrome nor Playwright Chromium could start with its sandbox on. "
        "Run `uvx --from playwright==1.66.0 playwright install chromium` and retry; on Linux, missing system libraries "
        "may require `uvx --from playwright==1.66.0 playwright install --with-deps chromium`. The sandbox does not work as root or where "
        "unprivileged user namespaces are disabled: use a normal user account. "
        + " | ".join(errors))


async def new_context(browser, locale: str = "en-GB"):
    """A throwaway profile (no cookies or sign-ins from the user's browser) that can only load the search engines."""
    ctx = await browser.new_context(viewport={"width": 1400, "height": 1000}, locale=locale,
                                    service_workers="block", accept_downloads=False)

    async def gate(route):
        await (route.continue_() if browser_may_load(route.request.url) else route.abort())

    await ctx.route("**/*", gate)
    return ctx
