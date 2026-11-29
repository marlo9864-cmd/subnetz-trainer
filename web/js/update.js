// Updates der Web-App: Service Worker registrieren, nach einer neuen Version suchen (beim Start, wenn die
// App wieder in den Vordergrund kommt, alle 30 Minuten) und sie mit einem Hinweis-Banner anbieten.
// Der neue Service Worker lädt im Hintergrund nur geänderte Dateien und wartet dann, bis man
// „Jetzt aktualisieren“ tippt – sonst gilt die neue Version beim nächsten Start der App.
// Die Einstellungsseite zeigt denselben Stand (onUpdateState) mit „Nach Updates suchen“.
import { BUILD } from './build-info.js';
import { h, icon, button, toast } from './ui.js';

const CHECK_EVERY_MS = 30 * 60 * 1000; // solange die App offen ist
const MIN_GAP_MS = 60 * 1000;          // beim Zurückkehren höchstens einmal pro Minute nachsehen
const LAST_KEY = 'subnetz-trainer.last-version';

// status: off (kein Service Worker, z. B. ?nosw) · idle (aktuell) · checking · downloading · ready · offline · error
const state = { supported: false, status: 'off', newVersion: '', lastCheck: 0 };
const listeners = new Set();
let reg = null;
let banner = null;
let dismissed = false;
let reloading = false;

function set(changes) {
  Object.assign(state, changes);
  for (const fn of listeners) fn(state);
  renderBanner();
}

export function onUpdateState(fn) {
  listeners.add(fn);
  fn(state);
  return () => listeners.delete(fn);
}

function askVersion(worker) {
  // Versionsnummer des neuen Service Workers erfragen (für „Neue Version x.y ist bereit“)
  return new Promise((resolve) => {
    if (!worker) { resolve(''); return; }
    const channel = new MessageChannel();
    const timer = setTimeout(() => resolve(''), 2000);
    channel.port1.onmessage = (e) => { clearTimeout(timer); resolve((e.data && e.data.appVersion) || ''); };
    try { worker.postMessage({ type: 'version' }, [channel.port2]); } catch (err) { clearTimeout(timer); resolve(''); }
  });
}

async function markReady(worker) {
  dismissed = false;
  set({ status: 'ready', newVersion: await askVersion(worker) });
}

function watch(worker) {
  if (!worker) return;
  // ohne bisherigen Service Worker ist das die erste Einrichtung fürs Offline-Lernen, kein Update
  const isUpdate = !!navigator.serviceWorker.controller;
  if (isUpdate) set({ status: 'downloading' });
  worker.addEventListener('statechange', () => {
    if (worker.state === 'installed' && isUpdate) markReady(reg.waiting || worker);
    else if (worker.state === 'redundant' && state.status === 'downloading') set({ status: 'error' });
  });
}

export async function checkForUpdate({ manual = false } = {}) {
  if (!reg || state.status === 'ready' || state.status === 'downloading') return state;
  if (!manual && Date.now() - state.lastCheck < MIN_GAP_MS) return state;
  set({ status: 'checking', lastCheck: Date.now() });
  try {
    await reg.update();
    if (reg.waiting && navigator.serviceWorker.controller) await markReady(reg.waiting);
    else if (state.status === 'checking') set({ status: reg.installing ? 'downloading' : 'idle' });
  } catch (err) {
    set({ status: navigator.onLine === false ? 'offline' : 'error' });
  }
  return state;
}

export function applyUpdate() {
  // „Jetzt aktualisieren“: wartenden Service Worker übernehmen lassen, dann neu laden
  reloading = true;
  const waiting = reg && reg.waiting;
  if (!waiting) { location.reload(); return; }
  waiting.postMessage({ type: 'skipWaiting' });
  setTimeout(() => location.reload(), 4000); // falls „controllerchange“ ausbleibt
}

function renderBanner() {
  const show = state.status === 'ready' && !dismissed;
  if (!show) {
    if (banner) banner.hidden = true;
    return;
  }
  if (!banner) {
    banner = h('div', { class: 'update-banner', role: 'status', 'aria-live': 'polite' },
      icon('download', 22),
      h('div', { class: 'txt' }, h('b'), h('span')),
      h('div', { class: 'btns' },
        button('Später', { variant: 'ghost', onClick: () => { dismissed = true; renderBanner(); } }),
        button('Jetzt aktualisieren', { variant: 'primary', iconName: 'refresh', onClick: applyUpdate })));
    document.body.append(banner);
  }
  const newer = state.newVersion && state.newVersion !== BUILD.appVersion;
  banner.querySelector('b').textContent = newer ? `Neue Version ${state.newVersion} ist bereit` : 'Ein Update ist bereit';
  banner.querySelector('span').textContent = `Installiert ist ${BUILD.appVersion}. Das Aktualisieren dauert nur einen Moment, deine Statistik bleibt erhalten.`;
  banner.hidden = false;
}

export function announceUpdate() {
  // nach einem Update einmal kurz zeigen, welche Version jetzt läuft
  try {
    const now = `${BUILD.appVersion}|${BUILD.version}`;
    const last = localStorage.getItem(LAST_KEY);
    localStorage.setItem(LAST_KEY, now);
    if (last && last !== now) toast(`Aktualisiert auf Version ${BUILD.appVersion}.`, { duration: 6000 });
  } catch (err) { /* privater Modus */ }
}

export function setupUpdates() {
  if (!('serviceWorker' in navigator)) return;
  if (location.protocol !== 'https:' && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1') return;
  if (location.search.includes('nosw')) {
    // Entwicklung: ohne Offline-Cache testen. Ein früher registrierter Service Worker würde sonst
    // weiter alte Dateien liefern – abmelden und seine Caches löschen (wirkt ab dem nächsten Laden).
    navigator.serviceWorker.getRegistrations().then((regs) => regs.forEach((r) => r.unregister()));
    if (window.caches) caches.keys().then((keys) => keys.filter((k) => k.startsWith('subnetz-trainer')).forEach((k) => caches.delete(k)));
    return;
  }
  set({ supported: true, status: 'idle' });
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (reloading) location.reload(); // nur nach „Jetzt aktualisieren“, nie überraschend
  });
  navigator.serviceWorker.register(new URL('../sw.js', import.meta.url), { updateViaCache: 'none' }).then((r) => {
    reg = r;
    state.lastCheck = Date.now(); // register() hat gerade selbst nachgesehen
    if (reg.waiting && navigator.serviceWorker.controller) markReady(reg.waiting); // schon geladen, noch nicht übernommen
    else if (reg.installing) watch(reg.installing);
    reg.addEventListener('updatefound', () => watch(reg.installing));
    // iOS holt Apps vom Home-Bildschirm meist nur aus dem Hintergrund zurück – dann hier nachsehen
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') checkForUpdate();
    });
    window.addEventListener('pageshow', (e) => { if (e.persisted) checkForUpdate(); });
    setInterval(() => { if (document.visibilityState === 'visible') checkForUpdate(); }, CHECK_EVERY_MS);
  }).catch((err) => {
    console.warn('Service Worker nicht registriert', err);
    set({ status: 'error' });
  });
}
