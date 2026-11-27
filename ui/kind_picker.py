"""Aufgabenauswahl: Typen eines Themas mit aufklappbaren Unterkategorien zum Abhaken.

Wird zweimal benutzt: eingebettet in den Einstellungen und als Popup „Aufgaben wählen“ auf der
Übungsseite. Beide lesen und schreiben direkt die Konfiguration und bleiben dadurch synchron.
Regeln (wie web/js/kindpicker.js):
- Ein Typ-Häkchen hat drei Zustände: alle Unterkategorien, ein Teil davon, gar nicht.
  Ein Klick darauf wählt alles bzw. nichts.
- Keine Unterkategorie mehr abgehakt: der Typ ist aus. Mindestens ein Typ bleibt aktiv.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from config import config
from stats import WEAK_MIN_ATTEMPTS, WEAK_PRACTICE, WEAK_WINDOW
from topics import Topic, registry
from ui.widgets import Card, label, make_button, set_state

WEAK_HINT = (f"Noch zu wenig Daten für „Schwächen üben“: Ein Typ bzw. eine Unterkategorie zählt erst ab "
             f"{WEAK_MIN_ATTEMPTS} Versuchen (gewertet werden die letzten {WEAK_WINDOW}) – und nur, wenn darunter Fehler waren.")


def apply_weaknesses(stats, topic_key: str) -> bool:
    """„Schwächen üben“: die drei schwächsten Einträge des Themas als Auswahl (mit ✕ wiederherstellbar)."""
    weak = stats.weaknesses(topic_key)[:WEAK_PRACTICE]
    if not weak:
        return False
    config.set_focus_entries(topic_key, [[w["kind"], w["variant"]] for w in weak], label="Schwächen")
    return True


def selection_summary(topic: Topic, kinds: list[str], variants: dict[str, list[str]]) -> str:
    """Kurzer Text zur Auswahl, z. B. „3 von 8 Typen“ (gleicher Text wie in der Web-App)."""
    total = len(topic.kinds)
    if len(kinds) == 1:
        kind = kinds[0]
        text = topic.kinds[kind][0]
        chosen = variants.get(kind)
        if chosen:
            text += " · " + (topic.variant_title(kind, chosen[0]) if len(chosen) == 1 else f"{len(chosen)} Unterkategorien")
        return text
    text = f"Alle {total} Typen" if len(kinds) == total else f"{len(kinds)} von {total} Typen"
    return text + (" · eingeschränkt" if variants else "")


def focus_text(topic: Topic, focus: dict) -> str:
    """Text des Fokus-Chips, z. B. „Fokus: EUI-64 · Link-Local-Adresse“ oder „Fokus: Schwächen (3)“."""
    entries = focus["entries"]
    if len(entries) == 1:
        kind, variant = entries[0]
        title = topic.variant_title(kind, variant)
        return f"Fokus: {topic.kind_short(kind)}" + (f" · {title}" if title else "")
    return f"Fokus: {focus.get('label') or 'Auswahl'} ({len(entries)})"


def focus_details(focus: dict) -> str:
    """Alle Einträge des Fokus, eine Zeile je Eintrag (Tooltip des Chips)."""
    return "\n".join(registry.entry_title(kind, variant) for kind, variant in focus["entries"])


class TriCheckBox(QCheckBox):
    """Häkchen mit drittem Zustand „teilweise“ (nur per Programm). Ein Klick wählt alles bzw. nichts."""

    def nextCheckState(self) -> None:  # noqa: N802
        checked = self.checkState() == Qt.CheckState.Checked
        self.setCheckState(Qt.CheckState.Unchecked if checked else Qt.CheckState.Checked)


class KindPicker(QWidget):
    """Typen und Unterkategorien eines Themas zum Abhaken (schreibt sofort in die Konfiguration)."""

    changed = Signal()

    def __init__(self, topic_key: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.topic = registry.get(topic_key)
        self.boxes: dict[str, TriCheckBox] = {}
        self.sub_boxes: dict[str, dict[str, QCheckBox]] = {}
        self.sub_panels: dict[str, QWidget] = {}
        self.expand_buttons: dict[str, QPushButton] = {}
        self._syncing = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        for key, (title, desc) in self.topic.kinds.items():
            row = QHBoxLayout()
            row.setSpacing(6)
            box = TriCheckBox(f"{title}  –  {desc}")
            box.checkStateChanged.connect(lambda _state, k=key: self._kind_changed(k))
            self.boxes[key] = box
            row.addWidget(box, 1)
            variants = self.topic.kind_variants(key)
            if variants:
                btn = make_button("", "icon", "chevron_down")
                btn.setCheckable(True)
                btn.setToolTip("Unterkategorien zeigen")
                btn.toggled.connect(lambda on, k=key: self._set_expanded(k, on))
                self.expand_buttons[key] = btn
                row.addWidget(btn, 0, Qt.AlignmentFlag.AlignVCenter)
            lay.addLayout(row)
            if variants:
                panel = QWidget()
                panel_lay = QVBoxLayout(panel)
                panel_lay.setContentsMargins(30, 0, 0, 6)  # eingerückt unter dem Typ
                panel_lay.setSpacing(2)
                subs: dict[str, QCheckBox] = {}
                for vkey, (vtitle, vdesc) in variants.items():
                    sub = QCheckBox(f"{vtitle}  –  {vdesc}" if vdesc else vtitle)
                    sub.toggled.connect(lambda _on, k=key: self._sub_changed(k))
                    subs[vkey] = sub
                    panel_lay.addWidget(sub)
                panel.setVisible(False)
                self.sub_boxes[key] = subs
                self.sub_panels[key] = panel
                lay.addWidget(panel)
        self.sync()

    # ------------------------------------------------------------------
    def sync(self) -> None:
        """Häkchen aus der Konfiguration übernehmen; Typen mit Teilauswahl werden aufgeklappt."""
        self._syncing = True
        kinds = set(config.kinds_for(self.topic.key))
        variants = config.variants_for(self.topic.key)
        for key, box in self.boxes.items():
            chosen = variants.get(key)
            if key not in kinds:
                box.setCheckState(Qt.CheckState.Unchecked)
            else:
                box.setCheckState(Qt.CheckState.PartiallyChecked if chosen else Qt.CheckState.Checked)
            for vkey, sub in self.sub_boxes.get(key, {}).items():
                sub.setChecked(key in kinds and (not chosen or vkey in chosen))
            if chosen and key in kinds and key in self.expand_buttons:
                self.expand_buttons[key].setChecked(True)
        self._syncing = False

    def summary(self) -> str:
        return selection_summary(self.topic, config.kinds_for(self.topic.key), config.variants_for(self.topic.key))

    def _set_expanded(self, key: str, on: bool) -> None:
        self.sub_panels[key].setVisible(on)
        self.expand_buttons[key].setToolTip("Unterkategorien ausblenden" if on else "Unterkategorien zeigen")

    def _selected_kinds(self) -> list[str]:
        return [k for k, b in self.boxes.items() if b.checkState() != Qt.CheckState.Unchecked]

    def _kind_changed(self, key: str) -> None:
        if self._syncing:
            return
        variants = config.variants_for(self.topic.key)
        variants.pop(key, None)  # Klick auf den Typ: alle bzw. keine Unterkategorie
        self._write(self._selected_kinds(), variants, keep=key)

    def _sub_changed(self, key: str) -> None:
        if self._syncing:
            return
        subs = self.sub_boxes[key]
        chosen = [v for v, sub in subs.items() if sub.isChecked()]
        kinds = [k for k in config.kinds_for(self.topic.key) if k != key]
        variants = config.variants_for(self.topic.key)
        variants.pop(key, None)
        if chosen:
            kinds.append(key)
            if len(chosen) < len(subs):
                variants[key] = chosen
        self._write(kinds, variants, keep=key)

    def _write(self, kinds: list[str], variants: dict[str, list[str]], keep: str) -> None:
        if not kinds:
            # mindestens ein Typ bleibt aktiv: die letzte Änderung wird zurückgenommen
            kinds = [keep]
            variants = {k: v for k, v in config.variants_for(self.topic.key).items() if k == keep}
        kinds = [k for k in self.topic.kinds if k in kinds]
        config.set_kinds(self.topic.key, kinds)
        config.set_variants(self.topic.key, {k: v for k, v in variants.items() if k in kinds})
        self.sync()
        self.changed.emit()


class FocusChip(QWidget):
    """Chip „Fokus: Typ · Unterkategorie ✕“ – ✕ stellt die Auswahl von davor wieder her."""

    closed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Chip")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 4, 0)
        lay.setSpacing(4)
        self.text_lbl = label("", "ChipText")
        lay.addWidget(self.text_lbl)
        self.btn_close = make_button("", "chip", "x")
        self.btn_close.setToolTip("Fokus beenden – vorige Auswahl wiederherstellen")
        self.btn_close.clicked.connect(self.closed.emit)
        lay.addWidget(self.btn_close)
        self.setFixedHeight(32)

    def set_text(self, text: str) -> None:
        self.text_lbl.setText(text)


class KindPickerPopup(QWidget):
    """Schwebendes Fenster „Aufgaben wählen“ unter dem Button auf der Übungsseite."""

    closed = Signal()

    def __init__(self, topic_key: str, parent: QWidget, on_weaknesses=None) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self._on_weaknesses = on_weaknesses  # liefert False, wenn es zu wenig Daten gibt
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        topic = registry.get(topic_key)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 14)  # Platz für den Schatten der Karte
        card = Card(padding=20)
        card.body.setSpacing(12)
        outer.addWidget(card)

        head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label("Aufgaben wählen", "CardTitle"))
        col.addWidget(label(f"{topic.title} – gilt für Üben und Prüfung, wie unter Einstellungen.", "Faint", wrap=True))
        head.addLayout(col, 1)
        btn_x = make_button("", "icon", "x")
        btn_x.setToolTip("Schließen (Esc)")
        btn_x.clicked.connect(self.close)
        head.addWidget(btn_x, 0, Qt.AlignmentFlag.AlignTop)
        card.body.addLayout(head)

        self.picker = KindPicker(topic.key)
        self.picker.changed.connect(self._update_summary)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setObjectName("PopupBody")
        holder_lay = QVBoxLayout(holder)
        holder_lay.setContentsMargins(0, 0, 6, 0)
        holder_lay.addWidget(self.picker)
        holder_lay.addStretch()
        scroll.setWidget(holder)
        scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.scroll = scroll
        card.body.addWidget(scroll, 1)

        self.summary_lbl = label("", "Faint", wrap=True)
        card.body.addWidget(self.summary_lbl)
        foot = QHBoxLayout()
        if on_weaknesses is not None:
            self.btn_weak = make_button("Schwächen üben", "ghost", "flame")
            self.btn_weak.setToolTip("Die drei schwächsten Typen/Unterkategorien dieses Themas laut Statistik üben")
            self.btn_weak.clicked.connect(self._weaknesses)
            foot.addWidget(self.btn_weak)
        foot.addStretch()
        self.btn_default = make_button("Standard", "ghost", "refresh")
        self.btn_default.setToolTip("Standardauswahl der Schwierigkeit")
        self.btn_default.clicked.connect(self._reset)
        foot.addWidget(self.btn_default)
        self.footer = foot
        btn_done = make_button("Fertig", "primary", "check")
        btn_done.clicked.connect(self.close)
        foot.addWidget(btn_done)
        card.body.addLayout(foot)
        self._update_summary()

    def _reset(self) -> None:
        config.reset_selection(self.picker.topic.key)
        self.picker.sync()
        self._update_summary()

    def _update_summary(self) -> None:
        self.summary_lbl.setText(self.picker.summary())
        set_state(self.summary_lbl, "")

    def _weaknesses(self) -> None:
        if self._on_weaknesses():
            self.close()
            return
        self.summary_lbl.setText(WEAK_HINT)
        set_state(self.summary_lbl, "warn")

    def show_below(self, anchor: QWidget) -> None:
        """Unter dem Button öffnen, aber immer ganz im Fenster bzw. auf dem Bildschirm."""
        window = anchor.window()
        width = min(560, max(360, window.width() - 80))
        height = min(int(window.height() * 0.78), self.picker.sizeHint().height() + 190)
        self.resize(width, max(300, height))
        pos = anchor.mapToGlobal(QPoint(-10, anchor.height() - 4))
        screen = (anchor.screen() or QApplication.primaryScreen()).availableGeometry()
        area = window.geometry() if window.isVisible() else screen
        x = max(area.left(), min(pos.x(), area.right() - self.width()))
        y = max(area.top(), min(pos.y(), area.bottom() - self.height()))
        self.move(x, y)
        self.show()
        self.picker.setFocus()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:  # noqa: N802
        self.closed.emit()
        super().closeEvent(event)
