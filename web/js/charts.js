// Diagramme der Statistik ohne Bibliothek: Balken als HTML, Verlauf als handgezeichnetes SVG.
import { h, clear } from './ui.js';

const SVG = 'http://www.w3.org/2000/svg';

function svgEl(tag, attrs = {}) {
  const el = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  return el;
}

// Trefferquote pro Aufgabentyp: [{label, ok, total}] – erster Eintrag oben
export function barChart(container, rows) {
  clear(container);
  const list = h('div', { class: 'bars' });
  for (const r of rows) {
    const pct = r.total ? Math.round((r.ok / r.total) * 100) : 0;
    const fill = h('div');
    list.append(h('div', { class: 'bar-row' },
      h('span', { class: 'lbl', text: `${r.label}  (${r.ok}/${r.total})` }),
      h('div', { class: 'track' }, fill),
      h('span', { class: 'pct', text: `${pct} %` })));
    requestAnimationFrame(() => { fill.style.width = `${pct}%`; });
  }
  container.append(list);
}

// Verlauf: Werte 0–100, x-Nummerierung ab `offset + 1`
export function lineChart(container, values, offset = 0) {
  clear(container);
  const width = Math.max(240, container.clientWidth || 600);
  const height = 260;
  const pad = { l: 44, r: 12, t: 12, b: 34 };
  const svg = svgEl('svg', { class: 'linechart', viewBox: `0 0 ${width} ${height}`, width: '100%', height });
  const plotW = width - pad.l - pad.r;
  const plotH = height - pad.t - pad.b;
  const n = values.length;
  const x = (i) => pad.l + (n > 1 ? (i / (n - 1)) * plotW : plotW / 2);
  const y = (v) => pad.t + plotH - (v / 100) * plotH;

  // Raster + y-Achse
  for (let v = 0; v <= 100; v += 20) {
    svg.append(svgEl('line', { class: 'grid', x1: pad.l, x2: width - pad.r, y1: y(v), y2: y(v) }));
    const t = svgEl('text', { x: pad.l - 8, y: y(v) + 4, 'text-anchor': 'end' });
    t.textContent = `${v} %`;
    svg.append(t);
  }
  svg.append(svgEl('line', { class: 'axis', x1: pad.l, x2: width - pad.r, y1: y(0), y2: y(0) }));
  svg.append(svgEl('line', { class: 'axis', x1: pad.l, x2: pad.l, y1: pad.t, y2: y(0) }));

  // x-Beschriftung (bis 10 Ticks)
  const ticks = Math.min(10, n);
  for (let k = 0; k < ticks; k++) {
    const i = Math.round((k / Math.max(1, ticks - 1)) * (n - 1));
    const t = svgEl('text', { x: x(i), y: height - pad.b + 16, 'text-anchor': 'middle' });
    t.textContent = String(offset + i + 1);
    svg.append(t);
  }
  const title = svgEl('text', { x: pad.l + plotW / 2, y: height - 4, 'text-anchor': 'middle' });
  title.textContent = 'Aufgabe Nr.';
  svg.append(title);

  // Fläche mit Verlauf + Linie
  const defs = svgEl('defs');
  const grad = svgEl('linearGradient', { id: 'lc-grad', x1: 0, x2: 0, y1: 0, y2: 1 });
  grad.append(svgEl('stop', { offset: '0', 'stop-color': 'var(--accent)', 'stop-opacity': 0.35 }));
  grad.append(svgEl('stop', { offset: '1', 'stop-color': 'var(--accent)', 'stop-opacity': 0 }));
  defs.append(grad);
  svg.append(defs);
  const pts = values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`);
  svg.append(svgEl('path', { fill: 'url(#lc-grad)', d: `M${x(0).toFixed(1)},${y(0).toFixed(1)} L${pts.join(' L')} L${x(n - 1).toFixed(1)},${y(0).toFixed(1)} Z` }));
  svg.append(svgEl('path', { class: 'line', d: `M${pts.join(' L')}` }));
  container.append(svg);
}
