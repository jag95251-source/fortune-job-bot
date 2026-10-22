"""Live test of the new readers (run from the "ATS probe" workflow with kinds=scantest)."""
import json, random, re, collections
from pathlib import Path
import requests
import job_bot as jb
import discover as disc

OUT = Path("probe_out"); OUT.mkdir(exist_ok=True)
log = open(OUT / "scantest.txt", "w")
def say(*a):
    m = " ".join(str(x) for x in a); print(m, flush=True); log.write(m + "\n"); log.flush()
SRC = "https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/{}.json"
random.seed(7)
bamboo = random.sample(requests.get(SRC.format("bamboohr_companies"), timeout=60).json(), 60)
pay = [x for x in requests.get(SRC.format("paylocity_companies_clean"), timeout=60).json() if x.get("jobs", 0) >= 5]
pay = random.sample(pay, 40)
icims = random.sample(requests.get(SRC.format("icims_companies"), timeout=60).json(), 30)
TESTS = {
    "workable": ["huggingface", "zego", "cognism", "remote", "toggl", "theorg", "doist", "hotjar"],
    "recruitee": ["bunq", "personio", "mollie", "hellofresh", "vinted"],
    "rippling": ["rippling", "eightsleep", "mercury", "hightouch", "whatnot"],
    "jobvite": ["nutanix", "egnyte", "logitech", "zscaler", "trimble", "unitedrentals", "xylem"],
    "bamboohr": bamboo,
    "paylocity": [p["guid"] for p in pay],
    "icims": icims,
    "smartrecruiters": ["BoschGroup", "Visa", "Ubisoft2", "ServiceNow", "Wix2"],
}
real_role = jb.role_category
codes = collections.Counter()
for kind, slugs in TESTS.items():
    say(f"===== {kind}")
    tot = ok = 0; any_jobs = []; mk = []
    for s in slugs:
        c = {"name": s, "rank": 1, "company": s, "type": kind}
        if kind == "icims":
            c["host"] = f"https://{s}.icims.com"
        try:
            jb.role_category = lambda t: real_role(t) or "Other"   # parse every job, to test the reader
            jb.SEARCH_TERMS[:] = jb.SEARCH_TERMS
            js = jb.SCANNERS[kind](c) if kind not in ("jobvite", "icims") else []
            jb.role_category = real_role
            mj = jb.SCANNERS[kind](c)
            ok += 1; tot += len(js); any_jobs += js[:2]; mk += mj
            say(f"  {s[:40]}: {len(js)} US jobs parsed, {len(mj)} marketing")
        except Exception as e:
            jb.role_category = real_role
            say(f"  {s[:40]}: ERROR {e.__class__.__name__}: {str(e)[:140]}")
    say(f"  -> {ok}/{len(slugs)} read, {tot} US jobs, {len(mk)} marketing jobs, kept by your rules: {sum(1 for j in mk if jb.keep(j))}")
    for j in (any_jobs[:6] + mk[:8]):
        say("     ", j["title"][:55], "|", j["location"][:45], "|", j["work_setup"], "|", j["posted"], "|", j["pay"], "|", j["url"][:80])
    setups = collections.Counter(j["work_setup"].split(" ")[0] for j in any_jobs + mk); say("   setups:", dict(setups))
jb.role_category = real_role

# what the undocumented work-setup codes mean: compare codes with each posting's own words
say("===== codes")
for s in bamboo[:60]:
    try:
        d = jb.get(f"https://{s}.bamboohr.com/careers/list").json()
        for j in (d.get("result") or [])[:4]:
            det = (jb.get(f"https://{s}.bamboohr.com/careers/{j['id']}/detail").json().get("result") or {}).get("jobOpening") or {}
            words = jb.work_setup(jb.snippet(jb.strip_html(det.get("description", ""))), j.get("jobOpeningName", ""))
            codes[("bamboo", str(j.get("locationType")), str(j.get("isRemote")), words.split(" ")[0])] += 1
    except Exception:
        pass
for p in pay[:25]:
    try:
        for j in jb._paylocity_jobs(p["guid"])[:8]:
            words = jb.work_setup(jb.snippet(jb.strip_html(j.get("Description") or "")), j.get("JobTitle", ""))
            codes[("paylocity", str(j.get("IndeedRemoteType")), str(j.get("IsRemote")), words.split(" ")[0])] += 1
    except Exception:
        pass
for k, v in sorted(codes.items()):
    say("  ", k, v)

# discovery recognizes the new systems
for u in ["https://apply.workable.com/huggingface/", "https://gitkraken.bamboohr.com/careers", "https://jobs.jobvite.com/nutanix/jobs"]:
    say("detect", u, disc.detect(u, "", jb.get))
