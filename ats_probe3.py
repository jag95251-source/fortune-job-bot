"""Third research pass: collect company ids for more hiring systems from public lists on GitHub."""
import json, re, time
from pathlib import Path
import requests

OUT = Path("probe_out"); OUT.mkdir(exist_ok=True)
S = requests.Session(); S.headers.update({"User-Agent": "job-bot research"})
log = open(OUT / "log3.txt", "w")
def say(*a):
    m = " ".join(str(x) for x in a); print(m, flush=True); log.write(m + "\n"); log.flush()

REPOS = ["Feashliaa/job-board-aggregator", "SVSPraveen/SPrav-Job-AI", "noble-ronin/ats-job-apis",
         "3torix3/career-site-jobs-api", "Servation/job-search-agent-slugs", "weirdandstrong/market-poller",
         "YvetteZheng0812/ats-job-scraper", "Babak-hasani/company-career-scraper", "inazr/job_scanner",
         "aliaidarkhanov/job-radar", "rishilahoti/ashby-job-scraper"]
KINDS = ["smartrecruiters", "workable", "recruitee", "rippling", "jobvite", "bamboohr", "icims", "breezy",
         "personio", "teamtailor", "pinpoint", "jazzhr", "paylocity", "ukg", "dayforce", "adp", "taleo", "successfactors"]
URLRX = {
    "smartrecruiters": r"(?:jobs|careers)\.smartrecruiters\.com/([A-Za-z0-9][\w-]+)|api\.smartrecruiters\.com/v1/companies/([\w-]+)",
    "workable": r"apply\.workable\.com/(?:api/v\d/(?:widget/)?accounts/)?([a-z0-9][\w-]+)",
    "recruitee": r"https?://([a-z0-9][\w-]+)\.recruitee\.com",
    "rippling": r"ats\.rippling\.com/(?:api/v\d/board/)?([a-z0-9][\w-]+)|board/([a-z0-9][\w-]+)/jobs",
    "jobvite": r"jobs\.jobvite\.com/(?:careers/)?([a-z0-9][\w-]+)",
    "breezy": r"https?://([a-z0-9][\w-]+)\.breezy\.hr",
    "personio": r"https?://([a-z0-9][\w-]+)\.jobs\.personio\.(?:de|com)",
    "teamtailor": r"https?://([a-z0-9][\w-]+)\.teamtailor\.com",
    "pinpoint": r"https?://([a-z0-9][\w-]+)\.pinpointhq\.com",
    "jazzhr": r"https?://([a-z0-9][\w-]+)\.applytojob\.com",
}
BAD = {"api", "www", "jobs", "careers", "v1", "v2", "v3", "accounts", "widget", "static", "assets", "app", "help",
       "support", "companies", "company", "board", "search", "embed", "oneclick", "sr", "en", "login"}
found = {k: set() for k in KINDS}

def gh(url):
    for i in range(3):
        r = S.get(url, timeout=60)
        if r.status_code == 403 and "rate limit" in r.text.lower():
            say("rate limited; waiting"); time.sleep(65); continue
        return r
    return r

def walk(obj, path, fname):
    """Pick string lists under a key naming a system (e.g. {"workable": ["acme", ...]})."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            walk(v, path + [str(k).lower()], fname)
        # records like {"ats": "workable", "slug": "acme"}
        ats = str(obj.get("ats") or obj.get("type") or obj.get("platform") or obj.get("provider") or "").lower()
        slug = obj.get("slug") or obj.get("token") or obj.get("board") or obj.get("company_id") or obj.get("id") or obj.get("identifier")
        if ats in found and isinstance(slug, str):
            found[ats].add(slug)
    elif isinstance(obj, list):
        hit = [k for k in KINDS if any(k in p for p in path)] or [k for k in KINDS if k in fname.lower()]
        for x in obj:
            if isinstance(x, str) and hit and re.fullmatch(r"[\w.-]{2,80}", x):
                found[hit[-1]].add(x)
            else:
                walk(x, path, fname)

for repo in REPOS:
    try:
        meta = gh(f"https://api.github.com/repos/{repo}").json()
        branch = meta.get("default_branch", "main")
        tree = gh(f"https://api.github.com/repos/{repo}/git/trees/{branch}?recursive=1").json().get("tree", [])
    except Exception as e:
        say("repo error", repo, e); continue
    files = [t for t in tree if t.get("type") == "blob" and t.get("size", 0) < 40_000_000
             and re.search(r"\.(json|csv|ya?ml|txt|py|js|ts|toml|md)$", t["path"], re.I)
             and (re.search("|".join(KINDS) + r"|slug|compan|board|ats|source|target", t["path"], re.I))]
    say(f"== {repo} ({branch}): {len(tree)} files, {len(files)} candidates")
    before = {k: len(v) for k, v in found.items()}
    for t in files[:150]:
        try:
            txt = S.get(f"https://raw.githubusercontent.com/{repo}/{branch}/{t['path']}", timeout=90).text
        except Exception:
            continue
        for k, rx in URLRX.items():
            for m in re.finditer(rx, txt, re.I):
                s = next((g for g in m.groups() if g), "")
                if s and s.lower() not in BAD:
                    found[k].add(s if k == "smartrecruiters" else s.lower())
        if t["path"].lower().endswith(".json"):
            try:
                walk(json.loads(txt), [], t["path"])
            except Exception:
                pass
        elif t["path"].lower().endswith((".csv", ".txt")):
            hit = [k for k in KINDS if k in t["path"].lower()]
            if hit:
                for line in txt.splitlines()[:200000]:
                    first = line.split(",")[0].strip().strip('"')
                    if re.fullmatch(r"[\w.-]{2,80}", first):
                        found[hit[-1]].add(first)
    say("   added:", {k: len(found[k]) - before[k] for k in KINDS if len(found[k]) - before[k]})
    for t in files[:40]:
        say("     ", t["path"], t.get("size"))

for k, v in found.items():
    v = {x for x in v if x.lower() not in BAD}
    (OUT / f"ids_{k}.json").write_text(json.dumps(sorted(v)))
say("TOTAL", {k: len(v) for k, v in found.items()})
