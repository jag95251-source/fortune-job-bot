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

WD_RE = re.compile(r"https?://([\w-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[a-zA-Z]{2}-[a-zA-Z]{2}/)?([\w-]+)")
WDSITE_RE = re.compile(r"https?://(wd\d+)\.myworkdaysite\.com/(?:[a-z]{2}-[A-Z]{2}/)?recruiting/([\w-]+)/([\w-]+)")
ORACLE_RE = re.compile(r"https?://([\w.-]+)/hcmUI/CandidateExperience/[a-z]{2}(?:-[A-Z]{2})?/sites/([\w-]+)")
ICIMS_RE = re.compile(r"https?://([\w-]+\.icims\.com)")
GH_RE = re.compile(r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=)?([\w-]+)")
LEVER_RE = re.compile(r"jobs\.lever\.co/([\w-]+)")
ASHBY_RE = re.compile(r"jobs\.ashbyhq\.com/([\w.-]+)", re.I)
WORKABLE_RE = re.compile(r"apply\.workable\.com/(?!api|j/|static|oops)([a-z0-9][\w-]+)", re.I)
RECRUITEE_RE = re.compile(r"https?://(?!www|app|api)([a-z0-9][\w-]+)\.recruitee\.com", re.I)
BAMBOO_RE = re.compile(r"https?://(?!www|api|app)([a-z0-9][\w-]+)\.bamboohr\.com/(?:careers|jobs)", re.I)
RIPPLING_RE = re.compile(r"ats\.rippling\.com/(?!api|internal|static)([a-z0-9][\w-]+)", re.I)
JOBVITE_RE = re.compile(r"jobs\.jobvite\.com/(?!careers/|static|api)([a-z0-9][\w-]+)", re.I)
PAYLOCITY_RE = re.compile(r"recruiting\.paylocity\.com/recruiting/jobs/(?:All|List)/([0-9a-f-]{36})", re.I)
SR_RE = re.compile(r"(?:jobs|careers)\.smartrecruiters\.com/(?!oneclick|sr-|static|assets)([\w-]+)", re.I)
TB_ORG_RE = re.compile(r"/search-jobs/[^\"'<>\s]*?/(\d{2,6})/\d+|data-org-id=[\"'](\d{2,6})[\"']|\"orgId\"\s*:\s*\"?(\d{2,6})")
PHENOM_REF_RE = re.compile(r"\\?[\"']refNum\\?[\"']\s*:\s*\\?[\"']([\w-]+)")
ORACLE_CUSTOM_RE = re.compile(r"^https?://([\w.-]+)/(?:[a-z]{2}(?:[-_][A-Za-z]{2})?/)?sites/([\w-]+)")
AVATURE_RE = re.compile(r"^(https?://[^/]+/[a-z]{2}_[A-Z]{2}/[\w-]+)")
JOB_SEARCH_WORDS = re.compile(r"search (?:all )?jobs|view (?:all )?jobs|see (?:all )?jobs|find (?:a )?jobs?|explore (?:all )?(?:jobs|roles|opportunities)|"
                              r"open (?:positions|roles)|job openings|current openings|all jobs|browse jobs|job search|apply now", re.I)
EIGHTFOLD_DOMAIN_RE = re.compile(r"\\?[\"']domain\\?[\"']\s*:\s*\\?[\"']([\w.-]+\.[a-z]{2,})")
SITE_NUMBER_RE = re.compile(r"siteNumber[\"'=:\s]+[\"']?(CX_\d+)")

BAD_WD_SITES = {"wday", "en-US", "en-us", "job", "jobs", "login", "userHome"}


