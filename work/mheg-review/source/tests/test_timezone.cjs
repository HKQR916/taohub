'use strict';
const assert = require('node:assert/strict');
const TZ = require('../web/timezone.js');
const G = require('../web/guide.js');

// Auto-DST offsets for America/New_York & Europe/London
const winter = Date.parse('2026-12-22T12:00:00Z') / 1000;
const summer = Date.parse('2026-07-15T12:00:00Z') / 1000;
assert.equal(TZ.offsetMinutes(winter, 'America/New_York'), -300);
assert.equal(TZ.offsetMinutes(summer, 'America/New_York'), -240);
assert.equal(TZ.offsetMinutes(winter, 'Europe/London'), 0);
assert.equal(TZ.offsetMinutes(summer, 'Europe/London'), 60);
assert.equal(TZ.offsetMinutes(winter, 'Asia/Hong_Kong'), 480);
assert.equal(TZ.offsetMinutes(winter, 'Asia/Tokyo'), 540);
assert.equal(TZ.formatOffset(-300), 'UTC-05:00');
assert.equal(TZ.formatOffset(480), 'UTC+08:00');
assert.equal(TZ.formatOffset(330), 'UTC+05:30');

// zonedEpoch + formatDateTimeLocal round-trip across DST
const nyWinter = TZ.zonedEpoch('2026-12-22', '20:00:00', 'America/New_York');
const nySummer = TZ.zonedEpoch('2026-07-15', '20:00:00', 'America/New_York');
assert.equal(new Date(nyWinter * 1000).getUTCHours(), 1);
assert.equal(new Date(nySummer * 1000).getUTCHours(), 0);
assert.equal(TZ.formatDateTimeLocal(nyWinter, 'America/New_York'), '2026-12-22T20:00:00');
assert.equal(TZ.formatDateTimeLocal(nySummer, 'America/New_York'), '2026-07-15T20:00:00');
assert.equal(Number.isNaN(TZ.zonedEpoch('2026-02-30', '10:00:00', 'UTC')), true);
assert.equal(Number.isNaN(TZ.zonedEpoch('2026-12-22', '25:00:00', 'UTC')), true);

// Spring-forward (23h) & Fall-back (25h) calendar day boundaries in America/New_York
const springStart = TZ.dayStart(TZ.zonedEpoch('2026-03-08', '12:00:00', 'America/New_York'), 'America/New_York');
const springNext = TZ.nextDayStart(springStart, 'America/New_York');
assert.equal(springNext - springStart, 23 * 3600);

const fallStart = TZ.dayStart(TZ.zonedEpoch('2026-11-01', '12:00:00', 'America/New_York'), 'America/New_York');
const fallNext = TZ.nextDayStart(fallStart, 'America/New_York');
assert.equal(fallNext - fallStart, 25 * 3600);

// Rule clock conversion + weekday shifts + -1 preservation
const nyToHkWinter = TZ.convertRuleClock(20 * 60, 21 * 60, -1, [5], 'America/New_York', 'Asia/Hong_Kong', winter);
assert.deepEqual(nyToHkWinter, {start: 9 * 60, stop: 10 * 60, start_window: -1, weekdays: [6], dayShift: 1});
const nyToHkSummer = TZ.convertRuleClock(20 * 60, 21 * 60, -1, [5], 'America/New_York', 'Asia/Hong_Kong', summer);
assert.deepEqual(nyToHkSummer, {start: 8 * 60, stop: 9 * 60, start_window: -1, weekdays: [6], dayShift: 1});
const jpToHk = TZ.convertRuleClock(30, 90, -1, [1], 'Asia/Tokyo', 'Asia/Hong_Kong', winter);
assert.deepEqual(jpToHk, {start: 23 * 60 + 30, stop: 30, start_window: -1, weekdays: [7], dayShift: -1});

// Guide model days() across DST with global TaoTimezone attached
global.TaoTimezone = TZ;
const days = G.days(TZ.zonedEpoch('2026-11-01', '12:00:00', 'America/New_York'), 'America/New_York');
assert.equal(days.length, 7);
assert.equal(days[0].value, '2026-11-01');
assert.equal(days[1].value, '2026-11-02');
assert.equal(days[1].start - days[0].start, 25 * 3600);

console.log('Timezone DST offsets, zonedEpoch, rule/weekday conversion and 23h/25h guide day boundaries passed');
