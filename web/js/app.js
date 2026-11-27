// Einstieg der Web-App: Ladebildschirm, Python-Worker starten, Seiten aufbauen, Navigation, Theme,
// Service Worker (Offline), Tastaturkürzel.
import { BUILD } from './build-info.js';
import { startPython, onProgress, py } from './bridge.js';
import { settings, stats } from './store.js';
import { h, clear, icon, toggle, toast } from './ui.js';
import { createPracticePage } from './pages/practice.js';
import { createExamPage } from './pages/exam.js';
import { createCheatSheetPage } from './pages/cheatsheet.js';
import { createStatisticsPage } from './pages/statistics.js';
import { createSettingsPage, isIos, isStandalone } from './pages/settings.js';

const NAV = [
  ['ueben', 'Üben', 'uebung'],
  ['pruefung', 'Prüfungsmodus', 'pruefung'],
  ['spickzettel', 'Spickzettel', 'spickzettel'],
  ['statistik', 'Statistik', 'statistik'],
  ['einstellungen', 'Einstellungen', 'einstellungen'],
];
const NAV_SHORT = { pruefung: 'Prüfung' };

class Bus {
  constructor() { this.map = new Map(); }
  on(name, fn) { (this.map.get(name) || this.map.set(name, new Set()).get(name)).add(fn); }
  emit(name, ...args) { for (const fn of this.map.get(name) || []) fn(...args); }
}

const loaderBar = document.getElementById('loader-bar');
const loaderStage = document.getElementById('loader-stage');
const loaderError = document.getElementById('loader-error');

function applyTheme(dark) {
  settings.dark = dark;
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute('content', dark ? '#15171C' : '#F3F4F7');
}

