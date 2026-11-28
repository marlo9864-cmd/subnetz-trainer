// Seite „Üben“: Thema wählen, Aufgabe lösen, Hinweis, Lösungsweg in Schritt-Karten, Verlauf vor/zurück.
import { h, clear, card, badge, button, segmented, stepCard, fadeIn, setState, icon, toast } from '../ui.js';
import { createTaskView } from '../taskview.js';
import { openKindSheet, selectionSummary, focusText, focusDetails, applyWeaknesses, WEAK_HINT } from '../kindpicker.js';
import { cleanVariants, selectionContains, progressText, stageAdvice } from '../store.js';

const HISTORY_LIMIT = 50;
// falsch beantwortete Einträge kommen als 3. bis 5. neue Aufgabe danach noch einmal (wie ui/pages/practice.py)
const RETRY_AFTER = [3, 5];
const RETRY_GIVEN = ['Noch einmal', 'vorhin falsch beantwortet'];

export function createRetryQueue(random = Math.random) {
  const queue = {
    pending: [],
    count: 0, // neu erzeugte Aufgaben dieser Sitzung
    noteWrong(t) {
      const item = t.data && t.data.item;
      if (!item || queue.pending.some((p) => p.kind === t.kind && p.item === item)) return;
      const [lo, hi] = RETRY_AFTER;
      queue.pending.push({ topic: t.topic, kind: t.kind, item, difficulty: t.difficulty, due: queue.count + lo + Math.floor(random() * (hi - lo + 1)) });
    },
    nextDue(topic, kinds) {
      queue.count += 1;
      queue.pending = queue.pending.filter((p) => p.topic === topic && kinds.includes(p.kind));
      const i = queue.pending.findIndex((p) => p.due <= queue.count);
      return i < 0 ? null : queue.pending.splice(i, 1)[0];
    },
  };
  return queue;
}

// Rückmeldung nach einer falschen Antwort (gleicher Text wie ui/pages/practice.py)
function wrongFeedback(tries, isChoice) {
  const head = tries <= 1 ? 'Leider nicht richtig.' : `Leider nicht richtig (${tries}. Versuch).`;
  const todo = isChoice ? 'Wähle eine andere Antwort' : 'Korrigiere die rot markierten Felder';
  return `${head} ${todo} und prüfe erneut – oder lass dir die Lösung zeigen.`;
}

function sameAnswers(a, b) {
  if (!a || !b) return false;
  const keys = Object.keys(a);
  return keys.length === Object.keys(b).length && keys.every((k) => a[k] === b[k]);
}

