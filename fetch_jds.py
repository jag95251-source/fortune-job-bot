"""One-off: fetch job description text for the postings in jd_urls.json."""
import json, re, os, requests
from bs4 import BeautifulSoup
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
def text(html):
    s = BeautifulSoup(html or "", "html.parser")
    for t in s(["script", "style", "noscript"]): t.decompose()
    return re.sub(r"\n\s*\n+", "\n", s.get_text("\n")).strip()
def get(u, **k): return requests.get(u, headers=H, timeout=40, **k)
def fetch(u):
    m = re.search(r"greenhouse\.io/([^/]+)/jobs/(\d+)", u)
    if m:
        r = get(f"https://boards-api.greenhouse.io/v1/boards/{m[1]}/jobs/{m[2]}?pay_transparency=true")
        if r.ok:
            j = r.json(); return f"{j.get('title')}\n{j.get('location',{}).get('name')}\n" + text(BeautifulSoup(j.get("content",""),"html.parser").get_text())
    m = re.search(r"gh_jid=(\d+)", u)
    if m:
        for b in ["abnormalsecurity", "abnormal", "abnormalai"]:
            r = get(f"https://boards-api.greenhouse.io/v1/boards/{b}/jobs/{m[1]}")
            if r.ok:
                j = r.json(); return f"{j.get('title')}\n{j.get('location',{}).get('name')}\n" + text(BeautifulSoup(j.get("content",""),"html.parser").get_text())
    m = re.search(r"ashbyhq\.com/([^/]+)/([0-9a-f-]{36})", u)
    if m:
        r = get(f"https://api.ashbyhq.com/posting-api/job-board/{m[1]}?includeCompensation=true")
        if r.ok:
            for j in r.json().get("jobs", []):
                if j.get("id") == m[2] or m[2] in (j.get("jobUrl") or ""):
                    comp = (j.get("compensation") or {}).get("compensationTierSummary") or ""
                    return f"{j.get('title')}\n{j.get('location')} remote={j.get('isRemote')}\n{comp}\n" + (j.get("descriptionPlain") or text(j.get("descriptionHtml")))
            return "NOT FOUND ON BOARD (likely closed)"
    m = re.search(r"lever\.co/([^/]+)/([0-9a-f-]{36})", u)
    if m:
        r = get(f"https://api.lever.co/v0/postings/{m[1]}/{m[2]}")
        if r.ok:
            j = r.json()
            body = j.get("descriptionPlain", "") + "\n" + "\n".join(l.get("text","") + "\n" + text(l.get("content","")) for l in j.get("lists", [])) + "\n" + (j.get("additionalPlain") or "")
            return f"{j.get('text')}\n{j.get('categories',{}).get('location')}\n{j.get('salaryRange')}\n" + body
        return f"LEVER {r.status_code} (likely closed)"
    m = re.search(r"https://([^.]+)\.(wd\d+)\.myworkdayjobs\.com/(?:en-US/)?([^/]+)/job/(.+)", u)
    if m:
        r = get(f"https://{m[1]}.{m[2]}.myworkdayjobs.com/wday/cxs/{m[1]}/{m[3]}/job/{m[4]}")
        if r.ok:
            j = r.json().get("jobPostingInfo", {})
            return f"{j.get('title')}\n{j.get('location')}\n" + text(j.get("jobDescription"))
        return f"WORKDAY {r.status_code} (likely closed)"
    r = get(u)
    return f"HTTP {r.status_code}\n" + text(r.text)[:20000]
os.makedirs("output/jds", exist_ok=True)
for x in json.load(open("jd_urls.json")):
    try: t = fetch(x["url"])
    except Exception as e: t = f"ERROR {e}"
    open(f"output/jds/{x['n']:02d}.txt", "w").write(f"{x['company']} | {x['title']}\n{x['url']}\n\n{t}")
    print(x["n"], x["company"], len(t))
