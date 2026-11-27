"""Thema „Zahlensysteme“: Binär, Dezimal, Hexadezimal, Oktal und IPv4-Oktette ineinander umrechnen.

Die Umrechnung ist Schritt für Schritt nachvollziehbar programmiert (Zweierpotenzen,
Division mit Rest, Vierer- bzw. Dreiergruppen). Pythons eingebaute Umwandlung (int(), format())
dient ausschließlich der Kontrolle in :meth:`ZahlensystemeTopic.verify`.
"""
from __future__ import annotations

import random

from taskmodel import register_field_kind
from topics.base import Field, Solution, Step, Task, Topic, mono, placeholder_for

HEX_DIGITS = "0123456789ABCDEF"

# Zahlenbereiche je Schwierigkeit (Dezimalwert)
RANGES: dict[str, tuple[int, int]] = {
    "leicht": (1, 255),       # 8 Bit, 2 Hex-Ziffern
    "mittel": (256, 4095),    # bis 12 Bit, 3 Hex-Ziffern
    "schwer": (4096, 65535),  # bis 16 Bit, 4 Hex-Ziffern
}

# Oktettwerte, die sich für den Einstieg gut umrechnen lassen
EASY_OCTETS = [0, 1, 2, 4, 8, 10, 16, 32, 64, 100, 128, 192, 200, 224, 240, 248, 252, 254, 255]

BASE_NAMES = {2: "Binär · Basis 2", 8: "Oktal · Basis 8", 10: "Dezimal · Basis 10", 16: "Hexadezimal · Basis 16"}


# ----------------------------------------------------------------------------
# Nachvollziehbare Umrechnungen (ohne int()/format() – die sind nur zur Kontrolle da)
# ----------------------------------------------------------------------------

def to_bin(n: int) -> str:
    """Dezimal -> Binär über fortlaufende Division durch 2 (ohne führende Nullen)."""
    if n == 0:
        return "0"
    bits = ""
    while n > 0:
        bits = str(n % 2) + bits
        n //= 2
    return bits


def to_hex(n: int) -> str:
    """Dezimal -> Hexadezimal über fortlaufende Division durch 16."""
    if n == 0:
        return "0"
    digits = ""
    while n > 0:
        digits = HEX_DIGITS[n % 16] + digits
        n //= 16
    return digits


def to_oct(n: int) -> str:
    """Dezimal -> Oktal über fortlaufende Division durch 8."""
    if n == 0:
        return "0"
    digits = ""
    while n > 0:
        digits = str(n % 8) + digits
        n //= 8
    return digits


def oct_to_int(text: str) -> int:
    value = 0
    for ch in text:
        value = value * 8 + int(ch)
    return value


def bin_to_int(bits: str) -> int:
    value = 0
    for bit in bits:
        value = value * 2 + (1 if bit == "1" else 0)
    return value


def hex_to_int(text: str) -> int:
    value = 0
    for ch in text.upper():
        value = value * 16 + HEX_DIGITS.index(ch)
    return value


