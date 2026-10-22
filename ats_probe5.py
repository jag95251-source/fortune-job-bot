"""Fifth pass: save raw sample responses from each new hiring system."""
import json, re
from pathlib import Path
import requests
OUT = Path("probe_out"); OUT.mkdir(exist_ok=True)
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (job-bot research)"})
pl = S.get("https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/paylocity_companies_clean.json", timeout=60).json()
pg = [r["guid"] for r in sorted(pl, key=lambda r: -r.get("jobs", 0))[:2]]
URLS = {
    "workable": "https://apply.workable.com/api/v1/widget/accounts/huggingface",
    "workable2": "https://apply.workable.com/api/v1/widget/accounts/zego",
    "recruitee": "https://bunq.recruitee.com/api/offers/",
    "rippling_v1": "https://api.rippling.com/platform/api/ats/v1/board/rippling/jobs",
    "rippling_v2": "https://ats.rippling.com/api/v2/board/rippling/jobs?page=0&pageSize=5",
    "rippling_job": "https://ats.rippling.com/api/v2/board/rippling/jobs/ef0b7266-678c-4a23-a439-1a5e7362b604",
    "bamboo_list": "https://gitkraken.bamboohr.com/careers/list",
    "bamboo_detail": "https://gitkraken.bamboohr.com/careers/178/detail",
    "jobvite_nutanix": "https://jobs.jobvite.com/nutanix/search?q=marketing",
    "jobvite_egnyte": "https://jobs.jobvite.com/egnyte/jobs",
    "paylocity_1": f"https://recruiting.paylocity.com/recruiting/jobs/All/{pg[0]}/",
    "paylocity_2": f"https://recruiting.paylocity.com/recruiting/jobs/All/{pg[1]}/",
    "icims": "https://careers-pulice.icims.com/jobs/search?ss=1&in_iframe=1&searchKeyword=marketing",
    "icims2": "https://external-ascendfcu.icims.com/jobs/search?ss=1&in_iframe=1",
}
for k, u in URLS.items():
    try:
        r = S.get(u, timeout=60)
        (OUT / f"s_{k}.txt").write_text(f"{r.status_code} {r.url}\n" + r.text[:400000])
        print(k, r.status_code, len(r.text))
    except Exception as e:
        print(k, "err", e)
(OUT / "paylocity_list_top.json").write_text(json.dumps(sorted(pl, key=lambda r: -r.get("jobs", 0))[:50]))
