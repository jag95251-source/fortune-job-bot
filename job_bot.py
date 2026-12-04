"""
Daily Fortune 1000 remote marketing job scanner.

Searches each company's OWN careers system (see companies.py) for Growth,
Lifecycle, Email, Field and Demand Generation marketing roles and keeps:
  - fully remote US roles, and
  - hybrid roles based in San Francisco, Dublin, Pleasanton, Modesto or Stockton, CA
Then builds an Excel file and emails it to you.

Settings come from environment variables (GitHub Secrets):
  EMAIL_ADDRESS       Gmail address that sends the email
  EMAIL_APP_PASSWORD  16-character Gmail "app password" (not your normal password)
  EMAIL_TO            where to send it (defaults to EMAIL_ADDRESS)
  SEND_IF_NOTHING_NEW "true" (default) to email every day, "false" to email
                      only when there are new matches
"""

import datetime as dt
import html
import json
import os
import re
import smtplib
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FutureTimeout
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import quote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from companies import COMPANIES, NOT_YET_AUTOMATED, CAREERS_URL_OVERRIDES
from f500_list import load_f500
from f1000_list import load_f1000_rest
from next1000_list import load_next_1000
from remote_companies import load_remote_companies
import discover as disc

# ---------------------------------------------------------------------------
# 1. What to look for  (edit these to change the search)
# ---------------------------------------------------------------------------

# Words sent to each careers site's search box.
SEARCH_TERMS = [
    "lifecycle marketing",
    "growth marketing",
    "email marketing",
    "field marketing",
    "demand generation",
    "CRM marketing",
    "marketing",
    "marketing manager",
    "marketing operations",
    "marketing analyst",
    "event marketing",
    "regional marketing",
    "partner marketing",
    "events",
    "marketing director",
    "marketing automation",
    "marketing programs",
    "sales development",
    "lead development",
]

# A job title must match one of these to be kept.
ROLE_PATTERNS = {
    "Field": (r"field\b.{0,30}market|market\w*.{0,20}\bfield\b|regional marketing|regional market\w* manager|territory marketing|"
              r"local marketing|area marketing|district marketing|event marketing|events marketing|marketing events?\b|"
              r"field events?|event(?:s)? (?:manager|lead|director|strategist|program)|experiential|trade ?show|"
              r"conference marketing|community marketing|channel marketing|partner marketing|alliance marketing|"
              r"ecosystem marketing|reseller marketing|sales marketing|go-to-market (?:manager|lead)|\bgtm (?:manager|lead|marketing)|"
              r"public sector marketing|federal marketing|segment marketing|vertical marketing|industry marketing|account marketing"),
    "Lifecycle": r"lifecycle|life cycle|retention|loyalty|journey|early life|onboarding market|engagement market|customer market|\bcrm\b",
    "Growth": r"growth market|growth manager|acquisition market|user acquisition|digital market",
    "Email": r"e-?mail|sms|messaging|marketing automation",
    "Demand Gen": r"demand gen|demand generation|lead gen|pipeline market|\babm\b|account[- ]based",
    "Lead Development": (r"lead development|lead qualification|(?:sales|marketing) development (?:manager|director|lead\b|leader|team)|"
                         r"(?:director|head|manager|vp|vice president)\b,?\s*(?:-\s*)?(?:of |for )?(?:global |inbound |outbound )?"
                         r"(?:sales|lead|marketing) development|\b(?:sdr|bdr|ldr)s? (?:manager|director|lead\b|leader)|"
                         r"(?:manager|director|head)\b.{0,15}\b(?:sdr|bdr|ldr)s?\b"),
    "Marketing Ops": (r"marketing op|mktg op|marketing automation|marketing technolog|marketing tech\b|\bmartech\b|\bmops\b|"
                      r"marketing systems|marketing platform|campaign op|marketing program|marketing campaign|"
                      r"campaign manager|integrated marketing|marketing project|marketing enablement|marketing strateg"),
    "Marketing Analyst": (r"marketing (?:data |performance |insights? |science |measurement |mix )?analy|"
                          r"marketing insights|marketing science|marketing measurement|marketing data|"
                          r"marketing intelligence|marketing effectiveness|\bmmm\b"),
    "Marketing Director": (r"(?:director|head|vp|svp|avp|vice president|chief|officer)\b,?\s*(?:-\s*)?(?:of |for )?(?:[\w&/-]+ ){0,3}marketing|"
                           r"marketing (?:director|leader|lead\b|head|executive|vp|vice president)|\bcmo\b|"
                           r"(?:sr\.?|senior|associate|group|global|regional) director.*marketing"),
    "Marketing Manager": (r"(?:marketing|mktg)\b.{0,25}\b(?:manager|mgr)\b|\b(?:manager|mgr)\b,?\s*(?:-\s*)?(?:of |for )?(?:[\w&/-]+ ){0,3}marketing|"
                          r"marketing (?:&|and) communications|marcom|marketing specialist|marketing strategist|"
                          r"marketing generalist|marketing partner\b|marketing consultant"),
}

# Titles containing any of these are dropped even if they match above.
EXCLUDE_TITLES = (
    r"product marketing|\bpmm\b|performance marketing|performance market|paid media|paid search|paid social|"
    r"intern\b|internship|co-op|engineer|developer|data scien|scientist|sales rep|"
    r"recruit|sourcing|trade lifecycle|payment lifecycle|product lifecycle|product manager(?!.*market)|"
    r"technical market|medical|clinical|pharmac|nurse|counsel|attorney|legal|paralegal|"
    r"leadless|cardiac|rhythm|market insight|administrator|(?<!automation )architect|"
    r"visual merchandis|experiential design|accountant|auditor|journeyman|crm sales|district service|service manager|clincial|"
    r"\bsales (?:director|executive|manager|rep)|account executive|development representative|development rep\b"
)

# Remote wording. Short fields (location, "remote type", title) can just say "Remote".
# Job descriptions must say it clearly - a passing mention like "remote monitoring"
# or "remote work options for some roles" is not enough.
REMOTE_WORDS = r"\bremote\b|work from home|work at home|work-from-home|\bvirtual\b|telecommut|home[- ]based|0 days / week in-office"
REMOTE_STRONG = (
    r"fully remote|100% remote|remote[- ]first|remote (?:role|position|opportunity|job|eligible|employee|worker)|"
    r"(?:role|position|job) is (?:fully )?remote|(?:work|working|be performed|be based|be worked) remotely|"
    r"work from home|work-from-home|work at home|telecommut|location:? ?remote|"
    r"remote[,)\s-]+(?:us|usa|u\.s\.|united states)\b|(?:us|usa|united states)[\s,-]+remote|"
    r"0 days / week in-office|virtual (?:role|position)"
)
HYBRID_WORDS = (r"\bhybrid\b|days? (?:a|per|/|each) ?week (?:in|at) (?:the |our |an )?office|in-office|"
                r"flex for your day|days? (?:a|per) week on-?site")
ONSITE_WORDS = r"on-site|onsite|fully on-site|in office 5|five days (?:a|per) week in"
US_WORDS = r"united states|\bus\b|\busa\b|u\.s\.|, (?:al|ak|az|ar|ca|co|ct|de|fl|ga|hi|id|il|in|ia|ks|ky|la|me|md|ma|mi|mn|ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|ok|or|pa|ri|sc|sd|tn|tx|ut|vt|va|wa|wv|wi|wy|dc)\b|^[a-z]{2} - |remote"
NON_US_WORDS = (
    r"india|bengaluru|bangalore|hyderabad|pune|chennai|mumbai|gurgaon|gurugram|noida|philippines|manila|cebu|"
    r"ireland|united kingdom|england|scotland|\buk\b|london, (?!ky|oh|on\b)|canada|toronto|mississauga|vancouver|"
    r"montreal|calgary|ottawa|quebec|(?<!new )mexico|guadalajara|monterrey|brazil|s[aã]o paulo|taiwan|singapore|"
    r"japan|tokyo|china|shanghai|beijing|hong kong|germany|munich|poland|krakow|costa rica|"
    r"argentina|buenos aires|colombia|bogot|chile|peru|australia|sydney|dubai|uae|"
    r"israel|bulgaria|sofia|romania|bucharest|spain|barcelona|france|netherlands|amsterdam|"
    r"italy|portugal|egypt|south africa|korea|seoul|malaysia|kuala lumpur|thailand|"
    r"vietnam|indonesia|switzerland|zurich|belgium|sweden|denmark|norway|finland|czech|prague|hungary|"
    r"budapest|slovakia|greece|saudi|guatemala|dominican|jamaica|new zealand|pakistan|kenya|nigeria|morocco|"
    r"lithuania|vilnius|latvia|riga|estonia|tallinn|ukraine|kyiv|serbia|belgrade|croatia|zagreb|slovenia|austria|"
    r"vienna, (?!va|virginia)|luxembourg|cyprus|malta|turkey|t[uü]rkiye|istanbul|uruguay|montevideo|"
    r"european union|\beu\b|\bemea\b|\bapac\b|\blatam\b|europe|"
    r"\b(?:can|bgr|mex|gbr|ind|phl|bra|arg|col|cri|pol|deu|fra|esp|irl|nld|chn|jpn|sgp|aus|rou|egy|zaf|kor|"
    r"twn|mys|tha|vnm|idn|prt|ita|che|bel|swe|dnk|nor|fin|cze|hun|svk|grc|isr|are|sau|chl|per|ury|gtm|dom|"
    r"nzl|pak|ken|nga|mar)\s*-\s*[a-z]"
)

REQUEST_PAUSE = 0.4  # seconds between requests, to be polite to each site

# ---------------------------------------------------------------------------
# Fit score (1-10)  (EDIT THESE to match what you're looking for)
# Every job gets a score; the spreadsheet and email list the best fits first.
# ---------------------------------------------------------------------------
# Job levels in your order of preference, with how many points each adds (first match wins).
# "Senior Director" and "Associate Director" count as Director; "Senior Marketing Manager" as Sr. Manager.
LEVEL_POINTS = [
    ("Director", r"\bdirector\b", 2.0),
    ("Sr. Manager", r"\b(?:senior|sr\.?)\b.*\bmanager\b", 1.6),
    ("Lead", r"\blead\b(?!\s*gen)", 1.3),
    ("Manager", r"\bmanager\b", 1.0),
    ("Strategist", r"\bstrateg(?:ist|y lead)\b", 0.7),
    ("Analyst", r"\banalyst\b", 0.4),
    ("Specialist", r"\bspecialist\b", 0.2),
    ("Consultant", r"\bconsultant\b", 0.0),
]
JUNIOR_TITLES = r"\b(?:intern|coordinator|assistant|apprentice|trainee|representative)\b"   # ranked lower
MIN_PAY_TO_KEEP = 100000  # drop jobs whose posted pay tops out below this (jobs with no pay listed are kept)
MIN_SALARY = 120000       # postings whose pay tops out below this rank lower; 0 = ignore pay
FAVORITE_ROLE_TYPES = ["Field"]  # e.g. ["Lifecycle", "Demand Gen"] to rank those higher. Empty = all equal.
BONUS_KEYWORDS = ["b2b", "saas", "hubspot", "marketo", "salesforce", "braze", "iterable", "customer.io",
                  "klaviyo", "abm", "pipeline", "marketing automation", "segmentation", "a/b test",
                  "retention", "nurture", "attribution"]
