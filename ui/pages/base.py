"""Gemeinsame Seitenbasis: scrollbarer Inhalt mit Titelzeile, maximale Breite zentriert."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

MAX_CONTENT_WIDTH = 1100


class BasePage(QWidget):
    def __init__(self, title: str, subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(self.scroll)

        host = QWidget()
        host.setObjectName("PageContent")
        host_lay = QHBoxLayout(host)
        host_lay.setContentsMargins(32, 8, 32, 32)
        host_lay.addStretch(1)
        self.content = QWidget()
        self.content.setObjectName("PageContent")
        self.content.setMaximumWidth(MAX_CONTENT_WIDTH)
        self.content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        host_lay.addWidget(self.content, 10)
        host_lay.addStretch(1)
        self.scroll.setWidget(host)

        self.layout_ = QVBoxLayout(self.content)
        self.layout_.setContentsMargins(0, 0, 0, 0)
        self.layout_.setSpacing(20)

        # Kopf als Raster: Titel links, Bedienelemente rechts daneben, Untertitel darunter in voller Breite
        # (so wird der Untertitel bei schmalen Fenstern nicht in eine schmale Spalte gequetscht)
        head = QGridLayout()
        head.setHorizontalSpacing(16)
        head.setVerticalSpacing(4)
        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("PageTitle")
        head.addWidget(self.title_lbl, 0, 0, Qt.AlignmentFlag.AlignVCenter)
        self.header_row = QHBoxLayout()
        self.header_row.setSpacing(8)
        head.addLayout(self.header_row, 0, 1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.subtitle_lbl = QLabel(subtitle)
        self.subtitle_lbl.setObjectName("PageSubtitle")
        self.subtitle_lbl.setWordWrap(True)
        self.subtitle_lbl.setVisible(bool(subtitle))
        head.addWidget(self.subtitle_lbl, 1, 0, 1, 2)
        head.setColumnStretch(0, 1)
        self.layout_.addLayout(head)

    def add(self, widget: QWidget, stretch: int = 0) -> None:
        self.layout_.addWidget(widget, stretch)

    def add_layout(self, layout) -> None:
        self.layout_.addLayout(layout)

    def add_stretch(self) -> None:
        self.layout_.addStretch()

    def on_show(self) -> None:
        """Wird aufgerufen, wenn die Seite angezeigt wird (zum Aktualisieren)."""
