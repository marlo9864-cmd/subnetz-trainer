"""Thema „IPv6-Grundlagen“: Adressen kürzen und ausschreiben, Präfix, Interface-ID, Adresstypen,
Subnetze, EUI-64.

Alles ist nachvollziehbar programmiert (Gruppen, Nullfolgen, Bitmasken). Das Modul ``ipaddress``
dient ausschließlich der Kontrolle in :meth:`IPv6Topic.verify`.
"""
from __future__ import annotations

import random

from taskmodel import register_field_kind
from topics.base import Field, Solution, Step, Task, Topic, mono, placeholder_for

HEX = "0123456789abcdef"
ALL_128 = (1 << 128) - 1

# ----------------------------------------------------------------------------
# Adressen: Gruppen <-> Text <-> Zahl
# ----------------------------------------------------------------------------

def parse_groups(text: str) -> list[int] | None:
    """Beliebige gültige Schreibweise -> acht 16-Bit-Gruppen (None bei ungültiger Eingabe)."""
    t = text.strip().lower().replace(" ", "")
    if not t or t.count("::") > 1:
        return None
    if "::" in t:
        left, right = t.split("::")
        lg = left.split(":") if left else []
        rg = right.split(":") if right else []
        if "" in lg or "" in rg:
            return None
        missing = 8 - len(lg) - len(rg)
        if missing < 1:
            return None
        parts = lg + ["0"] * missing + rg
    else:
        parts = t.split(":")
        if len(parts) != 8:
            return None
    groups = []
    for part in parts:
        if not 1 <= len(part) <= 4 or any(c not in HEX for c in part):
            return None
        groups.append(int(part, 16))
    return groups


def groups_to_int(groups: list[int]) -> int:
    value = 0
    for g in groups:
        value = (value << 16) | g
    return value


def int_to_groups(value: int) -> list[int]:
    return [(value >> (16 * (7 - i))) & 0xFFFF for i in range(8)]


def full_form(groups: list[int]) -> str:
    """Ausgeschrieben: acht Gruppen mit je vier Hex-Ziffern."""
    return ":".join(f"{g:04x}" for g in groups)


def zero_runs(groups: list[int]) -> list[tuple[int, int]]:
    """Alle Folgen von Nullgruppen als (Start, Länge)."""
    runs = []
    i = 0
    while i < len(groups):
        if groups[i] == 0:
            j = i
            while j < len(groups) and groups[j] == 0:
                j += 1
            runs.append((i, j - i))
            i = j
        else:
            i += 1
    return runs


def longest_zero_run(groups: list[int]) -> tuple[int, int] | None:
    """Längste Nullfolge mit mindestens zwei Gruppen; bei Gleichstand die erste (RFC 5952)."""
    best: tuple[int, int] | None = None
    for start, length in zero_runs(groups):
        if length >= 2 and (best is None or length > best[1]):
            best = (start, length)
    return best


def compress(groups: list[int]) -> str:
    """Kürzeste Schreibweise nach RFC 5952 (Kleinbuchstaben, führende Nullen weg, längste Nullfolge -> ::)."""
    short = [f"{g:x}" for g in groups]
    run = longest_zero_run(groups)
    if run is None:
        return ":".join(short)
    start, length = run
    left = ":".join(short[:start])
    right = ":".join(short[start + length:])
    return f"{left}::{right}"


def prefix_mask(prefix: int) -> int:
    return (ALL_128 << (128 - prefix)) & ALL_128 if prefix > 0 else 0


def network_of(groups: list[int], prefix: int) -> list[int]:
    return int_to_groups(groups_to_int(groups) & prefix_mask(prefix))


def iid_text(groups: list[int]) -> str:
    """Interface-ID (letzte vier Gruppen) ohne führende Nullen, ohne ::-Kürzung."""
    return ":".join(f"{g:x}" for g in groups[4:])


def address_type(groups: list[int]) -> str:
    """Schlüssel des Adresstyps (siehe TYPES)."""
    first = groups[0]
    value = groups_to_int(groups)
    if value == 1:
        return "loopback"
    if value == 0:
        return "unspec"
    if 0xFF00 <= first <= 0xFFFF:
        return "multicast"
    if 0xFE80 <= first <= 0xFEBF:
        return "linklocal"
    if 0xFC00 <= first <= 0xFDFF:
        return "ula"
    if 0x2000 <= first <= 0x3FFF:
        return "gua"
    return "sonst"


TYPES: dict[str, tuple[str, str, str]] = {
    # key: (Bezeichnung, Präfixbereich, Beschreibung)
    "gua": ("Global Unicast", "2000::/3 (erste Gruppe 2000–3fff)", "weltweit eindeutig und im Internet routbar"),
    "linklocal": ("Link-Local", "fe80::/10 (erste Gruppe fe80–febf)", "nur im eigenen Netzsegment gültig, automatisch auf jeder Schnittstelle"),
    "ula": ("Unique Local", "fc00::/7 (praktisch fd00::/8)", "privat, nicht im Internet routbar – das IPv6-Gegenstück zu 10.x/192.168.x"),
    "multicast": ("Multicast", "ff00::/8", "an eine Gruppe von Empfängern, z. B. ff02::1 = alle Knoten im Link"),
    "loopback": ("Loopback", "::1/128", "der eigene Rechner, wie 127.0.0.1"),
}
TYPE_CHOICES = [("gua", "Global Unicast"), ("linklocal", "Link-Local"), ("ula", "Unique Local"),
                ("multicast", "Multicast"), ("loopback", "Loopback")]


