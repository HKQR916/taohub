'use strict';
(function (root) {
  function formatBitrate(bps) {
    const num = Number(bps);
    if (!Number.isFinite(num) || num <= 0) return '—';
    if (num < 1000) return Math.round(num) + ' bps';
    if (num < 1000000) return (num / 1000).toFixed(num < 10000 ? 1 : 0) + ' kbps';
    return (num / 1000000).toFixed(2) + ' Mbps';
  }

  function formatBytes(bytes) {
    const num = Number(bytes);
    if (!Number.isFinite(num) || num <= 0) return '0 B';
    if (num < 1024) return Math.round(num) + ' B';
    if (num < 1048576) return (num / 1024).toFixed(1) + ' KB';
    if (num < 1073741824) return (num / 1048576).toFixed(1) + ' MB';
    return (num / 1073741824).toFixed(2) + ' GB';
  }

  function formatDuration(startSec, nowSec) {
    const start = Number(startSec);
    const now = Number.isFinite(Number(nowSec)) ? Number(nowSec) : Math.floor(Date.now() / 1000);
    if (!Number.isFinite(start) || start <= 0 || now < start) return '—';
    const diff = Math.floor(now - start);
    if (diff < 60) return diff + 's';
    if (diff < 3600) return Math.floor(diff / 60) + 'm ' + (diff % 60) + 's';
    const h = Math.floor(diff / 3600);
    const m = Math.floor((diff % 3600) / 60);
    return h + 'h ' + m + 'm';
  }

  function signalLevel(pct) {
    if (pct === null || pct === undefined || !Number.isFinite(Number(pct))) return 'none';
    const val = Number(pct);
    if (val >= 70) return 'good';
    if (val >= 40) return 'warn';
    return 'bad';
  }

  const QUERY_FIELDS = [
    'input', 'stream', 'channel', 'service', 'profile', 'state',
    'username', 'user', 'client', 'title', 'hostname', 'peer',
    'peer_port', 'server', 'server_port', 'type', 'descramble',
  ];

  function matchesQuery(item, query) {
    const q = String(query || '').trim().toLowerCase();
    if (!q) return true;
    if (!item || typeof item !== 'object') return false;
    for (const key of QUERY_FIELDS) {
      const val = item[key];
      if (val !== undefined && val !== null && String(val).toLowerCase().includes(q)) {
        return true;
      }
    }
    return false;
  }

  const helpers = { formatBitrate, formatBytes, formatDuration, signalLevel, matchesQuery };
  root.TaoTvhStatusHelpers = helpers;

  if (typeof document === 'undefined') return;

  const t = value => globalThis.TaoI18n?.t(value) ?? value;
  const tf = (value, vars) => t(value).replace(/\{(\w+)\}/g, (m, k) => String(vars[k] ?? m));
  const el = (tag, cls, txt) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (txt !== undefined && txt !== null) node.textContent = String(txt);
    return node;
  };
  const $ = id => document.getElementById(id);

  const INTERVAL_KEY = 'taohub-tvh-status-interval';
  let active = false;
  let tab = 'all';
  let activeInputsOnly = false;
  let query = '';
  let intervalMs = 5000;
  try {
    const saved = Number(localStorage.getItem(INTERVAL_KEY));
    if ([0, 2000, 5000, 10000].includes(saved)) intervalMs = saved;
  } catch {}
  let timer = null;
  let controller = null;
  let lastData = null;
  let bound = false;

  function activeTz() {
    try { return globalThis.TaoTimezone?.active?.() || undefined; } catch { return undefined; }
  }

  function formatStamp(sec) {
    const num = Number(sec);
    if (!Number.isFinite(num) || num <= 0) return '—';
    try {
      const opts = { hour12: false, month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' };
      const tz = activeTz();
      if (tz) opts.timeZone = tz;
      return new Date(num * 1000).toLocaleString(globalThis.TaoI18n?.language || 'en-GB', opts);
    } catch {
      return new Date(num * 1000).toISOString();
    }
  }

  function formatHostPort(host, port) {
    if (!host) return '—';
    if (!port) return host;
    return host.includes(':') ? '[' + host + ']:' + port : host + ':' + port;
  }

  function buildMeter(pct, text) {
    const wrap = el('div', 'tvh-meter-wrap');
    const level = signalLevel(pct);
    if (level === 'none') {
      wrap.append(el('span', 'tvh-muted', text || '—'));
      return wrap;
    }
    const bar = el('div', 'tvh-meter');
    bar.setAttribute('role', 'meter');
    bar.setAttribute('aria-valuemin', '0');
    bar.setAttribute('aria-valuemax', '100');
    bar.setAttribute('aria-valuenow', String(Math.max(0, Math.min(100, Math.round(pct)))));
    const fill = el('i', 'tvh-meter-fill ' + level);
    fill.style.width = Math.max(0, Math.min(100, Number(pct))) + '%';
    bar.append(fill);
    wrap.append(bar, el('span', 'tvh-mono tvh-meter-label ' + level, text || (pct + '%')));
    return wrap;
  }

  function buildPill(text, cls) {
    return el('span', 'tvh-pill' + (cls ? ' ' + cls : ''), text);
  }

  function buildCell(label, ...children) {
    const td = el('div', 'tvh-cell');
    td.dataset.label = label;
    td.append(...children);
    return td;
  }

  function clearTimer() {
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
  }

  function scheduleNext() {
    clearTimer();
    if (!active || intervalMs <= 0 || document.hidden) return;
    timer = setTimeout(() => {
      timer = null;
      refresh();
    }, intervalMs);
  }

  function renderNotice(messages, isError) {
    const box = $('tvh-status-notice');
    if (!box) return;
    box.replaceChildren();
    if (!messages.length) {
      box.hidden = true;
      box.classList.remove('error');
      return;
    }
    box.hidden = false;
    box.classList.toggle('error', !!isError);
    for (const msg of messages) {
      box.append(el('p', '', msg));
    }
  }

  function renderKpis(data) {
    const box = $('tvh-status-kpis');
    if (!box) return;
    box.replaceChildren();
    const s = data?.summary || {};
    const srv = data?.server;

    const card = (kicker, main, sub, tone) => {
      const c = el('div', 'tvh-kpi' + (tone ? ' ' + tone : ''));
      c.append(el('span', 'tvh-kpi-label', kicker), el('strong', 'tvh-kpi-value tvh-mono', main), el('span', 'tvh-kpi-sub', sub));
      return c;
    };

    const tunerSub = s.inputs_bps > 0
      ? tf('Input {rate}', { rate: formatBitrate(s.inputs_bps) })
      : t('Idle');
    box.append(card(
      t('Active tuners'),
      (s.inputs_active || 0) + ' / ' + (s.inputs_total || 0),
      tunerSub,
      (s.inputs_active || 0) > 0 ? 'accent' : ''
    ));

    const streamSub = tf('In {inRate} · Out {outRate}', {
      inRate: formatBitrate(s.subscriptions_in_bps),
      outRate: formatBitrate(s.subscriptions_out_bps),
    }) + (s.subscriptions_errors > 0 ? ' · ' + tf('{count} errors', { count: s.subscriptions_errors }) : '');
    box.append(card(
      t('Active streams'),
      String(s.subscriptions_total || 0),
      streamSub,
      s.subscriptions_errors > 0 ? 'warn' : ((s.subscriptions_total || 0) > 0 ? 'accent' : '')
    ));

    const connSub = tf('{streaming} streaming · {users} users · {peers} IPs', {
      streaming: s.connections_streaming || 0,
      users: s.unique_users || 0,
      peers: s.unique_peers || 0,
    });
    box.append(card(
      t('Connections'),
      String(s.connections_total || 0),
      connSub,
      (s.connections_streaming || 0) > 0 ? 'accent' : ''
    ));

    const srvMain = srv ? (srv.sw_version || srv.name || 'Tvheadend') : '—';
    const srvSub = srv
      ? ((srv.name || 'Tvheadend') + (srv.api_version ? ' · API v' + srv.api_version : ''))
      : (data?.configured === false ? t('Not configured') : t('Unavailable'));
    box.append(card(t('Server'), srvMain, srvSub, ''));
  }

  function renderTabs(data) {
    const bar = $('tvh-status-tabs');
    if (!bar) return;
    const s = data?.summary || {};
    const defs = [
      ['all', t('All'), null],
      ['subscriptions', t('Streams'), String(s.subscriptions_total || 0)],
      ['inputs', t('Tuners & Signal'), (s.inputs_active || 0) + '/' + (s.inputs_total || 0)],
      ['connections', t('Connections'), String(s.connections_total || 0)],
    ];
    bar.replaceChildren();
    for (const [key, label, badge] of defs) {
      const btn = el('button', 'dvr-tab');
      btn.type = 'button';
      btn.role = 'tab';
      btn.setAttribute('aria-selected', String(tab === key));
      btn.append(el('span', '', label));
      if (badge !== null) btn.append(el('span', 'dvr-tab-count', badge));
      btn.onclick = () => {
        tab = key;
        if (lastData) {
          renderTabs(lastData);
          renderSections(lastData);
        }
      };
      bar.append(btn);
    }
  }

  function renderSubscriptionsSection(data, nowSec) {
    const wrap = el('section', 'tvh-status-section');
    const head = el('div', 'tvh-section-head');
    head.append(el('h2', '', t('Streams')));
    const items = (data.subscriptions || []).filter(item => matchesQuery(item, query));
    head.append(el('span', 'tvh-muted tvh-mono', String(items.length)));
    wrap.append(head);

    if (data.errors?.subscriptions) {
      wrap.append(el('div', 'tvh-empty error', data.errors.subscriptions));
      return wrap;
    }
    if (!items.length) {
      wrap.append(el('div', 'tvh-empty', query ? t('No matching streams.') : t('No active streams.')));
      return wrap;
    }

    const shell = el('div', 'tvh-table-shell');
    const header = el('div', 'tvh-row tvh-row-sub tvh-row-head');
    for (const lbl of [t('Channel & state'), t('Username / Client / IP'), t('Input / Output'), t('Errors & duration')]) {
      header.append(el('div', '', lbl));
    }
    shell.append(header);

    for (const sub of items) {
      const row = el('div', 'tvh-row tvh-row-sub');
      const stateCls = /running/i.test(sub.state) ? 'streaming' : (/bad|error|fail/i.test(sub.state) ? 'error' : 'idle');

      const chMain = el('div', 'tvh-stack');
      const chTop = el('div', 'tvh-inline');
      chTop.append(buildPill(sub.state || t('Active'), stateCls));
      if (sub.profile) chTop.append(buildPill(sub.profile, 'subtle'));
      chMain.append(chTop, el('strong', 'tvh-primary', sub.channel || sub.title || '—'));
      if (sub.service) chMain.append(el('small', 'tvh-muted', sub.service));
      if (sub.descramble) chMain.append(el('small', 'tvh-muted', t('Descramble') + ': ' + sub.descramble));

      const who = el('div', 'tvh-stack');
      who.append(el('strong', 'tvh-primary', sub.username || t('Anonymous')));
      const clientLine = [sub.client, sub.title].filter(Boolean).join(' · ');
      if (clientLine) who.append(el('small', 'tvh-muted', clientLine));
      if (sub.hostname) who.append(el('small', 'tvh-mono tvh-ip', sub.hostname));

      const bw = el('div', 'tvh-stack');
      bw.append(
        el('span', 'tvh-mono', t('In') + ': ' + formatBitrate(sub.in_bps)),
        el('span', 'tvh-mono', t('Out') + ': ' + formatBitrate(sub.out_bps)),
        el('small', 'tvh-muted tvh-mono', tf('Total {totalIn} / {totalOut}', { totalIn: formatBytes(sub.total_in), totalOut: formatBytes(sub.total_out) }))
      );

      const meta = el('div', 'tvh-stack');
      meta.append(
        buildPill(sub.errors > 0 ? tf('{count} errors', { count: sub.errors }) : '0 ' + t('Errors'), sub.errors > 0 ? 'warn' : 'idle'),
        el('span', 'tvh-mono', formatDuration(sub.start, nowSec)),
        el('small', 'tvh-muted', formatStamp(sub.start))
      );

      row.append(
        buildCell(t('Channel & state'), chMain),
        buildCell(t('Username / Client / IP'), who),
        buildCell(t('Input / Output'), bw),
        buildCell(t('Errors & duration'), meta)
      );
      shell.append(row);
    }
    wrap.append(shell);
    return wrap;
  }

  function renderInputsSection(data) {
    const wrap = el('section', 'tvh-status-section');
    const head = el('div', 'tvh-section-head');
    head.append(el('h2', '', t('Tuners & Signal')));
    const items = (data.inputs || []).filter(item => (!activeInputsOnly || item.active) && matchesQuery(item, query));
    head.append(el('span', 'tvh-muted tvh-mono', String(items.length)));
    wrap.append(head);

    if (data.errors?.inputs) {
      wrap.append(el('div', 'tvh-empty error', data.errors.inputs));
      return wrap;
    }
    if (!items.length) {
      wrap.append(el('div', 'tvh-empty', (activeInputsOnly || query) ? t('No matching tuners.') : t('No tuners reported.')));
      return wrap;
    }

    const shell = el('div', 'tvh-table-shell');
    const header = el('div', 'tvh-row tvh-row-inp tvh-row-head');
    for (const lbl of [t('Tuner / Input'), t('Signal'), t('SNR'), t('Input bitrate'), t('Errors')]) {
      header.append(el('div', '', lbl));
    }
    shell.append(header);

    for (const inp of items) {
      const row = el('div', 'tvh-row tvh-row-inp' + (inp.active ? ' is-active' : ''));

      const info = el('div', 'tvh-stack');
      const top = el('div', 'tvh-inline');
      top.append(buildPill(inp.active ? t('Active') : t('Idle'), inp.active ? 'streaming' : 'idle'));
      if (inp.subs > 0) top.append(el('span', 'tvh-muted tvh-mono', tf('{count} subs', { count: inp.subs })));
      if (inp.weight > 0) top.append(el('span', 'tvh-muted tvh-mono', 'W ' + inp.weight));
      info.append(top, el('strong', 'tvh-primary', inp.input || '—'));
      if (inp.stream) info.append(el('small', 'tvh-muted', inp.stream + (inp.pid_count ? ' · ' + inp.pid_count + ' PIDs' : '')));

      const errBox = el('div', 'tvh-err-grid tvh-mono');
      const addErr = (lbl, val, highlight) => {
        const s = el('span', 'tvh-err-chip' + (highlight && val > 0 ? ' is-bad' : ''), lbl + ' ' + val);
        errBox.append(s);
      };
      addErr('BER', inp.ber, true);
      addErr('UNC', inp.unc, true);
      addErr('TE', inp.te, true);
      addErr('CC', inp.cc, true);

      row.append(
        buildCell(t('Tuner / Input'), info),
        buildCell(t('Signal'), buildMeter(inp.signal_pct, inp.signal_text)),
        buildCell(t('SNR'), buildMeter(inp.snr_pct, inp.snr_text)),
        buildCell(t('Input bitrate'), el('span', 'tvh-mono', formatBitrate(inp.bps))),
        buildCell(t('Errors'), errBox)
      );
      shell.append(row);
    }
    wrap.append(shell);
    return wrap;
  }

  function renderConnectionsSection(data, nowSec) {
    const wrap = el('section', 'tvh-status-section');
    const head = el('div', 'tvh-section-head');
    head.append(el('h2', '', t('Connections')));
    const items = (data.connections || []).filter(item => matchesQuery(item, query));
    head.append(el('span', 'tvh-muted tvh-mono', String(items.length)));
    wrap.append(head);

    if (data.errors?.connections) {
      wrap.append(el('div', 'tvh-empty error', data.errors.connections));
      return wrap;
    }
    if (!items.length) {
      wrap.append(el('div', 'tvh-empty', query ? t('No matching connections.') : t('No active connections.')));
      return wrap;
    }

    const shell = el('div', 'tvh-table-shell');
    const header = el('div', 'tvh-row tvh-row-conn tvh-row-head');
    for (const lbl of [t('Status'), t('Username'), t('Client IP'), t('Server'), t('Connected')]) {
      header.append(el('div', '', lbl));
    }
    shell.append(header);

    for (const conn of items) {
      const row = el('div', 'tvh-row tvh-row-conn' + (conn.streaming ? ' is-active' : ''));
      const status = el('div', 'tvh-inline');
      status.append(buildPill(conn.streaming ? t('Streaming') : t('Connected'), conn.streaming ? 'streaming' : 'idle'));
      if (conn.type) status.append(buildPill(conn.type, 'subtle'));

      const started = el('div', 'tvh-stack');
      started.append(el('span', 'tvh-mono', formatDuration(conn.started, nowSec)), el('small', 'tvh-muted', formatStamp(conn.started)));

      row.append(
        buildCell(t('Status'), status),
        buildCell(t('Username'), el('strong', 'tvh-primary', conn.user || t('Anonymous'))),
        buildCell(t('Client IP'), el('span', 'tvh-mono tvh-ip', formatHostPort(conn.peer, conn.peer_port))),
        buildCell(t('Server'), el('span', 'tvh-mono tvh-muted', formatHostPort(conn.server, conn.server_port))),
        buildCell(t('Connected'), started)
      );
      shell.append(row);
    }
    wrap.append(shell);
    return wrap;
  }

  function renderSections(data) {
    const box = $('tvh-status-content');
    if (!box) return;
    box.replaceChildren();
    if (!data || data.configured === false) return;
    const nowSec = Number(data.fetched_at) || Math.floor(Date.now() / 1000);
    if (tab === 'all' || tab === 'subscriptions') box.append(renderSubscriptionsSection(data, nowSec));
    if (tab === 'all' || tab === 'inputs') box.append(renderInputsSection(data));
    if (tab === 'all' || tab === 'connections') box.append(renderConnectionsSection(data, nowSec));
  }

  function render(data) {
    lastData = data;
    const updated = $('tvh-status-updated');
    if (updated) updated.textContent = data?.fetched_at ? tf('Updated {time}', { time: formatStamp(data.fetched_at) }) : '';
    renderKpis(data);
    renderTabs(data);
    const notices = [];
    let isErr = false;
    if (data?.configured === false) {
      notices.push(t('Connect your Tvheadend server in Connection settings to view live status.'));
    } else if (data?.errors && Object.keys(data.errors).length) {
      isErr = true;
      for (const msg of new Set(Object.values(data.errors))) notices.push(msg);
    }
    renderNotice(notices, isErr);
    renderSections(data);
  }

  async function refresh() {
    if (!active) return;
    if (controller) controller.abort();
    controller = new AbortController();
    const myController = controller;
    const btn = $('tvh-status-refresh');
    if (btn) btn.disabled = true;
    const statusLine = $('tvh-status-subtitle');
    if (statusLine && !lastData) statusLine.textContent = t('Loading Tvheadend status…');
    try {
      const url = window.TaoServers?.url('/api/tvh-status') || '/api/tvh-status';
      const resp = await fetch(url, { cache: 'no-store', signal: myController.signal });
      if (resp.status === 401) {
        location.href = '/login';
        return;
      }
      const raw = await resp.text();
      let data = null;
      if (raw) {
        try { data = JSON.parse(raw); } catch { data = null; }
      }
      if (!resp.ok) {
        throw new Error(t(data?.error) || tf('Server returned HTTP {status}. Please try again.', { status: resp.status }));
      }
      if (!data || typeof data !== 'object') {
        throw new Error(t('The server returned an unexpected non-JSON response. Please refresh and try again.'));
      }
      if (!active || controller !== myController) return;
      if (statusLine) statusLine.textContent = t('Live tuner signals, active streams, users, clients and IP addresses.');
      render(data);
    } catch (err) {
      if (err?.name === 'AbortError') return;
      if (!active || controller !== myController) return;
      renderNotice([err?.message || t('Could not load Tvheadend status.')], true);
      if (statusLine && !lastData) statusLine.textContent = t('Could not load Tvheadend status.');
    } finally {
      if (controller === myController) controller = null;
      if (btn) btn.disabled = false;
      scheduleNext();
    }
  }

  function bind() {
    if (bound) return;
    bound = true;
    const search = $('tvh-status-search');
    if (search) {
      search.addEventListener('input', () => {
        query = search.value;
        if (lastData) renderSections(lastData);
      });
    }
    const activeOnly = $('tvh-status-active-only');
    if (activeOnly) {
      activeOnly.checked = activeInputsOnly;
      activeOnly.addEventListener('change', () => {
        activeInputsOnly = activeOnly.checked;
        if (lastData) renderSections(lastData);
      });
    }
    const poll = $('tvh-status-interval');
    if (poll) {
      poll.value = String(intervalMs);
      poll.addEventListener('change', () => {
        const val = Number(poll.value);
        intervalMs = [0, 2000, 5000, 10000].includes(val) ? val : 5000;
        try { localStorage.setItem(INTERVAL_KEY, String(intervalMs)); } catch {}
        scheduleNext();
      });
    }
    const refreshBtn = $('tvh-status-refresh');
    if (refreshBtn) refreshBtn.addEventListener('click', () => refresh());
    document.addEventListener('visibilitychange', () => {
      if (!active) return;
      if (document.hidden) clearTimer();
      else refresh();
    });
  }

  function open() {
    bind();
    active = true;
    refresh();
  }

  function close() {
    active = false;
    clearTimer();
    if (controller) {
      controller.abort();
      controller = null;
    }
  }

  root.TaoTvhStatus = { open, close, refresh, helpers };
})(typeof window !== 'undefined' ? window : globalThis);
