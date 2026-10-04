"""
Companies the job bot scans. Every entry points at the company's OWN careers
system (the place their careers site sends you to search and apply). No job
boards or aggregators.

Each entry needs:
  name    - company name shown in the spreadsheet
  rank    - Fortune 500 rank (2026 list)
  type    - which kind of careers system it is (see job_bot.py for the list)
  ...plus the settings that system needs.

HOW TO ADD A COMPANY THAT USES WORKDAY
  1. Go to the company's careers page and click "Search jobs".
  2. If the address looks like  https://ACME.wd5.myworkdayjobs.com/ACME_Careers
     then add:
       {"name": "Acme", "rank": 123, "type": "workday",
        "host": "https://acme.wd5.myworkdayjobs.com", "tenant": "acme",
        "site": "ACME_Careers"},
     (tenant = the first part of the address, site = the part after the slash)
"""

COMPANIES = [
    # --- Workday career sites -------------------------------------------
    {"name": "CVS Health", "rank": 6, "type": "workday",
     "host": "https://cvshealth.wd1.myworkdayjobs.com", "tenant": "cvshealth", "site": "CVS_Health_Careers"},
    {"name": "The Cigna Group", "rank": 14, "type": "workday",
     "host": "https://cigna.wd5.myworkdayjobs.com", "tenant": "cigna", "site": "cignacareers"},
    {"name": "Cardinal Health", "rank": 15, "type": "workday",
     "host": "https://cardinalhealth.wd1.myworkdayjobs.com", "tenant": "cardinalhealth", "site": "EXT"},
    {"name": "Nvidia", "rank": 16, "type": "workday",
     "host": "https://nvidia.wd5.myworkdayjobs.com", "tenant": "nvidia", "site": "NVIDIAExternalCareerSite"},
    {"name": "Elevance Health", "rank": 18, "type": "workday",
     "host": "https://elevancehealth.wd1.myworkdayjobs.com", "tenant": "elevancehealth", "site": "ANT"},
    {"name": "Centene", "rank": 19, "type": "workday",
     "host": "https://centene.wd5.myworkdayjobs.com", "tenant": "centene", "site": "Centene_External"},
    {"name": "Chevron", "rank": 21, "type": "workday",
     "host": "https://chevron.wd5.myworkdayjobs.com", "tenant": "chevron", "site": "jobs"},
    {"name": "General Motors", "rank": 23, "type": "workday",
     "host": "https://generalmotors.wd5.myworkdayjobs.com", "tenant": "generalmotors", "site": "Careers_GM"},
    {"name": "Home Depot", "rank": 25, "type": "workday",
     "host": "https://homedepot.wd5.myworkdayjobs.com", "tenant": "homedepot", "site": "CareerDepot"},
    {"name": "Fannie Mae", "rank": 26, "type": "workday",
     "host": "https://fanniemae.wd1.myworkdayjobs.com", "tenant": "fanniemae", "site": "FannieMaeCareers"},
    {"name": "Verizon", "rank": 28, "type": "workday",
     "host": "https://verizon.wd12.myworkdayjobs.com", "tenant": "verizon", "site": "verizon-careers"},
    {"name": "Freddie Mac", "rank": 32, "type": "workday",
     "host": "https://freddiemac.wd5.myworkdayjobs.com", "tenant": "freddiemac", "site": "External"},
    {"name": "Humana", "rank": 33, "type": "workday",
     "host": "https://humana.wd5.myworkdayjobs.com", "tenant": "humana", "site": "Humana_External_Career_Site"},
    {"name": "Target", "rank": 41, "type": "workday",
     "host": "https://target.wd5.myworkdayjobs.com", "tenant": "target", "site": "targetcareers"},

    # --- Oracle career sites -------------------------------------------
    {"name": "JPMorgan Chase", "rank": 12, "type": "oracle",
     "host": "https://jpmc.fa.oraclecloud.com", "site_number": "CX_1001", "site_path": "CX_1001"},
    {"name": "Dell Technologies", "rank": 40, "type": "oracle",
     "host": "https://enterpriseplatform.dell.com", "site_number": "CX_1001", "site_path": "careers"},

    # --- Companies with their own careers systems ------------------------
    {"name": "Amazon", "rank": 1, "type": "amazon"},
    {"name": "Alphabet (Google)", "rank": 5, "type": "google"},
    {"name": "Microsoft", "rank": 11, "type": "microsoft"},
    {"name": "Apple", "rank": 4, "type": "apple"},
    {"name": "Pfizer", "rank": 69, "type": "workday",   # pfizer.com blocks GitHub; job system confirmed by hand
     "host": "https://pfizer.wd1.myworkdayjobs.com", "tenant": "pfizer", "site": "PfizerCareers"},
    {"name": "Costco Wholesale", "rank": 13, "type": "jibe", "host": "https://careers.costco.com"},
    {"name": "Intuit", "rank": 219, "type": "talentbrew",
     "host": "https://jobs.intuit.com", "org_id": "27595", "lang_prefix": ""},
    {"name": "HP", "rank": 80, "type": "pcsx", "host": "https://apply.hp.com", "domain": "hp.com"},
    {"name": "McKesson", "rank": 8, "type": "talentbrew",
     "host": "https://careers.mckesson.com", "org_id": "733", "lang_prefix": "/en"},
    {"name": "Comcast", "rank": 36, "type": "talentbrew",
     "host": "https://jobs.comcast.com", "org_id": "45483", "lang_prefix": ""},
]

# Every other Fortune 500 company (see f500_list.py) is handled AUTOMATICALLY:
# the bot opens the company's careers page and figures out its job system.
# If it can't find a company's careers page, put the address here (rank: url).
CAREERS_URL_OVERRIDES = {
    2: "https://careers.walmart.com",
    3: "https://careers.unitedhealthgroup.com",
    9: "https://jobs.exxonmobil.com",
    10: "https://careers.cencora.com",
    17: "https://www.metacareers.com/jobs",
    20: "https://careers.bankofamerica.com",
    24: "https://jobs.citi.com",
    34: "https://www.att.jobs",
    35: "https://higher.gs.com",
    37: "https://www.wellsfargojobs.com",
}

# Companies to leave out on purpose: (name, rank, reason)
NOT_YET_AUTOMATED = [
    ("Berkshire Hathaway", 7, "Holding company with no corporate hiring; its subsidiaries hire separately"),
]