# ----------------------------------------------------------------------------
# MAC-Adresse -> modifizierte EUI-64
# ----------------------------------------------------------------------------

def prefix_role(prefix: int) -> str:
    """Wofür eine Präfixlänge typischerweise steht (für Erklärtexte)."""
    if prefix <= 32:
        return "für einen Provider"
    if prefix < 48:
        return "für einen großen Provider-Block"
    if prefix == 48:
        return "für einen Standort oder eine Firma"
    if prefix < 60:
        return "für einen Bereich, eine Abteilung oder einen Privatkunden"
    if prefix < 64:
        return "für einen kleinen Anschluss"
    if prefix == 64:
        return "für ein einzelnes LAN oder VLAN"
    return "für einzelne Hosts"


def mac_text(mac: list[int]) -> str:
    return ":".join(f"{b:02x}" for b in mac)


def eui64_groups(mac: list[int]) -> list[int]:
    """Modifizierte EUI-64: ff:fe einfügen, U/L-Bit (Bit 7 des ersten Bytes) kippen -> vier 16-Bit-Gruppen."""
    b = list(mac)
    b[0] ^= 0x02
    octets = b[:3] + [0xFF, 0xFE] + b[3:]
    return [(octets[i] << 8) | octets[i + 1] for i in range(0, 8, 2)]


# ----------------------------------------------------------------------------
# Antwort-Normalisierung
# ----------------------------------------------------------------------------

def normalize_ipv6(text: str, strict: bool = False) -> str | None:
    """Gültige IPv6-Adresse -> RFC-5952-Kurzform. strict: Eingabe muss selbst schon die Kurzform sein."""
    groups = parse_groups(text)
    if groups is None:
        return None
    short = compress(groups)
    if strict and text.strip().lower().replace(" ", "") != short:
        return None  # z. B. noch nicht vollständig gekürzt oder mit führenden Nullen
    return short


def normalize_ipv6_full(text: str, strict: bool = False) -> str | None:
    """Ausgeschriebene Adresse (acht Gruppen à vier Ziffern) -> normiert in Kleinbuchstaben."""
    t = text.strip().lower().replace(" ", "")
    parts = t.split(":")
    if len(parts) != 8 or any(len(p) != 4 or any(c not in HEX for c in p) for p in parts):
        return None
    return t


def normalize_ipv6_prefix(text: str, strict: bool = False) -> str | None:
    """'2001:DB8:0:0::/48' -> '2001:db8::/48'.

    strict=True: Hostbits müssen bereits 0 sein (das Nullen ist die Lernleistung); sonst None.
    strict=False: Hostbits werden stillschweigend maskiert.
    """
    t = text.strip().lower().replace(" ", "")
    if "/" not in t:
        return None
    addr, _, plen = t.partition("/")
    if not plen.isdigit() or not 0 <= int(plen) <= 128:
        return None
    groups = parse_groups(addr)
    if groups is None:
        return None
    n = int(plen)
    if strict and groups_to_int(groups) & ~prefix_mask(n) & ALL_128:
        return None
    return f"{compress(network_of(groups, n))}/{n}"


def normalize_iid(text: str, strict: bool = False) -> str | None:
    """Interface-ID: vier Gruppen (auch mit :: oder führenden Nullen) -> 'a:b:c:d' ohne führende Nullen."""
    t = text.strip().lower().replace(" ", "")
    if not t:
        return None
    if "::" in t:
        if t.count("::") > 1:
            return None
        left, right = t.split("::")
        lg = left.split(":") if left else []
        rg = right.split(":") if right else []
        if "" in lg or "" in rg or len(lg) + len(rg) >= 4:
            return None
        parts = lg + ["0"] * (4 - len(lg) - len(rg)) + rg
    else:
        parts = t.split(":")
        if len(parts) != 4:
            return None
    if any(not 1 <= len(p) <= 4 or any(c not in HEX for c in p) for p in parts):
        return None
    return ":".join(f"{int(p, 16):x}" for p in parts)


def normalize_choice(text: str, strict: bool = False) -> str | None:
    t = text.strip().lower()
    return t or None


register_field_kind("ipv6", r"^[0-9a-fA-F: ]{0,45}$", ["2001:db8::1", "fe80::1"], normalize_ipv6)
register_field_kind("ipv6_full", r"^[0-9a-fA-F: ]{0,45}$", ["2001:0db8:0000:0000:0000:0000:0000:0001"], normalize_ipv6_full)
register_field_kind("ipv6_prefix", r"^[0-9a-fA-F:/ ]{0,49}$", ["2001:db8::/32", "2001:db8:1::/48"], normalize_ipv6_prefix)
register_field_kind("ipv6_iid", r"^[0-9a-fA-F: ]{0,25}$", ["1:2:3:4", "2aa:ff:fe11:2233"], normalize_iid)
register_field_kind("choice", r"^.{0,40}$", [""], normalize_choice)


