"""Second research pass for new hiring systems (run from the "ATS probe" workflow with kinds=round2)."""
import json, random, re, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests

OUT = Path("probe_out"); OUT.mkdir(exist_ok=True)
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (job-bot research)"})
log = open(OUT / "log2.txt", "w")
def say(*a):
    m = " ".join(str(x) for x in a); print(m, flush=True); log.write(m + "\n"); log.flush()

# 1. what lists the source repo has
try:
    items = S.get("https://api.github.com/repos/Feashliaa/job-board-aggregator/contents/data", timeout=30).json()
    for it in items:
        say("list file:", it.get("name"), it.get("size"))
except Exception as e:
    say("contents error", e)

# 2. other public lists on GitHub
for q in ["smartrecruiters companies", "workable companies json", "ats companies greenhouse lever workable",
          "recruitee companies", "rippling ats jobs scraper", "jobvite companies list", "ats slugs"]:
    try:
        r = S.get("https://api.github.com/search/repositories", params={"q": q, "per_page": 8}, timeout=30).json()
        for it in r.get("items", []):
            say("repo:", q, "|", it["full_name"], it["stargazers_count"], it["pushed_at"][:10], (it.get("description") or "")[:80])
    except Exception as e:
        say("search error", q, e)
    time.sleep(7)

# 3. Common Crawl, slowly
PAT = {"workable": ("apply.workable.com/*", r"apply\.workable\.com/([a-z0-9][\w-]+)"),
       "smartrecruiters": ("jobs.smartrecruiters.com/*", r"jobs\.smartrecruiters\.com/([A-Za-z0-9][\w-]+)"),
       "recruitee": ("*.recruitee.com", r"https?://([a-z0-9][\w-]+)\.recruitee\.com"),
       "rippling": ("ats.rippling.com/*", r"ats\.rippling\.com/([a-z0-9][\w-]+)"),
       "jobvite": ("jobs.jobvite.com/*", r"jobs\.jobvite\.com/([a-z0-9][\w-]+)")}
try:
    info = S.get("https://index.commoncrawl.org/collinfo.json", timeout=120).json()
    api = info[0]["cdx-api"]; say("cc index", info[0]["id"])
except Exception as e:
    api = None; say("cc info error", e)
for kind, (pat, rx) in PAT.items():
    if not api:
        break
    found, rxc = set(), re.compile(rx, re.I)
    for p in range(0, 12):
        for attempt in range(3):
            try:
                r = S.get(api, params={"url": pat, "output": "json", "fl": "url", "page": p}, timeout=240)
                if r.status_code == 200:
                    for line in r.text.splitlines():
                        m = rxc.search(line)
                        if m: found.add(m.group(1))
                    break
                say("  cc", kind, p, r.status_code, r.text[:80]); 
                if r.status_code in (400, 404): break
            except Exception as e:
                say("  cc", kind, p, e.__class__.__name__)
            time.sleep(10)
        else:
            continue
        if r.status_code in (400, 404): break
    say(f"cc {kind}: {len(found)} ids")
    (OUT / f"cc_{kind}.json").write_text(json.dumps(sorted(found)))

# 4. how many listed BambooHR / iCIMS companies are alive
def src(kind):
    try:
        return S.get(f"https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/{kind}_companies.json", timeout=60).json()
    except Exception:
        return []
def bamboo(s):
    try:
        r = S.get(f"https://{s}.bamboohr.com/careers/list", timeout=20, allow_redirects=False)
        if r.status_code != 200 or "json" not in r.headers.get("content-type", ""):
            return (s, "dead", 0, 0)
        res = r.json().get("result") or []
        us = sum(1 for j in res if ((j.get("atsLocation") or {}).get("country") or "United States") in ("United States", "USA", "US"))
        return (s, "ok", len(res), us)
    except Exception as e:
        return (s, "err", 0, 0)
def icims(h):
    try:
        r = S.get(f"https://{h}.icims.com/jobs/search?ss=1&in_iframe=1", timeout=20)
        n = len(re.findall(r"/jobs/\d+/", r.text))
        return (h, r.status_code, n, r.url[:80])
    except Exception as e:
        return (h, "err", 0, "")
random.seed(1)
for kind, fn in (("bamboohr", bamboo), ("icims", icims)):
    lst = src(kind); sample = random.sample(lst, min(300, len(lst)))
    with ThreadPoolExecutor(32) as pool:
        res = list(pool.map(fn, sample))
    (OUT / f"alive_{kind}.json").write_text(json.dumps(res))
    if kind == "bamboohr":
        ok = [r for r in res if r[1] == "ok"]; withjobs = [r for r in ok if r[2]]
        say(f"bamboohr sample {len(res)}: alive {len(ok)}, with jobs {len(withjobs)}, jobs {sum(r[2] for r in ok)}, US {sum(r[3] for r in ok)}")
    else:
        ok = [r for r in res if r[1] == 200]; withjobs = [r for r in ok if r[2]]
        say(f"icims sample {len(res)}: 200 {len(ok)}, with job links {len(withjobs)}")
    say("  first examples:", [r[0] for r in withjobs[:8]], "list size", len(lst))

# 5. Jobvite / Rippling / Workable / SmartRecruiters / Recruitee details
def show(url, **kw):
    try:
        r = S.get(url, timeout=30, allow_redirects=kw.get("redir", True))
        say("  ", r.status_code, url, "->", r.url[:100], r.headers.get("content-type", "")[:30], len(r.text))
        return r
    except Exception as e:
        say("  err", url, e.__class__.__name__)
say("== jobvite")
for s in ["logitech", "zscaler", "ingrammicro", "nutanix", "egnyte"]:
    show(f"https://jobs.jobvite.com/{s}/jobs", redir=False)
    r = show(f"https://jobs.jobvite.com/{s}/search?q=marketing")
    if r is not None and r.status_code == 200:
        (OUT / f"jobvite_{s}.html").write_text(r.text[:200000])
    show(f"https://jobs.jobvite.com/careers/{s}/jobs")
say("== samples")
for name, url in [("workable_hf", "https://apply.workable.com/api/v1/widget/accounts/huggingface"),
                  ("workable_v3", "https://apply.workable.com/api/v3/accounts/huggingface/jobs"),
                  ("recruitee_bunq", "https://bunq.recruitee.com/api/offers/"),
                  ("rippling_rippling", "https://api.rippling.com/platform/api/ats/v1/board/rippling/jobs"),
                  ("rippling_v2", "https://ats.rippling.com/api/v2/board/rippling/jobs?page=0&pageSize=5"),
                  ("bamboo_detail", "https://gitkraken.bamboohr.com/careers/178/detail"),
                  ("sr_bosch", "https://api.smartrecruiters.com/v1/companies/BoschGroup/postings?limit=3&country=us")]:
    r = show(url)
    if r is not None:
        (OUT / f"sample_{name}.txt").write_text(r.text[:60000])
