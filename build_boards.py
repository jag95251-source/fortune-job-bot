"""
Builds ats_boards.json: the private (and other) companies whose job boards the bot can read directly,
so they never need discovery and never hit a "can't get in" roadblock.

Source: the MIT-licensed company lists in github.com/Feashliaa/job-board-aggregator (data/*_companies.json),
which track ~28,000 company job boards on Greenhouse, Lever, Ashby and Workday.

Each board is sized by how many jobs it has open (US jobs where the board says where they are), as a
stand-in for company size, and the biggest ones fill the list up to TARGET_TOTAL companies overall.
Companies already on the bot's other lists are skipped.

Run by .github/workflows/boards.yml (monthly, or by hand). Usage: python build_boards.py
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import requests

import job_bot as jb

TARGET_TOTAL = 30000          # companies on all lists together (every board with US jobs fits under this)
WORKERS = 96
BUDGET_MINUTES = 160     # stop sizing after this long and keep what was sized (the job is killed at 180)
SRC = "https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/{}.json"
OUT = jb.HERE / "ats_boards.json"

_s = requests.Session()
_s.headers.update({"User-Agent": jb.HEADERS["User-Agent"], "Accept": "application/json"})


def norm(name):
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def pretty(slug):
    s = re.sub(r"[-_]+", " ", slug).strip()
    s = re.sub(r"\s*\d+$", "", s) or s
    return " ".join(w.capitalize() if not w.isupper() else w for w in s.split())


def size_greenhouse(t):
    r = _s.get(f"https://boards-api.greenhouse.io/v1/boards/{t}/jobs", timeout=15)
    if r.status_code != 200:
        return None
    jobs = r.json().get("jobs") or []
    us = sum(1 for j in jobs if jb.is_us((j.get("location") or {}).get("name", "")))
    name = ""
    if us:
        try:
            name = _s.get(f"https://boards-api.greenhouse.io/v1/boards/{t}", timeout=20).json().get("name", "")
        except Exception:
            pass
    return {"type": "greenhouse", "token": t, "name": name or pretty(t), "jobs": us, "all_jobs": len(jobs)}


def size_lever(c):
    r = _s.get(f"https://api.lever.co/v0/postings/{c}?mode=json", timeout=15)
    if r.status_code != 200:
        return None
    jobs = r.json() or []
    us = sum(1 for j in jobs if jb.is_us((j.get("categories") or {}).get("location", "")))
    return {"type": "lever", "company": c, "name": pretty(c), "jobs": us, "all_jobs": len(jobs)}


def size_ashby(c):
    r = _s.get(f"https://api.ashbyhq.com/posting-api/job-board/{c}", timeout=15)
    if r.status_code != 200:
        return None
    jobs = [j for j in (r.json().get("jobs") or []) if j.get("isListed") is not False]
    us = 0
    for j in jobs:
        locs = " ".join([j.get("location") or ""] + [x.get("location", "") for x in (j.get("secondaryLocations") or [])
                                                     if isinstance(x, dict)])
        addr = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry", "")
        us += bool(jb.is_us(locs + " " + addr))
    return {"type": "ashby", "company": c, "name": pretty(c), "jobs": us, "all_jobs": len(jobs)}


def size_workday(entry):
    tenant, wd, site = entry.split("|")
    host = f"https://{tenant}.{wd}.myworkdayjobs.com"
    r = _s.post(f"{host}/wday/cxs/{tenant}/{site}/jobs", json={"appliedFacets": {}, "limit": 1, "offset": 0,
                                                               "searchText": ""}, timeout=20)
    if r.status_code != 200:
        return None
    total = int(r.json().get("total") or 0)
    return {"type": "workday", "host": host, "tenant": tenant, "site": site, "name": pretty(tenant),
            "jobs": total, "all_jobs": total}


def size_bamboohr(c):
    r = _s.get(f"https://{c}.bamboohr.com/careers/list", timeout=15, allow_redirects=False)
    if r.status_code != 200 or "json" not in r.headers.get("content-type", ""):
        return None
    jobs = r.json().get("result") or []
    def us_job(j):
        a = j.get("atsLocation") or {}
        if a.get("country"):
            return jb._us_country(a["country"])
        return str(a.get("state") or (j.get("location") or {}).get("state") or "").strip().lower() in jb.US_STATES
    us = sum(1 for j in jobs if us_job(j))
    return {"type": "bamboohr", "company": c, "name": pretty(c), "jobs": us, "all_jobs": len(jobs)}


def size_paylocity(entry):
    guid, name = entry
    jobs = jb._paylocity_jobs(guid)
    us = sum(1 for j in jobs if not j.get("IsInternal") and jb._us_country((j.get("JobLocation") or {}).get("Country")))
    return {"type": "paylocity", "company": guid, "name": name or guid, "jobs": us, "all_jobs": len(jobs)}


def size_icims(h):
    """iCIMS pages are slow to read in full, so count marketing jobs only (one search)."""
    host = f"https://{h}.icims.com"
    r = _s.get(f"{host}/jobs/search?ss=1&searchKeyword=marketing&in_iframe=1", timeout=20,
               headers={"Accept": "text/html"})
    if r.status_code != 200 or "icims.com" not in r.url:
        return None
    n = len(set(re.findall(r"/jobs/(\d+)/", r.text)))
    return {"type": "icims", "host": host, "company": h, "name": pretty(re.sub(r"^(?:careers|jobs|external|us)-", "", h)),
            "jobs": n, "all_jobs": n}


SIZERS = {"greenhouse": size_greenhouse, "lever": size_lever, "ashby": size_ashby, "workday": size_workday,
          "bamboohr": size_bamboohr, "paylocity": size_paylocity}
# iCIMS (size_icims) is left out: in testing it refused every automated search (Oct 22, 2026)
SOURCE_FILE = {"paylocity": "paylocity_companies_clean"}


def load_source(kind):
    items = requests.get(SRC.format(SOURCE_FILE.get(kind, f"{kind}_companies")), timeout=60).json()
    if kind == "paylocity":   # [{"guid", "name", "jobs"}]
        return [(x["guid"], x.get("name", "")) for x in items if isinstance(x, dict) and x.get("guid")]
    return [x for x in items if isinstance(x, str)]


def board_id(b):
    if b["type"] == "workday":
        return f"workday:{b['tenant']}".lower()
    return f"{b['type']}:{b.get('token') or b.get('company')}".lower()


SIZES = jb.HERE / "board_sizes.json"   # every board checked so far (so each run continues where the last stopped)
RESIZE_DAYS = 30


def workday_name(b):
    """Workday boards only give a short code (e.g. 'jci'); a job's details carry the real company name."""
    api = f"{b['host']}/wday/cxs/{b['tenant']}/{b['site']}"
    r = _s.post(f"{api}/jobs", json={"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""}, timeout=15)
    posts = r.json().get("jobPostings") or []
    if not posts:
        return ""
    d = _s.get(f"{api}{posts[0]['externalPath']}", timeout=15).json()
    return ((d.get("hiringOrganization") or {}).get("name") or "").strip()


def main():
    # what the bot already searches: names, plus job boards it already found for them
    base = [c for c in jb.build_company_list(include_boards=False)]
    have_names = {norm(c["name"]) for c in base}
    have_boards = set()
    for v in jb.disc.load_cache(jb.DISCOVERED_FILE).values():
        cfg = v.get("config") or {}
        if cfg.get("type") in SIZERS:
            have_boards.add(board_id(cfg))
    for c in base:
        if c.get("type") in SIZERS:
            have_boards.add(board_id(c))
    need = TARGET_TOTAL - len(base)
    print(f"{len(base)} companies on the other lists; filling {need} from job boards", flush=True)

    try:
        sizes = json.loads(SIZES.read_text())
    except Exception:
        sizes = {}
        try:   # first time: start from the boards already chosen
            for b in json.loads(OUT.read_text()).get("boards", []):
                sizes[board_id(b)] = {**b, "checked": "2026-10-14"}
        except Exception:
            pass
    today = time.strftime("%Y-%m-%d")
    cutoff = time.strftime("%Y-%m-%d", time.gmtime(time.time() - RESIZE_DAYS * 86400))

    groups = []
    for kind in SIZERS:
        try:
            items = load_source(kind)
        except Exception as e:
            print(f"{kind}: list unavailable ({e.__class__.__name__})", flush=True)
            continue
        print(f"{kind}: {len(items)} boards", flush=True)
        groups.append([(kind, x) for x in items])
    every = [x for g in __import__("itertools").zip_longest(*groups) for x in g if x]

    def item_id(item):
        kind, x = item
        if kind == "workday":
            return f"workday:{x.split('|')[0]}".lower()
        if kind == "paylocity":
            return f"paylocity:{x[0]}".lower()
        return f"{kind}:{x}".lower()

    new = [it for it in every if item_id(it) not in sizes]
    unnamed = [("name", k) for k, v in sizes.items() if v.get("type") == "workday" and v.get("jobs") and not v.get("named")]
    stale = sorted((it for it in every if item_id(it) in sizes and sizes[item_id(it)].get("checked", "") < cutoff),
                   key=lambda it: sizes[item_id(it)].get("checked", ""))
    todo = new + unnamed + stale
    print(f"to check: {len(new)} new, {len(unnamed)} Workday names, {len(stale)} older than {RESIZE_DAYS} days", flush=True)

    started = time.time()
    deadline = started + BUDGET_MINUTES * 60

    def one(item):
        if time.time() > deadline:
            return None
        kind, x = item
        try:
            if kind == "name":
                b = sizes[x]
                nm = workday_name(b)
                return {**b, "name": nm or b["name"], "named": True}
            b = SIZERS[kind](x)
            if b is None:
                return {"id": item_id(item), "dead": True}
            if b["type"] == "workday" and b["jobs"]:
                try:
                    nm = workday_name(b)
                    if nm:
                        b["name"] = nm
                    b["named"] = True
                except Exception:
                    pass
            return b
        except Exception:
            return None

    done = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for n, b in enumerate(pool.map(one, todo), 1):
            if b:
                done += 1
                if b.get("dead"):
                    sizes[b["id"]] = {"dead": True, "checked": today}
                else:
                    sizes[board_id(b)] = {**b, "checked": today}
            if n % 2000 == 0:
                print(f"  checked {n}/{len(todo)} ({time.time() - started:.0f}s)", flush=True)
    SIZES.write_text(json.dumps(sizes, separators=(",", ":")))
    if time.time() > deadline:
        print(f"Time budget reached after {done} checks; the rest continue next run", flush=True)

    results = sorted((v for v in sizes.values() if not v.get("dead") and v.get("jobs", 0) > 0),
                     key=lambda b: -b["jobs"])
    chosen, seen_ids, seen_names = [], set(), set()
    for b in results:
        bid, nm = board_id(b), norm(b["name"])
        if bid in have_boards or bid in seen_ids or nm in have_names or nm in seen_names:
            continue
        seen_ids.add(bid)
        seen_names.add(nm)
        chosen.append({k: v for k, v in b.items() if k != "checked"})
        if len(chosen) >= need:
            break
    OUT.write_text(json.dumps({"built": today, "boards": chosen}, indent=0))
    left = len(todo) - done
    print(f"Wrote {len(chosen)} boards to {OUT.name} (smallest has {chosen[-1]['jobs'] if chosen else 0} US jobs); "
          f"{left} boards still to check; took {time.time() - started:.0f}s")
    return 0 if chosen else 1


if __name__ == "__main__":
    sys.exit(main())
