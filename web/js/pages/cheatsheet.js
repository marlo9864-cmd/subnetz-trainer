// Spickzettel – je Thema ein eigenes Blatt, oben umschaltbar (Inhalte wie ui/pages/cheatsheet.py).
import { h, card, cardHead, badge, segmented, stepsList, fmtInt, setState } from '../ui.js';
import { groupShort } from '../store.js';

function table(columns, rows, { rowClass = null } = {}) {
  const thead = h('thead', null, h('tr', null, ...columns.map((c) => h('th', { text: c }))));
  const tbody = h('tbody');
  rows.forEach((cells, i) => {
    const tr = h('tr', { class: rowClass ? rowClass(i) : null });
    cells.forEach((cell) => tr.append(typeof cell === 'string' ? h('td', { text: cell }) : h('td', { class: cell.cls || '', text: cell.text })));
    tbody.append(tr);
  });
  return h('div', { class: 'table-wrap' }, h('table', { class: 'sheet' }, thead, tbody));
}

// ---------------------------------------------------------------- Blatt 1: IPv4-Subnetting
function subnettingSheet(data) {
  const rows = data.subnet_rows.map((r) => [
    { text: `/${r.prefix}`, cls: 'strong' },
    { text: r.mask, cls: 'strong' },
    r.wildcard,
    { text: fmtInt(r.addresses), cls: 'num' },
    { text: fmtInt(r.hosts), cls: 'num' },
    { text: r.subnets_in_24 == null ? '–' : String(r.subnets_in_24), cls: 'num' },
    { text: String(r.hostbits), cls: 'num' },
  ]);
  const tbl = table(['Präfix', 'Subnetzmaske', 'Wildcard', 'Adressen', 'Nutzbare Hosts', 'Subnetze in /24', 'Hostbits'], rows);
  const tableCard = card('tight', tbl);

  const powers = h('div', { class: 'powers' });
  for (let i = 0; i < 17; i++) {
    powers.append(h('span', { class: 'muted', html: `2<sup>${i}</sup>` }), h('span', { class: 'v', text: fmtInt(data.powers_of_two[i]) }));
  }
  const powersCard = card('', cardHead('statistik', 'Zweierpotenzen'), powers,
    h('p', { class: 'faint', style: { margin: 0 }, html: 'Hostbits h → 2<sup>h</sup> Adressen, davon 2<sup>h</sup> − 2 nutzbar. Ausnahmen: /31 → 2 Hosts (RFC 3021, Punkt-zu-Punkt), /32 → genau 1 Host.' }));

  const octets = h('div', { class: 'octets' }, h('span', { class: 'k', text: 'Bit-Stelle' }));
  for (const v of [128, 64, 32, 16, 8, 4, 2, 1]) octets.append(h('span', { class: 'v', text: String(v) }));
  for (const [label, key] of [['Einsen', 'ones'], ['Maskenwert', 'mask'], ['Blockgröße', 'block']]) {
    octets.append(h('span', { class: 'k', text: label }));
    for (const r of data.octet_rows) octets.append(h('span', { class: 'v', text: String(r[key]) }));
  }
  const octetCard = card('', cardHead('target', 'Oktett-Werte & Maskenzahlen'), h('div', { class: 'table-wrap' }, octets),
    h('p', { class: 'faint', style: { margin: 0 }, text: 'Blockgröße = 256 − Maskenwert: Die Netzadressen im interessanten Oktett sind Vielfache davon.' }));

  const method = card('', cardHead('lightbulb', 'Rezept in fünf Schritten'), stepsList([
    ['Präfix → Maske', '/26 = 8 + 8 + 8 + 2 Einsen → 255.255.255.<b>192</b>'],
    ['Interessantes Oktett finden', 'Das Oktett, in dem die Maske weder 255 noch 0 ist (hier das 4.).'],
    ['Blockgröße', '256 − 192 = <b>64</b>. Netze beginnen bei 0, 64, 128, 192.'],
    ['Netzadresse', 'IP-Oktett auf das größte Vielfache der Blockgröße abrunden, das nicht größer ist: 77 → <b>64</b> (64 bliebe 64).'],
    ['Broadcast & Hosts', 'Netz + 64 − 1 = <b>127</b> Broadcast; Hosts 65 – 126; 2<sup>6</sup> − 2 = 62 nutzbar.'],
  ]));

  const vlsmCard = card('', cardHead('target', 'VLSM, Sammelroute, Adressart'), stepsList([
    ['VLSM-Reihenfolge', 'Bedarf absteigend sortieren (gleicher Bedarf alphabetisch), je Abteilung Hosts + 2 → nächste Zweierpotenz = Blockgröße, Blöcke lückenlos ab Netzanfang vergeben: A 100, B 50, C 20, D 10 in 192.168.10.0/24 → A <b>.0/25</b>, B <b>.128/26</b>, C <b>.192/27</b>, D <b>.224/28</b>.'],
    ['Warum groß zuerst?', 'Große Blöcke zuerst halten jeden Block an seiner Grenze (Vielfaches seiner Größe) – klein zuerst gäbe Lücken oder Netze, die nicht auf ihrer Grenze liegen.'],
    ['Sammelroute', 'Erstes und letztes Netz binär vergleichen, gleiche Bits von links zählen = Präfix: 192.168.4.0/24 – 192.168.7.0/24 → <b>192.168.4.0/22</b>.'],
    ['Nicht ausgerichtet?', 'Liegen die Netze nicht auf einer Zweierpotenz-Grenze, enthält die kleinste Sammelroute zusätzliche Netze: 192.168.3.0 und 192.168.4.0 (/24) → 192.168.0.0/21 mit acht /24.'],
    ['Adressart', 'Hostbits alle 0 = Netzadresse, alle 1 = Broadcast, sonst Hostadresse: 10.1.2.63/26 → Block 0–63 → <b>Broadcast</b>.'],
  ]));

  const el = h('div', { class: 'page', style: { padding: 0 } }, tableCard, h('div', { class: 'grid-2' }, powersCard, octetCard, h('div', { class: 'span' }, method), h('div', { class: 'span' }, vlsmCard)));
  let current = 24;
  const rowsEl = tbl.querySelectorAll('tbody tr');
  const recolor = () => rowsEl.forEach((tr, i) => tr.classList.toggle('current', i === current));
  recolor();
  return {
    el,
    setCurrentPrefix(p) { current = p >= 0 && p <= 32 ? p : -1; recolor(); },
    get currentPrefix() { return current; },
    scrollToCurrent() {
      if (current < 0) { window.scrollTo({ top: 0 }); return; }
      const tr = rowsEl[current];
      if (tr) {
        const top = tr.getBoundingClientRect().top + window.scrollY - window.innerHeight / 2;
        window.scrollTo({ top: Math.max(0, top) });
      }
    },
  };
}