export function createPracticePage(ctx) {
  const { meta, py, settings, stats, bus } = ctx;
  const page = h('section', { class: 'page', id: 'page-ueben' });

  let task = null;
  let phase = 'answering'; // answering | wrong | done
  let recorded = false;
  let tries = 0;        // Prüfversuche mit geänderter Antwort
  let checked = null;   // Antworten der letzten Prüfung
  let started = performance.now();
  let sessionTotal = 0;
  let sessionOk = 0;
  const history = [];
  let histIndex = -1;
  let autoTimer = null;
  let busy = false;

  // Kopfzeile rechts: Themen-Umschalter und daneben „Aufgaben wählen“
  const topicSwitch = segmented(meta.topics.map((t) => ({ key: t.key, label: t.short, icon: t.icon })), settings.topic, onTopicSelected);
  const btnPick = button('Aufgaben wählen', { iconName: 'sliders', onClick: () => openPicker(), title: 'Aufgabentypen und Unterkategorien des Themas wählen (gilt auch für die Prüfung)' });
  const subtitle = h('p', { class: 'subtitle' });
  page.append(h('div', { class: 'page-head' }, h('h1', { text: 'Üben' }),
    h('div', { class: 'controls' }, topicSwitch.el, btnPick), subtitle));

  // Zeile darunter: aktuelle Auswahl bzw. Fokus-Chip, rechts Sitzung und Serie
  const selectionText = h('span', { class: 'selection' });
  const chipText = h('span');
  const chip = h('span', { class: 'chip', hidden: true }, chipText,
    h('button', { type: 'button', title: 'Fokus beenden – vorige Auswahl wiederherstellen', 'aria-label': 'Fokus beenden', onClick: () => endFocus() }, icon('x', 16)));
  const sessionBadge = badge('Sitzung 0 / 0', 'neutral');
  const streakBadge = badge('Serie 0');
  page.append(h('div', { class: 'pick-row' }, selectionText, chip, h('span', { class: 'spacer' }), sessionBadge, streakBadge));
  let sheet = null;

  // Lernstand je Gruppe (nur bei Themen mit item_groups), daneben „… sitzt – weiter mit …“
  const progressText_ = h('span', { class: 'progress-text', title: 'Ein Eintrag gilt als sicher, wenn die letzten drei Antworten dazu richtig waren' });
  const btnAdvance = button('weiter', { variant: 'chip', iconName: 'arrow_right', cls: 'small', onClick: () => advanceStage() });
  const progressRow = h('div', { class: 'progress-row', hidden: true }, progressText_, btnAdvance);
  page.append(progressRow);
  let advice = null;
  const retry = createRetryQueue();

  // Aufgabenkarte
  const view = createTaskView({ fieldKinds: meta.fieldKinds, difficulties: meta.difficulties, settings, onSubmit: onSubmit, onHint: () => view.showHint() });
  const btnFocus = button('Nur diesen Typ üben', { variant: 'ghost', iconName: 'target', cls: 'small', onClick: () => focusCurrent(), title: 'Auswahl auf Typ und Unterkategorie dieser Aufgabe setzen – ✕ am Fokus-Chip stellt sie wieder her' });
  const positionBadge = badge('', 'neutral');
  positionBadge.title = 'Position im Verlauf – mit „Zurück“ (Alt + ←) blätterst du zu früheren Aufgaben';
  view.topRight.append(btnFocus, positionBadge);
  page.append(view.el);

  const btnBack = button('Zurück', { variant: 'ghost', iconName: 'arrow_left', onClick: goBack, cls: 'back-btn', title: 'Vorige Aufgabe (Alt + ←)' });
  const btnHint = button('Hinweis', { variant: 'ghost', iconName: 'lightbulb', onClick: () => view.showHint(), title: 'Taste H' });
  const btnSkip = button('Überspringen', { onClick: () => newTask() });
  const btnSolution = button('Lösung zeigen', { iconName: 'eye', onClick: () => showSolution({ reveal: true }) });
  const btnCheck = button('Prüfen', { variant: 'primary', iconName: 'check', onClick: onSubmit });
  const btnNext = button('Nächste Aufgabe', { variant: 'primary', iconName: 'arrow_right', onClick: () => newTask(), title: 'Alt + →' });
  view.actions.append(btnBack, btnHint, h('span', { class: 'spacer' }), btnSolution, btnSkip, btnCheck, btnNext);

  // Lösungsweg
  const summary = h('span', { class: 'summary' });
  const stepsBox = h('div', { class: 'steps' });
  let stepCards = [];
  const solutionCard = card('solution',
    h('div', { class: 'row' }, h('h2', { class: 'card-title grow', text: 'Lösungsweg' }), summary),
    stepsBox,
    h('div', { class: 'row', style: { justifyContent: 'flex-end' } }, button('Alle Schritte aufklappen', { variant: 'ghost', onClick: () => stepCards.forEach((s) => s.setOpen(true)) })));
  solutionCard.hidden = true;
  page.append(solutionCard);

  // ---------------------------------------------------------------- Thema
  function applyTopic() {
    const topic = settings.topicMeta(settings.topic);
    topicSwitch.set(topic.key);
    subtitle.textContent = `${topic.title}: ${topic.subtitle}`;
    refreshSelection();
  }

  // ---------------------------------------------------------------- Auswahl, Fokus
  function refreshSelection() {
    const topic = settings.topicMeta(settings.topic);
    const focus = settings.focusActive(topic.key);
    chip.hidden = !focus;
    selectionText.hidden = !!focus;
    if (focus) {
      chipText.textContent = focusText(topic, focus);
      chip.title = `${focusDetails(topic, focus)}\n\n✕ stellt die vorige Auswahl wieder her`;
    }
    selectionText.textContent = selectionSummary(topic, settings.kinds, settings.variants);
    updateFocusButton();
    refreshProgress();
  }

  function refreshProgress() {
    // Lernstand-Zeile und „… sitzt – weiter mit …“ (nur für Themen mit Lernstand-Gruppen)
    const topic = settings.topicMeta(settings.topic);
    const progress = stats.itemProgress(topic.key);
    progressRow.hidden = !progress.length;
    advice = progress.length ? stageAdvice(topic, progress, settings.kinds, settings.variants, settings.difficulty) : null;
    if (!progress.length) return;
    progressText_.textContent = 'Lernstand: ' + progressText(progress);
    btnAdvance.hidden = !advice;
    if (advice) btnAdvance.lastChild.textContent = advice.text;
  }

  function advanceStage() {
    // nächste Gruppe wählen: Unterkategorien aller Stufen-Typen bzw. Schwierigkeit eine Stufe höher
    if (!advice) return;
    const key = settings.topic;
    if (settings.focusActive(key)) settings.clearFocus(key, false);
    if (advice.variants) settings.setVariants(key, advice.variants);
    else if (advice.difficulty) settings.difficulty = advice.difficulty;
    refreshSelection();
    newTask();
  }

  function updateFocusButton() {
    if (!task) { btnFocus.hidden = true; return; }
    const wanted = cleanVariants(settings.topicMeta(task.topic), task.variant ? { [task.kind]: [task.variant] } : {});
    const kinds = settings.kindsFor(task.topic);
    const same = kinds.length === 1 && kinds[0] === task.kind && JSON.stringify(settings.variantsFor(task.topic)) === JSON.stringify(wanted);
    btnFocus.hidden = same;
  }

  const matchesSelection = (t) => selectionContains(settings.kinds, settings.variants, t.kind, t.variant || '');

  function openPicker() {
    if (sheet) return;
    const btnWeak = button('Schwächen üben', {
      variant: 'ghost', iconName: 'flame', title: 'Die drei schwächsten Typen/Unterkategorien dieses Themas laut Statistik üben',
      onClick: () => {
        if (applyWeaknesses(stats, settings, settings.topic)) { if (sheet) sheet.close(); } else toast(WEAK_HINT, { duration: 8000 });
      },
    });
    sheet = openKindSheet({
      topic: settings.topicMeta(settings.topic), settings, anchor: btnPick, extra: [btnWeak],
      onClose: () => {
        sheet = null;
        refreshSelection();
        if (task && (task.topic !== settings.topic || !matchesSelection(task))) newTask();
      },
    });
  }

  function focusCurrent() {
    // „Nur diesen Typ üben“: Auswahl auf Typ + Unterkategorie der angezeigten Aufgabe
    if (!task) return;
    settings.setFocus(task.topic, task.kind, task.variant || '');
    refreshSelection();
  }

  function endFocus() {
    // ✕ am Fokus-Chip: vorige Auswahl wiederherstellen
    settings.clearFocus(settings.topic);
    refreshSelection();
    if (task && !matchesSelection(task)) newTask();
  }

  function onTopicSelected(key) {
    if (key === settings.topic) return;
    settings.topic = key;
    applyTopic();
    bus.emit('topic', key);
    newTask();
  }

  // ---------------------------------------------------------------- Verlauf
  function saveCurrent() {
    if (!task || histIndex < 0 || histIndex >= history.length) return;
    const entry = history[histIndex];
    entry.answers = view.answers();
    entry.phase = phase;
    entry.locked = view.locked;
    entry.recorded = recorded;
    entry.solutionShown = !solutionCard.hidden;
    entry.started = started;
    entry.feedback = view.feedbackState();
    entry.marks = view.marks();
    entry.tries = tries;
    entry.checked = checked;
  }

  async function showEntry(entry, animate) {
    stopAuto();
    task = entry.task;
    recorded = entry.recorded;
    tries = entry.tries || 0;
    checked = entry.checked || null;
    started = entry.started || performance.now();
    view.setTask(entry.task, animate);
    view.setAnswers(entry.answers || {});
    solutionCard.hidden = true;
    // Markierung wie gespeichert – NICHT neu prüfen, sonst verriete eine halb fertige Korrektur
    // schon vor dem Prüfen, ob sie stimmt
    view.restoreMarks(entry.marks || {});
    if (entry.locked) view.setLocked(true);
    if (entry.feedback) view.showFeedback(entry.feedback.text, entry.feedback.ok);
    if (entry.solutionShown) await showSolution({});
    setPhase(entry.phase);
    if (entry.phase === 'wrong') view.focusFirstWrong(); else view.focusFirst();
    bus.emit('prefix', await py.cheatsheetPrefix(task));
    window.scrollTo({ top: 0 });
    updatePosition();
    updateFocusButton();
  }

  function goBack() {
    if (histIndex <= 0 || busy) return;
    saveCurrent();
    histIndex -= 1;
    showEntry(history[histIndex], true);
  }

  function updatePosition() {
    const total = history.length;
    btnBack.disabled = histIndex <= 0;
    positionBadge.hidden = total <= 1;
    positionBadge.textContent = `Aufgabe ${histIndex + 1} von ${total}`;
    const forward = histIndex < total - 1;
    btnNext.lastChild.textContent = forward ? 'Weiter' : 'Nächste Aufgabe';
    btnSkip.textContent = forward ? 'Weiter' : 'Überspringen';
  }

  // ---------------------------------------------------------------- Ablauf
  function setPhase(p) {
    phase = p;
    const answering = p === 'answering';
    const wrong = p === 'wrong';
    const done = p === 'done';
    // Nach einer falschen Antwort bleibt alles bearbeitbar: „Erneut prüfen“ statt „Weiter“,
    // Enter im Feld prüft erneut. Erst nach dem Lösen geht Enter zur nächsten Aufgabe.
    btnHint.hidden = !(answering || wrong);
    btnSkip.hidden = !(answering || wrong);
    btnCheck.hidden = !(answering || wrong);
    btnCheck.lastChild.textContent = wrong ? 'Erneut prüfen' : 'Prüfen';
    btnSolution.hidden = !(wrong || (done && solutionCard.hidden));
    btnNext.hidden = !done;
    if (done && !matchMedia('(pointer: coarse)').matches) btnNext.focus();
    updatePosition();
  }

  function stopAuto() {
    if (autoTimer) { clearTimeout(autoTimer); autoTimer = null; }
  }

  async function newTask(animate = true) {
    if (busy) return;
    stopAuto();
    saveCurrent();
    if (histIndex >= 0 && histIndex < history.length - 1) {
      histIndex += 1;
      await showEntry(history[histIndex], animate);
      return;
    }
    busy = true;
    try {
      let t = null;
      const due = retry.nextDue(settings.topic, settings.kinds);
      if (due) { // falsch beantworteten Eintrag noch einmal stellen
        t = await py.generateItem(due.topic, due.kind, due.item, settings.difficulty);
        if (t) t.given.push([...RETRY_GIVEN]);
      }
      if (!t) t = await py.generate(settings.topic, settings.difficulty, settings.kinds, settings.variants);
      history.push({ task: t, answers: {}, phase: 'answering', locked: false, recorded: false, solutionShown: false, started: performance.now(), feedback: null, marks: {}, tries: 0, checked: null });
      if (history.length > HISTORY_LIMIT) history.shift();
      histIndex = history.length - 1;
      task = t;
      recorded = false;
      tries = 0;
      checked = null;
      started = performance.now();
      view.setTask(t, animate && settings.animations);
      solutionCard.hidden = true;
      setPhase('answering');
      updateFocusButton();
      view.focusFirst();
      bus.emit('prefix', await py.cheatsheetPrefix(t));
      window.scrollTo({ top: 0 });
    } finally {
      busy = false;
    }
  }

  async function onSubmit() {
    if (!task || busy) return;
    if (view.locked) { newTask(); return; }
    if (!view.allFilled()) { view.showFeedback('Bitte alle Felder ausfüllen.', null); return; }
    busy = true;
    try {
      const answers = view.answers();
      const result = await py.check(task, answers);
      const ok = view.evaluate(result);
      if (!sameAnswers(answers, checked)) { // unverändert erneut abschicken ist kein neuer Versuch
        tries += 1;
        checked = answers;
      }
      if (!recorded) { // Statistik: nur der erste Prüfversuch zählt
        stats.recordAttempt(task.kind, ok, 'uebung', task.difficulty, (performance.now() - started) / 1000, task.variant || '', (task.data && task.data.item) || '');
        if (!ok) retry.noteWrong(task);
        recorded = true;
        sessionTotal += 1;
        sessionOk += ok ? 1 : 0;
        refreshBadges();
        refreshProgress();
      }
      if (ok) {
        const solution = await py.solve(task);
        view.showFeedback((tries <= 1 ? 'Richtig! ' : `Richtig (${tries}. Versuch)! `) + solution.summary, true);
        view.setLocked(true);
        setPhase('done');
        if (settings.autoNext) autoTimer = setTimeout(() => newTask(), 1100);
      } else {
        // Lösung NICHT automatisch zeigen – sonst wäre „Erneut prüfen“ nur Abschreiben
        view.showFeedback(wrongFeedback(tries, view.isChoice), false);
        setPhase('wrong');
        view.focusFirstWrong();
      }
    } finally {
      busy = false;
    }
  }

  async function showSolution({ reveal = false }) {
    if (!task) return;
    stopAuto();
    const solution = await py.solve(task);
    if (reveal && !view.locked) {
      view.reveal(solution.answers, await py.check(task, view.answers()));
      view.showFeedback('Lösung eingetragen: ' + solution.summary, null);
    }
    summary.textContent = solution.summary;
    clear(stepsBox);
    stepCards = solution.steps.map((step, i) => stepCard(i + 1, step.title, step.text, step.bits, false));
    for (const s of stepCards) stepsBox.append(s.el);
    if (solutionCard.hidden) {
      solutionCard.hidden = false;
      fadeIn(solutionCard);
    }
    setPhase(view.locked ? 'done' : 'wrong');
  }

  function refreshBadges() {
    sessionBadge.textContent = `Sitzung ${sessionOk} / ${sessionTotal}`;
    const streak = stats.currentStreak();
    streakBadge.textContent = `Serie ${streak}`;
    setState(streakBadge, streak >= 3 ? 'ok' : '');
  }

  page.addEventListener('keydown', (e) => {
    if (e.altKey && e.key === 'ArrowLeft') { e.preventDefault(); goBack(); }
    else if (e.altKey && e.key === 'ArrowRight') { e.preventDefault(); newTask(); }
  });

  applyTopic();
  refreshBadges();

  return {
    el: page,
    key: 'ueben',
    async show() {
      applyTopic();
      if (!task || task.topic !== settings.topic || task.difficulty !== settings.difficulty || !matchesSelection(task)) {
        await newTask(false);
      }
      refreshBadges();
      view.focusFirst();
    },
    refreshBadges,
    refreshSelection,
    goBack,
    next: () => newTask(),
    get task() { return task; },
  };
}
