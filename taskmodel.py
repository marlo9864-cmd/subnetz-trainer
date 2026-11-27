"""Datenmodell für Aufgaben, Felder und Lösungswege – gemeinsam für alle Themen.

Liegt außerhalb des Pakets ``topics``, damit generator.py und solver.py es importieren
können, ohne die Themen-Registry zu laden (keine Import-Zyklen).

Feldtypen (``Field.kind``) werden hier zentral registriert: Eingabe-Regex, Beispielwerte
für Platzhalter und die Normalisierung der Antwort. Ein neues Thema mit eigenem Feldtyp
ruft einmal :func:`register_field_kind` auf – Eingabefeld, Platzhalter und Antwortprüfung
kennen den Typ danach automatisch.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

Normalizer = Callable[[str, bool], "str | None"]  # (Eingabe, strict) -> kanonische Antwort oder None


@dataclass
class FieldKind:
    pattern: str                      # Regex für erlaubte Zeichen während der Eingabe
    placeholders: list[str]           # Beispielwerte (es wird nie der gewählt, der die Lösung ist)
    normalize: Normalizer | None = None


FIELD_KINDS: dict[str, FieldKind] = {}


def register_field_kind(kind: str, pattern: str, placeholders: list[str], normalize: Normalizer | None = None) -> None:
    """Feldtyp anmelden bzw. ergänzen (ein späterer Aufruf darf den Normalisierer nachreichen)."""
    existing = FIELD_KINDS.get(kind)
    if existing is None:
        FIELD_KINDS[kind] = FieldKind(pattern, list(placeholders), normalize)
    else:
        existing.pattern = pattern or existing.pattern
        existing.placeholders = list(placeholders) or existing.placeholders
        existing.normalize = normalize or existing.normalize


def field_kind(kind: str) -> FieldKind:
    try:
        return FIELD_KINDS[kind]
    except KeyError:
        raise ValueError(
            f"Unbekannter Feldtyp {kind!r}. Bekannt: {', '.join(sorted(FIELD_KINDS))}. "
            f"Neue Typen mit taskmodel.register_field_kind() anmelden."
        ) from None


def normalize_input(kind: str, text: str, strict: bool = False) -> str | None:
    fk = field_kind(kind)
    if fk.normalize is None:
        raise ValueError(f"Für Feldtyp {kind!r} ist keine Antwortprüfung registriert.")
    return fk.normalize(text, strict)


def placeholder_for(kind: str, expected: str) -> str:
    for candidate in field_kind(kind).placeholders:
        if candidate != expected:
            return f"z. B. {candidate}"
    return ""


# Standard-Feldtypen (Normalisierer werden von solver.py bzw. topics/zahlensysteme.py nachgereicht)
register_field_kind("ip", r"^[0-9./ ]{0,18}$", ["192.168.1.0", "10.0.0.1", "172.16.4.255"])
register_field_kind("mask", r"^[0-9./ ]{0,18}$", ["255.255.255.0", "255.255.0.0"])
register_field_kind("cidr", r"^/?[0-9]{0,2}$", ["24", "16"])
register_field_kind("int", r"^[0-9. ]{0,14}$", ["254", "62"])  # bis "4.294.967.296"
register_field_kind("bool", r"^.{0,8}$", [""])
# Auswahl aus Field.choices (z. B. Adresstyp); Schlüssel klein, ohne Leerraum. Muss wie „bool“ das einzige Feld sein.
register_field_kind("choice", r"^.{0,40}$", [""], lambda text, strict=False: text.strip().lower() or None)
register_field_kind("bin", r"^[01bB ._]{0,40}$", ["1010", "11001"])            # auch "0b1010", "1011 0110"
register_field_kind("hex", r"^[0-9a-fA-FxX$#hH ]{0,12}$", ["3F", "A0"])        # auch "0xB6", "B6h", "$B6"
register_field_kind("ipbin", r"^[01. ]{0,40}$", ["11000000.10101000.00000001.00000001",
                                                  "00001010.00000000.00000000.00000001"])


@dataclass
class Field:
    """Ein Eingabefeld der Aufgabe."""

    key: str
    label: str
    placeholder: str
    kind: str  # registrierter Feldtyp, z. B. 'ip', 'int', 'mask', 'cidr', 'bool', 'bin', 'hex', 'ipbin'
    expected: str
    strict: bool = False  # Maske: Präfix-Schreibweise ("/24") NICHT als Antwort zulassen
    # nur kind == 'bool': Auswahlknöpfe als (Wert, Beschriftung); Standard Ja/Nein
    choices: list[tuple[str, str]] = field(default_factory=lambda: [("ja", "Ja"), ("nein", "Nein")])


@dataclass(kw_only=True)
class Task:
    """Eine Aufgabe. ``topic`` und ``kind_label`` setzt die Registry nach ``Topic.make()`` automatisch."""

    kind: str
    difficulty: str
    title: str
    question: str
    display: str  # große Anzeige, z. B. "192.168.10.77 /26" oder "1011 0110"
    fields: list[Field]
    hint: str
    given: list[tuple[str, str]] = field(default_factory=list)  # weitere Angaben (Beschriftung, Wert)
    topic: str = ""
    kind_label: str = ""  # Anzeigename des Aufgabentyps (sonst aus der Registry)
    # Unterkategorie (Schlüssel aus Topic.variants[kind]); "" = Typ ohne Unterkategorien.
    # Themen setzen sie auch ungefragt (Einordnung für Statistik und „Nur diesen Typ üben“).
    variant: str = ""
    # Anzeigename der Unterkategorie – setzt die Registry NUR, wenn sie ausdrücklich gewählt war
    # (sonst könnte das Typ-Badge die Lösung verraten, z. B. beim IPv6-Adresstyp)
    variant_label: str = ""
    # ---- optionale Zahlenwerte, die Themen frei nutzen dürfen (Subnetting: IP + Präfix)
    ip: int = 0
    prefix: int = 0
    ip2: int | None = None
    hosts_needed: int | None = None
    subnet_count: int | None = None
    subnet_index: int | None = None
    show_bits: bool = False  # 32-Bit-Darstellung von ip mit Netz-/Hostbits (prefix) anzeigen?
    # weitere Angaben eines Themas (z. B. VLSM-Bedarf). Nur JSON-taugliche Werte: str, int < 2^53, bool,
    # Listen (keine Tupel) und dicts mit Text-Schlüsseln – sonst ergibt der Weg über die Brücke etwas anderes
    data: dict = field(default_factory=dict)

    @property
    def kind_title(self) -> str:
        if self.kind_label:
            return self.kind_label
        from topics import registry  # spät importieren (Registry lädt die Themen)

        return registry.kind_title(self.kind)

    @property
    def badge_text(self) -> str:
        """Text des Typ-Badges: Typ, bei gewählter Unterkategorie mit deren Namen."""
        return f"{self.kind_title} · {self.variant_label}" if self.variant_label else self.kind_title

    @property
    def cheatsheet_prefix(self) -> int:
        """Präfix, den der Subnetting-Spickzettel hervorheben darf (−1 = keiner)."""
        if self.topic != "subnetting":
            return -1
        from topics import registry

        return -1 if self.kind in registry.get("subnetting").prefix_answer_kinds else self.prefix


@dataclass
class BitRow:
    """Eine Zeile Bit-Kästchen im Lösungsweg (32 Bit, Netz-/Hostanteil gefärbt)."""

    label: str
    value: int
    prefix: int
    mode: str = "ip"  # 'ip' (Netz/Host färben), 'mask', 'result'
    caption: str = ""  # z. B. die dezimale Schreibweise


@dataclass
class Step:
    title: str
    text: str  # HTML-Teilmenge (b, br, span, sup, sub)
    bits: list[BitRow] = field(default_factory=list)


@dataclass
class Solution:
    answers: dict[str, str]
    summary: str
    steps: list[Step]


def mono(text: str) -> str:
    """Zahl/Adresse im Lösungsweg in Monospace hervorheben."""
    return f"<span style=\"font-family:'JetBrains Mono'; font-size:15px; font-weight:600;\">{text}</span>"
