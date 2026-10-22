"""
One-off research for adding more hiring systems (run from the "ATS probe" workflow).
For each system: is there a public list of companies, how many company addresses
Common Crawl has seen, and does the public job feed answer for a few of them.
Results go to probe_out/ (saved on the probe-ats branch).
"""
import json, re, sys, time
from collections import defaultdict
from pathlib import Path
import requests

OUT = Path("probe_out"); OUT.mkdir(exist_ok=True)
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (job-bot research)", "Accept": "application/json"})
SRC = "https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/{}_companies.json"

# host pattern in Common Crawl -> regex pulling the company id out of a URL
PATTERNS = {
    "smartrecruiters": [("jobs.smartrecruiters.com/*", r"jobs\.smartrecruiters\.com/([A-Za-z0-9][\w-]+)"),
                        ("careers.smartrecruiters.com/*", r"careers\.smartrecruiters\.com/([A-Za-z0-9][\w-]+)")],
    "workable": [("apply.workable.com/*", r"apply\.workable\.com/([a-z0-9][\w-]+)")],
    "recruitee": [("*.recruitee.com", r"https?://([a-z0-9][\w-]+)\.recruitee\.com")],
    "bamboohr": [("*.bamboohr.com", r"https?://([a-z0-9][\w-]+)\.bamboohr\.com/(?:careers|jobs)")],
    "jobvite": [("jobs.jobvite.com/*", r"jobs\.jobvite\.com/([a-z0-9][\w-]+)")],
    "rippling": [("ats.rippling.com/*", r"ats\.rippling\.com/([a-z0-9][\w-]+)")],
    "icims": [("*.icims.com", r"https?://((?:careers|jobs)-[a-z0-9-]+)\.icims\.com")],
    "breezy": [("*.breezy.hr", r"https?://([a-z0-9][\w-]+)\.breezy\.hr")],
    "personio": [("*.jobs.personio.de", r"https?://([a-z0-9][\w-]+)\.jobs\.personio\.de"),
                 ("*.jobs.personio.com", r"https?://([a-z0-9][\w-]+)\.jobs\.personio\.com")],
    "teamtailor": [("*.teamtailor.com", r"https?://([a-z0-9][\w-]+)\.teamtailor\.com")],
}
SKIP = {"www", "api", "app", "careers", "jobs", "help", "support", "blog", "status", "static", "cdn", "assets",
        "login", "signup", "en", "de", "fr", "es", "it", "nl", "embed", "widget", "static2", "img", "admin"}

FEEDS = {
    "smartrecruiters": lambda s: f"https://api.smartrecruiters.com/v1/companies/{s}/postings?limit=100",
    "workable": lambda s: f"https://apply.workable.com/api/v1/widget/accounts/{s}",
    "recruitee": lambda s: f"https://{s}.recruitee.com/api/offers/",
    "bamboohr": lambda s: f"https://{s}.bamboohr.com/careers/list",
    "jobvite": lambda s: f"https://jobs.jobvite.com/{s}/jobs",
    "rippling": lambda s: f"https://api.rippling.com/platform/api/ats/v1/board/{s}/jobs",
    "icims": lambda s: f"https://{s}.icims.com/jobs/search?ss=1&in_iframe=1",
    "breezy": lambda s: f"https://{s}.breezy.hr/json",
    "personio": lambda s: f"https://{s}.jobs.personio.de/xml",
    "teamtailor": lambda s: f"https://{s}.teamtailor.com/jobs",
}
KNOWN = {   # well-known users, to test the feeds even if discovery finds nothing
    "smartrecruiters": ["Visa", "BoschGroup", "Ubisoft2", "LinkedIn3"],
    "workable": ["huggingface", "kraken", "zego", "cognism"],
    "recruitee": ["bunq", "trivago", "mollie", "personio"],
    "bamboohr": ["gitkraken", "litmus", "rocketlawyer", "kualitee"],
    "jobvite": ["logitech", "ingrammicro", "zscaler", "sandisk"],
    "rippling": ["rippling", "anduril", "ramp", "eight-sleep"],
    "icims": ["careers-northropgrumman", "careers-uhs", "jobs-ihg", "careers-lennar"],
    "breezy": ["sproutsocial", "zencastr", "smartcar", "bitly"],
    "personio": ["personio", "celonis", "taxfix", "n26"],
    "teamtailor": ["epidemicsound", "voi", "kry", "teamtailor"],
}