# ----------------------------------------------------------------------------
# Thema
# ----------------------------------------------------------------------------

class IPv6Topic(Topic):
    key = "ipv6"
    title = "IPv6-Grundlagen"
    short = "IPv6"
    subtitle = "Adressen kürzen, Präfixe und Interface-IDs bestimmen, Adresstypen erkennen."
    icon = "globe"
    kinds = {
        "kuerzen": ("Adresse kürzen", "führende Nullen weg, längste Nullfolge → ::"),
        "ausschreiben": ("Adresse ausschreiben", ":: auflösen, 8 Gruppen à 4 Ziffern"),
        "praefix": ("Netzpräfix bestimmen", "Adresse + /n → Präfix"),
        "interface_id": ("Interface-ID", "letzte 64 Bit einer Adresse"),
        "typ": ("Adresstyp erkennen", "Global, Link-Local, ULA, Multicast, Loopback"),
        "subnetz": ("Subnetz bilden", "Subnetz Nr. k aus einem /48"),
        "anzahl": ("Anzahl Subnetze", "2^(neuer − alter Präfix)"),
        "eui64": ("EUI-64 aus MAC", "Interface-ID aus der MAC-Adresse"),
    }
    short_names = {
        "kuerzen": "Kürzen",
        "ausschreiben": "Ausschreiben",
        "praefix": "Präfix",
        "interface_id": "Interface-ID",
        "typ": "Adresstyp",
        "subnetz": "Subnetz",
        "anzahl": "Anzahl",
        "eui64": "EUI-64",
    }
    default_kinds_by_difficulty = {
        "leicht": ["kuerzen", "ausschreiben", "typ", "interface_id"],
        "mittel": ["kuerzen", "ausschreiben", "praefix", "interface_id", "typ", "subnetz", "anzahl"],
        "schwer": ["kuerzen", "ausschreiben", "praefix", "interface_id", "typ", "subnetz", "anzahl", "eui64"],
    }
    difficulty_help = ("Leicht: eine Nullfolge, Präfix /64 · Mittel: einzelne Nullgruppen, /48–/64 · "
                       "Schwer: mehrere Nullfolgen (RFC-5952-Regeln), /32–/64, EUI-64.")

    # ------------------------------------------------------------------ Zufallsadressen
    @staticmethod
    def _rand_group(rng: random.Random, small: bool = False) -> int:
        """Zufällige Gruppe ≠ 0; small=True erzwingt führende Nullen (Wert < 0x1000)."""
        return rng.randint(1, 0xFFF) if small else rng.randint(0x1000, 0xFFFF)

    def _gua_groups(self, rng: random.Random, difficulty: str) -> list[int]:
        """Dokumentationsadresse 2001:db8:… mit Nullfolgen passend zur Schwierigkeit."""
        head = [0x2001, 0x0DB8, self._rand_group(rng, small=rng.random() < 0.5)]
        if difficulty == "leicht":
            # genau eine Nullfolge (2–4 Gruppen), Rest zufällig
            zeros = rng.randint(2, 4)
            tail_len = 8 - len(head) - zeros
            tail = [self._rand_group(rng, small=(i == 0 and rng.random() < 0.6)) for i in range(tail_len)]
            groups = head + [0] * zeros + tail
        elif difficulty == "mittel":
            # eine Nullfolge plus eine einzelne Nullgruppe an anderer Stelle
            pattern = rng.choice([
                [1, 0, 1, 0, 0, 1],      # 2001:db8:x:0:y::z
                [0, 1, 0, 0, 0, 1],      # 2001:db8:0:x:::y
                [1, 0, 0, 1, 0, 1],
                [1, 1, 0, 0, 0, 0],      # Nullfolge am Ende
            ])
            groups = [0x2001, 0x0DB8] + [self._rand_group(rng, small=rng.random() < 0.4) if p else 0 for p in pattern]
        else:
            # zwei Nullfolgen: unterschiedlich lang oder gleich lang (Gleichstand -> die erste kürzen)
            pattern = rng.choice([
                [0, 0, 1, 0, 0, 0],      # kurze Folge zuerst, lange danach
                [0, 0, 0, 1, 0, 0],      # lange zuerst
                [0, 0, 1, 0, 0, 1],      # Gleichstand -> erste Folge
                [1, 0, 0, 1, 0, 0],      # Gleichstand am Ende
                [0, 1, 0, 1, 0, 1],      # nur einzelne Nullen -> kein ::
            ])
            groups = [0x2001, 0x0DB8] + [self._rand_group(rng, small=rng.random() < 0.5) if p else 0 for p in pattern]
        return groups

    def _typed_groups(self, rng: random.Random, difficulty: str) -> tuple[list[int], str]:
        """Adresse eines zufälligen Typs (für „Adresstyp erkennen“)."""
        pool = ["gua", "linklocal", "multicast", "loopback"] if difficulty == "leicht" else list(TYPES)
        kind = rng.choice(pool)
        tail = [rng.randint(0, 0xFFFF) for _ in range(4)]
        if kind == "gua":
            first = rng.choice([0x2001, 0x2a02, 0x2600, 0x2003]) if difficulty != "schwer" else rng.choice([0x2001, 0x3fff, 0x2000, 0x2c0f])
            groups = [first, self._rand_group(rng, True), rng.randint(0, 0xFFFF), rng.randint(0, 0xFFFF)] + tail
        elif kind == "linklocal":
            first = 0xFE80 if difficulty != "schwer" else rng.choice([0xFE80, 0xFE9A, 0xFEBF])
            groups = [first, 0, 0, 0] + tail
        elif kind == "ula":
            first = rng.choice([0xFD00, 0xFD12, 0xFDAB]) if difficulty != "schwer" else rng.choice([0xFD7F, 0xFC00, 0xFDFF])
            groups = [first, rng.randint(0, 0xFFFF), rng.randint(0, 0xFFFF), rng.randint(0, 0xFFFF)] + tail
        elif kind == "multicast":
            groups = rng.choice([[0xFF02, 0, 0, 0, 0, 0, 0, 1], [0xFF02, 0, 0, 0, 0, 0, 0, 2],
                                 [0xFF05, 0, 0, 0, 0, 0, 1, 3], [0xFF02, 0, 0, 0, 0, 1, 0xFF00 | rng.randint(0, 0xFF), rng.randint(0, 0xFFFF)]])
        else:
            groups = [0, 0, 0, 0, 0, 0, 0, 1]
        return groups, kind

    # ------------------------------------------------------------------ Aufgaben
    def make(self, kind: str, difficulty: str, rng: random.Random) -> Task:
        return getattr(self, f"_make_{kind}")(difficulty, rng)

    def _make_kuerzen(self, difficulty: str, rng: random.Random) -> Task:
        groups = self._gua_groups(rng, difficulty)
        expected = compress(groups)
        return Task(
            kind="kuerzen", difficulty=difficulty, title="IPv6-Adresse kürzen",
            question="Schreibe die Adresse in der kürzesten gültigen Form (RFC 5952).",
            display=full_form(groups), ip=groups_to_int(groups),
            fields=[Field("kurz", "Gekürzte Adresse", placeholder_for("ipv6", expected), "ipv6", expected, strict=True)],
            hint="Führende Nullen jeder Gruppe streichen. Die längste Folge aus mindestens zwei Nullgruppen wird zu „::“ – "
                 "bei Gleichstand die erste. Eine einzelne Nullgruppe bleibt „0“.",
            given=[("Aufbau", "8 Gruppen · je 16 Bit")],
        )

    def _make_ausschreiben(self, difficulty: str, rng: random.Random) -> Task:
        groups = self._gua_groups(rng, difficulty)
        expected = full_form(groups)
        return Task(
            kind="ausschreiben", difficulty=difficulty, title="IPv6-Adresse ausschreiben",
            question="Schreibe die Adresse vollständig aus: acht Gruppen mit je vier Hex-Ziffern.",
            display=compress(groups), ip=groups_to_int(groups),
            fields=[Field("voll", "Ausgeschriebene Adresse", placeholder_for("ipv6_full", expected), "ipv6_full", expected)],
            hint="Zähle die vorhandenen Gruppen; „::“ steht für so viele 0000-Gruppen, wie bis 8 fehlen. "
                 "Dann jede Gruppe vorne mit Nullen auf vier Stellen auffüllen.",
            given=[("Ziel", "8 Gruppen · 4 Ziffern")],
        )

    def _make_praefix(self, difficulty: str, rng: random.Random) -> Task:
        prefix = 64 if difficulty == "leicht" else rng.choice([48, 56, 64] if difficulty == "mittel" else [32, 48, 52, 56, 60, 64])
        groups = [0x2001, 0x0DB8] + [rng.randint(1, 0xFFFF) for _ in range(6)]
        net = network_of(groups, prefix)
        expected = f"{compress(net)}/{prefix}"
        return Task(
            kind="praefix", difficulty=difficulty, title="Netzpräfix bestimmen",
            question=f"Zu welchem Netzpräfix gehört diese Adresse? Gib den Präfix mit Länge an (…/{prefix}).",
            display=f"{compress(groups)}", ip=groups_to_int(groups), prefix=prefix,
            fields=[Field("praefix", "Netzpräfix", placeholder_for("ipv6_prefix", expected), "ipv6_prefix", expected, strict=True)],
            hint=f"/{prefix} = {prefix // 16} volle Gruppen" + (f" + {prefix % 16} Bit der nächsten Gruppe" if prefix % 16 else "")
                 + ". Diese Bits bleiben, alles dahinter wird 0 – dann kürzen und /"
                 f"{prefix} anhängen.",
            given=[("Präfixlänge", f"/{prefix}")],
        )

    def _make_interface_id(self, difficulty: str, rng: random.Random) -> Task:
        groups = [0x2001, 0x0DB8, rng.randint(1, 0xFFFF), rng.randint(1, 0xFFFF)]
        if difficulty == "leicht":
            groups += [0, 0, 0, rng.randint(1, 0xFFFF)]
        elif difficulty == "mittel":
            groups += [rng.randint(0, 0xFFF), 0, rng.randint(1, 0xFFF), rng.randint(1, 0xFFFF)]
        else:
            groups += [rng.randint(1, 0xFFFF) if rng.random() < 0.7 else 0 for _ in range(4)]
            if all(g == 0 for g in groups[4:]):
                groups[7] = 1
        expected = iid_text(groups)
        return Task(
            kind="interface_id", difficulty=difficulty, title="Interface-ID bestimmen",
            question="Welche Interface-ID (die letzten 64 Bit) steckt in dieser /64-Adresse?",
            display=compress(groups), ip=groups_to_int(groups), prefix=64,
            fields=[Field("iid", "Interface-ID (4 Gruppen)", placeholder_for("ipv6_iid", expected), "ipv6_iid", expected)],
            hint="Erst ausschreiben, dann in der Mitte teilen: Die ersten vier Gruppen sind der /64-Präfix, "
                 "die letzten vier die Interface-ID.",
            given=[("Präfixlänge", "/64")],
        )

    def _make_typ(self, difficulty: str, rng: random.Random) -> Task:
        groups, kind = self._typed_groups(rng, difficulty)
        return Task(
            kind="typ", difficulty=difficulty, title="Adresstyp erkennen",
            question="Um welchen Adresstyp handelt es sich?",
            display=compress(groups), ip=groups_to_int(groups),
            fields=[Field("typ", "Adresstyp", "", "choice", kind, choices=list(TYPE_CHOICES))],
            hint="Die erste Gruppe verrät den Typ: 2000–3fff global, fe80–febf Link-Local, fc00–fdff Unique Local, "
                 "ff… Multicast, ::1 Loopback.",
        )

    def _make_subnetz(self, difficulty: str, rng: random.Random) -> Task:
        base = [0x2001, 0x0DB8, rng.randint(1, 0xFFFF), 0, 0, 0, 0, 0]
        k = rng.randint(1, 15) if difficulty == "leicht" else (rng.randint(16, 255) if difficulty == "mittel" else rng.randint(256, 65535))
        sub = list(base)
        sub[3] = k
        expected = f"{compress(sub)}/64"
        return Task(
            kind="subnetz", difficulty=difficulty, title="Subnetz aus einem /48 bilden",
            question=f"Das /48-Netz wird in /64-Subnetze geteilt. Wie lautet der Präfix von Subnetz Nr. {k} "
                     f"(Subnetz-ID = Nummer in Hex, Nr. 0 ist das erste)?",
            display=f"{compress(base)}/48", ip=groups_to_int(base), prefix=48, subnet_index=k,
            fields=[Field("praefix", "Subnetz-Präfix (/64)", placeholder_for("ipv6_prefix", expected), "ipv6_prefix", expected, strict=True)],
            hint="Die Subnetz-ID ist die vierte Gruppe (16 Bit). Die Nummer dezimal → hexadezimal umrechnen "
                 "(wiederholt durch 16 teilen) und dort eintragen; Rest bleibt 0.",
            given=[("Anzahl Subnetze", "65.536 (16 Bit)"), ("Gesuchtes Subnetz", f"Nr. {k}")],
        )

    def _make_anzahl(self, difficulty: str, rng: random.Random) -> Task:
        pairs = {
            "leicht": [(48, 64), (56, 64), (60, 64)],
            "mittel": [(48, 64), (56, 64), (32, 48), (48, 56), (56, 60)],
            "schwer": [(32, 48), (48, 52), (40, 48), (44, 64), (52, 64), (32, 64)],
        }[difficulty]
        old, new = rng.choice(pairs)
        expected = str(2 ** (new - old))
        return Task(
            kind="anzahl", difficulty=difficulty, title="Anzahl Subnetze",
            question=f"Ein /{old}-Präfix wird in /{new}-Subnetze aufgeteilt. Wie viele Subnetze entstehen?",
            display=f"/{old}  →  /{new}", prefix=old, subnet_count=new,
            fields=[Field("anzahl", "Anzahl Subnetze", placeholder_for("int", expected), "int", expected)],
            hint=f"Differenz der Präfixlängen = Anzahl der Subnetz-Bits: {new} − {old} = {new - old}. Anzahl = 2 hoch diese Bits – "
                 "in IPv6 wird nichts abgezogen.",
            given=[("Rechenweg", "2^(neu − alt)")],
        )

    def _make_eui64(self, difficulty: str, rng: random.Random) -> Task:
        mac = [rng.randint(0, 0xFF) & 0xFE] + [rng.randint(0, 0xFF) for _ in range(5)]  # Unicast-MAC
        if difficulty == "leicht":
            mac[0] &= 0xFC  # U/L-Bit 0 -> nach dem Kippen 1 (klassischer Lehrbuchfall)
        expected = iid_text([0, 0, 0, 0] + eui64_groups(mac))
        return Task(
            kind="eui64", difficulty=difficulty, title="Interface-ID aus MAC-Adresse (EUI-64)",
            question="Bilde aus der MAC-Adresse die Interface-ID nach dem modifizierten EUI-64-Verfahren.",
            display=mac_text(mac).upper(), ip=int("".join(f"{b:02x}" for b in mac), 16),
            fields=[Field("iid", "Interface-ID (4 Gruppen)", placeholder_for("ipv6_iid", expected), "ipv6_iid", expected)],
            hint="MAC in der Mitte teilen, ff:fe einfügen, dann im ersten Byte das zweitniedrigste Bit (Wert 2) kippen: "
                 "hex → binär → Bit umdrehen → hex.",
            given=[("Verfahren", "modifiziertes EUI-64"), ("Ergebnis", "64 Bit = 4 Gruppen")],
        )

    # ------------------------------------------------------------------ Lösungswege
    def solve(self, task: Task) -> Solution:
        return getattr(self, f"_solve_{task.kind}")(task)

    def _solve_kuerzen(self, task: Task) -> Solution:
        groups = int_to_groups(task.ip)
        short = [f"{g:x}" for g in groups]
        runs = zero_runs(groups)
        best = longest_zero_run(groups)
        if runs:
            run_text = ", ".join(f"Gruppe {s + 1}" + (f"–{s + l}" if l > 1 else "") + f" ({l})" for s, l in runs)
        else:
            run_text = "keine"
        if best:
            s, l = best
            rule = (f"Die längste Folge ist Gruppe {s + 1}–{s + l} mit {l} Nullgruppen"
                    + (" – bei Gleichstand gilt die erste" if sum(1 for _, ln in runs if ln == l) > 1 else "")
                    + f". Sie wird zu {mono('::')}." + (" Einzelne Nullgruppen bleiben als „0“ stehen." if any(l2 == 1 for _, l2 in runs) else ""))
        else:
            rule = "Es gibt keine Folge aus mindestens zwei Nullgruppen – „::“ darf nicht verwendet werden; einzelne Nullgruppen bleiben „0“."
        result = compress(groups)
        steps = [
            Step("Führende Nullen streichen",
                 "In jeder Gruppe fallen die führenden Nullen weg (eine Gruppe „0000“ wird zu „0“):<br>"
                 f"{mono(full_form(groups))}<br>→ {mono(':'.join(short))}"),
            Step("Nullgruppen finden",
                 f"Folgen aus Nullgruppen: {run_text}."),
            Step("Längste Nullfolge durch :: ersetzen", rule),
            Step("Regeln prüfen",
                 "Nur ein einziges „::“ pro Adresse, Kleinbuchstaben, keine führenden Nullen – so ist die Schreibweise eindeutig (RFC 5952)."),
            Step("Ergebnis", mono(result)),
        ]
        return Solution({"kurz": result}, result, steps)

    def _solve_ausschreiben(self, task: Task) -> Solution:
        groups = int_to_groups(task.ip)
        short_text = compress(groups)
        present = [p for p in short_text.replace("::", ":").split(":") if p]
        missing = 8 - len(present)
        has_dc = "::" in short_text
        steps = [
            Step("Gruppen zählen",
                 f"{mono(short_text)} enthält {len(present)} ausgeschriebene {'Gruppe' if len(present) == 1 else 'Gruppen'}"
                 + (f"; „::“ steht also für {missing} fehlende Nullgruppen." if has_dc else "; es fehlt keine Gruppe.")),
            Step(":: auflösen",
                 (f"Für „::“ werden {missing} × „0“ eingesetzt:<br>{mono(':'.join(f'{g:x}' for g in groups))}" if has_dc
                  else f"Kein „::“ vorhanden – die acht Gruppen stehen bereits da:<br>{mono(':'.join(f'{g:x}' for g in groups))}")),
            Step("Auf vier Stellen auffüllen",
                 "Jede Gruppe bekommt vorne so viele Nullen, dass sie vier Hex-Ziffern hat:<br>"
                 + "<br>".join(f"{g:x} → {g:04x}" for g in groups if len(f"{g:x}") < 4)
                 if any(len(f"{g:x}") < 4 for g in groups) else "Alle Gruppen haben bereits vier Ziffern."),
            Step("Zusammensetzen", mono(full_form(groups))),
            Step("Ergebnis", f"{mono(full_form(groups))} – 8 Gruppen × 16 Bit = 128 Bit."),
        ]
        return Solution({"voll": full_form(groups)}, full_form(groups), steps)

    def _solve_praefix(self, task: Task) -> Solution:
        groups = int_to_groups(task.ip)
        prefix = task.prefix
        full_groups, rest_bits = divmod(prefix, 16)
        net = network_of(groups, prefix)
        result = f"{compress(net)}/{prefix}"
        if rest_bits:
            g = groups[full_groups]
            kept_hex = rest_bits // 4
            kept_digits = f"{g:04x}"[:kept_hex]
            partial = (f"Gruppe {full_groups + 1} = {g:04x}: Die ersten {rest_bits} Bit bleiben"
                       + (f" (= die {'erste Hex-Ziffer' if kept_hex == 1 else f'ersten {kept_hex} Hex-Ziffern'} „{kept_digits}“)"
                          if rest_bits % 4 == 0 else " (bitweise maskieren)")
                       + f", der Rest wird 0 → {net[full_groups]:04x}.")
        else:
            partial = f"Die Grenze liegt genau zwischen Gruppe {full_groups} und {full_groups + 1} – keine Teilgruppe."
        steps = [
            Step("Präfixlänge in Gruppen umrechnen",
                 f"/{prefix} = {prefix} Bit = {full_groups} volle Gruppen (je 16 Bit)"
                 + (f" + {rest_bits} Bit der nächsten Gruppe." if rest_bits else ".")),
            Step("Adresse ausschreiben", mono(full_form(groups))),
            Step("Netzanteil behalten, Hostanteil nullen",
                 f"Die ersten {full_groups} Gruppen bleiben unverändert. {partial}<br>"
                 f"Alle Gruppen dahinter werden 0000:<br>{mono(full_form(net))}"),
            Step("Kürzen", f"{mono(full_form(net))} → {mono(compress(net))}"),
            Step("Ergebnis", f"{mono(result)} – Präfix immer mit Länge angeben."),
        ]
        return Solution({"praefix": result}, result, steps)

    def _solve_interface_id(self, task: Task) -> Solution:
        groups = int_to_groups(task.ip)
        iid = iid_text(groups)
        steps = [
            Step("Aufteilung bei /64",
                 "Eine /64-Adresse besteht aus 64 Bit Netzpräfix (vier Gruppen) und 64 Bit Interface-ID (vier Gruppen)."),
            Step("Adresse ausschreiben", mono(full_form(groups))),
            Step("In der Mitte teilen",
                 f"Präfix: {mono(':'.join(f'{g:04x}' for g in groups[:4]))}<br>"
                 f"Interface-ID: {mono(':'.join(f'{g:04x}' for g in groups[4:]))}"),
            Step("Führende Nullen kürzen",
                 f"{mono(':'.join(f'{g:04x}' for g in groups[4:]))} → {mono(iid)}"),
            Step("Ergebnis",
                 f"Interface-ID {mono(iid)} im Netz {mono(compress(network_of(groups, 64)) + '/64')}."),
        ]
        return Solution({"iid": iid}, iid, steps)

    def _solve_typ(self, task: Task) -> Solution:
        groups = int_to_groups(task.ip)
        kind = address_type(groups)
        name, rng_text, desc = TYPES.get(kind, ("Sonstige", "–", "–"))
        first = f"{groups[0]:04x}"
        steps = [
            Step("Erste Gruppe anschauen",
                 f"{mono(compress(groups))} beginnt mit {mono(first)}."),
            Step("Bereiche kennen",
                 "<br>".join(f"{TYPES[k][1]} → {TYPES[k][0]}" for k in ("gua", "linklocal", "ula", "multicast", "loopback"))),
            Step("Zuordnen",
                 f"{mono(first)} liegt im Bereich {rng_text}." if kind != "loopback"
                 else f"{mono(compress(groups))} ist genau die Loopback-Adresse ::1."),
            Step("Bedeutung", f"{name}: {desc}."),
            Step("Ergebnis", mono(name)),
        ]
        return Solution({"typ": kind}, name, steps)

    def _solve_subnetz(self, task: Task) -> Solution:
        base = int_to_groups(task.ip)
        k = task.subnet_index or 0
        sub = list(base)
        sub[3] = k
        result = f"{compress(sub)}/64"
        div_lines, remainders, m = [], [], k
        while m > 0:
            r = m % 16
            remainders.append(r)
            div_lines.append(f"{m} ÷ 16 = {m // 16} Rest {r}" + (f" (= {HEX[r]})" if r >= 10 else ""))
            m //= 16
        hex_k = f"{k:x}"
        steps = [
            Step("Aufbau erkennen",
                 f"{mono(compress(base) + '/48')}: 48 Bit Netz (drei Gruppen) + 16 Bit Subnetz-ID (vierte Gruppe) + 64 Bit Interface-ID. "
                 f"Mit 16 Bit sind 2<sup>16</sup> = 65.536 Subnetze möglich."),
            Step("Subnetznummer in Hex umrechnen",
                 (("<br>".join(div_lines) + f"<br>Reste von unten nach oben: {mono(hex_k)}") if div_lines else "Nr. 0 → 0")
                 + f" (dezimal {k} = hex {hex_k})."),
            Step("In die vierte Gruppe eintragen",
                 f"{mono(':'.join(f'{g:04x}' for g in sub[:4]))} – die Interface-ID bleibt 0."),
            Step("Kürzen und Präfixlänge anhängen",
                 f"{mono(full_form(sub))} → {mono(compress(sub))} → {mono(result)}"),
            Step("Ergebnis", f"Subnetz Nr. {k}: {mono(result)}"),
        ]
        return Solution({"praefix": result}, result, steps)

    def _solve_anzahl(self, task: Task) -> Solution:
        old, new = task.prefix, task.subnet_count or task.prefix
        bits = new - old
        count = 2 ** bits
        steps = [
            Step("Präfixlängen vergleichen",
                 f"Alt /{old}, neu /{new}. Die Differenz {new} − {old} = {mono(str(bits))} Bit steht für die Subnetz-Nummerierung zur Verfügung."),
            Step("Zweierpotenz bilden",
                 f"Jedes zusätzliche Bit verdoppelt die Anzahl: 2<sup>{bits}</sup> = {mono(f'{count:,}'.replace(',', '.'))}."),
            Step("Kein Abzug",
                 "Anders als bei IPv4 gibt es keine Broadcast-Adresse, und bei der Anzahl der Subnetze wird nichts abgezogen. "
                 "(Innerhalb eines /64 ist nur die Interface-ID 0 als Subnet-Router-Anycast reserviert.)"),
            Step("Einordnen",
                 f"Typisch: ein /{old} {prefix_role(old)}, jedes /{new} {prefix_role(new)}."),
            Step("Ergebnis", f"{mono(f'{count:,}'.replace(',', '.'))} Subnetze."),
        ]
        return Solution({"anzahl": str(count)}, f"{count} Subnetze", steps)

    def _solve_eui64(self, task: Task) -> Solution:
        mac = [(task.ip >> (8 * (5 - i))) & 0xFF for i in range(6)]
        first = mac[0]
        flipped = first ^ 0x02
        groups = eui64_groups(mac)
        iid = iid_text([0, 0, 0, 0] + groups)
        left = ":".join(f"{b:02x}" for b in mac[:3])
        right = ":".join(f"{b:02x}" for b in mac[3:])
        steps = [
            Step("MAC-Adresse halbieren",
                 f"{mono(mac_text(mac))} → {mono(left)} | {mono(right)} (je 24 Bit)."),
            Step("ff:fe einfügen",
                 f"Zwischen die Hälften kommen die 16 Bit ff:fe → {mono(left + ':ff:fe:' + right)} (jetzt 64 Bit)."),
            Step("U/L-Bit kippen",
                 f"Im ersten Byte wird das zweitniedrigste Bit (Wert 2) umgedreht: {mono(f'{first:02x}')} = {first:08b} → "
                 f"{flipped:08b} = {mono(f'{flipped:02x}')}."),
            Step("In vier Gruppen schreiben",
                 f"{mono(':'.join(f'{g:04x}' for g in groups))}"
                 + (f" → führende Nullen weg: {mono(iid)}" if ":".join(f"{g:04x}" for g in groups) != iid
                    else " – keine führenden Nullen, nichts zu kürzen.")),
            Step("Ergebnis",
                 f"Interface-ID {mono(iid)}; die Link-Local-Adresse wäre {mono(compress([0xFE80, 0, 0, 0] + groups))}."),
        ]
        return Solution({"iid": iid}, iid, steps)

    # ------------------------------------------------------------------ Kontrolle
    def verify(self, task: Task) -> bool:
        import ipaddress

        expected = {f.key: f.expected for f in task.fields}
        kind = task.kind
        if kind == "kuerzen":
            return expected["kurz"] == ipaddress.IPv6Address(task.ip).compressed
        if kind == "ausschreiben":
            return expected["voll"] == ipaddress.IPv6Address(task.ip).exploded
        if kind == "praefix":
            net = ipaddress.IPv6Network((task.ip, task.prefix), strict=False)
            return expected["praefix"] == f"{net.network_address.compressed}/{task.prefix}"
        if kind == "interface_id":
            low = task.ip & ((1 << 64) - 1)
            return expected["iid"] == ":".join(f"{(low >> (16 * (3 - i))) & 0xFFFF:x}" for i in range(4))
        if kind == "typ":
            addr = ipaddress.IPv6Address(task.ip)
            checks = {
                "gua": (int(addr) >> 125) == 1,
                "linklocal": addr.is_link_local,
                "ula": (int(addr) >> 121) == 0x7E,  # fc00::/7
                "multicast": addr.is_multicast,
                "loopback": addr.is_loopback,
            }
            return checks.get(expected["typ"], False)
        if kind == "subnetz":
            base = ipaddress.IPv6Network((task.ip, 48), strict=False)
            sub = list(base.subnets(new_prefix=64))[task.subnet_index or 0]
            return expected["praefix"] == f"{sub.network_address.compressed}/64"
        if kind == "anzahl":
            return int(expected["anzahl"]) == 2 ** ((task.subnet_count or 0) - task.prefix)
        if kind == "eui64":
            mac = [(task.ip >> (8 * (5 - i))) & 0xFF for i in range(6)]
            octets = [mac[0] ^ 0x02] + mac[1:3] + [0xFF, 0xFE] + mac[3:]
            iid_int = int("".join(f"{b:02x}" for b in octets), 16)
            addr = ipaddress.IPv6Address((0xFE80 << 112) | iid_int)
            groups = addr.exploded.split(":")[4:]
            return expected["iid"] == ":".join(f"{int(g, 16):x}" for g in groups)
        return False
