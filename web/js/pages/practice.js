// Seite „Üben“: Thema wählen, Aufgabe lösen, Hinweis, Lösungsweg in Schritt-Karten, Verlauf vor/zurück.
import { h, clear, card, badge, button, segmented, stepCard, fadeIn, setState } from '../ui.js';
import { createTaskView } from '../taskview.js';

const HISTORY_LIMIT = 50;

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

  // Kopfzeile
  const topicSwitch = segmented(meta.topics.map((t) => ({ key: t.key, label: t.short, icon: t.icon })), settings.topic, onTopicSelected);
  const sessionBadge = badge('Sitzung 0 / 0', 'neutral');
  const streakBadge = badge('Serie 0');
  const subtitle = h('p', { class: 'subtitle' });
  page.append(h('div', { class: 'page-head' }, h('h1', { text: 'Üben' }),
    h('div', { class: 'controls' }, topicSwitch.el, sessionBadge, streakBadge), subtitle));

  // Aufgabenkarte
  const view = createTaskView({ fieldKinds: meta.fieldKinds, difficulties: meta.difficulties, settings, onSubmit: onSubmit, onHint: () => view.showHint() });
  const positionBadge = badge('', 'neutral');
  positionBadge.title = 'Position im Verlauf – mit „Zurück“ (Alt + ←) blätterst du zu früheren Aufgaben';
  view.topRight.append(positionBadge);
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
      const t = await py.generate(settings.topic, settings.difficulty, settings.kinds);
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
        stats.recordAttempt(task.kind, ok, 'uebung', task.difficulty, (performance.now() - started) / 1000);
        recorded = true;
        sessionTotal += 1;
        sessionOk += ok ? 1 : 0;
        refreshBadges();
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
      if (!task || task.topic !== settings.topic || task.difficulty !== settings.difficulty || !settings.kinds.includes(task.kind)) {
        await newTask(false);
      }
      refreshBadges();
      view.focusFirst();
    },
    refreshBadges,
    goBack,
    next: () => newTask(),
    get task() { return task; },
  };
}
