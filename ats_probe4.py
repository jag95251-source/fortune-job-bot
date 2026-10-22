"""Fourth research pass: site maps that list client companies, and the Paylocity feed."""
import json, re, gzip, io
from pathlib import Path
import requests
OUT = Path("probe_out"); OUT.mkdir(exist_ok=True)
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (job-bot research)"})
log = open(OUT / "log4.txt", "w")
def say(*a):
    m = " ".join(str(x) for x in a); print(m, flush=True); log.write(m + "\n"); log.flush()
def get(u, **kw):
    try:
        r = S.get(u, timeout=60, **kw); body = r.content
        if u.endswith(".gz") or body[:2] == b"\x1f\x8b":
            try: body = gzip.decompress(body)
            except Exception: pass
        return r.status_code, body.decode("utf-8", "replace"), r.url
    except Exception as e:
        return "err " + e.__class__.__name__, "", u
for u in ["https://apply.workable.com/robots.txt", "https://apply.workable.com/sitemap.xml",
          "https://jobs.smartrecruiters.com/robots.txt", "https://jobs.smartrecruiters.com/sitemap.xml",
          "https://careers.smartrecruiters.com/sitemap.xml", "https://ats.rippling.com/robots.txt",
          "https://ats.rippling.com/sitemap.xml", "https://jobs.jobvite.com/robots.txt", "https://jobs.jobvite.com/sitemap.xml",
          "https://recruitee.com/robots.txt", "https://recruiting.paylocity.com/robots.txt"]:
    st, body, final = get(u)
    locs = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", body)
    say(st, u, "->", final[:80], len(body), "locs", len(locs))
    say("   ", (locs[:6] if locs else body[:400].replace("\n", " | ")))
    for sm in [l for l in locs if "sitemap" in l.lower()][:3]:
        st2, b2, _ = get(sm); l2 = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", b2)
        say("    sub", st2, sm, "locs", len(l2), l2[:5])
# Paylocity list shape + feed
st, body, _ = get("https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/paylocity_companies_clean.json")
try:
    d = json.loads(body); say("paylocity list", type(d).__name__, len(d), json.dumps(d[:3] if isinstance(d, list) else list(d.items())[:3])[:600])
except Exception as e:
    say("paylocity list err", st, e)
st, body, _ = get("https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/scripts/tests/test_paylocity.py")
say("paylocity test:", body[:3500])
