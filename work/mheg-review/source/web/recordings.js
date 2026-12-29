'use strict';
var taoText = value => globalThis.TaoI18n?.t(value) ?? value;
var taoFormat = (value, vars) => taoText(value).replace(/\{(\w+)\}/g, (match, key) => String(vars[key] ?? match));

window.TaoRecordings = {
 create({api, watch, selected}) {
  const $ = id => document.getElementById(id);
  const PAGE_SIZE = 50;
  let rows = [], epoch = 0, page = 0;

  const clock = s => {
   s = Math.max(0, Math.floor(s || 0));
   return (s >= 3600 ? Math.floor(s / 3600) + ':' : '') + String(Math.floor(s / 60) % 60).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
  };

  const formatSize = bytes => {
   if (!bytes || bytes <= 0) return '';
   if (bytes < 1024 * 1024) return Math.round(bytes / 1024) + ' KB';
   if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
   return (bytes / (1024 * 1024 * 1024)).toFixed(2) + ' GB';
  };

  function makePager(host, currentPage, totalPages, totalItems, onPage) {
   if (!host) return;
   host.replaceChildren();
   host.hidden = totalPages <= 1;
   if (totalPages <= 1) return;
   const prev = document.createElement('button');
   prev.type = 'button';
   prev.className = 'subtle';
   prev.textContent = taoText('Previous');
   prev.disabled = currentPage <= 0;
   prev.onclick = () => onPage(Math.max(0, currentPage - 1));
   const label = document.createElement('span');
   label.className = 'muted';
   label.textContent = (currentPage + 1) + ' / ' + totalPages + ' · ' + totalItems;
   const next = document.createElement('button');
   next.type = 'button';
   next.className = 'subtle';
   next.textContent = taoText('Next');
   next.disabled = currentPage >= totalPages - 1;
   next.onclick = () => onPage(Math.min(totalPages - 1, currentPage + 1));
   host.append(prev, label, next);
  }

  function list(target, query, compact = false, paged = false) {
   const needle = (query || '').trim().toLocaleLowerCase();
   const filtered = rows.filter(r => (r.title + ' ' + r.channel_name + ' ' + r.description).toLocaleLowerCase().includes(needle));
   const host = $(target);
   if (!host) return filtered.length;
   host.replaceChildren();
   let visible = filtered;
   if (paged) {
    const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
    page = Math.min(page, pages - 1);
    visible = filtered.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
    makePager($('recordings-pager'), page, pages, filtered.length, nextPage => {
     page = nextPage;
     render();
    });
   }
   for (const row of visible) {
    const item = document.createElement('button');
    item.type = 'button';
    item.className = 'recording-row' + (selected()?.recording?.id === row.id ? ' selected' : '');
    item.setAttribute('aria-label', taoText('Watch recording ') + row.title);
    item.setAttribute('aria-pressed', String(selected()?.recording?.id === row.id));
    const badge = document.createElement('span');
    badge.className = 'recording-badge';
    badge.textContent = '▶';
    const copy = document.createElement('span');
    copy.className = 'recording-row-copy';
    const title = document.createElement('strong');
    title.textContent = row.title;
    const meta = document.createElement('span');
    meta.className = 'muted';
    const sizeLabel = !compact ? formatSize(row.size) : '';
    meta.textContent = [
     row.channel_name,
     new Date(row.start * 1000).toLocaleString(globalThis.TaoI18n?.language || 'en-GB', {timeZone: globalThis.TaoTimezone?.current?.() || 'Asia/Hong_Kong'}),
     clock(row.duration),
     sizeLabel
    ].filter(Boolean).join(' · ');
    copy.append(title, meta);
    if (!compact && row.description) {
     const description = document.createElement('span');
     description.className = 'recording-description';
     description.textContent = row.description;
     copy.append(description);
    }
    item.append(badge, copy);
    item.onclick = () => watch(row);
    const entry = document.createElement('div');
    entry.className = 'recording-entry';
    const download = document.createElement('a');
    download.className = 'recording-download';
    download.href = window.TaoServers?.url?.('/api/recordings/download?recording=' + row.id) || '/api/recordings/download?recording=' + row.id;
    download.download = '';
    download.textContent = compact ? '↓' : taoText('↓ Download');
    download.setAttribute('aria-label', taoText('Download original recording ') + row.title);
    download.title = taoText('Download original recording');
    entry.append(item);
    if (!compact && window.TaoDvr?.canManage()) {
     const dvrRow = window.TaoDvr.entryFor?.(row.id);
     if (dvrRow) {
      const actions = document.createElement('div');
      actions.className = 'recording-entry-actions';
      actions.append(download);
      const rmFile = document.createElement('button');
      rmFile.type = 'button';
      rmFile.className = 'subtle recording-action-btn';
      rmFile.textContent = taoText('Delete recorded file');
      rmFile.onclick = () => window.TaoDvr.performEntryAction(dvrRow, 'remove', 'Permanently delete this recorded file? This cannot be undone.', rmFile);
      const del = document.createElement('button');
      del.type = 'button';
      del.className = 'subtle recording-action-btn recording-action-danger';
      del.textContent = taoText('Delete entry and file');
      del.onclick = () => window.TaoDvr.performEntryAction(dvrRow, 'delete', 'Delete this recording entry and its file permanently? This cannot be undone.', del);
      actions.append(rmFile, del);
      entry.append(actions);
     } else {
      entry.append(download);
     }
    } else {
     entry.append(download);
    }
    host.append(entry);
   }
   if (!filtered.length) {
    const p = document.createElement('p');
    p.className = 'empty-state';
    p.textContent = rows.length ? taoText('No matching recordings.') : taoText('No completed recordings are available for your account.');
    host.append(p);
   }
   return filtered.length;
  }

  function render() {
   const searchEl = $('recordings-search');
   const watchSearchEl = $('watch-recordings-search');
   const n = list('recordings-list', searchEl ? searchEl.value : '', false, true);
   const countEl = $('recordings-count');
   if (countEl) countEl.textContent = n + (n === 1 ? taoText(' recording') : taoText(' recordings'));
   const watchCountEl = $('watch-recording-count');
   if (watchCountEl) watchCountEl.textContent = String(list('watch-recordings-list', watchSearchEl ? watchSearchEl.value : '', true, false));
  }

  async function open(syncDvr = true) {
   const token = ++epoch;
   const statusEl = $('recordings-status');
   if (statusEl) statusEl.textContent = taoText('Loading recordings from Tvheadend…');
   const dvrSync = syncDvr && window.TaoDvr?.canManage() ? window.TaoDvr.sync(true).catch(() => {}) : Promise.resolve();
   try {
    const data = await api('/api/recordings', undefined, 30000);
    if (token !== epoch) return;
    rows = Array.isArray(data.recordings) ? data.recordings : [];
    render();
    if (statusEl) {
     statusEl.textContent = taoText(window.TaoDvr?.canManage()
      ? 'Completed recordings · Manage schedules and rules'
      : 'Completed recordings · Read-only');
    }
   } catch (error) {
    if (token === epoch && statusEl) statusEl.textContent = error.message;
   }
   await dvrSync;
  }

  async function find(id) {
   await open(false);
   return rows.find(r => r.id === id);
  }

  function sidebar() {
   render();
   if (!rows.length) open(false);
  }

  const searchInput = $('recordings-search');
  if (searchInput) searchInput.oninput = () => { page = 0; render(); };
  const watchSearchInput = $('watch-recordings-search');
  if (watchSearchInput) watchSearchInput.oninput = render;
  const refreshBtn = $('recordings-refresh');
  if (refreshBtn) refreshBtn.onclick = () => open(true);
  globalThis.TaoTimezone?.onChange?.(() => render());

  return {
   open,
   close() { ++epoch; window.TaoDvr?.closePage?.(); },
   sidebar,
   render,
   find,
   clock
  };
 }
};

