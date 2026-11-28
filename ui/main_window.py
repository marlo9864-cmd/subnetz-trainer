"""Hauptfenster: Seitenleiste links, Theme-Schalter oben rechts, Seiten als Stapel."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from config import config
from resources import APP_NAME
from stats import Stats
from theme import theme
from ui.pages.cheatsheet import CheatSheetPage
from ui.pages.exam import ExamPage
from ui.pages.practice import PracticePage
from ui.pages.settings import SettingsPage
from ui.pages.statistics import StatisticsPage
from ui.sidebar import Sidebar
from ui.widgets import ToggleSwitch


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1080, 700)
        self.resize(1320, 840)

        self.stats = Stats()

        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.sidebar = Sidebar()
        lay.addWidget(self.sidebar)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        topbar = QHBoxLayout()
        topbar.setContentsMargins(32, 18, 32, 0)
        topbar.addStretch()
        self.theme_toggle = ToggleSwitch(icon_on="moon", icon_off="sun")
        self.theme_toggle.setToolTip("Dunkel/Hell umschalten (Strg + D)")
        self.theme_toggle.setChecked(config.dark)
        self.theme_toggle.toggled.connect(self._toggle_theme)
        topbar.addWidget(self.theme_toggle)
        right.addLayout(topbar)

        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        lay.addLayout(right, 1)

        # Seiten
        self.practice = PracticePage(self.stats)
        self.exam = ExamPage(self.stats)
        self.cheatsheet = CheatSheetPage(self.stats)
        self.statistics = StatisticsPage(self.stats)
        self.settings = SettingsPage(self.stats)
        self.pages = [self.practice, self.exam, self.cheatsheet, self.statistics, self.settings]
        for page in self.pages:
            self.stack.addWidget(page)

        # Verknüpfungen
        self.sidebar.navigate.connect(self.show_page)
        self.practice.prefix_changed.connect(self.cheatsheet.set_current_prefix)
        self.practice.topic_changed.connect(lambda key: self.cheatsheet.set_topic(key, remember=False))
        self.exam.go_practice.connect(lambda: self.show_page(0))
        self.statistics.practice_requested.connect(self._practice_from_statistics)
        self.settings.stats_reset.connect(self.statistics.refresh)
        self.settings.stats_reset.connect(self.practice.refresh_badges)
        theme.changed.connect(self._sync_toggle)

        for i in range(5):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, activated=lambda i=i: self.show_page(i))
        QShortcut(QKeySequence("Ctrl+D"), self, activated=self.theme_toggle.toggle)

        self.cheatsheet.set_current_prefix(self.practice.task.cheatsheet_prefix if self.practice.task else 24)
        self.show_page(0)

    def _practice_from_statistics(self, topic: str) -> None:
        """„Üben“ bzw. „Schwächen üben“ auf der Statistikseite: Fokus ist gesetzt -> zur Übungsseite."""
        self.cheatsheet.set_topic(topic, remember=False)
        self.show_page(0)

    def show_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.sidebar.set_current(index)
        self.pages[index].on_show()

    def _toggle_theme(self, dark: bool) -> None:
        if dark != theme.is_dark:
            config.dark = dark
            theme.apply(dark)

    def _sync_toggle(self, palette) -> None:
        if self.theme_toggle.isChecked() != palette.is_dark:
            self.theme_toggle.blockSignals(True)
            self.theme_toggle.setChecked(palette.is_dark)
            self.theme_toggle.blockSignals(False)
