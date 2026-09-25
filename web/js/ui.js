// Kleine Bausteine der Oberfläche: Elemente bauen, Karten, Badges, Buttons, Umschalter, Bit-Kästchen,
// Schritt-Karten, Animationen. Entspricht ui/widgets.py der Desktop-App.
import { iconMarkup } from './icons.js';

export function h(tag, props = null, ...children) {
  const el = document.createElement(tag);
  if (props) {
    for (const [key, value] of Object.entries(props)) {
      if (value == null || value === false) continue;
      if (key === 'class') el.className = value;
      else if (key === 'html') el.innerHTML = value;
      else if (key === 'text') el.textContent = value;
      else if (key.startsWith('on') && typeof value === 'function') el.addEventListener(key.slice(2).toLowerCase(), value);
      else if (key === 'style' && typeof value === 'object') Object.assign(el.style, value);
      else if (key === 'dataset') Object.assign(el.dataset, value);
      else if (value === true) el.setAttribute(key, '');
      else el.setAttribute(key, value);
    }
  }
  append(el, children);
  return el;
}

export function append(el, children) {
  for (const child of children.flat(Infinity)) {
    if (child == null || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

export function clear(el) {
  while (el.firstChild) el.removeChild(el.firstChild);
  return el;
}

export function icon(name, size = 20, strokeWidth = 2) {
  const tpl = document.createElement('template');
  tpl.innerHTML = iconMarkup(name, size, strokeWidth);
  return tpl.content.firstElementChild;
}

export function fmtInt(n) {
  return Number(n).toLocaleString('de-DE');
}

export function fmtTime(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}

export function animationsOn() {
  return !document.documentElement.classList.contains('no-anim');
}

export function fadeIn(el) {
  if (!animationsOn()) return;
  el.classList.remove('fade-in');
  void el.offsetWidth; // Animation neu starten
  el.classList.add('fade-in');
  el.addEventListener('animationend', () => el.classList.remove('fade-in'), { once: true });
}

export function flash(el, ok) {
  el.classList.remove('flash-ok', 'flash-bad');
  if (!animationsOn()) return;
  void el.offsetWidth;
  el.classList.add(ok ? 'flash-ok' : 'flash-bad');
  el.addEventListener('animationend', () => el.classList.remove('flash-ok', 'flash-bad'), { once: true });
}

// ---------------------------------------------------------------- Karten, Text
export function card(cls = '', ...children) {
  return h('div', { class: `card ${cls}`.trim() }, ...children);
}

export function cardHead(iconName, title, subtitle = '') {
  return h('div', { class: 'card-head' },
    iconName ? icon(iconName, 20) : null,
    h('div', { class: 'grow' },
      h('h2', { class: 'card-title', text: title }),
      subtitle ? h('div', { class: 'faint', text: subtitle }) : null));
}

export function divider() {
  return h('hr', { class: 'divider' });
}

export function badge(text, state = '') {
  return h('span', { class: `badge ${state}`.trim(), text });
}

export function setState(el, state) {
  el.classList.remove('ok', 'bad', 'warn', 'accent', 'neutral', 'state-ok', 'state-bad', 'state-warn', 'state-accent');
  if (state) el.classList.add(state);
}

export function stateText(el, state) {
  el.classList.remove('state-ok', 'state-bad', 'state-warn', 'state-accent');
  if (state) el.classList.add(`state-${state}`);
}

// ---------------------------------------------------------------- Buttons, Umschalter
export function button(text, { variant = '', iconName = null, onClick = null, cls = '', title = '', type = 'button' } = {}) {
  const btn = h('button', { class: `btn ${variant} ${cls}`.trim(), type, title: title || null, onClick });
  if (iconName) btn.append(icon(iconName, 18));
  if (text) btn.append(document.createTextNode(text));
  return btn;
}

export function segmented(options, current, onChange) {
  const el = h('div', { class: 'segmented', role: 'tablist' });
  const buttons = new Map();
  let value = current;
  for (const opt of options) {
    const btn = h('button', { type: 'button', role: 'tab', class: opt.key === current ? 'active' : '' },
      opt.icon ? icon(opt.icon, 16) : null, opt.label);
    btn.addEventListener('click', () => {
      if (value === opt.key) return;
      api.set(opt.key);
      onChange && onChange(opt.key);
    });
    buttons.set(opt.key, btn);
    el.append(btn);
  }
  const api = {
    el,
    get value() { return value; },
    set(key) {
      value = key;
      for (const [k, b] of buttons) {
        b.classList.toggle('active', k === key);
        b.setAttribute('aria-selected', k === key ? 'true' : 'false');
      }
    },
  };
  return api;
}

export function toggle(checked, onChange, { iconOn = 'check', iconOff = '' } = {}) {
  const knob = h('span', { class: 'knob' });
  const el = h('button', { type: 'button', class: `toggle ${checked ? 'on' : ''}`, role: 'switch', 'aria-checked': String(!!checked) }, knob);
  const refresh = () => {
    clear(knob);
    const name = el.classList.contains('on') ? iconOn : iconOff;
    if (name) knob.append(icon(name, 14, 3));
  };
  refresh();
  el.addEventListener('click', () => {
    api.set(!api.value);
    onChange && onChange(api.value);
  });
  const api = {
    el,
    get value() { return el.classList.contains('on'); },
    set(v) { el.classList.toggle('on', !!v); el.setAttribute('aria-checked', String(!!v)); refresh(); },
  };
  return api;
}

export function stepper({ min = 0, max = 100, step = 1, value = 0, format = (v) => String(v), onChange = null }) {
  const out = h('output');
  let current = value;
  const set = (v) => {
    current = Math.min(max, Math.max(min, v));
    out.textContent = format(current);
  };
  const el = h('div', { class: 'stepper' },
    h('button', { type: 'button', 'aria-label': 'weniger', onClick: () => { set(current - step); onChange && onChange(current); } }, '−'),
    out,
    h('button', { type: 'button', 'aria-label': 'mehr', onClick: () => { set(current + step); onChange && onChange(current); } }, '+'));
  set(value);
  return { el, set, get value() { return current; } };
}

export function checkbox(label, desc, checked, onChange) {
  const input = h('input', { type: 'checkbox' });
  input.checked = !!checked;
  input.addEventListener('change', () => onChange && onChange(input.checked));
  const el = h('label', { class: 'check' }, input,
    h('span', null, h('b', { text: label }), desc ? h('small', { text: desc }) : null));
  return { el, input };
}

export function kpiTile(label, iconName) {
  const val = h('div', { class: 'val', text: '–' });
  const el = h('div', { class: 'tile' }, h('div', { class: 'lbl' }, iconName ? icon(iconName, 16) : null, label), val);
  return { el, set(html) { val.innerHTML = html; }, setText(text) { val.textContent = text; } };
}

// ---------------------------------------------------------------- Bit-Kästchen
export function bitBoxes(value, prefix, { decimal = true, small = false } = {}) {
  const v = Number(value) >>> 0;
  const p = Math.max(0, Math.min(32, Number(prefix) || 0));
  const bits = v.toString(2).padStart(32, '0');
  const el = h('div', { class: `bits ${small ? 'small' : ''}`.trim(), 'aria-label': `Binär ${bits}` });
  for (let k = 0; k < 4; k++) {
    const boxes = h('div', { class: 'boxes' });
    for (let i = k * 8; i < k * 8 + 8; i++) {
      boxes.append(h('span', { class: `bit ${i < p ? 'net' : 'host'}`, text: bits[i] }));
    }
    const octet = h('div', { class: 'octet' }, boxes);
    if (decimal) octet.append(h('span', { class: 'dec', text: String((v >>> (8 * (3 - k))) & 0xFF) }));
    el.append(octet);
  }
  return el;
}

export function bitRow(label, value, prefix, caption) {
  return h('div', { class: 'bitrow' },
    h('span', { class: 'lbl', text: label }),
    bitBoxes(value, prefix, { decimal: false, small: true }),
    h('span', { class: 'cap', text: caption || '' }));
}

// ---------------------------------------------------------------- Schritt-Karten (Lösungsweg)
export function stepCard(number, title, html, bits = [], expanded = false) {
  const chevron = icon('chevron_down', 18);
  const head = h('button', { type: 'button', class: 'head', 'aria-expanded': String(expanded) },
    h('span', { class: 'step-num', text: String(number) }),
    h('span', { class: 't', text: title }),
    chevron);
  const inner = h('div', { class: 'inner' }, h('p', { html }));
  for (const row of bits) inner.append(bitRow(row.label, row.value, row.prefix, row.caption));
  const el = h('div', { class: `step ${expanded ? 'open' : ''}`.trim() }, head, h('div', { class: 'body' }, h('div', null, inner)));
  const setOpen = (open) => {
    el.classList.toggle('open', open);
    head.setAttribute('aria-expanded', String(open));
  };
  head.addEventListener('click', () => setOpen(!el.classList.contains('open')));
  return { el, setOpen, get open() { return el.classList.contains('open'); } };
}

export function stepsList(steps) {
  // nummerierte Rezept-Schritte auf den Spickzetteln: [[Titel, HTML-Text], ...]
  const el = h('div', { class: 'steps-list' });
  steps.forEach(([title, text], i) => {
    el.append(h('span', { class: 'step-num', text: String(i + 1) }));
    el.append(h('p', { html: `<b>${title}</b> &nbsp; ${text}` }));
  });
  return el;
}

// ---------------------------------------------------------------- Größe der großen Anzeige
export function displaySizeClass(text) {
  const n = (text || '').length;
  return n <= 28 ? '' : (n <= 42 ? 'small' : 'tiny');
}

export function toast(text, { action = null, actionText = '', duration = 6000 } = {}) {
  const box = document.getElementById('toast');
  if (!box) return;
  clear(box);
  box.append(h('span', { text }));
  if (action) box.append(h('button', { type: 'button', text: actionText, onClick: () => { action(); box.classList.remove('show'); } }));
  box.classList.add('show');
  clearTimeout(box._timer);
  box._timer = setTimeout(() => box.classList.remove('show'), duration);
}
