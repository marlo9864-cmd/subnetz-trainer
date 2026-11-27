"""Statistik: Kennzahlen, Trefferquote pro Aufgabentyp (Balken), Verlauf (Linie), Schwachstellen,
Trefferquote je Unterkategorie, Prüfungen."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCharts import (
    QAbstractBarSeries,
    QAreaSeries,
    QBarCategoryAxis,
    QBarSet,
    QChart,
    QChartView,
    QHorizontalBarSeries,
    QLineSeries,
    QValueAxis,
)
from PySide6.QtCore import QMargins, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QGradient, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from config import config
from stats import WEAK_MIN_ATTEMPTS, WEAK_WINDOW, Stats
from topics import registry
from theme import UI_FONT, Palette, qcolor, theme
from ui.pages.base import BasePage
from ui.kind_picker import WEAK_HINT, apply_weaknesses
from ui.widgets import Badge, Card, IconLabel, KpiTile, ResponsiveTiles, divider, label, make_button, set_state


def _chart_font(size: int = 11) -> QFont:
    f = QFont(UI_FONT)
    f.setPixelSize(size)
    return f


class MiniBar(QWidget):
    """Schmaler Balken für eine Trefferquote (0–1): grün ab 80 %, gelb ab 50 %, sonst rot."""

    def __init__(self, rate: float, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.rate = max(0.0, min(1.0, rate))
        self.setFixedHeight(10)
        self.setMinimumWidth(60)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, _event) -> None:  # noqa: N802
        palette = theme.palette
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QPainterPath()
        track.addRoundedRect(QRectF(self.rect()), 5, 5)
        painter.fillPath(track, qcolor(palette.input))
        if self.rate > 0:
            fill = QPainterPath()
            fill.addRoundedRect(QRectF(0, 0, max(10.0, self.width() * self.rate), self.height()), 5, 5)
            color = palette.success if self.rate >= 0.8 else (palette.warning if self.rate >= 0.5 else palette.danger)
            painter.fillPath(fill, qcolor(color))


class StatisticsPage(BasePage):
    practice_requested = Signal(str)  # Thema – Fokus ist gesetzt, bitte zur Übungsseite wechseln

    def __init__(self, stats: Stats) -> None:
        super().__init__("Statistik", "Dein Fortschritt über alle Übungen und Prüfungen.")
        self.stats = stats

        self.kpi_total = KpiTile("Aufgaben bearbeitet", "target")
        self.kpi_acc = KpiTile("Trefferquote", "check")
        self.kpi_topic = KpiTile("Nach Thema", "keyboard")
        self.kpi_streak = KpiTile("Aktuelle Serie", "flame")
        self.kpi_exams = KpiTile("Prüfungen", "trophy")
        # bei schmalem Fenster rutschen die Kacheln automatisch in eine zweite Reihe
        self.add(ResponsiveTiles([self.kpi_total, self.kpi_acc, self.kpi_topic, self.kpi_streak, self.kpi_exams], min_tile_width=160))

        charts = QGridLayout()
        charts.setHorizontalSpacing(20)
        charts.setVerticalSpacing(20)

        self.bar_card = Card()
        self.bar_card.body.addWidget(label("Trefferquote pro Aufgabentyp", "CardTitle", wrap=True))
        self.bar_view = QChartView()
        self.bar_view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.bar_view.setMinimumHeight(300)
        self.bar_view.setStyleSheet("background: transparent; border: none;")
        self.bar_card.body.addWidget(self.bar_view)
        self.bar_empty = label("Noch keine Daten – löse ein paar Aufgaben, dann erscheint hier dein Diagramm.", "Faint", wrap=True)
        self.bar_card.body.addWidget(self.bar_empty)
        charts.addWidget(self.bar_card, 0, 0)

        self.line_card = Card()
        self.line_card.body.addWidget(label("Verlauf: Trefferquote der letzten 10 Aufgaben", "CardTitle", wrap=True))
        self.line_view = QChartView()
        self.line_view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.line_view.setMinimumHeight(300)
        self.line_view.setStyleSheet("background: transparent; border: none;")
        self.line_card.body.addWidget(self.line_view)
        self.line_empty = label("Der Verlauf zeigt, wie sich deine Trefferquote mit jeder Aufgabe entwickelt.", "Faint", wrap=True)
        self.line_card.body.addWidget(self.line_empty)
        charts.addWidget(self.line_card, 0, 1)
        self.add_layout(charts)

        # ---- Schwachstellen
        self.weak_card = Card()
        self.weak_card.body.setSpacing(0)
        head = QHBoxLayout()
        head.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label("Schwachstellen", "CardTitle"))
        col.addWidget(label(f"Je Typ und Unterkategorie gewertet über die letzten {WEAK_WINDOW} Versuche, ab "
                            f"{WEAK_MIN_ATTEMPTS} Versuchen – die schwächsten zuerst.", "Faint", wrap=True))
        head.addLayout(col, 1)
        self.btn_weak = make_button("Schwächen üben", "default", "flame")
        self.btn_weak.clicked.connect(self._practice_weaknesses)
        head.addWidget(self.btn_weak, 0, Qt.AlignmentFlag.AlignTop)
        self.weak_card.body.addLayout(head)
        self.weak_msg = label("", "Faint", wrap=True)
        self.weak_msg.setVisible(False)
        self.weak_card.body.addWidget(self.weak_msg)
        self.weak_box = QWidget()
        self.weak_lay = QVBoxLayout(self.weak_box)
        self.weak_lay.setContentsMargins(0, 8, 0, 0)
        self.weak_lay.setSpacing(0)
        self.weak_card.body.addWidget(self.weak_box)
        self.add(self.weak_card)

        # ---- Trefferquote je Unterkategorie (aktuelles Thema)
        self.variant_card = Card()
        self.variant_card.body.setSpacing(8)
        self.variant_title = label("Trefferquote je Unterkategorie", "CardTitle", wrap=True)
        self.variant_card.body.addWidget(self.variant_title)
        self.variant_box = QWidget()
        self.variant_grid = QGridLayout(self.variant_box)
        self.variant_grid.setContentsMargins(0, 4, 0, 0)
        self.variant_grid.setHorizontalSpacing(14)
        self.variant_grid.setVerticalSpacing(8)
        self.variant_card.body.addWidget(self.variant_box)
        self.add(self.variant_card)

        self.exam_card = Card()
        self.exam_card.body.setSpacing(0)
        head = QHBoxLayout()
        head.addWidget(label("Letzte Prüfungen", "CardTitle"))
        head.addStretch()
        self.exam_card.body.addLayout(head)
        self.exam_box = QWidget()
        self.exam_lay = QVBoxLayout(self.exam_box)
        self.exam_lay.setContentsMargins(0, 12, 0, 0)
        self.exam_lay.setSpacing(0)
        self.exam_card.body.addWidget(self.exam_box)
        self.add(self.exam_card)
        self.add_stretch()

        self._bar_chart: QChart | None = None
        self._line_chart: QChart | None = None
        theme.changed.connect(self._on_theme)
        self.refresh()

    def _on_theme(self, _palette: Palette) -> None:
        self.refresh()

    # ------------------------------------------------------------------
    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        t = self.stats.totals()
        self.kpi_total.set_value(str(t["total"]))
        self.kpi_acc.set_value(f"{t['accuracy']:.0f} %" if t["total"] else "–")
        self.kpi_streak.set_value(f"{t['streak']} <span style='font-size:14px; font-weight:500; color:{theme.palette.text_muted}'>· Rekord {t['best_streak']}</span>")
        per_topic = self.stats.per_topic()
        parts = []
        for topic in registry.all():
            ok, total = per_topic.get(topic.key, (0, 0))
            if total:
                parts.append(f"<span style='font-size:13px; font-weight:500; color:{theme.palette.text_muted}'>{topic.short}</span> "
                             f"<span style='font-size:20px'>{ok / total * 100:.0f} %</span>")
        # eine Zeile je Thema, damit auch mehrere Themen in die Kachel passen
        self.kpi_topic.set_value("<br>".join(parts) if parts else "–")
        self.kpi_exams.set_value(str(t["exams"]))
        self._build_bar_chart()
        self._build_line_chart()
        self._build_weak_list()
        self._build_variant_list()
        self._build_exam_list()

    # ------------------------------------------------------------------ Schwachstellen
    @staticmethod
    def _clear(layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _build_weak_list(self) -> None:
        self._clear(self.weak_lay)
        topic = registry.get(config.topic)
        self.btn_weak.setToolTip(f"Die drei schwächsten Einträge von „{topic.title}“ als Auswahl übernehmen")
        weak = self.stats.weaknesses()[:8]
        if not weak:
            self.weak_lay.addWidget(label("Noch keine Schwachstellen – entweder sitzt alles, oder es fehlen noch Versuche "
                                          f"(mindestens {WEAK_MIN_ATTEMPTS} je Typ bzw. Unterkategorie).", "Faint", wrap=True))
            return
        for entry in weak:
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 10, 0, 10)
            lay.setSpacing(12)
            if entry["topic"] in registry.keys():
                lay.addWidget(Badge(registry.get(entry["topic"]).short, "neutral"), 0, Qt.AlignmentFlag.AlignVCenter)
            name = label(registry.entry_title(entry["kind"], entry["variant"]), None, wrap=True)
            name.setMinimumWidth(160)
            lay.addWidget(name, 1)
            rate = entry["ok"] / entry["total"]
            bar = MiniBar(rate)
            bar.setFixedWidth(140)  # gleich lange Balken -> Quoten untereinander vergleichbar
            lay.addWidget(bar, 0, Qt.AlignmentFlag.AlignVCenter)
            pct = label(f"{entry['ok']} / {entry['total']} · {rate * 100:.0f} %", "Mono")
            pct.setMinimumWidth(125)
            pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lay.addWidget(pct)
            btn = make_button("Üben", "ghost", "target")
            btn.setToolTip("Genau diesen Typ (und diese Unterkategorie) üben")
            btn.clicked.connect(lambda _c=False, e=entry: self._practice_entry(e))
            lay.addWidget(btn)
            wrapper = QWidget()
            w_lay = QVBoxLayout(wrapper)
            w_lay.setContentsMargins(0, 0, 0, 0)
            w_lay.setSpacing(0)
            w_lay.addWidget(row)
            w_lay.addWidget(divider())
            self.weak_lay.addWidget(wrapper)

    def _practice_entry(self, entry: dict) -> None:
        """„Üben“ in der Schwachstellen-Liste: Fokus wie „Nur diesen Typ üben“, dann zur Übungsseite."""
        topic = entry["topic"] if entry["topic"] in registry.keys() else config.topic
        config.topic = topic
        config.set_focus(topic, entry["kind"], entry["variant"])
        self.practice_requested.emit(topic)

    def _practice_weaknesses(self) -> None:
        if apply_weaknesses(self.stats, config.topic):
            self.weak_msg.setVisible(False)
            self.practice_requested.emit(config.topic)
            return
        self.weak_msg.setText(WEAK_HINT)
        set_state(self.weak_msg, "warn")
        self.weak_msg.setVisible(True)

    def _build_variant_list(self) -> None:
        self._clear(self.variant_grid)
        topic = registry.get(config.topic)
        self.variant_title.setText(f"Trefferquote je Unterkategorie – {topic.title}")
        rows = [r for r in self.stats.per_variant(topic.key) if r["variant"]]
        if not rows:
            self.variant_grid.addWidget(label("Noch keine Versuche mit Unterkategorie in diesem Thema.", "Faint", wrap=True), 0, 0, 1, 3)
            return
        for i, r in enumerate(rows):
            rate = r["ok"] / r["total"]
            name = label(registry.entry_title(r["kind"], r["variant"], short=True), "Muted", wrap=True)
            self.variant_grid.addWidget(name, i, 0)
            self.variant_grid.addWidget(MiniBar(rate), i, 1)
            self.variant_grid.addWidget(label(f"{r['ok']} / {r['total']} · {rate * 100:.0f} %", "Mono"), i, 2)
        self.variant_grid.setColumnStretch(0, 3)
        self.variant_grid.setColumnStretch(1, 2)

    def _base_chart(self, animate: bool = False) -> QChart:
        chart = QChart()
        chart.setBackgroundBrush(QBrush(Qt.GlobalColor.transparent))
        chart.setBackgroundVisible(False)
        chart.setPlotAreaBackgroundVisible(False)
        chart.legend().setVisible(False)
        chart.setMargins(QMargins(0, 8, 0, 0))
        chart.setAnimationOptions(
            QChart.AnimationOption.SeriesAnimations if (animate and config.animations) else QChart.AnimationOption.NoAnimation
        )
        return chart

    def _style_axis(self, axis, palette: Palette, grid: bool = True) -> None:
        axis.setLabelsColor(qcolor(palette.text_muted))
        axis.setLabelsFont(_chart_font(11))
        axis.setLinePen(QPen(qcolor(palette.border), 1))
        pen = QPen(qcolor(palette.border), 1, Qt.PenStyle.DashLine)
        axis.setGridLinePen(pen)
        axis.setGridLineVisible(grid)
        axis.setMinorGridLineVisible(False)
        axis.setTitleBrush(QBrush(qcolor(palette.text_faint)))
        axis.setTitleFont(_chart_font(11))

    def _build_bar_chart(self) -> None:
        p = theme.palette
        per_kind = self.stats.per_kind()
        self.bar_empty.setVisible(not per_kind)
        self.bar_view.setVisible(bool(per_kind))
        if not per_kind:
            return
        chart = self._base_chart(animate=True)
        # Alle Chart-Objekte bekommen das Chart als Parent, damit Python sie nicht vorzeitig freigibt
        bar_set = QBarSet("Trefferquote", chart)
        categories = []
        # von unten nach oben zeichnen -> Reihenfolge umkehren, damit der erste Typ oben steht
        for kind, (ok, total) in reversed(list(per_kind.items())):
            bar_set.append(round(ok / total * 100) if total else 0)
            categories.append(f"{registry.kind_short(kind)}  ({ok}/{total})")
        bar_set.setColor(qcolor(p.accent))
        bar_set.setBorderColor(QColor(Qt.GlobalColor.transparent))
        bar_set.setLabelColor(qcolor(p.text))
        bar_set.setLabelFont(_chart_font(12))
        series = QHorizontalBarSeries(chart)
        series.append(bar_set)
        series.setBarWidth(0.6)
        series.setLabelsVisible(True)
        series.setLabelsFormat("@value %")
        series.setLabelsPrecision(3)
        series.setLabelsPosition(QAbstractBarSeries.LabelsPosition.LabelsOutsideEnd)
        chart.addSeries(series)

        ay = QBarCategoryAxis(chart)
        ay.append(categories)
        self._style_axis(ay, p, grid=False)
        ay.setLineVisible(False)
        ax = QValueAxis(chart)
        ax.setRange(0, 118)  # Platz für die Prozentangabe rechts neben dem Balken
        ax.setLabelsVisible(False)
        ax.setGridLineVisible(False)
        ax.setLineVisible(False)
        chart.addAxis(ay, Qt.AlignmentFlag.AlignLeft)
        chart.addAxis(ax, Qt.AlignmentFlag.AlignBottom)
        series.attachAxis(ay)
        series.attachAxis(ax)
        self.bar_view.setMinimumHeight(max(220, 40 * len(categories) + 40))
        self._swap_chart(self.bar_view, chart, "_bar_chart")

    def _build_line_chart(self) -> None:
        p = theme.palette
        values = self.stats.rolling_accuracy(10)
        self.line_empty.setVisible(len(values) < 2)
        self.line_view.setVisible(len(values) >= 2)
        if len(values) < 2:
            return
        offset = max(0, len(values) - 200)  # Nummerierung fortlaufend, auch wenn nur die letzten 200 gezeigt werden
        values = values[-200:]
        chart = self._base_chart()
        line = QLineSeries(chart)
        for i, v in enumerate(values, start=offset + 1):
            line.append(QPointF(i, v))
        pen = QPen(qcolor(p.accent), 2.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        line.setPen(pen)

        base = QLineSeries(chart)
        base.append(QPointF(offset + 1, 0))
        base.append(QPointF(offset + len(values), 0))
        area = QAreaSeries(line, base)
        grad = QLinearGradient(QPointF(0, 0), QPointF(0, 1))
        grad.setCoordinateMode(QGradient.CoordinateMode.ObjectBoundingMode)
        top = qcolor(p.accent)
        top.setAlphaF(0.35)
        bottom = qcolor(p.accent)
        bottom.setAlphaF(0.0)
        grad.setColorAt(0.0, top)
        grad.setColorAt(1.0, bottom)
        area.setBrush(QBrush(grad))
        area.setPen(QPen(Qt.PenStyle.NoPen))
        chart.addSeries(area)
        chart.addSeries(line)

        ax = QValueAxis(chart)
        ax.setRange(offset + 1, max(offset + 2, offset + len(values)))
        ax.setLabelFormat("%d")
        ax.setTickCount(min(10, len(values)) if len(values) > 1 else 2)
        ax.setTitleText("Aufgabe Nr.")
        self._style_axis(ax, p, grid=False)
        ay = QValueAxis(chart)
        ay.setRange(0, 100)
        ay.setTickCount(6)
        ay.setLabelFormat("%d %%")
        self._style_axis(ay, p)
        chart.addAxis(ax, Qt.AlignmentFlag.AlignBottom)
        chart.addAxis(ay, Qt.AlignmentFlag.AlignLeft)
        for s in (area, line):
            s.attachAxis(ax)
            s.attachAxis(ay)
        self._swap_chart(self.line_view, chart, "_line_chart")

    def _swap_chart(self, view: QChartView, chart: QChart, attr: str) -> None:
        """Neues Diagramm setzen und Referenz halten (sonst räumt Python das Objekt weg)."""
        old = getattr(self, attr)
        view.setChart(chart)
        view.setBackgroundBrush(QBrush(Qt.GlobalColor.transparent))
        setattr(self, attr, chart)
        if old is not None:
            old.deleteLater()

    def _build_exam_list(self) -> None:
        while self.exam_lay.count():
            item = self.exam_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        exams = list(reversed(self.stats.recent_exams(8)))
        if not exams:
            self.exam_lay.addWidget(label("Noch keine Prüfung abgelegt.", "Faint"))
            return
        for e in exams:
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 12, 0, 12)
            lay.setSpacing(16)
            when = datetime.fromisoformat(e["t"]).strftime("%d.%m.%Y  %H:%M")
            lay.addWidget(label(when, "Mono"))
            topic_key = e.get("topic") or ""
            if topic_key in registry.keys():
                lay.addWidget(Badge(registry.get(topic_key).short, "neutral"))
            lay.addWidget(label(f"Schwierigkeit: {e.get('diff', '–').capitalize()}", "Muted"))
            m, s = divmod(int(e.get("s", 0)), 60)
            lay.addWidget(label(f"Dauer {m:02d}:{s:02d}", "Muted"))
            lay.addStretch()
            pct = e["score"] / e["total"] * 100 if e["total"] else 0
            lay.addWidget(label(f"{e['score']} / {e['total']}", "Mono"))
            lay.addWidget(Badge(f"{pct:.0f} %", "ok" if pct >= 60 else "bad"))
            wrapper = QWidget()
            w_lay = QVBoxLayout(wrapper)
            w_lay.setContentsMargins(0, 0, 0, 0)
            w_lay.setSpacing(0)
            w_lay.addWidget(row)
            w_lay.addWidget(divider())
            self.exam_lay.addWidget(wrapper)
