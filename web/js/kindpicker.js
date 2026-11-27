// Aufgabenauswahl: Typen eines Themas mit aufklappbaren Unterkategorien zum Abhaken (wie ui/kind_picker.py).
// Eingebettet in den Einstellungen und als Panel „Aufgaben wählen“ auf der Übungsseite – auf schmalen
// Bildschirmen (iPhone) als Bottom-Sheet. Schreibt sofort in die Einstellungen, dadurch bleiben beide
// Stellen synchron. Regeln:
// - Ein Typ-Häkchen hat drei Zustände: alle Unterkategorien, ein Teil davon, gar nicht.
//   Ein Klick darauf wählt alles bzw. nichts.
// - Keine Unterkategorie mehr abgehakt: der Typ ist aus. Mindestens ein Typ bleibt aktiv.
import { h, icon, button } from './ui.js';

function variantTitle(kind, key) {
  const v = (kind.variants || []).find((x) => x.key === key);
  return v ? v.title : '';
}

// Kurzer Text zur Auswahl, z. B. „3 von 8 Typen“ (gleicher Text wie selection_summary() der Desktop-App)
export function selectionSummary(topic, kinds, variants) {
  const total = topic.kinds.length;
  if (kinds.length === 1) {
    const kind = topic.kinds.find((k) => k.key === kinds[0]);
    const chosen = variants[kind.key];
    if (!chosen || !chosen.length) return kind.title;
    return `${kind.title} · ${chosen.length === 1 ? variantTitle(kind, chosen[0]) : `${chosen.length} Unterkategorien`}`;
  }
  const text = kinds.length === total ? `Alle ${total} Typen` : `${kinds.length} von ${total} Typen`;
  return text + (Object.keys(variants).length ? ' · eingeschränkt' : '');
}

// „Typ · Unterkategorie“ (wie registry.entry_title)
export function entryTitle(topic, kindKey, variant = '', short = false) {
  const kind = topic && topic.kinds.find((k) => k.key === kindKey);
  if (!kind) return kindKey;
  const title = variant ? variantTitle(kind, variant) : '';
  const name = short ? (kind.short || kind.title) : kind.title;
  return title ? `${name} · ${title}` : name;
}

// Text des Fokus-Chips, z. B. „Fokus: EUI-64 · Link-Local-Adresse“ oder „Fokus: Schwächen (3)“
export function focusText(topic, focus) {
  if (focus.entries.length === 1) {
    const [kind, variant] = focus.entries[0];
    return `Fokus: ${entryTitle(topic, kind, variant, true)}`;
  }
  return `Fokus: ${focus.label || 'Auswahl'} (${focus.entries.length})`;
}

// alle Einträge eines Fokus, eine Zeile je Eintrag (Tooltip des Chips)
export function focusDetails(topic, focus) {
  return focus.entries.map(([kind, variant]) => entryTitle(topic, kind, variant)).join('\n');
}

export const WEAK_HINT = 'Noch zu wenig Daten für „Schwächen üben“: Ein Typ bzw. eine Unterkategorie zählt erst ab 5 Versuchen (gewertet werden die letzten 20) – und nur, wenn darunter Fehler waren.';

// „Schwächen üben“: die drei schwächsten Einträge des Themas als Auswahl (mit ✕ wiederherstellbar)
export function applyWeaknesses(stats, settings, topicKey) {
  const weak = stats.weaknesses(topicKey).slice(0, 3);
  if (!weak.length) return false;
  settings.setFocusEntries(topicKey, weak.map((w) => [w.kind, w.variant]), 'Schwächen');
  return true;
}

