"""Farb-Token, Schriften und Laden des Stylesheets (Dark/Light)."""
from __future__ import annotations

from dataclasses import dataclass, asdict

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication

from resources import resource_path


@dataclass(frozen=True)
class Palette:
    bg: str
    sidebar: str
    card: str
    card_hover: str
    input: str
    border: str
    text: str
    text_muted: str
    text_faint: str
    accent: str
    accent_hover: str
    accent_soft: str
    success: str
    success_soft: str
    danger: str
    danger_soft: str
    warning: str
    hostbit: str
    hostbit_text: str
    shadow: str
    on_accent: str = "#FFFFFF"
    is_dark: bool = True


DARK = Palette(
    bg="#15171C",
    sidebar="#1A1D23",
    card="#1F232B",
    card_hover="#252A33",
    input="#181B21",
    border="#2C323C",
    text="#ECEEF2",
    text_muted="#9AA3B2",
    text_faint="#6B7484",
    accent="#7C5CFF",
    accent_hover="#8F73FF",
    accent_soft="rgba(124, 92, 255, 0.16)",
    success="#34D399",
    success_soft="rgba(52, 211, 153, 0.16)",
    danger="#F87171",
    danger_soft="rgba(248, 113, 113, 0.16)",
    warning="#FBBF24",
    hostbit="#3A414D",
    hostbit_text="#B4BCC9",
    shadow="rgba(0, 0, 0, 0.38)",
    is_dark=True,
)

LIGHT = Palette(
    bg="#F3F4F7",
    sidebar="#FFFFFF",
    card="#FFFFFF",
    card_hover="#F8F9FB",
    input="#F3F4F7",
    border="#E3E6EC",
    text="#1B1F27",
    text_muted="#5B6474",
    text_faint="#6B7385",
    accent="#6A4CF5",
    accent_hover="#7B60FF",
    accent_soft="rgba(106, 76, 245, 0.13)",
    success="#15803D",
    success_soft="rgba(21, 128, 61, 0.13)",
    danger="#DC2626",
    danger_soft="rgba(220, 38, 38, 0.13)",
    warning="#B45309",
    hostbit="#D5DAE3",
    hostbit_text="#4B5565",
    shadow="rgba(25, 35, 60, 0.12)",
    is_dark=False,
)

UI_FONT = "Inter"
MONO_FONT = "JetBrains Mono"


def qcolor(value: str) -> QColor:
    """Wandelt einen Token-String (#hex oder rgba(...)) in QColor um."""
    value = value.strip()
    if value.startswith("rgba"):
        inner = value[value.index("(") + 1 : value.rindex(")")]
        r, g, b, a = [p.strip() for p in inner.split(",")]
        c = QColor(int(r), int(g), int(b))
        c.setAlphaF(float(a))
        return c
    return QColor(value)


def load_fonts() -> None:
    """Registriert die mitgelieferten Schriftdateien in Qt."""
    files = [
        "Inter-Regular.ttf",
        "Inter-Medium.ttf",
        "Inter-SemiBold.ttf",
        "Inter-Bold.ttf",
        "JetBrainsMono-Regular.ttf",
        "JetBrainsMono-Medium.ttf",
        "JetBrainsMono-Bold.ttf",
    ]
    for name in files:
        QFontDatabase.addApplicationFont(resource_path("assets", "fonts", name))


def ui_font(size: float = 14, weight: int = QFont.Weight.Normal) -> QFont:
    f = QFont(UI_FONT)
    f.setPointSizeF(size * 0.75)  # px -> pt (bei 96 dpi), Qt skaliert High-DPI selbst
    f.setWeight(weight)
    return f


def mono_font(size: float = 14, weight: int = QFont.Weight.Medium) -> QFont:
    f = QFont(MONO_FONT)
    f.setPointSizeF(size * 0.75)
    f.setWeight(weight)
    return f


class ThemeManager(QObject):
    """Verwaltet das aktuelle Theme und verteilt Änderungen an alle Widgets."""

    changed = Signal(object)  # Palette

    def __init__(self) -> None:
        super().__init__()
        self._palette: Palette = DARK
        self._template: str | None = None

    @property
    def palette(self) -> Palette:
        return self._palette

    @property
    def is_dark(self) -> bool:
        return self._palette.is_dark

    def _load_template(self) -> str:
        if self._template is None:
            with open(resource_path("styles", "theme.qss"), encoding="utf-8") as fh:
                self._template = fh.read()
        return self._template

    def build_stylesheet(self, palette: Palette) -> str:
        qss = self._load_template()
        # Laengere Token zuerst ersetzen, damit "@text" nicht "@text_muted" zerstoert
        for key, value in sorted(asdict(palette).items(), key=lambda kv: -len(kv[0])):
            if isinstance(value, str):
                qss = qss.replace("@" + key, value)
        qss = qss.replace("@ui_font", UI_FONT).replace("@mono_font", MONO_FONT)
        for token, path in self._icon_files(palette).items():
            qss = qss.replace(token, path)
        return qss

    def _icon_files(self, palette: Palette) -> dict[str, str]:
        """Erzeugt kleine, eingefaerbte SVG-Dateien fuer QSS-Bilder (Pfeile, Haken)."""
        import os
        import tempfile

        folder = os.path.join(tempfile.gettempdir(), "subnetz-trainer-icons")
        os.makedirs(folder, exist_ok=True)
        suffix = "dark" if palette.is_dark else "light"
        stroke = palette.text_muted
        svgs = {
            "@spin_up": (
                f"spin_up_{suffix}.svg",
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
                f'stroke="{stroke}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">'
                f'<path d="m6 15 6-6 6 6"/></svg>',
            ),
            "@spin_down": (
                f"spin_down_{suffix}.svg",
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
                f'stroke="{stroke}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">'
                f'<path d="m6 9 6 6 6-6"/></svg>',
            ),
            "@check_icon": (
                "check.svg",
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
                f'stroke="{palette.on_accent}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round">'
                '<path d="M20 6 9 17l-5-5"/></svg>',
            ),
            "@dash_icon": (
                f"dash_{suffix}.svg",
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
                f'stroke="{palette.accent}" stroke-width="3.5" stroke-linecap="round">'
                '<path d="M6 12h12"/></svg>',
            ),
        }
        result: dict[str, str] = {}
        for token, (name, content) in svgs.items():
            path = os.path.join(folder, name)
            try:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(content)
            except OSError:
                pass
            result[token] = path.replace("\\", "/")
        return result

    def apply(self, dark: bool) -> None:
        self._palette = DARK if dark else LIGHT
        app = QGuiApplication.instance()
        if app is not None:
            app.setStyleSheet(self.build_stylesheet(self._palette))
        self.changed.emit(self._palette)

    def toggle(self) -> None:
        self.apply(not self.is_dark)


theme = ThemeManager()
