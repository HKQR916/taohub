/* Pure search, ranking, time-range and highlight helpers for TaoHub search. */
(function (root) {
 'use strict';

 function resolveZhVariants() {
  if (root.TaoZhVariants?.foldZh) return root.TaoZhVariants;
  if (typeof require === 'function') {
   try { return require('./zh-variants.js'); } catch { return null; }
  }
  return null;
 }

 function foldZh(value) {
  const zh = resolveZhVariants();
  return zh ? zh.foldZh(value) : String(value ?? '');
 }

 function normalize(value) {
  return foldZh(String(value ?? '').normalize('NFKC').trim().toLocaleLowerCase());
 }

 function stripLeadingZeros(token) {
  if (!/^\d+$/.test(token)) return token;
  return token.replace(/^0+(?=\d)/, '');
 }

 function tokenize(query) {
  const norm = normalize(query);
  if (!norm) return [];
  return norm.split(/\s+/).filter(Boolean);
 }

 function channelNumberNorm(channel) {
  const raw = normalize(channel?.number ?? '');
  return raw ? stripLeadingZeros(raw) : '';
 }

 function tagAllowed(channel, tag) {
  if (!tag || tag === 'all') return true;
  const tags = Array.isArray(channel?.tags) ? channel.tags : [];
  if (tag === 'untagged') return tags.length === 0;
  return tags.includes(tag);
 }

 function matchesChannelFilter(channel, channelFilter) {
  const tokens = tokenize(channelFilter);
  if (!tokens.length) return true;
  const numNorm = channelNumberNorm(channel);
  const numRaw = normalize(channel?.number ?? '');
  const nameNorm = normalize(channel?.name ?? '');
  return tokens.every(tok => {
   const stripped = stripLeadingZeros(tok);
   if (/^\d+$/.test(tok)) {
    return (numNorm && (numNorm === stripped || numNorm.startsWith(stripped) || numNorm.includes(stripped))) ||
     (numRaw && numRaw.includes(tok)) ||
     nameNorm.includes(tok);
   }
   return nameNorm.includes(tok) || (numRaw && numRaw.includes(tok));
  });
 }

 function currentEventFor(channel, nowEvents, now) {
  const entry = nowEvents?.[channel.id];
  if (!entry) return null;
  const list = Array.isArray(entry) ? entry : [entry];
  for (const ev of list) {
   if (ev && Number.isFinite(ev.start) && Number.isFinite(ev.stop) && ev.start <= now && ev.stop > now) {
    return ev;
   }
  }
  return list.find(ev => ev && Number.isFinite(ev.start) && Number.isFinite(ev.stop)) || null;
 }

 function channelRank(channel, ev, queryNorm, tokens) {
  if (!tokens.length) return 5;
  const numNorm = channelNumberNorm(channel);
  const qStrip = stripLeadingZeros(queryNorm);
  const nameNorm = normalize(channel?.name ?? '');
  const evTitle = normalize(ev?.title ?? '');
  if (numNorm && /^\d+$/.test(qStrip) && numNorm === qStrip) return 0;
  if (numNorm && /^\d+$/.test(qStrip) && numNorm.startsWith(qStrip)) return 1;
  if (nameNorm && nameNorm.startsWith(queryNorm)) return 2;
  if (nameNorm && tokens.every(t => nameNorm.includes(t))) return 3;
  if (evTitle && tokens.every(t => evTitle.includes(t))) return 4;
  return 5;
 }

 function compareNumbers(a, b) {
  const na = Number(a?.number);
  const nb = Number(b?.number);
  const fa = Number.isFinite(na);
  const fb = Number.isFinite(nb);
  if (fa && fb && na !== nb) return na - nb;
  if (fa !== fb) return fa ? -1 : 1;
  return normalize(a?.name).localeCompare(normalize(b?.name));
 }

 function matchChannels(channels, nowEvents, options = {}) {
  const now = Number.isFinite(options.now) ? options.now : Date.now() / 1000;
  const hidden = options.hidden;
  const favourites = options.favourites;
  const favOnly = Boolean(options.favouritesOnly);
  const tag = options.tag || 'all';
  const channelId = options.channelId || '';
  const channelFilter = options.channelFilter || '';
  const queryNorm = normalize(options.query || '');
  const tokens = tokenize(options.query || '');
  const out = [];
  for (const channel of channels || []) {
   if (!channel || hidden?.has?.(channel.id)) continue;
   if (favOnly && !favourites?.has?.(channel.id)) continue;
   if (channelId && channel.id !== channelId) continue;
   if (!tagAllowed(channel, tag)) continue;
   if (!matchesChannelFilter(channel, channelFilter)) continue;
   const ev = currentEventFor(channel, nowEvents, now);
   if (tokens.length) {
    const numNorm = channelNumberNorm(channel);
    const numRaw = normalize(channel?.number ?? '');
    const nameNorm = normalize(channel?.name ?? '');
    const evHay = normalize([ev?.title, ev?.summary, ev?.description].filter(Boolean).join(' '));
    const fullHay = [numRaw, numNorm, nameNorm, evHay].filter(Boolean).join(' ');
    const matched = tokens.every(tok => {
     const stripped = stripLeadingZeros(tok);
     if (/^\d+$/.test(tok) && numNorm && (numNorm === stripped || numNorm.startsWith(stripped) || numNorm.includes(stripped))) {
      return true;
     }
     return fullHay.includes(tok);
    });
    if (!matched) continue;
   }
   out.push({
    channel,
    event: ev,
    rank: channelRank(channel, ev, queryNorm, tokens),
   });
  }
  out.sort((a, b) => (a.rank - b.rank) || compareNumbers(a.channel, b.channel));
  return out;
 }

 function overlap(ev, bounds) {
  if (!bounds) return true;
  if (Number.isFinite(bounds.from) && ev.stop <= bounds.from) return false;
  if (Number.isFinite(bounds.to) && ev.start >= bounds.to) return false;
  return true;
 }

 function matchLiveProgrammes(channels, nowEvents, options = {}) {
  const now = Number.isFinite(options.now) ? options.now : Date.now() / 1000;
  const hidden = options.hidden;
  const favourites = options.favourites;
  const favOnly = Boolean(options.favouritesOnly);
  const tag = options.tag || 'all';
  const channelId = options.channelId || '';
  const channelFilter = options.channelFilter || '';
  const tokens = tokenize(options.query || '');
  const bounds = options.bounds || null;
  const out = [];
  for (const channel of channels || []) {
   if (!channel || hidden?.has?.(channel.id)) continue;
   if (favOnly && !favourites?.has?.(channel.id)) continue;
   if (channelId && channel.id !== channelId) continue;
   if (!tagAllowed(channel, tag)) continue;
   if (!matchesChannelFilter(channel, channelFilter)) continue;
   const ev = currentEventFor(channel, nowEvents, now);
   if (!ev || !(ev.start <= now && ev.stop > now)) continue;
   if (!overlap(ev, bounds)) continue;
   if (tokens.length) {
    const hay = normalize([channel.number, channelNumberNorm(channel), channel.name, ev.title, ev.summary, ev.description].join(' '));
    if (!tokens.every(tok => hay.includes(stripLeadingZeros(tok)) || hay.includes(tok))) continue;
   }
   out.push({ channel, event: ev });
  }
  out.sort((a, b) => compareNumbers(a.channel, b.channel) || (a.event.start - b.event.start));
  return out;
 }

 function filterProgrammeResults(channels, events, options = {}) {
  const now = Number.isFinite(options.now) ? options.now : Date.now() / 1000;
  const hidden = options.hidden;
  const favourites = options.favourites;
  const favOnly = Boolean(options.favouritesOnly);
  const tag = options.tag || 'all';
  const channelId = options.channelId || '';
  const channelFilter = options.channelFilter || '';
  const scope = options.scope || 'all';
  const bounds = options.bounds || null;
  const tokens = tokenize(options.query || '');
  const allowed = new Map();
  for (const channel of channels || []) {
   if (!channel || hidden?.has?.(channel.id)) continue;
   if (favOnly && !favourites?.has?.(channel.id)) continue;
   if (channelId && channel.id !== channelId) continue;
   if (!tagAllowed(channel, tag)) continue;
   if (!matchesChannelFilter(channel, channelFilter)) continue;
   allowed.set(channel.id, channel);
  }
  const seen = new Set();
  const out = [];
  for (const ev of events || []) {
   if (!ev || !Number.isFinite(ev.start) || !Number.isFinite(ev.stop) || ev.stop <= ev.start) continue;
   const channel = allowed.get(ev.channelUuid);
   if (!channel) continue;
   const isOnNow = ev.start <= now && ev.stop > now;
   const isUpcoming = ev.start > now;
   if (scope === 'now' && !isOnNow) continue;
   if (scope === 'upcoming' && !isUpcoming) continue;
   if (bounds?.onAirOnly && !isOnNow) continue;
   if (!overlap(ev, bounds)) continue;
   if (tokens.length) {
    const hay = normalize([channel.number, channelNumberNorm(channel), channel.name, ev.title, ev.summary, ev.description].join(' '));
    if (!tokens.every(tok => hay.includes(stripLeadingZeros(tok)) || hay.includes(tok))) continue;
   }
   const key = `${ev.channelUuid}|${ev.start}|${ev.stop}|${ev.eventId ?? ev.title ?? ''}`;
   if (seen.has(key)) continue;
   seen.add(key);
   out.push({ channel, event: ev });
  }
  out.sort((a, b) => (a.event.start - b.event.start) || compareNumbers(a.channel, b.channel));
  return out;
 }

 function resolveGuideModel() {
  if (root.TaoGuideModel) return root.TaoGuideModel;
  if (typeof require === 'function') {
   try { return require('./guide.js'); } catch { return null; }
  }
  return null;
 }

 function timePresetBounds(preset, now = Date.now() / 1000, tz = 'Asia/Hong_Kong', custom = {}) {
  const G = resolveGuideModel();
  const DAY = 86400;
  const zone = tz || 'Asia/Hong_Kong';
  const dayStart = s => G?.dayStart ? G.dayStart(s, zone) : Math.floor((s + 8 * 3600) / DAY) * DAY - 8 * 3600;
  const nextDayStart = s => G?.nextDayStart ? G.nextDayStart(s, zone) : s + DAY;
  const dateKey = s => G?.dateKey ? G.dateKey(s, zone) : new Date((s + 8 * 3600) * 1000).toISOString().slice(0, 10);
  const epoch = (d, t) => G?.epoch ? G.epoch(d, t, zone) : Date.parse(`${d}T${t.length === 5 ? t + ':00' : t}+08:00`) / 1000;

  if (!preset || preset === 'any') return { from: null, to: null };
  if (preset === 'now') return { from: Math.floor(now), to: Math.floor(now) + 60, onAirOnly: true };
  if (preset === '3h') return { from: Math.floor(now), to: Math.floor(now) + 3 * 3600 };
  if (preset === 'today') {
   const tomorrow = nextDayStart(dayStart(now));
   return { from: Math.floor(now), to: Math.floor(tomorrow) };
  }
  if (preset === 'tomorrow') {
   const tomorrow = nextDayStart(dayStart(now));
   const dayAfter = nextDayStart(tomorrow);
   return { from: Math.floor(tomorrow), to: Math.floor(dayAfter) };
  }
  if (preset === '7d') return { from: Math.floor(now), to: Math.floor(now) + 7 * DAY };
  if (preset === 'custom') {
   const date = /^\d{4}-\d{2}-\d{2}$/.test(custom?.date || '') ? custom.date : dateKey(now);
   const startTime = /^\d{2}:\d{2}$/.test(custom?.startTime || '') ? custom.startTime : '00:00';
   const endTime = /^\d{2}:\d{2}$/.test(custom?.endTime || '') ? custom.endTime : '23:59';
   const from = epoch(date, startTime);
   if (!Number.isFinite(from)) return { from: null, to: null };
   let to = epoch(date, endTime);
   if (!Number.isFinite(to)) to = from + DAY;
   if (to <= from) {
    const nextDate = dateKey(nextDayStart(dayStart(from)));
    const nextTo = epoch(nextDate, endTime);
    to = Number.isFinite(nextTo) && nextTo > from ? nextTo : from + DAY;
   }
   return { from: Math.floor(from), to: Math.floor(to) };
  }
  return { from: null, to: null };
 }

 function escapeRegex(text) {
  return String(text).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
 }

 function highlightParts(text, query) {
  const source = String(text ?? '');
  const tokens = [...new Set(tokenize(query || ''))].sort((a, b) => b.length - a.length);
  if (!source || !tokens.length) return [{ text: source, match: false }];
  let folded = '';
  const spans = [];
  for (let i = 0; i < source.length;) {
   const cp = String.fromCodePoint(source.codePointAt(i));
   const next = i + cp.length;
   const piece = foldZh(cp.normalize('NFKC').toLocaleLowerCase());
   for (let j = 0; j < piece.length; j++) spans.push([i, next]);
   folded += piece;
   i = next;
  }
  const pattern = new RegExp('(' + tokens.map(escapeRegex).join('|') + ')', 'gi');
  const rawRanges = [];
  let m;
  while ((m = pattern.exec(folded)) !== null) {
   if (m[0].length === 0) { pattern.lastIndex += 1; continue; }
   const startSpan = spans[m.index];
   const endSpan = spans[m.index + m[0].length - 1];
   if (startSpan && endSpan) rawRanges.push([startSpan[0], endSpan[1]]);
  }
  if (!rawRanges.length) return [{ text: source, match: false }];
  rawRanges.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const merged = [];
  for (const [start, end] of rawRanges) {
   const last = merged[merged.length - 1];
   if (last && start <= last[1]) last[1] = Math.max(last[1], end);
   else merged.push([start, end]);
  }
  const parts = [];
  let cursor = 0;
  for (const [start, end] of merged) {
   if (start > cursor) parts.push({ text: source.slice(cursor, start), match: false });
   parts.push({ text: source.slice(start, end), match: true });
   cursor = end;
  }
  if (cursor < source.length) parts.push({ text: source.slice(cursor), match: false });
  return parts.length ? parts : [{ text: source, match: false }];
 }

 const api = {
  normalize,
  stripLeadingZeros,
  tokenize,
  matchesChannelFilter,
  matchChannels,
  matchLiveProgrammes,
  filterProgrammeResults,
  timePresetBounds,
  highlightParts,
 };
 if (typeof module === 'object' && module.exports) module.exports = api;
 else root.TaoSearchModel = api;
})(typeof window === 'undefined' ? globalThis : window);