export function createKindPicker(topic, settings, { onChange = null } = {}) {
  const el = h('div', { class: 'kinds picker' });
  const boxes = {};     // Typ -> Häkchen
  const subBoxes = {};  // Typ -> {Unterkategorie -> Häkchen}
  const expanders = {};
  const panels = {};
  let syncing = false;

  for (const kind of topic.kinds) {
    const input = h('input', { type: 'checkbox' });
    input.addEventListener('change', () => kindChanged(kind.key));
    boxes[kind.key] = input;
    const row = h('div', { class: 'kind-row' },
      h('label', { class: 'check' }, input, h('span', null, h('b', { text: kind.title }), kind.desc ? h('small', { text: kind.desc }) : null)));
    el.append(row);
    if (!(kind.variants || []).length) continue;
    const btn = h('button', { type: 'button', class: 'btn icon-btn expand', 'aria-expanded': 'false', title: 'Unterkategorien zeigen', 'aria-label': `Unterkategorien von ${kind.title}` }, icon('chevron_down', 18));
    btn.addEventListener('click', () => setExpanded(kind.key, btn.getAttribute('aria-expanded') !== 'true'));
    expanders[kind.key] = btn;
    row.append(btn);
    const panel = h('div', { class: 'subkinds', hidden: true });
    subBoxes[kind.key] = {};
    for (const v of kind.variants) {
      const sub = h('input', { type: 'checkbox' });
      sub.addEventListener('change', () => subChanged(kind.key));
      subBoxes[kind.key][v.key] = sub;
      panel.append(h('label', { class: 'check' }, sub, h('span', null, h('b', { text: v.title }), v.desc ? h('small', { text: v.desc }) : null)));
    }
    panels[kind.key] = panel;
    el.append(panel);
  }

  function setExpanded(key, open) {
    panels[key].hidden = !open;
    expanders[key].setAttribute('aria-expanded', String(open));
    expanders[key].title = open ? 'Unterkategorien ausblenden' : 'Unterkategorien zeigen';
  }

  function sync() {
    // Häkchen aus den Einstellungen übernehmen; Typen mit Teilauswahl werden aufgeklappt
    syncing = true;
    const kinds = new Set(settings.kindsFor(topic.key));
    const variants = settings.variantsFor(topic.key);
    for (const kind of topic.kinds) {
      const on = kinds.has(kind.key);
      const chosen = variants[kind.key];
      // „teilweise“: nicht angehakt + indeterminate, dann wählt ein Klick alle Unterkategorien
      boxes[kind.key].checked = on && !chosen;
      boxes[kind.key].indeterminate = on && !!chosen;
      for (const [v, sub] of Object.entries(subBoxes[kind.key] || {})) sub.checked = on && (!chosen || chosen.includes(v));
      if (on && chosen && expanders[kind.key]) setExpanded(kind.key, true);
    }
    syncing = false;
  }

  function kindChanged(key) {
    if (syncing) return;
    const variants = settings.variantsFor(topic.key);
    delete variants[key]; // Klick auf den Typ: alle bzw. keine Unterkategorie
    const kinds = topic.kinds.map((k) => k.key).filter((k) => boxes[k].checked || boxes[k].indeterminate);
    write(kinds, variants, key);
  }

  function subChanged(key) {
    if (syncing) return;
    const subs = subBoxes[key];
    const chosen = Object.entries(subs).filter(([, input]) => input.checked).map(([v]) => v);
    const kinds = settings.kindsFor(topic.key).filter((k) => k !== key);
    const variants = settings.variantsFor(topic.key);
    delete variants[key];
    if (chosen.length) {
      kinds.push(key);
      if (chosen.length < Object.keys(subs).length) variants[key] = chosen;
    }
    write(kinds, variants, key);
  }

  function write(kinds, variants, keep) {
    if (!kinds.length) {
      // mindestens ein Typ bleibt aktiv: die letzte Änderung wird zurückgenommen
      kinds = [keep];
      const old = settings.variantsFor(topic.key);
      variants = old[keep] ? { [keep]: old[keep] } : {};
    }
    const ordered = topic.kinds.map((k) => k.key).filter((k) => kinds.includes(k));
    const clean = {};
    for (const k of ordered) if (variants[k]) clean[k] = variants[k];
    settings.setKinds(topic.key, ordered);
    settings.setVariants(topic.key, clean);
    sync();
    if (onChange) onChange();
  }

  sync();
  return {
    el, boxes, subBoxes, sync,
    summary: () => selectionSummary(topic, settings.kindsFor(topic.key), settings.variantsFor(topic.key)),
  };
}

// Panel „Aufgaben wählen“: auf breiten Bildschirmen ein Dialog, auf schmalen ein Bottom-Sheet.
// `extra`: weitere Buttons für die Fußzeile (z. B. „Schwächen üben“).
export function openKindSheet({ topic, settings, anchor = null, onClose = null, extra = [] }) {
  const summary = h('span', { class: 'faint grow' });
  const picker = createKindPicker(topic, settings, { onChange: () => { summary.textContent = picker.summary(); } });
  summary.textContent = picker.summary();
  const btnDefault = button('Standard', {
    variant: 'ghost', iconName: 'refresh', title: 'Standardauswahl der Schwierigkeit',
    onClick: () => { settings.resetSelection(topic.key); picker.sync(); summary.textContent = picker.summary(); },
  });
  const btnDone = button('Fertig', { variant: 'primary', iconName: 'check', onClick: () => close() });
  const btnX = h('button', { type: 'button', class: 'btn icon-btn', title: 'Schließen (Esc)', 'aria-label': 'Schließen', onClick: () => close() }, icon('x', 18));
  const panel = h('div', { class: 'pick-sheet', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Aufgaben wählen', tabindex: '-1' },
    h('div', { class: 'pick-sheet-grip', 'aria-hidden': 'true' }),
    h('div', { class: 'pick-sheet-head' },
      h('div', { class: 'grow' }, h('h2', { class: 'card-title', text: 'Aufgaben wählen' }),
        h('div', { class: 'faint', text: `${topic.title} – gilt für Üben und Prüfung, wie unter Einstellungen.` })),
      btnX),
    h('div', { class: 'pick-sheet-body' }, picker.el),
    h('div', { class: 'pick-sheet-foot' }, summary, ...extra, btnDefault, btnDone));
  const backdrop = h('div', { class: 'pick-sheet-backdrop' });
  backdrop.addEventListener('click', () => close());
  const onKey = (e) => { if (e.key === 'Escape') { e.preventDefault(); close(); } };
  document.addEventListener('keydown', onKey);
  document.body.append(backdrop, panel);
  document.documentElement.classList.add('pick-sheet-open');
  panel.focus({ preventScroll: true });

  let closed = false;
  function close() {
    if (closed) return;
    closed = true;
    document.removeEventListener('keydown', onKey);
    document.documentElement.classList.remove('pick-sheet-open');
    backdrop.remove();
    panel.remove();
    if (anchor && !matchMedia('(pointer: coarse)').matches) anchor.focus({ preventScroll: true });
    if (onClose) onClose();
  }
  return { close, picker, panel };
}