def candidate_urls(domain):
    d = domain.lower().strip().rstrip("/")
    if d.startswith(("careers.", "jobs.")) or d.endswith((".jobs", ".careers")) or "careers" in d.split(".")[0]:
        return [f"https://{d}"]
    bare = d[4:] if d.startswith("www.") else d
    return [f"https://careers.{bare}", f"https://jobs.{bare}", f"https://www.{bare}/careers",
            f"https://{bare}/careers", f"https://www.{bare}/en/careers", f"https://www.{bare}/about/careers",
            f"https://www.{bare}/company/careers", f"https://www.{bare}/us/en/careers",
            f"https://www.{bare}/careers/", f"https://www.{bare}/en-us/careers", f"https://www.{bare}",
            f"https://{bare}"]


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

    m = ORACLE_CUSTOM_RE.search(url)
    low0 = text.lower()
    if m and (re.fullmatch(r"CX(?:_\d+)?", m.group(2)) or "candidateexperience" in low0 or "hcmrestapi" in low0
              or "oraclecloud" in low0):
        host, site = m.groups()
        sm = SITE_NUMBER_RE.search(text)
        site_number = sm.group(1) if sm else site
        lang = re.search(r"/([a-z]{2}(?:[-_][A-Za-z]{2})?)/sites/", url)
        api = re.search(r"https?://[\w.-]+\.oraclecloud\.com", text)
        return {"type": "oracle", "host": api.group(0) if api else f"https://{host}", "site_number": site_number,
                "site_path": site,
                "public_job_base": f"https://{host}/{lang.group(1) if lang else 'en'}/sites/{site}/job/"}

    icims = [h for h in dict.fromkeys(ICIMS_RE.findall(blob))
             if not re.match(r"(?:www|cdn|login|internal|employee|intern|storeops|field|cdcm|uscareers-|"
                             r"internalspanish|mobile|hourly|stores?)", h)]
    if icims:
        icims.sort(key=lambda h: (not h.startswith("careers-"), len(h)))
        return {"type": "icims", "host": f"https://{icims[0]}"}

    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    low = text.lower()

    if "jibe" in low and ("/api/jobs" in low or "jibecdn" in low or "jibeapply" in low or "jibe" in p.netloc):
        return {"type": "jibe", "host": base}

    if "phenompeople" in low or "phapp" in low:
        m = PHENOM_REF_RE.search(text)
        if m:
            lang = re.match(r"^(/[a-z]{2}/[a-z]{2})(?:/|$)", p.path)
            return {"type": "phenom", "host": base, "ref_num": m.group(1),
                    "lang_path": lang.group(1) if lang else "/us/en"}

    if ("rmkcdn" in low or ("successfactors" in low and "jobtitle-link" in low)) \
            and not re.match(r"career\d*\.successfactors\.", p.netloc):
        return {"type": "rmk", "host": base}

    m = TB_ORG_RE.search(text)
    if m and ("tbcdn" in low or "radancy" in low or "/search-jobs" in low):
        org = next(g for g in m.groups() if g)
        lang = "/en" if re.search(r"[\"']/en/search-jobs", text) else ""
        return {"type": "talentbrew", "host": base, "org_id": org, "lang_prefix": lang}

    netloc = p.netloc.split(":")[0]
    if "vscdn.net" in low or ("eightfold" in low and "pcsx" in low):
        m = EIGHTFOLD_DOMAIN_RE.search(text)
        domain = m.group(1) if m else ".".join(netloc.split(".")[-2:])
        return {"type": "pcsx", "host": f"{p.scheme}://{netloc}", "domain": domain}
    m = re.search(r"https?://((?:apply|careers|jobs)\.[\w.-]+|(?![\w-]*sandbox)[\w-]+\.eightfold\.ai)/careers"
                  r"(?:\?[^\"'<>\s]*)?", text) if "eightfold" in low else None
    if m:
        host = m.group(1)
        dm = re.search(r"domain=([\w.-]+)", m.group(0))
        domain = dm.group(1) if dm else ".".join(host.split(".")[-2:])
        return {"type": "pcsx", "host": f"https://{host}", "domain": domain}

    m = AVATURE_RE.search(url)
    if "avature" in low or (m and re.search(r"SearchJobs|JobDetail", text)):
        if m:
            return {"type": "avature", "base": m.group(1)}

    m = GH_RE.search(blob)
    if m and m.group(1) not in ("embed", "js"):
        return {"type": "greenhouse", "token": m.group(1)}
    m = LEVER_RE.search(blob)
    if m:
        return {"type": "lever", "company": m.group(1)}
    m = SR_RE.search(blob)
    if m:
        return {"type": "smartrecruiters", "company": m.group(1)}
    m = ASHBY_RE.search(blob)
    if m and m.group(1).lower() not in ("api", "embed"):
        return {"type": "ashby", "company": m.group(1)}
    for kind, rx in (("workable", WORKABLE_RE), ("recruitee", RECRUITEE_RE), ("bamboohr", BAMBOO_RE),
                     ("rippling", RIPPLING_RE), ("jobvite", JOBVITE_RE), ("paylocity", PAYLOCITY_RE)):
        m = rx.search(blob)
        if m:
            return {"type": kind, "company": m.group(1) if kind == "paylocity" else m.group(1).lower()}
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
        known_ats = re.search(r"myworkday|oraclecloud|icims|greenhouse|lever\.co|eightfold|successfactors|phenom|taleo|ultipro|adp|avature|smartrecruiters|ashbyhq|workable|recruitee|bamboohr|rippling|jobvite|paylocity", full)
        clear_jobs_link = bool(JOB_SEARCH_WORDS.search(a.get_text(" ", strip=True) or ""))
        social = re.search(r"linkedin|facebook|twitter|x\.com|instagram|youtube|glassdoor|indeed|tiktok", netloc)
        if (same_company or known_ats or (clear_jobs_link and not social)) and full not in seen:
            seen.add(full)
            out.append(full)
        if len(out) >= limit:
            break
    return out


