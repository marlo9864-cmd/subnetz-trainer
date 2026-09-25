// Einstellungen und Statistik im Browser (localStorage). Die Statistik hat dieselbe Struktur wie
// stats.json der Desktop-App (attempts/exams mit t, kind, topic, ok, mode, diff, s) und lässt sich
// als JSON-Datei exportieren und importieren – auch zwischen Desktop und Web.

const SETTINGS_KEY = 'subnetz-trainer.settings';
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

export function parseIso(text) {
  const d = new Date(text);
  return Number.isNaN(d.getTime()) ? null : d;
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
    const allowed = ['dark', 'topic', 'difficulty', 'kinds', 'exam_count', 'exam_minutes', 'show_bits', 'auto_next', 'animations'];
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

  recordAttempt(kind, ok, mode, difficulty, seconds = 0) {
    this.attempts.push({
      t: nowIso(), kind, topic: this.topicOfKind[kind] || '', ok: !!ok, mode, diff: difficulty,
      s: Math.round((Number(seconds) || 0) * 10) / 10,
    });
    this.save();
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
