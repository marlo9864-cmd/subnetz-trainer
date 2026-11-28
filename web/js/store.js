// Einstellungen und Statistik im Browser (localStorage). Die Statistik hat dieselbe Struktur wie
// stats.json der Desktop-App (attempts/exams mit t, kind, topic, ok, mode, diff, s) und lässt sich
// als JSON-Datei exportieren und importieren – auch zwischen Desktop und Web.

const SETTINGS_KEY = 'subnetz-trainer.settings';
// Schwachstellen: je Typ/Unterkategorie die letzten 20 Versuche, erst ab 5 Versuchen (wie stats.py)
export const WEAK_WINDOW = 20;
export const WEAK_MIN_ATTEMPTS = 5;
export const WEAK_PRACTICE = 3;
// Lernstand: Ein Eintrag (Feld „item“, z. B. ein Port) gilt als sicher, wenn die letzten 3 Antworten richtig waren
export const MASTERY_STREAK = 3;
const STATS_KEY = 'subnetz-trainer.stats';
export const DIFFICULTY_KEYS = ['leicht', 'mittel', 'schwer'];

function read(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch (err) {
    console.warn('Speicher nicht lesbar', key, err);
    return fallback;
  }
}

function write(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch (err) {
    console.warn('Speicher nicht beschreibbar', key, err);
    return false;
  }
}