def discover(company, get, post=None):
    """Return (settings, careers_url, reason)."""
    tried, page_found = [], ""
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
        # up to two clicks deep (homepage -> careers page -> job search)
        frontier, fetched = [(final, r.text)], 0
        for depth in (1, 2):
            next_frontier = []
            for page_url, page_html in frontier:
                links = follow_links(page_url, page_html)
                for link in links:
                    found = detect(link, "", get)
                    if found:
                        return found, final, f"found via link ({depth} click)"
                for link in links[:4]:
                    if fetched >= 10:
                        break
                    try:
                        r2 = get(link, headers={"Accept": "text/html"})
                        fetched += 1
                    except Exception:
                        continue
                    found = detect(r2.url, r2.text, get)
                    if found:
                        return found, final, f"found {depth} click in"
                    next_frontier.append((r2.url, r2.text))
            frontier = next_frontier
        page_found = page_found or final
        if not re.search(r"career|job", final, re.I):
            continue  # that was only the homepage; try the next address
        break
    guessed = guess(company, get, post) if post else None
    if guessed:
        return guessed, page_found, "found by trying likely job-system addresses"
    if page_found:
        return None, page_found, "careers page found, but its job system wasn't recognized"
    return None, "", "no careers page reachable (" + "; ".join(tried[:3]) + ")"


def _slugs(company):
    bare = company["domain"].lower().removeprefix("www.").split("/")[0]
    first = bare.split(".")[0]
    for pre in ("careers", "jobs"):
        if first == pre and len(bare.split(".")) > 2:
            first = bare.split(".")[1]
    name = re.sub(r"[^a-z0-9]", "", company["name"].lower().split("(")[0])
    word = re.sub(r"[^a-z0-9]", "", company["name"].lower().split()[0])
    return bare, list(dict.fromkeys(x for x in (first, name, word) if len(x) >= 2))


WD_HOSTS = ("wd1", "wd5", "wd3", "wd12", "wd103", "wd501")

GENERIC_WORDS = {"group", "holdings", "holding", "inc", "corp", "corporation", "company", "co", "the",
                 "international", "and", "of", "usa", "us", "llc", "ltd", "plc", "incorporated"}


def names_match(ours, theirs):
    """Does another site's company name refer to the same company as ours? (strict on purpose)"""
    def words(x):
        return [w for w in re.findall(r"[a-z0-9]+", x.lower().split("(")[0]) if w not in GENERIC_WORDS]
    a, b = words(ours), words(theirs)
    return bool(a) and (set(a) == set(b) or "".join(a) == "".join(b))


