// What to tell parents, worked out from a child's report. No Firebase here,
// so it can be tested on its own (see logic.test.js).

const isTest = (r) => / test: /.test(r.title);

/** Results in `after` that were not in `before` (matched by time and title). */
function newItems(before = [], after = []) {
  const seen = new Set(before.map((r) => `${r.when}|${r.title}`));
  return after.filter((r) => !seen.has(`${r.when}|${r.title}`));
}

/**
 * The alerts one parent's phone should get after the report changed.
 * prefs: { tests, target, every }.
 */
function changeAlerts(before, after, prefs) {
  const name = after.child || 'Your child';
  const out = [];
  const results = newItems(before && before.results, after.results);
  for (const r of results) {
    const mark = r.passed ? '✓ passed' : 'needs another try';
    if (isTest(r) && (prefs.tests || prefs.every)) {
      out.push({ title: `${name} finished a test`, body: `${r.title}: ${r.percent}%, ${mark}.` });
    } else if (!isTest(r) && prefs.every) {
      out.push({ title: `${name} finished a quiz`, body: `${r.title}: ${r.score} of ${r.total}, ${mark}.` });
    }
  }
  if (prefs.every) {
    for (const s of newItems(before && before.speaking, after.speaking)) {
      out.push({ title: `${name} did speaking practice`, body: `${s.title}: ${s.score} of ${s.total} said well.` });
    }
  }
  const [goal, done] = after.target || [0, 0];
  let [, doneBefore] = (before && before.target) || [0, 0];
  // The target counts today's lessons, so a new day starts again from 0.
  if (before && before.updated && after.updated &&
      localDayTime(new Date(before.updated), 'Africa/Lusaka').day !== localDayTime(new Date(after.updated), 'Africa/Lusaka').day) {
    doneBefore = 0;
  }
  if (prefs.target && goal > 0 && done >= goal && doneBefore < goal) {
    out.push({ title: `${name} reached today's target 🎉`, body: `${done} of ${goal} lessons done today.` });
  }
  return out;
}

/** "YYYY-MM-DD" and "HH:MM" for a moment in a time zone. */
function localDayTime(now, timeZone) {
  let parts;
  try {
    parts = new Intl.DateTimeFormat('en-GB', {
      timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
    }).formatToParts(now);
  } catch (e) {
    return localDayTime(now, 'Africa/Lusaka');
  }
  const p = Object.fromEntries(parts.map((x) => [x.type, x.value]));
  return { day: `${p.year}-${p.month}-${p.day}`, time: `${p.hour}:${p.minute}` };
}

/**
 * The timed alerts due now for one phone: "no learning yet" and the
 * evening summary, each at most once a day. Returns { alerts, sent }.
 */
function timedAlerts(report, watcher, now) {
  const prefs = watcher.prefs || {};
  const sent = Object.assign({}, watcher.sent || {});
  const { day, time } = localDayTime(now, watcher.timezone || 'Africa/Lusaka');
  const tz = watcher.timezone || 'Africa/Lusaka';
  const today = (report.results || []).filter((r) => localDayTime(new Date(r.when), tz).day === day);
  const name = report.child || 'Your child';
  const alerts = [];
  if (prefs.quiet && time >= (prefs.quietAt || '16:00') && sent.quiet !== day) {
    sent.quiet = day;
    if (today.length === 0) {
      alerts.push({ title: `No learning yet today`, body: `${name} hasn't finished a lesson today. A short lesson now keeps the streak going.` });
    }
  }
  if (prefs.summary && time >= (prefs.summaryAt || '19:00') && sent.summary !== day) {
    sent.summary = day;
    const [goal, done] = report.target || [0, 0];
    const body = today.length === 0
      ? `No lessons finished today.`
      : today.map((r) => `${r.title}: ${r.percent}%`).join('\n') +
        (goal > 0 ? `\nTarget: ${Math.min(done, today.length) >= goal || done >= goal ? 'reached' : `${done} of ${goal}`}.` : '');
    alerts.push({ title: `${name}'s day`, body });
  }
  return { alerts, sent };
}

module.exports = { changeAlerts, timedAlerts, localDayTime, newItems };