/* Tvheadend-style DVR tabs integrated inside #recordings-view; write modal stays source- & admin-scoped. */
window.TaoDvr = (() => {
 const t = value => window.TaoI18n?.t(value) ?? value;
 const $ = id => document.getElementById(id);
 const TABS = [
  {id: 'finished', label: 'Finished Recordings', kind: 'entry'},
  {id: 'upcoming', label: 'Upcoming / Current Recordings', kind: 'entry'},
  {id: 'autorec', label: 'Autorec', kind: 'autorec'},
  {id: 'timerec', label: 'Time Record', kind: 'timerec'},
  {id: 'failed', label: 'Failed Recordings', kind: 'entry'},
  {id: 'removed', label: 'Removed Recordings', kind: 'entry'}
 ];
 const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
 const fields = {
  enabled: 'Enabled', title: 'Title', channel: 'Channel', config_name: 'Recording Profile',
  comment: 'Comment', name: 'Rule name', start: 'Start time', stop: 'End time',
  start_window: 'Latest start time', start_extra: 'Start padding (minutes)',
  stop_extra: 'End padding (minutes)', minduration: 'Minimum duration (seconds)',
  maxduration: 'Maximum duration (seconds)', fulltext: 'Search title and description',
  pri: 'Priority', record: 'Duplicate handling', maxcount: 'Maximum recordings to keep',
  maxsched: 'Maximum scheduled recordings'
 };
 let api, getIdentity, onReloadFinished, onStateChange, getLiveContext;
 let dialog, status, state = null, activeTab = 'finished', kind = 'entry', source = null, serial = 0, syncSeq = 0, managePage = 0;
 let mounted = false, settingsLoaded = false, liveBusy = false, closeChannelMenu = null;
 let dvrSettings = {revision: 0, settings: {instant_record_minutes: 30}, can_edit: false};

 const active = () => window.TaoServers?.key('dvr-management') || 'default';
 const canManage = () => {
  const user = getIdentity?.();
  return user?.role === 'admin' && !!user.username;
 };

 function el(tag, text, cls, raw = false) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = raw ? text : t(text);
  if (cls) n.className = cls;
  return n;
 }

 function notice(error) {
  const msg = error?.message || String(error);
  if (dialog?.open && status) {
   status.textContent = msg;
   status.focus();
  } else if ($('dvr-manage-status')) {
   $('dvr-manage-status').textContent = msg;
  }
 }

 function control(text, fn, cls = 'subtle', raw = false) {
  const b = el('button', text, cls, raw);
  b.type = 'button';
  b.onclick = async () => {
   b.disabled = true;
   try { await fn(b); }
   catch (e) { notice(e); }
   finally { b.disabled = false; }
  };
  return b;
 }

 function assertSource() {
  if (!canManage() || active() !== source) {
   throw Error(t('Account or TVH changed. Close and reopen recording management.'));
  }
 }

 async function request(body) {
  assertSource();
  const result = await api('/api/recordings/manage', body, 30000);
  assertSource();
  return result;
 }

 async function reload() {
  source = active();
  const data = await request();
  state = data;
  return data;
 }

 function rowCategory(row) {
  if (row.category) return row.category;
  if (row.removed) return 'removed';
  if (row.failed) return 'failed';
  if (['scheduled', 'recording', 'nostate', null, undefined, ''].includes(row.sched_status)) return 'upcoming';
  return 'finished';
 }

 function rowsForTab(tabId) {
  if (!state) return [];
  if (tabId === 'autorec') {
   return [...(state.autorec || [])].sort((a, b) => rowTitle(a, 'autorec').localeCompare(rowTitle(b, 'autorec')));
  }
  if (tabId === 'timerec') {
   return [...(state.timerec || [])].sort((a, b) => rowTitle(a, 'timerec').localeCompare(rowTitle(b, 'timerec')));
  }
  const entries = (state.entry || []).filter(r => rowCategory(r) === tabId);
  if (tabId === 'upcoming') {
   return entries.sort((a, b) => {
    const ar = a.sched_status === 'recording' ? 0 : 1;
    const br = b.sched_status === 'recording' ? 0 : 1;
    if (ar !== br) return ar - br;
    return (a.start || 0) - (b.start || 0);
   });
  }
  return entries.sort((a, b) => (b.start || 0) - (a.start || 0));
 }

 function rowTitle(row, rowKind) {
  if (rowKind !== 'entry') return row.name || row.title || t('Untitled');
  return row.disp_title || (typeof row.title === 'string' ? row.title : Object.values(row.title || {})[0]) || t('Untitled');
 }

 function channelLabel(row, rowKind) {
  if (rowKind === 'autorec' && !row.channel) return t('All channels');
  return row.channelname || state?.channels?.find(c => c.id === row.channel)?.name || t('All channels');
 }

 function defaultProfileUuid() {
  const profiles = state?.profiles || [];
  if (!profiles.length) return '';
  const match = profiles.find(p => ['', 'default', '(default profile)', 'default profile'].includes(String(p.name || '').trim().toLowerCase()));
  return (match || profiles[0]).uuid;
 }

 function profileLabel(row) {
  if (!row.config_name) return t('Default');
  return state?.profiles?.find(p => p.uuid === row.config_name)?.name || t('Default');
 }

 function formatSize(bytes) {
  if (!bytes || bytes <= 0) return '';
  if (bytes < 1024 * 1024) return Math.round(bytes / 1024) + ' KB';
  if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  return (bytes / (1024 * 1024 * 1024)).toFixed(2) + ' GB';
 }

 function formatDuration(seconds) {
  const s = Math.max(0, Math.floor(seconds || 0));
  if (!s) return '';
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  return h ? h + 'h ' + String(m).padStart(2, '0') + 'm' : m + 'm';
 }

 function formatClock(minutes) {
  if (minutes === undefined || minutes === null || minutes < 0) return '';
  return String(Math.floor(minutes / 60)).padStart(2, '0') + ':' + String(minutes % 60).padStart(2, '0');
 }

 function formatWeekdays(days) {
  if (!Array.isArray(days) || !days.length) return t('No days');
  if (days.length === 7) return t('Every day');
  return [...days].sort((a, b) => a - b).map(d => t(WEEKDAYS[d - 1] || '')).filter(Boolean).join(', ');
 }

 function timeSummary(row, rowKind) {
  if (rowKind === 'entry') {
   const zone = globalThis.TaoTimezone?.current?.() || 'Asia/Hong_Kong';
   const start = row.start ? new Date(row.start * 1000).toLocaleString(globalThis.TaoI18n?.language || 'en-GB', {timeZone: zone}) : '';
   const stop = row.stop ? new Date(row.stop * 1000).toLocaleTimeString(globalThis.TaoI18n?.language || 'en-GB', {timeZone: zone, hour: '2-digit', minute: '2-digit', hour12: false}) : '';
   const dur = formatDuration(row.duration || ((row.stop || 0) - (row.start || 0)));
   const size = formatSize(row.filesize);
   return [start + (stop ? ' – ' + stop : ''), dur, size].filter(Boolean).join(' · ');
  }
  if (rowKind === 'autorec') {
   const s = formatClock(row.start);
   const w = formatClock(row.start_window);
   const timeRange = s && w ? s + ' – ' + w : s ? s + '+' : t('Any time');
   return [formatWeekdays(row.weekdays), timeRange].filter(Boolean).join(' · ');
  }
  const s = formatClock(row.start);
  const e = formatClock(row.stop);
  return [formatWeekdays(row.weekdays), s && e ? s + ' – ' + e : ''].filter(Boolean).join(' · ');
 }

 function statusInfo(row, rowKind) {
  if (rowKind !== 'entry') {
   return row.enabled
    ? {label: t('Enabled'), cls: 'dvr-badge dvr-badge-ok'}
    : {label: t('Disabled'), cls: 'dvr-badge dvr-badge-off'};
  }
  if (row.sched_status === 'recording') return {label: row.status || t('Recording'), cls: 'dvr-badge dvr-badge-live'};
  if (rowCategory(row) === 'failed') return {label: row.status || t('Failed'), cls: 'dvr-badge dvr-badge-warn'};
  if (rowCategory(row) === 'removed') return {label: row.status || t('File missing'), cls: 'dvr-badge dvr-badge-warn'};
  if (!row.enabled) return {label: row.status || t('Disabled'), cls: 'dvr-badge dvr-badge-off'};
  return {label: row.status || t('Scheduled'), cls: 'dvr-badge dvr-badge-ok'};
 }

 function updateAddButton() {
  const addBtn = $('dvr-add-primary');
  if (!addBtn) return;
  const show = canManage();
  addBtn.hidden = !show;
  if (!show) return;
  const label = activeTab === 'autorec' ? 'Add Autorec' : activeTab === 'timerec' ? 'Add Time Record' : 'Add recording';
  addBtn.textContent = t(label);
 }

 function renderTabs() {
  const bar = $('dvr-tab-bar');
  if (!bar) return;
  const manage = canManage();
  bar.hidden = !manage;
  if (!manage) {
   bar.replaceChildren();
   return;
  }
  bar.replaceChildren();
  const hasLive = state?.entry?.some(r => r.sched_status === 'recording');
  for (const tab of TABS) {
   const btn = document.createElement('button');
   btn.type = 'button';
   btn.className = 'dvr-tab';
   btn.setAttribute('role', 'tab');
   btn.dataset.dvrTab = tab.id;
   const selected = activeTab === tab.id;
   btn.setAttribute('aria-selected', String(selected));
   btn.tabIndex = selected ? 0 : -1;
   if (tab.id === 'upcoming' && hasLive) {
    const dot = document.createElement('span');
    dot.className = 'dvr-live-dot';
    dot.setAttribute('aria-hidden', 'true');
    btn.append(dot);
   }
   const txt = document.createElement('span');
   txt.textContent = t(tab.label);
   btn.append(txt);
   if (state) {
    const count = rowsForTab(tab.id).length;
    const pill = document.createElement('span');
    pill.className = 'dvr-tab-count';
    pill.textContent = String(count);
    btn.append(pill);
   }
   btn.onclick = () => selectTab(tab.id);
   btn.onkeydown = event => {
    const idx = TABS.findIndex(x => x.id === tab.id);
    if (['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) {
     event.preventDefault();
     const nextIdx = event.key === 'Home' ? 0 : event.key === 'End' ? TABS.length - 1 : (idx + (event.key === 'ArrowRight' ? 1 : -1) + TABS.length) % TABS.length;
     selectTab(TABS[nextIdx].id);
     bar.querySelector('[data-dvr-tab="' + TABS[nextIdx].id + '"]')?.focus();
    }
   };
   bar.append(btn);
  }
 }

 function populateFilter() {
  const wrap = $('dvr-filter-wrap');
  const select = $('dvr-filter');
  if (!select || !wrap) return;
  const previous = select.value;
  let choices = [['all', 'All']];
  if (activeTab === 'upcoming') {
   choices = [['all', 'All'], ['recording', 'Recording'], ['scheduled', 'Scheduled'], ['enabled', 'Enabled'], ['disabled', 'Disabled']];
  } else if (activeTab === 'autorec' || activeTab === 'timerec') {
   choices = [['all', 'All'], ['enabled', 'Enabled'], ['disabled', 'Disabled']];
  }
  wrap.hidden = choices.length <= 1;
  select.replaceChildren();
  for (const [value, label] of choices) {
   const o = el('option', label);
   o.value = value;
   select.append(o);
  }
  select.value = choices.some(([v]) => v === previous) ? previous : 'all';
 }

 function renderManagePanel() {
  const host = $('dvr-manage-list');
  const pager = $('dvr-manage-pager');
  const countEl = $('dvr-count');
  const statusEl = $('dvr-manage-status');
  if (!host) return;
  host.replaceChildren();
  if (pager) { pager.replaceChildren(); pager.hidden = true; }
  if (!canManage()) return;
  if (!state) {
   if (statusEl && !statusEl.textContent) statusEl.textContent = t('Loading…');
   return;
  }
  const tabMeta = TABS.find(x => x.id === activeTab) || TABS[1];
  const rowKind = tabMeta.kind;
  const query = ($('dvr-search')?.value || '').trim().toLocaleLowerCase();
  const filterVal = $('dvr-filter')?.value || 'all';
  const rows = rowsForTab(activeTab).filter(row => {
   const haystack = [
    row.disp_title,
    row.name,
    typeof row.title === 'string' ? row.title : Object.values(row.title || {}).join(' '),
    channelLabel(row, rowKind),
    row.comment,
    row.status
   ].join(' ').toLocaleLowerCase();
   if (query && !haystack.includes(query)) return false;
   if (filterVal === 'all') return true;
   if (filterVal === 'enabled') return !!row.enabled;
   if (filterVal === 'disabled') return !row.enabled;
   return row.sched_status === filterVal;
  });

  if (countEl) countEl.textContent = rows.length + (rows.length === 1 ? t(' item') : t(' items'));

  if (!rows.length) {
   host.append(el('p', 'No matching recordings or rules.', 'empty-state'));
   return;
  }

  const headerRow = el('div', undefined, 'dvr-grid-header');
  for (const col of ['Status', rowKind === 'entry' ? 'Programme' : 'Rule & Pattern', 'Channel & Profile', rowKind === 'entry' ? 'Schedule' : 'Window & Days', 'Actions']) {
   headerRow.append(el('span', col));
  }
  host.append(headerRow);

  const pages = Math.max(1, Math.ceil(rows.length / 30));
  managePage = Math.min(managePage, pages - 1);
  for (const row of rows.slice(managePage * 30, (managePage + 1) * 30)) {
   const card = el('article', undefined, 'dvr-grid-row');
   const st = statusInfo(row, rowKind);
   const statusCell = el('div', undefined, 'dvr-cell dvr-cell-status');
   statusCell.append(el('span', st.label, st.cls, true));

   const titleCell = el('div', undefined, 'dvr-cell dvr-cell-title');
   titleCell.append(el('strong', rowTitle(row, rowKind), undefined, true));
   const subLines = [];
   if (rowKind === 'autorec' && row.title) subLines.push(t('Pattern') + ': ' + row.title);
   if (rowKind === 'timerec' && row.title) subLines.push(row.title);
   if (row.comment) subLines.push(row.comment);
   if (subLines.length) titleCell.append(el('span', subLines.join(' · '), 'muted', true));

   const chCell = el('div', undefined, 'dvr-cell dvr-cell-channel');
   chCell.append(el('span', channelLabel(row, rowKind), undefined, true));
   chCell.append(el('span', profileLabel(row), 'muted', true));

   const timeCell = el('div', undefined, 'dvr-cell dvr-cell-time');
   timeCell.append(el('span', timeSummary(row, rowKind) || '—', 'muted', true));

   const actions = el('div', undefined, 'dvr-actions dvr-cell-actions');
   if (rowKind !== 'entry' || ['scheduled', 'nostate', null, undefined].includes(row.sched_status)) {
    actions.append(
     control('Edit', () => { kind = rowKind; edit(row); }),
     control(row.enabled ? 'Disable' : 'Enable', async () => {
      await request({scope: state.scope, kind: rowKind, action: 'save', uuid: row.uuid, revision: row.revision, settings: {enabled: !row.enabled}});
      await refreshAfterWrite();
     })
    );
   }
   if (rowKind === 'entry' && row.sched_status === 'recording') {
    actions.append(control('Stop recording', () => confirmAction(rowKind, row, 'stop', 'Stop this recording now?')));
   }
   if (rowKind !== 'entry' || row.sched_status !== 'recording') {
    let deleteLabel = 'Delete rule';
    let deletePrompt = 'Delete this rule and cancel its pending recordings? Existing recorded files will be kept.';
    if (rowKind === 'entry') {
     if (['scheduled', 'nostate', null, undefined].includes(row.sched_status)) {
      deleteLabel = 'Cancel recording';
      deletePrompt = 'Cancel this scheduled recording?';
     } else if (activeTab === 'removed') {
      deleteLabel = 'Delete entry';
      deletePrompt = 'Delete this removed recording entry permanently? This cannot be undone.';
     } else {
      deleteLabel = 'Delete entry and file';
      deletePrompt = 'Delete this recording entry and its file permanently? This cannot be undone.';
     }
    }
    actions.append(control(deleteLabel, () => confirmAction(rowKind, row, 'delete', deletePrompt)));
   }
   if (rowKind === 'entry' && activeTab === 'failed' && row.filesize > 0) {
    actions.append(control('Delete recorded file', () => confirmAction(rowKind, row, 'remove', 'Permanently delete this recorded file? This cannot be undone.')));
   }
   card.append(statusCell, titleCell, chCell, timeCell, actions);
   host.append(card);
  }

  if (pager && pages > 1) {
   pager.hidden = false;
   pager.append(
    control('Previous', () => { managePage = Math.max(0, managePage - 1); renderManagePanel(); }),
    el('span', (managePage + 1) + ' / ' + pages + ' · ' + rows.length, 'muted', true),
    control('Next', () => { managePage = Math.min(pages - 1, managePage + 1); renderManagePanel(); })
   );
   pager.firstChild.disabled = managePage <= 0;
   pager.lastChild.disabled = managePage >= pages - 1;
  }
 }

 async function confirmAction(rowKind, row, action, message) {
  if (!confirm(t(message))) return;
  await request({scope: state.scope, kind: rowKind, action, uuid: row.uuid, revision: row.revision});
  await refreshAfterWrite();
 }

 async function performEntryAction(row, action, message, btn) {
  if (!confirm(t(message))) return;
  if (btn) btn.disabled = true;
  try {
   source = active();
   await request({scope: state.scope, kind: 'entry', action, uuid: row.uuid, revision: row.revision});
   await refreshAfterWrite();
  } catch (e) {
   if ($('recordings-status')) $('recordings-status').textContent = e.message || String(e);
  } finally {
   if (btn) btn.disabled = false;
  }
 }

 async function refreshAfterWrite() {
  await reload();
  renderTabs();
  if (activeTab !== 'finished') renderManagePanel();
  updateLiveControls();
  onStateChange?.();
  await onReloadFinished?.();
 }

 function clockTime(epoch) {
  return new Date(epoch * 1000).toLocaleTimeString(globalThis.TaoI18n?.language || 'en-GB', {timeZone: globalThis.TaoTimezone?.current?.() || 'Asia/Hong_Kong', hour: '2-digit', minute: '2-digit', hour12: false});
 }

 function activeRecordingForChannel(channelId) {
  if (!state || source !== active() || !channelId) return null;
  return state.entry?.find(r => r.channel === channelId && r.sched_status === 'recording') || null;
 }

 function matchEventStatus(entries, channelId, event, nowSec = Date.now() / 1000) {
  if (!Array.isArray(entries) || !channelId || !event) return null;
  const eventId = event.eventId != null ? Number(event.eventId) : NaN;
  const eStart = Number(event.start);
  const eStop = Number(event.stop);
  const hasEventRange = Number.isFinite(eStart) && Number.isFinite(eStop) && eStop > eStart;
  let matchedScheduled = false;
  for (const r of entries) {
   if (!r || r.channel !== channelId) continue;
   const isRec = r.sched_status === 'recording';
   const isSched = r.enabled !== false && (r.sched_status === 'scheduled' || r.sched_status === 'nostate');
   if (!isRec && !isSched) continue;
   const rBroadcast = r.broadcast != null ? Number(r.broadcast) : NaN;
   if (Number.isFinite(eventId) && eventId > 0 && Number.isFinite(rBroadcast) && rBroadcast > 0 && rBroadcast === eventId) {
    if (isRec) return 'recording';
    matchedScheduled = true;
    continue;
   }
   const rStart = Number(r.start);
   const rStop = Number(r.stop);
   if (hasEventRange && Number.isFinite(rStart) && Number.isFinite(rStop) && rStop > rStart) {
    const overlap = Math.min(eStop, rStop) - Math.max(eStart, rStart);
    if (overlap <= 0) continue;
    const minDur = Math.min(eStop - eStart, rStop - rStart);
    if (isRec) {
     if (eStart <= nowSec + 300 && eStop >= nowSec - 60 && (overlap >= 60 || overlap >= minDur * 0.5)) return 'recording';
     if (eStart > nowSec + 300 && overlap >= minDur * 0.5) matchedScheduled = true;
    } else if (overlap >= minDur * 0.5) {
     matchedScheduled = true;
    }
   }
  }
  return matchedScheduled ? 'scheduled' : null;
 }

 function matchChannelRecording(entries, channelId) {
  if (!Array.isArray(entries) || !channelId) return null;
  return entries.some(r => r && r.channel === channelId && r.sched_status === 'recording') ? 'recording' : null;
 }

 function hasLoadedState() {
  return Boolean(canManage() && state && source === active() && Array.isArray(state.entry));
 }

 function statusForEvent(channelId, event, nowSec = Date.now() / 1000) {
  if (hasLoadedState()) return matchEventStatus(state.entry, channelId, event, nowSec);
  if (event?.dvrState === 'recording') return 'recording';
  if (event?.dvrState === 'scheduled') return 'scheduled';
  return null;
 }

 function statusForChannel(channelId, liveEvent) {
  if (hasLoadedState()) return matchChannelRecording(state.entry, channelId);
  return liveEvent?.dvrState === 'recording' ? 'recording' : null;
 }

 function updateLiveControls() {
  const instantBtn = $('live-instant-record');
  const programBtn = $('live-record-program');
  if (!instantBtn || !programBtn) return;
  const ctx = getLiveContext?.();
  const channel = ctx?.channel;
  const show = canManage() && !!channel && !channel.recording;
  instantBtn.hidden = !show;
  programBtn.hidden = !show;
  if (!show) {
   instantBtn.classList?.remove('live-rec-active');
   return;
  }
  const activeRec = activeRecordingForChannel(channel.id);
  const mins = dvrSettings.settings?.instant_record_minutes || 30;
  if (activeRec) {
   instantBtn.textContent = t('■ Stop recording');
   instantBtn.classList?.add('live-rec-active');
   instantBtn.disabled = liveBusy;
   instantBtn.onclick = () => stopChannelRecording(channel);
   programBtn.textContent = t('● Record program');
   programBtn.disabled = true;
   programBtn.title = t('This channel is already being recorded.');
   programBtn.onclick = null;
  } else {
   instantBtn.textContent = t('● Instant record') + ' (' + mins + 'm)';
   instantBtn.classList?.remove('live-rec-active');
   instantBtn.disabled = liveBusy;
   instantBtn.onclick = () => instantRecord(channel, getLiveContext?.()?.event);
   const currentEvent = ctx?.event;
   const hasProgram = !!(currentEvent && currentEvent.stop > Math.floor(Date.now() / 1000));
   programBtn.textContent = t('● Record program');
   programBtn.disabled = liveBusy || !hasProgram;
   programBtn.title = hasProgram ? '' : t('No current EPG programme on this channel.');
   programBtn.onclick = hasProgram ? () => recordProgram(channel, currentEvent) : null;
  }
 }

 async function loadSettings() {
  const data = await api('/api/recordings/settings', undefined, 10000);
  dvrSettings = data;
  settingsLoaded = true;
  updateLiveControls();
  return data;
 }

 async function openSettings() {
  window.closeNavigation?.();
  const dlg = $('dvr-settings-dialog');
  if (!dlg) return;
  const fieldsBox = $('dvr-settings-fields');
  const saveBtn = $('save-dvr-settings');
  const msgEl = $('dvr-settings-message');
  const inputEl = $('dvr-instant-minutes');
  const scopeEl = $('dvr-settings-scope');
  if (fieldsBox) fieldsBox.disabled = true;
  if (saveBtn) saveBtn.hidden = true;
  if (msgEl) msgEl.textContent = t('Loading…');
  if (!dlg.open) dlg.showModal();
  try {
   const data = await loadSettings();
   if (inputEl) inputEl.value = String(data.settings.instant_record_minutes);
   if (fieldsBox) fieldsBox.disabled = !data.can_edit;
   if (saveBtn) {
    saveBtn.hidden = !data.can_edit;
    saveBtn.disabled = !data.can_edit;
   }
   if (scopeEl) {
    scopeEl.textContent = data.can_edit
     ? t('Server-wide default for live Instant record.')
     : t('Server-wide default for live Instant record.') + ' · ' + t('Read-only');
   }
   if (msgEl) msgEl.textContent = '';
  } catch (e) {
   if (msgEl) msgEl.textContent = e.message || String(e);
  }
 }

 async function saveSettingsForm(event) {
  event.preventDefault();
  const inputEl = $('dvr-instant-minutes');
  const saveBtn = $('save-dvr-settings');
  const msgEl = $('dvr-settings-message');
  const dlg = $('dvr-settings-dialog');
  if (!inputEl || !dvrSettings?.can_edit) return;
  const minutes = Number(inputEl.value);
  if (!Number.isInteger(minutes) || minutes < 1 || minutes > 1440) {
   if (msgEl) msgEl.textContent = t('Default instant record time must be between 1 and 1440 whole minutes.');
   return;
  }
  if (saveBtn) saveBtn.disabled = true;
  if (msgEl) msgEl.textContent = '';
  try {
   dvrSettings = await api('/api/recordings/settings', {revision: dvrSettings.revision, settings: {instant_record_minutes: minutes}}, 10000);
   settingsLoaded = true;
   updateLiveControls();
   if (dlg?.open) dlg.close();
  } catch (e) {
   if (e.status === 409) {
    try {
     const latest = await loadSettings();
     inputEl.value = String(latest.settings.instant_record_minutes);
     if (msgEl) msgEl.textContent = t('Recording settings changed. Latest values loaded; review them and save again.');
    } catch {
     if (msgEl) msgEl.textContent = e.message || String(e);
    }
   } else if (msgEl) {
    msgEl.textContent = e.message || String(e);
   }
  } finally {
   if (saveBtn) saveBtn.disabled = !dvrSettings?.can_edit;
  }
 }

 async function instantRecord(channel, currentEvent) {
  if (!canManage() || !channel || channel.recording || liveBusy) return;
  liveBusy = true;
  updateLiveControls();
  const ctx = getLiveContext?.();
  const expected = active();
  try {
   if (!settingsLoaded) await loadSettings().catch(() => {});
   source = expected;
   await reload();
   if (active() !== expected) throw Error(t('Account or TVH changed. Close and reopen recording management.'));
   if (activeRecordingForChannel(channel.id)) {
    ctx?.notify?.(t('This channel is already being recorded.'));
    return;
   }
   if (!state.channels.some(c => c.id === channel.id)) throw Error(t('This channel is no longer available.'));
   if (!state.profiles.length) throw Error(t('No recording profile is available in Tvheadend.'));
   const mins = dvrSettings.settings?.instant_record_minutes || 30;
   const now = Math.floor(Date.now() / 1000);
   const stop = now + mins * 60;
   const title = currentEvent?.title ? currentEvent.title : channel.name + ' (' + t('Instant record') + ')';
   await request({
    scope: state.scope,
    kind: 'entry',
    action: 'save',
    settings: {
     enabled: true,
     channel: channel.id,
     config_name: defaultProfileUuid(),
     title: {eng: title},
     start: now,
     stop,
     start_extra: 0,
     stop_extra: 0,
     pri: 6,
     comment: 'Instant record'
    }
   });
   await reload();
   renderTabs();
   if (activeTab !== 'finished') renderManagePanel();
   onStateChange?.();
   ctx?.notify?.(taoFormat('Instant recording started ({minutes} min · until {endTime}).', {minutes: mins, endTime: clockTime(stop)}));
  } catch (e) {
   ctx?.notify?.(e.message || String(e));
   throw e;
  } finally {
   liveBusy = false;
   updateLiveControls();
  }
 }

 async function recordProgram(channel, currentEvent) {
  if (!canManage() || !channel || channel.recording || liveBusy) return;
  const now = Math.floor(Date.now() / 1000);
  if (!currentEvent || currentEvent.stop <= now) {
   const err = Error(t('No current EPG programme on this channel.'));
   getLiveContext?.()?.notify?.(err.message);
   throw err;
  }
  liveBusy = true;
  updateLiveControls();
  const ctx = getLiveContext?.();
  const expected = active();
  try {
   source = expected;
   await reload();
   if (active() !== expected) throw Error(t('Account or TVH changed. Close and reopen recording management.'));
   if (activeRecordingForChannel(channel.id)) {
    ctx?.notify?.(t('This channel is already being recorded.'));
    return;
   }
   if (!state.channels.some(c => c.id === channel.id)) throw Error(t('This channel is no longer available.'));
   if (!state.profiles.length) throw Error(t('No recording profile is available in Tvheadend.'));
   const title = currentEvent.title || channel.name;
   await request({
    scope: state.scope,
    kind: 'entry',
    action: 'save',
    settings: {
     enabled: true,
     channel: channel.id,
     config_name: defaultProfileUuid(),
     title: {eng: title},
     start: Math.floor(currentEvent.start),
     stop: Math.floor(currentEvent.stop),
     start_extra: -1,
     stop_extra: -1,
     pri: 6,
     comment: ''
    }
   });
   await reload();
   renderTabs();
   if (activeTab !== 'finished') renderManagePanel();
   onStateChange?.();
   ctx?.notify?.(taoFormat('Recording programme: {title} (until {endTime}).', {title, endTime: clockTime(currentEvent.stop)}));
  } catch (e) {
   ctx?.notify?.(e.message || String(e));
   throw e;
  } finally {
   liveBusy = false;
   updateLiveControls();
  }
 }

 async function stopChannelRecording(channel) {
  if (!canManage() || !channel || channel.recording || liveBusy) return;
  if (!confirm(t('Stop this recording now?'))) return;
  liveBusy = true;
  updateLiveControls();
  const ctx = getLiveContext?.();
  const expected = active();
  try {
   source = expected;
   await reload();
   if (active() !== expected) throw Error(t('Account or TVH changed. Close and reopen recording management.'));
   const activeRec = activeRecordingForChannel(channel.id);
   if (!activeRec) {
    ctx?.notify?.(t('This recording is not running.'));
    return;
   }
   await request({scope: state.scope, kind: 'entry', action: 'stop', uuid: activeRec.uuid, revision: activeRec.revision});
   await reload();
   renderTabs();
   if (activeTab !== 'finished') renderManagePanel();
   onStateChange?.();
   ctx?.notify?.(t('Recording stopped.'));
  } catch (e) {
   ctx?.notify?.(e.message || String(e));
   throw e;
  } finally {
   liveBusy = false;
   updateLiveControls();
  }
 }

 function onLiveChannelChange(channel) {
  updateLiveControls();
  if (!canManage() || !channel || channel.recording) return;
  if (!settingsLoaded) loadSettings().catch(() => {});
  sync(false).catch(() => {});
 }

 function selectTab(tabId) {
  if (!TABS.some(x => x.id === tabId)) tabId = 'finished';
  if (tabId !== 'finished' && !canManage()) tabId = 'finished';
  activeTab = tabId;
  managePage = 0;
  const finishedPanel = $('dvr-panel-finished');
  const managePanel = $('dvr-panel-manage');
  if (finishedPanel) finishedPanel.hidden = tabId !== 'finished';
  if (managePanel) managePanel.hidden = tabId === 'finished';
  updateAddButton();
  renderTabs();
  if (tabId !== 'finished') {
   populateFilter();
   if (!state && canManage()) sync(false);
   else renderManagePanel();
  }
 }

 function modalHeader(title) {
  dialog.replaceChildren();
  const h = el('div', undefined, 'section-heading');
  h.append(el('h2', title), control('Close', () => dialog.close()));
  status = el('p', '', 'form-message');
  status.setAttribute('role', 'status');
  status.tabIndex = -1;
  dialog.append(h, status);
 }

 function localDate(epoch) {
  const d = new Date(epoch * 1000);
  return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 19);
 }

 function clock(minutes) {
  return minutes < 0 ? '' : String(Math.floor(minutes / 60)).padStart(2, '0') + ':' + String(minutes % 60).padStart(2, '0');
 }

 function normalizeChannelQuery(value) {
  const raw = String(value ?? '').normalize('NFKC').trim().toLocaleLowerCase();
  return globalThis.TaoZhVariants?.foldZh ? globalThis.TaoZhVariants.foldZh(raw) : raw;
 }

 function stripLeadingZeros(value) {
  return /^\d+$/.test(value) ? (value.replace(/^0+/, '') || '0') : value;
 }

 function filterChannelOptions(items, rawQuery) {
  const q = normalizeChannelQuery(rawQuery);
  if (!q) return items;
  const qIsDigits = /^\d+$/.test(q);
  const qStripped = stripLeadingZeros(q);
  const tokens = q.split(/\s+/).filter(Boolean);
  const matches = [];
  for (let index = 0; index < items.length; index++) {
   const item = items[index];
   const numNorm = normalizeChannelQuery(item.number);
   const numStripped = numNorm ? stripLeadingZeros(numNorm) : '';
   const nameNorm = normalizeChannelQuery(item.name);
   const labelNorm = normalizeChannelQuery(item.label);
   const ok = tokens.every(tok =>
    (numNorm && numNorm.includes(tok)) ||
    (numNorm && /^\d+$/.test(tok) && numStripped.includes(stripLeadingZeros(tok))) ||
    nameNorm.includes(tok) ||
    labelNorm.includes(tok)
   );
   if (!ok) continue;
   let rank = 3;
   if (numNorm && (numNorm === q || (qIsDigits && numStripped === qStripped))) rank = 0;
   else if (numNorm && (numNorm.startsWith(q) || (qIsDigits && numStripped.startsWith(qStripped)))) rank = 1;
   else if (nameNorm.startsWith(q)) rank = 2;
   matches.push({item, rank, index});
  }
  matches.sort((a, b) => (a.rank - b.rank) || (a.index - b.index));
  return matches.map(m => m.item);
 }

 function buildChannelPicker(select, items) {
  select.hidden = true;
  select.tabIndex = -1;
  select.setAttribute('aria-hidden', 'true');
  const picker = el('div', undefined, 'dvr-channel-picker');
  const trigger = el('button', undefined, 'dvr-channel-trigger');
  trigger.type = 'button';
  trigger.id = 'dvr-channel-trigger';
  trigger.setAttribute('aria-haspopup', 'listbox');
  trigger.setAttribute('aria-expanded', 'false');
  trigger.setAttribute('aria-controls', 'dvr-channel-listbox');
  const triggerText = el('span', '', 'dvr-channel-trigger-text', true);
  const caret = el('span', '▾', 'dvr-channel-caret', true);
  caret.setAttribute('aria-hidden', 'true');
  trigger.append(triggerText, caret);

  const menu = el('div', undefined, 'dvr-channel-menu');
  menu.hidden = true;
  const search = el('input', undefined, 'dvr-channel-search');
  search.id = 'dvr-channel-search';
  search.type = 'search';
  search.autocomplete = 'off';
  const searchLabel = t('Search by channel number or name');
  search.placeholder = searchLabel;
  search.setAttribute('aria-label', searchLabel);
  const listbox = el('div', undefined, 'dvr-channel-options');
  listbox.id = 'dvr-channel-listbox';
  listbox.setAttribute('role', 'listbox');
  menu.append(search, listbox);
  picker.append(select, trigger, menu);

  let filtered = items.slice();
  let activeIndex = 0;

  function syncTrigger() {
   const current = items.find(item => item.value === String(select.value)) || items[0];
   triggerText.textContent = current ? current.label : '';
  }

  function updateActiveOption(scroll = false) {
   const children = listbox.children || [];
   for (let i = 0; i < children.length; i++) {
    const child = children[i];
    if (child.getAttribute?.('role') === 'option') {
     child.classList.toggle('active', i === activeIndex);
     if (i === activeIndex && scroll) child.scrollIntoView?.({block: 'nearest'});
    }
   }
  }

  function renderOptions() {
   listbox.replaceChildren();
   if (!filtered.length) {
    listbox.append(el('div', 'No matching channels.', 'dvr-channel-empty'));
    return;
   }
   activeIndex = Math.max(0, Math.min(activeIndex, filtered.length - 1));
   for (let i = 0; i < filtered.length; i++) {
    const item = filtered[i];
    const opt = el('button', item.label, 'dvr-channel-option', true);
    opt.type = 'button';
    opt.setAttribute('role', 'option');
    opt.dataset.value = item.value;
    opt.setAttribute('aria-selected', String(item.value === String(select.value)));
    opt.classList.toggle('active', i === activeIndex);
    opt.onclick = event => {
     event?.stopPropagation?.();
     selectValue(item.value, true);
    };
    listbox.append(opt);
   }
  }

  function closeMenu(returnFocus = false) {
   menu.hidden = true;
   trigger.setAttribute('aria-expanded', 'false');
   if (returnFocus) trigger.focus();
  }

  function openMenu() {
   menu.hidden = false;
   trigger.setAttribute('aria-expanded', 'true');
   search.value = '';
   filtered = items.slice();
   const selectedIdx = filtered.findIndex(item => item.value === String(select.value));
   activeIndex = selectedIdx >= 0 ? selectedIdx : 0;
   renderOptions();
   updateActiveOption(true);
   search.focus();
  }

  function selectValue(value, close = true) {
   select.value = String(value);
   syncTrigger();
   const children = listbox.children || [];
   for (let i = 0; i < children.length; i++) {
    const child = children[i];
    if (child.getAttribute?.('role') === 'option') {
     child.setAttribute('aria-selected', String(child.dataset.value === String(select.value)));
    }
   }
   if (close) closeMenu(true);
  }

  select.onchange = syncTrigger;
  picker.onclick = event => { event?.stopPropagation?.(); };
  trigger.onclick = event => {
   event?.stopPropagation?.();
   if (menu.hidden) openMenu();
   else closeMenu(false);
  };
  trigger.onkeydown = event => {
   if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(event.key)) {
    event.preventDefault();
    openMenu();
   }
  };
  search.oninput = () => {
   const q = normalizeChannelQuery(search.value);
   filtered = filterChannelOptions(items, search.value);
   if (q) activeIndex = 0;
   else {
    const selectedIdx = filtered.findIndex(item => item.value === String(select.value));
    activeIndex = selectedIdx >= 0 ? selectedIdx : 0;
   }
   renderOptions();
  };
  search.onkeydown = event => {
   if (event.key === 'ArrowDown') {
    event.preventDefault();
    if (!filtered.length) return;
    activeIndex = (activeIndex + 1) % filtered.length;
    updateActiveOption(true);
   } else if (event.key === 'ArrowUp') {
    event.preventDefault();
    if (!filtered.length) return;
    activeIndex = (activeIndex - 1 + filtered.length) % filtered.length;
    updateActiveOption(true);
   } else if (event.key === 'Enter') {
    event.preventDefault();
    if (filtered[activeIndex]) selectValue(filtered[activeIndex].value, true);
   } else if (event.key === 'Escape') {
    event.preventDefault();
    event.stopPropagation?.();
    closeMenu(true);
   }
  };

  closeChannelMenu = target => {
   if (menu.hidden) return;
   if (target && typeof picker.contains === 'function' && picker.contains(target)) return;
   closeMenu(false);
  };
  syncTrigger();
  return picker;
 }

 function edit(row, seed = {}) {
  assertSource();
  closeChannelMenu?.();
  closeChannelMenu = null;
  if (!dialog.open) dialog.showModal();
  const now = Math.floor(Date.now() / 1000);
  const tzApi = globalThis.TaoTimezone || null;
  const serverTz = state.server_timezone || tzApi?.serverTimezone?.() || 'Asia/Hong_Kong';
  let modalTz = tzApi?.current?.() || 'Asia/Hong_Kong';
  const values = {
   enabled: true, title: kind === 'entry' ? {eng: ''} : '', channel: state.channels[0]?.id || '',
   config_name: defaultProfileUuid(), name: '', comment: '',
   start: kind === 'entry' ? now + 300 : kind === 'autorec' ? -1 : 1200,
   stop: kind === 'entry' ? now + 3900 : 1260, start_window: -1, weekdays: [1, 2, 3, 4, 5, 6, 7],
   minduration: 0, maxduration: 0, fulltext: false, record: 15, start_extra: -1, stop_extra: -1,
   pri: 6, maxcount: 0, maxsched: 0, ...row, ...seed
  };
  if (!values.config_name) values.config_name = defaultProfileUuid();
  if (kind !== 'entry' && row && tzApi?.convertRuleClock && modalTz !== serverTz) {
   const conv = tzApi.convertRuleClock(values.start, values.stop, values.start_window, values.weekdays, serverTz, modalTz);
   values.start = conv.start;
   values.stop = conv.stop;
   values.start_window = conv.start_window;
   values.weekdays = conv.weekdays;
  }
  modalHeader(kind === 'autorec' ? 'Autorec settings' : kind === 'timerec' ? 'Time Record settings' : 'Recording settings');
  const form = el('form', undefined, 'dvr-form');
  form.append(el('p', kind === 'entry' ? 'Start and end use the selected timezone (auto DST).' : taoFormat('Rule times use the selected timezone and are converted automatically to the Tvheadend server timezone ({serverTz}) with DST.', {serverTz}), 'field-hint'));
  if (kind === 'autorec') {
   form.append(el('p', 'The title is a regular expression. EPG titles start as an exact match; you can edit the rule before saving. Leave time limits empty for any time.', 'field-hint'));
  }
  const inputs = {};
  let tzSelect = null;
  const tzPreview = tzApi ? el('p', '', 'dvr-tz-preview', true) : null;
  const keys = ['enabled', ...(kind !== 'entry' ? ['name'] : []), 'title', 'channel', 'config_name', ...(tzApi ? ['timezone'] : []), 'start', ...(kind === 'autorec' ? ['start_window', 'minduration', 'maxduration', 'fulltext', 'record', 'maxcount', 'maxsched'] : ['stop']), ...(kind === 'timerec' ? [] : ['start_extra', 'stop_extra']), 'pri', 'comment'];
  for (const key of keys) {
   if (key === 'timezone') {
    const field = el('div', undefined, 'dvr-field dvr-tz-field');
    const label = el('label', 'Timezone');
    label.htmlFor = 'dvr-timezone-trigger';
    tzSelect = el('select');
    tzSelect.id = 'dvr-timezone';
    const items = tzApi.listItems(false);
    const picker = tzApi.buildPicker(tzSelect, items, {
     triggerId: 'dvr-timezone-trigger',
     onChange: nextTz => {
      const prevTz = modalTz;
      if (nextTz === prevTz) return;
      if (kind === 'entry') {
       for (const f of ['start', 'stop']) {
        const inp = inputs[f];
        if (!inp || !inp.value) continue;
        const [dPart, cPart] = inp.value.split('T');
        const ep = tzApi.zonedEpoch(dPart, cPart || '00:00:00', prevTz);
        if (Number.isFinite(ep)) inp.value = tzApi.formatDateTimeLocal(ep, nextTz);
       }
      } else {
       const parseClock = inp => {
        if (!inp || !inp.value) return -1;
        const [h, m] = inp.value.split(':').map(Number);
        return h * 60 + m;
       };
       const curDays = days.filter(i => i.checked).map(i => Number(i.value));
       const conv = tzApi.convertRuleClock(parseClock(inputs.start), parseClock(inputs.stop), parseClock(inputs.start_window), curDays, prevTz, nextTz);
       if (inputs.start) inputs.start.value = clock(conv.start);
       if (inputs.stop) inputs.stop.value = clock(conv.stop);
       if (inputs.start_window) inputs.start_window.value = clock(conv.start_window);
       if (Array.isArray(conv.weekdays)) {
        for (const cb of days) cb.checked = conv.weekdays.includes(Number(cb.value));
       }
      }
      modalTz = nextTz;
      updateTzPreview();
     }
    });
    tzSelect.value = items.some(i => i.value === modalTz) ? modalTz : serverTz;
    modalTz = tzSelect.value;
    picker.sync();
    field.append(label, picker.element);
    form.append(field);
    if (tzPreview) form.append(tzPreview);
    continue;
   }
   if (key === 'channel') {
    const field = el('div', undefined, 'dvr-field dvr-channel-field');
    const label = el('label', fields[key]);
    label.htmlFor = 'dvr-channel-trigger';
    const input = el('select');
    input.id = 'dvr-channel';
    input.name = key;
    const channelItems = state.channels.map(c => ({
     value: String(c.id),
     number: String(c.number ?? ''),
     name: String(c.name ?? ''),
     label: String(c.number || '') + ' · ' + c.name,
     raw: true
    }));
    if (kind === 'autorec' && state.all_channels) {
     channelItems.unshift({value: '', number: '', name: t('All channels'), label: t('All channels'), raw: false});
    }
    for (const item of channelItems) {
     const o = el('option', item.label, undefined, item.raw);
     o.value = item.value;
     input.append(o);
    }
    if (!channelItems.some(item => item.value === String(values[key]))) {
     const fallback = {value: String(values[key]), number: '', name: t('Current setting'), label: t('Current setting'), raw: false};
     channelItems.push(fallback);
     const o = el('option', fallback.label, undefined, false);
     o.value = fallback.value;
     input.append(o);
    }
    input.value = String(values[key]);
    inputs[key] = input;
    field.append(label, buildChannelPicker(input, channelItems));
    form.append(field);
    continue;
   }
   const label = el('label', fields[key]);
   const input = ['config_name', 'pri', 'record'].includes(key) ? el('select') : el('input');
   input.id = 'dvr-' + key;
   if (input.tagName === 'SELECT') {
    const options = key === 'config_name'
     ? state.profiles.map(p => [p.uuid, p.name])
     : key === 'record'
      ? [[15, 'Use profile default'], [0, 'Record all'], [1, 'Different episode number'], [2, 'Different subtitle'], [3, 'Different description'], [12, 'Once per month'], [4, 'Once per week'], [5, 'Once per day']]
      : [[6, 'Use profile default'], [0, 'Important'], [1, 'High'], [2, 'Normal'], [3, 'Low'], [4, 'Unimportant']];
    for (const [value, text] of options) {
     const o = el('option', text, undefined, key !== 'pri' && key !== 'record' && value !== '');
     o.value = value;
     input.append(o);
    }
    if (!options.some(([value]) => String(value) === String(values[key]))) {
     const o = el('option', 'Current setting');
     o.value = values[key];
     input.append(o);
    }
    input.value = String(values[key]);
   } else if (['enabled', 'fulltext'].includes(key)) {
    input.type = 'checkbox';
    input.checked = !!values[key];
   } else if (['start', 'stop', 'start_window'].includes(key)) {
    input.type = kind === 'entry' ? 'datetime-local' : 'time';
    input.value = kind === 'entry' ? (tzApi?.formatDateTimeLocal ? tzApi.formatDateTimeLocal(values[key], modalTz) : localDate(values[key])) : clock(values[key]);
    input.required = kind !== 'autorec';
    if (kind === 'entry') input.step = 1;
   } else {
    input.type = ['minduration', 'maxduration', 'maxcount', 'maxsched', 'start_extra', 'stop_extra'].includes(key) ? 'number' : 'text';
    input.value = key === 'title' && kind === 'entry' ? (values.disp_title || Object.values(values.title || {})[0] || '') : values[key];
    if (input.type === 'number') {
     input.min = ['start_extra', 'stop_extra'].includes(key) ? -1 : 0;
     input.max = ['start_extra', 'stop_extra'].includes(key) ? 1440 : 604800;
    } else {
     input.maxLength = key === 'title' ? 512 : 1024;
    }
   }
   if (key === 'title') input.required = !row;
   input.name = key;
   label.htmlFor = input.id;
   label.append(input);
   inputs[key] = input;
   form.append(label);
  }
  const days = [];
  if (kind !== 'entry') {
   const group = el('fieldset', undefined, 'dvr-weekdays');
   group.append(el('legend', 'Days of the week'));
   for (const [i, name] of ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].entries()) {
    const label = el('label', name);
    const input = el('input');
    input.type = 'checkbox';
    input.value = i + 1;
    input.checked = values.weekdays.includes(i + 1);
    label.append(input);
    group.append(label);
    days.push(input);
   }
   form.append(group);
  }
  if (kind !== 'timerec') form.append(el('p', 'Padding -1 uses the profile default. Zero duration/count limits use Tvheadend defaults.', 'field-hint'));
  function updateTzPreview() {
   if (!tzPreview || !tzApi) return;
   if (kind === 'entry') {
    const [dPart, cPart] = (inputs.start?.value || '').split('T');
    const ep = dPart ? tzApi.zonedEpoch(dPart, cPart || '00:00:00', modalTz) : Date.now() / 1000;
    const ref = Number.isFinite(ep) ? ep : Date.now() / 1000;
    tzPreview.textContent = taoFormat('Scheduled UTC offset: {tz} ({offset})', {tz: modalTz, offset: tzApi.formatOffset(tzApi.offsetMinutes(ref, modalTz))});
   } else {
    const parseClock = inp => {
     if (!inp || !inp.value) return -1;
     const [h, m] = inp.value.split(':').map(Number);
     return h * 60 + m;
    };
    const conv = tzApi.convertRuleClock(parseClock(inputs.start), parseClock(inputs.stop), parseClock(inputs.start_window), days.filter(i => i.checked).map(i => Number(i.value)), modalTz, serverTz);
    const parts = [];
    if (conv.start >= 0) parts.push(clock(conv.start));
    if (conv.stop >= 0) parts.push('– ' + clock(conv.stop));
    if (conv.start_window >= 0) parts.push('(≤ ' + clock(conv.start_window) + ')');
    tzPreview.textContent = taoFormat('Saved as Tvheadend server time ({serverTz}): {summary}', {serverTz, summary: parts.join(' ') || t('Any')});
   }
  }
  if (tzApi) {
   for (const k of ['start', 'stop', 'start_window']) {
    if (inputs[k]) inputs[k].onchange = updateTzPreview;
   }
   for (const cb of days) cb.onchange = updateTzPreview;
   updateTzPreview();
  }
  const save = el('button', 'Save', 'primary');
  save.type = 'submit';
  const actions = el('div', undefined, 'form-actions');
  actions.append(control('Cancel', () => dialog.close()), save);
  form.append(actions);
  form.onsubmit = async event => {
   event.preventDefault();
   save.disabled = true;
   status.textContent = '';
   try {
    const settings = {};
    let startLocal = '', stopLocal = '';
    for (const [key, input] of Object.entries(inputs)) {
     let value = input.type === 'checkbox' ? input.checked : input.type === 'number' || ['pri', 'record'].includes(key) ? Number(input.value) : input.value;
     if (input.type === 'datetime-local') {
      if (key === 'start') startLocal = value;
      if (key === 'stop') stopLocal = value;
      if (tzApi?.zonedEpoch) {
       const [dPart, cPart] = String(value || '').split('T');
       value = tzApi.zonedEpoch(dPart, cPart || '00:00:00', modalTz);
      } else {
       value = Math.floor(new Date(value).getTime() / 1000);
      }
     }
     if (input.type === 'time') {
      const [h, m] = input.value.split(':').map(Number);
      value = input.value ? h * 60 + m : -1;
     }
     if (key === 'title' && kind === 'entry') {
      value = Object.fromEntries([...new Set([...Object.keys(row?.title || {}), 'eng'])].map(language => [language, value]));
     }
     settings[key] = value;
    }
    if (kind !== 'entry') settings.weekdays = days.filter(i => i.checked).map(i => Number(i.value));
    const payload = {scope: state.scope, kind, action: 'save', uuid: row?.uuid, revision: row?.revision, settings};
    if (tzApi) {
     payload.timezone = modalTz;
     if (kind === 'entry') {
      if (startLocal) payload.start_local = startLocal;
      if (stopLocal) payload.stop_local = stopLocal;
     }
    }
    await request(payload);
    dialog.close();
    await refreshAfterWrite();
   } catch (e) {
    notice(e);
   } finally {
    save.disabled = false;
   }
  };
  dialog.append(form);
  inputs.title.focus();
 }

 async function sync(force = true) {
  if (!canManage()) return null;
  if (state && !force && source === active()) {
   renderTabs();
   if (activeTab !== 'finished') renderManagePanel();
   return state;
  }
  const token = ++syncSeq;
  const expected = active();
  if ($('dvr-manage-status')) $('dvr-manage-status').textContent = t('Loading…');
  try {
   const data = await reload();
   if (token !== syncSeq || active() !== expected) return null;
   if ($('dvr-manage-status')) $('dvr-manage-status').textContent = '';
   renderTabs();
   if (activeTab !== 'finished') renderManagePanel();
   updateLiveControls();
   onStateChange?.();
   return data;
  } catch (e) {
   if (token === syncSeq && $('dvr-manage-status')) $('dvr-manage-status').textContent = e.message || String(e);
   throw e;
  }
 }

 async function openAddModal() {
  if (!canManage()) return;
  const expected = active();
  const previousSource = source;
  kind = activeTab === 'autorec' ? 'autorec' : activeTab === 'timerec' ? 'timerec' : 'entry';
  source = expected;
  const token = ++serial;
  modalHeader(kind === 'autorec' ? 'Autorec settings' : kind === 'timerec' ? 'Time Record settings' : 'Recording settings');
  if (!dialog.open) dialog.showModal();
  status.textContent = t('Loading…');
  try {
   if (!state || previousSource !== expected) await reload();
   if (token !== serial || active() !== expected) return;
   edit(null);
  } catch (e) {
   if (token === serial) notice(e);
  }
 }

 function access() {
  const user = getIdentity?.();
  const manage = canManage();
  const guestNote = $('dvr-guest-note');
  if (guestNote) guestNote.hidden = manage || !user || !!user.username;
  const settingsBtn = $('recordings-dvr-settings');
  if (settingsBtn) settingsBtn.hidden = !manage;
  if (!manage) {
   state = null;
   if (dialog?.open) dialog.close();
   selectTab('finished');
  } else {
   selectTab(activeTab);
  }
  updateLiveControls();
 }

 function mount(options) {
  api = options.api;
  getIdentity = options.identity;
  onReloadFinished = options.onReloadFinished;
  onStateChange = options.onStateChange;
  getLiveContext = options.getLiveContext;
  if (!mounted) {
   mounted = true;
   dialog = el('dialog', undefined, 'dvr-manager');
   dialog.id = 'dvr-manager';
   dialog.setAttribute('aria-label', t('Recording management'));
   dialog.addEventListener('close', () => { ++serial; closeChannelMenu?.(); closeChannelMenu = null; });
   dialog.onclick = event => { closeChannelMenu?.(event?.target); };
   document.body.append(dialog);
   const addBtn = $('dvr-add-primary');
   if (addBtn) addBtn.onclick = openAddModal;
   const searchInput = $('dvr-search');
   if (searchInput) searchInput.oninput = () => { managePage = 0; renderManagePanel(); };
   const filterSelect = $('dvr-filter');
   if (filterSelect) filterSelect.onchange = () => { managePage = 0; renderManagePanel(); };
   const openSidebarSettings = $('open-dvr-settings');
   if (openSidebarSettings) openSidebarSettings.onclick = openSettings;
   const openRecSettings = $('recordings-dvr-settings');
   if (openRecSettings) openRecSettings.onclick = openSettings;
   const closeSettings = $('close-dvr-settings');
   if (closeSettings) closeSettings.onclick = () => $('dvr-settings-dialog')?.close();
   const cancelSettings = $('cancel-dvr-settings');
   if (cancelSettings) cancelSettings.onclick = () => $('dvr-settings-dialog')?.close();
   const settingsForm = $('dvr-settings-form');
   if (settingsForm) settingsForm.onsubmit = saveSettingsForm;
   globalThis.TaoTimezone?.onChange?.(() => { if (activeTab !== 'finished') renderManagePanel(); });
  }
  access();
 }

 async function fromEpg(channel, event, auto) {
  if (!canManage()) return;
  const expected = active();
  source = expected;
  const token = ++serial;
  kind = auto ? 'autorec' : 'entry';
  modalHeader(auto ? 'Autorec settings' : 'Recording settings');
  if (!dialog.open) dialog.showModal();
  status.textContent = t('Loading…');
  try {
   await reload();
   if (token !== serial || !state || active() !== expected) return;
   if (!state.channels.some(c => c.id === channel.id)) throw Error(t('This channel is no longer available.'));
   edit(null, {
    channel: channel.id,
    title: auto ? '^' + String(event.title || '').replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '$' : {eng: event.title || ''},
    ...(auto ? {name: event.title || ''} : {start: event.start, stop: event.stop})
   });
  } catch (e) {
   if (token === serial) notice(e);
   throw e;
  }
 }

 return {
  mount,
  access,
  canManage,
  fromEpg,
  sync,
  selectTab,
  loadSettings,
  openSettings,
  updateLiveControls,
  onLiveChannelChange,
  instantRecord,
  recordProgram,
  stopChannelRecording,
  matchEventStatus,
  matchChannelRecording,
  statusForEvent,
  statusForChannel,
  closePage() { ++syncSeq; },
  entryFor(id) { return canManage() && state && source === active() ? state.entry?.find(r => r.uuid === id) || null : null; },
  performEntryAction
 };
})();
