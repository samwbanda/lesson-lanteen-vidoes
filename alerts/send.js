// Sends parents' notifications for Lesson Lantern. GitHub runs this every
// 15 minutes (see .github/workflows/alerts.yml), which keeps it free.
//
// For every parent phone that asked for alerts:
// - new results since the last run: test results, daily target reached,
//   and (if the parent asked) every quiz and speaking practice;
// - "no learning yet today" and the evening summary, at the times the
//   parent chose.
//
// What each report looked like last time is kept in the private
// Firestore collection `alertState`, so nothing is sent twice.
const admin = require('firebase-admin');
const { changeAlerts, timedAlerts } = require('./logic');

const account = JSON.parse(process.env.FIREBASE_SERVICE_ACCOUNT);
admin.initializeApp({ credential: admin.credential.cert(account), projectId: account.project_id });
const db = admin.firestore();

/** Sends alerts to one phone; forgets phones that no longer accept them. */
async function send(watcherRef, token, alerts) {
  let sent = 0;
  for (const a of alerts) {
    try {
      await admin.messaging().send({
        token,
        notification: { title: a.title, body: a.body },
        webpush: {
          notification: { icon: '/icons/icon-192.png', badge: '/icons/icon-192.png' },
          fcmOptions: { link: '/r/' },
        },
      });
      sent++;
    } catch (e) {
      const code = e.errorInfo && e.errorInfo.code;
      if (code === 'messaging/registration-token-not-registered' || code === 'messaging/invalid-argument') {
        await watcherRef.delete();
        return sent;
      }
      console.warn('send failed:', code || e.message);
    }
  }
  return sent;
}

/** Only the parts of a report that change alerts depend on. */
const snapshot = (d) => ({ updated: d.updated || '', results: d.results || [], speaking: d.speaking || [], target: d.target || [0, 0] });

async function main() {
  const now = new Date();
  const watchers = await db.collectionGroup('watchers').get();
  // Group parent phones by child report.
  const byReport = new Map();
  for (const w of watchers.docs) {
    const ref = w.ref.parent.parent;
    if (!byReport.has(ref.id)) byReport.set(ref.id, { ref, watchers: [] });
    byReport.get(ref.id).watchers.push(w);
  }
  let phones = 0, alerts = 0;
  for (const [id, { ref, watchers: ws }] of byReport) {
    const [report, state] = await Promise.all([ref.get(), db.collection('alertState').doc(id).get()]);
    if (!report.exists) continue;
    const after = report.data();
    // The first time a report is seen, remember it without alerting.
    const before = state.exists ? state.data() : snapshot(after);
    for (const w of ws) {
      const data = w.data();
      if (!data.token) continue;
      phones++;
      const due = changeAlerts(before, after, data.prefs || {});
      const timed = timedAlerts(after, data, now);
      if (JSON.stringify(timed.sent) !== JSON.stringify(data.sent || {})) await w.ref.update({ sent: timed.sent });
      const all = due.concat(timed.alerts);
      if (all.length) alerts += await send(w.ref, data.token, all);
    }
    const next = snapshot(after);
    if (!state.exists || JSON.stringify(next) !== JSON.stringify(snapshot(before))) {
      await db.collection('alertState').doc(id).set(next);
    }
  }
  console.log(`Checked ${byReport.size} children, ${phones} parent phones; sent ${alerts} alerts.`);
}

main().catch((e) => { console.error(e); process.exit(1); });
