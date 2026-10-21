"""
Exports a sample of real US job postings across ALL job types, for the job-site prototype.
Only listing facts are kept (title, company, location, work setup, pay range, posted date, link to the
company's own posting) - no full job descriptions.
Usage: python export_sample.py  ->  sample_jobs.json
"""
import json
import random
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests

import job_bot as jb

import os
# Full export for the job site: read every Greenhouse/Lever/Ashby board we know about.
MAX_JOBS = int(os.environ.get("MAX_JOBS", "60000"))        # total cap for the site file
PER_COMPANY = int(os.environ.get("PER_COMPANY", "150"))    # so a few giant employers don't crowd out everyone else
BOARDS_TO_READ = int(os.environ.get("BOARDS_TO_READ", "100000"))
SAMPLE_JOBS = 3500                                         # small file kept for the old prototype
# Common URL starts, replaced by a short code in the compact file (the page expands them again)
URL_PREFIXES = ["https://job-boards.greenhouse.io/", "https://boards.greenhouse.io/", "https://job-boards.eu.greenhouse.io/",
                "https://jobs.lever.co/", "https://jobs.ashbyhq.com/", "https://jobs.eu.lever.co/"]

S = requests.Session()
S.headers.update({"User-Agent": jb.HEADERS["User-Agent"], "Accept": "application/json"})

CATS = [
    ("Engineering", r"engineer|developer|software|devops|sre\b|architect|programmer|firmware|qa\b|test automation"),
    ("Data & AI", r"data scien|data analy|machine learning|\bml\b|\bai\b|analytics engineer|data engineer|research scien"),
    ("Product", r"product manager|product owner|product lead|head of product|product director|\bpm\b"),
    ("Design", r"designer|design lead|ux|ui\b|creative director|brand design"),
    ("Marketing", r"marketing|growth|demand gen|lifecycle|seo|content|brand|communications|social media|pr\b"),
    ("Sales", r"sales|account executive|business development|\bbdr\b|\bsdr\b|account manager|partnerships"),
    ("Customer Success", r"customer success|customer support|support specialist|implementation|onboarding|solutions consultant"),
    ("Finance", r"finance|accountant|accounting|controller|fp&a|tax\b|treasury|payroll|audit"),
    ("People & HR", r"recruit|talent|people|human resources|\bhr\b|benefits|compensation"),
    ("Operations", r"operations|supply chain|logistics|procurement|program manager|project manager|business analyst"),
    ("Legal", r"legal|counsel|attorney|paralegal|compliance|privacy"),
    ("Healthcare", r"nurse|clinical|physician|medical|pharmac|therapist|health"),
]
LEVELS = [("Executive", r"\bchief\b|\bcmo\b|\bcto\b|\bcfo\b|\bvp\b|vice president|\bhead of\b"),
          ("Director", r"director"),
          ("Senior", r"senior|\bsr\.?\b|staff|principal|lead\b"),
          ("Entry", r"junior|\bjr\.?\b|associate|intern|entry|graduate|coordinator|assistant")]


def category(title):
    t = title.lower()
    for name, rx in CATS:
        if re.search(rx, t):
            return name
    return "Other"


def level(title):
    t = title.lower()
    for name, rx in LEVELS:
        if re.search(rx, t):
            return name
    return "Mid-level"


def setup(loc, extra=""):
    s = jb.work_setup(loc, extra)
    return "Remote" if s.startswith("Remote") else "Hybrid" if s.startswith("Hybrid") else "On-site"


def row(company, title, loc, url, posted, pay="", setup_hint=""):
    return {"company": company, "title": title.strip(), "location": (loc or "").strip()[:80],
            "setup": setup(loc or "", setup_hint), "pay": pay or "", "posted": (posted or "")[:10],
            "url": url, "category": category(title), "level": level(title)}


def read_greenhouse(b):
    d = S.get(f"https://boards-api.greenhouse.io/v1/boards/{b['token']}/jobs", timeout=20).json()
    out = []
    for j in d.get("jobs") or []:
        loc = (j.get("location") or {}).get("name", "")
        if jb.is_us(loc):
            out.append(row(b["name"], j.get("title", ""), loc, j.get("absolute_url", ""), j.get("updated_at", "")))
    return out