// ---------------------------------------------------------------- Blatt 2: Zahlensysteme
function numberSystemsSheet(data) {
  const hexTable = card('tight', table(['Dezimal', 'Binär (4 Bit)', 'Hex'], data.hex_rows.map((r) => [{ text: String(r.dec), cls: 'strong' }, r.bin, { text: r.hex, cls: 'strong' }])));

  const powers = h('div', { class: 'powers' });
  for (let i = 0; i < 16; i++) powers.append(h('span', { class: 'muted', html: `2<sup>${i}</sup>` }), h('span', { class: 'v', text: fmtInt(data.powers_of_two[i]) }));
  const hexPowers = h('div', { class: 'powers' });
  for (let i = 0; i < 5; i++) hexPowers.append(h('span', { class: 'muted', html: `16<sup>${i}</sup>` }), h('span', { class: 'v', text: fmtInt(data.powers_of_sixteen[i]) }));
  const placeCard = card('', cardHead('statistik', 'Stellenwerte'),
    h('div', { class: 'section-label', text: 'Zweierpotenzen (Binär)' }), powers,
    h('div', { class: 'section-label', text: 'Sechzehnerpotenzen (Hex)' }), hexPowers,
    h('p', { class: 'faint', style: { margin: 0 }, text: '8 Bit = 1 Byte = 2 Hex-Ziffern = Werte 0 bis 255. 16 Bit = 4 Hex-Ziffern = 0 bis 65.535.' }));

  const notation = h('div', { class: 'kv', style: { gridTemplateColumns: 'auto auto 1fr' } });
  for (const [name, value, alt] of [
    ['Binär', '1011 0110', '0b10110110 · 10110110<sub>2</sub>'],
    ['Dezimal', '182', '182<sub>10</sub> (Alltag, ohne Zusatz)'],
    ['Hexadezimal', 'B6', '0xB6 · B6h · B6<sub>16</sub> · Groß-/Kleinschreibung egal'],
    ['Oktal', '755', '0o755 · 755<sub>8</sub> · Ziffern 0–7, z. B. Unix-Rechte rwxr-xr-x'],
    ['IPv4', '192.168.1.10', '4 Oktette · je 8 Bit · binär 11000000.10101000.00000001.00001010'],
  ]) {
    notation.append(h('span', { class: 'k', text: name }), h('span', { class: 'mono', text: value }), h('span', { class: 'muted', html: alt, style: { overflowWrap: 'anywhere' } }));
  }
  const notationCard = card('', cardHead('keyboard', 'Schreibweisen'), notation,
    h('p', { class: 'faint', style: { margin: 0 }, text: 'Beim Antworten sind 0b…, 0x…, …h, Groß-/Kleinschreibung, Leerzeichen zwischen Vierergruppen und Tausenderpunkte erlaubt. Die tiefgestellte Basis (₂, ₁₀, ₁₆) nicht mit eintippen.' }));

  const method = card('', cardHead('lightbulb', 'Rezepte zum Umrechnen'), stepsList([
    ['Dezimal → Binär', 'Größte Zweierpotenz abziehen, die passt (1), sonst 0: 182 = 128 + 32 + 16 + 4 + 2 → <b>1011 0110</b>. Oder fortlaufend durch 2 teilen und die Reste von unten nach oben lesen.'],
    ['Binär → Dezimal', 'Stellenwerte 128 64 32 16 8 4 2 1 unter die Bits schreiben, nur die Einsen addieren: 1011 0110 → 128 + 32 + 16 + 4 + 2 = <b>182</b>.'],
    ['Dezimal → Hex', 'Fortlaufend durch 16 teilen: 182 ÷ 16 = 11 Rest 6, 11 ÷ 16 = 0 Rest 11 → Reste von unten: 11 = B, 6 → <b>B6</b>.'],
    ['Hex → Dezimal', 'Jede Ziffer mal Stellenwert (1, 16, 256, 4096): B6 = 11 × 16 + 6 × 1 = <b>182</b>.'],
    ['Binär ↔ Hex', 'Von rechts in Vierergruppen teilen, jede Gruppe ist genau eine Hex-Ziffer: 1011 | 0110 → B | 6. Rückwärts jede Ziffer in 4 Bit schreiben. IPv4: jedes Oktett = 8 Bit = 2 Hex-Ziffern.'],
    ['Oktal', 'Wie Hex, nur mit Basis 8: Dezimal → Oktal fortlaufend durch 8 teilen, Binär ↔ Oktal in Dreiergruppen: 493 = <b>755</b><sub>8</sub> = 111 101 101<sub>2</sub>.'],
  ]));

  const el = h('div', { class: 'page', style: { padding: 0 } }, h('div', { class: 'grid-2' }, hexTable, h('div', { class: 'page', style: { padding: 0 } }, placeCard, notationCard)), method);
  return { el };
}

