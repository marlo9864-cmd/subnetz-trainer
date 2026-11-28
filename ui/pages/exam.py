"""Prüfungsmodus: Thema wählen, feste Anzahl Aufgaben, optionales Zeitlimit, Auswertung erst am Ende."""
from __future__ import annotations

import math
import time
from dataclasses import dataclass

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QTimer, Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QProgressBar, QStackedWidget, QVBoxLayout, QWidget

from config import config
from generator import DIFFICULTIES
from stats import Stats
from topics import Task, registry
from ui.pages.base import BasePage
from ui.task_view import TaskView
from ui.widgets import Badge, Card, IconLabel, KpiTile, Segmented, divider, fade_in, label, make_button, set_state


@dataclass
class ExamItem:
    task: Task
    answers: dict[str, str]
    ok: bool
    skipped: bool = False      # bewusst übersprungen
    unanswered: bool = False   # nicht mehr erreicht (Zeit abgelaufen / abgebrochen)


class ExamPage(BasePage):
    go_practice = Signal()

    def __init__(self, stats: Stats) -> None:
        super().__init__("Prüfungsmodus", "Wie in der Klausur: keine Hinweise, Auswertung erst am Ende.")
        self.stats = stats
        self.items: list[ExamItem] = []
        self.tasks: list[Task] = []
        self.index = 0
        self.started_at = 0.0
        self.deadline = 0.0
        self.difficulty = config.difficulty  # Schwierigkeit zum Startzeitpunkt
        self.topic_key = config.topic        # Thema zum Startzeitpunkt
        self._run = 0  # Generationszähler: verspätete Timer-Callbacks alter Prüfungen ignorieren
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self._tick)

        self.stack = QStackedWidget()
        self.add(self.stack)
        self.add_stretch()

        self.stack.addWidget(self._build_start())
        self.stack.addWidget(self._build_running())
        self.stack.addWidget(self._build_result())
        self.stack.setCurrentIndex(0)

    # ------------------------------------------------------------- Start
    def _build_start(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(20)
        card = Card()
        card.body.setSpacing(18)
        head = QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(IconLabel("pruefung", 26, "accent"))
        head.addWidget(label("Bereit für die Prüfung?", "CardTitle"))
        head.addStretch()
        self.topic_switch = Segmented([(t.key, t.short, t.icon) for t in registry.all()])
        self.topic_switch.changed.connect(self._topic_selected)
        head.addWidget(self.topic_switch)
        card.body.addLayout(head)
        self.start_info = label("", "Muted", wrap=True)
        card.body.addWidget(self.start_info)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)
        self.tile_count = KpiTile("Aufgaben", "target")
        self.tile_time = KpiTile("Zeitlimit", "timer")
        self.tile_diff = KpiTile("Schwierigkeit", "flame")
        for i, t in enumerate((self.tile_count, self.tile_time, self.tile_diff)):
            grid.addWidget(t, 0, i)
        card.body.addLayout(grid)
        card.body.addWidget(divider())
        row = QHBoxLayout()
        row.addWidget(label("Anzahl, Zeit und Aufgabentypen änderst du unter „Einstellungen“.", "Faint"))
        row.addStretch()
        btn = make_button("Prüfung starten", "primary", "play")
        btn.clicked.connect(self.start)
        row.addWidget(btn)
        card.body.addLayout(row)
        lay.addWidget(card)
        lay.addStretch()
        return page

    def _topic_selected(self, key: str) -> None:
        if key != config.topic:
            config.topic = key
        self._refresh_start()

    def _refresh_start(self) -> None:
        topic = registry.get(config.topic)
        self.topic_switch.set_current(topic.key)
        variants = config.variants_for(topic.key)
        kinds = []
        for k in config.kinds_for(topic.key):
            names = [topic.variant_title(k, v) for v in variants.get(k, [])]
            kinds.append(f"{topic.kinds[k][0]} ({', '.join(names)})" if names else topic.kinds[k][0])
        self.tile_count.set_value(str(config.exam_count))
        self.tile_time.set_value(f"{config.exam_minutes} min" if config.exam_minutes else "keins")
        self.tile_diff.set_value(DIFFICULTIES[config.difficulty])
        source = "einem Aufgabentyp" if len(kinds) == 1 else f"{len(kinds)} Aufgabentypen"
        self.start_info.setText(
            f"Thema {topic.title}: {config.exam_count} zufällige Aufgaben aus {source}: "
            + ", ".join(kinds) + ". Enter bestätigt die Antwort und springt zur nächsten Aufgabe. "
            "Ob eine Antwort richtig war, siehst du erst in der Auswertung am Ende."
        )

    # ----------------------------------------------------------- Laufend
    def _build_running(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(20)

        self.progress_card = Card(padding=20)
        self.progress_card.body.setSpacing(12)
        row = QHBoxLayout()
        self.progress_lbl = label("Frage 1 von 10", "CardTitle")
        row.addWidget(self.progress_lbl)
        row.addStretch()
        self.topic_badge = Badge("", "")
        row.addWidget(self.topic_badge)
        self.answered_badge = Badge("0 beantwortet", "neutral")
        row.addWidget(self.answered_badge)
        self.timer_box = QWidget()
        t_lay = QHBoxLayout(self.timer_box)
        t_lay.setContentsMargins(0, 0, 0, 0)
        t_lay.setSpacing(6)
        t_lay.addWidget(IconLabel("timer", 18, "text_muted"))
        self.timer_lbl = label("10:00", "Mono")
        t_lay.addWidget(self.timer_lbl)
        row.addWidget(self.timer_box)
        self.progress_card.body.addLayout(row)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        self.progress_card.body.addWidget(self.progress)
        lay.addWidget(self.progress_card)

        self.view = TaskView()
        self.view.submitted.connect(self.submit)
        self.btn_abort = make_button("Abbrechen", "ghost")
        self.btn_abort.clicked.connect(self.abort)
        self.btn_skip = make_button("Überspringen")
        self.btn_skip.clicked.connect(self.skip)
        self.btn_submit = make_button("Antwort abgeben", "primary", "arrow_right")
        self.btn_submit.clicked.connect(self.submit)
        self.view.actions.addWidget(self.btn_abort)
        self.view.actions.addStretch()
        self.view.actions.addWidget(self.btn_skip)
        self.view.actions.addWidget(self.btn_submit)
        lay.addWidget(self.view)
        lay.addStretch()
        return page

    def start(self) -> None:
        self._run += 1
        self.difficulty = config.difficulty
        self.topic_key = config.topic
        kinds = config.kinds_for(self.topic_key)
        variants = config.variants_for(self.topic_key)
        self.tasks = [registry.generate(self.topic_key, self.difficulty, kinds, variants) for _ in range(config.exam_count)]
        self.items = []
        self.index = 0
        self.started_at = time.monotonic()
        self.deadline = self.started_at + config.exam_minutes * 60 if config.exam_minutes else 0.0
        self.timer_box.setVisible(bool(config.exam_minutes))
        self.topic_badge.setText(registry.get(self.topic_key).title)
        set_state(self.progress, "")
        self.progress.setValue(0)
        self.stack.setCurrentIndex(1)
        self._show_current(animate=False)
        self.timer.start()
        self._tick()

    def _show_current(self, animate: bool = True) -> None:
        task = self.tasks[self.index]
        self.view.set_task(task, animate=animate)
        self.progress_lbl.setText(f"Frage {self.index + 1} von {len(self.tasks)}")
        self.answered_badge.setText(f"{len(self.items)} von {len(self.tasks)} beantwortet")
        self._animate_progress(self.index / len(self.tasks))
        self.btn_submit.setEnabled(True)
        self.btn_skip.setEnabled(True)
        self.view.focus_first()
        self.scroll.verticalScrollBar().setValue(0)

    def _animate_progress(self, fraction: float) -> None:
        target = int(fraction * 1000)
        if not config.animations:
            self.progress.setValue(target)
            return
        anim = QPropertyAnimation(self.progress, b"value", self)
        anim.setDuration(350)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.setStartValue(self.progress.value())
        anim.setEndValue(target)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    def _tick(self) -> None:
        if not self.deadline:
            return
        remaining = max(0.0, self.deadline - time.monotonic())
        m, s = divmod(int(remaining + 0.999), 60)
        self.timer_lbl.setText(f"{m:02d}:{s:02d}")
        set_state(self.timer_lbl, "bad" if remaining <= 30 else ("warn" if remaining <= 60 else ""))
        if remaining <= 0 and self.stack.currentIndex() == 1:
            self.finish(timeout=True)

    def submit(self) -> None:
        if self.stack.currentIndex() != 1 or self.view.locked:
            return
        if not self.view.all_filled():
            self.view.show_feedback("Bitte alle Felder ausfüllen – oder überspringen.", None)
            return
        given = self.view.answers()
        # Klausur-Charakter: keine Grün/Rot-Färbung, Auswertung erst am Ende
        ok, _ = self.view.evaluate(flash=False, mark=False)
        self.view.show_feedback("Antwort gespeichert.", None)
        task = self.tasks[self.index]
        self.items.append(ExamItem(task, given, ok))
        self.stats.record_attempt(task.kind, ok, "pruefung", task.difficulty, variant=task.variant,
                                  item=task.data.get("item", ""))
        self.view.set_locked(True)
        self.btn_submit.setEnabled(False)
        self.btn_skip.setEnabled(False)
        run = self._run
        QTimer.singleShot(650 if config.animations else 0, lambda: self._advance() if run == self._run else None)

    def skip(self) -> None:
        if self.stack.currentIndex() != 1:
            return
        task = self.tasks[self.index]
        self.items.append(ExamItem(task, self.view.answers(), False, skipped=True))
        self.stats.record_attempt(task.kind, False, "pruefung", task.difficulty, variant=task.variant,
                                  item=task.data.get("item", ""))
        self._advance()

    def _advance(self) -> None:
        if self.stack.currentIndex() != 1:
            return
        self.index += 1
        if self.index >= len(self.tasks):
            self.finish()
        else:
            self._show_current()

    def abort(self) -> None:
        self._run += 1
        self.timer.stop()
        self.stack.setCurrentIndex(0)
        self._refresh_start()

    # ----------------------------------------------------------- Ergebnis
    def _build_result(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(20)

        self.result_card = Card()
        self.result_card.body.setSpacing(18)
        head = QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(IconLabel("trophy", 26, "accent"))
        self.result_title = label("Ergebnis", "CardTitle")
        head.addWidget(self.result_title)
        head.addStretch()
        self.result_topic = Badge("", "neutral")
        head.addWidget(self.result_topic)
        self.result_badge = Badge("Bestanden", "ok")
        head.addWidget(self.result_badge)
        self.result_card.body.addLayout(head)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        self.res_score = KpiTile("Richtig", "check")
        self.res_pct = KpiTile("Trefferquote", "target")
        self.res_time = KpiTile("Benötigte Zeit", "timer")
        for i, t in enumerate((self.res_score, self.res_pct, self.res_time)):
            grid.addWidget(t, 0, i)
        self.result_card.body.addLayout(grid)
        self.result_progress = QProgressBar()
        self.result_progress.setRange(0, 1000)
        self.result_progress.setTextVisible(False)
        self.result_card.body.addWidget(self.result_progress)
        row = QHBoxLayout()
        row.addStretch()
        btn_practice = make_button("Zum Üben", "default", "uebung")
        btn_practice.clicked.connect(self.go_practice.emit)
        btn_again = make_button("Neue Prüfung", "primary", "refresh")
        btn_again.clicked.connect(self.abort)
        row.addWidget(btn_practice)
        row.addWidget(btn_again)
        self.result_card.body.addLayout(row)
        lay.addWidget(self.result_card)

        self.review_card = Card()
        self.review_card.body.setSpacing(0)
        self.review_card.body.addWidget(label("Alle Aufgaben im Überblick", "CardTitle"))
        self.review_box = QWidget()
        self.review_lay = QVBoxLayout(self.review_box)
        self.review_lay.setContentsMargins(0, 12, 0, 0)
        self.review_lay.setSpacing(0)
        self.review_card.body.addWidget(self.review_box)
        lay.addWidget(self.review_card)
        lay.addStretch()
        return page

    def finish(self, timeout: bool = False) -> None:
        self.timer.stop()
        # nicht mehr erreichte Aufgaben zählen als falsch
        while len(self.items) < len(self.tasks):
            task = self.tasks[len(self.items)]
            self.items.append(ExamItem(task, {}, False, unanswered=True))
        self.index = len(self.tasks)
        seconds = time.monotonic() - self.started_at
        score = sum(1 for i in self.items if i.ok)
        total = len(self.items)
        pct = score / total * 100 if total else 0.0
        self.stats.record_exam(score, total, seconds, self.difficulty, self.topic_key)

        passed = pct >= 60
        pct_shown = math.floor(pct)  # abrunden, damit nie „60 %“ neben „Nicht bestanden“ steht
        self.result_title.setText("Zeit abgelaufen" if timeout else ("Sehr gut!" if pct >= 85 else ("Geschafft" if passed else "Noch nicht ganz")))
        self.result_topic.setText(registry.get(self.topic_key).title)
        self.result_badge.setText("Bestanden" if passed else "Nicht bestanden")
        self.result_badge.set_state("ok" if passed else "bad")
        self.res_score.set_value(f"{score} / {total}")
        self.res_pct.set_value(f"{pct_shown} %")
        m, s = divmod(int(seconds), 60)
        self.res_time.set_value(f"{m:02d}:{s:02d}")
        set_state(self.result_progress, "ok" if passed else "bad")
        self.result_progress.setValue(0)

        while self.review_lay.count():
            item = self.review_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for n, item in enumerate(self.items, start=1):
            self.review_lay.addWidget(self._review_row(n, item))

        self.stack.setCurrentIndex(2)
        self.scroll.verticalScrollBar().setValue(0)
        fade_in(self.result_card, 300)
        QTimer.singleShot(150, lambda: self._animate_result(pct))

    def _animate_result(self, pct: float) -> None:
        anim = QPropertyAnimation(self.result_progress, b"value", self)
        anim.setDuration(700)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.setStartValue(0)
        anim.setEndValue(int(pct * 10))
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    def _review_row(self, n: int, item: ExamItem) -> QWidget:
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 12, 0, 12)
        lay.setSpacing(14)
        num = label(f"{n:02d}", "Faint")
        num.setFixedWidth(26)
        lay.addWidget(num)
        col = QVBoxLayout()
        col.setSpacing(3)
        extra = "".join(f"  ·  {k}: {v}" for k, v in item.task.given)  # z. B. Maske, Anzahl Subnetze
        col.addWidget(label(f"{item.task.kind_title}  ·  {item.task.display}{extra}", "Mono"))
        def shown(f, value: str) -> str:
            """Auswahlwerte über ihre Knopf-Beschriftung anzeigen (z. B. 'gua' -> 'Global Unicast')."""
            if not value:
                return "–"
            if f.kind in ("bool", "choice"):
                return dict(f.choices).get(value, value)
            return value

        expected = "  ·  ".join(f"{f.label}: {shown(f, f.expected)}" for f in item.task.fields)
        given = "  ·  ".join(f"{f.label}: {shown(f, item.answers.get(f.key, ''))}" for f in item.task.fields)
        if item.ok:
            col.addWidget(label(f"Richtig: {expected}", "Faint"))
        else:
            if item.unanswered:
                own = "Nicht mehr erreicht"
            elif item.skipped:
                own = "Übersprungen"
            else:
                own = f"Deine Antwort: {given}"
            col.addWidget(label(f"{own}   →   Richtig: {expected}", "Faint", wrap=True))
        lay.addLayout(col, 1)
        if item.ok:
            badge = Badge("Richtig", "ok")
        elif item.unanswered:
            badge = Badge("Nicht erreicht", "neutral")
        elif item.skipped:
            badge = Badge("Übersprungen", "neutral")
        else:
            badge = Badge("Falsch", "bad")
        lay.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        wrapper = QWidget()
        w_lay = QVBoxLayout(wrapper)
        w_lay.setContentsMargins(0, 0, 0, 0)
        w_lay.setSpacing(0)
        w_lay.addWidget(row)
        w_lay.addWidget(divider())
        return wrapper

    def on_show(self) -> None:
        if self.stack.currentIndex() == 0:
            self._refresh_start()
        elif self.stack.currentIndex() == 1:
            self.view.focus_first()