def group_bits(bits: str, size: int = 4) -> str:
    """'10110110' -> '1011 0110'; links auf volle Gruppen mit Nullen ergänzen."""
    width = -(-len(bits) // size) * size
    bits = bits.zfill(width)
    return " ".join(bits[i:i + size] for i in range(0, len(bits), size))


def padded_bits(bits: str, size: int = 4) -> str:
    """'110' -> '0110' (auf volle Gruppen aufgefüllt, ohne Leerzeichen)."""
    return group_bits(bits, size).replace(" ", "")


def padding_note(bits: str, size: int = 4) -> str:
    """'(links 2 Nullen ergänzt)' oder '' wenn nichts aufgefüllt wurde."""
    n = len(padded_bits(bits, size)) - len(bits)
    if n == 0:
        return ""
    return f" (links {'eine Null' if n == 1 else f'{n} Nullen'} ergänzt – führende Nullen ändern den Wert nicht)"


def sum_eq(bits: str) -> str:
    """'1011' -> '8 + 2 + 1 = 11', '1000' -> '8' (keine Tautologie '8 = 8')."""
    value = bin_to_int(bits)
    text = bit_sum_text(bits)
    return text if text == str(value) else f"{text} = {value}"


def octets_of(ip: int) -> list[int]:
    return [(ip >> shift) & 0xFF for shift in (24, 16, 8, 0)]


def dotted(ip: int) -> str:
    return ".".join(str(o) for o in octets_of(ip))


def dotted_bin(ip: int) -> str:
    return ".".join(to_bin(o).zfill(8) for o in octets_of(ip))


def powers_desc(n: int) -> list[int]:
    """Zweierpotenzen von der größten ≤ n bis 1 (mindestens [1])."""
    p = 1
    while p * 2 <= n:
        p *= 2
    result = []
    while p >= 1:
        result.append(p)
        p //= 2
    return result


def bit_sum_text(bits: str) -> str:
    """'1011' -> '8 + 2 + 1' (Stellenwerte der Einsen)."""
    parts = [str(2 ** (len(bits) - 1 - i)) for i, b in enumerate(bits) if b == "1"]
    return " + ".join(parts) if parts else "0"


def sub(text: str, base: int) -> str:
    """Zahl mit tiefgestellter Basis, z. B. 182₁₀."""
    return f"{text}<sub>{base}</sub>"


# ----------------------------------------------------------------------------
# Antwort-Normalisierung für die Feldtypen dieses Themas
# ----------------------------------------------------------------------------

def normalize_bin(text: str) -> str | None:
    t = text.strip().lower().replace(" ", "").replace(".", "").replace("_", "")
    if t.startswith("0b"):
        t = t[2:]
    if not t or any(c not in "01" for c in t):
        return None
    return to_bin(bin_to_int(t))


def normalize_hex(text: str) -> str | None:
    t = text.strip().upper().replace(" ", "")
    if t.startswith("0X"):
        t = t[2:]
    elif t.startswith(("$", "#")):
        t = t[1:]
    if t.endswith("H") and len(t) > 1:
        t = t[:-1]
    if not t or any(c not in HEX_DIGITS for c in t):
        return None
    return to_hex(hex_to_int(t))


def normalize_oct(text: str) -> str | None:
    """Oktalzahl, auch als „0o755“ oder mit führender Null „0755“ -> „755“."""
    t = text.strip().lower().replace(" ", "")
    if t.startswith("0o"):
        t = t[2:]
    if not t or any(c not in "01234567" for c in t):
        return None
    return to_oct(oct_to_int(t))


def normalize_ipbin(text: str) -> str | None:
    t = text.strip().replace(" ", "")
    if "." in t:
        parts = t.split(".")
    else:
        if len(t) != 32:
            return None
        parts = [t[i:i + 8] for i in range(0, 32, 8)]
    if len(parts) != 4:
        return None
    result = []
    for part in parts:
        if not part or len(part) > 8 or any(c not in "01" for c in part):
            return None
        result.append(part.zfill(8))
    return ".".join(result)


# ----------------------------------------------------------------------------
# Thema
# ----------------------------------------------------------------------------

class ZahlensystemeTopic(Topic):
    key = "zahlensysteme"
    title = "Zahlensysteme"
    short = "Zahlensysteme"
    subtitle = "Binär, Dezimal, Hexadezimal und Oktal sicher ineinander umrechnen."
    icon = "keyboard"
    kinds = {
        "dez_bin": ("Dezimal → Binär", "Zahl in Zweierpotenzen zerlegen"),
        "bin_dez": ("Binär → Dezimal", "Stellenwerte der Einsen addieren"),
        "dez_hex": ("Dezimal → Hex", "Wiederholt durch 16 teilen"),
        "hex_dez": ("Hex → Dezimal", "Stellenwerte 1, 16, 256, 4096"),
        "bin_hex": ("Binär → Hex", "Vierergruppen (Nibbles)"),
        "hex_bin": ("Hex → Binär", "Jede Ziffer wird 4 Bit"),
        "ip_bin": ("IPv4 → Binär", "Jedes Oktett in 8 Bit"),
        "bin_ip": ("Binär → IPv4", "8-Bit-Gruppen zurückrechnen"),
        "dez_okt": ("Dezimal → Oktal", "Wiederholt durch 8 teilen"),
        "okt_dez": ("Oktal → Dezimal", "Stellenwerte 1, 8, 64, 512"),
        "bin_okt": ("Binär → Oktal", "Dreiergruppen"),
        "okt_bin": ("Oktal → Binär", "Jede Ziffer wird 3 Bit"),
    }
    short_names = {
        "dez_bin": "Dez → Bin",
        "bin_dez": "Bin → Dez",
        "dez_hex": "Dez → Hex",
        "hex_dez": "Hex → Dez",
        "bin_hex": "Bin → Hex",
        "hex_bin": "Hex → Bin",
        "ip_bin": "IPv4 → Bin",
        "bin_ip": "Bin → IPv4",
        "dez_okt": "Dez → Okt",
        "okt_dez": "Okt → Dez",
        "bin_okt": "Bin → Okt",
        "okt_bin": "Okt → Bin",
    }
    default_kinds_by_difficulty = {
        "leicht": ["dez_bin", "bin_dez", "dez_hex", "hex_dez", "ip_bin"],
        "mittel": ["dez_bin", "bin_dez", "dez_hex", "hex_dez", "bin_hex", "hex_bin", "ip_bin", "bin_ip"],
        "schwer": ["dez_bin", "bin_dez", "dez_hex", "hex_dez", "bin_hex", "hex_bin", "ip_bin", "bin_ip",
                   "dez_okt", "okt_dez", "bin_okt", "okt_bin"],
    }
    difficulty_help = "Leicht: Zahlen bis 255 (8 Bit) · Mittel: bis 4095 (12 Bit) · Schwer: bis 65535 (16 Bit)."

    # ------------------------------------------------------------------ Erzeugen
    def make(self, kind: str, difficulty: str, rng: random.Random) -> Task:
        maker = getattr(self, f"_make_{kind}")
        task: Task = maker(difficulty, rng)
        task.topic = self.key
        task.kind_label = self.kinds[kind][0]
        return task

    def _number(self, difficulty: str, rng: random.Random) -> int:
        lo, hi = RANGES.get(difficulty, RANGES["mittel"])
        return rng.randint(lo, hi)

    def _ip(self, difficulty: str, rng: random.Random) -> int:
        if difficulty == "leicht":
            octs = [rng.choice(EASY_OCTETS) for _ in range(4)]
            octs[0] = rng.choice([10, 172, 192, 100, 128])
        else:
            octs = [rng.randint(1, 223), rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255)]
        value = 0
        for o in octs:
            value = (value << 8) | o
        return value

    def _task(self, kind: str, difficulty: str, question: str, value: int, display: str,
              src: int, dst: int, fld: Field, hint: str) -> Task:
        return Task(
            kind=kind, difficulty=difficulty, title=self.kinds[kind][0], question=question,
            ip=value, prefix=0, display=display, fields=[fld], hint=hint,
            given=[("Gegeben", BASE_NAMES[src]), ("Gesucht", BASE_NAMES[dst])],
            show_bits=False, topic=self.key, kind_label=self.kinds[kind][0],
        )

    def _make_dez_bin(self, difficulty: str, rng: random.Random) -> Task:
        n = self._number(difficulty, rng)
        expected = to_bin(n)
        return self._task(
            "dez_bin", difficulty, "Wandle die Dezimalzahl in eine Binärzahl um.", n, str(n), 10, 2,
            Field("bin", "Binär", placeholder_for("bin", expected), "bin", expected),
            "Größte Zweierpotenz, die noch hineinpasst, abziehen und eine 1 notieren, sonst 0 – "
            "oder fortlaufend durch 2 teilen und die Reste von unten nach oben lesen.",
        )

    def _make_bin_dez(self, difficulty: str, rng: random.Random) -> Task:
        n = self._number(difficulty, rng)
        bits = to_bin(n)
        return self._task(
            "bin_dez", difficulty, "Wandle die Binärzahl in eine Dezimalzahl um.", n, group_bits(bits), 2, 10,
            Field("dez", "Dezimal", placeholder_for("int", str(n)), "int", str(n)),
            "Stellenwerte 1, 2, 4, 8, 16, … von rechts nach links unter die Bits schreiben und nur die Einsen addieren.",
        )

    def _make_dez_hex(self, difficulty: str, rng: random.Random) -> Task:
        n = self._number(difficulty, rng)
        expected = to_hex(n)
        return self._task(
            "dez_hex", difficulty, "Wandle die Dezimalzahl in eine Hexadezimalzahl um.", n, str(n), 10, 16,
            Field("hex", "Hexadezimal", placeholder_for("hex", expected), "hex", expected),
            "Wiederholt durch 16 teilen und die Reste notieren (10–15 werden A–F). Reste von unten nach oben lesen.",
        )

    def _make_hex_dez(self, difficulty: str, rng: random.Random) -> Task:
        n = self._number(difficulty, rng)
        return self._task(
            "hex_dez", difficulty, "Wandle die Hexadezimalzahl in eine Dezimalzahl um.", n, to_hex(n), 16, 10,
            Field("dez", "Dezimal", placeholder_for("int", str(n)), "int", str(n)),
            "Jede Ziffer mit ihrem Stellenwert multiplizieren (von rechts: 1, 16, 256, 4096) und addieren; A = 10 … F = 15.",
        )

    def _make_bin_hex(self, difficulty: str, rng: random.Random) -> Task:
        n = self._number(difficulty, rng)
        expected = to_hex(n)
        # bewusst ungruppiert: das Bilden der Vierergruppen ist Teil der Übung
        return self._task(
            "bin_hex", difficulty, "Wandle die Binärzahl in eine Hexadezimalzahl um.", n, to_bin(n), 2, 16,
            Field("hex", "Hexadezimal", placeholder_for("hex", expected), "hex", expected),
            "Von rechts in Vierergruppen teilen; jede Gruppe ergibt einen Wert 0–15 und damit genau eine Hex-Ziffer.",
        )

    def _make_hex_bin(self, difficulty: str, rng: random.Random) -> Task:
        n = self._number(difficulty, rng)
        expected = to_bin(n)
        return self._task(
            "hex_bin", difficulty, "Wandle die Hexadezimalzahl in eine Binärzahl um.", n, to_hex(n), 16, 2,
            Field("bin", "Binär", placeholder_for("bin", expected), "bin", expected),
            "Jede Hex-Ziffer einzeln in 4 Bit umwandeln (Stellenwerte 8, 4, 2, 1) und die Gruppen aneinanderhängen.",
        )

    def _make_ip_bin(self, difficulty: str, rng: random.Random) -> Task:
        ip = self._ip(difficulty, rng)
        expected = dotted_bin(ip)
        task = self._task(
            "ip_bin", difficulty, "Schreibe die IPv4-Adresse binär (jedes Oktett mit 8 Bit, durch Punkte getrennt).",
            ip, dotted(ip), 10, 2,
            Field("ipbin", "Binär (mit Punkten)", placeholder_for("ipbin", expected), "ipbin", expected),
            "Jedes Oktett einzeln mit den Stellenwerten 128, 64, 32, 16, 8, 4, 2, 1 in 8 Bit umwandeln – "
            "kleine Zahlen vorne mit Nullen auffüllen.",
        )
        task.given = [("Gegeben", "IPv4 · vier Oktette dezimal"), ("Gesucht", "Binär · 4 × 8 Bit")]
        return task

    def _make_bin_ip(self, difficulty: str, rng: random.Random) -> Task:
        ip = self._ip(difficulty, rng)
        expected = dotted(ip)
        task = self._task(
            "bin_ip", difficulty, "Wandle die binär geschriebene IPv4-Adresse in die gewohnte Dezimalschreibweise um.",
            ip, dotted_bin(ip), 2, 10,
            Field("ip", "IPv4-Adresse", placeholder_for("ip", expected), "ip", expected),
            "Jedes 8-Bit-Oktett einzeln: Stellenwerte 128 … 1 unter die Bits schreiben, Einsen addieren.",
        )
        task.given = [("Gegeben", "Binär · 4 × 8 Bit"), ("Gesucht", "IPv4 · vier Oktette dezimal")]
        return task

    def _make_dez_okt(self, difficulty: str, rng: random.Random) -> Task:
        n = self._number(difficulty, rng)
        expected = to_oct(n)
        return self._task(
            "dez_okt", difficulty, "Wandle die Dezimalzahl in eine Oktalzahl um.", n, str(n), 10, 8,
            Field("okt", "Oktal", placeholder_for("oct", expected), "oct", expected),
            "Wiederholt durch 8 teilen und die Reste notieren (jeder Rest ist eine Ziffer 0–7). "
            "Reste von unten nach oben lesen.",
        )

    def _make_okt_dez(self, difficulty: str, rng: random.Random) -> Task:
        n = self._number(difficulty, rng)
        return self._task(
            "okt_dez", difficulty, "Wandle die Oktalzahl in eine Dezimalzahl um.", n, to_oct(n), 8, 10,
            Field("dez", "Dezimal", placeholder_for("int", str(n)), "int", str(n)),
            "Jede Ziffer mit ihrem Stellenwert multiplizieren – von rechts 8⁰, 8¹, 8², 8³ (Achterpotenzen) – und alles addieren.",
        )

    def _make_bin_okt(self, difficulty: str, rng: random.Random) -> Task:
        n = self._number(difficulty, rng)
        expected = to_oct(n)
        # bewusst ungruppiert: das Bilden der Dreiergruppen ist Teil der Übung
        return self._task(
            "bin_okt", difficulty, "Wandle die Binärzahl in eine Oktalzahl um.", n, to_bin(n), 2, 8,
            Field("okt", "Oktal", placeholder_for("oct", expected), "oct", expected),
            "Von rechts in Dreiergruppen teilen; jede Gruppe ergibt einen Wert 0–7 und damit genau eine Oktalziffer.",
        )

    def _make_okt_bin(self, difficulty: str, rng: random.Random) -> Task:
        n = self._number(difficulty, rng)
        expected = to_bin(n)
        return self._task(
            "okt_bin", difficulty, "Wandle die Oktalzahl in eine Binärzahl um.", n, to_oct(n), 8, 2,
            Field("bin", "Binär", placeholder_for("bin", expected), "bin", expected),
            "Jede Oktalziffer einzeln in 3 Bit umwandeln (Stellenwerte 4, 2, 1) und die Gruppen aneinanderhängen.",
        )

    # ------------------------------------------------------------------ Lösen
    def solve(self, task: Task) -> Solution:
        solver = getattr(self, f"_solve_{task.kind}")
        return solver(task)

    def _solve_dez_bin(self, task: Task) -> Solution:
        n = task.ip
        bits = to_bin(n)
        powers = powers_desc(n)
        rest = n
        lines = []
        for p in powers:
            if p <= rest:
                rest -= p
                lines.append(f"{p}: passt → <b>1</b> (Rest {rest})")
            else:
                lines.append(f"{p}: passt nicht → <b>0</b>")
        div_lines = []
        m = n
        while m > 0:
            div_lines.append(f"{m} ÷ 2 = {m // 2} Rest <b>{m % 2}</b>")
            m //= 2
        steps = [
            Step("Zweierpotenzen notieren",
                 f"Die größte Zweierpotenz, die in {n} passt, ist {mono(str(powers[0]))}. Alle Stellenwerte von dort bis 1:<br>"
                 f"{mono(' '.join(map(str, powers)))}"),
            Step("Subtraktionsmethode: von links nach rechts",
                 "Passt der Stellenwert in den Rest, wird er abgezogen und eine 1 notiert, sonst eine 0.<br>" + "<br>".join(lines)),
            Step("Bits zusammensetzen",
                 f"Die notierten Bits in derselben Reihenfolge ergeben {mono(bits)}. "
                 f"In Vierergruppen geschrieben: {mono(group_bits(bits))}{padding_note(bits)}."),
            Step("Alternative: Divisionsmethode",
                 "Fortlaufend durch 2 teilen, die Reste von unten nach oben lesen:<br>" + "<br>".join(div_lines)
                 + f"<br>Von unten nach oben gelesen: {mono(bits)}."),
            Step("Ergebnis und Kontrolle",
                 f"{sub(str(n), 10)} = {sub(mono(bits), 2)}<br>Kontrolle: {bit_sum_text(bits)} = {n}."),
        ]
        return Solution({"bin": bits}, f"{n} = {group_bits(bits)} (binär)", steps)

    def _solve_bin_dez(self, task: Task) -> Solution:
        n = task.ip
        shown = padded_bits(to_bin(n))  # genau die Bits, die in der Aufgabe stehen (inkl. führender Nullen)
        values = [2 ** (len(shown) - 1 - i) for i in range(len(shown))]
        table = "<br>".join(
            f"Bit {b} · Stellenwert {v}" + (" → zählt" if b == "1" else " → zählt nicht") for b, v in zip(shown, values)
        )
        max_value = 2 ** len(shown) - 1
        verb = "kann" if len(shown) == 1 else "können"
        steps = [
            Step("Stellenwerte zuordnen",
                 f"Von rechts nach links verdoppelt sich der Stellenwert: 1, 2, 4, 8, … Die Zahl ist mit {len(shown)} Bit "
                 f"geschrieben, das linke Bit hat den Stellenwert {mono(str(values[0]))}.<br>{mono(group_bits(shown))}"),
            Step("Nur die Einsen zählen", table),
            Step("Addieren",
                 f"{bit_sum_text(shown)} = {mono(str(n))}"),
            Step("Plausibilität prüfen",
                 f"{len(shown)} Bit {verb} höchstens {max_value} darstellen – {n} liegt im Bereich. "
                 f"Das letzte Bit ist {shown[-1]}, die Zahl ist also {'ungerade' if shown[-1] == '1' else 'gerade'}."),
            Step("Ergebnis", f"{sub(mono(group_bits(shown)), 2)} = {sub(mono(str(n)), 10)}"),
        ]
        return Solution({"dez": str(n)}, f"{group_bits(shown)} (binär) = {n}", steps)

    def _solve_dez_hex(self, task: Task) -> Solution:
        n = task.ip
        hx = to_hex(n)
        div_lines = []
        remainders = []
        m = n
        while m > 0:
            r = m % 16
            remainders.append(r)
            div_lines.append(f"{m} ÷ 16 = {m // 16} Rest <b>{r}</b>" + (f" (= {HEX_DIGITS[r]})" if r >= 10 else ""))
            m //= 16
        digit_lines = ", ".join(f"{r} → {HEX_DIGITS[r]}" for r in reversed(remainders))
        check = " + ".join(f"{HEX_DIGITS.index(c)} × {16 ** (len(hx) - 1 - i)}" for i, c in enumerate(hx))
        steps = [
            Step("Hex-Ziffern kennen",
                 "Hexadezimal hat 16 Ziffern: 0–9 wie gewohnt, dann A = 10, B = 11, C = 12, D = 13, E = 14, F = 15."),
            Step("Wiederholt durch 16 teilen",
                 "Der Rest jeder Division ist eine Hex-Ziffer:<br>" + "<br>".join(div_lines)),
            Step("Reste in Hex-Ziffern übersetzen",
                 f"Reste von unten nach oben: {digit_lines}."),
            Step("Zusammensetzen und kontrollieren",
                 f"Ergebnis {mono(hx)}. Kontrolle über die Stellenwerte: {check} = {n}."),
            Step("Ergebnis",
                 f"{sub(str(n), 10)} = {sub(mono(hx), 16)} – auch geschrieben als 0x{hx} oder {hx}h."),
        ]
        return Solution({"hex": hx}, f"{n} = {hx} (hex)", steps)

    def _solve_hex_dez(self, task: Task) -> Solution:
        n = task.ip
        hx = to_hex(n)
        digits = [(c, HEX_DIGITS.index(c)) for c in hx]
        place_values = [16 ** (len(hx) - 1 - i) for i in range(len(hx))]
        products = [d * p for (_, d), p in zip(digits, place_values)]
        steps = [
            Step("Ziffern in Werte übersetzen",
                 ", ".join(f"{c} = {d}" for c, d in digits) + ". (A = 10, B = 11, C = 12, D = 13, E = 14, F = 15)"),
            Step("Stellenwerte bestimmen",
                 f"Von rechts nach links: 16<sup>0</sup> = 1, 16<sup>1</sup> = 16, 16<sup>2</sup> = 256, 16<sup>3</sup> = 4096. "
                 f"Für {mono(hx)} gelten von links: {', '.join(map(str, place_values))}."),
            Step("Multiplizieren",
                 "<br>".join(f"{d} × {p} = {d * p}" for (_, d), p in zip(digits, place_values))),
            Step("Addieren",
                 f"{' + '.join(map(str, products))} = {mono(str(n))}"),
            Step("Ergebnis", f"{sub(mono(hx), 16)} = {sub(mono(str(n)), 10)}"),
        ]
        return Solution({"dez": str(n)}, f"{hx} (hex) = {n}", steps)

    def _solve_bin_hex(self, task: Task) -> Solution:
        n = task.ip
        bits = to_bin(n)
        grouped = group_bits(bits)
        groups = grouped.split(" ")
        padded = len(groups) * 4 - len(bits)
        hx = to_hex(n)
        steps = [
            Step("In Vierergruppen teilen",
                 f"{mono(bits)} von rechts beginnend in Gruppen zu je 4 Bit teilen"
                 + (f"; die linke Gruppe mit {'einer Null' if padded == 1 else f'{padded} Nullen'} auffüllen" if padded else "")
                 + f":<br>{mono(grouped)}"),
            Step("Jede Gruppe als Zahl 0–15 lesen",
                 "<br>".join(f"{g} = {sum_eq(g)}" for g in groups)),
            Step("Zahl → Hex-Ziffer",
                 ", ".join(f"{bin_to_int(g)} → {HEX_DIGITS[bin_to_int(g)]}" for g in groups)
                 + ". (10–15 werden A–F)"),
            Step("Zusammensetzen",
                 f"Die Ziffern in derselben Reihenfolge: {mono(hx)}."),
            Step("Ergebnis und Kontrolle",
                 f"{sub(mono(grouped), 2)} = {sub(mono(hx), 16)}<br>Kontrolle über Dezimal: beide sind {n}."),
        ]
        return Solution({"hex": hx}, f"{grouped} (binär) = {hx} (hex)", steps)

    def _solve_hex_bin(self, task: Task) -> Solution:
        n = task.ip
        hx = to_hex(n)
        bits = to_bin(n)
        nibbles = [to_bin(HEX_DIGITS.index(c)).zfill(4) for c in hx]
        steps = [
            Step("Jede Hex-Ziffer einzeln betrachten",
                 f"{mono(hx)} besteht aus {len(hx)} {'Ziffer' if len(hx) == 1 else 'Ziffern'}: {', '.join(hx)}. "
                 "Jede Ziffer wird zu genau 4 Bit."),
            Step("Ziffer → Wert 0–15",
                 ", ".join(f"{c} = {HEX_DIGITS.index(c)}" for c in hx) + "."),
            Step("Wert → 4 Bit (Stellenwerte 8, 4, 2, 1)",
                 "<br>".join(f"{HEX_DIGITS.index(c)} = {bit_sum_text(nb)} → {nb}" for c, nb in zip(hx, nibbles))),
            Step("Gruppen aneinanderhängen",
                 f"{mono(' '.join(nibbles))}"
                 + (f" – führende Nullen der ersten Gruppe dürfen entfallen: {mono(bits)}." if nibbles[0] != bits[:4] or len(bits) % 4 else ".")),
            Step("Ergebnis", f"{sub(mono(hx), 16)} = {sub(mono(bits), 2)}"),
        ]
        return Solution({"bin": bits}, f"{hx} (hex) = {group_bits(bits)} (binär)", steps)

    def _solve_ip_bin(self, task: Task) -> Solution:
        ip = task.ip
        octs = octets_of(ip)
        bins = [to_bin(o).zfill(8) for o in octs]
        steps = [
            Step("Oktette trennen",
                 f"{mono(dotted(ip))} → " + " | ".join(mono(str(o)) for o in octs)),
            Step("Jedes Oktett in Bits zerlegen",
                 "Stellenwerte 128, 64, 32, 16, 8, 4, 2, 1 – jedes Oktett aus Zweierpotenzen zusammensetzen:<br>"
                 + "<br>".join(f"{o} = {bit_sum_text(to_bin(o))} → {to_bin(o)}" for o in octs)),
            Step("Auf 8 Bit auffüllen",
                 ("Jedes Oktett bekommt genau 8 Stellen. Kleinere Werte vorne mit Nullen ergänzen: "
                  + ", ".join(f"{o} → {b}" for o, b in zip(octs, bins) if o < 128) + ".")
                 if any(o < 128 for o in octs)
                 else "Alle Oktette sind ≥ 128 und haben bereits 8 Stellen."),
            Step("Mit Punkten zusammensetzen",
                 mono(".".join(bins))),
            Step("Ergebnis", f"{mono(dotted(ip))} = {mono(dotted_bin(ip))}"),
        ]
        return Solution({"ipbin": dotted_bin(ip)}, f"{dotted(ip)} = {dotted_bin(ip)}", steps)

    def _solve_bin_ip(self, task: Task) -> Solution:
        ip = task.ip
        octs = octets_of(ip)
        bins = [to_bin(o).zfill(8) for o in octs]
        steps = [
            Step("Oktette trennen",
                 "An den Punkten trennen – jede Gruppe hat 8 Bit:<br>" + "<br>".join(mono(b) for b in bins)),
            Step("Stellenwerte unter die Bits schreiben",
                 f"Von links nach rechts: {mono('128 64 32 16 8 4 2 1')} – für jedes Oktett gleich."),
            Step("Einsen addieren",
                 "<br>".join(f"{b} = {sum_eq(b)}" for b in bins)),
            Step("Mit Punkten zusammensetzen",
                 mono(dotted(ip))),
            Step("Ergebnis", f"{mono(dotted_bin(ip))} = {mono(dotted(ip))}"),
        ]
        return Solution({"ip": dotted(ip)}, f"{dotted_bin(ip)} = {dotted(ip)}", steps)

    def _solve_dez_okt(self, task: Task) -> Solution:
        n = task.ip
        oc = to_oct(n)
        div_lines, m = [], n
        while m > 0:
            div_lines.append(f"{m} ÷ 8 = {m // 8} Rest <b>{m % 8}</b>")
            m //= 8
        check = " + ".join(f"{d} × {8 ** (len(oc) - 1 - i)}" for i, d in enumerate(oc))
        steps = [
            Step("Oktalziffern kennen",
                 "Oktal hat 8 Ziffern: 0–7. Die Stellenwerte sind Achterpotenzen: von rechts 1, 8, 64, 512, 4096, 32768."),
            Step("Wiederholt durch 8 teilen",
                 "Der Rest jeder Division ist eine Oktalziffer:<br>" + "<br>".join(div_lines)),
            Step("Reste von unten nach oben lesen", f"Ergebnis {mono(oc)}."),
            Step("Kontrolle über die Stellenwerte", f"{check} = {n}."),
            Step("Ergebnis", f"{sub(str(n), 10)} = {sub(mono(oc), 8)} – auch geschrieben als 0o{oc}."),
        ]
        return Solution({"okt": oc}, f"{n} = {oc} (oktal)", steps)

    def _solve_okt_dez(self, task: Task) -> Solution:
        n = task.ip
        oc = to_oct(n)
        place_values = [8 ** (len(oc) - 1 - i) for i in range(len(oc))]
        products = [int(d) * p for d, p in zip(oc, place_values)]
        steps = [
            Step("Stellenwerte bestimmen",
                 f"Von rechts nach links: 8<sup>0</sup> = 1, 8<sup>1</sup> = 8, 8<sup>2</sup> = 64, 8<sup>3</sup> = 512, "
                 f"8<sup>4</sup> = 4096. Für {mono(oc)} gelten von links: {', '.join(map(str, place_values))}."),
            Step("Multiplizieren", "<br>".join(f"{d} × {p} = {int(d) * p}" for d, p in zip(oc, place_values))),
            Step("Addieren", f"{' + '.join(map(str, products))} = {mono(str(n))}"),
            Step("Plausibilität prüfen",
                 f"Alle Ziffern liegen zwischen 0 und 7; {len(oc)} Oktalstellen reichen bis {8 ** len(oc) - 1}."),
            Step("Ergebnis", f"{sub(mono(oc), 8)} = {sub(mono(str(n)), 10)}"),
        ]
        return Solution({"dez": str(n)}, f"{oc} (oktal) = {n}", steps)

    def _solve_bin_okt(self, task: Task) -> Solution:
        n = task.ip
        bits = to_bin(n)
        grouped = group_bits(bits, 3)
        groups = grouped.split(" ")
        padded = len(groups) * 3 - len(bits)
        oc = to_oct(n)
        steps = [
            Step("In Dreiergruppen teilen",
                 f"{mono(bits)} von rechts beginnend in Gruppen zu je 3 Bit teilen"
                 + (f"; die linke Gruppe mit {'einer Null' if padded == 1 else f'{padded} Nullen'} auffüllen" if padded else "")
                 + f":<br>{mono(grouped)}"),
            Step("Jede Gruppe als Zahl 0–7 lesen (Stellenwerte 4, 2, 1)",
                 "<br>".join(f"{g} = {sum_eq(g)}" for g in groups)),
            Step("Ziffern zusammensetzen", f"Die Werte in derselben Reihenfolge: {mono(oc)}."),
            Step("Kontrolle über Dezimal", f"Binär {bit_sum_text(bits)} = {n}; oktal ebenfalls {n}."),
            Step("Ergebnis", f"{sub(mono(grouped), 2)} = {sub(mono(oc), 8)}"),
        ]
        return Solution({"okt": oc}, f"{grouped} (binär) = {oc} (oktal)", steps)

    def _solve_okt_bin(self, task: Task) -> Solution:
        n = task.ip
        oc = to_oct(n)
        bits = to_bin(n)
        triples = [to_bin(int(d)).zfill(3) for d in oc]
        steps = [
            Step("Jede Oktalziffer einzeln betrachten",
                 f"{mono(oc)} besteht aus {len(oc)} {'Ziffer' if len(oc) == 1 else 'Ziffern'}: {', '.join(oc)}. "
                 "Jede Ziffer wird zu genau 3 Bit."),
            Step("Ziffer → 3 Bit (Stellenwerte 4, 2, 1)",
                 "<br>".join(f"{d} = {bit_sum_text(t)} → {t}" for d, t in zip(oc, triples))),
            Step("Gruppen aneinanderhängen",
                 f"{mono(' '.join(triples))}"
                 + (f" – führende Nullen dürfen entfallen: {mono(bits)}." if "".join(triples) != bits else ".")),
            Step("Kontrolle über Dezimal", f"{bit_sum_text(bits)} = {n}, und {oc} oktal ist ebenfalls {n}."),
            Step("Ergebnis", f"{sub(mono(oc), 8)} = {sub(mono(group_bits(bits, 3)), 2)}"),
        ]
        return Solution({"bin": bits}, f"{oc} (oktal) = {group_bits(bits, 3)} (binär)", steps)

    # ------------------------------------------------------------------ Kontrolle
    def verify(self, task: Task) -> bool:
        """Kontrolle mit Pythons eingebauter Umwandlung (int(), format())."""
        n = task.ip
        expected = task.fields[0].expected
        kind = task.kind
        if kind in ("dez_bin", "hex_bin"):
            return expected == format(n, "b")
        if kind in ("bin_dez", "hex_dez"):
            return expected == str(n)
        if kind in ("dez_hex", "bin_hex"):
            return expected == format(n, "X")
        if kind == "ip_bin":
            return expected == ".".join(format((n >> s) & 0xFF, "08b") for s in (24, 16, 8, 0))
        if kind == "bin_ip":
            return expected == ".".join(str((n >> s) & 0xFF) for s in (24, 16, 8, 0))
        if kind == "dez_okt":
            return int(task.display) == n and expected == format(n, "o")
        if kind == "okt_dez":
            return int(task.display, 8) == n and expected == str(n)
        if kind == "bin_okt":
            return int(task.display, 2) == n and expected == format(n, "o")
        if kind == "okt_bin":
            return int(task.display, 8) == n and expected == format(n, "b")
        return False


# Feldtypen dieses Themas bei der zentralen Antwortprüfung anmelden (Regex/Platzhalter stehen in taskmodel)
register_field_kind("bin", "", [], lambda text, strict: normalize_bin(text))
register_field_kind("hex", "", [], lambda text, strict: normalize_hex(text))
register_field_kind("ipbin", "", [], lambda text, strict: normalize_ipbin(text))
register_field_kind("oct", r"^[0-7oO ]{0,14}$", ["17", "755"], lambda text, strict: normalize_oct(text))  # auch „0o755“
