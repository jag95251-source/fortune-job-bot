/**
 * Job Bot Tracker
 * ----------------
 * Keeps one running list of every job the bot finds, inside this Google Sheet.
 * Every hour it checks your Gmail "Job Bot" label for the newest bot email,
 * reads the attached data file, and:
 *   - adds new jobs to the bottom (Status = "New")
 *   - updates fit score, pay, etc. for jobs already in the sheet
 *   - marks jobs that dropped out of the bot's results
 * It also reads your application confirmation emails ("Thanks for applying to ...")
 * and marks matching jobs as "Applied". Every application it finds is listed on the
 * "My applications" tab. Apart from that, your "Status" and "Your notes" are never changed.
 *
 * SETUP (once): Extensions > Apps Script, paste this file, click Save, choose
 * "setup" in the function menu, click Run, and allow access when Google asks.
 */

const GMAIL_LABEL = 'job-bot';   // the Gmail label "Job Bot" (Gmail search writes spaces as dashes)
const SHEET_NAME = 'Jobs';
const STATUSES = ['New', 'Interested', 'Applied', 'Interviewing', 'Offer', 'Not a fit', 'Closed'];

// [sheet column header, matching field in the bot's data file]
const DATA_COLUMNS = [
  ['Fit (1-10)', 'fit'], ['Company', 'company'], ['Title', 'title'], ['Role type', 'role_type'],
  ['Work setup', 'work_setup'], ['Location', 'location'], ['Pay', 'pay'], ['Posted', 'posted'],
  ['First seen', 'first_seen'], ['Why this fit score', 'fit_why'],
];
const HEADERS = ['Status', 'Your notes', 'In latest results?', 'Added to tracker']
  .concat(DATA_COLUMNS.map(c => c[0])).concat(['Link']);
const COL = name => HEADERS.indexOf(name);   // 0-based column index

function setup() {
  getSheet_();
  appsSheet_();
  ScriptApp.getProjectTriggers()
    .filter(t => ['importLatest', 'hourly'].indexOf(t.getHandlerFunction()) >= 0)
    .forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('hourly').timeBased().everyHours(1).create();
  PropertiesService.getScriptProperties().deleteProperty('lastMessageId');
  PropertiesService.getScriptProperties().deleteProperty('appsLastScan');
  hourly();
}

/** Runs every hour: bring in the bot's latest jobs, then mark the ones you've applied to. */
function hourly() {
  importLatest();
  markApplied();
}

function getSheet_() {
  const ss = SpreadsheetApp.getActive();
  let sh = ss.getSheetByName(SHEET_NAME);
  if (!sh) sh = ss.insertSheet(SHEET_NAME, 0);
  if (sh.getLastRow() === 0) {
    sh.getRange(1, 1, 1, HEADERS.length).setValues([HEADERS])
      .setFontWeight('bold').setBackground('#1F3864').setFontColor('#FFFFFF');
    sh.setFrozenRows(1);
    const widths = {'Status': 110, 'Your notes': 220, 'Title': 300, 'Company': 170, 'Location': 220,
                    'Why this fit score': 280, 'Link': 260};
    HEADERS.forEach((h, i) => sh.setColumnWidth(i + 1, widths[h] || 110));
  }
  return sh;
}

/** Find the newest bot email that has a tracker data file. */
function newestTrackerFile_() {
  let newest = null;
  GmailApp.search('label:' + GMAIL_LABEL + ' newer_than:10d', 0, 20).forEach(thread => {
    thread.getMessages().forEach(m => {
      const att = m.getAttachments().find(a => /^job_bot_tracker_.*\.csv$/.test(a.getName()));
      if (att && (!newest || m.getDate() > newest.date)) newest = {date: m.getDate(), id: m.getId(), att: att};
    });
  });
  return newest;
}

