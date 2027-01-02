const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const scope = { console, Date, Number, String, Math, Set, Map, Array, Object, Error, RegExp };
scope.globalThis = scope;
vm.runInNewContext(fs.readFileSync(require.resolve('../web/tvh-status.js'), 'utf8'), scope);
const h = scope.TaoTvhStatusHelpers;

assert.equal(h.formatBitrate(0), '—');
assert.equal(h.formatBitrate(-5), '—');
assert.equal(h.formatBitrate(500), '500 bps');
assert.equal(h.formatBitrate(2500), '2.5 kbps');
assert.equal(h.formatBitrate(128000), '128 kbps');
assert.equal(h.formatBitrate(7420736), '7.42 Mbps');

assert.equal(h.formatBytes(0), '0 B');
assert.equal(h.formatBytes(512), '512 B');
assert.equal(h.formatBytes(2048), '2.0 KB');
assert.equal(h.formatBytes(5 * 1024 * 1024), '5.0 MB');
assert.equal(h.formatBytes(2 * 1024 * 1024 * 1024), '2.00 GB');

assert.equal(h.formatDuration(0, 100), '—');
assert.equal(h.formatDuration(100, 90), '—');
assert.equal(h.formatDuration(100, 145), '45s');
assert.equal(h.formatDuration(100, 225), '2m 5s');
assert.equal(h.formatDuration(100, 3825), '1h 2m');

assert.equal(h.signalLevel(null), 'none');
assert.equal(h.signalLevel(undefined), 'none');
assert.equal(h.signalLevel(73), 'good');
assert.equal(h.signalLevel(70), 'good');
assert.equal(h.signalLevel(55), 'warn');
assert.equal(h.signalLevel(40), 'warn');
assert.equal(h.signalLevel(39), 'bad');

const sub = {
  channel: '翡翠台',
  service: 'DTMB/602MHz/Jade',
  username: 'alice',
  client: 'TaoHub/0.27',
  hostname: '192.0.2.10',
  profile: 'pass',
  state: 'Running',
};
assert.equal(h.matchesQuery(sub, ''), true);
assert.equal(h.matchesQuery(sub, 'alice'), true);
assert.equal(h.matchesQuery(sub, '192.0.2.10'), true);
assert.equal(h.matchesQuery(sub, 'taohub'), true);
assert.equal(h.matchesQuery(sub, '翡翠'), true);
assert.equal(h.matchesQuery(sub, '602mhz'), true);
assert.equal(h.matchesQuery(sub, 'bob'), false);

const conn = { user: '', type: 'HTSP', peer: '203.0.113.5', peer_port: 56147, server: '192.0.2.1', server_port: 9982 };
assert.equal(h.matchesQuery(conn, 'htsp'), true);
assert.equal(h.matchesQuery(conn, '203.0.113.5'), true);
assert.equal(h.matchesQuery(conn, '56147'), true);
assert.equal(h.matchesQuery(conn, '9981'), false);

console.log('TVH status UI helpers: formatting, signal levels and query matching passed');