MINUS_KEYWORDS = ["commission only", "commission-only", "door-to-door", "1099", "part-time", "part time",
                  "temporary", "temp-to-hire", "contract-to-hire"]

# ---------------------------------------------------------------------------
# Spreadsheet columns  (EDIT THIS LIST to choose what goes in your Excel file)
# Add, remove, or reorder names. Pick from:
#   "fit"          Fit score 1-10 (see the Fit score settings above)
#   "fit_why"      Short reasons for the fit score
#   "company"      Company name
#   "rank"         Fortune rank ("Remote list" for the remote-friendly companies)
#   "title"        Job title
#   "role_type"    Lifecycle / Growth / Email / Field / Demand Gen
#   "work_setup"   Remote / Hybrid
#   "location"     Location(s) listed on the posting
#   "pay"          Pay range, when the posting lists one
#   "posted"       Date the company posted it
#   "first_seen"   Date this script first found it
#   "link"         Clickable link to the posting on the company's site
#   "notes"        The sentence from the posting about remote/hybrid work
#   "description"  First part of the job description
#   "your_status"  Empty column with a dropdown (Interested / Applied / ...)
#   "your_notes"   Empty column for your own notes
# ---------------------------------------------------------------------------
EXCEL_COLUMNS = [
    "fit", "company", "title", "role_type", "work_setup", "location", "pay",
    "posted", "first_seen", "link", "fit_why", "notes", "your_status", "your_notes",
]

# Hybrid roles are kept ONLY if one of their locations is one of these cities.
# (Remote roles are always kept. On-site roles are never kept.)
# Each entry: city name pattern, and whether it must also say CA/California
# (needed for cities that share a name with places elsewhere, e.g. Dublin, OH / Ireland).
HYBRID_OK_CITIES = [
    (r"san francisco", False),
    (r"dublin", True),
    (r"pleasanton", False),
    (r"modesto", False),
    (r"stockton", True),
]
TIMEOUT = 25
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"),
    "Accept": "application/json, text/html;q=0.9",
    "Accept-Language": "en-US,en;q=0.9",
}
PARALLEL_COMPANIES = 60   # how many companies to scan at the same time
REDISCOVER_DAYS = 14      # how often to re-check where each company's job system lives
RETRY_UNKNOWN_DAYS = 3    # how often to retry companies whose job system wasn't found
INCLUDE_FORTUNE_1000 = True   # also search Fortune ranks 501-1000 (set False for just the Fortune 500)
INCLUDE_NEXT_1000 = True      # also search the next ~1,000 largest US public companies by revenue
USE_BROWSER = False       # open hard careers pages in a real browser to find their job system
SCAN_MINUTES = 170        # hard stop for the company search, so the email always goes out
DISCOVERY_MINUTES = 120   # after this long, companies not yet discovered wait for the next run
BROWSER_MINUTES = 20      # time limit for the browser step each run (the rest wait for the next run)
RUN_MINUTES = 185         # the search + browser step must finish by this point (the job is killed at 240)
INCLUDE_BOARDS = True     # also search the private companies in ats_boards.json (made by build_boards.py)
REMOVE_NO_ACCESS = True   # drop a company for good the first time the bot can't get into its job listings
# a site that is down or overloaded (e.g. Workday's outage on Nov 14, 2026) is tried again tomorrow, never dropped
TRANSIENT_ERROR = re.compile(r"\b(?:5\d\d|429) (?:Server|Client) Error|timed? ?out|Timeout|Connection(?:Error| aborted| reset)|"
                             r"RemoteDisconnected|Max retries exceeded|Temporary failure", re.I)
DISCOVERY_VERSION = 7     # bump when discovery improves, so unknown companies are retried at once

HERE = Path(__file__).resolve().parent
SEEN_FILE = HERE / "seen_jobs.json"
DISCOVERED_FILE = HERE / "discovered.json"
STATUS_FILE = HERE / "scan_status.json"
REMOVED_FILE = HERE / "removed.json"      # companies dropped because the bot couldn't get in (delete a line to retry)
BOARDS_FILE = HERE / "ats_boards.json"
LAST_SEARCHED_FILE = HERE / "last_searched.json"   # so companies cut off by the time limit go first next run   # per-company result of the latest run (for fixing problems)
OUTPUT_DIR = HERE / "output"


# ---------------------------------------------------------------------------
# 2. Helpers
# ---------------------------------------------------------------------------

_local = threading.local()


def _session():
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
        _local.s.headers.update(HEADERS)
    return _local.s


RETRY_STATUSES = {429, 500, 502, 503, 504}

# Shared hosts that hold many companies' job pages answer "429 Too Many Requests" if the bot
# asks too fast, so only a few requests go to each of them at a time.
HOST_LIMITS = {"recruiting.paylocity.com": 4, "apply.workable.com": 3, "api.smartrecruiters.com": 6,
               "ats.rippling.com": 4, "jobs.jobvite.com": 4}
_host_locks = {h: threading.BoundedSemaphore(n) for h, n in HOST_LIMITS.items()}


class RateLimited(Exception):
    """The site said to slow down (429): try again tomorrow, never drop the company for it."""


def _with_retry(send, url=""):
    lock = _host_locks.get(urlparse(url).netloc.lower())
    waits = (REQUEST_PAUSE, 4, 15, 40) if lock else (REQUEST_PAUSE, 4)
    for attempt, pause in enumerate(waits, 1):
        time.sleep(pause)
        try:
            if lock:
                with lock:
                    r = send()
            else:
                r = send()
        except (requests.ConnectionError, requests.Timeout):
            if attempt == len(waits):
                raise
            continue
        if r.status_code in RETRY_STATUSES and attempt < len(waits):
            continue
        if r.status_code == 429:
            raise RateLimited(f"{urlparse(url).netloc} asked the bot to slow down (429)")
        r.raise_for_status()
        return r


def get(url, **kw):
    return _with_retry(lambda: _session().get(url, timeout=TIMEOUT, **kw), url)


def post(url, payload):
    return _with_retry(lambda: _session().post(
        url, json=payload, timeout=TIMEOUT, headers={"Content-Type": "application/json", "Accept": "application/json"}), url)


