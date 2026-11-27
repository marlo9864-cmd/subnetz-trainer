// Aufgabenkarte: Frage, große Anzeige, Zusatzangaben, Bit-Kästchen, Hinweis, Eingabefelder bzw.
// Auswahlknöpfe, Rückmeldung. Wird von Üben und Prüfung benutzt (wie ui/task_view.py).
import { h, clear, icon, badge, card, bitBoxes, fadeIn, flash, displaySizeClass, stateText, setState } from './ui.js';

const FIELDS_PER_ROW = 3;

// Tastatur je Feldtyp (iOS zeigt je nach inputmode eine passende Tastatur)
function inputAttrs(kind) {
  const base = { autocomplete: 'off', autocorrect: 'off', autocapitalize: 'off', spellcheck: 'false' };
  switch (kind) {
    case 'int':
    case 'cidr':
    case 'bin':
    case 'oct':
      return { ...base, inputmode: 'numeric' };
    case 'ip':
    case 'mask':
    case 'ipbin':
      return { ...base, inputmode: 'decimal' };
    case 'hex':
      return { ...base, inputmode: 'text', autocapitalize: 'characters' };
    default:
      return { ...base, inputmode: 'text' };
  }
}

const COMMA_TO_DOT = new Set(['ip', 'mask', 'ipbin']);