export function nowIso() {
  // lokale Zeit ohne Zeitzone, sekundengenau – wie datetime.now().isoformat(timespec="seconds")
  const d = new Date();
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

// ---- Lernstand: Zeile auf Übungsseite und Spickzettel, Knopf „weiter mit …“ (wie stats.py)
export const groupShort = (title) => String(title).split(' – ')[0];

export function progressText(progress) {
  return progress.map((g) => `${groupShort(g.title)}: ${g.sure} von ${g.total} sicher`).join(' · ');
}

// Ist eine Gruppe komplett sicher und die nächste noch nicht: {text, variants} bzw. {text, difficulty}
// – null, wenn nichts zu tun ist oder die Auswahl schon dort steht (wie stats.stage_advice)
export function stageAdvice(topic, progress, kinds, variants, difficulty) {
  if (!progress || !progress.length) return null;
  const index = progress.findIndex((g) => g.sure < g.total);
  if (index <= 0) return null;
  const done = progress[index - 1];
  const next = progress[index];
  const text = `${groupShort(done.title)} sitzt – weiter mit ${groupShort(next.title)}`;
  const order = progress.map((g) => g.group);
  const groupKinds = topic.kinds.filter((k) => (k.variants || []).some((v) => v.key === next.group)).map((k) => k.key);
  if (groupKinds.length) {
    const chosen = groupKinds.filter((k) => kinds.includes(k)).map((k) => variants[k]);
    if (chosen.length && chosen.every((c) => c && Math.min(...c.map((v) => order.indexOf(v)).filter((i) => i >= 0)) >= index)) return null;
    const target = { ...variants };
    for (const k of groupKinds) target[k] = [next.group];
    return { text, variants: target };
  }
  const pos = Math.max(0, DIFFICULTY_KEYS.indexOf(difficulty));
  if (pos + 1 >= DIFFICULTY_KEYS.length) return null;
  return { text, difficulty: DIFFICULTY_KEYS[pos + 1] };
}

export function parseIso(text) {
  const d = new Date(text);
  return Number.isNaN(d.getTime()) ? null : d;
}

// Gültige Unterkategorien je Typ in der Reihenfolge des Themas. Fehlt ein Typ oder ist seine Liste
// leer bzw. vollständig, gelten alle (der Typ taucht dann nicht auf) – wie registry.clean_variants().
export function cleanVariants(topic, variants) {
  const result = {};
  if (!variants || typeof variants !== 'object') return result;
  for (const kind of topic.kinds) {
    const chosen = variants[kind.key];
    const valid = (kind.variants || []).map((v) => v.key);
    if (!valid.length || !Array.isArray(chosen)) continue;
    const keep = valid.filter((v) => chosen.includes(v));
    if (keep.length && keep.length < valid.length) result[kind.key] = keep;
  }
  return result;
}

function sameVariants(a, b) {
  const ka = Object.keys(a);
  return ka.length === Object.keys(b).length && ka.every((k) => b[k] && a[k].join('|') === b[k].join('|'));
}

// Fokus-Einträge [Typ, Unterkategorie] bereinigen ("" = ganzer Typ, wie Config._clean_entries)
function cleanEntries(topic, entries) {
  const out = [];
  for (const e of Array.isArray(entries) ? entries : []) {
    if (!Array.isArray(e) || e.length !== 2) continue;
    const kind = topic.kinds.find((k) => k.key === e[0]);
    if (!kind) continue;
    const variant = (kind.variants || []).some((v) => v.key === e[1]) ? e[1] : '';
    if (!out.some(([k, v]) => k === kind.key && v === variant)) out.push([kind.key, variant]);
  }
  return out;
}

// Typen und Unterkategorien eines Fokus (wie Config._selection_of)
function selectionOf(topic, entries) {
  const kinds = topic.kinds.map((k) => k.key).filter((k) => entries.some((e) => e[0] === k));
  const variants = {};
  for (const kind of kinds) {
    const chosen = entries.filter((e) => e[0] === kind).map((e) => e[1]);
    if (!chosen.includes('')) variants[kind] = chosen;
  }
  return { kinds, variants: cleanVariants(topic, variants) };
}

// Passt eine Aufgabe (Typ, Unterkategorie) zur Auswahl? (wie registry.selection_contains)
export function selectionContains(kinds, variants, kind, variant) {
  if (!kinds.includes(kind)) return false;
  const chosen = variants[kind];
  return !chosen || chosen.includes(variant);
}

class Emitter {
  constructor() { this._listeners = new Set(); }
  on(fn) { this._listeners.add(fn); return () => this._listeners.delete(fn); }
  emit(...args) { for (const fn of this._listeners) fn(...args); }
}

// ---------------------------------------------------------------- Einstellungen
class Settings extends Emitter {
  constructor() {
    super();
    this.data = read(SETTINGS_KEY, {});
    if (typeof this.data !== 'object' || this.data === null) this.data = {};
    this.meta = null; // Themen aus der Python-Registry (topics_json)
  }

  init(meta) { this.meta = meta; }

  topicMeta(key) {
    return this.meta.topics.find((t) => t.key === key) || this.meta.topics.find((t) => t.key === this.meta.default_topic) || this.meta.topics[0];
  }

  _set(key, value) {
    this.data[key] = value;
    write(SETTINGS_KEY, this.data);
    this.emit(key, value);
  }

  get dark() { return this.data.dark !== false; }
  set dark(v) { this._set('dark', !!v); }

  get topic() {
    const value = this.data.topic;
    return this.meta && this.meta.topics.some((t) => t.key === value) ? value : (this.meta ? this.meta.default_topic : 'subnetting');
  }
  set topic(v) { if (this.meta && this.meta.topics.some((t) => t.key === v)) this._set('topic', v); }

  get difficulty() { return DIFFICULTY_KEYS.includes(this.data.difficulty) ? this.data.difficulty : 'mittel'; }
  set difficulty(v) { if (DIFFICULTY_KEYS.includes(v)) this._set('difficulty', v); }

  kindsFor(topicKey) {
    const topic = this.topicMeta(topicKey);
    const valid = topic.kinds.map((k) => k.key);
    const stored = this.data.kinds && this.data.kinds[topic.key];
    const result = Array.isArray(stored) ? stored.filter((k) => valid.includes(k)) : [];
    return result.length ? result : [...topic.default_kinds[this.difficulty]];
  }

  setKinds(topicKey, kinds) {
    const topic = this.topicMeta(topicKey);
    const valid = topic.kinds.map((k) => k.key);
    const all = { ...(this.data.kinds || {}) };
    all[topic.key] = kinds.filter((k) => valid.includes(k));
    this._set('kinds', all);
  }

  resetKinds(topicKey) {
    const all = { ...(this.data.kinds || {}) };
    delete all[this.topicMeta(topicKey).key];
    this._set('kinds', all);
  }

  get kinds() { return this.kindsFor(this.topic); }

  _storedKinds(topicKey) {
    // selbst gewählte Typen ([] = Standard der Schwierigkeit)
    const topic = this.topicMeta(topicKey);
    const valid = topic.kinds.map((k) => k.key);
    const stored = this.data.kinds && this.data.kinds[topic.key];
    return Array.isArray(stored) ? stored.filter((k) => valid.includes(k)) : [];
  }

  // ---- Unterkategorien je Thema: {typ: [unterkategorie, …]}; fehlt ein Typ, gelten alle
  variantsFor(topicKey) {
    const topic = this.topicMeta(topicKey);
    return cleanVariants(topic, this.data.variants && this.data.variants[topic.key]);
  }

  setVariants(topicKey, variants) {
    const topic = this.topicMeta(topicKey);
    const all = { ...(this.data.variants || {}) };
    const clean = cleanVariants(topic, variants);
    if (Object.keys(clean).length) all[topic.key] = clean; else delete all[topic.key];
    this._set('variants', all);
  }

  get variants() { return this.variantsFor(this.topic); }

  resetSelection(topicKey) {
    // Typen, Unterkategorien und Fokus zurück auf den Standard der Schwierigkeit
    const key = this.topicMeta(topicKey).key;
    const focus = { ...(this.data.focus || {}) };
    delete focus[key];
    this.data.focus = focus;
    this.setVariants(key, {});
    this.resetKinds(key);
  }

  // ---- Fokus („Nur diesen Typ üben“, „Schwächen üben“): {entries: [[typ, unterkategorie], …], label, prev_kinds, prev_variants}
  focusFor(topicKey) {
    const topic = this.topicMeta(topicKey);
    const data = this.data.focus && this.data.focus[topic.key];
    if (!data || typeof data !== 'object') return null;
    const raw = Array.isArray(data.entries) ? data.entries : (data.kind ? [[data.kind, data.variant || '']] : []);
    const entries = cleanEntries(topic, raw);
    return entries.length ? { ...data, entries } : null;
  }

  focusActive(topicKey) {
    // gespeicherter Fokus, solange die Auswahl noch genau darauf steht – sonst null
    const topic = this.topicMeta(topicKey);
    const data = this.focusFor(topic.key);
    if (!data) return null;
    const { kinds, variants } = selectionOf(topic, data.entries);
    const stored = this._storedKinds(topic.key);
    return stored.join('|') === kinds.join('|') && sameVariants(this.variantsFor(topic.key), variants) ? data : null;
  }

  setFocus(topicKey, kind, variant = '') {
    this.setFocusEntries(topicKey, [[kind, variant]]);
  }

  setFocusEntries(topicKey, entries, label = '') {
    const topic = this.topicMeta(topicKey);
    const clean = cleanEntries(topic, entries);
    if (!clean.length) return;
    const active = this.focusActive(topic.key);
    const prev = active
      ? { prev_kinds: active.prev_kinds || [], prev_variants: active.prev_variants || {} } // Auswahl von VOR dem ersten Fokus
      : { prev_kinds: this._storedKinds(topic.key), prev_variants: this.variantsFor(topic.key) };
    this.data.focus = { ...(this.data.focus || {}), [topic.key]: { entries: clean, label, ...prev } };
    const { kinds, variants } = selectionOf(topic, clean);
    this.setKinds(topic.key, kinds);
    this.setVariants(topic.key, variants);
  }

  clearFocus(topicKey, restore = true) {
    const topic = this.topicMeta(topicKey);
    const data = this.focusFor(topic.key);
    const focus = { ...(this.data.focus || {}) };
    delete focus[topic.key];
    this.data.focus = focus;
    if (restore && data) {
      const valid = topic.kinds.map((k) => k.key);
      const prev = (data.prev_kinds || []).filter((k) => valid.includes(k));
      if (prev.length) this.setKinds(topic.key, prev); else this.resetKinds(topic.key);
      this.setVariants(topic.key, data.prev_variants || {});
    } else {
      this._set('focus', focus);
    }
  }

  get examCount() { const n = parseInt(this.data.exam_count, 10); return Number.isFinite(n) ? Math.min(50, Math.max(5, n)) : 10; }
  set examCount(v) { this._set('exam_count', Math.min(50, Math.max(5, parseInt(v, 10) || 10))); }

  get examMinutes() { const n = parseInt(this.data.exam_minutes, 10); return Number.isFinite(n) ? Math.min(120, Math.max(0, n)) : 10; }
  set examMinutes(v) { this._set('exam_minutes', Math.min(120, Math.max(0, parseInt(v, 10) || 0))); }

  get showBits() { return this.data.show_bits !== false; }
  set showBits(v) { this._set('show_bits', !!v); }

  get autoNext() { return this.data.auto_next === true; }
  set autoNext(v) { this._set('auto_next', !!v); }

  get animations() { return this.data.animations !== false; }
  set animations(v) { this._set('animations', !!v); }

  exportable() {
    return { ...this.data };
  }

  importFrom(obj) {
    if (!obj || typeof obj !== 'object') return;
    const allowed = ['dark', 'topic', 'difficulty', 'kinds', 'variants', 'focus', 'exam_count', 'exam_minutes', 'show_bits', 'auto_next', 'animations'];
    for (const key of allowed) if (key in obj) this.data[key] = obj[key];
    write(SETTINGS_KEY, this.data);
    this.emit('import', null);
  }
}

export const settings = new Settings();

// ---------------------------------------------------------------- Statistik
class Stats extends Emitter {
  constructor() {
    super();
    this.attempts = [];
    this.exams = [];
    this.meta = null;
    this._raw = read(STATS_KEY, {});
  }

  init(meta) {
    this.meta = meta;
    this.allKinds = meta.topics.flatMap((t) => t.kinds.map((k) => k.key));
    this.topicOfKind = {};
    for (const t of meta.topics) for (const k of t.kinds) this.topicOfKind[k.key] = t.key;
    this._load(this._raw);
    this._raw = null;
  }

  _load(data) {
    this.attempts = [];
    this.exams = [];
    if (!data || typeof data !== 'object') return;
    if (Array.isArray(data.attempts)) this.attempts = data.attempts.map((a) => this._cleanAttempt(a)).filter(Boolean);
    if (Array.isArray(data.exams)) this.exams = data.exams.map((e) => this._cleanExam(e)).filter(Boolean);
  }

  _cleanAttempt(raw) {
    if (!raw || typeof raw !== 'object') return null;
    if (!this.allKinds.includes(raw.kind)) return null;
    const when = parseIso(String(raw.t));
    if (!when) return null;
    const seconds = Number(raw.s);
    return {
      t: String(raw.t).slice(0, 19),
      kind: raw.kind,
      topic: String(raw.topic || this.topicOfKind[raw.kind] || ''),
      ok: !!raw.ok,
      mode: String(raw.mode || 'uebung'),
      diff: String(raw.diff || 'mittel'),
      s: Number.isFinite(seconds) ? Math.round(seconds * 10) / 10 : 0,
      // optional: Unterkategorie – übernehmen, nicht verwerfen (wie stats.py)
      ...(typeof raw.variant === 'string' && raw.variant.trim() ? { variant: raw.variant.trim().slice(0, 40) } : {}),
      // optional: Lernstand-Eintrag (z. B. ein Port) – ebenso übernehmen
      ...(typeof raw.item === 'string' && raw.item.trim() ? { item: raw.item.trim().slice(0, 40) } : {}),
    };
  }

  _cleanExam(raw) {
    if (!raw || typeof raw !== 'object') return null;
    const when = parseIso(String(raw.t));
    const score = parseInt(raw.score, 10);
    const total = parseInt(raw.total, 10);
    if (!when || !Number.isFinite(score) || !Number.isFinite(total) || total <= 0 || score < 0 || score > total) return null;
    const seconds = Math.floor(Number(raw.s) || 0);
    return { t: String(raw.t).slice(0, 19), score, total, s: seconds, diff: String(raw.diff || 'mittel'), topic: String(raw.topic || '') };
  }

  save() {
    write(STATS_KEY, { attempts: this.attempts, exams: this.exams });
    this.emit('change');
  }

  reset() {
    this.attempts = [];
    this.exams = [];
    this.save();
  }

  recordAttempt(kind, ok, mode, difficulty, seconds = 0, variant = '', item = '') {
    this.attempts.push({
      t: nowIso(), kind, topic: this.topicOfKind[kind] || '', ok: !!ok, mode, diff: difficulty,
      s: Math.round((Number(seconds) || 0) * 10) / 10,
      ...(variant ? { variant } : {}),
      ...(item ? { item } : {}),
    });
    this.save();
  }

  masteredItems(topic, streak = MASTERY_STREAK) {
    // Einträge eines Themas, deren letzte `streak` Antworten alle richtig waren (wie Stats.mastered_items)
    const history = new Map();
    for (const a of this.attempts) {
      if (a.topic !== topic || !a.item) continue;
      if (!history.has(a.item)) history.set(a.item, []);
      history.get(a.item).push(a.ok);
    }
    const result = new Set();
    for (const [item, oks] of history) if (oks.length >= streak && oks.slice(-streak).every(Boolean)) result.add(item);
    return result;
  }

  itemProgress(topic, streak = MASTERY_STREAK) {
    // Lernstand je Gruppe (topic.item_groups): [{group, title, sure, total}] – leer ohne Gruppen
    const meta = this.meta && this.meta.topics.find((t) => t.key === topic);
    const groups = (meta && meta.item_groups) || [];
    if (!groups.length) return [];
    const sure = this.masteredItems(topic, streak);
    return groups.map((g) => ({ group: g.key, title: g.title, sure: g.items.filter((i) => sure.has(i)).length, total: g.items.length }));
  }

  _entryOrder(kind, variant) {
    // Reihenfolge der Typen wie in der Registry, darin die der Unterkategorien (wie stats._entry_order)
    const k = this.allKinds.indexOf(kind);
    const topic = this.meta.topics.find((t) => t.key === this.topicOfKind[kind]);
    const kindMeta = topic && topic.kinds.find((x) => x.key === kind);
    const v = kindMeta ? (kindMeta.variants || []).findIndex((x) => x.key === variant) : -1;
    return [k < 0 ? this.allKinds.length : k, v + 1];
  }

  perVariant(topic = null) {
    // Trefferquote je Typ und Unterkategorie (Versuche ohne Unterkategorie zählen unter "")
    const counts = new Map();
    for (const a of this.attempts) {
      if (topic && a.topic !== topic) continue;
      const key = `${a.kind}\u0000${a.variant || ''}`;
      const c = counts.get(key) || { kind: a.kind, variant: a.variant || '', ok: 0, total: 0 };
      c.total += 1;
      if (a.ok) c.ok += 1;
      counts.set(key, c);
    }
    return [...counts.values()].sort((x, y) => {
      const [a1, a2] = this._entryOrder(x.kind, x.variant);
      const [b1, b2] = this._entryOrder(y.kind, y.variant);
      return a1 - b1 || a2 - b2;
    });
  }

  weaknesses(topic = null, window = WEAK_WINDOW, minAttempts = WEAK_MIN_ATTEMPTS) {
    // Schwachstellen je Typ/Unterkategorie: letzte `window` Versuche, ab `minAttempts`, nur mit Fehlern,
    // schwächste zuerst (bei Gleichstand mehr Fehler zuerst) – wie Stats.weaknesses()
    const groups = new Map();
    for (const a of this.attempts) {
      if (topic && a.topic !== topic) continue;
      const key = `${a.topic}\u0000${a.kind}\u0000${a.variant || ''}`;
      const g = groups.get(key) || { topic: a.topic, kind: a.kind, variant: a.variant || '', oks: [] };
      g.oks.push(a.ok);
      groups.set(key, g);
    }
    const result = [];
    for (const g of groups.values()) {
      const recent = g.oks.slice(-window);
      const ok = recent.filter(Boolean).length;
      if (recent.length < minAttempts || ok === recent.length) continue;
      result.push({ topic: g.topic, kind: g.kind, variant: g.variant, ok, total: recent.length });
    }
    return result.sort((x, y) => {
      const rate = x.ok / x.total - y.ok / y.total;
      if (rate) return rate;
      const errors = (y.total - y.ok) - (x.total - x.ok);
      if (errors) return errors;
      const [a1, a2] = this._entryOrder(x.kind, x.variant);
      const [b1, b2] = this._entryOrder(y.kind, y.variant);
      return a1 - b1 || a2 - b2;
    });
  }

  recordExam(score, total, seconds, difficulty, topic = '') {
    this.exams.push({ t: nowIso(), score, total, s: Math.round(seconds), diff: difficulty, topic });
    this.save();
  }

  totals() {
    const total = this.attempts.length;
    const correct = this.attempts.filter((a) => a.ok).length;
    return {
      total, correct,
      accuracy: total ? (correct / total) * 100 : 0,
      exams: this.exams.length,
      streak: this.currentStreak(),
      best_streak: this.bestStreak(),
      avg_seconds: total ? this.attempts.reduce((s, a) => s + (a.s || 0), 0) / total : 0,
    };
  }

  currentStreak() {
    let n = 0;
    for (let i = this.attempts.length - 1; i >= 0 && this.attempts[i].ok; i--) n++;
    return n;
  }

  bestStreak() {
    let best = 0; let run = 0;
    for (const a of this.attempts) { run = a.ok ? run + 1 : 0; best = Math.max(best, run); }
    return best;
  }

  perKind(topic = null) {
    const counts = {};
    for (const a of this.attempts) {
      if (topic && a.topic !== topic) continue;
      const c = counts[a.kind] || (counts[a.kind] = [0, 0]);
      c[1] += 1;
      if (a.ok) c[0] += 1;
    }
    return this.allKinds.filter((k) => counts[k]).map((k) => ({ kind: k, ok: counts[k][0], total: counts[k][1] }));
  }

  perTopic() {
    const counts = {};
    for (const a of this.attempts) {
      const c = counts[a.topic || ''] || (counts[a.topic || ''] = [0, 0]);
      c[1] += 1;
      if (a.ok) c[0] += 1;
    }
    return counts;
  }

  rollingAccuracy(window = 10) {
    const values = [];
    const oks = this.attempts.map((a) => (a.ok ? 1 : 0));
    for (let i = 0; i < oks.length; i++) {
      const chunk = oks.slice(Math.max(0, i - window + 1), i + 1);
      values.push((chunk.reduce((s, v) => s + v, 0) / chunk.length) * 100);
    }
    return values;
  }

  recentExams(n = 10) {
    return this.exams.slice(-n);
  }

  exportJson() {
    return JSON.stringify({ attempts: this.attempts, exams: this.exams, settings: settings.exportable() }, null, 1);
  }

  importJson(text) {
    let data;
    try {
      data = JSON.parse(text);
    } catch (err) {
      throw new Error('Die Datei ist kein gültiges JSON.');
    }
    if (!data || typeof data !== 'object' || (!Array.isArray(data.attempts) && !Array.isArray(data.exams))) {
      throw new Error('Die Datei enthält keine Statistik des Subnetz-Trainers (attempts/exams fehlen).');
    }
    this._load(data);
    this.save();
    if (data.settings) settings.importFrom(data.settings);
    return { attempts: this.attempts.length, exams: this.exams.length };
  }
}

export const stats = new Stats();

export function storageInfo() {
  let bytes = 0;
  try {
    for (const key of [SETTINGS_KEY, STATS_KEY]) bytes += (localStorage.getItem(key) || '').length * 2;
  } catch (err) { /* privater Modus o. ä. */ }
  return { bytes };
}
