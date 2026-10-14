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

TARGET_TOTAL = 10000          # companies on all lists together
WORKERS = 96
BUDGET_MINUTES = 40      # stop sizing after this long and keep what was sized (the job is killed at 60)
SRC = "https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/{}_companies.json"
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


SIZERS = {"greenhouse": size_greenhouse, "lever": size_lever, "ashby": size_ashby, "workday": size_workday}


def board_id(b):
    if b["type"] == "workday":
        return f"workday:{b['tenant']}".lower()
    return f"{b['type']}:{b.get('token') or b.get('company')}".lower()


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

    todo = []
    for kind in SIZERS:
        items = requests.get(SRC.format(kind), timeout=60).json()
        print(f"{kind}: {len(items)} boards", flush=True)
        todo.append([(kind, x) for x in items])
    todo = [x for group in __import__("itertools").zip_longest(*todo) for x in group if x]

    started = time.time()
    deadline = started + BUDGET_MINUTES * 60

    def one(item):
        if time.time() > deadline:
            return None
        kind, x = item
        try:
            return SIZERS[kind](x)
        except Exception:
            return None

    results = []
    with ThreadPoolExecutor(WORKERS) as pool:
        for n, b in enumerate(pool.map(one, todo), 1):
            if b and b["jobs"] > 0:
                results.append(b)
            if n % 2000 == 0:
                print(f"  sized {n}/{len(todo)} ({len(results)} with US jobs, {time.time() - started:.0f}s)", flush=True)
    if time.time() > deadline:
        print("Time budget reached; keeping the boards sized so far", flush=True)

    results.sort(key=lambda b: -b["jobs"])
    chosen, seen_ids, seen_names = [], set(), set()
    for b in results:
        bid, nm = board_id(b), norm(b["name"])
        if bid in have_boards or bid in seen_ids or nm in have_names or nm in seen_names:
            continue
        seen_ids.add(bid)
        seen_names.add(nm)
        chosen.append(b)
        if len(chosen) >= need:
            break
    OUT.write_text(json.dumps({"built": time.strftime("%Y-%m-%d"), "boards": chosen}, indent=0))
    print(f"Wrote {len(chosen)} boards to {OUT.name} (smallest has {chosen[-1]['jobs'] if chosen else 0} US jobs); "
          f"took {time.time() - started:.0f}s")
    return 0 if chosen else 1


if __name__ == "__main__":
    sys.exit(main())
