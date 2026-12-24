'use strict';
const assert = require('node:assert/strict');
global.TaoTimezone = require('../web/timezone.js');
global.TaoGuideModel = require('../web/guide.js');
const S = require('../web/search.js');

const now = Date.UTC(2026, 11, 24, 2, 0, 0) / 1000; // 2026-12-24 10:00 HKT
const channels = [
 { id: 'c1', number: 11, name: 'NHK総合1・東京', tags: ['jp'] },
 { id: 'c2', number: 81, name: 'Jade 翡翠台', tags: ['hk'] },
 { id: 'c3', number: 112, name: 'Drama Plus', tags: ['hk', 'drama'] },
 { id: 'c4', number: 99, name: 'Hidden', tags: ['hk'] },
];
const nowEvents = {
 c1: { channelUuid: 'c1', title: 'NHKニュース', summary: '朝のニュース', start: now - 600, stop: now + 1200 },
 c2: { channelUuid: 'c2', title: 'Morning Finance', summary: 'HK market', start: now - 300, stop: now + 1500 },
 c3: { channelUuid: 'c3', title: 'Night Replay', summary: 'Classic', start: now - 100, stop: now + 900 },
};
const hidden = new Set(['c4']);
const favourites = new Set(['c2']);

// Channel matching: leading zero stripping, NFKC full-width digits, ranking
const numHits = S.matchChannels(channels, nowEvents, { hidden, query: '０１１' });
assert.deepEqual(numHits.map(r => r.channel.id), ['c1', 'c3']);
assert.equal(numHits[0].rank, 0);
assert.equal(numHits[1].rank, 1);

const prefixHits = S.matchChannels(channels, nowEvents, { hidden, query: '11' });
assert.deepEqual(prefixHits.map(r => r.channel.id), ['c1', 'c3']);

const hiddenExcluded = S.matchChannels(channels, nowEvents, { hidden, query: 'Hidden' });
assert.equal(hiddenExcluded.length, 0);

const tagFav = S.matchChannels(channels, nowEvents, { hidden, favourites, favouritesOnly: true, tag: 'hk' });
assert.deepEqual(tagFav.map(r => r.channel.id), ['c2']);

// Live programmes matching
const liveHits = S.matchLiveProgrammes(channels, nowEvents, { hidden, query: 'news', now });
assert.equal(liveHits.length, 0);
const liveJa = S.matchLiveProgrammes(channels, nowEvents, { hidden, query: 'ニュース', now });
assert.deepEqual(liveJa.map(r => r.channel.id), ['c1']);

// Programme filtering + dedup + scope + time overlap
const events = [
 { channelUuid: 'c1', eventId: 1, title: 'NHKニュース', start: now - 600, stop: now + 1200 },
 { channelUuid: 'c1', eventId: 1, title: 'NHKニュース', start: now - 600, stop: now + 1200 }, // duplicate
 { channelUuid: 'c1', eventId: 2, title: 'NHKニュース7', start: now + 7200, stop: now + 9000 },
 { channelUuid: 'c2', eventId: 3, title: 'Evening News', start: now + 36000, stop: now + 37800 },
 { channelUuid: 'c4', eventId: 4, title: 'Hidden News', start: now + 1800, stop: now + 3600 },
];
const allRes = S.filterProgrammeResults(channels, events, { hidden, now, scope: 'all' });
assert.deepEqual(allRes.map(r => r.event.eventId), [1, 2, 3]);

const upOnly = S.filterProgrammeResults(channels, events, { hidden, now, scope: 'upcoming' });
assert.deepEqual(upOnly.map(r => r.event.eventId), [2, 3]);

const nowOnly = S.filterProgrammeResults(channels, events, { hidden, now, scope: 'now' });
assert.deepEqual(nowOnly.map(r => r.event.eventId), [1]);

const window3h = S.timePresetBounds('3h', now, 'Asia/Hong_Kong');
const in3h = S.filterProgrammeResults(channels, events, { hidden, now, scope: 'all', bounds: window3h });
assert.deepEqual(in3h.map(r => r.event.eventId), [1, 2]);

// DST-aware tomorrow bounds in America/New_York across fall-back day (2026-11-01 is 25h)
const nyBefore = Date.UTC(2026, 9, 31, 16, 0, 0) / 1000; // 2026-10-31 12:00 EDT
const nyTomorrow = S.timePresetBounds('tomorrow', nyBefore, 'America/New_York');
assert.equal(nyTomorrow.to - nyTomorrow.from, 25 * 3600);

// Custom overnight time range (23:00 -> 02:00 wraps to next day)
const customOvernight = S.timePresetBounds('custom', now, 'Asia/Hong_Kong', { date: '2026-12-24', startTime: '23:00', endTime: '02:00' });
assert.equal(customOvernight.to - customOvernight.from, 3 * 3600);

// Safe highlight parts (never HTML)
const parts = S.highlightParts('<script>NHK News</script>', 'nhk news');
assert.deepEqual(parts, [
 { text: '<script>', match: false },
 { text: 'NHK', match: true },
 { text: ' ', match: false },
 { text: 'News', match: true },
 { text: '</script>', match: false },
]);

// Regex metacharacters in query
const meta = S.highlightParts('Show (HD) [1]', '(hd)');
assert.equal(meta.some(p => p.match && p.text === '(HD)'), true);

console.log('Search model: ranking, NFKC/leading-zero, scope, time presets, DST 25h day, overnight custom range and safe highlight passed');
