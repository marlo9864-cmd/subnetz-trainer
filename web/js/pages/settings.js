// Einstellungen: Darstellung, Thema und Aufgabentypen, Prüfung, Daten (Export/Import), Tastatur, Installation.
import { h, clear, card, cardHead, button, segmented, toggle, stepper, checkbox, divider, icon, toast } from '../ui.js';
import { storageInfo } from '../store.js';
import { runtime } from '../bridge.js';
import { BUILD } from '../build-info.js';

function settingRow(text, control, hint = '') {
  return h('div', { class: 'setting' },
    h('div', { class: 'txt' }, h('div', { text }), hint ? h('small', { text: hint }) : null),
    control);
}

export function isIos() {
  return /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
}

export function isStandalone() {
  return window.navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;
}

export function createSettingsPage(ctx) {
  const { meta, settings, stats, bus, applyTheme } = ctx;
  const page = h('section', { class: 'page', id: 'page-einstellungen' });
  page.append(h('div', { class: 'page-head' }, h('h1', { text: 'Einstellungen' }),
    h('p', { class: 'subtitle', text: 'Passe Darstellung, Thema, Schwierigkeit und Prüfungsmodus an.' })));

  let syncing = false;

  // ---- Darstellung
  const themeToggle = toggle(settings.dark, (v) => { if (!syncing) applyTheme(v); }, { iconOn: 'moon', iconOff: 'sun' });
  const animToggle = toggle(settings.animations, (v) => { settings.animations = v; document.documentElement.classList.toggle('no-anim', !v); });
  const bitsToggle = toggle(settings.showBits, (v) => { settings.showBits = v; });
  page.append(card('', cardHead('eye', 'Darstellung'),
    settingRow('Dunkles Design', themeToggle.el, 'Auch über den Schalter oben rechts umschaltbar.'), divider(),
    settingRow('Animationen', animToggle.el, 'Einblenden, Aufleuchten, Fortschrittsbalken.'), divider(),
    settingRow('Bit-Darstellung in der Aufgabe', bitsToggle.el, 'Zeigt die IP binär mit farbigen Netz- und Hostbits an (Subnetting).')));

  // ---- Thema & Aufgabentypen
  const topicSwitch = segmented(meta.topics.map((t) => ({ key: t.key, label: t.short, icon: t.icon })), settings.topic, (key) => { settings.topic = key; applyTopic(); });
  const diffSelect = h('select', { class: 'input', style: { width: 'auto', minWidth: '180px' } });
  for (const [key, text] of Object.entries(meta.difficulties)) diffSelect.append(h('option', { value: key, text }));
  diffSelect.value = settings.difficulty;
  diffSelect.addEventListener('change', () => {
    settings.difficulty = diffSelect.value;
    for (const t of meta.topics) settings.resetKinds(t.key); // neue Schwierigkeit -> Standardauswahl aller Themen
    syncBoxes();
    updateKindsHint();
  });
  const diffHint = h('small');
  const diffRow = h('div', { class: 'setting' }, h('div', { class: 'txt' }, h('div', { text: 'Schwierigkeit' }), diffHint), diffSelect);

  const kindPages = {};
  const kindBoxes = {};
  const kindStack = h('div');
  for (const topic of meta.topics) {
    const list = h('div', { class: 'kinds' });
    kindBoxes[topic.key] = {};
    for (const kind of topic.kinds) {
      const box = checkbox(kind.title, kind.desc, false, () => kindsChanged(topic.key));
      kindBoxes[topic.key][kind.key] = box.input;
      list.append(box.el);
    }
    list.hidden = true;
    kindPages[topic.key] = list;
    kindStack.append(list);
  }
  const kindsHint = h('span', { class: 'faint grow' });
  const autoToggle = toggle(settings.autoNext, (v) => { settings.autoNext = v; });
  page.append(card('', cardHead('uebung', 'Was möchtest du üben?', 'Thema und Aufgabentypen gelten für Üben und Prüfung. Das Thema lässt sich auch direkt auf der Übungsseite wechseln.'),
    settingRow('Thema', topicSwitch.el), divider(), diffRow, divider(),
    h('div', { class: 'section-label', text: 'AUFGABENTYPEN' }), kindStack,
    h('div', { class: 'row' }, kindsHint, button('Standard für Schwierigkeit', { variant: 'ghost', iconName: 'refresh', onClick: () => { settings.resetKinds(settings.topic); syncBoxes(); updateKindsHint(); } })),
    divider(),
    settingRow('Nach richtiger Antwort automatisch weiter', autoToggle.el, 'Sonst per Enter oder „Nächste Aufgabe“.')));

  function syncBoxes() {
    syncing = true;
    for (const topic of meta.topics) {
      const active = new Set(settings.kindsFor(topic.key));
      for (const [key, input] of Object.entries(kindBoxes[topic.key])) input.checked = active.has(key);
    }
    syncing = false;
  }

  function applyTopic() {
    const topic = settings.topicMeta(settings.topic);
    topicSwitch.set(topic.key);
    for (const [k, list] of Object.entries(kindPages)) list.hidden = k !== topic.key;
    diffHint.textContent = topic.difficulty_help;
    syncBoxes();
    updateKindsHint();
  }

  function kindsChanged(topicKey) {
    if (syncing) return;
    const boxes = kindBoxes[topicKey];
    let selected = Object.entries(boxes).filter(([, input]) => input.checked).map(([k]) => k);
    if (!selected.length) {
      const first = Object.keys(boxes)[0]; // mindestens ein Typ muss aktiv bleiben
      syncing = true; boxes[first].checked = true; syncing = false;
      selected = [first];
    }
    settings.setKinds(topicKey, selected);
    updateKindsHint();
  }

  function updateKindsHint() {
    const topic = settings.topicMeta(settings.topic);
    const boxes = kindBoxes[topic.key];
    const n = Object.values(boxes).filter((i) => i.checked).length;
    kindsHint.textContent = `${n} von ${Object.keys(boxes).length} Aufgabentypen aktiv (${topic.title})`;
  }

  // ---- Prüfung
  const countStep = stepper({ min: 5, max: 50, step: 5, value: settings.examCount, onChange: (v) => { settings.examCount = v; } });
  const timeStep = stepper({ min: 0, max: 120, step: 1, value: settings.examMinutes, format: (v) => (v ? `${v} min` : 'kein Limit'), onChange: (v) => { settings.examMinutes = v; } });
  page.append(card('', cardHead('pruefung', 'Prüfungsmodus'),
    settingRow('Anzahl Aufgaben', countStep.el), divider(),
    settingRow('Zeitlimit', timeStep.el, '0 = ohne Zeitlimit.')));

  // ---- Daten
  const storageLine = h('p', { class: 'faint', style: { margin: 0 } });
  const fileInput = h('input', { type: 'file', accept: 'application/json,.json', hidden: true });
  fileInput.addEventListener('change', async () => {
    const file = fileInput.files && fileInput.files[0];
    fileInput.value = '';
    if (!file) return;
    try {
      const text = await file.text();
      if (!window.confirm('Die gespeicherte Statistik wird durch den Inhalt der Datei ersetzt. Fortfahren?')) return;
      const n = stats.importJson(text);
      toast(`Importiert: ${n.attempts} Versuche, ${n.exams} Prüfungen.`);
      bus.emit('stats-reset');
      refreshStorage();
      applyTopic();
      diffSelect.value = settings.difficulty;
    } catch (err) {
      window.alert('Import fehlgeschlagen: ' + err.message);
    }
  });
  function exportStats() {
    const blob = new Blob([stats.exportJson()], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const d = new Date();
    const name = `subnetz-trainer-statistik-${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}.json`;
    const a = h('a', { href: url, download: name });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }
  function resetStats() {
    if (!window.confirm('Alle gespeicherten Versuche und Prüfungen werden gelöscht. Fortfahren?')) return;
    stats.reset();
    bus.emit('stats-reset');
    refreshStorage();
    toast('Statistik zurückgesetzt.');
  }
  function refreshStorage() {
    const info = storageInfo();
    storageLine.textContent = `Gespeichert im Browser dieses Geräts (localStorage, ${(info.bytes / 1024).toFixed(1)} KB): `
      + `${stats.attempts.length} Versuche, ${stats.exams.length} Prüfungen. Die Export-Datei hat dasselbe Format wie stats.json der Desktop-App.`;
  }
  page.append(card('', cardHead('statistik', 'Daten'), storageLine, fileInput,
    h('div', { class: 'actions', style: { justifyContent: 'flex-end' } },
      button('Exportieren (JSON)', { iconName: 'download', onClick: exportStats }),
      button('Importieren', { iconName: 'upload', onClick: () => fileInput.click() }),
      button('Statistik zurücksetzen', { variant: 'danger', iconName: 'trash', onClick: resetStats }))));

  // ---- Installation (iPhone)
  const installCard = card('', cardHead('smartphone', 'Als App installieren'),
    h('div', { class: 'install-hint' }, icon('share', 20),
      h('div', { class: 'grow muted', html: isIos()
        ? 'In Safari unten auf <b>Teilen</b> tippen, dann <b>„Zum Home-Bildschirm“</b> wählen. Die App startet danach wie eine normale App, im Vollbild und auch ohne Internet.'
        : 'Im Browser-Menü <b>„App installieren“</b> bzw. <b>„Zum Startbildschirm hinzufügen“</b> wählen. Auf dem iPhone: in Safari <b>Teilen → Zum Home-Bildschirm</b>.' })));
  if (isStandalone()) installCard.hidden = true;
  page.append(installCard);

  // ---- Tastatur
  const keys = h('div', { class: 'keys' });
  for (const [k, d] of [['Enter', 'Antwort prüfen bzw. nächste Aufgabe'], ['Tab', 'Zum nächsten Eingabefeld'], ['H', 'Hinweis anzeigen (im Übungsmodus)'],
    ['Alt + ← / Alt + →', 'Vorige / nächste Aufgabe (Üben)'], ['Strg + 1 … 5', 'Seite wechseln'], ['Strg + D', 'Dunkel/Hell umschalten']]) {
    keys.append(h('span', { class: 'k', text: k }), h('span', { class: 'muted', text: d }));
  }
  page.append(card('', cardHead('keyboard', 'Tastaturbedienung'), keys));

  // ---- Über
  const about = h('p', { class: 'faint', style: { margin: 0 } });
  page.append(card('', cardHead('info', 'Über'), about));

  function refreshAbout() {
    about.textContent = `Subnetz-Trainer ${BUILD.appVersion} · Web-Build ${BUILD.version} · Python ${runtime.python || '?'} in Pyodide ${runtime.pyodide || BUILD.pyodide} (läuft komplett im Browser, keine Daten verlassen das Gerät).`;
  }

  applyTopic();
  refreshStorage();
  settings.on((key, value) => {
    if (key === 'dark') { syncing = true; themeToggle.set(value); syncing = false; }
  });

  return {
    el: page,
    key: 'einstellungen',
    show() {
      applyTopic();
      if (diffSelect.value !== settings.difficulty) diffSelect.value = settings.difficulty;
      countStep.set(settings.examCount);
      timeStep.set(settings.examMinutes);
      themeToggle.set(settings.dark);
      refreshStorage();
      refreshAbout();
    },
  };
}
