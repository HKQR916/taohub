'use strict';
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm');

(async () => {
 class ClassList {
  constructor() { this.items = new Set(); }
  add(c) { this.items.add(c); }
  remove(c) { this.items.delete(c); }
  toggle(c, on) { if (on) this.items.add(c); else this.items.delete(c); }
  contains(c) { return this.items.has(c); }
 }
 class Node {
  constructor(tag, id = '') {
   this.tagName = tag.toUpperCase();
   this.id = id;
   this.children = [];
   this.type = tag === 'input' ? 'text' : '';
   this.value = '';
   this.dataset = {};
   this.attrs = {};
   this.checked = false;
   this.hidden = false;
   this.disabled = false;
   this.textContent = '';
   this.className = '';
   this.classList = new ClassList();
  }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = [...nodes]; }
  after(node) { document.body.append(node); }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k]; }
  querySelectorAll(sel) {
   const m = /^\[data-dvr-tab="([^"]+)"\]$/.exec(sel);
   const results = [];
   const walk = n => {
    if (m && n.dataset?.dvrTab === m[1]) results.push(n);
    for (const c of n.children || []) if (c && typeof c === 'object') walk(c);
   };
   walk(this);
   return results;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  focus() {}
  addEventListener(name, fn) { this[name + 'Listener'] = fn; }
  showModal() { this.open = true; }
  close() { this.open = false; this.closeListener?.(); }
  click() { return this.onclick?.(); }
 }

 function find(node, predicate) {
  if (predicate(node)) return node;
  for (const n of node.children) {
   if (n && typeof n === 'object') {
    const match = find(n, predicate);
    if (match) return match;
   }
  }
  return null;
 }

 const body = new Node('body');
 for (const [tag, id] of [
  ['p', 'recordings-status'], ['button', 'recordings-refresh'], ['button', 'recordings-dvr-settings'],
  ['button', 'dvr-add-primary'], ['button', 'open-dvr-settings'],
  ['button', 'live-instant-record'], ['button', 'live-record-program'],
  ['div', 'dvr-guest-note'], ['div', 'dvr-tab-bar'], ['div', 'dvr-panel-finished'],
  ['input', 'recordings-search'], ['span', 'recordings-count'], ['div', 'recordings-list'],
  ['div', 'recordings-pager'], ['div', 'dvr-panel-manage'], ['input', 'dvr-search'],
  ['label', 'dvr-filter-wrap'], ['select', 'dvr-filter'], ['span', 'dvr-count'],
  ['p', 'dvr-manage-status'], ['div', 'dvr-manage-list'], ['div', 'dvr-manage-pager'],
  ['input', 'watch-recordings-search'], ['span', 'watch-recording-count'], ['div', 'watch-recordings-list'],
  ['dialog', 'dvr-settings-dialog'], ['form', 'dvr-settings-form'], ['fieldset', 'dvr-settings-fields'],
  ['input', 'dvr-instant-minutes'], ['p', 'dvr-settings-message'], ['p', 'dvr-settings-scope'],
  ['button', 'save-dvr-settings'], ['button', 'close-dvr-settings'], ['button', 'cancel-dvr-settings']
 ]) {
  body.append(new Node(tag, id));
 }

 const document = {
  body,
  createElement: tag => new Node(tag),
  getElementById: id => find(body, n => n.id === id)
 };

 const channel = {id: 'a'.repeat(32), name: '<img onerror=evil>', number: 81};
 const nowSec = Math.floor(Date.now() / 1000);
 const liveEvent = {title: 'Live News', start: nowSec - 300, stop: nowSec + 1500};
 let active = 'default', user = {role: 'admin', username: 'fixture'}, writes = [], notices = [];
 let dvrSettings = {revision: 0, settings: {instant_record_minutes: 30}, can_edit: true};
 const state = {
  scope: 'fixture-scope',
  profiles: [{uuid: 'c'.repeat(32), name: 'Profile'}],
  channels: [channel],
  all_channels: true,
  entry: [
   {uuid: '1'.repeat(32), channel: channel.id, disp_title: 'Finished Show', category: 'finished', sched_status: 'completed', enabled: true, start: 1900000000, stop: 1900003600, filesize: 1048576, config_name: 'c'.repeat(32), revision: 'a'.repeat(64)},
   {uuid: '2'.repeat(32), channel: channel.id, disp_title: 'Upcoming Show', category: 'upcoming', sched_status: 'scheduled', enabled: true, start: 2000000000, stop: 2000003600, config_name: 'c'.repeat(32), revision: 'b'.repeat(64)},
   {uuid: '3'.repeat(32), channel: channel.id, disp_title: 'Failed Show', category: 'failed', sched_status: 'completedError', status: 'Time missed', failed: true, enabled: true, start: 1800000000, stop: 1800003600, filesize: 0, config_name: 'c'.repeat(32), revision: 'c'.repeat(64)},
   {uuid: '4'.repeat(32), channel: channel.id, disp_title: 'Removed Show', category: 'removed', sched_status: 'completedError', status: 'File missing', removed: true, enabled: true, start: 1700000000, stop: 1700003600, filesize: 0, config_name: 'c'.repeat(32), revision: 'd'.repeat(64)}
  ],
  autorec: [{uuid: '5'.repeat(32), name: 'Daily News', title: '^News$', channel: channel.id, enabled: true, weekdays: [1, 2, 3, 4, 5], start: -1, start_window: -1, config_name: 'c'.repeat(32), revision: 'e'.repeat(64)}],
  timerec: [{uuid: '6'.repeat(32), name: 'Morning Block', title: 'Morning', channel: channel.id, enabled: true, weekdays: [1, 2, 3, 4, 5, 6, 7], start: 480, stop: 540, config_name: 'c'.repeat(32), revision: 'f'.repeat(64)}]
 };
 const finishedPayload = {
  recordings: [{id: '1'.repeat(32), channel: channel.id, channel_name: channel.name, title: 'Finished Show', description: 'Desc', start: 1900000000, duration: 3600, size: 1048576}]
 };

 const window = {TaoServers: {key: name => name + ':' + active, url: p => p}};
 const context = {window, document, console, Date, Set, Error, confirm: () => true};
 vm.createContext(context);
 vm.runInContext(fs.readFileSync(require.resolve('../web/recordings.js'), 'utf8'), context);

 const api = async (path, body) => {
  if (path === '/api/recordings') return JSON.parse(JSON.stringify(finishedPayload));
  if (path === '/api/recordings/settings') {
   if (body) {
    dvrSettings = {revision: dvrSettings.revision + 1, settings: body.settings, can_edit: true};
   }
   return JSON.parse(JSON.stringify(dvrSettings));
  }
  if (body) writes.push(JSON.parse(JSON.stringify(body)));
  return body ? {saved: true} : JSON.parse(JSON.stringify(state));
 };

 let currentLive = null;
 const rec = window.TaoRecordings.create({api, watch: () => {}, selected: () => null});
 const dvr = window.TaoDvr;
 dvr.mount({
  api,
  identity: () => user,
  onReloadFinished: () => rec.open(false),
  onStateChange: () => rec.render(),
  getLiveContext: () => currentLive ? {channel: currentLive.channel, event: currentLive.event, notify: m => notices.push(m)} : null
 });

 assert.equal(document.getElementById('dvr-tab-bar').hidden, false);
 assert.equal(document.getElementById('dvr-add-primary').hidden, false);
 assert.equal(document.getElementById('recordings-dvr-settings').hidden, false);
 assert.equal(document.getElementById('dvr-guest-note').hidden, true);
 assert.equal(document.getElementById('dvr-panel-finished').hidden, false, 'Default first page must be Finished Recordings');
 assert.equal(document.getElementById('dvr-panel-manage').hidden, true);

 await rec.open();
 const tabs = document.getElementById('dvr-tab-bar').children;
 assert.deepEqual(tabs.map(t => t.dataset.dvrTab), ['finished', 'upcoming', 'autorec', 'timerec', 'failed', 'removed']);
 assert.equal(tabs[0].getAttribute('aria-selected'), 'true');
 assert.ok(find(document.getElementById('recordings-list'), n => n.textContent === 'Finished Show'));

 dvr.selectTab('upcoming');
 assert.equal(document.getElementById('dvr-panel-finished').hidden, true);
 assert.equal(document.getElementById('dvr-panel-manage').hidden, false);
 assert.ok(find(document.getElementById('dvr-manage-list'), n => n.textContent === 'Upcoming Show'));

 dvr.selectTab('autorec');
 assert.equal(document.getElementById('dvr-add-primary').textContent, 'Add Autorec');
 assert.ok(find(document.getElementById('dvr-manage-list'), n => n.textContent === 'Daily News'));

 dvr.selectTab('timerec');
 assert.equal(document.getElementById('dvr-add-primary').textContent, 'Add Time Record');
 assert.ok(find(document.getElementById('dvr-manage-list'), n => n.textContent === 'Morning Block'));

 dvr.selectTab('failed');
 assert.ok(find(document.getElementById('dvr-manage-list'), n => n.textContent === 'Failed Show'));

 dvr.selectTab('removed');
 assert.ok(find(document.getElementById('dvr-manage-list'), n => n.textContent === 'Removed Show'));

 dvr.selectTab('finished');
 await dvr.fromEpg(channel, {title: 'News [HD] (1)', start: 2000000000, stop: 2000003600}, true);
 assert.equal(document.getElementById('dvr-title').value, '^News \\[HD\\] \\(1\\)$');
 assert.equal(writes.length, 0, 'EPG Autorec opens an editor without creating a rule');
 document.getElementById('dvr-title').value = 'Custom.*';
 document.getElementById('dvr-name').value = 'Custom rule';
 let form = find(document.getElementById('dvr-manager'), n => n.tagName === 'FORM');
 await form.onsubmit({preventDefault() {}});
 assert.equal(writes[0].kind, 'autorec');
 assert.equal(writes[0].settings.title, 'Custom.*');
 assert.equal(writes[0].settings.config_name, 'c'.repeat(32));
 assert.equal(writes[0].settings.start, -1);
 assert.equal(writes[0].settings.record, 15);
 assert.equal(writes[0].scope, 'fixture-scope');

 await dvr.fromEpg(channel, {title: 'Single', start: 2000000000, stop: 2000003600}, false);
 form = find(document.getElementById('dvr-manager'), n => n.tagName === 'FORM');
 await form.onsubmit({preventDefault() {}});
 assert.equal(writes[1].kind, 'entry');
 assert.deepEqual(writes[1].settings.title, {eng: 'Single'});
 assert.equal(writes[1].settings.start, 2000000000);

 // Live playback: Instant record (default 30m -> updated 45m) & Record program
 currentLive = {channel, event: liveEvent};
 await dvr.loadSettings();
 assert.equal(document.getElementById('live-instant-record').hidden, false);
 assert.equal(document.getElementById('live-instant-record').textContent, '● Instant record (30m)');
 assert.equal(document.getElementById('live-record-program').hidden, false);
 assert.equal(document.getElementById('live-record-program').disabled, false);

 await dvr.openSettings();
 assert.equal(document.getElementById('dvr-instant-minutes').value, '30');
 document.getElementById('dvr-instant-minutes').value = '45';
 await document.getElementById('dvr-settings-form').onsubmit({preventDefault() {}});
 assert.equal(document.getElementById('live-instant-record').textContent, '● Instant record (45m)');

 await dvr.instantRecord(channel, liveEvent);
 assert.equal(writes[2].kind, 'entry');
 assert.equal(writes[2].settings.stop - writes[2].settings.start, 45 * 60);
 assert.equal(writes[2].settings.start_extra, 0);
 assert.equal(writes[2].settings.stop_extra, 0);
 assert.deepEqual(writes[2].settings.title, {eng: 'Live News'});

 await dvr.recordProgram(channel, liveEvent);
 assert.equal(writes[3].kind, 'entry');
 assert.equal(writes[3].settings.start, liveEvent.start);
 assert.equal(writes[3].settings.stop, liveEvent.stop);
 assert.equal(writes[3].settings.start_extra, -1);
 assert.equal(writes[3].settings.stop_extra, -1);

 // Active recording on live channel switches button to Stop recording and blocks duplicate
 state.entry.push({uuid: '7'.repeat(32), channel: channel.id, sched_status: 'recording', enabled: true, revision: '9'.repeat(64)});
 await dvr.sync(true);
 assert.equal(document.getElementById('live-instant-record').textContent, '■ Stop recording');
 assert.equal(document.getElementById('live-record-program').disabled, true);
 await dvr.instantRecord(channel, liveEvent);
 assert.equal(writes.length, 4, 'Active recording must prevent duplicate instant record');
 await dvr.stopChannelRecording(channel);
 assert.equal(writes[4].action, 'stop');
 assert.equal(writes[4].uuid, '7'.repeat(32));

 await dvr.fromEpg(channel, {title: 'Blocked', start: 2000000000, stop: 2000003600}, true);
 active = 'other';
 form = find(document.getElementById('dvr-manager'), n => n.tagName === 'FORM');
 await form.onsubmit({preventDefault() {}});
 assert.equal(writes.length, 5, 'Source switches must not write');

 user = {role: 'admin', username: null};
 dvr.access();
 assert.equal(document.getElementById('dvr-tab-bar').hidden, true);
 assert.equal(document.getElementById('dvr-add-primary').hidden, true);
 assert.equal(document.getElementById('recordings-dvr-settings').hidden, true);
 assert.equal(document.getElementById('live-instant-record').hidden, true);
 assert.equal(document.getElementById('live-record-program').hidden, true);
 assert.equal(document.getElementById('dvr-guest-note').hidden, false, 'LAN guest sees sign-in notice');
 assert.equal(document.getElementById('dvr-panel-finished').hidden, false);

 user = {role: 'viewer', username: 'fixture'};
 dvr.access();
 assert.equal(document.getElementById('dvr-tab-bar').hidden, true);
 assert.equal(document.getElementById('dvr-add-primary').hidden, true);
 assert.equal(document.getElementById('live-instant-record').hidden, true);
 assert.equal(document.getElementById('live-record-program').hidden, true);
 assert.equal(document.getElementById('dvr-guest-note').hidden, true);
 assert.equal(document.getElementById('dvr-manager').open, false);

 console.log('DVR UI: Tvheadend tabs, live instant/program record, default time setting, EPG seed, guest/viewer isolation passed');
})().catch(e => { console.error(e); process.exitCode = 1; });
