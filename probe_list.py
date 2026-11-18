"""One-off: list open jobs for a list of companies by trying common job-board slugs."""
import json, requests, re
H = {"User-Agent": "Mozilla/5.0"}
C = json.load(open("probe_companies.json"))
out = {}
def gh(s):
    r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs?pay_transparency=true", headers=H, timeout=30)
    if r.ok and r.json().get("jobs") is not None:
        return [dict(t=j["title"], loc=j.get("location", {}).get("name"), url=j["absolute_url"], pay="") for j in r.json()["jobs"]]
def ash(s):
    r = requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{s}?includeCompensation=true", headers=H, timeout=30)
    if r.ok and "jobs" in r.json():
        return [dict(t=j["title"], loc=f"{j.get('location')} remote={j.get('isRemote')} {j.get('workplaceType') or ''}", url=j["jobUrl"], pay=(j.get("compensation") or {}).get("compensationTierSummary") or "") for j in r.json()["jobs"]]
def lev(s):
    r = requests.get(f"https://api.lever.co/v0/postings/{s}?mode=json", headers=H, timeout=30)
    if r.ok and isinstance(r.json(), list):
        return [dict(t=j["text"], loc=f"{j.get('categories',{}).get('location')} {j.get('workplaceType') or ''}", url=j["hostedUrl"], pay=str(j.get("salaryRange") or "")) for j in r.json()]
def wk(s):
    r = requests.get(f"https://apply.workable.com/api/v1/widget/accounts/{s}", headers=H, timeout=30)
    if r.ok and "jobs" in r.json():
        return [dict(t=j["title"], loc=f"{j.get('city')} {j.get('country')} telecommute={j.get('telecommuting')}", url=j["url"], pay="") for j in r.json()["jobs"]]
for name, slugs in C.items():
    res = []
    for s in slugs:
        for f, lab in ((ash, "ashby"), (gh, "greenhouse"), (lev, "lever"), (wk, "workable")):
            try:
                j = f(s)
            except Exception:
                j = None
            if j:
                res.append(dict(board=f"{lab}:{s}", jobs=j))
        if res: break
    out[name] = res
    print(name, [(r["board"], len(r["jobs"])) for r in res])
import os; os.makedirs("output", exist_ok=True)
json.dump(out, open("output/probe_list.json", "w"), indent=1)
