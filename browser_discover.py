"""
Second-chance discovery with a real (headless) Chrome browser.

Many big companies build their careers page with scripts, or block simple automated
visits, so the plain page download in discover.py sees nothing useful. Here we open the
page in a real browser, let its scripts run, and look at both the finished page and every
web address the page contacted (job systems like Workday or Phenom show up there).

Only used for companies whose job system wasn't found the normal way, and the result is
cached, so it adds a few minutes to a run at most.
"""

import re
import time
from urllib.parse import urlparse

import discover as disc

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
PAGE_TIMEOUT_MS = 20000
SETTLE_MS = 2500          # time for the page's scripts to load the job system
MAX_PAGES_PER_COMPANY = 6
COMPANY_SECONDS = 100     # give up on a company after this long
NOISE_HOSTS = re.compile(r"google|gstatic|doubleclick|facebook|fbcdn|linkedin|twitter|onetrust|cookielaw|"
                         r"adobedtm|demdex|omtrdc|hotjar|bing|yahoo|tiktok|pinterest|cloudflareinsights|"
                         r"newrelic|nr-data|segment|optimizely|qualtrics|youtube|vimeo|akamai|typekit|"
                         r"fonts|cdn\.jsdelivr|cloudfront|trustarc|evidon|clarity|quantserve|criteo|"
                         r"adsrvr|taboola|outbrain|branch\.io|sentry|datadoghq|dynatrace|tealium", re.I)

last_hosts = {}   # company name -> other web addresses its careers page contacted (for troubleshooting)


def available():
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except ImportError:
        return False


def _visit(page, url):
    """Open a page, let it settle, return (final_url, html, contacted_urls)."""
    contacted = []
    handler = lambda req: contacted.append(req.url)   # noqa: E731
    page.on("request", handler)
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
        try:
            page.wait_for_load_state("networkidle", timeout=6000)
        except Exception:
            pass
        page.wait_for_timeout(SETTLE_MS)
        html = page.content()
        # frames (some careers pages show the job system inside an embedded frame)
        for f in page.frames[1:]:
            contacted.append(f.url)
        return page.url, html, contacted
    finally:
        page.remove_listener("request", handler)


def _check(url, html, contacted, get):
    # the finished page first, then every address the page contacted
    found = disc.detect(url, html, get)
    if found:
        return found
    for u in contacted:
        if NOISE_HOSTS.search(urlparse(u).netloc):
            continue
        found = disc.detect(u, "", get)
        if found:
            return found
    return None


def discover_one(ctx, company, careers_url, get):
    """Return (settings, careers_url, reason)."""
    starts = [careers_url] if careers_url else []
    starts += [u for u in disc.candidate_urls(company["domain"])[:3] + [f"https://www.{company['domain']}"]
               if u not in starts]
    page = ctx.new_page()
    hosts, visited, best_page = set(), 0, ""
    t0 = time.time()
    out_of_time = lambda: time.time() - t0 > COMPANY_SECONDS   # noqa: E731
    try:
        for start in starts:
            if visited >= MAX_PAGES_PER_COMPANY or out_of_time():
                break
            try:
                url, html, contacted = _visit(page, start)
                visited += 1
            except Exception:
                continue
            hosts |= {urlparse(u).netloc for u in contacted}
            found = _check(url, html, contacted, get)
            if found:
                return found, url, "found by opening the careers page in a browser"
            if not re.search(r"career|job", url + html[:20000], re.I):
                continue
            best_page = best_page or url
            # click through to the job search (up to two clicks)
            frontier = [(url, html)]
            for depth in (1, 2):
                nxt = []
                for purl, phtml in frontier:
                    for link in disc.follow_links(purl, phtml, limit=6)[:3]:
                        if visited >= MAX_PAGES_PER_COMPANY or out_of_time():
                            break
                        found = disc.detect(link, "", get)
                        if found:
                            return found, url, "found by opening the careers page in a browser"
                        try:
                            u2, h2, c2 = _visit(page, link)
                            visited += 1
                        except Exception:
                            continue
                        hosts |= {urlparse(u).netloc for u in c2}
                        found = _check(u2, h2, c2, get)
                        if found:
                            return found, url, f"found by opening the careers page in a browser ({depth} click)"
                        nxt.append((u2, h2))
                frontier = nxt
            break
        return None, best_page, "browser: careers page opened, but its job system wasn't recognized"
    finally:
        last_hosts[company["name"]] = sorted(h for h in hosts if h and not NOISE_HOSTS.search(h))
        try:
            page.close()
        except Exception:
            pass


def _worker(items, get, deadline, log, out):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-blink-features=AutomationControlled"])
        ctx = browser.new_context(user_agent=UA, locale="en-US", viewport={"width": 1366, "height": 900})
        ctx.set_default_timeout(PAGE_TIMEOUT_MS)
        # skip images, video and fonts: they aren't needed to find the job system and slow pages down
        ctx.route("**/*", lambda route: route.abort() if route.request.resource_type in ("image", "media", "font")
                  else route.continue_())
        for company, careers_url in items:
            if time.time() > deadline:
                break   # out of time this run; these companies are tried again next run
            t = time.time()
            try:
                cfg, url, reason = discover_one(ctx, company, careers_url, get)
            except Exception as e:
                cfg, url, reason = None, careers_url, f"browser error: {type(e).__name__}"
            log(f"  browser: {company['name']}: {cfg['type'] if cfg else 'not found'} ({time.time() - t:.0f}s)")
            out.append((company, cfg, url, reason))
        browser.close()


def discover_many(items, get, workers=4, minutes=20, log=print):
    """items: list of (company, careers_url). Returns [(company, settings, careers_url, reason)].
    Runs a few browsers side by side, and stops starting new companies after `minutes`."""
    from concurrent.futures import ThreadPoolExecutor
    deadline = time.time() + minutes * 60
    out = []
    chunks = [items[i::workers] for i in range(workers)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for f in [pool.submit(_worker, ch, get, deadline, log, out) for ch in chunks if ch]:
            try:
                f.result()
            except Exception as e:
                log(f"  browser worker stopped: {type(e).__name__}: {e}")
    return out