// ---------------------------------------------------------------- Blatt 3: IPv6-Grundlagen
function ipv6Sheet() {
  const structure = h('div', { class: 'kv' });
  for (const [bits, name, desc] of [
    ['Bit 1–48', 'Globales Routing-Präfix', 'vom Provider, z. B. 2001:db8:abcd'],
    ['Bit 49–64', 'Subnetz-ID', '16 Bit = 65.536 Subnetze pro /48, hier 0012'],
    ['Bit 65–128', 'Interface-ID', '64 Bit für das Gerät, hier ::1'],
  ]) structure.append(h('span', { class: 'mono', style: { fontSize: '13px' }, text: bits }), h('span', { class: 'muted', html: `<b>${name}</b> – ${desc}` }));
  const structureCard = card('', cardHead('globe', 'Aufbau einer IPv6-Adresse'),
    h('p', { class: 'muted', style: { margin: 0 }, text: '128 Bit = 8 Gruppen × 16 Bit, jede Gruppe 4 Hex-Ziffern, getrennt durch Doppelpunkte.' }),
    h('p', { class: 'mono', style: { margin: 0, overflowWrap: 'anywhere' }, text: '2001:0db8:abcd:0012:0000:0000:0000:0001' }),
    structure,
    h('p', { class: 'faint', style: { margin: 0 }, text: 'Standard-Subnetz ist /64: erste Hälfte Netz, zweite Hälfte Gerät. Keine Broadcast-Adresse; nur die Interface-ID 0 ist als Subnet-Router-Anycast reserviert.' }));

  const rulesCard = card('', cardHead('keyboard', 'Kürzungsregeln (RFC 5952)'),
    h('ul', { class: 'bullets' }, ...[
      'Führende Nullen in jeder Gruppe weglassen: 0db8 → db8, 0000 → 0.',
      'Die längste Folge aus mindestens zwei Nullgruppen durch „::“ ersetzen – nur einmal pro Adresse.',
      'Bei zwei gleich langen Folgen wird die erste gekürzt.',
      'Eine einzelne Nullgruppe bleibt „0“ (kein „::“).',
      'Kleinbuchstaben für a–f.',
    ].map((r) => h('li', { text: r }))),
    h('p', { class: 'faint', style: { margin: 0, overflowWrap: 'anywhere' }, text: 'Beispiel: 2001:0db8:0000:0000:0001:0000:0000:0005 → 2001:db8::1:0:0:5 (Gleichstand → erste Folge).' }));

  const prefixes = h('div', { class: 'kv', style: { gridTemplateColumns: 'auto 1fr 1fr' } });
  for (const [pre, who, sub] of [
    ['/32', 'Provider-Zuteilung', '65.536 × /48'], ['/48', 'Standort / Firma', '65.536 × /64'],
    ['/56', 'Privatkunde (typisch)', '256 × /64'], ['/60', 'kleiner Anschluss', '16 × /64'],
    ['/64', 'ein Subnetz (LAN/VLAN)', '2<sup>64</sup> Interface-IDs'], ['/128', 'einzelner Host', 'z. B. ::1'],
  ]) prefixes.append(h('span', { class: 'mono', style: { fontSize: '13px' }, text: pre }), h('span', { class: 'muted', text: who }), h('span', { class: 'faint', html: sub }));
  const prefixCard = card('', cardHead('target', 'Typische Präfixlängen'), prefixes,
    h('p', { class: 'faint', style: { margin: 0 }, text: 'Anzahl Subnetze = 2^(neue Länge − alte Länge). In IPv6 wird nichts abgezogen.' }));

  const typesCard = card('tight', table(['Präfix', 'Typ', 'Bedeutung'], [
    ['2000::/3', 'Global Unicast', 'erste Gruppe 2000–3fff · weltweit routbar (öffentlich)'],
    ['fe80::/10', 'Link-Local', 'fe80–febf · nur im eigenen Netzsegment, auf jeder Schnittstelle automatisch'],
    ['fc00::/7', 'Unique Local (ULA)', 'praktisch fd00::/8 · privat, nicht im Internet routbar'],
    ['fec0::/10', 'Site-Local (veraltet)', 'fec0–feff · 2004 abgeschafft (RFC 3879) – heute Unique Local'],
    ['ff00::/8', 'Multicast', 'ff02::1 alle Knoten · ff02::2 alle Router · ff02::1:ff…/104 Solicited-Node'],
    ['::1/128', 'Loopback', 'der eigene Rechner (wie 127.0.0.1)'],
    ['::/128', 'Unspezifiziert', '„noch keine Adresse“, z. B. beim Start'],
    ['2001:db8::/32', 'Dokumentation', 'nur für Beispiele und Übungen'],
    ['::ffff:0:0/96', 'IPv4-mapped', 'IPv4-Adressen in IPv6-Schreibweise, z. B. ::ffff:192.0.2.1'],
  ].map(([pre, name, desc]) => [{ text: pre, cls: 'strong' }, { text: name, cls: 'ui strong' }, { text: desc, cls: 'ui' }])));

  const compare = h('div', { class: 'compare' }, h('span'), h('span', { class: 'section-label', text: 'IPv4' }), h('span', { class: 'section-label', text: 'IPv6' }));
  for (const [what, v4, v6] of [
    ['Länge', '32 Bit', '128 Bit'], ['Schreibweise', 'dezimal, 4 Oktette', 'hex, 8 Gruppen'],
    ['Netzgröße', 'Subnetzmaske', 'nur Präfixlänge /n'], ['Broadcast', 'ja', 'nein – Multicast ff02::1'],
    ['Adressauflösung', 'ARP', 'NDP (Neighbor Discovery)'], ['Konfiguration', 'DHCP / manuell', 'SLAAC, DHCPv6, manuell'],
    ['privat', '10/8, 172.16/12, 192.168/16', 'fd00::/8 (ULA)'], ['Loopback', '127.0.0.1', '::1'],
  ]) compare.append(h('span', { class: 'k', text: what }), h('span', { class: 'mono', text: v4 }), h('span', { class: 'mono', text: v6 }));
  const compareCard = card('', cardHead('statistik', 'IPv4 ↔ IPv6'), compare);

  const method = card('', cardHead('lightbulb', 'Rezepte'), stepsList([
    ['Kürzen', 'Führende Nullen jeder Gruppe streichen → längste Folge aus mindestens zwei Nullgruppen wird „::“ (bei Gleichstand die erste) → einzelne Nullgruppe bleibt „0“. Beispiel: 2001:0db8:0000:0000:0000:ff00:0042:8329 → <b>2001:db8::ff00:42:8329</b>.'],
    ['Ausschreiben', 'Vorhandene Gruppen zählen, „::“ durch die fehlenden 0000-Gruppen ersetzen, jede Gruppe auf vier Ziffern auffüllen.'],
    ['Netzpräfix', '/64 = vier Gruppen bleiben, Rest 0. /48 = drei Gruppen. /56 = drei Gruppen + die ersten zwei Hex-Ziffern der vierten. Ergebnis kürzen und /Länge anhängen: 2001:db8:abcd:1234::/64.'],
    ['Subnetze aus /48', 'Die vierte Gruppe ist die Subnetz-ID (16 Bit = 65.536 Subnetze). Nummer in Hex eintragen: Subnetz 17 → 2001:db8:1:<b>11</b>::/64. In /52 teilen: nur die erste Ziffer (Nr. 3 → :<b>3</b>000::/52); /56: die ersten zwei Ziffern; /56 → /64: die letzten zwei.'],
    ['EUI-64', 'MAC halbieren, ff:fe einfügen, im ersten Byte das Bit mit Wert 2 kippen: 00:1a:2b:3c:4d:5e → <b>021a:2bff:fe3c:4d5e</b> → Link-Local fe80::21a:2bff:fe3c:4d5e.'],
    ['Solicited-Node', 'Letzte 24 Bit (sechs Hex-Ziffern) an ff02::1:ff hängen: 2001:db8:acad:1:21a:2bff:fe3c:4d5e → <b>ff02::1:ff3c:4d5e</b>.'],
    ['Erste und letzte Adresse', 'Erste = das Präfix selbst, letzte = alle Bits hinter /n auf 1: 2001:db8:a:40::/58 → 2001:db8:a:40:: bis <b>2001:db8:a:7f:ffff:ffff:ffff:ffff</b>.'],
  ]));

  const scopes = h('div', { class: 'kv', style: { gridTemplateColumns: 'auto auto 1fr' } });
  for (const [code, name, desc] of [['1', 'Interface-Local', 'nur die eigene Schnittstelle'], ['2', 'Link-Local', 'eigenes Segment: ff02::1 alle Knoten, ff02::2 alle Router'], ['5', 'Site-Local', 'ganzer Standort: ff05::1:3 alle DHCPv6-Server'], ['8', 'Organization-Local', 'ganze Organisation, mehrere Standorte'], ['e', 'Global', 'weltweit: ff0e::101 NTP']]) {
    scopes.append(h('span', { class: 'mono', style: { fontSize: '13px' }, text: code }), h('span', { class: 'muted', html: `<b>${name}</b>` }), h('span', { class: 'faint', text: desc }));
  }
  const multicastCard = card('', cardHead('target', 'Multicast: Scope und Solicited-Node'),
    h('p', { class: 'muted', style: { margin: 0 }, html: 'Aufbau: ff + Flags (3. Hex-Ziffer) + Scope (4. Hex-Ziffer) + Gruppen-ID, z. B. ff<b>0</b><b>2</b>::1 – Flags 0 (fest vergeben), Scope 2.' }),
    scopes,
    h('p', { class: 'faint', style: { margin: 0, overflowWrap: 'anywhere' }, text: 'Solicited-Node-Gruppe jeder Unicast-Adresse: ff02::1:ff + die letzten 24 Bit – …:fe3c:4d5e → ff02::1:ff3c:4d5e. Neighbor Discovery fragt dort statt per Broadcast.' }));

  const el = h('div', { class: 'page', style: { padding: 0 } }, structureCard, h('div', { class: 'grid-2' }, rulesCard, prefixCard), typesCard, multicastCard, compareCard, method);
  return { el };
}