def guess(company, get, post):
    """For sites that block us: try the most likely job-system addresses directly."""
    bare, slugs = _slugs(company)

    def ok_json(fn):
        try:
            return fn().json()
        except Exception:
            return None

    # Branded iCIMS (Jibe) and Eightfold sites on careers./jobs. addresses
    for host in (f"https://careers.{bare}", f"https://jobs.{bare}"):
        j = ok_json(lambda: get(f"{host}/api/jobs?keywords=marketing&page=1&limit=1"))
        if isinstance(j, dict) and "jobs" in j:
            return {"type": "jibe", "host": host}
        j = ok_json(lambda: get(f"{host}/api/pcsx/search?domain={bare}&query=marketing&location=United%20States&start=0"))
        if isinstance(j, dict) and isinstance(j.get("data"), dict) and "positions" in j["data"]:
            return {"type": "pcsx", "host": host, "domain": bare}
    # Greenhouse, SmartRecruiters and Lever company pages. A name guess can land on a
    # different company with the same name, so only accept pages whose own company name
    # matches (Lever pages don't show a company name, so only exact website names count).
    def same_company(other):
        return names_match(company["name"], other or "")

    own = bare.split(".")[0]
    for slug in slugs:
        j = ok_json(lambda: get(f"https://boards-api.greenhouse.io/v1/boards/{slug}"))
        if isinstance(j, dict) and same_company(j.get("name")):
            jobs = ok_json(lambda: get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"))
            if isinstance(jobs, dict) and jobs.get("jobs"):
                return {"type": "greenhouse", "token": slug}
        j = ok_json(lambda: get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=1"))
        if isinstance(j, dict) and j.get("totalFound") and same_company(
                ((j.get("content") or [{}])[0].get("company") or {}).get("name")):
            return {"type": "smartrecruiters", "company": slug}
        j = ok_json(lambda: get(f"https://apply.workable.com/api/v1/widget/accounts/{slug}"))
        if isinstance(j, dict) and j.get("jobs") and same_company(j.get("name")):
            return {"type": "workable", "company": slug}
        if slug == own and len(own) >= 4:
            j = ok_json(lambda: get(f"https://{slug}.recruitee.com/api/offers/"))
            if isinstance(j, dict) and j.get("offers") and same_company((j["offers"][0] or {}).get("company_name")):
                return {"type": "recruitee", "company": slug}
            j = ok_json(lambda: get(f"https://ats.rippling.com/api/v2/board/{slug}/jobs?page=0&pageSize=1"))
            if isinstance(j, dict) and j.get("items"):
                return {"type": "rippling", "company": slug}
            j = ok_json(lambda: get(f"https://{slug}.bamboohr.com/careers/list"))
            if isinstance(j, dict) and j.get("result"):
                return {"type": "bamboohr", "company": slug}
            j = ok_json(lambda: get(f"https://api.lever.co/v0/postings/{slug}?mode=json&limit=1"))
            if isinstance(j, list) and j:
                return {"type": "lever", "company": slug}
            j = ok_json(lambda: get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}"))
            if isinstance(j, dict) and j.get("jobs"):
                return {"type": "ashby", "company": slug}
    # Workday: company name x Workday data center x common site names.
    # Workday answers 422 when the company isn't on that data center, and 404 when the
    # company is there but the site name is wrong - so wrong data centers cost one request.
    def wd_status(host, slug, site):
        try:
            r = post(f"{host}/wday/cxs/{slug}/{site}/jobs",
                     {"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""})
            return 200 if "jobPostings" in (r.json() or {}) else 0
        except Exception as e:
            return getattr(getattr(e, "response", None), "status_code", 0) or 0

    for slug in slugs[:2]:
        sites = ["External", "Careers", "External_Careers", f"{slug}careers", f"{slug.capitalize()}Careers",
                 f"{slug.capitalize()}_Careers", "careers", "ExternalCareerSite", "External_Career_Site",
                 "Search", slug, slug.upper(), "jobs", "apply", "Ext", "External_Site", "Global",
                 "CorporateCareers", "Corporate_Careers", f"{slug.capitalize()}_External"]
        for wd in WD_HOSTS:
            host = f"https://{slug}.{wd}.myworkdayjobs.com"
            first = wd_status(host, slug, sites[0])
            if first == 200:
                return {"type": "workday", "host": host, "tenant": slug, "site": sites[0]}
            if first != 404:
                continue  # company isn't on this Workday data center
            for site in sites[1:]:
                if wd_status(host, slug, site) == 200:
                    return {"type": "workday", "host": host, "tenant": slug, "site": site}
            break  # right data center, but none of the usual site names
    return None


def load_cache(path):
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def save_cache(path, cache):
    path.write_text(json.dumps(cache, indent=1, sort_keys=True))