log = open(OUT / "log.txt", "w")
def say(*a):
    m = " ".join(str(x) for x in a); print(m, flush=True); log.write(m + "\n"); log.flush()

def cc_indexes(n=6):
    info = S.get("https://index.commoncrawl.org/collinfo.json", timeout=60).json()
    return [c["cdx-api"] for c in info[:n]]

def cc_slugs(apis, pattern, rx, max_pages=60, budget=240):
    found, t0 = set(), time.time()
    rx = re.compile(rx, re.I)
    for api in apis:
        try:
            r = S.get(api, params={"url": pattern, "output": "json", "fl": "url", "showNumPages": "true"}, timeout=90)
            pages = int(json.loads(r.text.strip().splitlines()[0]).get("pages", 1))
        except Exception as e:
            say("   pages?", api.split("/")[-2], pattern, e.__class__.__name__); pages = 1
        for p in range(min(pages, max_pages)):
            if time.time() - t0 > budget:
                return found
            try:
                r = S.get(api, params={"url": pattern, "output": "json", "fl": "url", "page": p}, timeout=120)
                if r.status_code != 200:
                    break
                for line in r.text.splitlines():
                    try:
                        u = json.loads(line)["url"]
                    except Exception:
                        continue
                    m = rx.search(u)
                    if m and m.group(1).lower() not in SKIP:
                        found.add(m.group(1) if "smartrecruiters" in pattern else m.group(1).lower())
            except Exception as e:
                say("   page err", p, e.__class__.__name__)
                time.sleep(3)
    return found

def try_feed(kind, slug):
    try:
        r = S.get(FEEDS[kind](slug), timeout=20, headers={"Accept": "application/json, text/html, */*"})
        body = r.text
        return {"slug": slug, "status": r.status_code, "type": r.headers.get("content-type", "")[:40],
                "bytes": len(body), "start": body[:600]}
    except Exception as e:
        return {"slug": slug, "error": f"{e.__class__.__name__}: {str(e)[:120]}"}

def main():
    kinds = sys.argv[1].split(",") if len(sys.argv) > 1 and sys.argv[1] else list(PATTERNS)
    summary = {}
    try:
        apis = cc_indexes()
        say("Common Crawl indexes:", [a.split("/")[-2] for a in apis])
    except Exception as e:
        apis = []; say("Common Crawl unavailable", e)
    for kind in kinds:
        say(f"== {kind}")
        src = []
        try:
            r = S.get(SRC.format(kind), timeout=60)
            if r.status_code == 200:
                src = r.json()
        except Exception:
            pass
        say("  public list:", len(src))
        slugs = set(map(str, src))
        for pattern, rx in PATTERNS[kind]:
            got = cc_slugs(apis, pattern, rx) if apis else set()
            say(f"  common crawl {pattern}: {len(got)}")
            slugs |= got
        (OUT / f"{kind}_slugs.json").write_text(json.dumps(sorted(slugs)))
        tests = [try_feed(kind, s) for s in KNOWN[kind] + sorted(slugs)[:: max(1, len(slugs) // 6)][:6]]
        ok = sum(1 for t in tests if t.get("status") == 200)
        say(f"  feed test: {ok}/{len(tests)} answered 200")
        for t in tests:
            say("    ", t.get("slug"), t.get("status", t.get("error")), t.get("type", ""), t.get("bytes", ""))
        summary[kind] = {"public_list": len(src), "slugs": len(slugs), "feed_ok": ok, "feed_tests": tests}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))

if __name__ == "__main__":
    main()
