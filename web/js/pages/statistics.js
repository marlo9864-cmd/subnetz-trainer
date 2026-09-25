// Statistik: Kennzahlen (auch je Thema), Trefferquote pro Aufgabentyp (Balken), Verlauf (Linie), Prüfungen.
import { h, clear, card, badge, kpiTile, fmtTime } from '../ui.js';
import { barChart, lineChart } from '../charts.js';

export function createStatisticsPage(ctx) {
  const { meta, settings, stats } = ctx;
  const page = h('section', { class: 'page', id: 'page-statistik' });
  page.append(h('div', { class: 'page-head' }, h('h1', { text: 'Statistik' }),
    h('p', { class: 'subtitle', text: 'Dein Fortschritt über alle Übungen und Prüfungen.' })));

  const kpiTotal = kpiTile('Aufgaben bearbeitet', 'target');
  const kpiAcc = kpiTile('Trefferquote', 'check');
  const kpiTopic = kpiTile('Nach Thema', 'keyboard');
  const kpiStreak = kpiTile('Aktuelle Serie', 'flame');
  const kpiExams = kpiTile('Prüfungen', 'trophy');
  page.append(h('div', { class: 'tiles' }, kpiTotal.el, kpiAcc.el, kpiTopic.el, kpiStreak.el, kpiExams.el));

  const barBox = h('div');
  const barEmpty = h('p', { class: 'faint', style: { margin: 0 }, text: 'Noch keine Daten – löse ein paar Aufgaben, dann erscheint hier dein Diagramm.' });
  const barCard = card('', h('h2', { class: 'card-title', text: 'Trefferquote pro Aufgabentyp' }), barBox, barEmpty);
  const lineBox = h('div');
  const lineEmpty = h('p', { class: 'faint', style: { margin: 0 }, text: 'Der Verlauf zeigt, wie sich deine Trefferquote mit jeder Aufgabe entwickelt.' });
  const lineCard = card('', h('h2', { class: 'card-title', text: 'Verlauf: Trefferquote der letzten 10 Aufgaben' }), lineBox, lineEmpty);
  page.append(h('div', { class: 'grid-2' }, barCard, lineCard));

  const examList = h('div', { class: 'list' });
  page.append(card('', h('h2', { class: 'card-title', text: 'Letzte Prüfungen' }), examList));

  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  function refresh() {
    const t = stats.totals();
    kpiTotal.setText(String(t.total));
    kpiAcc.setText(t.total ? `${Math.round(t.accuracy)} %` : '–');
    kpiStreak.set(`${t.streak} <small>· Rekord ${t.best_streak}</small>`);
    const perTopic = stats.perTopic();
    const parts = [];
    for (const topic of meta.topics) {
      const [ok, total] = perTopic[topic.key] || [0, 0];
      if (total) parts.push(`<span class="topic-line"><small>${esc(topic.short)}</small>${Math.round((ok / total) * 100)} %</span>`);
    }
    kpiTopic.set(parts.length ? parts.join('') : '–');
    kpiExams.setText(String(t.exams));

    const perKind = stats.perKind();
    barEmpty.hidden = perKind.length > 0;
    barBox.hidden = perKind.length === 0;
    if (perKind.length) {
      barChart(barBox, perKind.map((r) => ({ label: kindShort(r.kind), ok: r.ok, total: r.total })));
    }

    let values = stats.rollingAccuracy(10);
    lineEmpty.hidden = values.length >= 2;
    lineBox.hidden = values.length < 2;
    if (values.length >= 2) {
      const offset = Math.max(0, values.length - 200); // Nummerierung fortlaufend, auch wenn nur die letzten 200 gezeigt werden
      values = values.slice(-200);
      lineChart(lineBox, values, offset);
    }

    clear(examList);
    const exams = stats.recentExams(8).slice().reverse();
    if (!exams.length) {
      examList.append(h('p', { class: 'faint', style: { margin: '12px 0 0' }, text: 'Noch keine Prüfung abgelegt.' }));
      return;
    }
    for (const e of exams) {
      const when = new Date(e.t);
      const p = (n) => String(n).padStart(2, '0');
      const whenText = Number.isNaN(when.getTime()) ? e.t : `${p(when.getDate())}.${p(when.getMonth() + 1)}.${when.getFullYear()}  ${p(when.getHours())}:${p(when.getMinutes())}`;
      const pct = e.total ? (e.score / e.total) * 100 : 0;
      const topic = meta.topics.find((x) => x.key === e.topic);
      const diff = (e.diff || '–');
      examList.append(h('div', { class: 'list-row' },
        h('span', { class: 'mono', text: whenText }),
        topic ? badge(topic.short, 'neutral') : null,
        h('span', { class: 'muted', text: `Schwierigkeit: ${diff.charAt(0).toUpperCase() + diff.slice(1)}` }),
        h('span', { class: 'muted', text: `Dauer ${fmtTime(e.s || 0)}` }),
        h('span', { class: 'grow' }),
        h('span', { class: 'mono', text: `${e.score} / ${e.total}` }),
        badge(`${Math.round(pct)} %`, pct >= 60 ? 'ok' : 'bad')));
    }
  }

  function kindShort(kind) {
    for (const t of meta.topics) {
      const k = t.kinds.find((x) => x.key === kind);
      if (k) return k.short;
    }
    return kind;
  }

  let resizeTimer = null;
  window.addEventListener('resize', () => {
    if (page.hidden) return;
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(refresh, 150);
  });
  settings.on((key) => { if (key === 'dark' && !page.hidden) refresh(); });

  return { el: page, key: 'statistik', show: refresh, refresh };
}
