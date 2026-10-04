"""
Troubleshooting helper (not part of the daily run). Run from the "Probe" workflow.

  python probe.py discover            browser-discover every company the last run couldn't recognize
  python probe.py discover "A;B"      ...or just the named companies
  python probe.py fetch "url1 url2"   save pages (plain download + browser-rendered) to probe_out/

Results go to probe_out/, which the workflow saves on the "probe" branch.
"""

import json
import sys
import time
from pathlib import Path

import browser_discover as bd
import job_bot as jb

OUT = Path("probe_out")
OUT.mkdir(exist_ok=True)

import faulthandler
_stacks = open(OUT / "stacks.txt", "w")
faulthandler.dump_traceback_later(90, repeat=True, file=_stacks)   # shows where anything gets stuck


def do_discover(names):
    companies = jb.build_company_list()
    if names:
        wanted = {n.strip().lower() for n in names.split(";") if n.strip()}
        todo = [c for c in companies if c["name"].lower() in wanted]
    else:
        status = json.loads(jb.STATUS_FILE.read_text())["companies"]
        bad = {(s["rank"], s["company"]) for s in status if s["status"] in ("Job system not recognized", "Couldn't read")}
        todo = [c for c in companies if (c["rank"], c["name"]) in bad]
    cache = jb.disc.load_cache(jb.DISCOVERED_FILE)
    items = [(c, (cache.get(f"{c['rank']}|{c['name']}") or {}).get("careers_url") or c.get("careers_url", ""))
             for c in todo]
    results, started = [], time.time()
    log = open(OUT / "progress.txt", "w")
    def say(msg):
        log.write(f"{time.time() - started:7.0f}s {msg}\n"); log.flush()
    for c, cfg, url, reason in bd.discover_many(items, jb.get, minutes=45, log=say):
        row = {"rank": c["rank"], "name": c["name"], "domain": c["domain"], "config": cfg, "careers_url": url,
               "reason": reason, "hosts": bd.last_hosts.get(c["name"], [])[:40]}
        say(f"scanning {c['name']}" if cfg else f"done {c['name']}")
        if cfg:
            try:
                jobs = jb.SCANNERS[cfg["type"]]({**c, **cfg})
                row["scan"] = {"role_matches": len(jobs), "kept": sum(1 for j in jobs if jb.keep(j))}
            except Exception as e:
                row["scan"] = {"error": f"{type(e).__name__}: {e}"[:300]}
        results.append(row)
        (OUT / "discover.json").write_text(json.dumps(results, indent=1))
    found = sum(1 for r in results if r["config"])
    ok = sum(1 for r in results if "role_matches" in (r.get("scan") or {}))
    print(f"browser found {found}/{len(results)}; scanned OK {ok}; took {(time.time() - started) / 60:.1f} min")


def do_fetch(urls):
    from playwright.sync_api import sync_playwright
    index = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(user_agent=bd.UA, locale="en-US")
        page = ctx.new_page()
        for i, u in enumerate(urls.split()):
            entry = {"url": u}
            try:
                r = jb.get(u, headers={"Accept": "text/html"})
                (OUT / f"{i}_plain.html").write_text(r.text)
                entry["plain"] = f"{r.status_code} {len(r.text)}"
            except Exception as e:
                entry["plain"] = f"{type(e).__name__}: {e}"[:200]
            try:
                final, html, contacted = bd._visit(page, u)
                (OUT / f"{i}_browser.html").write_text(html)
                (OUT / f"{i}_requests.txt").write_text("\n".join(contacted))
                entry["browser"] = f"{final} {len(html)}"
            except Exception as e:
                entry["browser"] = f"{type(e).__name__}: {e}"[:200]
            index.append(entry)
        browser.close()
    (OUT / "fetch_index.json").write_text(json.dumps(index, indent=1))
    print(json.dumps(index, indent=1))


if __name__ == "__main__":
    mode = sys.argv[1]
    arg = sys.argv[2] if len(sys.argv) > 2 else ""
    {"discover": do_discover, "fetch": do_fetch}[mode](arg)