export function createTaskView({ fieldKinds, difficulties, settings, onSubmit, onHint }) {
  const kindBadge = badge('Aufgabe');
  const diffBadge = badge('', 'neutral');
  const topRight = h('div', { class: 'row', style: { gap: '8px' } });
  const question = h('p', { class: 'question' });
  const display = h('p', { class: 'display' });
  const given = h('div', { class: 'given' });
  const bits = h('div');
  const hintText = h('span');
  const hintBox = h('div', { class: 'hint', hidden: true }, icon('lightbulb', 18), hintText);
  const fields = h('div', { class: 'fields' });
  const choices = h('div', { class: 'choices' });
  const feedback = h('p', { class: 'feedback', hidden: true });
  const actions = h('div', { class: 'actions' });
  const el = card('task', h('div', { class: 'top' }, kindBadge, diffBadge, h('span', { class: 'spacer' }), topRight),
    question, display, given, bits, hintBox, fields, choices, feedback, actions);

  const view = {
    el, actions, topRight,
    task: null,
    inputs: new Map(),        // key -> input (Textfelder)
    choiceButtons: new Map(), // value -> button (Auswahl)
    choiceKey: '',
    chosen: '',
    locked: false,
    lastCheck: null,
  };

  const patterns = {};
  for (const [kind, meta] of Object.entries(fieldKinds || {})) {
    try { patterns[kind] = new RegExp(meta.pattern); } catch (err) { patterns[kind] = null; }
  }

  el.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      if (e.target && e.target.tagName === 'BUTTON' && !e.target.classList.contains('choice')) return; // Buttons klicken sich selbst
      e.preventDefault();
      onSubmit && onSubmit();
    } else if ((e.key === 'h' || e.key === 'H') && !e.ctrlKey && !e.metaKey && !e.altKey) {
      const target = e.target;
      const kind = target && target.dataset ? target.dataset.kind : '';
      const acceptsH = kind && patterns[kind] && patterns[kind].test('h');
      if (!acceptsH) {
        e.preventDefault();
        onHint && onHint();
      }
    }
  });

  const isChoice = () => !!view.task && ['bool', 'choice'].includes(view.task.fields[0].kind);
  const markable = () => (isChoice() ? view.choiceButtons : view.inputs);
  const markOf = (elm) => (elm.classList.contains('ok') ? 'ok' : (elm.classList.contains('bad') ? 'bad' : ''));
  const clearMark = (elm) => { if (markOf(elm)) setState(elm, ''); };

  function makeInput(fld) {
    const attrs = inputAttrs(fld.kind);
    const input = h('input', { type: 'text', class: 'input', placeholder: fld.placeholder || '', enterkeyhint: 'done', ...attrs, dataset: { kind: fld.kind, key: fld.key } });
    const re = patterns[fld.kind];
    let lastValid = '';
    input.addEventListener('input', () => {
      let value = input.value;
      if (COMMA_TO_DOT.has(fld.kind)) value = value.replace(/,/g, '.');
      if (re && !re.test(value)) {
        input.value = lastValid;
        return;
      }
      lastValid = value;
      if (value !== input.value) input.value = value;
      clearMark(input); // geändertes Feld verliert seine Grün/Rot-Markierung
    });
    return input;
  }

  function setChoice(value) {
    view.chosen = value;
    for (const [v, btn] of view.choiceButtons) btn.classList.toggle('checked', v === value);
  }

  view.setTask = (task, animate = true) => {
    view.task = task;
    view.locked = false;
    view.lastCheck = null;
    el.classList.remove('flash-ok', 'flash-bad');
    // Typ-Badge, bei ausdrücklich gewählter Unterkategorie mit deren Namen (wie Task.badge_text)
    kindBadge.textContent = task.variant_label ? `${task.kind_label || task.kind} · ${task.variant_label}` : (task.kind_label || task.kind);
    diffBadge.textContent = (difficulties && difficulties[task.difficulty]) || task.difficulty;
    question.textContent = task.question;
    display.textContent = task.display;
    display.className = `display ${displaySizeClass(task.display)}`.trim();
    hintBox.hidden = true;
    feedback.hidden = true;
    feedback.textContent = '';

    clear(given);
    for (const [label, value] of task.given || []) {
      given.append(h('div', null, h('span', { class: 'faint', text: label }), h('span', { class: 'mono', text: value })));
    }
    given.hidden = !(task.given && task.given.length);

    clear(bits);
    const showBits = task.show_bits && settings.showBits;
    bits.hidden = !showBits;
    if (showBits) {
      bits.append(bitBoxes(task.ip, task.prefix));
      if (task.ip2 != null) bits.append(bitBoxes(task.ip2, task.prefix));
      bits.style.display = 'flex';
      bits.style.flexDirection = 'column';
      bits.style.gap = '10px';
    }

    view.inputs.clear();
    view.choiceButtons.clear();
    view.choiceKey = '';
    view.chosen = '';
    clear(fields);
    clear(choices);
    if (isChoice()) {
      const fld = task.fields[0];
      view.choiceKey = fld.key;
      for (const [value, label] of fld.choices) {
        const btn = h('button', { type: 'button', class: 'btn choice', text: label, dataset: { value } });
        btn.addEventListener('click', () => {
          if (view.locked) return;
          if (value !== view.chosen) for (const b of view.choiceButtons.values()) clearMark(b); // andere Option: alte Markierung weg
          setChoice(value);
        });
        view.choiceButtons.set(value, btn);
        choices.append(btn);
      }
      fields.hidden = true;
      choices.hidden = false;
    } else {
      task.fields.forEach((fld, i) => {
        const input = makeInput(fld);
        if (i < task.fields.length - 1) input.setAttribute('enterkeyhint', 'next');
        view.inputs.set(fld.key, input);
        fields.append(h('div', { class: 'field' }, h('label', { text: fld.label }), input));
      });
      fields.style.setProperty('--cols', String(Math.min(task.fields.length, FIELDS_PER_ROW)));
      fields.hidden = false;
      choices.hidden = true;
    }
    if (animate) fadeIn(el);
  };

  view.answers = () => {
    if (isChoice()) return { [view.choiceKey]: view.chosen };
    const out = {};
    for (const [key, input] of view.inputs) out[key] = input.value;
    return out;
  };

  view.setAnswers = (answers) => {
    if (isChoice()) {
      const value = answers[view.choiceKey] || '';
      if (view.choiceButtons.has(value)) setChoice(value);
      return;
    }
    for (const [key, input] of view.inputs) {
      input.value = answers[key] || '';
      input.dispatchEvent(new Event('input'));
    }
  };

  view.allFilled = () => Object.values(view.answers()).every((v) => String(v).trim());

  // Ergebnis der Prüfung aus Python ({ok, fields}) anzeigen. Bei Auswahl-Aufgaben wird nur die
  // gewählte Option gefärbt und bleibt gewählt; die richtige zeigt erst „Lösung zeigen“ (reveal).
  view.evaluate = (result, { doFlash = true, mark = true } = {}) => {
    view.lastCheck = result;
    if (!mark) return result.ok;
    const answers = view.answers();
    for (const fld of view.task.fields) {
      const ok = !!result.fields[fld.key];
      if (['bool', 'choice'].includes(fld.kind)) {
        const chosen = answers[fld.key] || '';
        for (const [value, btn] of view.choiceButtons) setState(btn, value === chosen ? (ok ? 'ok' : 'bad') : '');
      } else {
        setState(view.inputs.get(fld.key), ok ? 'ok' : 'bad');
      }
    }
    if (doFlash) flash(el, result.ok);
    return result.ok;
  };

  // Grün/Rot je Feld bzw. Auswahlknopf – für den Verlauf (wird 1:1 wiederhergestellt, nicht neu geprüft)
  view.marks = () => {
    const out = {};
    for (const [key, elm] of markable()) { const m = markOf(elm); if (m) out[key] = m; }
    return out;
  };
  view.restoreMarks = (marks) => {
    for (const [key, elm] of markable()) setState(elm, (marks && marks[key]) || '');
  };

  view.showFeedback = (text, ok) => {
    feedback.textContent = text;
    stateText(feedback, ok === true ? 'ok' : (ok === false ? 'bad' : 'accent'));
    feedback.hidden = false;
  };

  view.hideFeedback = () => { feedback.hidden = true; };
  view.feedbackState = () => (feedback.hidden ? null : { text: feedback.textContent, ok: feedback.classList.contains('state-ok') ? true : (feedback.classList.contains('state-bad') ? false : null) });

  // Lösung zeigen: falsche/leere Felder bekommen die richtige Antwort, alles wird grün. `result` ist
  // eine frische Prüfung der aktuellen Eingaben (eine Korrektur nach der letzten Prüfung zählt mit).
  // Bei Auswahl-Aufgaben wird die richtige Option grün, eine falsche Wahl bleibt rot.
  view.reveal = (expected, result = null) => {
    const answers = view.answers();
    for (const fld of view.task.fields) {
      if (['bool', 'choice'].includes(fld.kind)) {
        const chosen = answers[fld.key] || '';
        for (const [value, btn] of view.choiceButtons) setState(btn, value === fld.expected ? 'ok' : (value === chosen ? 'bad' : ''));
        continue;
      }
      const input = view.inputs.get(fld.key);
      if (!(result && result.fields[fld.key])) input.value = expected ? expected[fld.key] : fld.expected;
      setState(input, 'ok');
    }
    view.setLocked(true);
  };

  view.setLocked = (locked) => {
    view.locked = locked;
    for (const input of view.inputs.values()) input.readOnly = locked;
    for (const btn of view.choiceButtons.values()) btn.disabled = locked;
  };

  view.showHint = () => {
    if (!view.task) return;
    hintText.textContent = view.task.hint;
    hintBox.hidden = false;
  };

  view.focusFirst = ({ keyboard = false } = {}) => {
    // Auf Touch-Geräten nicht automatisch fokussieren (sonst springt die Tastatur hoch)
    if (!keyboard && matchMedia('(pointer: coarse)').matches) return;
    if (isChoice()) { const first = view.choiceButtons.values().next().value; first && first.focus(); return; }
    const first = view.inputs.values().next().value;
    if (first) first.focus();
  };

  // nach einer falschen Antwort: Fokus auf das erste rot markierte Feld, Inhalt markiert (nichts gelöscht)
  view.focusFirstWrong = ({ keyboard = false } = {}) => {
    if (!keyboard && matchMedia('(pointer: coarse)').matches) return;
    for (const elm of markable().values()) {
      if (markOf(elm) === 'bad') {
        elm.focus();
        if (elm.tagName === 'INPUT') elm.select();
        return;
      }
    }
    view.focusFirst({ keyboard });
  };

  Object.defineProperty(view, 'isChoice', { get: isChoice });
  return view;
}