def read_lever(b):
    d = S.get(f"https://api.lever.co/v0/postings/{b['company']}?mode=json", timeout=20).json()
    out = []
    for j in d or []:
        loc = (j.get("categories") or {}).get("location", "")
        if not jb.is_us(loc):
            continue
        sr = j.get("salaryRange") or {}
        pay = f"${sr['min']:,.0f} – ${sr['max']:,.0f}" if sr.get("min") and sr.get("max") else ""
        posted = time.strftime("%Y-%m-%d", time.gmtime(j["createdAt"] / 1000)) if j.get("createdAt") else ""
        out.append(row(b["name"], j.get("text", ""), loc, j.get("hostedUrl", ""), posted, pay,
                       "remote" if j.get("workplaceType") == "remote" else str(j.get("workplaceType", ""))))
    return out


def read_ashby(b):
    d = S.get(f"https://api.ashbyhq.com/posting-api/job-board/{b['company']}?includeCompensation=true",
              timeout=20).json()
    out = []
    for j in d.get("jobs") or []:
        if j.get("isListed") is False:
            continue
        loc = j.get("location") or ""
        addr = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry", "")
        if not jb.is_us(loc + " " + addr):
            continue
        comp = (j.get("compensation") or {}).get("compensationTierSummary") or ""
        out.append(row(b["name"], j.get("title", ""), loc, j.get("jobUrl", ""), j.get("publishedAt", ""),
                       comp if "$" in comp else "", "remote" if j.get("isRemote") else ""))
    return out


READERS = {"greenhouse": read_greenhouse, "lever": read_lever, "ashby": read_ashby}


def main():
    boards = [b for b in json.loads((jb.HERE / "ats_boards.json").read_text())["boards"] if b["type"] in READERS]
    random.seed(7)
    top = boards[:450]
    rest = random.sample(boards[450:], max(0, min(BOARDS_TO_READ - len(top), len(boards) - 450)))
    print(f"Reading {len(top) + len(rest):,} job boards...", flush=True)

    def one(b):
        try:
            jobs = READERS[b["type"]](b)
            random.shuffle(jobs)
            return jobs[:PER_COMPANY]
        except Exception:
            return []

    jobs = []
    with ThreadPoolExecutor(96) as pool:
        for got in pool.map(one, top + rest):
            jobs += got
    seen_urls = set()
    jobs = [j for j in jobs if j["url"] and j["title"] and not (j["url"] in seen_urls or seen_urls.add(j["url"]))]
    random.shuffle(jobs)
    jobs = jobs[:MAX_JOBS]
    jobs.sort(key=lambda j: j["posted"], reverse=True)
    today = time.strftime("%Y-%m-%d")
    small = jobs[:]; random.shuffle(small); small = sorted(small[:SAMPLE_JOBS], key=lambda j: j["posted"], reverse=True)
    (jb.HERE / "sample_jobs.json").write_text(json.dumps({"exported": today, "count": len(small), "jobs": small}, separators=(",", ":")))
    write_compact(jobs, today)
    import collections
    print(len(jobs), collections.Counter(j["category"] for j in jobs).most_common(),
          collections.Counter(j["setup"] for j in jobs), sum(1 for j in jobs if j["pay"]), "with pay")


def write_compact(jobs, today):
    """site_jobs.json: same facts, packed as arrays with lookup tables so ~50K jobs stay a few MB."""
    tables = {k: [] for k in ("companies", "setups", "categories", "levels")}
    index = {k: {} for k in tables}

    def idx(table, value):
        if value not in index[table]:
            index[table][value] = len(tables[table]); tables[table].append(value)
        return index[table][value]

    def short(u):
        for i, pre in enumerate(URL_PREFIXES):
            if u.startswith(pre):
                return f"{i}|{u[len(pre):]}"
        return u

    rows = [[idx("companies", j["company"]), j["title"], j["location"], idx("setups", j["setup"]), j["pay"], j["posted"],
             short(j["url"]), idx("categories", j["category"]), idx("levels", j["level"])] for j in jobs]
    out = {"exported": today, "count": len(rows), "urlPrefixes": URL_PREFIXES,
           "fields": ["company", "title", "location", "setup", "pay", "posted", "url", "category", "level"], **tables, "rows": rows}
    path = jb.HERE / "site_jobs.json"
    path.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
    print(f"site_jobs.json: {len(rows):,} jobs from {len(tables['companies']):,} companies, {path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
