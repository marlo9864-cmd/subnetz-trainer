// Web Worker: lädt Pyodide (Python via WebAssembly) und die gebündelte Fachlogik (py/logic.zip),
// meldet den Ladefortschritt und führt danach die Funktionen der Brücke (bridge.py) aus.
import { BUILD } from './build-info.js';
import { loadPyodide } from '../vendor/pyodide/pyodide.mjs';

const ROOT = new URL('../', import.meta.url); // Wurzel der Web-App (relativ, wegen GitHub Pages)
const queue = [];
let bridge = null;

const post = (msg) => self.postMessage(msg);

self.onmessage = (e) => {
  if (bridge) handle(e.data);
  else queue.push(e.data);
};

function handle(msg) {
  const { id, fn, args } = msg || {};
  try {
    const f = bridge[fn];
    if (typeof f !== 'function') throw new Error(`Unbekannte Brückenfunktion: ${fn}`);
    const result = f(...(args || []));
    post({ id, ok: true, result });
  } catch (err) {
    post({ id, ok: false, error: String((err && err.message) || err) });
  }
}

async function fetchWithProgress(url, onChunk) {
  const resp = await fetch(url);
  if (!resp.ok) throw new Error(`${url.pathname}: HTTP ${resp.status}`);
  if (!resp.body || !resp.body.getReader) {
    const buf = await resp.arrayBuffer();
    onChunk(buf.byteLength);
    return;
  }
  const reader = resp.body.getReader();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    onChunk(value.byteLength);
  }
}

async function init() {
  try {
    const files = [
      'vendor/pyodide/pyodide.asm.wasm',
      'vendor/pyodide/python_stdlib.zip',
      'vendor/pyodide/pyodide.asm.mjs',
      'vendor/pyodide/pyodide-lock.json',
      'py/logic.zip',
    ];
    const total = files.reduce((s, f) => s + (BUILD.sizes[f] || 0), 0);
    let loaded = 0;
    const stage1 = 'Python-Laufzeit wird geladen …';
    post({ type: 'progress', stage: stage1, fraction: 0, loaded, total });
    for (const f of files) {
      await fetchWithProgress(new URL(f, ROOT), (n) => {
        loaded = Math.min(total, loaded + n);
        post({ type: 'progress', stage: stage1, fraction: 0.8 * (total ? loaded / total : 1), loaded, total });
      });
    }

    post({ type: 'progress', stage: 'Python startet …', fraction: 0.82, loaded: total, total });
    const pyodide = await loadPyodide({ indexURL: new URL('vendor/pyodide/', ROOT).href });

    post({ type: 'progress', stage: 'Aufgabenlogik wird eingerichtet …', fraction: 0.93, loaded: total, total });
    const zip = await (await fetch(new URL('py/logic.zip', ROOT))).arrayBuffer();
    pyodide.unpackArchive(zip, 'zip', { extractDir: '/app' });
    pyodide.runPython('import sys\nsys.path.insert(0, "/app")');
    bridge = pyodide.pyimport('bridge');
    bridge.topics_json(); // einmal aufwärmen (Themen laden, Feldtypen registrieren)

    post({ type: 'progress', stage: 'Bereit', fraction: 1, loaded: total, total });
    const python = pyodide.runPython('import sys; f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"');
    post({ type: 'ready', python, pyodide: pyodide.version });
    for (const msg of queue) handle(msg);
    queue.length = 0;
  } catch (err) {
    post({ type: 'error', message: String((err && err.message) || err), stack: String((err && err.stack) || '') });
  }
}

init();
