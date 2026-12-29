'use strict';
const assert = require('node:assert/strict');
global.TaoZhVariants = require('../web/zh-variants.js');
const P = require('../web/channel-picker.js');

// Pure helpers: filtering, sorting, NFKC, leading-zero, ranking, S/T folding
const channels = [
 { id: 'c2', number: 81, name: 'Jade 翡翠台', tags: ['hk'] },
 { id: 'c3', number: 181, name: 'Jade News 81', tags: ['hk', 'news'] },
 { id: 'c4', number: 810, name: 'Drama HD <script>', tags: ['hk'] },
 { id: 'c1', number: 1, name: 'Pearl', tags: [] },
 { id: 'c5', number: 22, name: '鳳凰衛視中文台', tags: ['hk'] },
 { id: 'c6', number: 99, name: 'Hidden', tags: ['hk'] },
];
const items = P.buildChannelItems(channels, { hidden: new Set(['c6']), includeAll: true, allLabel: 'All channels' });
assert.deepEqual(items.map(i => i.label), [
 'All channels',
 '1 · Pearl',
 '22 · 鳳凰衛視中文台',
 '81 · Jade 翡翠台',
 '181 · Jade News 81',
 '810 · Drama HD <script>',
]);

// Tag & favourites filtering
assert.deepEqual(P.buildChannelItems(channels, { tag: 'untagged', includeAll: false }).map(i => i.value), ['c1']);
assert.deepEqual(P.buildChannelItems(channels, { tag: 'news', includeAll: false }).map(i => i.value), ['c3']);
assert.deepEqual(P.buildChannelItems(channels, { favouritesOnly: true, favourites: new Set(['c2']), includeAll: false }).map(i => i.value), ['c2']);

// Leading-zero, full-width, exact/prefix ranking (and All option excluded when searching)
for (const q of ['81', '081', '８１']) {
 assert.deepEqual(P.filterOptions(items, q).map(i => i.value), ['c2', 'c4', 'c3'], 'Query ' + q);
}
// S/T Chinese cross-script matching
assert.deepEqual(P.filterOptions(items, '凤凰卫视').map(i => i.value), ['c5']);
assert.deepEqual(P.filterOptions(items, '翡翠臺').map(i => i.value), ['c2']);
assert.deepEqual(P.filterOptions(items, '181 news').map(i => i.value), ['c3']);
assert.deepEqual(P.filterOptions(items, 'no-such-ch'), []);

// Minimal DOM widget verification
class ClassList {
 constructor() { this.s = new Set(); }
 add(c) { this.s.add(c); }
 remove(c) { this.s.delete(c); }
 toggle(c, on) { if (on) this.s.add(c); else this.s.delete(c); }
 contains(c) { return this.s.has(c); }
}
class Node {
 constructor(tag) {
  this.tagName = tag.toUpperCase();
  this.children = [];
  this.dataset = {};
  this.attrs = {};
  this.hidden = false;
  this.textContent = '';
  this.className = '';
  this.classList = new ClassList();
 }
 append(...nodes) { this.children.push(...nodes); }
 replaceChildren(...nodes) { this.children = [...nodes]; }
 setAttribute(k, v) { this.attrs[k] = String(v); }
 getAttribute(k) { return this.attrs[k]; }
 focus() { this.focused = true; }
 scrollIntoView() {}
 contains(target) {
  if (this === target) return true;
  return this.children.some(c => c && typeof c === 'object' && c.contains(target));
 }
 click() { return this.onclick?.({ stopPropagation() {} }); }
}

const docListeners = {};
const doc = {
 createElement: tag => new Node(tag),
 addEventListener: (name, fn) => { docListeners[name] = fn; },
};
const host = new Node('div');
const changes = [];
const picker = P.createPicker(host, {
 id: 'test-ch',
 document: doc,
 onChange: val => changes.push(val),
});
picker.setItems(items);
const root = picker.element;
const control = root.children[0];
const menu = root.children[1];
const trigger = control.children[0];
const clearBtn = control.children[1];
const search = menu.children[0];
const listbox = menu.children[1];

assert.equal(menu.hidden, true);
assert.equal(clearBtn.hidden, true);
assert.equal(trigger.children[0].textContent, 'All channels');

// Open, search S/T, navigate & Enter
trigger.click();
assert.equal(menu.hidden, false);
assert.equal(trigger.getAttribute('aria-expanded'), 'true');
search.value = '翡翠臺';
search.oninput();
assert.deepEqual(listbox.children.map(o => o.dataset.value), ['c2']);
// Re-rendering on search must not close menu on outside click check inside picker
docListeners.click({ target: listbox.children[0], composedPath: () => [listbox.children[0], root] });
assert.equal(menu.hidden, false);
// Enter picks active matching option
search.onkeydown({ key: 'Enter', preventDefault() {}, stopPropagation() {} });
assert.equal(picker.getValue(), 'c2');
assert.equal(menu.hidden, true);
assert.equal(clearBtn.hidden, false);
assert.equal(trigger.children[0].textContent, '81 · Jade 翡翠台');
assert.deepEqual(changes, ['c2']);

// Escape closes menu without changing value
trigger.click();
search.onkeydown({ key: 'Escape', preventDefault() {}, stopPropagation() {} });
assert.equal(menu.hidden, true);
assert.equal(picker.getValue(), 'c2');

// Outside click closes menu
trigger.click();
docListeners.click({ target: new Node('div'), composedPath: () => [] });
assert.equal(menu.hidden, true);

// Clear button resets filter to All channels and fires onChange
clearBtn.click();
assert.equal(picker.getValue(), '');
assert.equal(clearBtn.hidden, true);
assert.deepEqual(changes, ['c2', '']);

// resetMissing resets when selected channel disappears after tag change
picker.setValue('c3', true);
assert.equal(picker.getValue(), 'c3');
const wasReset = picker.setItems(P.buildChannelItems(channels, { tag: 'hk', hidden: new Set(['c6']) }));
assert.equal(wasReset, false);
const wasReset2 = picker.setItems(P.buildChannelItems(channels, { tag: 'untagged' }));
assert.equal(wasReset2, true);
assert.equal(picker.getValue(), '');

console.log('Channel picker: pure matching, ranking, S/T cross-script, keyboard, clear, outside-click and resetMissing passed');
