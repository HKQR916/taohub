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

// Simplified / Traditional & HK/TW cross-script channel, programme, filter and highlight matching
global.TaoZhVariants = require('../web/zh-variants.js');
const zhChannels = [
 { id: 'z1', number: 22, name: '鳳凰衛視中文台', tags: ['hk'] },
 { id: 'z2', number: 81, name: '翡翠臺', tags: ['hk'] },
 { id: 'z3', number: 91, name: '中央电视台', tags: ['cn'] },
];
const zhNow = {
 z1: { channelUuid: 'z1', title: '午間新聞', summary: '國際財經', start: now - 300, stop: now + 1500 },
 z3: { channelUuid: 'z3', title: '晚间新闻', summary: '国内资讯', start: now - 300, stop: now + 1500 },
};
const zhEvents = [
 { channelUuid: 'z1', eventId: 101, title: '聖誕特別音樂會', summary: '現場直播', start: now + 3600, stop: now + 7200 },
 { channelUuid: 'z3', eventId: 102, title: '央视电视剧场', summary: '精彩剧集', start: now + 5400, stop: now + 9000 },
];
assert.deepEqual(S.matchChannels(zhChannels, zhNow, { query: '凤凰', now }).map(r => r.channel.id), ['z1']);
assert.deepEqual(S.matchChannels(zhChannels, zhNow, { query: '翡翠台', now }).map(r => r.channel.id), ['z2']);
assert.deepEqual(S.matchChannels(zhChannels, zhNow, { query: '電視', now }).map(r => r.channel.id), ['z3']);
assert.equal(S.matchesChannelFilter(zhChannels[0], '凤凰卫视'), true);
assert.equal(S.matchesChannelFilter(zhChannels[0], '鳳凰衞視'), true);
assert.deepEqual(S.matchLiveProgrammes(zhChannels, zhNow, { query: '新闻', now }).map(r => r.channel.id), ['z1', 'z3']);
assert.deepEqual(S.matchLiveProgrammes(zhChannels, zhNow, { query: '新聞', now }).map(r => r.channel.id), ['z1', 'z3']);
assert.deepEqual(S.filterProgrammeResults(zhChannels, zhEvents, { query: '圣诞 音乐', now, scope: 'upcoming' }).map(r => r.event.eventId), [101]);
assert.deepEqual(S.filterProgrammeResults(zhChannels, zhEvents, { query: '電視', now, scope: 'upcoming' }).map(r => r.event.eventId), [102]);
assert.deepEqual(S.highlightParts('鳳凰衛視中文台', '凤凰'), [
 { text: '鳳凰', match: true },
 { text: '衛視中文台', match: false },
]);
assert.deepEqual(S.highlightParts('圣诞特别音乐会', '聖誕 音樂'), [
 { text: '圣诞', match: true },
 { text: '特别', match: false },
 { text: '音乐', match: true },
 { text: '会', match: false },
]);
assert.deepEqual(S.highlightParts('鳳凰衞視', '卫'), [
 { text: '鳳凰', match: false },
 { text: '衞', match: true },
 { text: '視', match: false },
]);
assert.deepEqual(S.matchChannels(channels, nowEvents, { hidden, channelId: 'c2' }).map(r => r.channel.id), ['c2']);
assert.deepEqual(S.matchLiveProgrammes(channels, nowEvents, { hidden, channelId: 'c1', now }).map(r => r.channel.id), ['c1']);
assert.deepEqual(S.filterProgrammeResults(channels, events, { hidden, now, scope: 'all', channelId: 'c2' }).map(r => r.event.eventId), [3]);
assert.deepEqual(S.filterProgrammeResults(channels, events, { hidden, now, scope: 'all', channelId: 'c4' }), []);

console.log('Search model: ranking, NFKC/leading-zero, scope, time presets, DST 25h day, overnight custom range, S-T cross-script and safe highlight passed');
