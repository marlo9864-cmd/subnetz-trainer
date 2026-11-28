// Prüfungsmodus: Thema wählen, feste Anzahl Aufgaben, optionales Zeitlimit, Auswertung erst am Ende.
import { h, clear, card, cardHead, badge, button, segmented, kpiTile, divider, icon, fadeIn, fmtTime, setState, stateText } from '../ui.js';
import { createTaskView } from '../taskview.js';

export function createExamPage(ctx) {
  const { meta, py, settings, stats, navigate } = ctx;
  const page = h('section', { class: 'page', id: 'page-pruefung' });
  page.append(h('div', { class: 'page-head' }, h('h1', { text: 'Prüfungsmodus' }),
    h('p', { class: 'subtitle', text: 'Wie in der Klausur: keine Hinweise, Auswertung erst am Ende.' })));

  let items = [];
  let tasks = [];
  let index = 0;
  let startedAt = 0;
  let deadline = 0;
  let difficulty = settings.difficulty;
  let topicKey = settings.topic;
  let run = 0;
  let timer = null;
  let state = 'start'; // start | running | result
  let busy = false;

  // ---------------------------------------------------------------- Start
  const topicSwitch = segmented(meta.topics.map((t) => ({ key: t.key, label: t.short, icon: t.icon })), settings.topic, (key) => {
    if (key !== settings.topic) settings.topic = key;
    refreshStart();
  });
  const startInfo = h('p', { class: 'muted', style: { margin: 0 } });
  const tileCount = kpiTile('Aufgaben', 'target');
  const tileTime = kpiTile('Zeitlimit', 'timer');
  const tileDiff = kpiTile('Schwierigkeit', 'flame');
  const startCard = card('',
    h('div', { class: 'card-head' }, icon('pruefung', 26), h('h2', { class: 'card-title grow', text: 'Bereit für die Prüfung?' }), topicSwitch.el),
    startInfo,
    h('div', { class: 'tiles' }, tileCount.el, tileTime.el, tileDiff.el),
    divider(),
    h('div', { class: 'row' }, h('span', { class: 'faint grow', text: 'Anzahl, Zeit und Aufgabentypen änderst du unter „Einstellungen“.' }),
      button('Prüfung starten', { variant: 'primary', iconName: 'play', onClick: start })));
  const startView = h('div', null, startCard);

  function refreshStart() {
    const topic = settings.topicMeta(settings.topic);
    topicSwitch.set(topic.key);
    const variants = settings.variantsFor(topic.key);
    const kinds = settings.kindsFor(topic.key).map((k) => {
      const kind = topic.kinds.find((x) => x.key === k);
      const names = (variants[k] || []).map((v) => (kind.variants.find((x) => x.key === v) || { title: v }).title);
      return names.length ? `${kind.title} (${names.join(', ')})` : kind.title;
    });
    tileCount.setText(String(settings.examCount));
    tileTime.setText(settings.examMinutes ? `${settings.examMinutes} min` : 'keins');
    tileDiff.setText(meta.difficulties[settings.difficulty]);
    const source = kinds.length === 1 ? 'einem Aufgabentyp' : `${kinds.length} Aufgabentypen`;
    startInfo.textContent = `Thema ${topic.title}: ${settings.examCount} zufällige Aufgaben aus ${source}: ${kinds.join(', ')}. `
      + 'Enter bestätigt die Antwort und springt zur nächsten Aufgabe. Ob eine Antwort richtig war, siehst du erst in der Auswertung am Ende.';
  }

  // ---------------------------------------------------------------- Laufend
  const progressLbl = h('h2', { class: 'card-title', text: 'Frage 1 von 10' });
  const topicBadge = badge('');
  const answeredBadge = badge('0 beantwortet', 'neutral');
  const timerLbl = h('span', { class: 'mono', text: '10:00' });
  const timerBox = h('span', { class: 'row', style: { gap: '6px' } }, icon('timer', 18), timerLbl);
  const progressFill = h('div');
  const progress = h('div', { class: 'progress' }, progressFill);
  const progressCard = card('', h('div', { class: 'row' }, progressLbl, h('span', { class: 'grow' }), topicBadge, answeredBadge, timerBox), progress);
  progressCard.style.padding = '20px';

  const view = createTaskView({ fieldKinds: meta.fieldKinds, difficulties: meta.difficulties, settings, onSubmit: submit, onHint: () => {} });
  const btnAbort = button('Abbrechen', { variant: 'ghost', onClick: abort });
  const btnSkip = button('Überspringen', { onClick: skip });
  const btnSubmit = button('Antwort abgeben', { variant: 'primary', iconName: 'arrow_right', onClick: submit });
  view.actions.append(btnAbort, h('span', { class: 'spacer' }), btnSkip, btnSubmit);
  const runningView = h('div', { class: 'page', style: { padding: 0 } }, progressCard, view.el);

  async function start() {
    if (busy) return;
    busy = true;
    try {
      run += 1;
      difficulty = settings.difficulty;
      topicKey = settings.topic;
      const kinds = settings.kindsFor(topicKey);
      tasks = [];
      const variants = settings.variantsFor(topicKey);
      for (let i = 0; i < settings.examCount; i++) tasks.push(await py.generate(topicKey, difficulty, kinds, variants));
      items = [];
      index = 0;
      startedAt = performance.now();
      deadline = settings.examMinutes ? startedAt + settings.examMinutes * 60000 : 0;
      timerBox.hidden = !settings.examMinutes;
      topicBadge.textContent = settings.topicMeta(topicKey).title;
      setState(progress, '');
      progressFill.style.width = '0%';
      setView('running');
      showCurrent(false);
      if (timer) clearInterval(timer);
      timer = setInterval(tick, 500);
      tick();
    } finally {
      busy = false;
    }
  }

  function showCurrent(animate = true) {
    const t = tasks[index];
    view.setTask(t, animate && settings.animations);
    progressLbl.textContent = `Frage ${index + 1} von ${tasks.length}`;
    answeredBadge.textContent = `${items.length} von ${tasks.length} beantwortet`;
    progressFill.style.width = `${(index / tasks.length) * 100}%`;
    btnSubmit.disabled = false;
    btnSkip.disabled = false;
    view.focusFirst();
    window.scrollTo({ top: 0 });
  }

  function tick() {
    if (!deadline) return;
    const remaining = Math.max(0, deadline - performance.now()) / 1000;
    timerLbl.textContent = fmtTime(Math.ceil(remaining));
    stateText(timerLbl, remaining <= 30 ? 'bad' : (remaining <= 60 ? 'warn' : ''));
    if (remaining <= 0 && state === 'running') finish(true);
  }

  async function submit() {
    if (state !== 'running' || view.locked || busy) return;
    if (!view.allFilled()) { view.showFeedback('Bitte alle Felder ausfüllen – oder überspringen.', null); return; }
    busy = true;
    try {
      const given = view.answers();
      const result = await py.check(tasks[index], given);
      // Klausur-Charakter: keine Grün/Rot-Färbung, Auswertung erst am Ende
      view.evaluate(result, { doFlash: false, mark: false });
      view.showFeedback('Antwort gespeichert.', null);
      const t = tasks[index];
      items.push({ task: t, answers: given, ok: result.ok, skipped: false, unanswered: false });
      stats.recordAttempt(t.kind, result.ok, 'pruefung', t.difficulty, 0, t.variant || '', (t.data && t.data.item) || '');
      view.setLocked(true);
      btnSubmit.disabled = true;
      btnSkip.disabled = true;
      const myRun = run;
      setTimeout(() => { if (myRun === run) advance(); }, settings.animations ? 650 : 0);
    } finally {
      busy = false;
    }
  }

  function skip() {
    if (state !== 'running' || busy) return;
    const t = tasks[index];
    items.push({ task: t, answers: view.answers(), ok: false, skipped: true, unanswered: false });
    stats.recordAttempt(t.kind, false, 'pruefung', t.difficulty, 0, t.variant || '', (t.data && t.data.item) || '');
    advance();
  }

  function advance() {
    if (state !== 'running') return;
    index += 1;
    if (index >= tasks.length) finish(false);
    else showCurrent();
  }

  function abort() {
    run += 1;
    if (timer) { clearInterval(timer); timer = null; }
    setView('start');
    refreshStart();
  }

  // ---------------------------------------------------------------- Ergebnis
  const resultTitle = h('h2', { class: 'card-title grow', text: 'Ergebnis' });
  const resultTopic = badge('', 'neutral');
  const resultBadge = badge('Bestanden', 'ok');
  const resScore = kpiTile('Richtig', 'check');
  const resPct = kpiTile('Trefferquote', 'target');
  const resTime = kpiTile('Benötigte Zeit', 'timer');
  const resultFill = h('div');
  const resultProgress = h('div', { class: 'progress' }, resultFill);
  const resultCard = card('',
    h('div', { class: 'card-head' }, icon('trophy', 26), resultTitle, resultTopic, resultBadge),
    h('div', { class: 'tiles' }, resScore.el, resPct.el, resTime.el),
    resultProgress,
    h('div', { class: 'actions', style: { justifyContent: 'flex-end' } },
      button('Zum Üben', { iconName: 'uebung', onClick: () => navigate('ueben') }),
      button('Neue Prüfung', { variant: 'primary', iconName: 'refresh', onClick: abort })));
  const reviewList = h('div', { class: 'list' });
  const reviewCard = card('', h('h2', { class: 'card-title', text: 'Alle Aufgaben im Überblick' }), reviewList);
  const resultView = h('div', { class: 'page', style: { padding: 0 } }, resultCard, reviewCard);

  function finish(timeout) {
    if (timer) { clearInterval(timer); timer = null; }
    while (items.length < tasks.length) {
      items.push({ task: tasks[items.length], answers: {}, ok: false, skipped: false, unanswered: true }); // nicht mehr erreicht = falsch
    }
    index = tasks.length;
    const seconds = (performance.now() - startedAt) / 1000;
    const score = items.filter((i) => i.ok).length;
    const total = items.length;
    const pct = total ? (score / total) * 100 : 0;
    stats.recordExam(score, total, seconds, difficulty, topicKey);

    const passed = pct >= 60;
    const pctShown = Math.floor(pct); // abrunden, damit nie „60 %“ neben „Nicht bestanden“ steht
    resultTitle.textContent = timeout ? 'Zeit abgelaufen' : (pct >= 85 ? 'Sehr gut!' : (passed ? 'Geschafft' : 'Noch nicht ganz'));
    resultTopic.textContent = settings.topicMeta(topicKey).title;
    resultBadge.textContent = passed ? 'Bestanden' : 'Nicht bestanden';
    setState(resultBadge, passed ? 'ok' : 'bad');
    resScore.setText(`${score} / ${total}`);
    resPct.setText(`${pctShown} %`);
    resTime.setText(fmtTime(seconds));
    setState(resultProgress, passed ? 'ok' : 'bad');
    resultFill.style.transition = 'none';
    resultFill.style.width = '0%';

    clear(reviewList);
    items.forEach((item, n) => reviewList.append(reviewRow(n + 1, item)));

    setView('result');
    window.scrollTo({ top: 0 });
    fadeIn(resultCard);
    setTimeout(() => {
      resultFill.style.transition = settings.animations ? 'width 700ms cubic-bezier(0.33, 1, 0.68, 1)' : 'none';
      resultFill.style.width = `${pct}%`;
    }, 150);
  }

  function shown(fld, value) {
    if (!value) return '–';
    if (fld.kind === 'bool' || fld.kind === 'choice') {
      const found = fld.choices.find((c) => c[0] === value);
      return found ? found[1] : value;
    }
    return value;
  }

  function reviewRow(n, item) {
    const t = item.task;
    const extra = (t.given || []).map(([k, v]) => `  ·  ${k}: ${v}`).join('');
    const expected = t.fields.map((f) => `${f.label}: ${shown(f, f.expected)}`).join('  ·  ');
    const given = t.fields.map((f) => `${f.label}: ${shown(f, item.answers[f.key] || '')}`).join('  ·  ');
    const col = h('div', { class: 'col' }, h('span', { class: 'mono', text: `${t.kind_label || t.kind}  ·  ${t.display}${extra}` }));
    let state;
    let label;
    if (item.ok) {
      col.append(h('span', { class: 'faint', text: `Richtig: ${expected}` }));
      state = 'ok'; label = 'Richtig';
    } else {
      const own = item.unanswered ? 'Nicht mehr erreicht' : (item.skipped ? 'Übersprungen' : `Deine Antwort: ${given}`);
      col.append(h('span', { class: 'faint', text: `${own}   →   Richtig: ${expected}` }));
      state = item.unanswered || item.skipped ? 'neutral' : 'bad';
      label = item.unanswered ? 'Nicht erreicht' : (item.skipped ? 'Übersprungen' : 'Falsch');
    }
    return h('div', { class: 'list-row' }, h('span', { class: 'num', text: String(n).padStart(2, '0') }), col, badge(label, state));
  }

  // ---------------------------------------------------------------- Ansichten
  const views = { start: startView, running: runningView, result: resultView };
  for (const v of Object.values(views)) { v.hidden = true; page.append(v); }
  function setView(name) {
    state = name;
    for (const [k, v] of Object.entries(views)) v.hidden = k !== name;
  }
  setView('start');
  refreshStart();

  return {
    el: page,
    key: 'pruefung',
    show() {
      if (state === 'start') refreshStart();
      else if (state === 'running') view.focusFirst();
    },
    get state() { return state; },
    start, finish, abort, submit, skip,
  };
}
