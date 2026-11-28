// Verbindung zur Python-Logik: Pyodide läuft in einem Web Worker (js/worker.js), damit die
// Oberfläche beim Laden nicht einfriert. Jede Funktion der Brücke (web/py/bridge.py) wird
// per Nachricht aufgerufen; Ergebnisse sind JSON.

let worker = null;
let seq = 0;
const pending = new Map();
const progressListeners = new Set();
let readyPromise = null;
export const runtime = { python: '', pyodide: '' };

export function onProgress(fn) {
  progressListeners.add(fn);
  return () => progressListeners.delete(fn);
}

export function startPython() {
  if (readyPromise) return readyPromise;
  readyPromise = new Promise((resolve, reject) => {
    try {
      worker = new Worker(new URL('./worker.js', import.meta.url), { type: 'module' });
    } catch (err) {
      reject(new Error('Web Worker konnte nicht gestartet werden: ' + (err.message || err)));
      return;
    }
    worker.addEventListener('message', (e) => {
      const msg = e.data || {};
      if (msg.type === 'progress') {
        for (const fn of progressListeners) fn(msg);
      } else if (msg.type === 'ready') {
        runtime.python = msg.python || '';
        runtime.pyodide = msg.pyodide || '';
        resolve();
      } else if (msg.type === 'error') {
        reject(new Error(msg.message + (msg.stack ? '\n' + msg.stack : '')));
      } else if (msg.id != null && pending.has(msg.id)) {
        const { resolve: ok, reject: fail } = pending.get(msg.id);
        pending.delete(msg.id);
        if (msg.ok) ok(msg.result);
        else fail(new Error(msg.error));
      }
    });
    worker.addEventListener('error', (e) => {
      reject(new Error('Fehler im Python-Worker: ' + (e.message || 'unbekannt')));
    });
  });
  return readyPromise;
}

export function call(fn, ...args) {
  return new Promise((resolve, reject) => {
    if (!worker) { reject(new Error('Python ist noch nicht gestartet.')); return; }
    const id = ++seq;
    pending.set(id, { resolve, reject });
    worker.postMessage({ id, fn, args });
  });
}

const asJson = (value) => (typeof value === 'string' ? JSON.parse(value) : value);

export const py = {
  topics: async () => asJson(await call('topics_json')),
  difficulties: async () => asJson(await call('difficulties_json')),
  fieldKinds: async () => asJson(await call('field_kinds_json')),
  cheatsheet: async () => asJson(await call('cheatsheet_json')),
  // variants: {typ: [unterkategorie, …]} – fehlt ein Typ oder ist die Liste leer: alle Unterkategorien
  generate: async (topic, difficulty, kinds, variants = null) => asJson(await call('generate_json', topic, difficulty,
    kinds && kinds.length ? JSON.stringify(kinds) : '',
    variants && Object.keys(variants).length ? JSON.stringify(variants) : '')),
  generateKind: async (topic, kind, difficulty, variant = '') => asJson(await call('generate_kind_json', topic, kind, difficulty, variant || '')),
  // dieselbe Art Aufgabe zu einem Lernstand-Eintrag (Wiederholung falscher Einträge) – null, wenn das nicht geht
  generateItem: async (topic, kind, item, difficulty) => asJson(await call('generate_item_json', topic, kind, item, difficulty)),
  check: async (task, answers) => asJson(await call('check_json', JSON.stringify(task), JSON.stringify(answers || {}))),
  solve: async (task) => asJson(await call('solve_json', JSON.stringify(task))),
  verify: async (task) => asJson(await call('verify_json', JSON.stringify(task))),
  cheatsheetPrefix: async (task) => asJson(await call('cheatsheet_prefix_json', JSON.stringify(task))),
};
