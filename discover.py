"""
Finds a company's job system automatically, starting from its website.

It opens the company's careers page, looks for links to (or signs of) the job
system that actually holds the listings, and returns the settings the scanner
needs. Results are cached in discovered.json so this only runs occasionally.
"""

import json
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

CAREER_LINK_WORDS = re.compile(r"career|job|opening|opportunit|join|search|position|work[- ]with|hiring", re.I)

WD_RE = re.compile(r"https?://([\w-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?([\w-]+)")
WDSITE_RE = re.compile(r"https?://(wd\d+)\.myworkdaysite\.com/(?:[a-z]{2}-[A-Z]{2}/)?recruiting/([\w-]+)/([\w-]+)")
ORACLE_RE = re.compile(r"https?://([\w.-]+)/hcmUI/CandidateExperience/[a-z]{2}(?:-[A-Z]{2})?/sites/([\w-]+)")
ICIMS_RE = re.compile(r"https?://([\w-]+\.icims\.com)")
GH_RE = re.compile(r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=)?([\w-]+)")
LEVER_RE = re.compile(r"jobs\.lever\.co/([\w-]+)")
TB_ORG_RE = re.compile(r"/search-jobs/[^\"'<>\s]*?/(\d{2,6})/\d+|data-org-id=[\"'](\d{2,6})[\"']|\"orgId\"\s*:\s*\"?(\d{2,6})")
PHENOM_REF_RE = re.compile(r"[\"']refNum[\"']\s*:\s*[\"']([\w-]+)[\"']")
EIGHTFOLD_DOMAIN_RE = re.compile(r"[\"']domain[\"']\s*:\s*[\"']([\w.-]+\.[a-z]{2,})[\"']")
SITE_NUMBER_RE = re.compile(r"siteNumber[\"'=:\s]+[\"']?(CX_\d+)")

BAD_WD_SITES = {"wday", "en-US", "job", "jobs", "login", "userHome"}


def candidate_urls(domain):
    d = domain.lower().strip().rstrip("/")
    if d.startswith(("careers.", "jobs.")) or d.endswith((".jobs", ".careers")) or "careers" in d.split(".")[0]:
        return [f"https://{d}"]
    bare = d[4:] if d.startswith("www.") else d
    return [f"https://careers.{bare}", f"https://jobs.{bare}", f"https://www.{bare}/careers",
            f"https://{bare}/careers", f"https://www.{bare}/en/careers", f"https://www.{bare}/about/careers",
            f"https://www.{bare}/company/careers", f"https://www.{bare}/us/en/careers"]


def detect(url, html, get):
    """Look at one page and return scanner settings if it reveals the job system."""
    text = html or ""
    blob = url + " " + text

    m = WD_RE.search(blob)
    if m and m.group(3) not in BAD_WD_SITES:
        tenant, wd, site = m.groups()
        return {"type": "workday", "host": f"https://{tenant}.{wd}.myworkdayjobs.com",
                "tenant": tenant, "site": site}
    m = WDSITE_RE.search(blob)
    if m:
        wd, tenant, site = m.groups()
        host = f"https://{wd}.myworkdaysite.com"
        return {"type": "workday", "host": host, "tenant": tenant, "site": site,
                "public_base": f"{host}/recruiting/{tenant}/{site}"}

    m = ORACLE_RE.search(blob)
    if m:
        host, site = m.groups()
        site_number = site if re.fullmatch(r"CX_\d+", site) else None
        if not site_number:
            sm = SITE_NUMBER_RE.search(text)
            if not sm:
                try:
                    sm = SITE_NUMBER_RE.search(get(f"https://{host}/hcmUI/CandidateExperience/en/sites/{site}").text)
                except Exception:
                    sm = None
            site_number = sm.group(1) if sm else "CX_1"
        return {"type": "oracle", "host": f"https://{host}", "site_number": site_number, "site_path": site}

    m = ICIMS_RE.search(blob)
    if m and not m.group(1).startswith(("www.", "cdn")):
        return {"type": "icims", "host": f"https://{m.group(1)}"}

    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    low = text.lower()

    if "phenompeople" in low or "phapp" in low:
        m = PHENOM_REF_RE.search(text)
        if m:
            lang = re.match(r"^(/[a-z]{2}/[a-z]{2})(?:/|$)", p.path)
            return {"type": "phenom", "host": base, "ref_num": m.group(1),
                    "lang_path": lang.group(1) if lang else "/us/en"}

    if "rmkcdn" in low or ("successfactors" in low and "jobtitle-link" in low):
        return {"type": "rmk", "host": base}

    m = TB_ORG_RE.search(text)
    if m and ("tbcdn" in low or "radancy" in low or "/search-jobs" in low):
        org = next(g for g in m.groups() if g)
        lang = "/en" if re.search(r"[\"']/en/search-jobs", text) else ""
        return {"type": "talentbrew", "host": base, "org_id": org, "lang_prefix": lang}

    if "eightfold" in low:
        m = EIGHTFOLD_DOMAIN_RE.search(text)
        if m:
            return {"type": "eightfold", "host": base, "domain": m.group(1)}

    m = GH_RE.search(blob)
    if m and m.group(1) not in ("embed", "js"):
        return {"type": "greenhouse", "token": m.group(1)}
    m = LEVER_RE.search(blob)
    if m:
        return {"type": "lever", "company": m.group(1)}
    return None


def follow_links(url, html, limit=8):
    """Links on a careers page that probably lead to the job search."""
    soup = BeautifulSoup(html or "", "html.parser")
    host = urlparse(url).netloc.split(".")[-2:]  # registered domain
    out, seen = [], set()
    for a in soup.find_all(["a", "iframe"]):
        href = a.get("href") or a.get("src") or ""
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        full = urljoin(url, href)
        label = (a.get_text(" ", strip=True) or "") + " " + full
        if not CAREER_LINK_WORDS.search(label):
            continue
        netloc = urlparse(full).netloc
        same_company = netloc.split(".")[-2:] == host
        known_ats = re.search(r"myworkday|oraclecloud|icims|greenhouse|lever\.co|eightfold|successfactors|phenom|taleo|ultipro|adp", full)
        if (same_company or known_ats) and full not in seen:
            seen.add(full)
            out.append(full)
        if len(out) >= limit:
            break
    return out


def discover(company, get):
    """Return (settings, careers_url, reason)."""
    tried = []
    for start in ([company["careers_url"]] if company.get("careers_url") else []) + candidate_urls(company["domain"]):
        try:
            r = get(start, headers={"Accept": "text/html"})
        except Exception as e:
            tried.append(f"{start}: {type(e).__name__}")
            continue
        final = r.url
        found = detect(final, r.text, get)
        if found:
            return found, final, "found on careers page"
        for link in follow_links(final, r.text):
            # a link straight to a job system is enough
            found = detect(link, "", get)
            if found:
                return found, final, "found via link"
        for link in follow_links(final, r.text, limit=4):
            try:
                r2 = get(link, headers={"Accept": "text/html"})
            except Exception:
                continue
            found = detect(r2.url, r2.text, get)
            if found:
                return found, final, "found one click in"
        return None, final, "careers page found, but its job system wasn't recognized"
    return None, "", "no careers page found (" + "; ".join(tried[:3]) + ")"


def load_cache(path):
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def save_cache(path, cache):
    path.write_text(json.dumps(cache, indent=1, sort_keys=True))
