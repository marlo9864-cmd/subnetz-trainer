"""Seitenleiste mit Logo und Navigation."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from resources import APP_VERSION
from theme import Palette, theme
from ui import icons

NAV_ITEMS: list[tuple[str, str]] = [
    ("Üben", "uebung"),
    ("Prüfungsmodus", "pruefung"),
    ("Spickzettel", "spickzettel"),
    ("Statistik", "statistik"),
    ("Einstellungen", "einstellungen"),
]


class Sidebar(QWidget):
    navigate = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(232)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 24, 16, 20)
        lay.setSpacing(6)

        # Logo
        brand = QHBoxLayout()
        brand.setSpacing(12)
        brand.setContentsMargins(8, 0, 0, 0)
        self.logo = QLabel()
        brand.addWidget(self.logo)
        text_col = QVBoxLayout()
        text_col.setSpacing(0)
        title = QLabel("Subnetz-Trainer")
        title.setObjectName("Brand")
        sub = QLabel("Netzwerk-Grundlagen")
        sub.setObjectName("BrandSub")
        text_col.addWidget(title)
        text_col.addWidget(sub)
        brand.addLayout(text_col)
        brand.addStretch()
        lay.addLayout(brand)
        lay.addSpacing(26)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: list[QPushButton] = []
        for index, (text, icon_name) in enumerate(NAV_ITEMS):
            btn = QPushButton("  " + text)
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setIconSize(QSize(20, 20))
            btn.setProperty("icon_name", icon_name)
            btn.toggled.connect(lambda _c, b=btn: self._refresh_icon(b, theme.palette))
            self.group.addButton(btn, index)
            lay.addWidget(btn)
            self.buttons.append(btn)
        self.group.idClicked.connect(self.navigate.emit)
        lay.addStretch()

        hint = QLabel("Enter = prüfen · H = Hinweis\nTab = nächstes Feld")
        hint.setObjectName("SidebarFooter")
        hint.setContentsMargins(8, 0, 0, 6)
        lay.addWidget(hint)
        version = QLabel(f"Version {APP_VERSION}")
        version.setObjectName("SidebarFooter")
        version.setContentsMargins(8, 0, 0, 0)
        lay.addWidget(version)

        self.buttons[0].setChecked(True)
        self._refresh(theme.palette)
        theme.changed.connect(self._refresh)

    def _refresh_icon(self, btn: QPushButton, palette: Palette) -> None:
        color = palette.accent if btn.isChecked() else palette.text_muted
        btn.setIcon(icons.icon(btn.property("icon_name"), color, 20))

    def _refresh(self, palette: Palette) -> None:
        self.logo.setPixmap(icons.pixmap("logo", palette.accent, 30, 2.2))
        for btn in self.buttons:
            self._refresh_icon(btn, palette)

    def set_current(self, index: int) -> None:
        self.buttons[index].setChecked(True)
