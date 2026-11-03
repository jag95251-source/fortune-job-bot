"""One-off search: VP / Director of Strategic Alliances, remote US.

Uses the same companies and job systems as job_bot.py, but different job titles.
It never sends email and never touches the daily bot's memory (seen jobs, removed companies).
Output: output/strategic_alliances_jobs_<date>.xlsx
"""
import os, re, shutil, sys, tempfile
from pathlib import Path
import job_bot as jb

tmp = Path(tempfile.mkdtemp())
# keep the daily bot's memory untouched
jb.SEEN_FILE = tmp / "seen.json"
jb.STATUS_FILE = tmp / "status.json"
jb.REMOVE_NO_ACCESS = False
shutil.copy(jb.LAST_SEARCHED_FILE, tmp / "last.json") if jb.LAST_SEARCHED_FILE.exists() else None
jb.LAST_SEARCHED_FILE = tmp / "last.json"

jb.SEARCH_TERMS = ["strategic alliances", "alliances", "strategic partnerships"]
LEVEL = r"\b(?:vice president|vp|svp|evp|avp|director|head)\b"
jb.ROLE_PATTERNS = {
    "Strategic Alliances": r"alliance",
    "Strategic Partnerships": r"strategic partnership",
}
jb.EXCLUDE_TITLES = (r"intern\b|internship|engineer|developer|scientist|recruit|counsel|attorney|legal|"
                     r"nurse|clinical|medical|accountant|coordinator|assistant|analyst|specialist")
_orig_cat = jb.role_category
def role_category(title):
    if not re.search(LEVEL, title.lower()):
        return None
    return _orig_cat(title)
jb.role_category = role_category

jb.LEVEL_POINTS = [
    ("VP", r"\b(?:vice president|vp|svp|evp|avp)\b", 2.5),
    ("Head", r"\bhead\b", 2.2),
    ("Director", r"\bdirector\b", 2.0),
]
jb.BONUS_KEYWORDS = ["b2b", "saas", "ecosystem", "co-sell", "go-to-market", "gtm", "hyperscaler", "aws",
                     "microsoft", "google cloud", "salesforce", "channel", "technology partner", "isv",
                     "si partner", "systems integrator", "pipeline", "revenue"]
jb.MIN_SALARY = 150000

def keep(job):   # remote, US only
    return jb.is_us(job["title"]) and jb.is_us(job["location"] or "united states") \
        and job["work_setup"].startswith("Remote")
jb.keep = keep

if __name__ == "__main__":
    path = jb.run(send=False)
    out = path.with_name(path.name.replace("remote_marketing_jobs_", "strategic_alliances_jobs_"))
    path.rename(out)
    print("Saved", out, flush=True)
    sys.stdout.flush()
    os._exit(0)