function importLatest() {
  const props = PropertiesService.getScriptProperties();
  const latest = newestTrackerFile_();
  if (!latest || props.getProperty('lastMessageId') === latest.id) return;   // nothing new

  const csv = Utilities.parseCsv(latest.att.getDataAsString('UTF-8'));
  const keys = csv.shift();
  const today = Utilities.formatDate(new Date(), Session.getScriptTimeZone(), 'yyyy-MM-dd');
  const incoming = {};
  csv.forEach(r => { if (r.length === keys.length) incoming[r[keys.indexOf('url')]] = r; });

  const sh = getSheet_();
  const n = sh.getLastRow() - 1;
  const rows = n > 0 ? sh.getRange(2, 1, n, HEADERS.length).getValues() : [];
  const fill = (row, r) => DATA_COLUMNS.forEach(([header, key]) => {
    if (keys.indexOf(key) < 0) return;
    let v = r[keys.indexOf(key)];
    if (key === 'fit' && v !== '') v = Number(v);
    row[COL(header)] = v;
  });

  // update jobs already in the sheet
  const inSheet = {};
  rows.forEach(row => {
    const url = row[COL('Link')];
    inSheet[url] = true;
    if (incoming[url]) {
      fill(row, incoming[url]);
      row[COL('In latest results?')] = 'Yes';
    } else if (row[COL('In latest results?')] === 'Yes') {
      row[COL('In latest results?')] = 'No (since ' + today + ')';
    }
  });
  // add new jobs
  Object.keys(incoming).forEach(url => {
    if (inSheet[url]) return;
    const row = new Array(HEADERS.length).fill('');
    row[COL('Status')] = 'New';
    row[COL('In latest results?')] = 'Yes';
    row[COL('Added to tracker')] = today;
    row[COL('Link')] = url;
    fill(row, incoming[url]);
    rows.push(row);
  });

  // jobs in the latest results first, best fit first
  rows.sort((a, b) => {
    const live = r => (r[COL('In latest results?')] === 'Yes' ? 0 : 1);
    return live(a) - live(b) || (Number(b[COL('Fit (1-10)')]) || 0) - (Number(a[COL('Fit (1-10)')]) || 0);
  });
  if (rows.length) {
    sh.getRange(2, 1, rows.length, HEADERS.length).setValues(rows);
    const rule = SpreadsheetApp.newDataValidation().requireValueInList(STATUSES, true).setAllowInvalid(true).build();
    sh.getRange(2, COL('Status') + 1, rows.length, 1).setDataValidation(rule);
    sh.getRange(2, 1, rows.length, HEADERS.length).setVerticalAlignment('top').setWrap(true);
    // a filter over whole columns, so new rows are always included
    if (!sh.getFilter()) sh.getRange(1, 1, sh.getMaxRows(), HEADERS.length).createFilter();
  }
  props.setProperty('lastMessageId', latest.id);
}


/* ---------------------------------------------------------------------------
 * Applications: read "thanks for applying" emails and mark matching jobs Applied
 * ------------------------------------------------------------------------- */

const APPS_SHEET = 'My applications';
const APP_HEADERS = ['Applied on', 'Company', 'Role', 'Matched job in tracker', 'Email subject', 'From',
                     'Open email', 'Message id'];
const CONFIRM_QUERY = '("thank you for applying" OR "thanks for applying" OR "application received" OR ' +
  '"received your application" OR "your application for" OR "application has been submitted" OR ' +
  '"application was received" OR "applying to" OR "applying for") -label:' + GMAIL_LABEL + ' newer_than:365d';
const ATS_DOMAINS = /greenhouse|ashbyhq|lever\.co|myworkday|icims|gem\.com|dayforce|paylocity|ukg|adp\.com|jobtarget|applytojob|breezy|hibob|rippling|pinpoint|smartrecruiters|workable|jobvite|taleo|successfactors|bamboohr|jazzhr|recruitee|teamtailor|oraclecloud|avature|eightfold|phenom|talent\./i;
const GENERIC = ['inc', 'corp', 'corporation', 'company', 'co', 'the', 'group', 'holdings', 'llc', 'ltd', 'plc',
                 'usa', 'us', 'and', 'international'];

