/* Reusable searchable channel filter picker with NFKC, leading-zero and S/T Chinese matching. */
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

 function stripLeadingZeros(value) {
  return /^\d+$/.test(value) ? (value.replace(/^0+/, '') || '0') : value;
 }

 function compareChannels(a, b) {
  const rawA = a?.number;
  const rawB = b?.number;
  const hasA = rawA !== undefined && rawA !== null && String(rawA).trim() !== '';
  const hasB = rawB !== undefined && rawB !== null && String(rawB).trim() !== '';
  const na = hasA ? Number(rawA) : NaN;
  const nb = hasB ? Number(rawB) : NaN;
  const fa = Number.isFinite(na);
  const fb = Number.isFinite(nb);
  if (fa && fb && na !== nb) return na - nb;
  if (fa !== fb) return fa ? -1 : 1;
  return normalize(a?.name).localeCompare(normalize(b?.name));
 }

 function tagAllowed(channel, tag) {
  if (!tag || tag === 'all') return true;
  const tags = Array.isArray(channel?.tags) ? channel.tags : [];
  if (tag === 'untagged') return tags.length === 0;
  return tags.includes(tag);
 }

 function buildChannelItems(channels, options = {}) {
  const hidden = options.hidden;
  const favourites = options.favourites;
  const favOnly = Boolean(options.favouritesOnly);
  const tag = options.tag || 'all';
  const includeAll = options.includeAll !== false;
  const allLabel = options.allLabel || 'All channels';
  const list = (channels || []).filter(c => {
   if (!c || hidden?.has?.(c.id)) return false;
   if (favOnly && !favourites?.has?.(c.id)) return false;
   if (!tagAllowed(c, tag)) return false;
   return true;
  }).slice().sort(compareChannels);
  const items = list.map(c => {
   const num = (c.number !== undefined && c.number !== null && String(c.number).trim() !== '') ? String(c.number).trim() : '';
   const name = String(c.name ?? '');
   return {
    value: String(c.id),
    number: num,
    name,
    label: num ? `${num} · ${name}` : name,
    isAll: false,
   };
  });
  if (includeAll) {
   items.unshift({ value: '', number: '', name: allLabel, label: allLabel, isAll: true });
  }
  return items;
 }

 function filterOptions(items, rawQuery) {
  const list = Array.isArray(items) ? items : [];
  const q = normalize(rawQuery);
  if (!q) return list.slice();
  const qIsDigits = /^\d+$/.test(q);
  const qStripped = stripLeadingZeros(q);
  const tokens = q.split(/\s+/).filter(Boolean);
  const matches = [];
  for (let index = 0; index < list.length; index++) {
   const item = list[index];
   if (!item || item.isAll) continue;
   const numNorm = normalize(item.number);
   const numStripped = numNorm ? stripLeadingZeros(numNorm) : '';
   const nameNorm = normalize(item.name);
   const labelNorm = normalize(item.label);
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
   matches.push({ item, rank, index });
  }
  matches.sort((a, b) => (a.rank - b.rank) || (a.index - b.index));
  return matches.map(m => m.item);
 }

 function createPicker(host, options = {}) {
  if (!host) return null;
  const doc = options.document || (typeof document !== 'undefined' ? document : null);
  if (!doc) return null;
  const t = value => globalThis.TaoI18n?.t(value) ?? value;
  const id = options.id || 'ch-picker';
  const onChange = typeof options.onChange === 'function' ? options.onChange : () => {};
  const make = (tag, cls, text) => {
   const node = doc.createElement(tag);
   if (cls) node.className = cls;
   if (text !== undefined) node.textContent = text;
   return node;
  };

  const picker = make('div', 'ch-picker');
  const control = make('div', 'ch-picker-control');
  const trigger = make('button', 'ch-picker-trigger');
  trigger.type = 'button';
  trigger.id = id + '-trigger';
  trigger.setAttribute('aria-haspopup', 'listbox');
  trigger.setAttribute('aria-expanded', 'false');
  trigger.setAttribute('aria-controls', id + '-listbox');
  const triggerText = make('span', 'ch-picker-trigger-text', '');
  const caret = make('span', 'ch-picker-caret', '▾');
  caret.setAttribute('aria-hidden', 'true');
  trigger.append(triggerText, caret);

  const clearBtn = make('button', 'ch-picker-clear', '×');
  clearBtn.type = 'button';
  clearBtn.hidden = true;
  clearBtn.title = t('Clear channel filter');
  clearBtn.setAttribute('aria-label', t('Clear channel filter'));

  control.append(trigger, clearBtn);

  const menu = make('div', 'ch-picker-menu');
  menu.hidden = true;
  const search = make('input', 'ch-picker-search');
  search.id = id + '-search';
  search.type = 'search';
  search.autocomplete = 'off';
  const placeholder = options.placeholder || t('Search by channel number or name');
  search.placeholder = placeholder;
  search.setAttribute('aria-label', placeholder);
  const listbox = make('div', 'ch-picker-options');
  listbox.id = id + '-listbox';
  listbox.setAttribute('role', 'listbox');
  menu.append(search, listbox);
  picker.append(control, menu);
  host.replaceChildren(picker);

  let items = [];
  let filtered = [];
  let value = '';
  let activeIndex = 0;

  function syncTrigger() {
   const current = items.find(item => item.value === value) || items.find(item => item.isAll) || items[0];
   triggerText.textContent = current ? current.label : t('All channels');
   const hasValue = Boolean(value);
   trigger.classList.toggle('has-value', hasValue);
   clearBtn.hidden = !hasValue;
  }

  function updateActiveOption(scroll = false) {
   const children = listbox.children || [];
   for (let i = 0; i < children.length; i++) {
    const child = children[i];
    if (child.getAttribute?.('role') === 'option') {
     child.classList.toggle('active', i === activeIndex);
     if (i === activeIndex && scroll) child.scrollIntoView?.({ block: 'nearest' });
    }
   }
  }

  function renderOptions() {
   listbox.replaceChildren();
   if (!filtered.length) {
    listbox.append(make('div', 'ch-picker-empty', t('No matching channels.')));
    return;
   }
   activeIndex = Math.max(0, Math.min(activeIndex, filtered.length - 1));
   for (let i = 0; i < filtered.length; i++) {
    const item = filtered[i];
    const opt = make('button', 'ch-picker-option', item.label);
    opt.type = 'button';
    opt.setAttribute('role', 'option');
    opt.dataset.value = item.value;
    opt.setAttribute('aria-selected', String(item.value === value));
    opt.classList.toggle('active', i === activeIndex);
    opt.onmousedown = e => e?.preventDefault?.();
    opt.onclick = e => {
     e?.stopPropagation?.();
     selectValue(item.value, false, true);
    };
    listbox.append(opt);
   }
  }

  function closeMenu(returnFocus = false) {
   if (menu.hidden) return;
   menu.hidden = true;
   trigger.setAttribute('aria-expanded', 'false');
   if (returnFocus) trigger.focus?.();
  }

  function openMenu() {
   menu.hidden = false;
   trigger.setAttribute('aria-expanded', 'true');
   search.value = '';
   filtered = items.slice();
   const selectedIdx = filtered.findIndex(item => item.value === value);
   activeIndex = selectedIdx >= 0 ? selectedIdx : 0;
   renderOptions();
   updateActiveOption(true);
   search.focus?.();
  }

  function selectValue(nextVal, silent = true, close = true) {
   const normalized = String(nextVal ?? '');
   const changed = normalized !== value;
   value = normalized;
   syncTrigger();
   const children = listbox.children || [];
   for (let i = 0; i < children.length; i++) {
    const child = children[i];
    if (child.getAttribute?.('role') === 'option') {
     child.setAttribute('aria-selected', String(child.dataset.value === value));
    }
   }
   if (close) closeMenu(true);
   if (!silent && changed) onChange(value);
  }

  picker.onclick = e => e?.stopPropagation?.();
  trigger.onclick = e => {
   e?.stopPropagation?.();
   if (menu.hidden) openMenu();
   else closeMenu(false);
  };
  trigger.onkeydown = e => {
   if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(e.key)) {
    e.preventDefault?.();
    openMenu();
   }
  };
  clearBtn.onmousedown = e => e?.preventDefault?.();
  clearBtn.onclick = e => {
   e?.stopPropagation?.();
   closeMenu(false);
   selectValue('', false, false);
   trigger.focus?.();
  };
  search.oninput = () => {
   const q = normalize(search.value);
   filtered = filterOptions(items, search.value);
   if (q) activeIndex = 0;
   else {
    const selectedIdx = filtered.findIndex(item => item.value === value);
    activeIndex = selectedIdx >= 0 ? selectedIdx : 0;
   }
   renderOptions();
  };
  search.onkeydown = e => {
   if (e.key === 'ArrowDown') {
    e.preventDefault?.();
    if (!filtered.length) return;
    activeIndex = (activeIndex + 1) % filtered.length;
    updateActiveOption(true);
   } else if (e.key === 'ArrowUp') {
    e.preventDefault?.();
    if (!filtered.length) return;
    activeIndex = (activeIndex - 1 + filtered.length) % filtered.length;
    updateActiveOption(true);
   } else if (e.key === 'Enter') {
    e.preventDefault?.();
    if (filtered[activeIndex]) selectValue(filtered[activeIndex].value, false, true);
   } else if (e.key === 'Escape') {
    e.preventDefault?.();
    e.stopPropagation?.();
    closeMenu(true);
   }
  };

  doc.addEventListener?.('click', e => {
   if (menu.hidden) return;
   if (typeof e?.composedPath === 'function' && e.composedPath().includes(picker)) return;
   if (e?.target && typeof picker.contains === 'function' && picker.contains(e.target)) return;
   closeMenu(false);
  });

  syncTrigger();

  return {
   element: picker,
   setItems(nextItems, opts = {}) {
    items = Array.isArray(nextItems) ? nextItems.slice() : [];
    const resetMissing = opts.resetMissing !== false;
    let reset = false;
    if (resetMissing && value && !items.some(item => item.value === value)) {
     value = '';
     reset = true;
    }
    if (!menu.hidden) {
     filtered = filterOptions(items, search.value);
     renderOptions();
    }
    syncTrigger();
    return reset;
   },
   getValue() {
    return value;
   },
   setValue(nextVal, silent = true) {
    selectValue(nextVal, silent, false);
   },
   open: openMenu,
   close: closeMenu,
  };
 }

 const api = {
  normalize,
  stripLeadingZeros,
  compareChannels,
  buildChannelItems,
  filterOptions,
  createPicker,
 };
 if (typeof module === 'object' && module.exports) module.exports = api;
 else root.TaoChannelPicker = api;
})(typeof window === 'undefined' ? globalThis : window);
