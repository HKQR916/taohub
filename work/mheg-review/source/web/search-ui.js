/* Google-style top search suggestions and dedicated Search Result Page controller. */
'use strict';
window.TaoSearch = {
 create(context) {
  const M = window.TaoSearchModel;
  const G = window.TaoGuideModel;
  const $ = s => document.querySelector(s);
  const t = value => globalThis.TaoI18n?.t(value) ?? value;
  const fmt = (template, vars) => t(template).replace(/\{(\w+)\}/g, (m, k) => String(vars[k] ?? m));
  const tz = () => window.TaoTimezone?.current?.() || 'Asia/Hong_Kong';
  const tzAbbr = s => window.TaoTimezone?.abbr ? window.TaoTimezone.abbr(s, tz()) : 'HKT';
  const clockFmt = s => new Date(s * 1000).toLocaleTimeString(globalThis.TaoI18n?.language || 'en-GB', { timeZone: tz(), hour: '2-digit', minute: '2-digit', hour12: false });
  const stampFmt = s => new Date(s * 1000).toLocaleString(globalThis.TaoI18n?.language || 'en-GB', { timeZone: tz(), weekday: 'short', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false });
  const make = (tag, cls, text) => {
   const el = document.createElement(tag);
   if (cls) el.className = cls;
   if (text !== undefined) el.textContent = text;
   return el;
  };
  const appendHighlighted = (parent, value, query) => {
   const parts = M.highlightParts(value, query);
   for (const part of parts) {
    if (part.match) parent.append(make('mark', 'gsearch-mark', part.text));
    else parent.append(document.createTextNode(part.text));
   }
  };
  const recStatus = (channelId, ev) => {
   if (window.TaoDvr?.statusForEvent) return window.TaoDvr.statusForEvent(channelId, ev);
   return ev?.dvrState === 'recording' || ev?.dvrState === 'scheduled' ? ev.dvrState : null;
  };
  const channelRecStatus = (channelId, ev) => {
   if (window.TaoDvr?.statusForChannel) return window.TaoDvr.statusForChannel(channelId, ev);
   return ev?.dvrState === 'recording' ? 'recording' : null;
  };
  const makeRecBadge = (status, compact = false) => {
   const badge = make('span', 'rec-badge rec-' + status + (compact ? ' rec-compact' : ''));
   const dot = make('span', 'rec-dot');
   dot.setAttribute('aria-hidden', 'true');
   const label = compact
    ? (status === 'recording' ? t('REC') : t('Scheduled'))
    : (status === 'recording' ? t('Recording now') : t('Scheduled to record'));
   badge.append(dot, document.createTextNode(label));
   return badge;
  };

  const SCOPES = ['all', 'now', 'upcoming', 'channels'];
  const SCOPE_LABELS = { all: 'All', now: 'On now', upcoming: 'Upcoming', channels: 'Channels' };
  const TIME_PRESETS = ['any', 'now', '3h', 'today', 'tomorrow', '7d', 'custom'];
  const PAGE_SIZE = 30;

  let state = {
   q: '',
   scope: 'all',
   channelId: '',
   ch: '',
   tag: 'all',
   time: 'any',
   date: '',
   from: '00:00',
   to: '23:59',
   fav: false,
  };
  let page = 0;
  let showAllChannels = false;
  let searchEvents = [];
  let searchKey = '';
  let searchAt = 0;
  let searchSeq = 0;
  let searchTruncated = false;
  let suggestOpen = false;
  let suggestActive = -1;
  let suggestItems = [];
  let suggestCache = new Map();
  let suggestTimer = null;
  let suggestSeq = 0;
  let suggestLoadingKey = '';
  let suggestErrorKey = '';
  let suggestErrorText = '';
  let tagMap = new Map();
  let lastError = '';
  let loading = false;

  const isSearchVisible = () => Boolean($('#search-view') && !$('#search-view').hidden);
  const currentScope = () => String(context.scope?.() || '');

  function buildHash(next = state) {
   const params = new URLSearchParams();
   if (next.q.trim()) params.set('q', next.q.trim());
   if (next.scope && next.scope !== 'all') params.set('scope', next.scope);
   if (next.channelId) params.set('channel', next.channelId);
   else if (next.ch.trim()) params.set('ch', next.ch.trim());
   if (next.tag && next.tag !== 'all') params.set('tag', next.tag);
   if (next.time && next.time !== 'any') params.set('time', next.time);
   if (next.time === 'custom') {
    if (next.date) params.set('date', next.date);
    if (next.from && next.from !== '00:00') params.set('from', next.from);
    if (next.to && next.to !== '23:59') params.set('to', next.to);
   }
   if (next.fav) params.set('fav', '1');
   const qs = params.toString();
   return qs ? '#/search?' + qs : '#/search';
  }

  function parseHash(hash) {
   const raw = String(hash || '');
   const idx = raw.indexOf('?');
   const params = new URLSearchParams(idx >= 0 ? raw.slice(idx + 1) : '');
   const scopeVal = params.get('scope') || 'all';
   const timeVal = params.get('time') || 'any';
   const parsed = {
    q: (params.get('q') || '').slice(0, 200),
    scope: SCOPES.includes(scopeVal) ? scopeVal : 'all',
    channelId: /^[a-f0-9]{32}$/i.test(params.get('channel') || '') ? params.get('channel') : '',
    ch: (params.get('ch') || '').slice(0, 100),
    tag: params.get('tag') || 'all',
    time: TIME_PRESETS.includes(timeVal) ? timeVal : 'any',
    date: /^\d{4}-\d{2}-\d{2}$/.test(params.get('date') || '') ? params.get('date') : '',
    from: /^\d{2}:\d{2}$/.test(params.get('from') || '') ? params.get('from') : '00:00',
    to: /^\d{2}:\d{2}$/.test(params.get('to') || '') ? params.get('to') : '23:59',
    fav: params.get('fav') === '1',
   };
   return parsed;
  }

  function populateTagSelect() {
   tagMap = new Map();
   for (const tag of context.tags()) tagMap.set(tag.id, tag.name);
   const select = $('#search-filter-tag');
   if (!select) return;
   const previous = state.tag || select.value || 'all';
   select.replaceChildren(new Option(t('All tags'), 'all'));
   for (const tag of context.tags()) select.add(new Option(tag.name, tag.id));
   if (context.channels().some(c => !(c.tags || []).length)) select.add(new Option(t('Untagged'), 'untagged'));
   select.value = [...select.options].some(o => o.value === previous) ? previous : 'all';
   state.tag = select.value;
  }

  const channelPicker = window.TaoChannelPicker?.createPicker($('#search-channel-picker'), {
   id: 'search-channel',
   onChange(val) {
    state.channelId = val;
    state.ch = '';
    page = 0;
    showAllChannels = false;
    pushAndLoad(false);
   },
  });

  function populateChannelPicker() {
   if (!channelPicker || !window.TaoChannelPicker) return;
   const items = window.TaoChannelPicker.buildChannelItems(context.channels(), {
    hidden: context.hidden(),
    tag: state.tag,
    favouritesOnly: state.fav,
    favourites: context.favourites(),
    includeAll: true,
    allLabel: t('All channels'),
   });
   channelPicker.setItems(items);
   if (state.channelId && !items.some(item => item.value === state.channelId)) {
    state.channelId = '';
   }
   channelPicker.setValue(state.channelId, true);
  }

  function populateDateSelect() {
   const select = $('#search-filter-date');
   if (!select || !G) return;
   const days = G.days(Date.now() / 1000, tz());
   const previous = state.date || select.value || '';
   select.replaceChildren(...days.map(d => new Option(d.label, d.value)));
   select.value = days.some(d => d.value === previous) ? previous : days[0].value;
   state.date = select.value;
  }

  function syncControlsFromState() {
   const topInput = $('#search');
   const pageInput = $('#search-page-input');
   if (topInput && topInput.value !== state.q) topInput.value = state.q;
   if (pageInput && pageInput.value !== state.q) pageInput.value = state.q;
   document.querySelectorAll('[data-search-scope]').forEach(btn => {
    const active = btn.dataset.searchScope === state.scope;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-selected', String(active));
    btn.setAttribute('aria-pressed', String(active));
   });
   channelPicker?.setValue(state.channelId, true);
   const tagSel = $('#search-filter-tag');
   if (tagSel && [...tagSel.options].some(o => o.value === state.tag)) tagSel.value = state.tag;
   const timeSel = $('#search-filter-time');
   if (timeSel) timeSel.value = state.time;
   const customRow = $('#search-custom-time');
   if (customRow) customRow.hidden = state.time !== 'custom';
   const dateSel = $('#search-filter-date');
   if (dateSel && state.date && [...dateSel.options].some(o => o.value === state.date)) dateSel.value = state.date;
   const fromInput = $('#search-filter-from');
   if (fromInput) fromInput.value = state.from;
   const toInput = $('#search-filter-to');
   if (toInput) toInput.value = state.to;
   const favCheck = $('#search-filter-fav');
   if (favCheck) favCheck.checked = state.fav;
  }

  function readControlsIntoState() {
   const pageInput = $('#search-page-input');
   const topInput = $('#search');
   state.q = (isSearchVisible() && pageInput ? pageInput.value : (topInput?.value || '')).slice(0, 200);
   state.channelId = channelPicker ? channelPicker.getValue() : '';
   if (state.channelId) state.ch = '';
   state.tag = $('#search-filter-tag')?.value || 'all';
   const timeVal = $('#search-filter-time')?.value || 'any';
   state.time = TIME_PRESETS.includes(timeVal) ? timeVal : 'any';
   state.date = $('#search-filter-date')?.value || '';
   state.from = $('#search-filter-from')?.value || '00:00';
   state.to = $('#search-filter-to')?.value || '23:59';
   state.fav = Boolean($('#search-filter-fav')?.checked);
  }

  function currentBounds(now = Date.now() / 1000) {
   return M.timePresetBounds(state.time, now, tz(), {
    date: state.date,
    startTime: state.from,
    endTime: state.to,
   });
  }

  function resolveUniqueChannelId() {
   if (state.channelId) return state.channelId;
   if (!state.ch.trim()) return '';
   const hits = M.matchChannels(context.channels(), context.nowEvents(), {
    hidden: context.hidden(),
    tag: state.tag,
    favouritesOnly: state.fav,
    favourites: context.favourites(),
    channelFilter: state.ch,
   });
   return hits.length === 1 ? hits[0].channel.id : '';
  }

  function closeSuggest() {
   clearTimeout(suggestTimer);
   suggestTimer = null;
   ++suggestSeq;
   suggestLoadingKey = '';
   suggestOpen = false;
   suggestActive = -1;
   suggestItems = [];
   const box = $('#search-suggest');
   if (box) {
    box.hidden = true;
    box.replaceChildren();
   }
   $('#search')?.setAttribute('aria-expanded', 'false');
  }

  function scheduleSuggestSearch(q) {
   const scope = currentScope();
   const cacheKey = scope + ':' + q.toLocaleLowerCase();
   clearTimeout(suggestTimer);
   suggestTimer = null;
   suggestLoadingKey = cacheKey;
   suggestErrorKey = '';
   suggestErrorText = '';
   const token = ++suggestSeq;
   suggestTimer = setTimeout(async () => {
    suggestTimer = null;
    try {
     const data = await context.api('/api/guide/search?' + new URLSearchParams({ q, refresh: '0' }));
     if (token !== suggestSeq || !suggestOpen || currentScope() !== scope || ($('#search')?.value || '').trim() !== q) return;
     const events = Array.isArray(data.events) ? data.events : [];
     const truncated = Boolean(data.truncated);
     suggestCache.delete(cacheKey);
     suggestCache.set(cacheKey, { at: Date.now(), events, truncated });
     while (suggestCache.size > 20) {
      const oldest = suggestCache.keys().next().value;
      suggestCache.delete(oldest);
     }
     suggestLoadingKey = '';
     // Prime SERP cache when it holds no conflicting filter query.
     const defaultKey = scope + ':' + new URLSearchParams({ q }).toString();
     if (!searchKey || searchKey === defaultKey) {
      searchEvents = events;
      searchTruncated = truncated;
      searchKey = defaultKey;
      searchAt = Date.now();
     }
     renderSuggest();
    } catch (err) {
     if (token !== suggestSeq || !suggestOpen || currentScope() !== scope || ($('#search')?.value || '').trim() !== q) return;
     suggestLoadingKey = '';
     suggestErrorKey = cacheKey;
     suggestErrorText = err?.message || t('Programme information could not be loaded. Use Refresh to try again.');
     renderSuggest();
    }
   }, 250);
  }

  function updateSuggestActive() {
   suggestItems.forEach((el, idx) => {
    const active = idx === suggestActive;
    el.classList.toggle('active', active);
    el.setAttribute('aria-selected', String(active));
   });
  }

  function renderSuggest() {
   const box = $('#search-suggest');
   const input = $('#search');
   if (!box || !input) return;
   const q = input.value.trim();
   const now = Date.now() / 1000;
   box.replaceChildren();
   suggestItems = [];
   suggestActive = -1;

   const scopesRow = make('div', 'search-suggest-scopes');
   scopesRow.setAttribute('role', 'group');
   scopesRow.setAttribute('aria-label', t('Search scope'));
   for (const scope of SCOPES) {
    const pill = make('button', 'search-scope-pill' + (state.scope === scope ? ' active' : ''), t(SCOPE_LABELS[scope]));
    pill.type = 'button';
    pill.setAttribute('aria-pressed', String(state.scope === scope));
    pill.onmousedown = e => e.preventDefault();
    pill.onclick = e => {
     e.stopPropagation();
     state.scope = scope;
     renderSuggest();
     input.focus();
    };
    scopesRow.append(pill);
   }
   box.append(scopesRow);

   const addItem = (el, onPick) => {
    el.setAttribute('role', 'option');
    el.setAttribute('aria-selected', 'false');
    el.onmousedown = e => e.preventDefault();
    el.onclick = e => { e.stopPropagation(); closeSuggest(); onPick(); };
    suggestItems.push(el);
    box.append(el);
   };

   const primary = make('button', 'search-suggest-action');
   primary.type = 'button';
   primary.append(make('span', 'search-suggest-icon', '⌕'));
   const primaryCopy = make('span', 'search-suggest-copy');
   if (q) {
    primaryCopy.append(document.createTextNode(fmt('Search "{q}" in {scope}', { q, scope: t(SCOPE_LABELS[state.scope]) })));
   } else {
    primaryCopy.append(document.createTextNode(t('Open Search Page (filter by channel, tag or broadcast time)')));
   }
   primary.append(primaryCopy, make('span', 'search-suggest-arrow', '→'));
   addItem(primary, () => submitFromTopBar());

   if (state.scope === 'all' || state.scope === 'channels') {
    const chMatches = M.matchChannels(context.channels(), context.nowEvents(), {
     hidden: context.hidden(),
     query: q,
     now,
    }).slice(0, 4);
    if (chMatches.length) {
     box.append(make('p', 'search-suggest-heading', t(q ? 'Channels' : 'Quick channels')));
     for (const { channel: c, event: ev } of chMatches) {
      const chRec = channelRecStatus(c.id, ev);
      const row = make('button', 'search-suggest-row' + (chRec === 'recording' ? ' rec-recording' : ''));
      row.type = 'button';
      row.append(make('span', 'search-suggest-badge', String(c.number || 'TV')));
      const copy = make('span', 'search-suggest-copy');
      const strong = make('strong');
      appendHighlighted(strong, c.name, q);
      copy.append(strong);
      if (ev?.title) {
       const sub = make('small', 'search-suggest-sub');
       sub.append(document.createTextNode(ev.title));
       copy.append(sub);
      }
      row.append(copy);
      if (chRec === 'recording') row.append(makeRecBadge('recording', true));
      row.append(make('span', 'search-suggest-meta', t('Watch live')));
      addItem(row, () => context.watch(c));
     }
    }
   }

   const shownLiveKeys = new Set();
   if (state.scope === 'all' || state.scope === 'now') {
    const liveMatches = M.matchLiveProgrammes(context.channels(), context.nowEvents(), {
     hidden: context.hidden(),
     query: q,
     now,
    }).slice(0, 4);
    if (liveMatches.length) {
     box.append(make('p', 'search-suggest-heading', t('On now')));
     for (const { channel: c, event: ev } of liveMatches) {
      shownLiveKeys.add(`${ev.channelUuid}|${ev.start}|${ev.stop}|${ev.eventId ?? ev.title ?? ''}`);
      const rec = recStatus(c.id, ev);
      const row = make('button', 'search-suggest-row' + (rec ? ' rec-' + rec : ''));
      row.type = 'button';
      row.append(make('span', 'search-suggest-badge live', '●'));
      const copy = make('span', 'search-suggest-copy');
      const strong = make('strong');
      appendHighlighted(strong, ev.title || c.name, q);
      const sub = make('small', 'search-suggest-sub', `${c.number || 'TV'} · ${c.name} · ${clockFmt(ev.start)} – ${clockFmt(ev.stop)}`);
      copy.append(strong, sub);
      row.append(copy);
      if (rec) row.append(makeRecBadge(rec, true));
      addItem(row, () => context.showDetail(c, ev));
     }
    }
   }

   if (q && (state.scope === 'all' || state.scope === 'upcoming')) {
    const cacheKey = currentScope() + ':' + q.toLocaleLowerCase();
    const cached = suggestCache.get(cacheKey);
    const fresh = cached && (Date.now() - cached.at < 30000);
    box.append(make('p', 'search-suggest-heading', t('Upcoming')));
    if (fresh) {
     let upcoming = M.filterProgrammeResults(context.channels(), cached.events, {
      hidden: context.hidden(),
      scope: 'upcoming',
      now,
      query: q,
     });
     if (state.scope === 'all' && shownLiveKeys.size) {
      upcoming = upcoming.filter(({ event: ev }) => !shownLiveKeys.has(`${ev.channelUuid}|${ev.start}|${ev.stop}|${ev.eventId ?? ev.title ?? ''}`));
     }
     const preview = upcoming.slice(0, 5);
     if (preview.length) {
      for (const { channel: c, event: ev } of preview) {
       const rec = recStatus(c.id, ev);
       const row = make('button', 'search-suggest-row' + (rec ? ' rec-' + rec : ''));
       row.type = 'button';
       row.append(make('span', 'search-suggest-badge upcoming', String(c.number || 'TV')));
       const copy = make('span', 'search-suggest-copy');
       const strong = make('strong');
       appendHighlighted(strong, ev.title || t('Untitled programme'), q);
       const sub = make('small', 'search-suggest-sub', `${c.name} · ${stampFmt(ev.start)} – ${clockFmt(ev.stop)}`);
       copy.append(strong, sub);
       row.append(copy);
       if (rec) row.append(makeRecBadge(rec, true));
       addItem(row, () => context.showDetail(c, ev));
      }
      if (upcoming.length > preview.length || cached.truncated) {
       const more = make('button', 'search-suggest-row search-suggest-upcoming');
       more.type = 'button';
       more.append(make('span', 'search-suggest-icon', '▦'));
       const label = cached.truncated
        ? fmt('Search upcoming programmes for "{q}"', { q })
        : fmt('See all {count} upcoming programmes →', { count: upcoming.length });
       more.append(make('span', 'search-suggest-copy', label), make('span', 'search-suggest-arrow', '→'));
       addItem(more, () => {
        state.scope = 'upcoming';
        submitFromTopBar();
       });
      }
     } else {
      box.append(make('p', 'search-suggest-status', t('No upcoming programmes found.')));
     }
    } else if (suggestErrorKey === cacheKey) {
     box.append(make('p', 'search-suggest-status', suggestErrorText));
    } else {
     box.append(make('p', 'search-suggest-status', t('Searching upcoming programmes…')));
     if (suggestLoadingKey !== cacheKey) scheduleSuggestSearch(q);
    }
   }

   box.hidden = false;
   suggestOpen = true;
   input.setAttribute('aria-expanded', 'true');
  }

  function submitFromTopBar() {
   const q = ($('#search')?.value || '').trim().slice(0, 200);
   state.q = q;
   page = 0;
   showAllChannels = false;
   closeSuggest();
   const hash = buildHash(state);
   if (isSearchVisible()) {
    syncControlsFromState();
    if (location.hash !== hash) history.pushState(null, '', hash);
    load(false);
   } else {
    context.openSearchPage(hash);
   }
  }

  function buildChannelCard(channel, ev) {
   const chRec = channelRecStatus(channel.id, ev);
   const card = make('article', 'gsearch-channel-card' + (chRec === 'recording' ? ' rec-recording' : ''));
   const head = make('div', 'gsearch-channel-head');
   head.append(make('span', 'gsearch-channel-num', String(channel.number || 'TV')));
   const copy = make('div', 'gsearch-channel-copy');
   const titleRow = make('div', 'gsearch-channel-title-row');
   const title = make('strong', 'gsearch-channel-name');
   appendHighlighted(title, channel.name, state.q || state.ch);
   titleRow.append(title);
   if (chRec === 'recording') titleRow.append(makeRecBadge('recording', false));
   copy.append(titleRow);
   const tagNames = (channel.tags || []).map(id => tagMap.get(id)).filter(Boolean);
   if (tagNames.length) copy.append(make('span', 'gsearch-channel-tags', tagNames.join(' · ')));
   if (ev?.title) {
    const onNow = make('span', 'gsearch-channel-now');
    onNow.append(document.createTextNode(t('On now') + ': '));
    appendHighlighted(onNow, ev.title, state.q);
    copy.append(onNow);
   }
   head.append(copy);
   card.append(head);

   const actions = make('div', 'gsearch-actions');
   const watch = make('button', 'subtle gsearch-action-primary', '▶ ' + t('Watch live'));
   watch.type = 'button';
   watch.onclick = () => context.watch(channel);
   actions.append(watch);

   if (window.TaoDvr?.canManage?.()) {
    const rec = make('button', 'subtle live-rec-btn', '● ' + t('Instant record'));
    rec.type = 'button';
    rec.onclick = () => window.TaoDvr.instantRecord(channel, ev).catch(err => {
     lastError = err.message;
     renderStats();
    });
    actions.append(rec);
   }

   const sched = make('button', 'subtle', t('Channel schedule'));
   sched.type = 'button';
   sched.onclick = () => {
    state.channelId = channel.id;
    state.ch = '';
    state.scope = 'upcoming';
    if (state.time === 'any') state.time = '7d';
    page = 0;
    syncControlsFromState();
    pushAndLoad();
   };
   actions.append(sched);

   card.append(actions);
   return card;
  }

  function buildProgrammeItem(channel, ev, now) {
   const rec = recStatus(channel.id, ev);
   const item = make('article', 'gsearch-item' + (rec ? ' rec-' + rec : ''));
   const isOnNow = ev.start <= now && ev.stop > now;
   const crumb = make('div', 'gsearch-breadcrumb');
   crumb.append(
    make('span', 'gsearch-crumb-ch', `${channel.number || 'TV'} · ${channel.name}`),
    make('span', 'gsearch-crumb-sep', '›'),
    make('time', 'gsearch-crumb-time', `${stampFmt(ev.start)} – ${clockFmt(ev.stop)} (${tzAbbr(ev.start)})`),
    make('span', 'epg-search-badge' + (isOnNow ? ' on-air' : ''), t(isOnNow ? 'ON NOW' : 'UPCOMING')),
   );
   if (rec) crumb.append(makeRecBadge(rec, false));
   item.append(crumb);

   const titleBtn = make('button', 'gsearch-title');
   titleBtn.type = 'button';
   appendHighlighted(titleBtn, ev.title || t('Untitled programme'), state.q);
   titleBtn.onclick = () => context.showDetail(channel, ev);
   item.append(titleBtn);

   const desc = [ev.summary, ev.description].find(Boolean) || '';
   if (desc) {
    const snippet = make('p', 'gsearch-snippet');
    appendHighlighted(snippet, desc, state.q);
    item.append(snippet);
   }

   const actions = make('div', 'gsearch-actions');
   const watch = make('button', 'subtle', '▶ ' + t('Watch live'));
   watch.type = 'button';
   watch.onclick = () => context.watch(channel);
   actions.append(watch);

   if (window.TaoDvr?.canManage?.()) {
    const once = make('button', 'subtle live-rec-btn', '● ' + t('Record once'));
    once.type = 'button';
    once.onclick = () => window.TaoDvr.fromEpg(channel, ev, false).catch(err => {
     lastError = err.message;
     renderStats();
    });
    const auto = make('button', 'subtle', '↻ ' + t('Create Autorec…'));
    auto.type = 'button';
    auto.onclick = () => window.TaoDvr.fromEpg(channel, ev, true).catch(err => {
     lastError = err.message;
     renderStats();
    });
    actions.append(once, auto);
   }

   if (G) {
    const days = G.days(now, tz());
    const minStart = days[0].start;
    const maxStart = G.nextDayStart(days[6].start, tz());
    if (ev.start >= minStart && ev.start < maxStart) {
     const jump = make('button', 'subtle', t('Show in guide'));
     jump.type = 'button';
     jump.onclick = () => context.jumpToGuide(ev.start);
     actions.append(jump);
    }
   }
   item.append(actions);
   return item;
  }

  let lastStatsText = '';
  function renderStats(textValue) {
   const el = $('#search-stats');
   if (!el) return;
   if (textValue !== undefined) lastStatsText = textValue;
   el.textContent = lastError || lastStatsText;
   el.classList.toggle('is-error', Boolean(lastError));
  }

  function renderResults() {
   if (!isSearchVisible()) return;
   const container = $('#search-results');
   const pager = $('#search-pagination');
   if (!container) return;
   container.replaceChildren();
   const now = Date.now() / 1000;
   const bounds = currentBounds(now);
   const filterOpts = {
    hidden: context.hidden(),
    favourites: context.favourites(),
    favouritesOnly: state.fav,
    tag: state.tag,
    channelId: state.channelId,
    channelFilter: state.ch,
    query: state.q,
    now,
    bounds,
   };

   const showChannels = state.scope === 'all' || state.scope === 'channels';
   const showProgrammes = state.scope === 'all' || state.scope === 'now' || state.scope === 'upcoming';

   const chResults = showChannels ? M.matchChannels(context.channels(), context.nowEvents(), filterOpts) : [];
   let progResults = [];
   if (showProgrammes) {
    if (state.scope === 'now') {
     progResults = M.matchLiveProgrammes(context.channels(), context.nowEvents(), filterOpts);
    } else {
     progResults = M.filterProgrammeResults(context.channels(), searchEvents, { ...filterOpts, scope: state.scope });
    }
   }

   if (showChannels && chResults.length) {
    const chSection = make('section', 'gsearch-section');
    const heading = make('div', 'gsearch-section-head');
    heading.append(make('h2', '', t('Channels') + ` (${chResults.length})`));
    if (state.scope === 'all' && chResults.length > 6 && !showAllChannels) {
     const more = make('button', 'subtle', fmt('Show all {count} channels', { count: chResults.length }));
     more.type = 'button';
     more.onclick = () => { showAllChannels = true; renderResults(); };
     heading.append(more);
    }
    chSection.append(heading);
    const grid = make('div', 'gsearch-channels');
    const slice = (state.scope === 'all' && !showAllChannels) ? chResults.slice(0, 6) : chResults;
    for (const { channel, event } of slice) grid.append(buildChannelCard(channel, event));
    chSection.append(grid);
    container.append(chSection);
   }

   if (loading && state.scope !== 'channels' && state.scope !== 'now') {
    const msg = make('p', 'empty-state', t('Searching all upcoming programmes…'));
    container.append(msg);
    if (pager) pager.hidden = true;
    renderStats(t('Searching all upcoming programmes…'));
    return;
   }

   if (showProgrammes) {
    const pages = Math.max(1, Math.ceil(progResults.length / PAGE_SIZE));
    page = Math.min(page, pages - 1);
    const pSection = make('section', 'gsearch-section');
    if (progResults.length) {
     const pHead = make('div', 'gsearch-section-head');
     pHead.append(make('h2', '', t(state.scope === 'now' ? 'On now' : 'Programmes') + ` (${progResults.length})`));
     pSection.append(pHead);
     const list = make('div', 'gsearch-list');
     for (const { channel, event } of progResults.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE)) {
      list.append(buildProgrammeItem(channel, event, now));
     }
     pSection.append(list);
     container.append(pSection);
    }
    if (pager) {
     pager.hidden = progResults.length <= PAGE_SIZE;
     $('#search-prev-page').disabled = page === 0;
     $('#search-next-page').disabled = page >= pages - 1;
     $('#search-page-count').textContent = progResults.length
      ? fmt('{start}–{end} of {total} programmes', { start: page * PAGE_SIZE + 1, end: Math.min(progResults.length, (page + 1) * PAGE_SIZE), total: progResults.length })
      : '';
    }
   } else if (pager) {
    pager.hidden = true;
   }

   const totalCount = (state.scope === 'channels' ? chResults.length : (state.scope === 'now' ? progResults.length : chResults.length + progResults.length));
   if (!totalCount && !lastError) {
    const emptyText = state.scope === 'channels'
     ? t('No matching channels found.')
     : (state.scope === 'now' ? t('No matching programmes on air right now.') : t('No matching results found. Try a different keyword or adjust your filters.'));
    container.append(make('p', 'empty-state', emptyText));
   }

   const parts = [];
   if (showChannels) parts.push(fmt('{count} channels', { count: chResults.length }));
   if (showProgrammes) parts.push(fmt('{count} programmes', { count: progResults.length }));
   let summary = parts.join(' · ');
   if (searchTruncated && showProgrammes && state.scope !== 'now') {
    summary += ' — ' + fmt('Showing first {count} matching programmes. Refine your search for more specific results.', { count: searchEvents.length });
   }
   renderStats(summary);
  }

  async function load(force = false) {
   if (!isSearchVisible()) return;
   lastError = '';
   if (state.scope === 'channels' || state.scope === 'now') {
    loading = false;
    searchTruncated = false;
    $('#search-results')?.setAttribute('aria-busy', 'false');
    renderResults();
    return;
   }
   const now = Math.floor(Date.now() / 1000);
   let bounds = currentBounds(now);
   const uniqueCh = resolveUniqueChannelId();
   const q = state.q.trim();
   // When browsing without query/channel/time filter, default to next 24h so users can filter by tag right away.
   const hasExplicit = Boolean(q || uniqueCh || bounds.from !== null || bounds.to !== null);
   if (!hasExplicit) bounds = { from: now, to: now + 86400 };

   const params = new URLSearchParams();
   if (q) params.set('q', q);
   if (uniqueCh) params.set('channel', uniqueCh);
   if (Number.isFinite(bounds.from)) params.set('from', String(Math.floor(bounds.from)));
   if (Number.isFinite(bounds.to)) params.set('to', String(Math.floor(bounds.to)));
   params.set('refresh', force ? '1' : '0');

   const scopeKey = currentScope() + ':' + params.toString().replace(/&?refresh=[01]/, '');
   if (!force && searchKey === scopeKey && Date.now() - searchAt < 30000) {
    loading = false;
    renderResults();
    return;
   }

   const token = ++searchSeq;
   const expectedScope = currentScope();
   loading = true;
   searchTruncated = false;
   $('#search-results')?.setAttribute('aria-busy', 'true');
   renderResults();

   try {
    const data = await context.api('/api/guide/search?' + params.toString());
    if (token !== searchSeq || expectedScope !== currentScope() || !isSearchVisible()) return;
    searchEvents = Array.isArray(data.events) ? data.events : [];
    searchTruncated = Boolean(data.truncated);
    searchKey = scopeKey;
    searchAt = Date.now();
   } catch (err) {
    if (token !== searchSeq || expectedScope !== currentScope() || !isSearchVisible()) return;
    searchEvents = [];
    searchTruncated = false;
    lastError = err.message || t('Programme information could not be loaded. Use Refresh to try again.');
   } finally {
    if (token === searchSeq) {
     loading = false;
     $('#search-results')?.setAttribute('aria-busy', 'false');
     renderResults();
    }
   }
  }

  function pushAndLoad(force = false) {
   const hash = buildHash(state);
   if (location.hash !== hash) history.pushState(null, '', hash);
   context.onHashSync?.(hash);
   load(force);
  }

  function wireEvents() {
   const topInput = $('#search');
   if (topInput) {
    topInput.setAttribute('role', 'combobox');
    topInput.setAttribute('aria-autocomplete', 'list');
    topInput.setAttribute('aria-controls', 'search-suggest');
    topInput.setAttribute('aria-expanded', 'false');
    topInput.addEventListener('focus', () => renderSuggest());
    topInput.addEventListener('input', () => {
     state.q = topInput.value.slice(0, 200);
     renderSuggest();
    });
    topInput.addEventListener('keydown', e => {
     if (!suggestOpen) {
      if (e.key === 'ArrowDown') { renderSuggest(); }
      return;
     }
     if (e.key === 'Escape') {
      e.preventDefault();
      closeSuggest();
     } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (!suggestItems.length) return;
      suggestActive = (suggestActive + 1) % suggestItems.length;
      updateSuggestActive();
     } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (!suggestItems.length) return;
      suggestActive = (suggestActive - 1 + suggestItems.length) % suggestItems.length;
      updateSuggestActive();
     } else if (e.key === 'Enter' && suggestActive >= 0 && suggestItems[suggestActive]) {
      e.preventDefault();
      suggestItems[suggestActive].click();
     }
    });
   }

   document.addEventListener('click', e => {
    if (!suggestOpen) return;
    const form = $('#search-form');
    if (form) {
     if (typeof e.composedPath === 'function' && e.composedPath().includes(form)) return;
     if (form.contains(e.target)) return;
    }
    if (!e.target?.closest?.('#search-form')) closeSuggest();
   });

   const pageForm = $('#search-page-form');
   if (pageForm) {
    pageForm.onsubmit = e => {
     e.preventDefault();
     readControlsIntoState();
     page = 0;
     showAllChannels = false;
     syncControlsFromState();
     pushAndLoad(false);
    };
   }

   const pageInput = $('#search-page-input');
   if (pageInput) {
    pageInput.addEventListener('input', () => {
     const top = $('#search');
     if (top) top.value = pageInput.value;
    });
   }

   document.querySelectorAll('[data-search-scope]').forEach(btn => {
    btn.onclick = () => {
     readControlsIntoState();
     state.scope = btn.dataset.searchScope;
     page = 0;
     showAllChannels = false;
     syncControlsFromState();
     pushAndLoad(false);
    };
   });

   const timeSel = $('#search-filter-time');
   if (timeSel) {
    timeSel.onchange = () => {
     readControlsIntoState();
     const customRow = $('#search-custom-time');
     if (customRow) customRow.hidden = state.time !== 'custom';
     if (state.time === 'custom') populateDateSelect();
     page = 0;
     pushAndLoad(false);
    };
   }

   const tagSel = $('#search-filter-tag');
   if (tagSel) tagSel.onchange = () => { readControlsIntoState(); populateChannelPicker(); state.channelId = channelPicker?.getValue() || ''; page = 0; pushAndLoad(false); };
   const favCheck = $('#search-filter-fav');
   if (favCheck) favCheck.onchange = () => { readControlsIntoState(); populateChannelPicker(); state.channelId = channelPicker?.getValue() || ''; page = 0; pushAndLoad(false); };
   const dateSel = $('#search-filter-date');
   if (dateSel) dateSel.onchange = () => { readControlsIntoState(); page = 0; pushAndLoad(false); };
   const fromInput = $('#search-filter-from');
   if (fromInput) fromInput.onchange = () => { readControlsIntoState(); page = 0; pushAndLoad(false); };
   const toInput = $('#search-filter-to');
   if (toInput) toInput.onchange = () => { readControlsIntoState(); page = 0; pushAndLoad(false); };

   const applyBtn = $('#search-apply');
   if (applyBtn) {
    applyBtn.onclick = () => {
     readControlsIntoState();
     page = 0;
     showAllChannels = false;
     syncControlsFromState();
     pushAndLoad(false);
    };
   }

   const resetBtn = $('#search-reset');
   if (resetBtn) {
    resetBtn.onclick = () => {
     state = { q: '', scope: state.scope, channelId: '', ch: '', tag: 'all', time: 'any', date: '', from: '00:00', to: '23:59', fav: false };
     page = 0;
     showAllChannels = false;
     populateChannelPicker();
     populateDateSelect();
     syncControlsFromState();
     pushAndLoad(false);
    };
   }

   const prev = $('#search-prev-page');
   if (prev) prev.onclick = () => { if (page > 0) { --page; renderResults(); window.scrollTo({ top: 0 }); } };
   const next = $('#search-next-page');
   if (next) next.onclick = () => { ++page; renderResults(); window.scrollTo({ top: 0 }); };

   window.TaoTimezone?.onChange?.(() => {
    populateDateSelect();
    if (isSearchVisible()) load(false);
   });
  }

  populateTagSelect();
  populateChannelPicker();
  populateDateSelect();
  wireEvents();

  return {
   open(hash) {
    if (hash) state = parseHash(hash);
    populateTagSelect();
    populateChannelPicker();
    populateDateSelect();
    syncControlsFromState();
    page = 0;
    showAllChannels = false;
    closeSuggest();
    load(false);
   },
   close() {
    ++searchSeq;
    loading = false;
    channelPicker?.close();
    closeSuggest();
    $('#search-results')?.setAttribute('aria-busy', 'false');
   },
   submit: submitFromTopBar,
   buildHash: () => buildHash(state),
   refresh() {
    searchKey = '';
    if (isSearchVisible()) load(true);
   },
   renderDvr() {
    searchAt = 0;
    if (!suggestOpen) suggestCache.clear();
    if (suggestOpen) renderSuggest();
    if (isSearchVisible()) renderResults();
   },
   changed() {
    populateTagSelect();
    populateChannelPicker();
    populateDateSelect();
    if (searchKey && !searchKey.startsWith(currentScope() + ':')) {
     searchEvents = [];
     searchKey = '';
     searchTruncated = false;
     suggestCache.clear();
     clearTimeout(suggestTimer);
     suggestTimer = null;
     ++suggestSeq;
     suggestLoadingKey = '';
     suggestErrorKey = '';
    }
    if (suggestOpen) renderSuggest();
    if (isSearchVisible()) load(false);
   },
  };
 },
};