function appsSheet_() {
  const ss = SpreadsheetApp.getActive();
  let sh = ss.getSheetByName(APPS_SHEET);
  if (!sh) sh = ss.insertSheet(APPS_SHEET);
  if (sh.getLastRow() === 0) {
    sh.getRange(1, 1, 1, APP_HEADERS.length).setValues([APP_HEADERS])
      .setFontWeight('bold').setBackground('#1F3864').setFontColor('#FFFFFF');
    sh.setFrozenRows(1);
    [110, 170, 280, 280, 300, 220, 120, 10].forEach((w, i) => sh.setColumnWidth(i + 1, w));
  }
  return sh;
}

function clean_(x) {
  return String(x || '').replace(/\s+/g, ' ').replace(/^[\s"'“(]+|[\s"'”.!,:;)]+$/g, '').trim();
}

/** Pull the company and role out of a confirmation email. */
function parseApplication_(subject, from, body) {
  const t = (subject + ' | ' + body).replace(/&amp;/g, '&').replace(/\s+/g, ' ')
    .replace(/\b(Sr|Jr|Inc|Co|St)\./g, '$1').replace(/Recruiting Workflow:\s*/i, '');
  // a role name ends at words like "position"/"role", at " at Company", or at the end of a sentence
  const END = `(?= position| role\\b| opening| job\\b| at | with |!|\\. |\\.$| and we| which | is in | \\||$)`;
  const R = `["“]?(.{3,90}?)["”]?`;
  const rolePats = [
    new RegExp(`application (?:for|to) (?:the )?(?:position (?:of )?)?${R}${END}`, 'i'),
    new RegExp(`appl(?:ying|ied)(?: to| for) (?:the|our|an?) ${R}${END}`, 'i'),
    new RegExp(`interest in (?:the|our) ${R}${END}`, 'i'),
    new RegExp(`(?:position|role) of ${R}${END}`, 'i'),
    new RegExp(`and our ${R}(?= position| role\\b| opening)`, 'i'),
    new RegExp(`Req #?\\w+[-:\\s]+${R}(?= Dear| \\||$)`, 'i'),
    new RegExp(`Application Received for:? ${R}(?= Please| \\||$)`, 'i'),
  ];
  let role = '', company = '';
  for (const p of rolePats) {
    const m = t.match(p);
    if (m && !/^(this|a|an|our|the|your|position|role)$/i.test(clean_(m[1]))) { role = clean_(m[1]); break; }
  }
  const NAME = `([A-Z0-9][\\w&.'+ -]{1,50}?)`;
  const STOP = `(?=[!.,|]| for | and | - | is | has | on | to | we | our | Hi | Hello | Dear |$)`;
  const companyPats = [
    new RegExp(`(?:position|role|opening|${role ? role.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') : 'zzzz'}) at ${NAME}${STOP}`),
    new RegExp(`(?:applying|applied|application|apply) (?:to|at|with) (?!the |our |this |a |an )${NAME}${STOP}`),
    new RegExp(`interest in (?:joining )?(?!the |our |a |an |this )${NAME}${STOP}`),
    new RegExp(`career at ${NAME}${STOP}`),
    new RegExp(`team at ${NAME}${STOP}`),
    new RegExp(`^${NAME}: Your application`),
    new RegExp(`Update - ${NAME}(?= \\||$)`),
    /^\(([^)]+)\)/,
  ];
  for (const p of companyPats) {
    const m = t.match(p);
    if (m) { company = clean_(m[1]).replace(/,? Inc$/i, ''); break; }
  }
  if (!company) {
    const addr = (String(from).match(/<([^>]+)>/) || [null, String(from)])[1];
    const [local, domain] = addr.toLowerCase().split('@');
    if (domain && !ATS_DOMAINS.test(domain)) company = domain.split('.').slice(-2)[0];
    else if (local && !/^(no-?reply|noreply|do-?not-?reply|notify|notifications?|careers?|jobs|recruiting|talent|hr)\b/.test(local))
      company = local.split('+')[0];
  }
  return {company: company, role: role};
}

function words_(x) {
  return String(x || '').toLowerCase().replace(/\bsr\b\.?/g, 'senior').replace(/&/g, ' and ')
    .split(/[^a-z0-9]+/).filter(w => w && GENERIC.indexOf(w) < 0);
}

function sameCompany_(jobCompany, app) {
  const names = [String(jobCompany).split('(')[0]];
  const alias = String(jobCompany).match(/\(([^)]+)\)/);
  if (alias) names.push(alias[1]);
  const theirs = words_(app.company).join('');
  const context = words_(app.subject + ' ' + app.from).join('');
  return names.some(n => {
    const key = words_(n).join('');
    if (key.length < 2) return false;
    return theirs === key || (key.length >= 4 && (theirs.indexOf(key) >= 0 || (theirs.length >= 4 && key.indexOf(theirs) >= 0)))
      || (key.length >= 5 && context.indexOf(key) >= 0);
  });
}

