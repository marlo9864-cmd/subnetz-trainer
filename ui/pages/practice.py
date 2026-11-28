"""Seite „Üben“: Thema wählen, Aufgabe lösen, Hinweis, Lösungsweg in Schritt-Karten, Verlauf vor/zurück."""
from __future__ import annotations

import random
import time
from dataclasses import dataclass, field

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from config import config
from stats import Stats, progress_text, stage_advice
from topics import Task, registry
from ui.kind_picker import FocusChip, KindPickerPopup, apply_weaknesses, focus_details, focus_text, selection_summary
from ui.pages.base import BasePage
from ui.task_view import TaskView
from ui.widgets import Badge, Card, Segmented, StepCard, fade_in, label, make_button

HISTORY_LIMIT = 50  # so viele Aufgaben lassen sich zurückblättern
RETRY_AFTER = (3, 5)  # falsch beantwortete Einträge kommen als 3. bis 5. neue Aufgabe danach noch einmal
RETRY_GIVEN = ("Noch einmal", "vorhin falsch beantwortet")


class RetryQueue:
    """Merkt sich Einträge (Task.data["item"]), deren erster Prüfversuch falsch war, und meldet sie
    nach 3–5 neuen Aufgaben wieder fällig (gleicher Typ, gleicher Eintrag). Gleiche Logik wie in
    web/js/pages/practice.js."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.pending: list[dict] = []
        self.count = 0  # neu erzeugte Aufgaben dieser Sitzung

    def note_wrong(self, task: Task) -> None:
        item = (task.data or {}).get("item")
        if not item or any(p["kind"] == task.kind and p["item"] == item for p in self.pending):
            return
        self.pending.append({"topic": task.topic, "kind": task.kind, "item": item, "difficulty": task.difficulty,
                             "due": self.count + self.rng.randint(*RETRY_AFTER)})

    def next_due(self, topic: str, kinds: list[str]) -> dict | None:
        """Zählt eine neue Aufgabe und gibt den fälligen Eintrag zurück (oder None). Einträge, die
        nicht mehr zur Auswahl passen, fallen weg."""
        self.count += 1
        self.pending = [p for p in self.pending if p["topic"] == topic and p["kind"] in kinds]
        for p in self.pending:
            if p["due"] <= self.count:
                self.pending.remove(p)
                return p
        return None


def wrong_feedback(tries: int, is_choice: bool) -> str:
    """Rückmeldung nach einer falschen Antwort (gleicher Text wie in der Web-App)."""
    head = "Leider nicht richtig." if tries <= 1 else f"Leider nicht richtig ({tries}. Versuch)."
    todo = "Wähle eine andere Antwort" if is_choice else "Korrigiere die rot markierten Felder"
    return f"{head} {todo} und prüfe erneut – oder lass dir die Lösung zeigen."


@dataclass
class HistoryEntry:
    """Eine Aufgabe im Verlauf samt Bearbeitungsstand, damit „Zurück“ alles wiederherstellen kann."""

    task: Task
    answers: dict[str, str] = field(default_factory=dict)
    phase: str = "answering"          # answering | wrong | done
    locked: bool = False
    feedback: tuple[str, bool | None] | None = None
    recorded: bool = False
    solution_shown: bool = False
    started: float = 0.0
    marks: dict[str, str] = field(default_factory=dict)  # Grün/Rot je Feld, wie zuletzt angezeigt
    tries: int = 0                                        # Prüfversuche mit geänderter Antwort
    checked: dict[str, str] | None = None                 # Antworten der letzten Prüfung


class PracticePage(BasePage):
    prefix_changed = Signal(int)   # Präfix für den Subnetting-Spickzettel (−1 = keiner)
    topic_changed = Signal(str)    # Thema wurde hier umgeschaltet

    def __init__(self, stats: Stats) -> None:
        super().__init__("Üben", " ")
        self.stats = stats
        self.task: Task | None = None
        self._recorded = False
        self._started = time.monotonic()
        self._phase = "answering"
        self._tries = 0
        self._checked: dict[str, str] | None = None
        self._session_total = 0
        self._session_ok = 0
        self.history: list[HistoryEntry] = []
        self.hist_index = -1
        # abbrechbarer Timer für „automatisch weiter“
        self._auto_timer = QTimer(self)
        self._auto_timer.setSingleShot(True)
        self._auto_timer.timeout.connect(self.new_task)

        # Kopfzeile rechts: Themen-Umschalter und daneben „Aufgaben wählen“
        self.topic_switch = Segmented([(t.key, t.short, t.icon) for t in registry.all()])
        self.topic_switch.changed.connect(self._topic_selected)
        self.header_row.addWidget(self.topic_switch, 0, Qt.AlignmentFlag.AlignVCenter)
        self.btn_pick = make_button("Aufgaben wählen", "default", "sliders")
        self.btn_pick.setToolTip("Aufgabentypen und Unterkategorien des Themas wählen (gilt auch für die Prüfung)")
        self.btn_pick.clicked.connect(self.open_picker)
        self.header_row.addWidget(self.btn_pick, 0, Qt.AlignmentFlag.AlignVCenter)

        # Zeile darunter: aktuelle Auswahl bzw. Fokus-Chip, rechts Sitzung und Serie
        pick_row = QHBoxLayout()
        pick_row.setSpacing(10)
        self.selection_lbl = label("", "Muted")
        pick_row.addWidget(self.selection_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        self.focus_chip = FocusChip()
        self.focus_chip.closed.connect(self.end_focus)
        pick_row.addWidget(self.focus_chip, 0, Qt.AlignmentFlag.AlignVCenter)
        pick_row.addStretch()
        self.session_badge = Badge("Sitzung 0 / 0", "neutral")
        self.streak_badge = Badge("Serie 0")
        pick_row.addWidget(self.session_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        pick_row.addWidget(self.streak_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        self.add_layout(pick_row)
        self._picker: KindPickerPopup | None = None

        # Lernstand je Gruppe (nur bei Themen mit Topic.item_groups), daneben „… sitzt – weiter mit …“
        self.progress_row = QWidget()
        progress_lay = QHBoxLayout(self.progress_row)
        progress_lay.setContentsMargins(0, 0, 0, 0)
        progress_lay.setSpacing(10)
        self.progress_lbl = label("", "Muted", wrap=True)
        self.progress_lbl.setToolTip("Ein Eintrag gilt als sicher, wenn die letzten drei Antworten dazu richtig waren")
        progress_lay.addWidget(self.progress_lbl, 1)
        self.btn_advance = make_button("", "chip", "arrow_right")
        self.btn_advance.setProperty("compact", True)
        self.btn_advance.clicked.connect(self.advance_stage)
        progress_lay.addWidget(self.btn_advance, 0, Qt.AlignmentFlag.AlignVCenter)
        self.add(self.progress_row)
        self._advice: dict | None = None
        self.retry = RetryQueue()

        # Aufgabenkarte
        self.view = TaskView()
        self.view.submitted.connect(self.on_submit)
        self.view.hint_requested.connect(self.view.show_hint)
        self.btn_focus = make_button("Nur diesen Typ üben", "ghost", "target")
        self.btn_focus.setProperty("compact", True)
        self.btn_focus.setToolTip("Auswahl auf Typ und Unterkategorie dieser Aufgabe setzen – ✕ am Fokus-Chip stellt sie wieder her")
        self.btn_focus.clicked.connect(self.focus_current)
        self.view.top_right.addWidget(self.btn_focus)
        self.position_badge = Badge("", "neutral")
        self.position_badge.setToolTip("Position im Verlauf – mit „Zurück“ (Alt + ←) blätterst du zu früheren Aufgaben")
        self.view.top_right.addWidget(self.position_badge)
        self.add(self.view)

        self.btn_back = make_button("Zurück", "ghost", "arrow_left")
        self.btn_back.setToolTip("Vorige Aufgabe (Alt + ←)")
        self.btn_back.clicked.connect(self.go_back)
        self.btn_hint = make_button("Hinweis", "ghost", "lightbulb")
        self.btn_hint.setToolTip("Taste H")
        self.btn_hint.clicked.connect(self.view.show_hint)
        self.btn_skip = make_button("Überspringen")
        self.btn_skip.clicked.connect(self.new_task)
        self.btn_solution = make_button("Lösung zeigen", "default", "eye")
        self.btn_solution.clicked.connect(lambda: self.show_solution(reveal=True))
        self.btn_check = make_button("Prüfen", "primary", "check")
        self.btn_check.clicked.connect(self.on_submit)
        self.btn_next = make_button("Nächste Aufgabe", "primary", "arrow_right")
        self.btn_next.setToolTip("Alt + →")
        self.btn_next.clicked.connect(self.new_task)
        self.view.actions.addWidget(self.btn_back)
        self.view.actions.addWidget(self.btn_hint)
        self.view.actions.addStretch()
        for b in (self.btn_solution, self.btn_skip, self.btn_check, self.btn_next):
            self.view.actions.addWidget(b)

        QShortcut(QKeySequence("Alt+Left"), self, activated=self.go_back,
                  context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence("Alt+Right"), self, activated=self.new_task,
                  context=Qt.ShortcutContext.WidgetWithChildrenShortcut)

        # Lösungsweg
        self.solution_card = Card()
        self.solution_card.body.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(label("Lösungsweg", "CardTitle"))
        head.addStretch()
        self.summary_lbl = label("", "Mono")
        self.summary_lbl.setProperty("state", "accent")
        head.addWidget(self.summary_lbl)
        self.solution_card.body.addLayout(head)
        self.steps_box = QWidget()
        self.steps_lay = QVBoxLayout(self.steps_box)
        self.steps_lay.setContentsMargins(0, 0, 0, 0)
        self.steps_lay.setSpacing(8)
        self.solution_card.body.addWidget(self.steps_box)
        row = QHBoxLayout()
        row.addStretch()
        self.btn_expand = make_button("Alle Schritte aufklappen", "ghost")
        self.btn_expand.clicked.connect(lambda: self._expand_all(True))
        row.addWidget(self.btn_expand)
        self.solution_card.body.addLayout(row)
        self.solution_card.setVisible(False)
        self.add(self.solution_card)
        self.add_stretch()

        self._apply_topic()
        self.refresh_badges()
        self.new_task(animate=False)

    # ------------------------------------------------------------------ Thema, Auswahl
    def _apply_topic(self) -> None:
        topic = registry.get(config.topic)
        self.topic_switch.set_current(topic.key)
        self.subtitle_lbl.setText(f"{topic.title}: {topic.subtitle}")
        self.refresh_selection()

    def _topic_selected(self, key: str) -> None:
        if key == config.topic:
            return
        config.topic = key
        self._apply_topic()
        self.topic_changed.emit(key)
        self.new_task()

    def refresh_selection(self) -> None:
        """Kurztext bzw. Fokus-Chip und „Nur diesen Typ üben“ an die aktuelle Auswahl anpassen."""
        topic = registry.get(config.topic)
        focus = config.focus_active(topic.key)
        self.focus_chip.setVisible(focus is not None)
        self.selection_lbl.setVisible(focus is None)
        if focus is not None:
            self.focus_chip.set_text(focus_text(topic, focus))
            self.focus_chip.setToolTip(focus_details(focus) + "\n\n✕ stellt die vorige Auswahl wieder her")
        self.selection_lbl.setText(selection_summary(topic, config.kinds, config.variants))
        self._update_focus_button()
        self.refresh_progress()

    def refresh_progress(self) -> None:
        """Lernstand-Zeile und Knopf „… sitzt – weiter mit …“ (nur für Themen mit Lernstand-Gruppen)."""
        topic = registry.get(config.topic)
        progress = self.stats.item_progress(topic.key)
        self.progress_row.setVisible(bool(progress))
        if not progress:
            self._advice = None
            return
        self.progress_lbl.setText("Lernstand: " + progress_text(progress))
        self._advice = stage_advice(topic, progress, config.kinds, config.variants, config.difficulty)
        self.btn_advance.setVisible(self._advice is not None)
        if self._advice:
            self.btn_advance.setText(self._advice["text"])

    def advance_stage(self) -> None:
        """Nächste Gruppe wählen: Unterkategorien aller Stufen-Typen bzw. Schwierigkeit eine Stufe höher."""
        advice = self._advice
        if not advice:
            return
        topic = registry.get(config.topic)
        if config.focus_active(topic.key):
            config.clear_focus(topic.key, restore=False)
        if "variants" in advice:
            config.set_variants(topic.key, advice["variants"])
        elif advice.get("difficulty"):
            config.difficulty = advice["difficulty"]
        self.refresh_selection()
        self.new_task()

    def _update_focus_button(self) -> None:
        task = self.task
        if task is None:
            self.btn_focus.setVisible(False)
            return
        wanted = registry.clean_variants(registry.get(task.topic), {task.kind: [task.variant]} if task.variant else {})
        same = config.kinds_for(task.topic) == [task.kind] and config.variants_for(task.topic) == wanted
        self.btn_focus.setVisible(not same)

    def _matches_selection(self, task: Task) -> bool:
        return registry.selection_contains(config.kinds, config.variants, task.kind, task.variant)

    def open_picker(self) -> None:
        if self._picker is not None:
            return
        self._picker = KindPickerPopup(config.topic, self, on_weaknesses=lambda: apply_weaknesses(self.stats, config.topic))
        self._picker.closed.connect(self._picker_closed)
        self._picker.show_below(self.btn_pick)

    def _picker_closed(self) -> None:
        self._picker = None
        self.refresh_selection()
        if self.task is not None and (self.task.topic != config.topic or not self._matches_selection(self.task)):
            self.new_task()

    def focus_current(self) -> None:
        """„Nur diesen Typ üben“: Auswahl auf Typ + Unterkategorie der angezeigten Aufgabe."""
        if self.task is None:
            return
        config.set_focus(self.task.topic, self.task.kind, self.task.variant)
        self.refresh_selection()

    def end_focus(self) -> None:
        """✕ am Fokus-Chip: vorige Auswahl wiederherstellen."""
        config.clear_focus(config.topic)
        self.refresh_selection()
        if self.task is not None and not self._matches_selection(self.task):
            self.new_task()

    # ------------------------------------------------------------------ Verlauf
    def _save_current(self) -> None:
        """Bearbeitungsstand der angezeigten Aufgabe im Verlauf sichern."""
        if self.task is None or not 0 <= self.hist_index < len(self.history):
            return
        entry = self.history[self.hist_index]
        entry.answers = self.view.answers()
        entry.phase = self._phase
        entry.locked = self.view.locked
        entry.recorded = self._recorded
        entry.solution_shown = self.solution_card.isVisible()
        entry.started = self._started
        entry.marks = self.view.marks()
        entry.tries = self._tries
        entry.checked = self._checked
        if self.view.feedback_lbl.isVisible():
            state = self.view.feedback_lbl.property("state")
            entry.feedback = (self.view.feedback_lbl.text(), True if state == "ok" else (False if state == "bad" else None))
        else:
            entry.feedback = None

    def _show_entry(self, entry: HistoryEntry, animate: bool) -> None:
        """Aufgabe aus dem Verlauf samt Antworten und Bewertung wiederherstellen."""
        self._auto_timer.stop()
        self.task = entry.task
        self._recorded = entry.recorded
        self._started = entry.started or time.monotonic()
        self._tries = entry.tries
        self._checked = dict(entry.checked) if entry.checked is not None else None
        self.view.set_task(entry.task, animate=animate and config.animations)
        # Antworten zurückschreiben (setText/setChecked lösen keine Nutzer-Signale aus)
        if self.view.is_choice:
            value = entry.answers.get(self.view.choice_key, "")
            if value in self.view.choice_buttons:
                self.view.choice_buttons[value].setChecked(True)
        else:
            for key, edit in self.view.fields.items():
                edit.setText(entry.answers.get(key, ""))
        self.solution_card.setVisible(False)
        # Markierung wie gespeichert – NICHT neu auswerten, sonst verriete eine halb fertige
        # Korrektur schon vor dem Prüfen, ob sie stimmt
        self.view.restore_marks(entry.marks)
        if entry.locked:
            self.view.set_locked(True)
        if entry.feedback:
            self.view.show_feedback(*entry.feedback)
        if entry.solution_shown:
            self.show_solution()
        self._set_phase(entry.phase)
        if entry.phase == "wrong":
            self.view.focus_first_wrong()
        else:
            self.view.focus_first()
        self.prefix_changed.emit(entry.task.cheatsheet_prefix)
        self.scroll.verticalScrollBar().setValue(0)
        self._update_position()
        self._update_focus_button()

    def go_back(self) -> None:
        """Eine Aufgabe zurück – mit allem, was dort schon eingetragen war."""
        if self.hist_index <= 0:
            return
        self._save_current()
        self.hist_index -= 1
        self._show_entry(self.history[self.hist_index], animate=True)

    def _update_position(self) -> None:
        total = len(self.history)
        self.btn_back.setEnabled(self.hist_index > 0)
        self.position_badge.setVisible(total > 1)
        self.position_badge.setText(f"Aufgabe {self.hist_index + 1} von {total}")
        if self.hist_index < total - 1:
            self.btn_next.setText("Weiter")
            self.btn_skip.setText("Weiter")
        else:
            self.btn_next.setText("Nächste Aufgabe")
            self.btn_skip.setText("Überspringen")

    # ------------------------------------------------------------------ Ablauf
    def _set_phase(self, phase: str) -> None:
        self._phase = phase
        answering = phase == "answering"
        wrong = phase == "wrong"
        done = phase == "done"
        # Nach einer falschen Antwort bleibt alles bearbeitbar: „Erneut prüfen“ statt „Weiter“,
        # Enter im Feld prüft erneut. Erst nach dem Lösen geht Enter zur nächsten Aufgabe.
        self.btn_hint.setVisible(answering or wrong)
        self.btn_skip.setVisible(answering or wrong)
        self.btn_check.setVisible(answering or wrong)
        self.btn_check.setText("Erneut prüfen" if wrong else "Prüfen")
        self.btn_solution.setVisible(wrong or (done and not self.solution_card.isVisible()))
        self.btn_next.setVisible(done)
        self.btn_next.setDefault(done)
        if done:
            self.btn_next.setFocus()
        self._update_position()

    def new_task(self, animate: bool = True) -> None:
        """Weiter: zur nächsten gespeicherten Aufgabe oder eine neue erzeugen."""
        self._auto_timer.stop()
        self._save_current()
        if 0 <= self.hist_index < len(self.history) - 1:
            self.hist_index += 1
            self._show_entry(self.history[self.hist_index], animate=animate)
            return
        task = None
        due = self.retry.next_due(config.topic, config.kinds)
        if due:  # falsch beantworteten Eintrag noch einmal stellen
            task = registry.generate_item(due["topic"], due["kind"], due["item"], config.difficulty)
            if task is not None:
                task.given.append(RETRY_GIVEN)
        if task is None:
            task = registry.generate(config.topic, config.difficulty, config.kinds, config.variants)
        self.history.append(HistoryEntry(task, started=time.monotonic()))
        if len(self.history) > HISTORY_LIMIT:
            self.history.pop(0)
        self.hist_index = len(self.history) - 1
        self.task = task
        self._recorded = False
        self._tries = 0
        self._checked = None
        self._started = time.monotonic()
        self.view.set_task(task, animate=animate and config.animations)
        self.solution_card.setVisible(False)
        self._set_phase("answering")
        self.view.focus_first()
        self.prefix_changed.emit(task.cheatsheet_prefix)
        self.scroll.verticalScrollBar().setValue(0)
        self._update_focus_button()

    def on_submit(self) -> None:
        if self.task is None or self.view.locked:
            if self.view.locked:
                self.new_task()
            return
        if not self.view.all_filled():
            self.view.show_feedback("Bitte alle Felder ausfüllen.", None)
            return
        answers = self.view.answers()
        ok, _ = self.view.evaluate()
        if answers != self._checked:  # unverändert erneut abschicken ist kein neuer Versuch
            self._tries += 1
            self._checked = answers
        if not self._recorded:  # Statistik: nur der erste Prüfversuch zählt
            self.stats.record_attempt(self.task.kind, ok, "uebung", self.task.difficulty, time.monotonic() - self._started,
                                      self.task.variant, self.task.data.get("item", ""))
            if not ok:
                self.retry.note_wrong(self.task)
            self._recorded = True
            self._session_total += 1
            self._session_ok += int(ok)
            self.refresh_badges()
            self.refresh_progress()
        if ok:
            head = "Richtig! " if self._tries <= 1 else f"Richtig ({self._tries}. Versuch)! "
            self.view.show_feedback(head + registry.solve(self.task).summary, True)
            self.view.set_locked(True)
            self._set_phase("done")
            if config.auto_next:
                self._auto_timer.start(1100)
        else:
            # Lösung NICHT automatisch zeigen – sonst wäre „Erneut prüfen“ nur Abschreiben
            self.view.show_feedback(wrong_feedback(self._tries, self.view.is_choice), False)
            self._set_phase("wrong")
            self.view.focus_first_wrong()

    def show_solution(self, expand_first: bool = False, reveal: bool = False) -> None:
        if self.task is None:
            return
        self._auto_timer.stop()
        solution = registry.solve(self.task)
        if reveal and not self.view.locked:
            self.view.reveal()
            self.view.show_feedback("Lösung eingetragen: " + solution.summary, None)
        self.summary_lbl.setText(solution.summary)
        while self.steps_lay.count():
            item = self.steps_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for i, step in enumerate(solution.steps, start=1):
            rows = [(b.label, b.value, b.prefix, b.caption) for b in step.bits]
            card = StepCard(i, step.title, step.text, rows, expanded=(expand_first and i == 1))
            self.steps_lay.addWidget(card)
        if not self.solution_card.isVisible():
            self.solution_card.setVisible(True)
            fade_in(self.solution_card, 260)
        self._set_phase("done" if self.view.locked else "wrong")

    def _expand_all(self, expanded: bool) -> None:
        for i in range(self.steps_lay.count()):
            w = self.steps_lay.itemAt(i).widget()
            if isinstance(w, StepCard):
                w.set_expanded(expanded)

    def refresh_badges(self) -> None:
        self.session_badge.setText(f"Sitzung {self._session_ok} / {self._session_total}")
        streak = self.stats.current_streak()
        self.streak_badge.setText(f"Serie {streak}")
        self.streak_badge.set_state("ok" if streak >= 3 else "")

    def on_show(self) -> None:
        self._apply_topic()
        # Thema, Schwierigkeit oder Auswahl wurden in den Einstellungen geändert -> passende neue Aufgabe
        if (self.task is None or self.task.topic != config.topic or self.task.difficulty != config.difficulty
                or not self._matches_selection(self.task)):
            self.new_task(animate=False)
        self.refresh_badges()
        if self.isVisible():
            self.view.focus_first()