def strip_html(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", BeautifulSoup(text, "html.parser").get_text(" ")).strip()


def role_category(title):
    t = title.lower()
    if re.search(EXCLUDE_TITLES, t):
        return None
    for cat, pat in ROLE_PATTERNS.items():
        if re.search(pat, t):
            return cat
    return None


def work_setup(*texts):
    """Return Remote / Hybrid / On-site / Unclear from any text we have.

    Short texts (location, remote-type field, title) may simply say "Remote".
    Longer texts (sentences from the job description) need clear wording.
    """
    texts = [t for t in texts if t]
    blob = " ".join(texts).lower()
    def is_field(t):  # a location / remote-type / title value, not a sentence
        if ";" in t and ". " not in t:
            return True
        return len(t) <= 120 and len(t.split()) <= 12 and not t.rstrip().endswith(".")
    short = " ".join(t for t in texts if is_field(t)).lower()
    says_remote = (re.search(REMOTE_WORDS, short) or re.search(REMOTE_STRONG, blob)) \
        and not re.search(r"not (?:a )?remote|remote work is not|no remote", blob)
    if says_remote:
        if re.search(HYBRID_WORDS, blob) and not re.search(r"remote or hybrid|fully remote|100% remote|\b0 days", blob):
            return "Hybrid (remote option mentioned)"
        return "Remote"
    if re.search(HYBRID_WORDS, blob):
        return "Hybrid"
    if re.search(ONSITE_WORDS, blob):
        return "On-site"
    return "Unclear - check posting"


def is_us(location):
    loc = (location or "").lower()
    if re.search(NON_US_WORDS, loc):
        return False
    return True  # most of these sites are US-heavy; keep unless clearly abroad


def hybrid_ok_city(location):
    """True if any one of the job's locations is a hybrid-OK California city."""
    for part in re.split(r";|\|", (location or "").lower()):
        for city, needs_ca in HYBRID_OK_CITIES:
            if re.search(city, part) and (not needs_ca or re.search(r"\bca\b|california", part)):
                return True
    return False


# Job sites and recruiters post other companies' jobs - you only want companies hiring for themselves.
NOT_EMPLOYERS = {   # company keys (domain or board id) and names, all lower case
    "lever:jobgether", "jobgether", "rightsideup", "vacancies", "toogeza", "andela", "remote people",
    "getwingapp", "workwhilejobs", "2020companies", "globalhr", "dijital team pty",
    "roberthalf.com", "manpowergroup.com", "kellyservices.com", "kornferry.com", "trueblue.com", "kforce.com",
    "amnhealthcare.com", "crosscountry.com", "bgsf.com", "geegroup.com", "mastechdigital.com", "rcmt.com",
    "hirequest.com", "heidrick.com",
    "robert half", "workday:roberthalf", "manpowergroup", "kelly services", "korn ferry", "trueblue", "kforce",
    "amn healthcare services", "cross country healthcare", "aerotek", "allegis group", "teksystems", "randstad",
    "adecco", "insight global", "beacon hill staffing group", "kforce inc",
    "liquid personnel",
    "bwm biltmore workforce management",
    "reed specialist recruitment",
    "axiom talent platform",
    "crisp recruit",
    "strategic hr client job openings",
    "job duck",
    "career team",
    "foremost personnel ltd ft drivers",
    "jpi employment services",
    "sustainable talent",
    "designworkstalent",
    "talentful",
    "third-party job posts",
    "growe talents",
    "mthree recruiting portal",
    "superiorexecutiveandlegalrecruiting",
    "bee talents",
    "jobandtalent",
    "hcs healthcare support staffing",
    "fullsteam personnel",
    "attain talent",
    "dev talent network",
    "favorite healthcare staffing",
    "boltjobs",
    "talentsafari",
    "admios jobs",
    "altamira for freelancers",
    "nimbletalent",
    "extenteam careers",
    "tsmg",
}
RECRUITER_RE = re.compile(
    r"on behalf of (?:our|a|one of our) client|\bour client(?:,| is| has| seeks| needs)|for (?:our|a) client\b|"
    r"a client of ours|one of our clients|client of (?:jobgether|ours)|jobgether|recruit(?:ment|ing) (?:agency|firm)|"
    r"staffing (?:agency|firm|company)|our partner company|we are recruiting for|talent network for", re.I)


def is_recruiter_post(job):
    return bool(RECRUITER_RE.search(" ".join([job.get("title", ""), job.get("note", ""), job.get("description", "")])))


def is_not_employer(c):
    return company_key(c) in NOT_EMPLOYERS or c["name"].lower() in NOT_EMPLOYERS


def keep(job):
    """Your rule: remote anywhere in the US, or hybrid in one of your CA cities."""
    if not is_us(job["title"]):   # e.g. "Regional Marketing Manager - South Europe"
        return False
    setup = job["work_setup"]
    if setup.startswith("Remote"):
        return True
    if setup.startswith("Hybrid") or setup.startswith("Unclear"):
        return hybrid_ok_city(job["location"])
    return False


def snippet(text, words=REMOTE_STRONG + "|" + HYBRID_WORDS + "|" + ONSITE_WORDS, width=90):
    m = re.search(rf".{{0,{width}}}(?:{words}).{{0,{width}}}", text or "", re.I)
    return m.group(0).strip() if m else ""


PAY_RE = re.compile(
    r"\$\s?\d{1,3}(?:,\d{3})+(?:\.\d{2})?\s*(?:k\b)?\s*(?:-|–|—|to)\s*\$?\s?\d{1,3}(?:,\d{3})+(?:\.\d{2})?"
    r"|\$\s?\d{2,3}(?:\.\d)?\s?k\s*(?:-|–|—|to)\s*\$?\s?\d{2,3}(?:\.\d)?\s?k", re.I)


def pay_range(text):
    m = PAY_RE.search(text or "")
    return re.sub(r"\s+", " ", m.group(0)) if m else ""


def rank_label(rank):
    if isinstance(rank, int) and rank > 5000:
        return "Top 10K (private)"
    if isinstance(rank, int) and rank > 2000:
        return "Top 10K (public)"
    return "Remote list" if isinstance(rank, int) and rank > 1000 else rank


def _money(x):
    n = float(re.sub(r"[^\d.]", "", x) or 0)
    return n * 1000 if re.search(r"k\b", x, re.I) or n < 1000 else n


def _days_ago(posted, today):
    p = str(posted or "")
    m = re.match(r"(\d{4}-\d{2}-\d{2})", p)
    if m:
        try:
            return (today - dt.date.fromisoformat(m.group(1))).days
        except ValueError:
            return None
    if re.search(r"today|just posted|hours? ago", p, re.I):
        return 0
    if re.search(r"yesterday", p, re.I):
        return 1
    m = re.search(r"(\d+)\+? days? ago", p, re.I)
    if m:
        return int(m.group(1))
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", p)
    if m:
        try:
            return (today - dt.date(int(m.group(3)), int(m.group(1)), int(m.group(2)))).days
        except ValueError:
            return None
    return None


def fit_score(job, today=None):
    """Score 1-10 using the Fit score settings. Returns (score, reasons)."""
    today = today or dt.date.today()
    score, why = 5.0, []
    title = job["title"].lower()
    text = (job["title"] + " " + job.get("description", "") + " " + job.get("note", "")).lower()
    setup = job["work_setup"]
    if setup.startswith("Remote"):
        score += 1.5; why.append("remote")
    elif setup.startswith("Hybrid"):
        score += 0.5; why.append("hybrid in your area")
    if FAVORITE_ROLE_TYPES and job.get("category") in FAVORITE_ROLE_TYPES:
        score += 1; why.append(f"favorite type ({job['category']})")
    level = next(((name, pts) for name, pat, pts in LEVEL_POINTS if re.search(pat, title)), None)
    if level:
        score += level[1]; why.append(f"level: {level[0]}")
    elif re.search(JUNIOR_TITLES, title):
        score -= 1.5; why.append("junior-level title")
    hits = [k for k in BONUS_KEYWORDS if k in text]
    if hits:
        score += min(2.0, 0.4 * len(hits)); why.append("keywords: " + ", ".join(hits[:4]))
    bad = [k for k in MINUS_KEYWORDS if k in text]
    if bad:
        score -= min(3.0, 1.5 * len(bad)); why.append("watch out: " + ", ".join(bad[:2]))
    pay = job.get("pay", "")
    if pay:
        nums = [_money(x) for x in re.findall(r"\$\s?[\d,.]+\s?k?", pay, re.I)]
        if MIN_SALARY and nums:
            if max(nums) < MIN_SALARY:
                score -= 2; why.append("pay below your minimum")
            elif min(nums) >= MIN_SALARY:
                score += 1; why.append("pay meets your minimum")
            else:
                score += 0.5; why.append("pay range reaches your minimum")
        else:
            score += 0.25; why.append("pay listed")
    age = _days_ago(job.get("posted"), today)
    if age is not None and age <= 7:
        score += 0.5; why.append("posted this week")
    return round(max(1.0, min(10.0, score)), 1), "; ".join(why)


def make_job(company, title, location, url, setup, posted="", note="", description=""):
    return {
        "company": company["name"],
        "rank": company["rank"],
        "title": title.strip(),
        "category": role_category(title) or "",
        "pay": pay_range(description or note),
        "description": (description or "")[:2000],
        "location": (location or "").strip(),
        "work_setup": setup,
        "posted": posted,
        "url": url,
        "note": note,
    }


# ---------------------------------------------------------------------------
# 3. One reader per kind of careers system
# ---------------------------------------------------------------------------

def scan_workday(c):
    api = f"{c['host']}/wday/cxs/{c['tenant']}/{c['site']}"
    found = {}
    for term in SEARCH_TERMS:
        for offset in (0, 20, 40):
            data = post(f"{api}/jobs", {"appliedFacets": {}, "limit": 20,
                                        "offset": offset, "searchText": term}).json()
            posts = data.get("jobPostings") or []
            for p in posts:
                if p.get("title") and role_category(p["title"]):
                    found[p["externalPath"]] = p
            if len(posts) < 20:
                break
    jobs = []
    for path, p in found.items():
        info = {}
        try:
            info = get(f"{api}{path}").json().get("jobPostingInfo", {})
        except Exception:
            pass
        desc = strip_html(info.get("jobDescription", ""))
        locs = [info.get("location") or p.get("locationsText", "")] + (info.get("additionalLocations") or [])
        location = "; ".join(l for l in locs if l)
        setup = work_setup(info.get("remoteType", ""), p.get("locationsText", ""), location, snippet(desc))
        if not is_us(location):
            continue
        jobs.append(make_job(c, p["title"], location, f"{c.get('public_base', c['host'] + '/' + c['site'])}{path}",
                             setup, info.get("startDate", "") or p.get("postedOn", ""), snippet(desc), desc))
    return jobs


def scan_oracle(c):
    found = {}
    for term in SEARCH_TERMS:
        url = (f"{c['host']}/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
               f"?onlyData=true&expand=requisitionList.secondaryLocations"
               f"&finder=findReqs;siteNumber={c['site_number']},keyword={quote(term)},limit=100,sortBy=POSTING_DATES_DESC")
        items = get(url).json().get("items") or [{}]
        for r in items[0].get("requisitionList") or []:
            if role_category(r.get("Title", "")):
                found[r["Id"]] = r
    jobs = []
    for rid, r in found.items():
        location = r.get("PrimaryLocation", "")
        if r.get("PrimaryLocationCountry") not in (None, "", "US") or not is_us(location):
            continue
        desc = strip_html((r.get("ShortDescriptionStr") or "") + " " + (r.get("ExternalResponsibilitiesStr") or ""))
        setup = work_setup(r.get("WorkplaceType", ""), location, snippet(desc))
        if setup.startswith("Unclear") and r.get("WorkplaceType") in (None, ""):
            setup = "Unclear - check posting"
        jobs.append(make_job(c, r["Title"], location,
                             (c.get("public_job_base") or f"{c['host']}/hcmUI/CandidateExperience/en/sites/{c['site_path']}/job/") + str(rid),
                             setup, r.get("PostedDate", ""), snippet(desc), desc))
    return jobs


def scan_pcsx(c):
    """Eightfold career sites (Microsoft, Qualcomm, Applied Materials, Deere and others)."""
    base = c["host"]
    domains = [x for x in dict.fromkeys([c.get("domain"), c.get("company_domain"),
                                         c.get("company_domain", "").removeprefix("www.")])
               if x and x != "eightfold.ai"]
    found, domain, first_error = {}, None, None
    for candidate in domains:
        try:
            get(f"{base}/api/pcsx/search?domain={candidate}&query=marketing&location=United%20States&start=0").json()
            domain = candidate
            break
        except Exception as e:
            first_error = first_error or e
    if not domain:
        try:
            return scan_eightfold({**c, "domain": domains[0] if domains else ""})  # older Eightfold search address
        except Exception:
            raise first_error or RuntimeError("Eightfold search not available")
    for term in SEARCH_TERMS:
        for start in (0, 10, 20):
            data = get(f"{base}/api/pcsx/search?domain={domain}&query={quote(term)}"
                       f"&location=United%20States&start={start}").json()
            positions = (data.get("data") or {}).get("positions") or []
            for p in positions:
                if role_category(p.get("name", "")):
                    found[p["id"]] = p
            if len(positions) < 10:
                break
    jobs = []
    for pid, p in found.items():
        d = (get(f"{base}/api/pcsx/position_details?position_id={pid}&domain={domain}&hl=en").json()
             .get("data") or {})
        desc = strip_html(d.get("jobDescription", ""))
        worksite = " ".join(str(d.get(k, "")) for k in ("efcustomTextWorkSite", "workLocationOption",
                                                         "locationFlexibility") if d.get(k))
        location = "; ".join((d.get("locations") or p.get("locations") or [])[:4])
        option = str(p.get("workLocationOption") or "")
        if "remote" in (worksite + " " + option).lower():
            setup = "Remote"
        else:
            setup = work_setup(worksite, option if option != "onsite" else "", snippet(desc))
            if setup.startswith("Unclear") and option == "onsite":
                setup = "On-site"
        posted = dt.datetime.utcfromtimestamp(p["postedTs"]).date().isoformat() if p.get("postedTs") else ""
        jobs.append(make_job(c, p["name"], location, base + p.get("positionUrl", ""), setup, posted,
                             worksite or snippet(desc), desc))
    return jobs


def scan_microsoft(c):
    return scan_pcsx({**c, "host": "https://apply.careers.microsoft.com", "domain": "microsoft.com"})


def scan_avature(c):
    """Avature career sites (IBM, MetLife, Lululemon and others)."""
    found = {}
    for term in SEARCH_TERMS:
        soup = BeautifulSoup(get(f"{c['base']}/SearchJobs/?search={quote(term)}&jobRecordsPerPage=50",
                                 headers={"Accept": "text/html"}).text, "html.parser")
        for a in soup.select('a[href*="/JobDetail/"]'):
            title = a.get_text(" ", strip=True)
            if not title or not role_category(title):
                continue
            box = a.find_parent(["article", "li", "tr"]) or a.parent
            found[a["href"].split("?")[0]] = (title, box.get_text(" ", strip=True) if box else "")
    jobs = []
    for href, (title, text) in found.items():
        loc = text.replace(title, "").strip()[:120]
        if not is_us(loc):
            continue
        desc = ""
        try:
            desc = strip_html(get(urljoin(c["base"] + "/", href), headers={"Accept": "text/html"}).text)[:20000]
        except Exception:
            pass
        jobs.append(make_job(c, title, loc, urljoin(c["base"] + "/", href),
                             work_setup(title, loc, snippet(desc)), "", snippet(desc), desc))
    return jobs


def scan_amazon(c):
    found = {}
    for term in SEARCH_TERMS:
        data = get(f"https://www.amazon.jobs/en/search.json?base_query={quote(term)}"
                   f"&country=USA&result_limit=100&sort=recent").json()
        for j in data.get("jobs") or []:
            if role_category(j.get("title", "")):
                found[j.get("id_icims") or j.get("job_path")] = j
    jobs = []
    for j in found.values():
        location = j.get("normalized_location") or j.get("location", "")
        setup = work_setup(location, j.get("city", ""), snippet(strip_html(j.get("description", ""))))
        if setup.startswith("Unclear"):
            setup = "On-site (office location listed)"
        jobs.append(make_job(c, j["title"], location, "https://www.amazon.jobs" + j.get("job_path", ""),
                             setup, j.get("posted_date", ""),
                             description=strip_html(j.get("description", "") + " " + j.get("preferred_qualifications", ""))))
    return jobs


def scan_google(c):
    """Google Careers with its own 'remote eligible' filter switched on."""
    found = {}
    for term in SEARCH_TERMS:
        url = ("https://www.google.com/about/careers/applications/jobs/results"
               f"?q={quote(term)}&location=United%20States&has_remote=true")
        soup = BeautifulSoup(get(url, headers={"Accept": "text/html"}).text, "html.parser")
        for li in soup.select("li"):
            h3 = li.find("h3")
            a = li.find("a", href=re.compile(r"jobs/results/\d+"))
            if not (h3 and a):
                continue
            title = h3.get_text(strip=True)
            if not role_category(title):
                continue
            href = a["href"].split("?")[0]
            link = "https://www.google.com/about/careers/applications/" + href.lstrip("./")
            loc_el = li.find(string=re.compile(r"[A-Z][a-z]+, [A-Z]{2}|United States"))
            found[link] = (title, str(loc_el or "United States (remote eligible)"))
    return [make_job(c, t, loc, link, "Remote eligible (Google filter)") for link, (t, loc) in found.items()]


def scan_talentbrew(c):
    found = {}
    for term in SEARCH_TERMS:
        for page in (1, 2):
            url = f"{c['host']}{c['lang_prefix']}/search-jobs/{quote(term)}/{c['org_id']}/{page}"
            soup = BeautifulSoup(get(url, headers={"Accept": "text/html"}).text, "html.parser")
            links = soup.select('a[href*="/job/"]')
            for a in links:
                title_el = a.find(["h2", "h3"])
                title = (title_el.get_text(" ", strip=True) if title_el else a.get_text(" ", strip=True))
                if not role_category(title):
                    continue
                loc_el = a.find(class_=re.compile("location", re.I))
                date_el = a.find(class_=re.compile("date", re.I))
                href = a["href"]
                found[href] = (title, loc_el.get_text(" ", strip=True) if loc_el else "",
                               date_el.get_text(" ", strip=True) if date_el else "")
            if len(links) < 15:
                break
    jobs = []
    for href, (title, loc, posted) in found.items():
        if not is_us(loc):
            continue
        setup = work_setup(title, loc)
        jobs.append(make_job(c, title, loc, c["host"] + href if href.startswith("/") else href, setup, posted))
    return jobs


def scan_phenom(c):
    """Careers sites built on Phenom (common for large companies)."""
    found = {}
    for term in SEARCH_TERMS:
        payload = {"lang": "en_us", "deviceType": "desktop", "country": "us", "pageName": "search-results",
                   "ddoKey": "refineSearch", "sortBy": "", "subsearch": "", "from": 0, "jobs": True,
                   "counts": False, "all_fields": [], "size": 50, "clearAll": False, "jdsource": "facets",
                   "isSliderEnable": False, "pageId": "page20", "siteType": "external", "keywords": term,
                   "global": True, "selected_fields": {}, "locationData": {}, "refNum": c["ref_num"]}
        data = post(f"{c['host']}/widgets", payload).json()
        for j in ((data.get("refineSearch") or {}).get("data") or {}).get("jobs") or []:
            if role_category(j.get("title", "")):
                found[j.get("jobId") or j.get("jobSeqNo")] = j
    jobs = []
    for jid, j in list(found.items())[:40]:
        locs = j.get("multi_location_array") or []
        locs = [x.get("location", x) if isinstance(x, dict) else x for x in locs]
        location = "; ".join(locs) if locs else (j.get("location") or j.get("cityStateCountry") or "")
        if not is_us(location + " " + str(j.get("country", ""))):
            continue
        url = f"{c['host']}{c.get('lang_path', '/us/en')}/job/{jid}" if jid else j.get("applyUrl", "")
        desc = strip_html(j.get("descriptionTeaser", ""))
        remote_flag = ""
        try:  # open the posting to read its remote flag, description and pay
            raw = get(url, headers={"Accept": "text/html"}).text
            m = re.search(r'\\?"description\\?"\s*:\s*\\?"((?:[^"\\]|\\.){200,})', raw)
            if m:
                body = m.group(1)
                for _ in range(2):  # undo one or two layers of escaping
                    body = body.replace("\\\\", "\\").replace('\\"', '"').replace("\\/", "/")
                body = re.sub(r"\\u([0-9a-fA-F]{4})", lambda x: chr(int(x.group(1), 16)), body)
                desc = strip_html(html.unescape(html.unescape(body)))[:20000]
            fm = re.search(r'\\?"remote\\?"\s*:\s*\\?"(\w+)', raw)
            remote_flag = fm.group(1).lower() if fm else ""
            if not PAY_RE.search(desc):
                pm = PAY_RE.search(raw)
                if pm:
                    desc += " " + pm.group(0)
        except Exception:
            pass
        if remote_flag in ("yes", "true", "remote", "fully"):
            setup = "Remote"
        else:
            setup = work_setup(j.get("title", ""), location, snippet(desc))
            if remote_flag in ("no", "false") and setup == "Remote":
                setup = "Unclear - check posting"
        jobs.append(make_job(c, j["title"], location, url, setup, str(j.get("postedDate", ""))[:10],
                             snippet(desc), desc))
    return jobs


def scan_jibe(c):
    """Branded iCIMS job sites (for example careers.costco.com)."""
    found = {}
    for term in SEARCH_TERMS:
        for page in (1, 2):
            data = get(f"{c['host']}/api/jobs?keywords={quote(term)}&page={page}&limit=100").json()
            batch = data.get("jobs") or []
            for item in batch:
                j = item.get("data") or item
                if role_category(j.get("title", "")):
                    found[j.get("slug") or j.get("req_id")] = j
            if len(batch) < 100:
                break
    jobs = []
    for slug, j in found.items():
        location = j.get("full_location") or j.get("location_name") or ", ".join(
            x for x in (j.get("city"), j.get("state")) if x)
        if j.get("country_code") not in (None, "", "US") or not is_us(location):
            continue
        desc = strip_html(j.get("description", ""))
        loc_type = str(j.get("location_type") or "")
        setup = "Remote" if loc_type.upper() in ("REMOTE", "TELECOMMUTE") else work_setup(
            loc_type, location, snippet(desc))
        jobs.append(make_job(c, j["title"], location, f"{c['host']}/jobs/{slug}", setup,
                             str(j.get("posted_date", ""))[:10], snippet(desc), desc))
    return jobs


def scan_icims(c):
    # Many iCIMS addresses forward to the company's own branded job site.
    try:
        r = get(f"{c['host']}/jobs/search?ss=1&searchKeyword=marketing&in_iframe=1", headers={"Accept": "text/html"})
        final = urlparse(r.url)
        if "icims.com" not in final.netloc:
            return scan_jibe({**c, "host": f"{final.scheme}://{final.netloc}"})
    except Exception as e:
        # iCIMS often refuses automated searches; many of these companies also run a
        # branded job site with a search feed, so try that before giving up.
        bare = (c.get("domain") or "").lower().removeprefix("www.")
        for host in (f"https://careers.{bare}", f"https://jobs.{bare}") if bare else ():
            try:
                if "jobs" in (get(f"{host}/api/jobs?keywords=marketing&page=1&limit=1").json() or {}):
                    return scan_jibe({**c, "host": host})
            except Exception:
                pass
        raise RuntimeError(f"iCIMS refused the automated search ({e.__class__.__name__}: {str(e)[:80]})")
    found = {}
    for term in SEARCH_TERMS:
        url = (f"{c['host']}/jobs/search?ss=1&searchKeyword={quote(term)}"
               f"&searchRelation=keyword_all&in_iframe=1")
        soup = BeautifulSoup(get(url, headers={"Accept": "text/html"}).text, "html.parser")
        for a in soup.select('a[href*="/jobs/"]'):
            href = a.get("href", "")
            if not re.search(r"/jobs/\d+/", href):
                continue
            title = a.get_text(" ", strip=True)
            title = re.sub(r"^\s*Title\s*", "", title)
            if not role_category(title):
                continue
            row = a.find_parent(class_=re.compile("row|iCIMS_JobsTable", re.I)) or a.parent
            text = row.get_text(" ", strip=True) if row else ""
            loc = re.search(r"(?:Location|Job Locations)\s*:?\s*(.{0,80}?)(?:\s{2,}|Posted|Category|ID|$)", text)
            found[href.split("?")[0]] = (title, loc.group(1) if loc else "", text)
    jobs = []
    for href, (title, loc, text) in found.items():
        if not is_us(loc):
            continue
        jobs.append(make_job(c, title, loc, href, work_setup(title, loc, text)))
    return jobs


def scan_rmk(c):
    """SAP SuccessFactors career sites (address ends in /search/?q=...)."""
    found = {}
    for term in SEARCH_TERMS:
        html_text = get(f"{c['host']}/search/?q={quote(term)}&sortColumn=referencedate&sortDirection=desc",
                        headers={"Accept": "text/html"}).text
        soup = BeautifulSoup(html_text, "html.parser")
        for row in soup.select("tr.data-row"):
            a = row.select_one("a.jobTitle-link")
            if not a or not role_category(a.get_text(strip=True)):
                continue
            loc = row.select_one(".jobLocation")
            date = row.select_one(".jobDate")
            found[a["href"]] = (a.get_text(strip=True), loc.get_text(" ", strip=True) if loc else "",
                                date.get_text(strip=True) if date else "")
    jobs = []
    for href, (title, loc, posted) in found.items():
        if not is_us(loc):
            continue
        jobs.append(make_job(c, title, loc, urljoin(c["host"], href), work_setup(title, loc), posted))
    return jobs


def scan_eightfold(c):
    found = {}
    for term in SEARCH_TERMS:
        data = get(f"{c['host']}/api/apply/v2/jobs?domain={c['domain']}&query={quote(term)}"
                   f"&location=United%20States&start=0&num=50").json()
        for p in data.get("positions") or []:
            if role_category(p.get("name", "")):
                found[p["id"]] = p
    jobs = []
    for pid, p in found.items():
        location = "; ".join(p.get("locations") or [p.get("location", "")])
        option = str(p.get("work_location_option", ""))
        setup = "Remote" if option.lower() == "remote" else work_setup(option, location)
        url = p.get("canonicalPositionUrl") or f"{c['host']}/careers?pid={pid}"
        posted = dt.datetime.utcfromtimestamp(p["t_create"]).date().isoformat() if p.get("t_create") else ""
        jobs.append(make_job(c, p["name"], location, url, setup, posted, option))
    return jobs


def scan_greenhouse(c):
    """Company job pages hosted on Greenhouse (the company's own listings)."""
    base = f"https://boards-api.greenhouse.io/v1/boards/{c['token']}/jobs"
    data = get(base).json()   # titles and locations only (fast); details are fetched just for matching jobs
    jobs = []
    for j in data.get("jobs") or []:
        title = j.get("title", "")
        if not role_category(title):
            continue
        loc = (j.get("location") or {}).get("name", "")
        if not is_us(loc):
            continue
        try:
            j = {**j, **get(f"{base}/{j['id']}").json()}
        except Exception:
            pass
        desc = strip_html(html.unescape(j.get("content", "")))
        jobs.append(make_job(c, title, loc, j.get("absolute_url", ""), work_setup(loc, snippet(desc)),
                             j.get("updated_at", "")[:10], snippet(desc), desc))
    return jobs


def scan_lever(c):
    data = get(f"https://api.lever.co/v0/postings/{c['company']}?mode=json").json()
    jobs = []
    for j in data or []:
        title = j.get("text", "")
        if not role_category(title):
            continue
        cats = j.get("categories") or {}
        loc = cats.get("location", "")
        if not is_us(loc):
            continue
        desc = (j.get("descriptionPlain") or "") + " " + (j.get("additionalPlain") or "")
        setup = "Remote" if j.get("workplaceType") == "remote" else work_setup(
            str(j.get("workplaceType", "")), loc, snippet(desc))
        posted = dt.datetime.utcfromtimestamp(j["createdAt"] / 1000).date().isoformat() if j.get("createdAt") else ""
        jobs.append(make_job(c, title, loc, j.get("hostedUrl", ""), setup, posted, snippet(desc), desc))
    return jobs


def scan_smartrecruiters(c):
    """Company job pages hosted on SmartRecruiters."""
    found = {}
    for term in SEARCH_TERMS:
        data = get(f"https://api.smartrecruiters.com/v1/companies/{c['company']}/postings"
                   f"?q={quote(term)}&limit=100&country=us").json()
        for p in data.get("content") or []:
            if role_category(p.get("name", "")):
                found[p["id"]] = p
    jobs = []
    for pid, p in found.items():
        loc = p.get("location") or {}
        location = ", ".join(x for x in (loc.get("city"), loc.get("region"), (loc.get("country") or "").upper()) if x)
        if (loc.get("country") or "us").lower() != "us":
            continue
        desc = ""
        try:
            d = get(f"https://api.smartrecruiters.com/v1/companies/{c['company']}/postings/{pid}").json()
            sec = (d.get("jobAd") or {}).get("sections") or {}
            desc = strip_html(" ".join((v or {}).get("text", "") for v in sec.values() if isinstance(v, dict)))
        except Exception:
            pass
        if loc.get("remote") or loc.get("fullyRemote"):
            setup = "Remote"
        else:
            setup = work_setup(location, "hybrid" if loc.get("hybrid") else "", snippet(desc))
        jobs.append(make_job(c, p["name"], location, f"https://jobs.smartrecruiters.com/{c['company']}/{pid}",
                             setup, str(p.get("releasedDate", ""))[:10], snippet(desc), desc))
    return jobs


def scan_ashby(c):
    """Company job pages hosted on Ashby (common at software companies)."""
    data = get(f"https://api.ashbyhq.com/posting-api/job-board/{c['company']}?includeCompensation=true").json()
    jobs = []
    for j in data.get("jobs") or []:
        title = j.get("title", "")
        if not role_category(title) or j.get("isListed") is False:
            continue
        locs = [j.get("location") or ""] + [x.get("location", "") for x in (j.get("secondaryLocations") or [])
                                             if isinstance(x, dict)]
        location = "; ".join(x for x in locs if x)
        addr = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry", "")
        if not is_us(location + " " + addr):
            continue
        desc = j.get("descriptionPlain") or strip_html(j.get("descriptionHtml", ""))
        comp = ((j.get("compensation") or {}).get("compensationTierSummary") or "")
        wp = str(j.get("workplaceType") or "")
        setup = "Remote" if j.get("isRemote") or wp.lower() == "remote" else work_setup(wp, location, snippet(desc))
        jobs.append(make_job(c, title, location, j.get("jobUrl", ""), setup, str(j.get("publishedAt", ""))[:10],
                             snippet(desc), desc + " " + comp))
    return jobs


def scan_apple(c):
    found = {}
    for term in SEARCH_TERMS:
        soup = BeautifulSoup(get(f"https://jobs.apple.com/en-us/search?search={quote(term)}"
                                 f"&location=united-states-USA", headers={"Accept": "text/html"}).text, "html.parser")
        for a in soup.select('a[href*="/details/"]'):
            title = a.get_text(" ", strip=True)
            if not role_category(title):
                continue
            box = a.find_parent(["li", "tr", "div"])
            text = box.get_text(" ", strip=True) if box else ""
            found[a["href"].split("?")[0]] = (title, text)
    return [make_job(c, t, text[:120], urljoin("https://jobs.apple.com", href), work_setup(text))
            for href, (t, text) in found.items()]


# --- Hiring systems added Oct 2026: Workable, Recruitee, BambooHR, Rippling, Jobvite, Paylocity ---

US_COUNTRY = {"us", "usa", "united states", "united states of america", "u.s.", "u.s.a."}


US_STATES = {
    "alabama", "alaska", "arizona", "arkansas", "california", "colorado", "connecticut", "delaware", "florida",
    "georgia", "hawaii", "idaho", "illinois", "indiana", "iowa", "kansas", "kentucky", "louisiana", "maine",
    "maryland", "massachusetts", "michigan", "minnesota", "mississippi", "missouri", "montana", "nebraska", "nevada",
    "new hampshire", "new jersey", "new mexico", "new york", "north carolina", "north dakota", "ohio", "oklahoma",
    "oregon", "pennsylvania", "rhode island", "south carolina", "south dakota", "tennessee", "texas", "utah",
    "vermont", "virginia", "washington", "west virginia", "wisconsin", "wyoming", "district of columbia",
    "al", "ak", "az", "ar", "ca", "co", "ct", "de", "fl", "ga", "hi", "id", "il", "in", "ia", "ks", "ky", "la", "me",
    "md", "ma", "mi", "mn", "ms", "mo", "mt", "ne", "nv", "nh", "nj", "nm", "ny", "nc", "nd", "oh", "ok", "or", "pa",
    "ri", "sc", "sd", "tn", "tx", "ut", "vt", "va", "wa", "wv", "wi", "wy", "dc"}


def _us_country(country):
    """True when a structured country field says US (or is empty, then the location text decides)."""
    return not country or str(country).strip().lower() in US_COUNTRY


def scan_workable(c):
    """Company job pages hosted on Workable (apply.workable.com/<company>)."""
    data = get(f"https://apply.workable.com/api/v1/widget/accounts/{c['company']}?details=true").json()
    jobs = []
    for j in data.get("jobs") or []:
        title = j.get("title", "")
        if not role_category(title):
            continue
        locs = j.get("locations") or [{"country": j.get("country"), "city": j.get("city"), "region": j.get("state"),
                                        "countryCode": ""}]
        us_locs = [l for l in locs if (l.get("countryCode") or "").upper() == "US" or _us_country(l.get("country"))]
        if not us_locs:
            continue
        location = "; ".join(", ".join(x for x in (l.get("city"), l.get("region"), l.get("country")) if x) for l in us_locs)
        if not is_us(location):
            continue
        desc = strip_html(j.get("description", ""))
        setup = "Remote" if j.get("telecommuting") else work_setup(location, title, snippet(desc))
        jobs.append(make_job(c, title, location, j.get("url") or j.get("shortlink", ""), setup,
                             str(j.get("published_on") or j.get("created_at") or "")[:10], snippet(desc), desc))
    return jobs


def scan_recruitee(c):
    """Company job pages hosted on Recruitee (<company>.recruitee.com)."""
    data = get(f"https://{c['company']}.recruitee.com/api/offers/").json()
    jobs = []
    for j in data.get("offers") or []:
        title = j.get("title", "")
        if not role_category(title):
            continue
        locs = j.get("locations") or [{"country_code": j.get("country_code"), "country": j.get("country"),
                                        "city": j.get("city"), "state": j.get("state_code")}]
        us_locs = [l for l in locs if (l.get("country_code") or "").upper() == "US"
                   or (not l.get("country_code") and _us_country(l.get("country")))]
        if not us_locs:
            continue
        location = "; ".join(", ".join(x for x in (l.get("city"), l.get("state_code") or l.get("state"), "US") if x)
                             for l in us_locs)
        desc = strip_html((j.get("description") or "") + " " + (j.get("requirements") or ""))
        if j.get("remote"):
            setup = "Remote"
        elif j.get("hybrid"):
            setup = "Hybrid"
        elif j.get("on_site"):
            setup = "On-site"
        else:
            setup = work_setup(location, title, snippet(desc))
        sal = j.get("salary") or {}
        pay = f" ${sal['min']} - ${sal['max']}" if sal.get("min") and sal.get("max") and (sal.get("currency") or "USD") == "USD" else ""
        jobs.append(make_job(c, title, location, j.get("careers_url") or j.get("careers_apply_url", ""), setup,
                             str(j.get("published_at") or "")[:10], snippet(desc), desc + pay))
    return jobs


def scan_bamboohr(c):
    """Company job pages hosted on BambooHR (<company>.bamboohr.com/careers)."""
    base = f"https://{c['company']}.bamboohr.com/careers"
    data = get(f"{base}/list").json()
    jobs = []
    for j in data.get("result") or []:
        title = j.get("jobOpeningName", "")
        if not role_category(title):
            continue
        ats = j.get("atsLocation") or {}
        loc = j.get("location") or {}
        state = str(ats.get("state") or loc.get("state") or "").strip().lower()
        # the country is often left blank, so a blank country needs a US state
        if ats.get("country") and not _us_country(ats.get("country")):
            continue
        if not ats.get("country") and state not in US_STATES and not j.get("isRemote"):
            continue
        location = ", ".join(x for x in (ats.get("city") or loc.get("city"), ats.get("state") or loc.get("state"),
                                         ats.get("country") or "") if x)
        if not is_us(location):
            continue
        desc, posted = "", ""
        try:
            d = (get(f"{base}/{j['id']}/detail").json().get("result") or {}).get("jobOpening") or {}
            desc = strip_html(d.get("description", "")) + " " + str(d.get("compensation") or "")
            posted = str(d.get("datePosted") or "")[:10]
        except Exception:
            pass
        lt = str(j.get("locationType") or "")   # checked against postings: 1 = remote, 2 = hybrid, 0 = on-site
        if j.get("isRemote") or lt == "1":
            setup = "Remote"
        elif lt == "2":
            setup = "Hybrid"
        else:
            setup = work_setup(location, title, snippet(desc))
        jobs.append(make_job(c, title, location, f"{base}/{j['id']}", setup, posted, snippet(desc), desc))
    return jobs


def scan_rippling(c):
    """Company job pages hosted on Rippling (ats.rippling.com/<company>)."""
    rows, page = {}, 0
    while page < 40:
        data = get(f"https://ats.rippling.com/api/v2/board/{c['company']}/jobs?page={page}&pageSize=100").json()
        for j in data.get("items") or []:   # one row per job and location: merge them
            if j.get("id") in rows:
                rows[j["id"]]["locations"] = (rows[j["id"]].get("locations") or []) + (j.get("locations") or [])
            else:
                rows[j.get("id")] = dict(j)
        page += 1
        if page >= int(data.get("totalPages") or 1):
            break
    jobs = []
    if True:
        for j in rows.values():
            title = (j.get("name") or "").strip()
            if not role_category(title):
                continue
            locs = j.get("locations") or []
            us_locs = [l for l in locs if (l.get("countryCode") or "").upper() == "US"] if locs else [{}]
            if not us_locs:
                continue
            location = "; ".join(l.get("name", "") for l in us_locs if l.get("name")) or "United States"
            if not is_us(location):
                continue
            types = {str(l.get("workplaceType") or "").upper() for l in us_locs}
            desc = ""
            try:
                d = get(f"https://ats.rippling.com/api/v2/board/{c['company']}/jobs/{j['id']}").json()
                desc = strip_html(" ".join((d.get("description") or {}).values()))
                pay = d.get("payRangeDetails") or []
                if pay and isinstance(pay[0], dict):
                    desc += f" ${pay[0].get('rangeStart', '')} - ${pay[0].get('rangeEnd', '')}"
            except Exception:
                pass
            if "REMOTE" in types:
                setup = "Remote"
            elif "HYBRID" in types:
                setup = "Hybrid"
            elif "ON_SITE" in types:
                setup = "On-site"
            else:
                setup = work_setup(location, title, snippet(desc))
            jobs.append(make_job(c, title, location, j.get("url", ""), setup, "", snippet(desc), desc))
    return jobs


def scan_jobvite(c):
    """Company job pages hosted on Jobvite (jobs.jobvite.com/<company>)."""
    found = {}
    for term in SEARCH_TERMS:
        r = get(f"https://jobs.jobvite.com/{c['company']}/search?q={quote(term)}", headers={"Accept": "text/html"})
        if "jobvite.com/support" in r.url:
            raise RuntimeError("Jobvite page not found (the company may have moved)")
        soup = BeautifulSoup(r.text, "html.parser")
        for row in soup.select("table.jv-job-list tr"):
            a = row.select_one("td.jv-job-list-name a")
            if not a or not role_category(a.get_text(" ", strip=True)):
                continue
            loc = row.select_one("td.jv-job-list-location")
            found[a["href"]] = (a.get_text(" ", strip=True), re.sub(r"\s+", " ", loc.get_text(" ", strip=True)) if loc else "")
    jobs = []
    for href, (title, loc) in found.items():
        url = urljoin("https://jobs.jobvite.com", href)
        desc = ""
        if re.search(r"\d+ Locations", loc) or not loc:
            try:
                page = BeautifulSoup(get(url, headers={"Accept": "text/html"}).text, "html.parser")
                meta = page.select_one(".jv-job-detail-meta")
                loc = re.sub(r"\s+", " ", meta.get_text(" ", strip=True)) if meta else loc
                body = page.select_one(".jv-job-detail-description")
                desc = body.get_text(" ", strip=True) if body else ""
            except Exception:
                pass
        if not is_us(loc) or not is_us(title):
            continue
        jobs.append(make_job(c, title, loc, url, work_setup(title, loc, snippet(desc)), "", snippet(desc), desc))
    return jobs


def _paylocity_jobs(guid):
    text = get(f"https://recruiting.paylocity.com/recruiting/jobs/All/{guid}/", headers={"Accept": "text/html"}).text
    i = text.find("window.pageData = ")
    if i < 0:
        raise RuntimeError("Paylocity page had no job data")
    data, _ = json.JSONDecoder().raw_decode(text[i + len("window.pageData = "):])
    return data.get("Jobs") or []


def scan_paylocity(c):
    """Company job pages hosted on Paylocity (recruiting.paylocity.com/recruiting/jobs/All/<id>)."""
    jobs = []
    for j in _paylocity_jobs(c["company"]):
        title = j.get("JobTitle", "")
        if not role_category(title) or j.get("IsInternal"):
            continue
        jl = j.get("JobLocation") or {}
        if not _us_country(jl.get("Country")):
            continue
        location = ", ".join(x for x in (jl.get("City"), jl.get("State")) if x) or j.get("LocationName") or ""
        if not is_us(location):
            continue
        desc = strip_html(j.get("Description") or "")
        if j.get("IsRemote"):
            setup = "Remote"
        else:
            setup = work_setup(location, title, snippet(desc))
        jobs.append(make_job(c, title, location, f"https://recruiting.paylocity.com/recruiting/Jobs/Details/{j.get('JobId')}",
                             setup, str(j.get("PublishedDate") or "")[:10], snippet(desc), desc))
    return jobs


SCANNERS = {
    "workday": scan_workday,
    "oracle": scan_oracle,
    "microsoft": scan_microsoft,
    "pcsx": scan_pcsx,
    "avature": scan_avature,
    "amazon": scan_amazon,
    "google": scan_google,
    "talentbrew": scan_talentbrew,
    "phenom": scan_phenom,
    "icims": scan_icims,
    "jibe": scan_jibe,
    "rmk": scan_rmk,
    "eightfold": scan_eightfold,
    "greenhouse": scan_greenhouse,
    "lever": scan_lever,
    "smartrecruiters": scan_smartrecruiters,
    "ashby": scan_ashby,
    "apple": scan_apple,
    "workable": scan_workable,
    "recruitee": scan_recruitee,
    "bamboohr": scan_bamboohr,
    "rippling": scan_rippling,
    "jobvite": scan_jobvite,
    "paylocity": scan_paylocity,
}


# ---------------------------------------------------------------------------
# 4. Remember what you've already been sent
# ---------------------------------------------------------------------------

def load_seen():
    if SEEN_FILE.exists():
        return json.loads(SEEN_FILE.read_text())
    return {}


def save_seen(seen):
    SEEN_FILE.write_text(json.dumps(seen, indent=1, sort_keys=True))


# ---------------------------------------------------------------------------
# 5. Excel file
# ---------------------------------------------------------------------------

COLUMN_DEFS = {
    # key: (header, width, how to get the value)
    "fit": ("Fit (1-10)", 9, lambda j, s: j.get("fit", "")),
    "fit_why": ("Why this fit score", 40, lambda j, s: j.get("fit_why", "")),
    "company": ("Company", 26, lambda j, s: j["company"]),
    "rank": ("Fortune Rank", 10, lambda j, s: rank_label(j["rank"])),
    "title": ("Job title", 46, lambda j, s: j["title"]),
    "role_type": ("Role type", 12, lambda j, s: j["category"]),
    "work_setup": ("Work setup", 20, lambda j, s: j["work_setup"]),
    "location": ("Location", 34, lambda j, s: j["location"]),
    "pay": ("Pay range", 22, lambda j, s: j.get("pay", "")),
    "posted": ("Posted", 13, lambda j, s: str(j["posted"])[:10]),
    "first_seen": ("First seen", 12, lambda j, s: s.get(j["url"], "")),
    "link": ("Job link (company site)", 18, lambda j, s: "Open posting"),
    "notes": ("Work-setup note from posting", 50, lambda j, s: j["note"][:300]),
    "description": ("Description (start)", 70, lambda j, s: j.get("description", "")[:1500]),
    "your_status": ("Your status", 16, lambda j, s: ""),
    "your_notes": ("Your notes", 34, lambda j, s: ""),
}


def write_sheet(ws, jobs, seen):
    from openpyxl.worksheet.datavalidation import DataValidation
    cols = [k for k in EXCEL_COLUMNS if k in COLUMN_DEFS] or list(COLUMN_DEFS)
    hdr_font = Font(name="Arial", bold=True, color="FFFFFF")
    hdr_fill = PatternFill("solid", start_color="1F3864")
    yours_fill = PatternFill("solid", start_color="FFF2CC")
    body = Font(name="Arial", size=10)
    link_font = Font(name="Arial", size=10, color="0563C1", underline="single")
    for i, key in enumerate(cols, 1):
        header, width, _ = COLUMN_DEFS[key]
        cell = ws.cell(row=1, column=i, value=header)
        cell.font, cell.fill = hdr_font, hdr_fill
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "A2"
    for r, j in enumerate(jobs, 2):
        for col, key in enumerate(cols, 1):
            cell = ws.cell(row=r, column=col, value=COLUMN_DEFS[key][2](j, seen))
            cell.font = body
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if key == "link":
                cell.hyperlink, cell.font = j["url"], link_font
            if key in ("your_status", "your_notes"):
                cell.fill = yours_fill
    if "your_status" in cols and jobs:
        dv = DataValidation(type="list", formula1='"Interested,Applied,Interviewing,Not a fit"', allow_blank=True)
        ws.add_data_validation(dv)
        letter = get_column_letter(cols.index("your_status") + 1)
        dv.add(f"{letter}2:{letter}{len(jobs) + 1}")
    if jobs:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(jobs) + 1}"


