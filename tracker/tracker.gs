/**
 * Job Bot Tracker
 * ----------------
 * Keeps one running list of every job the bot finds, inside this Google Sheet.
 * Every hour it checks your Gmail "Job Bot" label for the newest bot email,
 * reads the attached data file, and:
 *   - adds new jobs to the bottom (Status = "New")
 *   - updates fit score, pay, etc. for jobs already in the sheet
 *   - marks jobs that dropped out of the bot's results
 * Your "Status" and "Your notes" columns are never changed by the script.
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
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'importLatest')
    .forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('importLatest').timeBased().everyHours(1).create();
  PropertiesService.getScriptProperties().deleteProperty('lastMessageId');
  importLatest();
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
