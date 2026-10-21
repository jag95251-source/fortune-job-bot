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

MAX_JOBS = 3500
PER_COMPANY = 12
BOARDS_TO_READ = 900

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
    rest = random.sample(boards[450:], min(BOARDS_TO_READ - len(top), len(boards) - 450))

    def one(b):
        try:
            jobs = READERS[b["type"]](b)
            random.shuffle(jobs)
            return jobs[:PER_COMPANY]
        except Exception:
            return []

    jobs = []
    with ThreadPoolExecutor(48) as pool:
        for got in pool.map(one, top + rest):
            jobs += got
    jobs = [j for j in jobs if j["url"] and j["title"]]
    random.shuffle(jobs)
    jobs = jobs[:MAX_JOBS]
    jobs.sort(key=lambda j: j["posted"], reverse=True)
    out = {"exported": time.strftime("%Y-%m-%d"), "count": len(jobs), "jobs": jobs}
    (jb.HERE / "sample_jobs.json").write_text(json.dumps(out, separators=(",", ":")))
    import collections
    print(len(jobs), collections.Counter(j["category"] for j in jobs).most_common(),
          collections.Counter(j["setup"] for j in jobs), sum(1 for j in jobs if j["pay"]), "with pay")


if __name__ == "__main__":
    main()