def build_excel(new_jobs, all_kept, log, seen, today):
    wb = Workbook()
    ws = wb.active
    ws.title = "New today"
    write_sheet(ws, new_jobs, seen)   # only jobs never sent before (your tracker keeps the full list)

    wl = wb.create_sheet("Companies scanned")
    for i, (h, w) in enumerate([("Company", 28), ("Fortune Rank", 10), ("Status", 22),
                                ("Matches kept", 13), ("Role matches (any setup)", 14),
                                ("Job system", 30), ("Details / careers page", 70)], 1):
        cell = wl.cell(row=1, column=i, value=h)
        cell.font = Font(name="Arial", bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", start_color="1F3864")
        wl.column_dimensions[get_column_letter(i)].width = w
    for r, row in enumerate(log, 2):
        for col, v in enumerate(row, 1):
            wl.cell(row=r, column=col, value=rank_label(v) if col == 2 else v).font = Font(name="Arial", size=10)
    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / f"remote_marketing_jobs_{today}.xlsx"
    wb.save(path)
    return path


# ---------------------------------------------------------------------------
# 6. Email
# ---------------------------------------------------------------------------

TRACKER_FIELDS = ["url", "fit", "company", "title", "role_type", "work_setup", "location", "pay", "posted",
                  "first_seen", "fit_why"]


def tracker_csv(jobs):
    import csv, io
    seen = load_seen()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(TRACKER_FIELDS)
    for j in jobs:
        w.writerow([j["url"], j.get("fit", ""), j["company"], j["title"], j.get("category", ""), j["work_setup"],
                    j["location"], j.get("pay", ""), str(j.get("posted", ""))[:10], seen.get(j["url"], ""),
                    j.get("fit_why", "")])
    return buf.getvalue()


def send_email(path, new_jobs, all_kept, failed, today, ok=0, total=0):
    sender = os.environ.get("EMAIL_ADDRESS")
    password = os.environ.get("EMAIL_APP_PASSWORD")
    to = os.environ.get("EMAIL_TO") or sender
    if not (sender and password):
        print("Email settings missing - skipping email (the Excel file is still saved).")
        return False
    msg = EmailMessage()
    msg["Subject"] = f"{len(new_jobs)} new marketing roles (remote / hybrid in your CA cities) - {today}"
    msg["From"], msg["To"] = sender, to
    lines = [f"New matches today (never sent before): {len(new_jobs)}", ""]
    for j in new_jobs[:40]:
        lines.append(f"- [{j.get('fit', '')}] {j['company']}: {j['title']} ({j['work_setup']}; {j['location'][:60]})"
                     f"\n  {j['url']}")
    if total:
        lines += ["", f"Companies searched today: {ok} of {total}. "
                      f"{len(failed)} couldn't be read or their job system wasn't recognized "
                      f"(see the 'Companies scanned' tab)."]
    lines += ["", "The attached spreadsheet has today's new jobs only. (The small .csv is for your Google Sheet "
                  "tracker - no need to open it.)"]
    msg.set_content("\n".join(lines))
    msg.add_attachment(path.read_bytes(), maintype="application",
                       subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet", filename=path.name)
    # data file for the Google Sheet tracker (all currently open matches)
    msg.add_attachment(tracker_csv(all_kept).encode("utf-8"), maintype="text", subtype="csv",
                       filename=f"job_bot_tracker_{today}.csv")
    last_err = None
    for attempt in range(3):   # Gmail sometimes drops the connection; retry, also over the other port
        try:
            if attempt == 1:
                with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
                    s.starttls()
                    s.login(sender, password)
                    s.send_message(msg)
            else:
                with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as s:
                    s.login(sender, password)
                    s.send_message(msg)
            last_err = None
            break
        except (smtplib.SMTPServerDisconnected, smtplib.SMTPAuthenticationError, OSError) as e:
            last_err = e
            print(f"Email attempt {attempt + 1} failed: {type(e).__name__}: {e}", flush=True)
            time.sleep(20)
    if last_err:
        raise last_err
    print(f"Emailed {to}")
    return True


# ---------------------------------------------------------------------------
# 7. Run
# ---------------------------------------------------------------------------

def company_key(c):
    """Stable id for a company across runs (used for the removed list and the search rotation)."""
    if c.get("board_id"):
        return c["board_id"]
    return (c.get("company_domain") or c.get("domain") or c["name"]).lower().removeprefix("www.")


def load_removed():
    try:
        return json.loads(REMOVED_FILE.read_text())
    except Exception:
        return {}


# Companies dropped before the new hiring systems were added (Workable, Recruitee, BambooHR,
# Rippling, Jobvite, Paylocity) get one more try; if they still can't be read they're dropped again.
RETRY_REMOVED_BEFORE = "2026-10-23"


def retry_once(entry):
    return entry.get("date", "") < RETRY_REMOVED_BEFORE and entry.get("why", "").startswith(("Job system not recognized",
                                                                                            "Couldn't read"))


def clean_board_name(name):
    """Workday gives legal names like '23-2942737 Fisher Scientific Company L.L.C.' or '100 Panera, LLC'."""
    n = re.sub(r"^\s*(\d{2}-\d{7}|\d{1,4})\s+", "", name or "")
    for _ in range(2):
        n = re.sub(r"[,.]?\s+(inc|incorporated|llc|l\.l\.c|ltd|corp|corporation|co|company|lp|l\.p|plc|stores)\.?$", "",
                   n.strip(), flags=re.I)
    n = re.sub(r"^the\s+", "", n.strip(), flags=re.I)
    return n.strip() or name


def load_boards(start_rank=5001):
    try:
        boards = json.loads(BOARDS_FILE.read_text()).get("boards", [])
    except Exception:
        return []
    out = []
    for i, b in enumerate(boards):
        bid = (f"workday:{b['tenant']}" if b["type"] == "workday"
               else f"{b['type']}:{b.get('token') or b.get('company')}").lower()
        out.append({**b, "name": clean_board_name(b.get("name", "")), "rank": start_rank + i,
                    "list": "Top 10K (private)", "board_id": bid,
                    "domain": bid, "company_domain": bid, "source": f"job board list ({b.get('jobs', 0)} US jobs)"})
    return out


def build_company_list(include_boards=None, include_removed=False):
    """Every company the bot searches: Fortune 1000, remote-friendly list, the next largest US public companies,
    and private companies with readable job boards - minus any removed because the bot couldn't get in."""
    explicit = {c["rank"]: c for c in COMPANIES}
    skip = {rank: why for _, rank, why in NOT_YET_AUTOMATED}
    out = []
    f500 = load_f500() + (load_f1000_rest() if INCLUDE_FORTUNE_1000 else [])
    known = {f["domain"].lower().removeprefix("www.") for f in f500}
    extra = []
    for r in load_remote_companies() + (load_next_1000() if INCLUDE_NEXT_1000 else []):
        if not r.get("domain"):
            continue
        d = r["domain"].lower().removeprefix("www.")
        if d not in known:
            known.add(d)
            extra.append(r)
    for f in f500 + extra:
        f["company_domain"] = f["domain"]
        if f["rank"] in skip:
            out.append({**f, "type": "skip", "why": skip[f["rank"]]})
        elif f["rank"] in explicit:
            out.append({**f, **explicit[f["rank"]], "source": "hand-checked"})
        else:
            out.append({**f, "type": "auto", "careers_url": CAREERS_URL_OVERRIDES.get(f["rank"], "")})
    removed = {k: v for k, v in load_removed().items() if not retry_once(v)} \
        if REMOVE_NO_ACCESS and not include_removed else {}
    out = [c for c in out if company_key(c) not in removed and not is_not_employer(c)]
    if INCLUDE_BOARDS if include_boards is None else include_boards:
        def nk(x):
            return re.sub(r"[^a-z0-9]", "", re.sub(r"\b(inc|corp|corporation|company|co|the|group|holdings|stores)\b", "",
                                                  x.lower()))
        have = {nk(c["name"]) for c in out}
        out += [b for b in load_boards() if company_key(b) not in removed and nk(b["name"]) not in have
                and not is_not_employer(b)]
    return out


_run_started = time.time()


def resolve(c, cache, today):
    """Turn an 'auto' company into scanner settings (using the cache when fresh)."""
    key = f"{c['rank']}|{c['name']}"
    hit = cache.get(key)
    if hit and hit.get("date"):
        age = (dt.date.fromisoformat(today) - dt.date.fromisoformat(hit["date"])).days
        if hit.get("config") and not hit.get("failed") and age < REDISCOVER_DAYS:
            return {**c, **hit["config"], "source": "auto (cached)"}, hit.get("careers_url", ""), ""
        if not hit.get("config") and hit.get("v") == DISCOVERY_VERSION and age < RETRY_UNKNOWN_DAYS:
            return None, hit.get("careers_url", ""), hit.get("reason", "") + " (will retry)"
    if time.time() - _run_started > DISCOVERY_MINUTES * 60:
        return None, "", "not checked yet (daily time limit) - will be checked on the next run"
    config, careers_url, reason = disc.discover(c, get, post)
    cache[key] = {"config": config, "careers_url": careers_url, "reason": reason, "date": today, "failed": False,
                  "v": DISCOVERY_VERSION}
    if not config:
        return None, careers_url, reason
    return {**c, **config, "source": "auto (" + reason + ")"}, careers_url, ""


def process(c, cache, today):
    """Scan one company. Returns (log_row, kept_jobs, failed_flag)."""
    if c["type"] == "skip":
        return [c["name"], c["rank"], "Skipped", "", "", "", c["why"]], [], False
    if time.time() - _run_started > SCAN_MINUTES * 60:
        return [c["name"], c["rank"], "Not searched today", "", "", "", "daily time limit reached"], [], False
    careers_url = ""
    if c["type"] == "auto":
        cfg, careers_url, reason = resolve(c, cache, today)
        if not cfg:
            return [c["name"], c["rank"], "Job system not recognized", "", "", "",
                    f"{reason} {careers_url}".strip()], [], True
        c = cfg
    try:
        jobs = SCANNERS[c["type"]](c)
        flagged = [j for j in jobs if is_recruiter_post(j)]
        if len(flagged) >= 2 and len(flagged) * 2 >= len(jobs):   # mostly other companies' jobs: a recruiter/job site
            return [c["name"], c["rank"], "Recruiter or job site", 0, len(jobs), f"{c['type']} - {c.get('source', '')}",
                    f"{len(flagged)} of {len(jobs)} matching jobs are posted for clients"], [], True
        kept = [j for j in jobs if keep(j) and not is_recruiter_post(j)]
        return [c["name"], c["rank"], "OK", len(kept), len(jobs), f"{c['type']} - {c.get('source', '')}",
                careers_url], kept, False
    except RateLimited as e:
        return [c["name"], c["rank"], "Not searched today", 0, 0, c["type"],
                f"{e} - will be checked on the next run"], [], False
    except Exception as e:
        if "429" in str(e):   # a slow-down answer is temporary: never drop the company for it
            return [c["name"], c["rank"], "Not searched today", 0, 0, c["type"],
                    "site asked the bot to slow down - will be checked on the next run"], [], False
        key = f"{c['rank']}|{c['name']}"
        if key in cache:
            cache[key]["failed"] = True   # try to re-discover next time
        where = c.get("host") or c.get("token") or c.get("company") or ""
        return [c["name"], c["rank"], "Couldn't read", 0, 0, f"{c['type']} {where}".strip(),
                f"{type(e).__name__}: {e}"[:300]], [], True


def browser_pass(companies, cache, today, log, failed):
    """Retry companies discovered today without success, using a real browser. Returns kept jobs."""
    import browser_discover as bd
    if not bd.available():
        print("(browser discovery skipped: playwright isn't installed)")
        return []
    by_key = {f"{c['rank']}|{c['name']}": c for c in companies if c["type"] == "auto"}
    todo = []
    for key, c in by_key.items():
        hit = cache.get(key) or {}
        if not hit.get("config") and hit.get("date") == today and not hit.get("browser"):
            todo.append((c, hit.get("careers_url", "")))
    if not todo:
        return []
    print(f"Opening {len(todo)} careers pages in a browser...", flush=True)
    rows = {(r[1], r[0]): i for i, r in enumerate(log)}
    kept_jobs = []
    # keep the whole run inside RUN_MINUTES so the email always goes out before the job's time limit
    minutes = min(BROWSER_MINUTES, RUN_MINUTES - (time.time() - _run_started) / 60)
    if minutes < 3:
        print(f"(browser step skipped today: run time limit reached; {len(todo)} wait for the next run)")
        return []
    for c, cfg, url, reason in bd.discover_many(todo, get, minutes=minutes):
        key = f"{c['rank']}|{c['name']}"
        cache[key].update({"browser": True, "careers_url": url or cache[key].get("careers_url", "")})
        if not cfg:
            cache[key]["reason"] = reason
            continue
        cache[key].update({"config": cfg, "reason": reason, "failed": False})
        row, kept, bad = process(c, cache, today)
        i = rows.get((c["rank"], c["name"]))
        if i is not None:
            log[i] = row
        if not bad and c["name"] in failed:
            failed.remove(c["name"])
        kept_jobs += kept
        print(f"  {c['name']}: {row[2]} ({row[3]} kept)", flush=True)
    return kept_jobs


def run(companies=None, send=True):
    today = dt.date.today().isoformat()
    companies = companies if companies is not None else build_company_list()
    seen = load_seen()
    cache = disc.load_cache(DISCOVERED_FILE)
    all_jobs, log, failed = [], [], []
    started = time.time()
    global _run_started
    _run_started = started

    try:
        last = json.loads(LAST_SEARCHED_FILE.read_text())
    except Exception:
        last = {}
    # companies searched longest ago go first, so anything cut off by the time limit is first in line next run
    companies = sorted(companies, key=lambda c: last.get(company_key(c), ""))
    if os.environ.get("ONLY_UNSEARCHED_TODAY", "").lower() == "true":   # catch-up run: skip companies already searched today
        before = len(companies)
        companies = [c for c in companies if last.get(company_key(c), "") != today]
        print(f"Catch-up run: searching {len(companies)} companies not yet searched today (skipping {before - len(companies)})")
    removed = load_removed()
    newly_removed = []
    pool = ThreadPoolExecutor(max_workers=PARALLEL_COMPANIES)
    futures = {pool.submit(process, c, cache, today): c for c in companies}
    # Hard stop: a company whose site hangs must never hold up the whole run (the job is killed at 240 min)
    wait_left = SCAN_MINUTES * 60 + 300 - (time.time() - started)
    done_futs = set()
    try:
        for n, fut in enumerate(as_completed(futures, timeout=max(wait_left, 60)), 1):
            done_futs.add(fut)
            c = futures[fut]
            try:
                row, kept, bad = fut.result()
            except Exception as e:  # should not happen, but never let one company stop the run
                row, kept, bad = [c["name"], c["rank"], "Error", 0, 0, "", str(e)[:300]], [], True
            if row[2] in ("OK", "Job system not recognized", "Couldn't read", "Skipped", "Recruiter or job site"):
                last[company_key(c)] = today
            if row[2] == "OK" and company_key(c) in removed:   # a dropped company that can be read again
                removed.pop(company_key(c), None)
            if REMOVE_NO_ACCESS and (bad or row[2] == "Skipped") and not TRANSIENT_ERROR.search(f"{row[5]} {row[6]}"):
                removed[company_key(c)] = {"name": c["name"], "rank": c["rank"], "date": today,
                                           "why": f"{row[2]}: {row[6] or row[5]}"[:200]}
                newly_removed.append(c["name"])
                row = row[:2] + ["Removed (no access)"] + row[3:]
            log.append(row)
            all_jobs += kept
            if bad and not REMOVE_NO_ACCESS:
                failed.append(c["name"])
            print(f"[{n}/{len(companies)}] {row[0]}: {row[2]} ({row[3]} kept)", flush=True)
            if n % 50 == 0:   # save what was learned so far, in case the run is cut short
                try:
                    disc.save_cache(DISCOVERED_FILE, dict(cache))
                except Exception:
                    pass
    except FutureTimeout:
        stuck = [futures[f] for f in futures if f not in done_futs]
        print(f"Time limit: giving up on {len(stuck)} companies that were still loading", flush=True)
        for c in stuck:
            log.append([c["name"], c["rank"], "Not searched today", 0, 0, "",
                        "site was too slow today - will be checked on the next run"])
    pool.shutdown(wait=False, cancel_futures=True)

    # Second chance: open careers pages whose job system wasn't found in a real browser
    if USE_BROWSER:
        all_jobs += browser_pass(companies, cache, today, log, failed)

    disc.save_cache(DISCOVERED_FILE, cache)
    LAST_SEARCHED_FILE.write_text(json.dumps(last, indent=0, sort_keys=True))
    if REMOVE_NO_ACCESS:
        REMOVED_FILE.write_text(json.dumps(removed, indent=1, sort_keys=True))
        print(f"Removed {len(newly_removed)} companies the bot couldn't get into ({len(removed)} removed in total)")
    log.sort(key=lambda r: r[1])
    STATUS_FILE.write_text(json.dumps(
        {"date": today, "companies": [dict(zip(["company", "rank", "status", "kept", "role_matches", "job_system",
                                                "details"], r)) for r in log]}, indent=1))

    # de-duplicate (same posting can appear under several search terms)
    unique = {j["url"]: j for j in all_jobs}
    # the same posting on a company's second board (e.g. "Rithum" and "Rithum LinkedIn Board"): keep one
    same = {}
    for u, j in list(unique.items()):
        k = (j["title"].lower(), j["location"].lower(), j.get("pay", ""))
        if k in same and j["company"].split()[0].lower() == unique[same[k]]["company"].split()[0].lower():
            unique.pop(u)
        else:
            same[k] = u
    for u, j in list(unique.items()):   # pay floor: drop postings whose range tops out under MIN_PAY_TO_KEEP
        nums = [_money(x) for x in re.findall(r"\$\s?[\d,.]+\s?k?", j.get("pay", ""), re.I)]
        nums = [n for n in nums if n >= 1000]
        hourly = re.search(r"/\s*h(?:ou)?r|per hour|hourly", j.get("pay", ""), re.I)
        if MIN_PAY_TO_KEEP and nums and not hourly and max(nums) < MIN_PAY_TO_KEEP:
            unique.pop(u)
    for j in unique.values():
        j["fit"], j["fit_why"] = fit_score(j)
    kept = sorted(unique.values(), key=lambda j: (-j["fit"], j["rank"], j["title"]))
    new_jobs = [j for j in kept if j["url"] not in seen]
    for j in kept:
        seen.setdefault(j["url"], today)

    minutes = (time.time() - started) / 60
    ok = sum(1 for r in log if r[2] == "OK")
    err_file = HERE / "last_error.txt"
    try:
        path = build_excel(new_jobs, kept, log, seen, today)
        save_seen(seen)   # saved even if the email fails, so tomorrow's "New today" sheet only has jobs not seen before
        print(f"Saved {path} | companies searched OK: {ok}/{len(companies)} | new: {len(new_jobs)} | "
              f"all kept: {len(kept)} | took {minutes:.1f} min")
        send_if_nothing = os.environ.get("SEND_IF_NOTHING_NEW", "true").lower() == "true"
        if send and (new_jobs or send_if_nothing):
            if send_email(path, new_jobs, kept, failed, today, ok, len(companies)) is False:
                raise RuntimeError("email settings missing")
    except Exception:
        # keep the error where it can be read
        err_file.write_text(f"{today}\n{traceback.format_exc()}")
        print(traceback.format_exc(), flush=True)
        sys.exit(1)
    if err_file.exists():
        err_file.unlink()
    if ok == 0:
        sys.exit(1)  # nothing worked at all - something is badly wrong
    return path


if __name__ == "__main__":
    run()
    sys.stdout.flush()
    os._exit(0)   # don't wait for any company request that is still hanging in the background