// ---------------------------------------------------------------- Blatt 4: Ports & Dienste
// Tabelle aus topics/ports.py (über bridge.cheatsheet_json) – keine zweite Tabelle in JavaScript
function portsSheet(data, stats) {
  const progressBadges = {};
  const stufenCards = data.stufen.map((stufe) => {
    const b = badge('', 'neutral');
    b.title = 'Sicher = die letzten drei Antworten zu diesem Eintrag waren richtig';
    progressBadges[stufe.key] = b;
    const rows = stufe.rows.map((r) => [
      { text: String(r.rank), cls: 'num' },
      { text: r.ports, cls: 'strong' },
      r.proto,
      { text: r.service, cls: 'text strong' },
      { text: r.purpose + (r.note ? ` (${r.note})` : ''), cls: 'text wide' },
      { text: r.encrypted, cls: 'text' },
    ]);
    const head = h('div', { class: 'row' }, cardHead('plug', stufe.title), h('span', { style: { flex: '1' } }), b);
    head.style.padding = '8px 8px 0';
    return card('tight', head, table(['#', 'Port', 'Protokoll', 'Dienst', 'Wofür', 'verschlüsselt'], rows));
  });

  const ranges = h('div', { class: 'kv', style: { gridTemplateColumns: 'auto 1fr' } });
  for (const r of data.ranges) {
    ranges.append(h('span', { class: 'mono', style: { fontSize: '13px' }, text: `${r.from}–${r.to}` }), h('span', { class: 'muted', text: r.name.split(' (')[0] }));
  }
  const rangesCard = card('', cardHead('target', 'Portbereiche (IANA, RFC 6335)'), ranges,
    h('p', { class: 'faint', style: { margin: 0 }, text: 'System Ports brauchen unter Unix besondere Rechte; Dynamic/Private Ports vergibt das Betriebssystem für ausgehende Verbindungen.' }));
  const tlsCard = card('', cardHead('lightbulb', 'Merkhilfe'),
    h('p', { class: 'muted', style: { margin: 0 }, html: `<b>${data.tls_hint}</b>` }),
    h('p', { class: 'faint', style: { margin: 0 }, text: 'STARTTLS (bei FTP: AUTH TLS) verschlüsselt eine Klartext-Verbindung nachträglich – SMTP 25, IMAP 143, POP3 110, FTP 21, LDAP 389.' }));
  const conf = h('div', { class: 'confusions' });
  for (const [a, b] of data.confusions) {
    conf.append(h('span', { class: 'mono', text: a }), h('span', { class: 'faint', text: '↔' }), h('span', { class: 'mono', text: b }));
  }
  const confCard = card('', cardHead('x', 'Verwechslungsgefahren'), conf);

  // .ports-sheet begrenzt Blatt und Karten auf die Seitenbreite – sonst wachsen sie auf Tabellenbreite,
  // statt die Tabellen seitlich scrollen zu lassen (iPhone)
  const el = h('div', { class: 'page ports-sheet', style: { padding: 0 } }, ...stufenCards,
    h('p', { class: 'faint', style: { margin: 0 }, text: data.special_note }),
    h('div', { class: 'grid-2' }, rangesCard, tlsCard), confCard);

  function refreshProgress() {
    const progress = Object.fromEntries(stats.itemProgress('ports').map((g) => [g.group, g]));
    for (const [key, b] of Object.entries(progressBadges)) {
      const g = progress[key];
      b.hidden = !g;
      if (g) {
        b.textContent = `${groupShort(g.title)}: ${g.sure} von ${g.total} sicher`;
        setState(b, g.sure === g.total ? 'ok' : 'neutral');
      }
    }
  }
  return { el, refreshProgress };
}

