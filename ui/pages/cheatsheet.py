"""Spickzettel – je Thema ein eigenes Blatt, oben umschaltbar."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtGui import QBrush, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config import config
from solver import block_size, int_to_ip, mask_from_prefix, usable_hosts, wildcard
from theme import MONO_FONT, Palette, qcolor, theme
from stats import Stats, group_short
from topics import registry
from topics.ports import cheatsheet_data as ports_cheatsheet
from topics.zahlensysteme import HEX_DIGITS, to_bin
from ui.pages.base import BasePage
from ui.widgets import Badge, Card, IconLabel, Segmented, label


def _card_head(card: Card, icon: str, title: str) -> None:
    head = QHBoxLayout()
    head.setSpacing(10)
    head.addWidget(IconLabel(icon, 20, "accent"))
    head.addWidget(label(title, "CardTitle"))
    head.addStretch()
    card.body.addLayout(head)


def _styled_table(rows: int, columns: list[str], row_height: int = 38) -> QTableWidget:
    table = QTableWidget(rows, len(columns))
    table.setHorizontalHeaderLabels(columns)
    table.verticalHeader().setVisible(False)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    table.horizontalHeader().setHighlightSections(False)
    table.verticalHeader().setDefaultSectionSize(row_height)
    table.setFixedHeight(row_height * rows + 44)
    table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    return table


def _mono_item(text: str, align_right: bool = False) -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    font = QFont(MONO_FONT)
    font.setPixelSize(13)
    item.setFont(font)
    item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | (Qt.AlignmentFlag.AlignRight if align_right else Qt.AlignmentFlag.AlignLeft))
    return item


def _steps_card(icon: str, title: str, steps: list[tuple[str, str]]) -> tuple[Card, list[QLabel]]:
    """Karte mit nummerierten Schritten; gibt die Textlabels zurück (für Theme-Wechsel)."""
    card = Card()
    _card_head(card, icon, title)
    grid = QGridLayout()
    grid.setHorizontalSpacing(14)
    grid.setVerticalSpacing(10)
    labels: list[QLabel] = []
    for i, (head, text) in enumerate(steps):
        num = QLabel(str(i + 1))
        num.setObjectName("StepNumber")
        num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(num, i, 0, Qt.AlignmentFlag.AlignTop)
        lbl = label("", "Muted", wrap=True)
        lbl.setProperty("title_text", head)
        lbl.setProperty("plain_text", text)
        grid.addWidget(lbl, i, 1)
        labels.append(lbl)
    card.body.addLayout(grid)
    return card, labels


def _recolor_steps(labels: list[QLabel], palette: Palette) -> None:
    for lbl in labels:
        lbl.setText(f"<b>{lbl.property('title_text')}</b> &nbsp; "
                    f"<span style='color:{palette.text_muted}'>{lbl.property('plain_text')}</span>")


# ----------------------------------------------------------------------------
# Blatt 1: IPv4-Subnetting
# ----------------------------------------------------------------------------

SUBNET_COLUMNS = ["Präfix", "Subnetzmaske", "Wildcard", "Adressen", "Nutzbare Hosts", "Subnetze in /24", "Hostbits"]


class SubnettingSheet(QWidget):
    def __init__(self, page: "CheatSheetPage") -> None:
        super().__init__()
        self.page = page
        self.current_prefix = 24
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(20)

        table_card = Card(padding=8)
        self.table = _styled_table(33, SUBNET_COLUMNS)
        header = self.table.horizontalHeader()
        for col, width in enumerate((84, 176, 176)):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self.table.setColumnWidth(col, width)
        for col in range(3, len(SUBNET_COLUMNS)):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        self._fill_table()
        table_card.body.addWidget(self.table)
        lay.addWidget(table_card)

        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(20)
        grid.addWidget(self._powers_card(), 0, 0)
        grid.addWidget(self._octet_card(), 0, 1)
        method, self._method_labels = _steps_card("lightbulb", "Rezept in fünf Schritten", [
            ("Präfix → Maske", "/26 = 8 + 8 + 8 + 2 Einsen → 255.255.255.<b>192</b>"),
            ("Interessantes Oktett finden", "Das Oktett, in dem die Maske weder 255 noch 0 ist (hier das 4.)."),
            ("Blockgröße", "256 − 192 = <b>64</b>. Netze beginnen bei 0, 64, 128, 192."),
            ("Netzadresse", "IP-Oktett auf das größte Vielfache der Blockgröße abrunden, das nicht größer ist: 77 → <b>64</b> (64 bliebe 64)."),
            ("Broadcast & Hosts", "Netz + 64 − 1 = <b>127</b> Broadcast; Hosts 65 – 126; 2<sup>6</sup> − 2 = 62 nutzbar."),
        ])
        grid.addWidget(method, 1, 0, 1, 2)
        extra, extra_labels = _steps_card("target", "VLSM, Sammelroute, Adressart", [
            ('VLSM-Reihenfolge', 'Bedarf absteigend sortieren (gleicher Bedarf alphabetisch), je Abteilung Hosts + 2 → nächste Zweierpotenz = Blockgröße, Blöcke lückenlos ab Netzanfang vergeben: A 100, B 50, C 20, D 10 in 192.168.10.0/24 → A <b>.0/25</b>, B <b>.128/26</b>, C <b>.192/27</b>, D <b>.224/28</b>.'),
            ('Warum groß zuerst?', 'Große Blöcke zuerst halten jeden Block an seiner Grenze (Vielfaches seiner Größe) – klein zuerst gäbe Lücken oder Netze, die nicht auf ihrer Grenze liegen.'),
            ('Sammelroute', 'Erstes und letztes Netz binär vergleichen, gleiche Bits von links zählen = Präfix: 192.168.4.0/24 – 192.168.7.0/24 → <b>192.168.4.0/22</b>.'),
            ('Nicht ausgerichtet?', 'Liegen die Netze nicht auf einer Zweierpotenz-Grenze, enthält die kleinste Sammelroute zusätzliche Netze: 192.168.3.0 und 192.168.4.0 (/24) → 192.168.0.0/21 mit acht /24.'),
            ('Adressart', 'Hostbits alle 0 = Netzadresse, alle 1 = Broadcast, sonst Hostadresse: 10.1.2.63/26 → Block 0–63 → <b>Broadcast</b>.'),
        ])
        grid.addWidget(extra, 2, 0, 1, 2)
        self._method_labels += extra_labels
        lay.addLayout(grid)
        lay.addStretch()

        theme.changed.connect(self._recolor)
        self._recolor(theme.palette)

    def _fill_table(self) -> None:
        for prefix in range(33):
            values = [
                f"/{prefix}",
                int_to_ip(mask_from_prefix(prefix)),
                int_to_ip(wildcard(prefix)),
                f"{block_size(prefix):,}".replace(",", "."),
                f"{usable_hosts(prefix):,}".replace(",", "."),
                (str(2 ** (prefix - 24)) if prefix >= 24 else "–"),
                str(32 - prefix),
            ]
            for col, text in enumerate(values):
                self.table.setItem(prefix, col, _mono_item(text, align_right=col >= 3))

    def _recolor(self, palette: Palette) -> None:
        accent = qcolor(palette.accent)
        soft = qcolor(palette.accent_soft)
        base_text = qcolor(palette.text)
        muted = qcolor(palette.text_muted)
        for row in range(33):
            is_current = row == self.current_prefix
            for col in range(len(SUBNET_COLUMNS)):
                item = self.table.item(row, col)
                if item is None:
                    continue
                font = item.font()
                font.setBold(is_current)
                item.setFont(font)
                if is_current:
                    item.setBackground(QBrush(soft))
                    item.setForeground(QBrush(accent))
                else:
                    item.setBackground(QBrush(Qt.BrushStyle.NoBrush))
                    item.setForeground(QBrush(base_text if col in (0, 1) else muted))
        _recolor_steps(self._method_labels, palette)

    def set_current_prefix(self, prefix: int) -> None:
        self.current_prefix = prefix if 0 <= prefix <= 32 else -1
        self._recolor(theme.palette)

    def scroll_to_current(self) -> None:
        if self.current_prefix < 0:
            self.page.scroll.verticalScrollBar().setValue(0)
            return
        row_y = self.table.rowViewportPosition(self.current_prefix) + self.table.horizontalHeader().height()
        pos = self.table.mapTo(self.page.scroll.widget(), QPoint(0, row_y))
        bar = self.page.scroll.verticalScrollBar()
        bar.setValue(max(0, pos.y() - self.page.scroll.viewport().height() // 2))

    def _powers_card(self) -> Card:
        card = Card()
        _card_head(card, "statistik", "Zweierpotenzen")
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)
        for i in range(0, 17):
            r, c = i % 9, (i // 9) * 2
            grid.addWidget(label(f"2<sup>{i}</sup>", "Muted"), r, c)
            v = label(f"{2 ** i:,}".replace(",", "."), "Mono")
            v.setAlignment(Qt.AlignmentFlag.AlignRight)
            grid.addWidget(v, r, c + 1)
        card.body.addLayout(grid)
        card.body.addWidget(label("Hostbits h → 2<sup>h</sup> Adressen, davon 2<sup>h</sup> − 2 nutzbar. "
                                  "Ausnahmen: /31 → 2 Hosts (RFC 3021, Punkt-zu-Punkt), /32 → genau 1 Host.", "Faint", wrap=True))
        return card

    def _octet_card(self) -> Card:
        card = Card()
        _card_head(card, "target", "Oktett-Werte & Maskenzahlen")
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.addWidget(label("Bit-Stelle", "Faint"), 0, 0)
        for i, v in enumerate((128, 64, 32, 16, 8, 4, 2, 1)):
            lbl = label(str(v), "Mono")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(lbl, 0, i + 1)
        grid.addWidget(label("Einsen", "Faint"), 1, 0)
        grid.addWidget(label("Maskenwert", "Faint"), 2, 0)
        grid.addWidget(label("Blockgröße", "Faint"), 3, 0)
        for ones in range(1, 9):
            mask_val = (0xFF << (8 - ones)) & 0xFF
            for r, text in ((1, str(ones)), (2, str(mask_val)), (3, str(256 - mask_val))):
                lbl = label(text, "Mono")
                lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                grid.addWidget(lbl, r, ones)
        card.body.addLayout(grid)
        card.body.addWidget(label("Blockgröße = 256 − Maskenwert: Die Netzadressen im interessanten Oktett sind Vielfache davon.", "Faint", wrap=True))
        return card


# ----------------------------------------------------------------------------
# Blatt 2: Zahlensysteme
# ----------------------------------------------------------------------------

class NumberSystemsSheet(QWidget):
    def __init__(self, page: "CheatSheetPage") -> None:
        super().__init__()
        self.page = page
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(20)

        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(20)
        grid.addWidget(self._hex_table_card(), 0, 0, 2, 1, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self._place_values_card(), 0, 1)
        grid.addWidget(self._notation_card(), 1, 1, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(grid)

        method, self._method_labels = _steps_card("lightbulb", "Rezepte zum Umrechnen", [
            ("Dezimal → Binär", "Größte Zweierpotenz abziehen, die passt (1), sonst 0: 182 = 128 + 32 + 16 + 4 + 2 → <b>1011 0110</b>. "
                                "Oder fortlaufend durch 2 teilen und die Reste von unten nach oben lesen."),
            ("Binär → Dezimal", "Stellenwerte 128 64 32 16 8 4 2 1 unter die Bits schreiben, nur die Einsen addieren: 1011 0110 → 128 + 32 + 16 + 4 + 2 = <b>182</b>."),
            ("Dezimal → Hex", "Fortlaufend durch 16 teilen: 182 ÷ 16 = 11 Rest 6, 11 ÷ 16 = 0 Rest 11 → Reste von unten: 11 = B, 6 → <b>B6</b>."),
            ("Hex → Dezimal", "Jede Ziffer mal Stellenwert (1, 16, 256, 4096): B6 = 11 × 16 + 6 × 1 = <b>182</b>."),
            ("Binär ↔ Hex", "Von rechts in Vierergruppen teilen, jede Gruppe ist genau eine Hex-Ziffer: 1011 | 0110 → B | 6. "
                            "Rückwärts jede Ziffer in 4 Bit schreiben. IPv4: jedes Oktett = 8 Bit = 2 Hex-Ziffern."),
            ('Oktal', 'Wie Hex, nur mit Basis 8: Dezimal → Oktal fortlaufend durch 8 teilen, Binär ↔ Oktal in Dreiergruppen: 493 = <b>755</b><sub>8</sub> = 111 101 101<sub>2</sub>.'),
        ])
        lay.addWidget(method)
        lay.addStretch()

        theme.changed.connect(self._recolor)
        self._recolor(theme.palette)

    def _hex_table_card(self) -> Card:
        card = Card(padding=8)
        self.table = _styled_table(16, ["Dezimal", "Binär (4 Bit)", "Hex"], row_height=34)
        header = self.table.horizontalHeader()
        for col in range(3):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        for n in range(16):
            self.table.setItem(n, 0, _mono_item(str(n)))
            self.table.setItem(n, 1, _mono_item(to_bin(n).zfill(4)))
            self.table.setItem(n, 2, _mono_item(HEX_DIGITS[n]))
        card.body.addWidget(self.table)
        return card

    def _place_values_card(self) -> Card:
        card = Card()
        _card_head(card, "statistik", "Stellenwerte")
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)
        grid.addWidget(label("Zweierpotenzen (Binär)", "SectionLabel"), 0, 0, 1, 4)
        for i in range(16):
            r, c = 1 + i % 8, (i // 8) * 2
            grid.addWidget(label(f"2<sup>{i}</sup>", "Muted"), r, c)
            v = label(f"{2 ** i:,}".replace(",", "."), "Mono")
            v.setAlignment(Qt.AlignmentFlag.AlignRight)
            grid.addWidget(v, r, c + 1)
        grid.addWidget(label("Sechzehnerpotenzen (Hex)", "SectionLabel"), 9, 0, 1, 4)
        for i in range(5):
            grid.addWidget(label(f"16<sup>{i}</sup>", "Muted"), 10 + i, 0)
            v = label(f"{16 ** i:,}".replace(",", "."), "Mono")
            v.setAlignment(Qt.AlignmentFlag.AlignRight)
            grid.addWidget(v, 10 + i, 1)
        card.body.addLayout(grid)
        card.body.addWidget(label("8 Bit = 1 Byte = 2 Hex-Ziffern = Werte 0 bis 255. 16 Bit = 4 Hex-Ziffern = 0 bis 65.535.", "Faint", wrap=True))
        return card

    def _notation_card(self) -> Card:
        card = Card()
        _card_head(card, "keyboard", "Schreibweisen")
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)
        rows = [
            ("Binär", "1011 0110", "0b10110110 · 10110110<sub>2</sub>"),
            ("Dezimal", "182", "182<sub>10</sub> (Alltag, ohne Zusatz)"),
            ("Hexadezimal", "B6", "0xB6 · B6h · B6<sub>16</sub> · Groß-/Kleinschreibung egal"),
            ("Oktal", "755", "0o755 · 755<sub>8</sub> · Ziffern 0–7, z. B. Unix-Rechte rwxr-xr-x"),
            ("IPv4", "192.168.1.10", "4 Oktette · je 8 Bit · binär 11000000.10101000.00000001.00001010"),
        ]
        for r, (name, value, alt) in enumerate(rows):
            grid.addWidget(label(name, "Faint"), r, 0)
            grid.addWidget(label(value, "Mono"), r, 1)
            grid.addWidget(label(alt, "Muted", wrap=True), r, 2)
        grid.setColumnStretch(2, 1)
        card.body.addLayout(grid)
        card.body.addWidget(label("Beim Antworten sind 0b…, 0x…, …h, Groß-/Kleinschreibung, Leerzeichen zwischen Vierergruppen "
                                  "und Tausenderpunkte erlaubt. Die tiefgestellte Basis (₂, ₁₀, ₁₆) nicht mit eintippen.", "Faint", wrap=True))
        return card

    def _recolor(self, palette: Palette) -> None:
        base_text = qcolor(palette.text)
        muted = qcolor(palette.text_muted)
        for row in range(16):
            for col in range(3):
                item = self.table.item(row, col)
                if item is not None:
                    item.setForeground(QBrush(base_text if col != 1 else muted))
        _recolor_steps(self._method_labels, palette)


# ----------------------------------------------------------------------------
# Blatt 3: IPv6-Grundlagen
# ----------------------------------------------------------------------------

class IPv6Sheet(QWidget):
    def __init__(self, page: "CheatSheetPage") -> None:
        super().__init__()
        self.page = page
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(20)

        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(20)
        grid.addWidget(self._structure_card(), 0, 0, 1, 2)   # volle Breite: das Adressbeispiel bleibt einzeilig
        grid.addWidget(self._rules_card(), 1, 0)
        grid.addWidget(self._prefix_card(), 1, 1)
        grid.addWidget(self._types_card(), 2, 0, 1, 2)
        grid.addWidget(self._multicast_card(), 3, 0, 1, 2)
        grid.addWidget(self._compare_card(), 4, 0, 1, 2)
        lay.addLayout(grid)

        method, self._method_labels = _steps_card("lightbulb", "Rezepte", [
            ("Kürzen", "Führende Nullen jeder Gruppe streichen → längste Folge aus mindestens zwei Nullgruppen wird „::“ "
                       "(bei Gleichstand die erste) → einzelne Nullgruppe bleibt „0“. Beispiel: 2001:0db8:0000:0000:0000:ff00:0042:8329 → <b>2001:db8::ff00:42:8329</b>."),
            ("Ausschreiben", "Vorhandene Gruppen zählen, „::“ durch die fehlenden 0000-Gruppen ersetzen, jede Gruppe auf vier Ziffern auffüllen."),
            ("Netzpräfix", "/64 = vier Gruppen bleiben, Rest 0. /48 = drei Gruppen. /56 = drei Gruppen + die ersten zwei Hex-Ziffern der vierten. "
                           "Ergebnis kürzen und /Länge anhängen: 2001:db8:abcd:1234::/64."),
            ("Subnetze aus /48", "Die vierte Gruppe ist die Subnetz-ID (16 Bit = 65.536 Subnetze). Nummer in Hex eintragen: "
                                 "Subnetz 17 → 2001:db8:1:<b>11</b>::/64. In /52 teilen: nur die erste Ziffer (Nr. 3 → "
                                 ":<b>3</b>000::/52); /56: die ersten zwei Ziffern; /56 → /64: die letzten zwei."),
            ("EUI-64", "MAC halbieren, ff:fe einfügen, im ersten Byte das Bit mit Wert 2 kippen: 00:1a:2b:3c:4d:5e → "
                       "<b>021a:2bff:fe3c:4d5e</b> → Link-Local fe80::21a:2bff:fe3c:4d5e."),
            ('Solicited-Node', 'Letzte 24 Bit (sechs Hex-Ziffern) an ff02::1:ff hängen: 2001:db8:acad:1:21a:2bff:fe3c:4d5e → <b>ff02::1:ff3c:4d5e</b>.'),
            ('Erste und letzte Adresse', 'Erste = das Präfix selbst, letzte = alle Bits hinter /n auf 1: 2001:db8:a:40::/58 → 2001:db8:a:40:: bis <b>2001:db8:a:7f:ffff:ffff:ffff:ffff</b>.'),
        ])
        lay.addWidget(method)
        lay.addStretch()

        theme.changed.connect(self._recolor)
        self._recolor(theme.palette)

    def _structure_card(self) -> Card:
        card = Card()
        _card_head(card, "globe", "Aufbau einer IPv6-Adresse")
        card.body.addWidget(label("128 Bit = 8 Gruppen × 16 Bit, jede Gruppe 4 Hex-Ziffern, getrennt durch Doppelpunkte.", "Muted", wrap=True))
        card.body.addWidget(label("2001:0db8:abcd:0012:0000:0000:0000:0001", "Mono"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        rows = [("Bit 1–48", "Globales Routing-Präfix", "vom Provider, z. B. 2001:db8:abcd"),
                ("Bit 49–64", "Subnetz-ID", "16 Bit = 65.536 Subnetze pro /48, hier 0012"),
                ("Bit 65–128", "Interface-ID", "64 Bit für das Gerät, hier ::1")]
        for r, (bits, name, desc) in enumerate(rows):
            grid.addWidget(label(bits, "Mono"), r, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(label(f"<b>{name}</b> – {desc}", "Muted", wrap=True), r, 1)
        grid.setColumnStretch(1, 1)
        card.body.addLayout(grid)
        card.body.addWidget(label("Standard-Subnetz ist /64: erste Hälfte Netz, zweite Hälfte Gerät. Keine Broadcast-Adresse; nur die Interface-ID 0 ist als Subnet-Router-Anycast reserviert.", "Faint", wrap=True))
        return card

    def _rules_card(self) -> Card:
        card = Card()
        _card_head(card, "keyboard", "Kürzungsregeln (RFC 5952)")
        rules = [
            "Führende Nullen in jeder Gruppe weglassen: 0db8 → db8, 0000 → 0.",
            "Die längste Folge aus mindestens zwei Nullgruppen durch „::“ ersetzen – nur einmal pro Adresse.",
            "Bei zwei gleich langen Folgen wird die erste gekürzt.",
            "Eine einzelne Nullgruppe bleibt „0“ (kein „::“).",
            "Kleinbuchstaben für a–f.",
        ]
        for r in rules:
            card.body.addWidget(label("•  " + r, "Muted", wrap=True))
        card.body.addWidget(label("Beispiel: 2001:0db8:0000:0000:0001:0000:0000:0005 → 2001:db8::1:0:0:5 (Gleichstand → erste Folge).", "Faint", wrap=True))
        return card

    def _types_card(self) -> Card:
        card = Card(padding=8)
        rows = [
            ("2000::/3", "Global Unicast", "erste Gruppe 2000–3fff · weltweit routbar (öffentlich)"),
            ("fe80::/10", "Link-Local", "fe80–febf · nur im eigenen Netzsegment, auf jeder Schnittstelle automatisch"),
            ("fc00::/7", "Unique Local (ULA)", "praktisch fd00::/8 · privat, nicht im Internet routbar"),
            ("fec0::/10", "Site-Local (veraltet)", "fec0–feff · 2004 abgeschafft (RFC 3879) – heute Unique Local"),
            ("ff00::/8", "Multicast", "ff02::1 alle Knoten · ff02::2 alle Router · ff02::1:ff…/104 Solicited-Node"),
            ("::1/128", "Loopback", "der eigene Rechner (wie 127.0.0.1)"),
            ("::/128", "Unspezifiziert", "„noch keine Adresse“, z. B. beim Start"),
            ("2001:db8::/32", "Dokumentation", "nur für Beispiele und Übungen"),
            ("::ffff:0:0/96", "IPv4-mapped", "IPv4-Adressen in IPv6-Schreibweise, z. B. ::ffff:192.0.2.1"),
        ]
        self.types_table = _styled_table(len(rows), ["Präfix", "Typ", "Bedeutung"], row_height=36)
        header = self.types_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.types_table.setColumnWidth(0, 150)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.types_table.setColumnWidth(1, 180)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for r, (pre, name, desc) in enumerate(rows):
            self.types_table.setItem(r, 0, _mono_item(pre))
            for col, text in ((1, name), (2, desc)):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                self.types_table.setItem(r, col, item)
        card.body.addWidget(self.types_table)
        return card

    def _multicast_card(self) -> Card:
        card = Card()
        _card_head(card, "target", "Multicast: Scope und Solicited-Node")
        card.body.addWidget(label("Aufbau: ff + Flags (3. Hex-Ziffer) + Scope (4. Hex-Ziffer) + Gruppen-ID, z. B. "
                                  "ff<b>0</b><b>2</b>::1 – Flags 0 (fest vergeben), Scope 2.", "Muted", wrap=True))
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        for r, (code, name, desc) in enumerate([('1', 'Interface-Local', 'nur die eigene Schnittstelle'), ('2', 'Link-Local', 'eigenes Segment: ff02::1 alle Knoten, ff02::2 alle Router'), ('5', 'Site-Local', 'ganzer Standort: ff05::1:3 alle DHCPv6-Server'), ('8', 'Organization-Local', 'ganze Organisation, mehrere Standorte'), ('e', 'Global', 'weltweit: ff0e::101 NTP')]):
            grid.addWidget(label(code, "Mono"), r, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(label(f"<b>{name}</b>", "Muted", wrap=True), r, 1, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(label(desc, "Faint", wrap=True), r, 2)
        grid.setColumnStretch(2, 1)
        card.body.addLayout(grid)
        card.body.addWidget(label("Solicited-Node-Gruppe jeder Unicast-Adresse: ff02::1:ff + die letzten 24 Bit – "
                                  "…:fe3c:4d5e → ff02::1:ff3c:4d5e. Neighbor Discovery fragt dort statt per Broadcast.",
                                  "Faint", wrap=True))
        return card

    def _prefix_card(self) -> Card:
        card = Card()
        _card_head(card, "target", "Typische Präfixlängen")
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        rows = [("/32", "Provider-Zuteilung", "65.536 × /48"), ("/48", "Standort / Firma", "65.536 × /64"),
                ("/56", "Privatkunde (typisch)", "256 × /64"), ("/60", "kleiner Anschluss", "16 × /64"),
                ("/64", "ein Subnetz (LAN/VLAN)", "2<sup>64</sup> Interface-IDs"), ("/128", "einzelner Host", "z. B. ::1")]
        for r, (pre, who, sub) in enumerate(rows):
            grid.addWidget(label(pre, "Mono"), r, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(label(who, "Muted", wrap=True), r, 1)
            grid.addWidget(label(sub, "Faint", wrap=True), r, 2)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        card.body.addLayout(grid)
        card.body.addWidget(label("Anzahl Subnetze = 2^(neue Länge − alte Länge). In IPv6 wird nichts abgezogen.", "Faint", wrap=True))
        return card

    def _compare_card(self) -> Card:
        card = Card()
        _card_head(card, "statistik", "IPv4 ↔ IPv6")
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        rows = [("Länge", "32 Bit", "128 Bit"), ("Schreibweise", "dezimal, 4 Oktette", "hex, 8 Gruppen"),
                ("Netzgröße", "Subnetzmaske", "nur Präfixlänge /n"), ("Broadcast", "ja", "nein – Multicast ff02::1"),
                ("Adressauflösung", "ARP", "NDP (Neighbor Discovery)"), ("Konfiguration", "DHCP / manuell", "SLAAC, DHCPv6, manuell"),
                ("privat", "10/8, 172.16/12, 192.168/16", "fd00::/8 (ULA)"), ("Loopback", "127.0.0.1", "::1")]
        grid.addWidget(label("", "Faint"), 0, 0)
        grid.addWidget(label("IPv4", "SectionLabel"), 0, 1)
        grid.addWidget(label("IPv6", "SectionLabel"), 0, 2)
        for r, (what, v4, v6) in enumerate(rows, start=1):
            grid.addWidget(label(what, "Faint"), r, 0)
            for col, text in ((1, v4), (2, v6)):
                cell = label(text, "Mono", wrap=True)  # darf bei schmalem Fenster umbrechen
                cell.setTextFormat(Qt.TextFormat.PlainText)
                grid.addWidget(cell, r, col)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        card.body.addLayout(grid)
        return card

    def _recolor(self, palette: Palette) -> None:
        base_text = qcolor(palette.text)
        muted = qcolor(palette.text_muted)
        for row in range(self.types_table.rowCount()):
            for col in range(3):
                item = self.types_table.item(row, col)
                if item is not None:
                    item.setForeground(QBrush(base_text if col < 2 else muted))
        _recolor_steps(self._method_labels, palette)


# ----------------------------------------------------------------------------
# Blatt 4: Ports & Dienste (Daten aus topics/ports.py – dieselbe Tabelle wie die Aufgaben)
# ----------------------------------------------------------------------------

PORT_COLUMNS = ["#", "Port", "Protokoll", "Dienst", "Wofür", "verschlüsselt"]


class PortsSheet(QWidget):
    def __init__(self, page: "CheatSheetPage") -> None:
        super().__init__()
        self.page = page
        data = ports_cheatsheet()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(20)

        self.progress_badges: dict[str, Badge] = {}
        self.tables: list[QTableWidget] = []
        for stufe in data["stufen"]:
            card = Card(padding=8)
            head = QHBoxLayout()
            head.setContentsMargins(12, 8, 12, 0)
            head.setSpacing(10)
            head.addWidget(IconLabel("plug", 20, "accent"))
            head.addWidget(label(stufe["title"], "CardTitle"))
            head.addStretch()
            badge = Badge("", "neutral")
            badge.setToolTip("Sicher = die letzten drei Antworten zu diesem Eintrag waren richtig")
            self.progress_badges[stufe["key"]] = badge
            head.addWidget(badge)
            card.body.addLayout(head)
            rows = stufe["rows"]
            table = _styled_table(len(rows), PORT_COLUMNS, row_height=34)
            header = table.horizontalHeader()
            for col, width in ((0, 44), (1, 132), (2, 190), (3, 170), (5, 130)):
                header.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
                table.setColumnWidth(col, width)
            header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
            for r, row in enumerate(rows):
                purpose = row["purpose"] + (f" ({row['note']})" if row["note"] else "")
                values = [str(row["rank"]), row["ports"], row["proto"], row["service"], purpose, row["encrypted"]]
                for col, text in enumerate(values):
                    item = _mono_item(text) if col in (1, 2) else QTableWidgetItem(text)
                    if col not in (1, 2):
                        item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                    if col == 4:
                        item.setToolTip(purpose)
                    table.setItem(r, col, item)
            card.body.addWidget(table)
            self.tables.append(table)
            lay.addWidget(card)
        lay.addWidget(label(data["special_note"], "Faint", wrap=True))

        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(20)
        ranges = Card()
        _card_head(ranges, "target", "Portbereiche (IANA, RFC 6335)")
        rgrid = QGridLayout()
        rgrid.setHorizontalSpacing(14)
        rgrid.setVerticalSpacing(6)
        for r, rng in enumerate(data["ranges"]):
            rgrid.addWidget(label(f"{rng['from']}–{rng['to']}", "Mono"), r, 0)
            rgrid.addWidget(label(rng["name"].split(" (")[0], "Muted", wrap=True), r, 1)
        rgrid.setColumnStretch(1, 1)
        ranges.body.addLayout(rgrid)
        ranges.body.addWidget(label("System Ports brauchen unter Unix besondere Rechte; Dynamic/Private Ports "
                                    "vergibt das Betriebssystem für ausgehende Verbindungen.", "Faint", wrap=True))
        grid.addWidget(ranges, 0, 0)
        tls = Card()
        _card_head(tls, "lightbulb", "Merkhilfe")
        tls.body.addWidget(label(f"<b>{data['tls_hint']}</b>", "Muted", wrap=True))
        tls.body.addWidget(label("STARTTLS (bei FTP: AUTH TLS) verschlüsselt eine Klartext-Verbindung "
                                 "nachträglich – SMTP 25, IMAP 143, POP3 110, FTP 21, LDAP 389.", "Faint", wrap=True))
        grid.addWidget(tls, 0, 1)
        conf = Card()
        _card_head(conf, "x", "Verwechslungsgefahren")
        cgrid = QGridLayout()
        cgrid.setHorizontalSpacing(14)
        cgrid.setVerticalSpacing(6)
        for r, (a, b) in enumerate(data["confusions"]):
            cgrid.addWidget(label(f"<b>{a}</b> &nbsp;↔&nbsp; <b>{b}</b>", "Muted", wrap=True), r // 2, r % 2)
        cgrid.setColumnStretch(0, 1)
        cgrid.setColumnStretch(1, 1)
        conf.body.addLayout(cgrid)
        grid.addWidget(conf, 1, 0, 1, 2)
        lay.addLayout(grid)
        lay.addStretch()

        theme.changed.connect(self._recolor)
        self._recolor(theme.palette)

    def refresh_progress(self, stats: Stats | None) -> None:
        progress = {g["group"]: g for g in stats.item_progress("ports")} if stats else {}
        for key, badge in self.progress_badges.items():
            g = progress.get(key)
            badge.setVisible(g is not None)
            if g:
                badge.setText(f"{group_short(g['title'])}: {g['sure']} von {g['total']} sicher")
                badge.set_state("ok" if g["sure"] == g["total"] else "neutral")

    def _recolor(self, palette: Palette) -> None:
        base_text = qcolor(palette.text)
        muted = qcolor(palette.text_muted)
        for table in self.tables:
            for row in range(table.rowCount()):
                for col in range(len(PORT_COLUMNS)):
                    item = table.item(row, col)
                    if item is not None:
                        item.setForeground(QBrush(base_text if col in (1, 3) else muted))


# ----------------------------------------------------------------------------
# Seite
# ----------------------------------------------------------------------------

class CheatSheetPage(BasePage):
    def __init__(self, stats: Stats | None = None) -> None:
        super().__init__("Spickzettel", "Alles Wichtige auf einen Blick – pro Thema ein Blatt.")
        self.stats = stats  # für den Lernstand (Blatt „Ports“)

        self.topic_switch = Segmented([(t.key, t.short, t.icon) for t in registry.all()])
        self.topic_switch.changed.connect(self.set_topic)
        self.header_row.addWidget(self.topic_switch, 0, Qt.AlignmentFlag.AlignVCenter)
        self.header_row.addSpacing(8)
        self.current_badge = Badge("Aktuell: /24")
        self.header_row.addWidget(self.current_badge, 0, Qt.AlignmentFlag.AlignVCenter)

        self.stack = QStackedWidget()
        self.sheets: dict[str, QWidget] = {}
        self.subnetting = SubnettingSheet(self)
        self.numbers = NumberSystemsSheet(self)
        self.ipv6 = IPv6Sheet(self)
        self.ports = PortsSheet(self)
        for key, sheet in (("subnetting", self.subnetting), ("zahlensysteme", self.numbers), ("ipv6", self.ipv6),
                           ("ports", self.ports)):
            self.sheets[key] = sheet
            self.stack.addWidget(sheet)
        self.add(self.stack)
        self.add_stretch()
        self.set_topic(config.topic, remember=False)

    def set_topic(self, key: str, remember: bool = True) -> None:
        sheet = self.sheets.get(key) or self.subnetting
        self.stack.setCurrentWidget(sheet)
        self.topic_switch.set_current(key if key in self.sheets else "subnetting")
        self.current_badge.setVisible(sheet is self.subnetting)
        if remember and key != config.topic and key in self.sheets:
            config.topic = key
        if sheet is self.ports:
            self.ports.refresh_progress(self.stats)
        self.scroll.verticalScrollBar().setValue(0)

    def set_current_prefix(self, prefix: int) -> None:
        self.subnetting.set_current_prefix(prefix)
        p = self.subnetting.current_prefix
        self.current_badge.setText(f"Aktuell: /{p}" if p >= 0 else "Aktuell: –")

    def on_show(self) -> None:
        self.set_topic(config.topic, remember=False)
        if self.stack.currentWidget() is self.subnetting:
            QTimer.singleShot(0, self.subnetting.scroll_to_current)
