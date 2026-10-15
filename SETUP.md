# Fortune 1000 Remote Marketing Job Bot — Setup Guide

Every day at about 11 AM Pacific this bot:

1. Searches the **own careers site** of every Fortune 1000 company (plus a list of remote-friendly companies) for Growth,
   Lifecycle, Email, Field, and Demand Generation marketing roles. It never uses
   job boards.
2. Keeps only:
   - **fully remote** US roles, and
   - **hybrid** roles in San Francisco, Dublin, Pleasanton, Modesto, or Stockton, CA.
3. Emails you an Excel file with three tabs:
   - **New today**: postings you haven't been sent before.
   - **All current matches**: everything still open.
   - **Companies scanned**: one row for every company, showing whether it was
     searched, which job system it uses, and why if it couldn't be searched.

Setup takes about 15 minutes. Everything used here is free.

### How it covers 500 companies

Every company's job search lives somewhere different. For example, CVS's is
`cvshealth.wd1.myworkdayjobs.com`, and Adobe's is `careers.adobe.com`. The bot
finds each one automatically:

1. It opens the company's careers page.
2. It finds the job system the page uses. It can read Workday, Oracle, Phenom,
   SuccessFactors, iCIMS, Eightfold, Radancy, Greenhouse, and Lever, plus the
   custom systems at Amazon, Google, Microsoft, and Apple.
3. It searches that system and saves what it learned in `discovered.json`, so
   it doesn't have to repeat this every day. It re-checks every 14 days, or
   sooner if a search fails.

Some companies have unusual careers sites the bot won't recognize. Those show
up as **"Job system not recognized"** on the "Companies scanned" tab, with the
careers page address. They aren't skipped silently.

**The company list** (`f500_list.py` and `f1000_list.py`) comes from us500.com's
2026 Fortune 1000 list, which publishes 954 public companies. Turn ranks 501-1000
off with `INCLUDE_FORTUNE_1000 = False` in `job_bot.py`. Fortune's own complete list is behind its
paywall. Berkshire Hathaway is left out on purpose: it's a holding company with
no corporate hiring.

**Only new jobs are emailed:** the spreadsheet holds jobs never sent before; the Google Sheet tracker keeps the full running list.