// ---------------------------------------------------------------- Seite
export function createCheatSheetPage(ctx) {
  const { meta, settings, stats } = ctx;
  const page = h('section', { class: 'page', id: 'page-spickzettel' });
  const topicSwitch = segmented(meta.topics.map((t) => ({ key: t.key, label: t.short, icon: t.icon })), settings.topic, (key) => setTopic(key, true));
  const currentBadge = badge('Aktuell: /24');
  page.append(h('div', { class: 'page-head' }, h('h1', { text: 'Spickzettel' }),
    h('div', { class: 'controls' }, topicSwitch.el, currentBadge),
    h('p', { class: 'subtitle', text: 'Alles Wichtige auf einen Blick – pro Thema ein Blatt.' })));

  const sheets = {
    subnetting: subnettingSheet(meta.cheatsheet),
    zahlensysteme: numberSystemsSheet(meta.cheatsheet),
    ipv6: ipv6Sheet(),
    ports: portsSheet(meta.cheatsheet.ports, stats),
  };
  for (const s of Object.values(sheets)) { s.el.hidden = true; page.append(s.el); }
  let currentKey = 'subnetting';

  function setTopic(key, remember) {
    currentKey = sheets[key] ? key : 'subnetting';
    for (const [k, s] of Object.entries(sheets)) s.el.hidden = k !== currentKey;
    topicSwitch.set(currentKey);
    currentBadge.hidden = currentKey !== 'subnetting';
    if (remember && key !== settings.topic && sheets[key]) settings.topic = key;
    if (currentKey === 'ports') sheets.ports.refreshProgress();
    window.scrollTo({ top: 0 });
  }

  function setCurrentPrefix(prefix) {
    sheets.subnetting.setCurrentPrefix(prefix);
    const p = sheets.subnetting.currentPrefix;
    currentBadge.textContent = p >= 0 ? `Aktuell: /${p}` : 'Aktuell: –';
  }

  setTopic(settings.topic, false);
  return {
    el: page,
    key: 'spickzettel',
    show() {
      setTopic(settings.topic, false);
      if (currentKey === 'subnetting') setTimeout(() => sheets.subnetting.scrollToCurrent(), 0);
    },
    setTopic,
    setCurrentPrefix,
  };
}
