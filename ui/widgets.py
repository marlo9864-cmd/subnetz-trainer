"""Wiederverwendbare Widgets: Karte, Bit-Kästchen, Schalter, Schritt-Karten, Badges."""
from __future__ import annotations

from PySide6.QtCore import (
    QObject,
    Property,
    QEasingCurve,
    QParallelAnimationGroup,
    QPoint,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSequentialAnimationGroup,
    QSize,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QRegularExpressionValidator
from PySide6.QtCore import QRegularExpression
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from theme import MONO_FONT, Palette, qcolor, theme
from ui import icons


# ----------------------------------------------------------------------------
# Hilfsfunktionen
# ----------------------------------------------------------------------------

def repolish(widget: QWidget) -> None:
    """Stylesheet nach Änderung einer dynamischen Property neu anwenden."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def set_state(widget: QWidget, state: str | None) -> None:
    widget.setProperty("state", state or "")
    repolish(widget)


def make_button(text: str, variant: str = "default", icon_name: str | None = None) -> QPushButton:
    btn = QPushButton(text)
    btn.setProperty("variant", variant)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    if icon_name:
        _IconRefresher(btn, icon_name, variant)
    return btn


class _IconRefresher(QObject):
    """Hält das Icon eines Buttons beim Theme-Wechsel farblich aktuell.

    Als QObject-Kind des Buttons wird die Signalverbindung automatisch gelöst,
    wenn der Button gelöscht wird.
    """

    def __init__(self, btn: QPushButton, name: str, variant: str) -> None:
        super().__init__(btn)
        self.btn, self.name, self.variant = btn, name, variant
        btn.setIconSize(QSize(18, 18))
        self.apply(theme.palette)
        theme.changed.connect(self.apply)

    def apply(self, palette: Palette) -> None:
        color = palette.on_accent if self.variant == "primary" else (
            palette.danger if self.variant == "danger" else (
                palette.accent if self.variant == "chip" else palette.text_muted))
        self.btn.setIcon(icons.icon(self.name, color, 18))


def label(text: str = "", name: str | None = None, wrap: bool = False) -> QLabel:
    lbl = QLabel(text)
    if name:
        lbl.setObjectName(name)
    lbl.setWordWrap(wrap)
    if wrap:
        lbl.setTextFormat(Qt.TextFormat.RichText)
    return lbl


def divider() -> QFrame:
    line = QFrame()
    line.setObjectName("Divider")
    line.setFrameShape(QFrame.Shape.NoFrame)
    return line


def fade_in(widget: QWidget, duration: int = 260, offset: int = 12) -> None:
    """Blendet ein Widget sanft ein (Opacity + kleine Aufwärtsbewegung)."""
    from config import config

    if not config.animations:
        return
    if isinstance(widget, Card) and widget.has_shadow:
        widget.fade_in(duration, offset)
        return
    if widget.graphicsEffect() is not None:
        return  # ein anderer Effekt ist aktiv – nicht ersetzen (Qt würde ihn löschen)
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    fade = QPropertyAnimation(effect, b"opacity", widget)
    fade.setDuration(duration)
    fade.setStartValue(0.0)
    fade.setEndValue(1.0)
    fade.setEasingCurve(QEasingCurve.Type.OutCubic)

    start = widget.pos()
    move = QPropertyAnimation(widget, b"pos", widget)
    move.setDuration(duration)
    move.setStartValue(start + QPoint(0, offset))
    move.setEndValue(start)
    move.setEasingCurve(QEasingCurve.Type.OutCubic)

    group = QParallelAnimationGroup(widget)
    group.addAnimation(fade)
    group.addAnimation(move)

    def cleanup() -> None:
        widget.setGraphicsEffect(None)

    group.finished.connect(cleanup)
    group.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)


# ----------------------------------------------------------------------------
# Karte mit weichem Schatten und animierbarem Rahmen
# ----------------------------------------------------------------------------

class Card(QWidget):
    """Abgerundete Karte. Farben werden selbst gezeichnet, damit sie animierbar sind."""

    def __init__(self, parent: QWidget | None = None, padding: int = 24, radius: int = 16, shadow: bool = True) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._radius = radius
        self._bg = qcolor(theme.palette.card)
        self._border = qcolor(theme.palette.border)
        self._flash_anim: QSequentialAnimationGroup | None = None
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(padding, padding, padding, padding)
        self.body.setSpacing(16)
        self._shadow: QGraphicsDropShadowEffect | None = None
        self.has_shadow = shadow
        self._fading = False
        if shadow:
            self._install_shadow()
        theme.changed.connect(self._on_theme)

    def _install_shadow(self) -> None:
        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setBlurRadius(32)
        self._shadow.setOffset(0, 10)
        self._shadow.setColor(qcolor(theme.palette.shadow))
        self.setGraphicsEffect(self._shadow)

    def fade_in(self, duration: int = 260, offset: int = 12) -> None:
        """Einblenden trotz Schatten: Schatten kurz durch Opacity-Effekt ersetzen, danach neu setzen."""
        if self._fading:
            return
        self._fading = True
        self._shadow = None  # wird von setGraphicsEffect gelöscht
        effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        fade = QPropertyAnimation(effect, b"opacity", self)
        fade.setDuration(duration)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        start = self.pos()
        move = QPropertyAnimation(self, b"pos", self)
        move.setDuration(duration)
        move.setStartValue(start + QPoint(0, offset))
        move.setEndValue(start)
        move.setEasingCurve(QEasingCurve.Type.OutCubic)
        group = QParallelAnimationGroup(self)
        group.addAnimation(fade)
        group.addAnimation(move)

        def done() -> None:
            self._fading = False
            if self.has_shadow:
                self._install_shadow()
            else:
                self.setGraphicsEffect(None)

        group.finished.connect(done)
        group.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    # -- Properties für Animation
    def _get_bg(self) -> QColor:
        return self._bg

    def _set_bg(self, color: QColor) -> None:
        self._bg = QColor(color)
        self.update()

    def _get_border(self) -> QColor:
        return self._border

    def _set_border(self, color: QColor) -> None:
        self._border = QColor(color)
        self.update()

    bgColor = Property(QColor, _get_bg, _set_bg)
    borderColor = Property(QColor, _get_border, _set_border)

    def _on_theme(self, palette: Palette) -> None:
        self._bg = qcolor(palette.card)
        self._border = qcolor(palette.border)
        if self._shadow is not None and not self._fading:
            self._shadow.setColor(qcolor(palette.shadow))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)
        painter.fillPath(path, self._bg)
        pen = QPen(self._border, 1.5)
        painter.setPen(pen)
        painter.drawPath(path)

    def flash(self, ok: bool) -> None:
        """Kurzes Aufleuchten in Grün (richtig) oder Rot (falsch)."""
        from config import config

        palette = theme.palette
        target_border = qcolor(palette.success if ok else palette.danger)
        target_bg = qcolor(palette.success_soft if ok else palette.danger_soft)
        # weiche Mischung des Kartenhintergrunds mit der Signalfarbe
        base_bg = qcolor(palette.card)
        mixed = QColor(base_bg)
        a = target_bg.alphaF()
        mixed.setRedF(base_bg.redF() * (1 - a) + target_bg.redF() * a)
        mixed.setGreenF(base_bg.greenF() * (1 - a) + target_bg.greenF() * a)
        mixed.setBlueF(base_bg.blueF() * (1 - a) + target_bg.blueF() * a)

        if not config.animations:
            # ohne Animation nur den Rahmen färben (dauerhafter Hintergrund wäre zu schwer)
            self._set_border(target_border)
            return

        self._drop_flash_anim()

        def seq(prop: bytes, start: QColor, mid: QColor, end: QColor) -> QSequentialAnimationGroup:
            g = QSequentialAnimationGroup(self)
            a1 = QPropertyAnimation(self, prop)
            a1.setDuration(180)
            a1.setStartValue(start)
            a1.setEndValue(mid)
            a2 = QPropertyAnimation(self, prop)
            a2.setDuration(600)
            a2.setStartValue(mid)
            a2.setEndValue(end)
            a2.setEasingCurve(QEasingCurve.Type.InOutQuad)
            g.addAnimation(a1)
            g.addPause(500)
            g.addAnimation(a2)
            return g

        group = QParallelAnimationGroup(self)
        group.addAnimation(seq(b"borderColor", self._border, target_border, target_border))
        group.addAnimation(seq(b"bgColor", self._bg, mixed, base_bg))
        self._flash_anim = group  # type: ignore[assignment]
        # KeepWhenStopped: das Objekt bleibt gültig, bis wir es selbst freigeben
        group.start(QPropertyAnimation.DeletionPolicy.KeepWhenStopped)

    def _drop_flash_anim(self) -> None:
        """Laufende oder beendete Aufleucht-Animation stoppen und freigeben."""
        anim = self._flash_anim
        self._flash_anim = None
        if anim is not None:
            try:
                anim.stop()
                anim.deleteLater()
            except RuntimeError:  # C++-Objekt bereits weg
                pass

    def reset_colors(self) -> None:
        self._drop_flash_anim()
        self._on_theme(theme.palette)


# ----------------------------------------------------------------------------
# Bit-Darstellung
# ----------------------------------------------------------------------------

class BitWidget(QWidget):
    """32 Bit als farbige Kästchen: Netzbits in Akzentfarbe, Hostbits grau."""

    def __init__(self, parent: QWidget | None = None, box_w: int = 24, box_h: int = 30, show_decimal: bool = True) -> None:
        super().__init__(parent)
        self._value = 0
        self._prefix = 24
        self._box_w, self._box_h = box_w, box_h
        self._gap, self._octet_gap = 3, 14
        self._show_decimal = show_decimal
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        theme.changed.connect(self._on_theme)

    def _on_theme(self, _palette: Palette) -> None:
        self.update()

    def set_value(self, value: int, prefix: int) -> None:
        self._value, self._prefix = value & 0xFFFFFFFF, max(0, min(32, prefix))
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        w = 32 * self._box_w + 28 * self._gap + 3 * self._octet_gap
        h = self._box_h + (20 if self._show_decimal else 0)
        return QSize(w, h)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        # darf schmaler werden als die Wunschbreite – die Kästchen werden dann kleiner gezeichnet
        return QSize(320, self.sizeHint().height())

    def paintEvent(self, event) -> None:  # noqa: N802
        p = theme.palette
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        wanted = self.sizeHint().width()
        scale = min(1.0, max(0.3, (self.width() - 2) / wanted)) if wanted else 1.0
        box_w = self._box_w * scale
        box_h = self._box_h if scale > 0.85 else self._box_h * max(0.7, scale)
        gap = self._gap * scale
        octet_gap = self._octet_gap * scale
        total_w = 32 * box_w + 28 * gap + 3 * octet_gap
        x0 = (self.width() - total_w) / 2  # zentrieren
        font = QFont(MONO_FONT)
        font.setPixelSize(max(8, round(13 * scale)))
        font.setWeight(QFont.Weight.DemiBold)
        small = QFont(MONO_FONT)
        small.setPixelSize(max(8, round(12 * scale)))
        small.setWeight(QFont.Weight.Medium)

        accent = qcolor(p.accent)
        host = qcolor(p.hostbit)
        bits = f"{self._value:032b}"
        x = x0
        radius = 6 * scale
        for i, bit in enumerate(bits):
            is_net = i < self._prefix
            rect = QRectF(x, 0, box_w, box_h)
            path = QPainterPath()
            path.addRoundedRect(rect, radius, radius)
            painter.fillPath(path, accent if is_net else host)
            painter.setPen(QColor(p.on_accent) if is_net else qcolor(p.hostbit_text))
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, bit)
            x += box_w + gap
            if i % 8 == 7 and i < 31:
                x += octet_gap - gap

        if self._show_decimal:
            painter.setFont(small)
            painter.setPen(qcolor(p.text_muted))
            octet_w = 8 * box_w + 7 * gap
            for k in range(4):
                ox = x0 + k * (octet_w + octet_gap)
                value = (self._value >> (8 * (3 - k))) & 0xFF
                painter.drawText(QRectF(ox, box_h + 2, octet_w, 18), Qt.AlignmentFlag.AlignCenter, str(value))
        painter.end()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.update()


class BitRowWidget(QWidget):
    """Beschriftete Bit-Zeile für den Lösungsweg: Label links, Kästchen, Dezimalwert rechts."""

    def __init__(self, text: str, value: int, prefix: int, caption: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        lbl = label(text, "Faint")
        lbl.setFixedWidth(110)
        lay.addWidget(lbl)
        bits = BitWidget(box_w=18, box_h=24, show_decimal=False)
        bits.set_value(value, prefix)
        lay.addWidget(bits)
        cap = label(caption, "Mono")
        cap.setMinimumWidth(140)
        lay.addWidget(cap)
        lay.addStretch()


# ----------------------------------------------------------------------------
# Schalter (Toggle) – z. B. Dark/Light
# ----------------------------------------------------------------------------

class ToggleSwitch(QAbstractButton):
    def __init__(self, parent: QWidget | None = None, icon_on: str | None = None, icon_off: str | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pos = 1.0 if self.isChecked() else 0.0
        self._icon_on, self._icon_off = icon_on, icon_off
        self._anim = QPropertyAnimation(self, b"knobPos", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)
        self.setFixedSize(54, 30)
        theme.changed.connect(self._on_theme)

    def _on_theme(self, _palette: Palette) -> None:
        self.update()

    def _get_pos(self) -> float:
        return self._pos

    def _set_pos(self, value: float) -> None:
        self._pos = value
        self.update()

    knobPos = Property(float, _get_pos, _set_pos)

    def _animate(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def setChecked(self, checked: bool) -> None:  # noqa: N802
        super().setChecked(checked)
        self._pos = 1.0 if checked else 0.0
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(54, 30)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = theme.palette
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(0, 0, self.width(), self.height())
        on = qcolor(p.accent)
        off = qcolor(p.hostbit)
        track_color = QColor(off)
        track_color = QColor.fromRgbF(
            off.redF() + (on.redF() - off.redF()) * self._pos,
            off.greenF() + (on.greenF() - off.greenF()) * self._pos,
            off.blueF() + (on.blueF() - off.blueF()) * self._pos,
        )
        path = QPainterPath()
        path.addRoundedRect(track, 15, 15)
        painter.fillPath(path, track_color)
        d = self.height() - 6
        x = 3 + (self.width() - d - 6) * self._pos
        knob = QRectF(x, 3, d, d)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(knob)
        icon_name = self._icon_on if self._pos > 0.5 else self._icon_off
        if icon_name:
            px = icons.pixmap(icon_name, p.accent if self._pos > 0.5 else p.text_muted, 14, 2.4)
            painter.drawPixmap(int(knob.x() + (d - 14) / 2), int(knob.y() + (d - 14) / 2), px)
        painter.end()


# ----------------------------------------------------------------------------
# Aufklappbare Schritt-Karte (Lösungsweg)
# ----------------------------------------------------------------------------

class StepCard(Card):
    def __init__(self, number: int, title: str, html: str, bit_rows: list[tuple[str, int, int, str]], expanded: bool = False) -> None:
        super().__init__(padding=6, radius=12, shadow=False)
        self.body.setSpacing(0)
        self._expanded = expanded

        self.header = QPushButton()
        self.header.setObjectName("StepHeader")
        self.header.setCursor(Qt.CursorShape.PointingHandCursor)
        head_lay = QHBoxLayout(self.header)
        head_lay.setContentsMargins(8, 0, 10, 0)
        head_lay.setSpacing(12)
        num = QLabel(str(number))
        num.setObjectName("StepNumber")
        num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        head_lay.addWidget(num)
        ttl = QLabel(title)
        ttl.setStyleSheet("font-weight:600; font-size:14px; background:transparent;")
        head_lay.addWidget(ttl, 1)
        self.chevron = QLabel()
        head_lay.addWidget(self.chevron)
        self.body.addWidget(self.header)

        self.content = QWidget()
        c_lay = QVBoxLayout(self.content)
        c_lay.setContentsMargins(52, 4, 16, 14)
        c_lay.setSpacing(10)
        text = QLabel(html)
        text.setObjectName("StepBody")
        text.setWordWrap(True)
        text.setTextFormat(Qt.TextFormat.RichText)
        text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        c_lay.addWidget(text)
        for lbl, value, prefix, caption in bit_rows:
            c_lay.addWidget(BitRowWidget(lbl, value, prefix, caption))
        self.body.addWidget(self.content)
        self.content.setVisible(expanded)
        self.content.setMaximumHeight(16777215 if expanded else 0)

        self.header.clicked.connect(self.toggle)
        self._update_chevron(theme.palette)
        theme.changed.connect(self._update_chevron)

    def _update_chevron(self, palette: Palette) -> None:
        self.chevron.setPixmap(icons.pixmap("chevron_up" if self._expanded else "chevron_down", palette.text_muted, 18))

    def toggle(self) -> None:
        self.set_expanded(not self._expanded)

    def set_expanded(self, expanded: bool) -> None:
        from config import config

        if expanded == self._expanded:
            return
        self._expanded = expanded
        self._update_chevron(theme.palette)
        if not config.animations:
            self.content.setVisible(expanded)
            self.content.setMaximumHeight(16777215 if expanded else 0)
            return
        self.content.setVisible(True)
        full = self.content.sizeHint().height()
        anim = QPropertyAnimation(self.content, b"maximumHeight", self)
        anim.setDuration(220)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.setStartValue(0 if expanded else full)
        anim.setEndValue(full if expanded else 0)

        def done() -> None:
            if self._expanded:
                self.content.setMaximumHeight(16777215)
            else:
                self.content.setVisible(False)

        anim.finished.connect(done)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)


# ----------------------------------------------------------------------------
# Kleine Bausteine
# ----------------------------------------------------------------------------

class Badge(QLabel):
    def __init__(self, text: str = "", state: str = "") -> None:
        super().__init__(text)
        self.setObjectName("Badge")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setProperty("state", state)

    def set_state(self, state: str) -> None:
        set_state(self, state)


class KpiTile(Card):
    def __init__(self, caption: str, icon_name: str, value: str = "–") -> None:
        super().__init__(padding=20)
        self.body.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.icon_lbl = QLabel()
        top.addWidget(self.icon_lbl)
        cap = label(caption, "KpiLabel")
        top.addWidget(cap, 1)
        self.body.addLayout(top)
        self.value_lbl = label(value, "KpiValue")
        self.body.addWidget(self.value_lbl)
        self._icon_name = icon_name
        self._refresh_icon(theme.palette)
        theme.changed.connect(self._refresh_icon)

    def _refresh_icon(self, palette: Palette) -> None:
        self.icon_lbl.setPixmap(icons.pixmap(self._icon_name, palette.accent, 20))

    def set_value(self, text: str) -> None:
        self.value_lbl.setText(text)


class IPLineEdit(QLineEdit):
    """Eingabefeld für IPs, Masken, Präfixe und Zahlen (nur erlaubte Zeichen)."""

    def __init__(self, kind: str = "ip", placeholder: str = "") -> None:
        super().__init__()
        self.kind = kind
        self.setClearButtonEnabled(False)
        self.setMinimumWidth(220)
        # Validatoren je Feldtyp einmal anlegen und dauerhaft halten (Lebensdauer = Widget)
        self._validators: dict[str, QRegularExpressionValidator] = {}
        self.set_kind(kind, placeholder)

    def set_kind(self, kind: str, placeholder: str = "") -> None:
        from taskmodel import field_kind  # zentrale Feldtyp-Registrierung (wirft bei unbekanntem Typ)

        self.kind = kind
        self.setPlaceholderText(placeholder)
        if kind not in self._validators:
            self._validators[kind] = QRegularExpressionValidator(QRegularExpression(field_kind(kind).pattern), self)
        self.setValidator(self._validators[kind])


class Segmented(QWidget):
    """Umschalter mit mehreren Segmenten (z. B. Thema: Subnetting | Zahlensysteme).

    options: (Schlüssel, Beschriftung) oder (Schlüssel, Beschriftung, Icon-Name).
    """

    changed = Signal(str)

    def __init__(self, options: list[tuple], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Segmented")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        self._icons: dict[str, str] = {}
        for option in options:
            key, text = option[0], option[1]
            btn = QPushButton(text)
            btn.setObjectName("SegmentButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("key", key)
            btn.setIconSize(QSize(16, 16))
            if len(option) > 2 and option[2]:
                self._icons[key] = option[2]
            self.group.addButton(btn)
            lay.addWidget(btn)
            self.buttons[key] = btn
        self.group.buttonClicked.connect(lambda b: self.changed.emit(b.property("key")))
        self.group.buttonToggled.connect(lambda _b, _c: self._refresh_icons(theme.palette))
        if options:
            next(iter(self.buttons.values())).setChecked(True)
        self._refresh_icons(theme.palette)
        theme.changed.connect(self._refresh_icons)

    def _refresh_icons(self, palette: Palette) -> None:
        for key, name in self._icons.items():
            btn = self.buttons[key]
            btn.setIcon(icons.icon(name, palette.accent if btn.isChecked() else palette.text_muted, 16))

    def current(self) -> str:
        btn = self.group.checkedButton()
        return btn.property("key") if btn else ""

    def set_current(self, key: str) -> None:
        """Auswahl setzen, ohne `changed` auszulösen."""
        btn = self.buttons.get(key)
        if btn is not None and not btn.isChecked():
            btn.setChecked(True)


class ResponsiveTiles(QWidget):
    """Kacheln in gleich breiten Spalten; die Spaltenzahl passt sich der verfügbaren Breite an."""

    def __init__(self, tiles: list[QWidget], min_tile_width: int = 190, spacing: int = 20, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.tiles = list(tiles)
        self.min_tile_width = min_tile_width
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(spacing)
        self.grid.setVerticalSpacing(spacing)
        self._cols = 0
        self._relayout(len(self.tiles))

    def _relayout(self, cols: int) -> None:
        cols = max(1, min(cols, len(self.tiles)))
        if cols == self._cols:
            return
        for tile in self.tiles:
            self.grid.removeWidget(tile)
        for c in range(max(self._cols, cols)):
            self.grid.setColumnStretch(c, 1 if c < cols else 0)
        for i, tile in enumerate(self.tiles):
            self.grid.addWidget(tile, i // cols, i % cols)
        self._cols = cols

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.min_tile_width, 0)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        spacing = self.grid.horizontalSpacing()
        cols = (self.width() + spacing) // (self.min_tile_width + spacing)
        self._relayout(int(cols))


class IconLabel(QLabel):
    """Ein Icon, das beim Theme-Wechsel neu eingefärbt wird."""

    def __init__(self, name: str, size: int = 18, color_key: str = "text_muted") -> None:
        super().__init__()
        self._name, self._size, self._key = name, size, color_key
        self._refresh(theme.palette)
        theme.changed.connect(self._refresh)

    def _refresh(self, palette: Palette) -> None:
        self.setPixmap(icons.pixmap(self._name, getattr(palette, self._key), self._size))