**Top 10,000 and the no-access rule.** The bot searches up to 10,000 companies: the lists above, the
largest US public companies by revenue down to $100M, and private companies whose job boards it can read
directly (Greenhouse, Lever, Ashby, Workday; picked by how many US jobs they have open, from the MIT-licensed
lists at github.com/Feashliaa/job-board-aggregator - see `build_boards.py`, refreshed twice a month by
`boards.yml`). Job sites and recruiters (companies posting other companies' jobs) are left out: a list in `NOT_EMPLOYERS` in `job_bot.py`, plus any board where most matching jobs say they are "for our client". Any company the bot can't get into is dropped the first time and recorded in `removed.json`
with the reason; delete its entry there to have it tried again. Turn the rule off with
`REMOVE_NO_ACCESS = False`. Companies cut off by the daily time limit go first the next day.

**The next 1,000 by revenue** (`next1000_list.py`, about 1,040 companies with roughly
$440M-$3B in yearly revenue) comes from stockanalysis.com's list of US-listed companies by
revenue, minus anything already on the lists above. They show as "Next 1000" in the
Fortune Rank column. Turn them off with `INCLUDE_NEXT_1000 = False` in `job_bot.py`.

---

## Step 1 — Create a free GitHub account (skip if you have one)

Go to https://github.com/signup and follow the prompts.

## Step 2 — Create a private repository

1. Click the **+** in the top-right corner, then **New repository**.
2. Name it `fortune-job-bot`.
3. Select **Private**.
4. Click **Create repository**.

## Step 3 — Upload the files

1. On the new repo page, click **uploading an existing file**.
2. Drag in these files from the zip, then click **Commit changes**:
   - `job_bot.py`
   - `companies.py`
   - `f500_list.py`
   - `discover.py`
   - `requirements.txt`
   - `SETUP.md`
3. Add the daily schedule. The `.github` folder is often hidden on Mac and
   Windows, so create this file by hand:
   - Click **Add file**, then **Create new file**.
   - In the name box, type exactly `.github/workflows/daily.yml`. The slashes create the folders.
   - Open `daily.yml` from the zip in any text editor, copy everything, and paste it in.
   - Click **Commit changes**.

## Step 4 — Make a Gmail "app password"

The bot sends the email from your Gmail account. Google requires a special
app password for this; your normal password won't work.

1. Go to https://myaccount.google.com/security.
2. Turn on **2-Step Verification** if it isn't already on. App passwords require it.
3. Go to https://myaccount.google.com/apppasswords.
4. Type the name `job bot` and click **Create**.
5. Copy the 16-character password it shows. You won't see it again.

## Step 5 — Add your settings as GitHub Secrets

Secrets keep your password out of the code.

1. In your repo, click **Settings**, then **Secrets and variables**, then **Actions**.
2. Click **New repository secret** and add each of these three:

| Name | Value |
|---|---|
| `EMAIL_ADDRESS` | your Gmail address |
| `EMAIL_APP_PASSWORD` | the 16-character app password from Step 4 |
| `EMAIL_TO` | where to send the results (can be the same Gmail) |

## Step 6 — Let the bot save its memory

The bot keeps two small files: `seen_jobs.json`, so each posting is flagged as
"new" only once, and `discovered.json`, which records where each company's job
system is.

1. Go to **Settings**, then **Actions**, then **General**.
2. Under **Workflow permissions**, select **Read and write permissions**.
3. Click **Save**.

## Step 7 — Run it once now to test

1. Click the **Actions** tab. If asked, click to enable workflows.
2. Click **Daily Job Scanner** on the left.
3. Click **Run workflow** on the right, then the green **Run workflow** button.
4. **The first run takes longer** than later runs, because the bot has to find
   every company's job system. Expect roughly 30–60 minutes. Later runs reuse
   what it learned and should be faster. A green check means it finished.
5. Check your email for the Excel file.

If there's a red X, click into the run and open the **Run the scanner** step to
see the error. Copy that text and send it to me (Claude), and I'll fix it.

> **After the first run, send me two things:**
> - The last line of the **Run the scanner** step. It shows how many companies
>   were searched and how many minutes it took.
> - The **Companies scanned** tab, or just the rows marked "Job system not
>   recognized" or "Couldn't read".
>
> I'll fix as many of those companies as I can. I haven't been able to do a live
> test from GitHub's servers, so expect some companies to need fixing after the
> first run.

**Your GitHub minutes:** private repos get 2,000 free minutes a month, about 65
minutes a day. If the daily run regularly takes longer than about 60 minutes,
tell me and I'll split the list so each half runs every other day.

---

## Customizing

All settings are near the top of the files. To edit a file on GitHub, open it
and click the pencil icon.

| What to change | Where |
|---|---|
| **Columns in your Excel file** (add, remove, reorder) | `job_bot.py` → `EXCEL_COLUMNS`. The list of available columns is right above it. |
| Search words sent to each careers site | `job_bot.py` → `SEARCH_TERMS` |
| Which job titles count as a match | `job_bot.py` → `ROLE_PATTERNS` and `EXCLUDE_TITLES` |
| Cities where hybrid roles are OK | `job_bot.py` → `HYBRID_OK_CITIES` |
| When it runs | Once a day at about 11 AM Pacific. Change the `cron` lines and the 11 AM check in `.github/workflows/daily.yml` (times there are UTC) |
| **Fit score** (your job levels, $120k minimum, favorite role types, keywords) | `job_bot.py` → the "Fit score" settings near the top |
| Add or remove remote-friendly companies | `remote_companies.py` → one line per company: `Company|website` |
| Fix a company the bot couldn't find | `companies.py` → add its careers page address to `CAREERS_URL_OVERRIDES` |
| Add other companies | `remote_companies.py` → add a line `Company|website` |

**Run time and daylight saving.** GitHub schedules are in UTC, so the workflow has
two entries (18:03 and 19:03 UTC) and only the one that lands at 11 AM Pacific does
any work; the other stops after a few seconds. GitHub sometimes starts scheduled
runs a few minutes late.

**Browser step.** Careers pages that only show their job system after the page's
scripts run are opened in a real (headless) Chrome browser. This adds up to 20
minutes on days with companies to retry (`BROWSER_MINUTES` in `job_bot.py`), and
`USE_BROWSER = False` turns it off.

**Hand-checked companies.** 21 companies have settings I confirmed by hand, so
the bot doesn't need to discover them: CVS, Cigna, Cardinal Health, Nvidia,
Elevance, Centene, Chevron, GM, Home Depot, Fannie Mae, Verizon, Freddie Mac,
Humana, Target, JPMorgan Chase, Dell, Amazon, Google, Microsoft, McKesson, and
Comcast. Apple is read with its own reader. Everyone else is found automatically.

---

## Your running tracker (Google Sheet)

Every bot email includes a small data file. A script in your Google Sheet reads
it every hour and keeps one running list. New jobs are added with Status "New",
existing jobs get updated, and jobs that drop out of the results are marked.
It also reads your application confirmation emails ("Thanks for applying to
...") from the past year. Any job in the tracker you've applied to is marked
**Applied** with the date, and every application it finds is listed on a
**My applications** tab, even ones that don't match a tracker job. Apart from
setting "Applied" on jobs still marked New or Interested, your **Status** and
**Your notes** columns are never changed.

To set it up (about 3 minutes):
1. Go to https://sheets.new and name the sheet `Job Bot Tracker`.
2. Click **Extensions**, then **Apps Script**.
3. Delete what's there, paste in everything from `tracker/tracker.gs`, and click the **Save** icon.
4. In the function menu at the top, choose **setup**, then click **Run**.
5. Google will ask you to allow access to your Sheet and Gmail. Choose your
   account, then **Advanced**, then **Go to (unsafe)**, then **Allow**.
   It says "unsafe" only because you wrote the script yourself and Google
   hasn't reviewed it. It runs only in your own account.