function registerServiceWorker() {
  if (!('serviceWorker' in navigator)) return;
  if (location.protocol !== 'https:' && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1') return;
  if (location.search.includes('nosw')) {
    // Entwicklung: ohne Offline-Cache testen. Ein früher registrierter Service Worker würde sonst
    // weiter alte Dateien liefern – abmelden und seine Caches löschen (wirkt ab dem nächsten Laden).
    navigator.serviceWorker.getRegistrations().then((regs) => regs.forEach((r) => r.unregister()));
    if (window.caches) caches.keys().then((keys) => keys.filter((k) => k.startsWith('subnetz-trainer')).forEach((k) => caches.delete(k)));
    return;
  }
  navigator.serviceWorker.register(new URL('../sw.js', import.meta.url), { updateViaCache: 'none' }).then((reg) => {
    reg.addEventListener('updatefound', () => {
      const sw = reg.installing;
      if (!sw) return;
      sw.addEventListener('statechange', () => {
        if (sw.state === 'installed' && navigator.serviceWorker.controller) {
          toast('Update geladen – beim nächsten Start aktiv.', { actionText: 'Jetzt neu laden', action: () => location.reload(), duration: 12000 });
        }
      });
    });
  }).catch((err) => console.warn('Service Worker nicht registriert', err));
}

async function main() {
  document.documentElement.dataset.theme = settings.dark ? 'dark' : 'light';
  document.documentElement.classList.toggle('no-anim', !settings.animations);
  registerServiceWorker();

  onProgress((msg) => {
    loaderBar.style.width = `${Math.round((msg.fraction || 0) * 100)}%`;
    const mb = msg.total ? ` (${(msg.loaded / 1048576).toFixed(1)} / ${(msg.total / 1048576).toFixed(1)} MB)` : '';
    loaderStage.textContent = msg.fraction < 0.8 ? `${msg.stage}${mb}` : msg.stage;
  });

  try {
    await startPython();
  } catch (err) {
    loaderStage.textContent = 'Python konnte nicht gestartet werden.';
    loaderError.hidden = false;
    clear(loaderError);
    loaderError.append('Bitte die Seite neu laden. Bleibt der Fehler, ist der Browser zu alt (WebAssembly/ES-Module) oder eine Datei fehlt.',
      h('code', { text: String(err.message || err).slice(0, 600) }));
    console.error(err);
    return;
  }

  // Metadaten aus der Python-Logik (einmalig – danach wird nichts mehr nachgeladen)
  const [topicsData, difficulties, fieldKinds, cheatsheet] = await Promise.all([py.topics(), py.difficulties(), py.fieldKinds(), py.cheatsheet()]);
  const meta = { topics: topicsData.topics, default_topic: topicsData.default_topic, difficulties, fieldKinds, cheatsheet };
  settings.init(meta);
  stats.init(meta);

  const bus = new Bus();
  const ctx = { meta, py, settings, stats, bus, navigate, applyTheme };
  const pages = {
    ueben: createPracticePage(ctx),
    pruefung: createExamPage(ctx),
    spickzettel: createCheatSheetPage(ctx),
    statistik: createStatisticsPage(ctx),
    einstellungen: createSettingsPage(ctx),
  };
  const main = document.getElementById('pages');
  for (const p of Object.values(pages)) { p.el.hidden = true; main.append(p.el); }

  // Verknüpfungen zwischen den Seiten (wie ui/main_window.py)
  bus.on('prefix', (p) => pages.spickzettel.setCurrentPrefix(p));
  bus.on('topic', (key) => pages.spickzettel.setTopic(key, false));
  bus.on('stats-reset', () => { pages.statistik.refresh(); pages.ueben.refreshBadges(); });
  pages.spickzettel.setCurrentPrefix(pages.ueben.task ? await py.cheatsheetPrefix(pages.ueben.task) : 24);

  // Navigation
  const sidenav = document.getElementById('sidenav');
  const tabbar = document.getElementById('tabbar');
  const navButtons = [];
  for (const [key, label, iconName] of NAV) {
    const side = h('button', { type: 'button', class: 'nav-btn', dataset: { key }, onClick: () => navigate(key) }, icon(iconName, 20), label);
    const tab = h('button', { type: 'button', dataset: { key }, onClick: () => navigate(key) }, icon(iconName, 22), NAV_SHORT[key] || label);
    sidenav.append(side);
    tabbar.append(tab);
    navButtons.push(side, tab);
  }
  let current = null;
  async function navigate(key) {
    if (!pages[key]) key = 'ueben';
    for (const [k, p] of Object.entries(pages)) p.el.hidden = k !== key;
    for (const b of navButtons) b.classList.toggle('active', b.dataset.key === key);
    current = key;
    if (location.hash !== `#${key}`) history.replaceState(null, '', `#${key}`);
    window.scrollTo({ top: 0 });
    await pages[key].show();
  }
  window.addEventListener('hashchange', () => {
    const key = location.hash.replace('#', '');
    if (key && key !== current) navigate(key);
  });

  // Theme-Schalter oben rechts
  const themeToggle = toggle(settings.dark, (v) => applyTheme(v), { iconOn: 'moon', iconOff: 'sun' });
  themeToggle.el.title = 'Dunkel/Hell umschalten (Strg + D)';
  document.getElementById('theme-slot').append(themeToggle.el);
  settings.on((key, value) => { if (key === 'dark') themeToggle.set(value); });

  // Tastaturkürzel
  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key >= '1' && e.key <= '5') { e.preventDefault(); navigate(NAV[Number(e.key) - 1][0]); }
    else if ((e.ctrlKey || e.metaKey) && !e.altKey && (e.key === 'd' || e.key === 'D')) { e.preventDefault(); applyTheme(!settings.dark); }
  });

  const versionLine = document.getElementById('version-line');
  if (versionLine) versionLine.textContent = `Version ${BUILD.appVersion} · Web ${BUILD.version}`;

  document.getElementById('shell').hidden = false;
  await navigate((location.hash || '#ueben').replace('#', ''));
  document.getElementById('loader').classList.add('done');
  setTimeout(() => { document.getElementById('loader').hidden = true; }, 400);

  // Hinweis zum Installieren (nur im Safari-Browser des iPhones, einmalig)
  try {
    if (isIos() && !isStandalone() && !localStorage.getItem('subnetz-trainer.install-hint')) {
      localStorage.setItem('subnetz-trainer.install-hint', '1');
      setTimeout(() => toast('Tipp: Teilen → „Zum Home-Bildschirm“ installiert die App fürs Offline-Lernen.', { duration: 9000 }), 1500);
    }
  } catch (err) { /* privater Modus */ }
}

main();