function sameRole_(jobTitle, appRole) {
  const a = words_(jobTitle), b = words_(appRole);
  if (!a.length || !b.length) return false;
  const inB = a.filter(w => b.indexOf(w) >= 0).length;
  const inA = b.filter(w => a.indexOf(w) >= 0).length;
  return inB / a.length >= 0.75 && inA / b.length >= 0.6;
}

function markApplied() {
  const apps = appsSheet_();
  const nApps = apps.getLastRow() - 1;
  const appRows = nApps > 0 ? apps.getRange(2, 1, nApps, APP_HEADERS.length).getValues() : [];
  const known = {};
  appRows.forEach(r => { known[r[7]] = true; });

  // 1. collect confirmation emails we haven't seen yet (after the first run, only recent ones)
  const props = PropertiesService.getScriptProperties();
  const lastScan = Number(props.getProperty('appsLastScan') || 0);
  const query = CONFIRM_QUERY + (lastScan ? ' after:' + Math.floor(lastScan / 1000 - 2 * 86400) : '');
  for (let start = 0; start < 500; start += 100) {
    const threads = GmailApp.search(query, start, 100);
    if (!threads.length) break;
    threads.forEach(thread => thread.getMessages().forEach(m => {
      const id = m.getId();
      if (known[id]) return;
      known[id] = true;
      const subject = m.getSubject(), from = m.getFrom();
      const body = m.getPlainBody().slice(0, 3000);
      const text = subject + ' ' + body;
      if (!/appl(y|ied|ying|ication)/i.test(text)) return;
      if (/credit card|\bloan\b|mortgage|refinanc|apartment|\blease\b|rental|admission|universit|scholarship|passport|visa application|insurance quote|grant application|permit/i.test(text)
          && !/position|role\b|career|hiring|recruit/i.test(text)) return;   // not a job application
      if (/^(re|fwd?):/i.test(subject) && /@gmail\.com/i.test(from)) return;   // your own emails
      const info = parseApplication_(subject, from, body);
      appRows.push([m.getDate(), info.company, info.role, '', subject, from,
                    'https://mail.google.com/mail/u/0/#all/' + thread.getId(), id]);
    }));
  }

  // 2. mark matching jobs in the tracker as Applied
  const jobs = getSheet_();
  const nJobs = jobs.getLastRow() - 1;
  const jobRows = nJobs > 0 ? jobs.getRange(2, 1, nJobs, HEADERS.length).getValues() : [];
  const tz = Session.getScriptTimeZone();
  let changed = false;
  appRows.forEach(app => {
    const a = {company: app[1], role: app[2], subject: app[4], from: app[5]};
    jobRows.forEach(row => {
      if (!sameCompany_(row[COL('Company')], a) || !sameRole_(row[COL('Title')], a.role)) return;
      app[3] = row[COL('Company')] + ' - ' + row[COL('Title')];
      const status = row[COL('Status')];
      if (status === '' || status === 'New' || status === 'Interested') {
        row[COL('Status')] = 'Applied';
        const when = Utilities.formatDate(new Date(app[0]), tz, 'yyyy-MM-dd');
        row[COL('Your notes')] = ('Applied ' + when + ' (from Gmail). ' + row[COL('Your notes')]).trim();
        changed = true;
      }
    });
  });
  if (changed) jobs.getRange(2, 1, jobRows.length, HEADERS.length).setValues(jobRows);
  appRows.sort((x, y) => new Date(y[0]) - new Date(x[0]));
  if (appRows.length) apps.getRange(2, 1, appRows.length, APP_HEADERS.length).setValues(appRows);
  props.setProperty('appsLastScan', String(Date.now()));
}
