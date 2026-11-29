const test = require('node:test');
const assert = require('node:assert');
const { changeAlerts, timedAlerts } = require('./logic');

const r = (title, when, extra = {}) => ({ title, when, score: 4, total: 5, percent: 80, passed: true, ...extra });
const base = { child: 'Riley', results: [], speaking: [], target: [3, 0] };

test('a finished test alerts parents who want test results', () => {
  const after = { ...base, results: [r('Maths test: Sets', '2027-02-01T10:00:00Z')] };
  const a = changeAlerts(base, after, { tests: true });
  assert.equal(a.length, 1);
  assert.match(a[0].body, /Maths test: Sets: 80%/);
});

test('ordinary quizzes only alert when "every exercise" is on', () => {
  const after = { ...base, results: [r('Maths 1: What is a set?', '2027-02-01T10:00:00Z')] };
  assert.equal(changeAlerts(base, after, { tests: true, target: true }).length, 0);
  assert.equal(changeAlerts(base, after, { every: true }).length, 1);
});

test('reaching the daily target alerts once', () => {
  const before = { ...base, target: [3, 2] };
  const after = { ...base, target: [3, 3] };
  assert.equal(changeAlerts(before, after, { target: true }).length, 1);
  assert.equal(changeAlerts(after, after, { target: true }).length, 0);
});

test('"no learning yet" comes once, after the chosen time, only on a quiet day', () => {
  const watcher = { timezone: 'Africa/Lusaka', prefs: { quiet: true, quietAt: '16:00' } };
  const early = timedAlerts(base, watcher, new Date('2027-02-01T12:00:00Z')); // 14:00 Lusaka
  assert.equal(early.alerts.length, 0);
  const late = timedAlerts(base, watcher, new Date('2027-02-01T14:30:00Z')); // 16:30
  assert.equal(late.alerts.length, 1);
  const again = timedAlerts(base, { ...watcher, sent: late.sent }, new Date('2027-02-01T15:00:00Z'));
  assert.equal(again.alerts.length, 0);
  const busy = { ...base, results: [r('Maths 1: What is a set?', '2027-02-01T08:00:00Z')] };
  assert.equal(timedAlerts(busy, watcher, new Date('2027-02-01T14:30:00Z')).alerts.length, 0);
});

test('the evening summary lists today\'s scores', () => {
  const report = { ...base, target: [2, 2], results: [r('Maths 1: What is a set?', '2027-02-01T08:00:00Z'), r('English 1: Talking', '2027-01-31T08:00:00Z')] };
  const watcher = { timezone: 'Africa/Lusaka', prefs: { summary: true, summaryAt: '19:00' } };
  const { alerts } = timedAlerts(report, watcher, new Date('2027-02-01T17:30:00Z')); // 19:30
  assert.equal(alerts.length, 1);
  assert.match(alerts[0].body, /Maths 1: What is a set\?: 80%/);
  assert.doesNotMatch(alerts[0].body, /English/);
  assert.match(alerts[0].body, /Target: reached/);
});

test('reaching the target on a new day alerts again', () => {
  const before = { ...base, target: [3, 3], updated: '2027-02-01T15:00:00Z' };
  const after = { ...base, target: [3, 3], updated: '2027-02-02T09:00:00Z' };
  assert.equal(changeAlerts(before, after, { target: true }).length, 1);
  assert.equal(changeAlerts(before, { ...after, updated: '2027-02-01T16:00:00Z' }, { target: true }).length, 0);
});
