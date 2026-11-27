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


def _groups_text(n: int) -> str:
    return "eine volle Gruppe" if n == 1 else f"{n} volle Gruppen"


def _bits16(value: int) -> str:
    """16 Bit in Vierergruppen (eine pro Hex-Ziffer), z. B. 1011 1100 1111 1001."""
    text = f"{value:016b}"
    return " ".join(text[i:i + 4] for i in range(0, 16, 4))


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
    if 0xFEC0 <= first <= 0xFEFF:
        return "sitelocal"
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
    "sitelocal": ("Site-Local (veraltet)", "fec0::/10 (erste Gruppe fec0–feff)",
                  "früher für standortinterne Adressen gedacht, seit 2004 abgeschafft (RFC 3879) – heute nimmt man Unique Local"),
}
TYPE_CHOICES = [("gua", "Global Unicast"), ("linklocal", "Link-Local"), ("ula", "Unique Local"),
                ("multicast", "Multicast"), ("loopback", "Loopback"), ("sitelocal", "Site-Local (veraltet)")]

# Multicast-Scope = vierte Hex-Ziffer (RFC 4291): Code -> (Antwortschlüssel, Name, Reichweite)
SCOPES: dict[int, tuple[str, str, str]] = {
    0x1: ("interface_local", "Interface-Local", "nur die eigene Schnittstelle (Multicast-Loopback)"),
    0x2: ("link_local", "Link-Local", "das eigene Netzsegment – Router leiten nicht weiter"),
    0x5: ("site_local", "Site-Local", "der ganze Standort"),
    0x8: ("org_local", "Organization-Local", "die ganze Organisation, auch über mehrere Standorte"),
    0xE: ("global", "Global", "weltweit, also das Internet"),
}
SCOPE_CHOICES = [(key, name) for key, name, _ in SCOPES.values()]
SCOPE_CODE = {key: code for code, (key, _, _) in SCOPES.items()}
FLAG_TEXT = {
    0x0: "0 = fest vergebene, bekannte Gruppe (well-known)",
    0x1: "1 = T-Flag: vorübergehend vergebene Gruppe",
    0x3: "3 = P- und T-Flag: aus einem Unicast-Präfix abgeleitete Gruppe (RFC 3306)",
}
WELL_KNOWN_GROUPS = {
    (0xFF02, 1): "alle Knoten im Link", (0xFF02, 2): "alle Router im Link", (0xFF01, 1): "alle Knoten der Schnittstelle",
    (0xFF05, 0x10003): "alle DHCPv6-Server am Standort", (0xFF02, 0xFB): "mDNS", (0xFF0E, 0x101): "NTP-Server weltweit",
    (0xFF05, 2): "alle Router am Standort", (0xFF08, 0x10003): "DHCPv6-Server der Organisation",
}
SOLICITED_PREFIX = [0xFF02, 0, 0, 0, 0, 1, 0xFF00, 0]  # ff02::1:ff00:0/104


def solicited_node(groups: list[int]) -> list[int]:
    """Solicited-Node-Multicast-Adresse: ff02::1:ff + die letzten 24 Bit der Unicast-Adresse."""
    return [0xFF02, 0, 0, 0, 0, 1, 0xFF00 | (groups[6] & 0xFF), groups[7]]


def range_text(prefix: int) -> tuple[int, int]:
    """(volle Gruppen, Bits in der angebrochenen Gruppe) einer Präfixlänge."""
    return divmod(prefix, 16)


# ----------------------------------------------------------------------------
# Unterkategorien
# ----------------------------------------------------------------------------

TYPE_VARIANTS: dict[str, tuple[str, str]] = {
    "gua": ("Schwerpunkt Global Unicast", "2000::/3 – daneben ff0e::, fd00::, fe80::"),
    "linklocal": ("Schwerpunkt Link-Local", "fe80::/10 – daneben ff02::, fc00::/7, fec0::/10"),
    "ula": ("Schwerpunkt Unique Local", "fc00::/7 – daneben fe80::, fec0::, 2001:db8::"),
    "multicast": ("Schwerpunkt Multicast", "ff00::/8 – daneben fe80::, fd00::, ::1"),
    "loopback": ("Schwerpunkt Loopback", "::1 – daneben fe80::1, ff02::1, 2001:db8::1"),
}
EUI64_VARIANTS: dict[str, tuple[str, str]] = {
    "iid": ("Interface-ID", "MAC → Interface-ID"),
    "linklocal": ("Link-Local-Adresse bilden", "fe80:: + Interface-ID"),
    "slaac": ("Adresse per SLAAC mit /64-Präfix", "Präfix + Interface-ID"),
    "mac": ("rückwärts: MAC aus Interface-ID", "ff:fe streichen, Bit zurückkippen"),
}
KUERZEN_VARIANTS: dict[str, tuple[str, str]] = {
    "eine": ("eine Nullfolge", "genau eine Folge aus Nullgruppen wird ::"),
    "einzeln": ("nur einzelne Nullgruppen (kein ::)", "„::“ ist hier nicht erlaubt"),
    "mehrere": ("mehrere Folgen / Gleichstand", "längste bzw. erste Folge wird ::"),
}
PRAEFIX_VARIANTS: dict[str, tuple[str, str]] = {
    "gruppe": ("Gruppengrenze (/16, /32, /48, /64)", "ganze Gruppen behalten"),
    "nibble": ("Nibble-Grenze (/52, /56, /60)", "ganze Hex-Ziffern behalten"),
    "bit": ("mitten im Nibble (z. B. /50, /58, /61)", "eine Hex-Ziffer bitweise maskieren"),
}
PRAEFIX_PREFIXES: dict[str, list[int]] = {
    "gruppe": [16, 32, 48, 64],
    "nibble": [52, 56, 60],
    "bit": [p for p in range(41, 64) if p % 4],
}
SUBNETZ_VARIANTS: dict[str, tuple[str, str]] = {
    "48_64": ("/48 → /64", "Subnetz-ID = ganze 4. Gruppe"),
    "56_64": ("/56 → /64", "Subnetz-ID = letzte zwei Hex-Ziffern"),
    "48_56": ("/48 → /56", "Subnetz-ID = erste zwei Hex-Ziffern"),
    "48_52": ("/48 → /52", "Subnetz-ID = erste Hex-Ziffer"),
}
SUBNETZ_SHAPES: dict[str, tuple[int, int]] = {"48_64": (48, 64), "56_64": (56, 64), "48_56": (48, 56), "48_52": (48, 52)}
VARIANTS: dict[str, dict[str, tuple[str, str]]] = {
    "kuerzen": KUERZEN_VARIANTS,
    "praefix": PRAEFIX_VARIANTS,
    "typ": TYPE_VARIANTS,
    "subnetz": SUBNETZ_VARIANTS,
    "eui64": EUI64_VARIANTS,
}


def kuerzen_variant(groups: list[int]) -> str:
    """Unterkategorie beim Kürzen: Anzahl der Folgen aus mindestens zwei Nullgruppen."""
    long_runs = sum(1 for _, length in zero_runs(groups) if length >= 2)
    return "einzeln" if long_runs == 0 else ("eine" if long_runs == 1 else "mehrere")


def praefix_variant(prefix: int) -> str:
    """Unterkategorie einer IPv6-Präfixlänge: Gruppen-, Nibble- oder Bitgrenze."""
    return "gruppe" if prefix % 16 == 0 else ("nibble" if prefix % 4 == 0 else "bit")


def _zero_patterns() -> dict[str, list[list[int]]]:
    """Alle Muster für die sechs Gruppen hinter 2001:db8 (1 = Gruppe ≠ 0), nach Unterkategorie sortiert."""
    result: dict[str, list[list[int]]] = {key: [] for key in KUERZEN_VARIANTS}
    for bits in range(1, 63):  # weder nur Nullen noch ganz ohne Null
        pattern = [(bits >> i) & 1 for i in range(6)]
        result[kuerzen_variant([1, 1] + pattern)].append(pattern)
    return result


ZERO_PATTERNS = _zero_patterns()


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


def normalize_mac(text: str, strict: bool = False) -> str | None:
    """MAC-Adresse mit „:“, „-“, Cisco-Punkten oder ohne Trenner -> 'aa:bb:cc:dd:ee:ff'."""
    t = text.strip().lower().replace(" ", "")
    digits = t.replace(":", "").replace("-", "").replace(".", "")
    if len(digits) != 12 or any(c not in HEX for c in digits):
        return None
    if ":" in t or "-" in t:
        parts = t.split(":" if ":" in t else "-")
        if len(parts) != 6 or any(len(part) != 2 for part in parts):
            return None
    elif "." in t:
        parts = t.split(".")
        if len(parts) != 3 or any(len(part) != 4 for part in parts):
            return None
    return ":".join(digits[i:i + 2] for i in range(0, 12, 2))


register_field_kind("ipv6", r"^[0-9a-fA-F: ]{0,45}$", ["2001:db8::1", "fe80::1"], normalize_ipv6)
register_field_kind("ipv6_full", r"^[0-9a-fA-F: ]{0,45}$", ["2001:0db8:0000:0000:0000:0000:0000:0001"], normalize_ipv6_full)
register_field_kind("ipv6_prefix", r"^[0-9a-fA-F:/ ]{0,49}$", ["2001:db8::/32", "2001:db8:1::/48"], normalize_ipv6_prefix)
register_field_kind("ipv6_iid", r"^[0-9a-fA-F: ]{0,25}$", ["1:2:3:4", "2aa:ff:fe11:2233"], normalize_iid)
register_field_kind("mac", r"^[0-9a-fA-F:.\- ]{0,17}$", ["00:1a:2b:3c:4d:5e", "02-00-5e-10-00-01"], normalize_mac)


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
        "typ": ("Adresstyp erkennen", "Global, Link-Local, ULA, Multicast, Loopback, Site-Local"),
        "subnetz": ("Subnetz bilden", "Subnetz Nr. k aus einem /48 oder /56"),
        "anzahl": ("Anzahl Subnetze", "2^(neuer − alter Präfix)"),
        "eui64": ("EUI-64 aus MAC", "Interface-ID, Link-Local, SLAAC, rückwärts"),
        "solicited_node": ("Solicited-Node-Adresse", "ff02::1:ff + letzte 24 Bit"),
        "mc_scope": ("Multicast-Scope", "Reichweite aus der 4. Hex-Ziffer"),
        "bereich6": ("Erste und letzte Adresse", "Adressbereich eines Präfixes"),
        "im_praefix": ("Liegt im Präfix?", "Adresse und Präfix vergleichen"),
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
        "solicited_node": "Solicited-Node",
        "mc_scope": "MC-Scope",
        "bereich6": "Bereich",
        "im_praefix": "Im Präfix?",
    }
    default_kinds_by_difficulty = {
        "leicht": ["kuerzen", "ausschreiben", "typ", "interface_id"],
        "mittel": ["kuerzen", "ausschreiben", "praefix", "interface_id", "typ", "subnetz", "anzahl"],
        "schwer": ["kuerzen", "ausschreiben", "praefix", "interface_id", "typ", "subnetz", "anzahl", "eui64",
                   "solicited_node", "mc_scope", "bereich6", "im_praefix"],
    }
    difficulty_help = ("Leicht: eine Nullfolge, Präfix /64 · Mittel: einzelne Nullgruppen, /48–/64 · "
                       "Schwer: mehrere Nullfolgen (RFC-5952-Regeln), /32–/64, EUI-64.")
    variants = VARIANTS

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
        if difficulty == "leicht":
            pool = ["gua", "linklocal", "multicast", "loopback"]
        elif difficulty == "mittel":
            pool = ["gua", "linklocal", "ula", "multicast", "loopback"]
        else:
            pool = list(TYPES)  # inkl. Site-Local (veraltet)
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
        elif kind == "sitelocal":
            groups = [rng.choice([0xFEC0, 0xFED1, 0xFEFF]), 0, 0, rng.randint(1, 0xFFFF)] + tail
        else:
            groups = [0, 0, 0, 0, 0, 0, 0, 1]
        return groups, kind

    @staticmethod
    def _type_example(rng: random.Random, kind: str) -> list[int]:
        """Adresse eines Typs, gestreut über seinen ganzen Bereich (für Schwerpunkt-Aufgaben)."""
        def r16() -> int:
            return rng.randint(0, 0xFFFF)

        if kind == "gua":
            return [rng.randint(0x2000, 0x3FFF), r16(), r16(), rng.choice([0, r16()])] + [r16() for _ in range(4)]
        if kind == "linklocal":
            middle = [0, 0, 0] if rng.random() < 0.7 else [r16(), r16(), r16()]
            return [rng.randint(0xFE80, 0xFEBF)] + middle + [r16() for _ in range(4)]
        if kind == "ula":
            first = rng.randint(0xFD00, 0xFDFF) if rng.random() < 0.75 else rng.randint(0xFC00, 0xFCFF)
            return [first, r16(), r16(), r16()] + [r16() for _ in range(4)]
        if kind == "multicast":
            first = 0xFF00 | (rng.choice([0, 0, 0, 1, 3]) << 4) | rng.choice([1, 2, 2, 2, 4, 5, 8, 0xE])
            tail = rng.choice([[0, 0, 0, 0, 0, 1], [0, 0, 0, 0, 0, 2], [0, 0, 0, 0, 1, 3], [0, 0, 0, 0, 0, 0xFB],
                               [0, 0, 0, 0, 0, 0x101], [0, 0, 0, 1, 0xFF00 | rng.randint(0, 0xFF), r16()]])
            return [first, 0] + tail
        if kind == "sitelocal":
            return [rng.randint(0xFEC0, 0xFEFF), 0, 0, rng.randint(1, 0xFFFF)] + [r16() for _ in range(4)]
        return [0, 0, 0, 0, 0, 0, 0, 1]

    def _type_confuser(self, rng: random.Random, focus: str) -> tuple[list[int], str]:
        """Verwechslungskandidat zum Schwerpunkt (anderer Typ, der ähnlich aussieht)."""
        if focus == "loopback":  # andere Adressen, die auf ::1 enden
            return rng.choice([
                ([0xFE80, 0, 0, 0, 0, 0, 0, 1], "linklocal"),
                ([0xFF02, 0, 0, 0, 0, 0, 0, 1], "multicast"),
                ([0x2001, 0x0DB8, 0, 0, 0, 0, 0, 1], "gua"),
                ([0xFD00 | rng.randint(0, 0xFF), rng.randint(0, 0xFFFF), rng.randint(0, 0xFFFF), 0, 0, 0, 0, 1], "ula"),
            ])
        options = {
            "gua": ["ff0e", "ula", "linklocal", "sitelocal"],
            "linklocal": ["ff02", "ula", "sitelocal", "gua"],
            "ula": ["linklocal", "sitelocal", "multicast", "gua"],
            "multicast": ["linklocal", "ula", "sitelocal", "loopback"],
        }[focus]
        pick = rng.choice(options)
        if pick == "ff0e":  # Multicast mit globalem Scope – „global“, aber kein Global Unicast
            return [0xFF0E, 0, 0, 0, 0, 0, rng.randint(0, 0xFF), rng.randint(1, 0xFFFF)], "multicast"
        if pick == "ff02":  # Multicast mit Link-Local-Scope – „Link-Local“, aber Multicast
            return rng.choice([[0xFF02, 0, 0, 0, 0, 0, 0, rng.choice([1, 2, 0xFB])],
                               [0xFF02, 0, 0, 0, 0, 1, 0xFF00 | rng.randint(0, 0xFF), rng.randint(0, 0xFFFF)]]), "multicast"
        return self._type_example(rng, pick), pick

    # ------------------------------------------------------------------ Aufgaben
    def make(self, kind: str, difficulty: str, rng: random.Random, variant: str = "") -> Task:
        maker = getattr(self, f"_make_{kind}")
        return maker(difficulty, rng, variant) if kind in self.variants else maker(difficulty, rng)

    def _make_kuerzen(self, difficulty: str, rng: random.Random, variant: str = "") -> Task:
        if variant in ZERO_PATTERNS:
            # gewählte Unterkategorie hat Vorrang vor der Schwierigkeit
            pattern = rng.choice(ZERO_PATTERNS[variant])
            groups = [0x2001, 0x0DB8] + [self._rand_group(rng, small=rng.random() < 0.4) if bit else 0 for bit in pattern]
        else:
            groups = self._gua_groups(rng, difficulty)
        expected = compress(groups)
        return Task(
            kind="kuerzen", variant=kuerzen_variant(groups), difficulty=difficulty, title="IPv6-Adresse kürzen",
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

    def _make_praefix(self, difficulty: str, rng: random.Random, variant: str = "") -> Task:
        if variant in PRAEFIX_PREFIXES:
            prefix = rng.choice(PRAEFIX_PREFIXES[variant])
        else:
            prefix = 64 if difficulty == "leicht" else rng.choice([48, 56, 64] if difficulty == "mittel" else [32, 48, 52, 56, 60, 64])
        groups = [0x2001, 0x0DB8] + [rng.randint(1, 0xFFFF) for _ in range(6)]
        net = network_of(groups, prefix)
        expected = f"{compress(net)}/{prefix}"
        return Task(
            kind="praefix", variant=praefix_variant(prefix), difficulty=difficulty, title="Netzpräfix bestimmen",
            question=f"Zu welchem Netzpräfix gehört diese Adresse? Gib den Präfix mit Länge an (…/{prefix}).",
            display=f"{compress(groups)}", ip=groups_to_int(groups), prefix=prefix,
            fields=[Field("praefix", "Netzpräfix", placeholder_for("ipv6_prefix", expected), "ipv6_prefix", expected, strict=True)],
            hint=f"/{prefix} = {_groups_text(prefix // 16)}" + (f" + {prefix % 16} Bit der nächsten Gruppe" if prefix % 16 else "")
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

    def _make_typ(self, difficulty: str, rng: random.Random, variant: str = "") -> Task:
        display = ""
        if variant in TYPE_VARIANTS:
            # Schwerpunkt: etwa die Hälfte hat den gewählten Typ (über den ganzen Bereich gestreut),
            # der Rest sind Verwechslungskandidaten
            if rng.random() < 0.5:
                kind = variant
                groups = self._type_example(rng, kind)
                if kind == "loopback":  # verschiedene Schreibweisen derselben Adresse
                    display = rng.choice(["::1", "0:0:0:0:0:0:0:1", full_form(groups), "0::1", "::0:1"])
            else:
                groups, kind = self._type_confuser(rng, variant)
        else:
            groups, kind = self._typed_groups(rng, difficulty)
            variant = kind if kind in TYPE_VARIANTS else ""
        return Task(
            kind="typ", variant=variant, difficulty=difficulty, title="Adresstyp erkennen",
            question="Um welchen Adresstyp handelt es sich?",
            display=display or compress(groups), ip=groups_to_int(groups),
            fields=[Field("typ", "Adresstyp", "", "choice", kind, choices=list(TYPE_CHOICES))],
            hint="Die erste Gruppe verrät den Typ: 2000–3fff global, fe80–febf Link-Local, fec0–feff Site-Local (veraltet), "
                 "fc00–fdff Unique Local, ff… Multicast, ::1 Loopback.",
        )

    def _make_subnetz(self, difficulty: str, rng: random.Random, variant: str = "") -> Task:
        if variant not in SUBNETZ_SHAPES:
            if difficulty == "leicht":
                variant = "48_64"
            elif difficulty == "mittel":
                variant = rng.choice(["48_64", "48_64", "56_64", "48_56"])
            else:
                variant = rng.choice(list(SUBNETZ_SHAPES))
        old, new = SUBNETZ_SHAPES[variant]
        bits = new - old
        base = [0x2001, 0x0DB8, rng.randint(1, 0xFFFF), 0, 0, 0, 0, 0]
        if old == 56:
            base[3] = rng.randint(1, 0xFF) << 8  # das /56 selbst liegt schon in der vierten Gruppe
        if variant == "48_64":
            k = rng.randint(1, 15) if difficulty == "leicht" else (rng.randint(16, 255) if difficulty == "mittel" else rng.randint(256, 65535))
        else:
            k = rng.randint(1, 2 ** bits - 1)  # Nr. 0 wäre das Ausgangsnetz selbst
        sub = list(base)
        sub[3] = base[3] | (k << (64 - new))
        expected = f"{compress(sub)}/{new}"
        hints = {
            "48_64": "Die Subnetz-ID ist die vierte Gruppe (16 Bit). Die Nummer dezimal → hexadezimal umrechnen "
                     "(wiederholt durch 16 teilen) und dort eintragen; Rest bleibt 0.",
            "56_64": "Bei /56 → /64 sind die letzten 8 Bit der vierten Gruppe (zwei Hex-Ziffern) die Subnetz-ID: Nummer "
                     "zweistellig in Hex umrechnen und hinten in die vierte Gruppe schreiben, vorne bleibt das /56.",
            "48_56": "Bei /48 → /56 sind die ersten 8 Bit der vierten Gruppe (zwei Hex-Ziffern) die Subnetz-ID: Nummer "
                     "zweistellig in Hex umrechnen, vorne in die vierte Gruppe schreiben, hinten bleiben zwei Nullen.",
            "48_52": "Bei /48 → /52 ist die erste Hex-Ziffer der vierten Gruppe (4 Bit) die Subnetz-ID: Nummer in Hex "
                     "umrechnen und vorne eintragen, die übrigen drei Ziffern bleiben 0.",
        }
        return Task(
            kind="subnetz", variant=variant, difficulty=difficulty, title=f"Subnetz aus einem /{old} bilden",
            question=f"Das /{old}-Netz wird in /{new}-Subnetze geteilt. Wie lautet der Präfix von Subnetz Nr. {k} "
                     f"(Subnetz-ID = Nummer in Hex, Nr. 0 ist das erste)?",
            display=f"{compress(base)}/{old}", ip=groups_to_int(base), prefix=old, subnet_index=k, subnet_count=new,
            fields=[Field("praefix", f"Subnetz-Präfix (/{new})", placeholder_for("ipv6_prefix", expected), "ipv6_prefix",
                          expected, strict=True)],
            hint=hints[variant],
            given=[("Anzahl Subnetze", f"{2 ** bits:,} ({bits} Bit)".replace(",", ".")), ("Gesuchtes Subnetz", f"Nr. {k}")],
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

    def _make_eui64(self, difficulty: str, rng: random.Random, variant: str = "") -> Task:
        if variant not in EUI64_VARIANTS:
            variant = "iid" if difficulty == "leicht" else rng.choice(
                ["iid", "linklocal", "slaac"] if difficulty == "mittel" else list(EUI64_VARIANTS))
        mac = [rng.randint(0, 0xFF) & 0xFE] + [rng.randint(0, 0xFF) for _ in range(5)]  # Unicast-MAC
        if difficulty == "leicht":
            mac[0] &= 0xFC  # U/L-Bit 0 -> nach dem Kippen 1 (klassischer Lehrbuchfall)
        iid_groups = eui64_groups(mac)
        expected = iid_text([0, 0, 0, 0] + iid_groups)
        mac_int = int("".join(f"{b:02x}" for b in mac), 16)
        if variant == "linklocal":
            address = compress([0xFE80, 0, 0, 0] + iid_groups)
            return Task(
                kind="eui64", variant=variant, difficulty=difficulty, title="Link-Local-Adresse aus MAC (EUI-64)",
                question="Welche Link-Local-Adresse bildet die Schnittstelle aus dieser MAC-Adresse "
                         "(fe80::/64 + Interface-ID nach modifiziertem EUI-64)?",
                display=mac_text(mac).upper(), ip=mac_int, prefix=64,
                fields=[Field("adresse", "Link-Local-Adresse", placeholder_for("ipv6", address), "ipv6", address)],
                hint="Erst die Interface-ID bilden: MAC teilen, ff:fe einfügen, im ersten Byte das Bit mit Wert 2 kippen. "
                     "Dann fe80:0:0:0 davorsetzen und kürzen.",
                given=[("Präfix", "fe80::/64"), ("Verfahren", "modifiziertes EUI-64")],
            )
        if variant == "slaac":
            net = [0x2001, 0x0DB8, rng.randint(1, 0xFFFF), rng.randint(0, 0xFFFF), 0, 0, 0, 0]
            address = compress(net[:4] + iid_groups)
            return Task(
                kind="eui64", variant=variant, difficulty=difficulty, title="Adresse per SLAAC (EUI-64)",
                question="Der Router kündigt dieses /64-Präfix an. Welche Adresse bildet der Host per SLAAC aus seiner "
                         "MAC-Adresse (Interface-ID nach modifiziertem EUI-64)?",
                display=mac_text(mac).upper(), ip=mac_int, ip2=groups_to_int(net), prefix=64,
                fields=[Field("adresse", "Adresse per SLAAC", placeholder_for("ipv6", address), "ipv6", address)],
                hint="Interface-ID nach EUI-64 bilden (ff:fe einfügen, im ersten Byte das Bit mit Wert 2 kippen) und hinter "
                     "die vier Gruppen des Präfixes setzen; dann kürzen.",
                given=[("Präfix (Router Advertisement)", f"{compress(net)}/64"), ("Verfahren", "modifiziertes EUI-64")],
            )
        if variant == "mac":
            mac_expected = mac_text(mac)
            return Task(
                kind="eui64", variant=variant, difficulty=difficulty, title="MAC-Adresse aus der Interface-ID",
                question="Aus welcher MAC-Adresse ist diese Interface-ID nach dem modifizierten EUI-64-Verfahren entstanden?",
                display=expected, ip=mac_int, prefix=64,
                fields=[Field("mac", "MAC-Adresse", placeholder_for("mac", mac_expected), "mac", mac_expected)],
                hint="Interface-ID ausschreiben (vier Gruppen à vier Hex-Ziffern), das ff:fe in der Mitte streichen und "
                     "im ersten Byte das Bit mit Wert 2 zurückkippen.",
                given=[("Interface-ID", "64 Bit"), ("Gesucht", "MAC-Adresse, 48 Bit")],
            )
        return Task(
            kind="eui64", variant=variant, difficulty=difficulty, title="Interface-ID aus MAC-Adresse (EUI-64)",
            question="Bilde aus der MAC-Adresse die Interface-ID nach dem modifizierten EUI-64-Verfahren.",
            display=mac_text(mac).upper(), ip=int("".join(f"{b:02x}" for b in mac), 16),
            fields=[Field("iid", "Interface-ID (4 Gruppen)", placeholder_for("ipv6_iid", expected), "ipv6_iid", expected)],
            hint="MAC in der Mitte teilen, ff:fe einfügen, dann im ersten Byte das zweitniedrigste Bit (Wert 2) kippen: "
                 "hex → binär → Bit umdrehen → hex.",
            given=[("Verfahren", "modifiziertes EUI-64"), ("Ergebnis", "64 Bit = 4 Gruppen")],
        )

    def _make_solicited_node(self, difficulty: str, rng: random.Random) -> Task:
        tail = [rng.randint(0, 0xFFFF) for _ in range(4)]
        if difficulty == "leicht":  # klassische EUI-64-Interface-ID (…ff:fe…)
            tail = eui64_groups([rng.randint(0, 0xFF) & 0xFC] + [rng.randint(0, 0xFF) for _ in range(5)])
            head = [0x2001, 0x0DB8, rng.randint(1, 0xFFFF), rng.randint(0, 0xFF)]
        elif difficulty == "mittel":
            head = rng.choice([[0x2001, 0x0DB8, rng.randint(1, 0xFFFF), rng.randint(0, 0xFFFF)], [0xFE80, 0, 0, 0],
                               [0xFD00 | rng.randint(0, 0xFF), rng.randint(0, 0xFFFF), rng.randint(0, 0xFFFF), 1]])
        else:  # auch kurze Interface-IDs: die letzten 24 Bit beginnen dann mit Nullen (::1 -> ff02::1:ff00:1)
            head = rng.choice([[0x2001, 0x0DB8, rng.randint(1, 0xFFFF), rng.randint(0, 0xFFFF)], [0xFE80, 0, 0, 0]])
            if rng.random() < 0.5:
                tail = [0, 0, rng.choice([0, rng.randint(1, 0xFF)]), rng.randint(1, 0xFFFF)]
        groups = head + tail
        expected = compress(solicited_node(groups))
        return Task(
            kind="solicited_node", difficulty=difficulty, title="Solicited-Node-Multicast-Adresse",
            question="Welcher Solicited-Node-Multicast-Gruppe tritt eine Schnittstelle mit dieser Adresse bei?",
            display=compress(groups), ip=groups_to_int(groups),
            fields=[Field("adresse", "Solicited-Node-Adresse", placeholder_for("ipv6", expected), "ipv6", expected)],
            hint="Feste Vorsilbe ff02::1:ff (das /104 ff02:0:0:0:0:1:ff00:0), dahinter kommen die letzten 24 Bit der "
                 "Adresse – das sind ihre letzten sechs Hex-Ziffern.",
            given=[("Vorsilbe", "ff02::1:ff00:0/104"), ("übernommen", "letzte 24 Bit")],
        )

    def _make_mc_scope(self, difficulty: str, rng: random.Random) -> Task:
        if difficulty == "leicht":
            groups = rng.choice([[0xFF02, 0, 0, 0, 0, 0, 0, 1], [0xFF02, 0, 0, 0, 0, 0, 0, 2], [0xFF01, 0, 0, 0, 0, 0, 0, 1],
                                 [0xFF05, 0, 0, 0, 0, 0, 1, 3], [0xFF02, 0, 0, 0, 0, 0, 0, 0xFB], [0xFF0E, 0, 0, 0, 0, 0, 0, 0x101],
                                 [0xFF05, 0, 0, 0, 0, 0, 0, 2], [0xFF08, 0, 0, 0, 0, 0, 1, 3]])
        else:
            scope = rng.choice(list(SCOPES))
            flags = 0 if difficulty == "mittel" else rng.choice([0, 1, 3])
            tail = rng.choice([[0, 0, 0, 0, 0, rng.randint(1, 0xFFFF)], [0, 0, 0, 0, rng.randint(1, 0xF), rng.randint(1, 0xFFFF)],
                               [0, 0, 0, 1, 0xFF00 | rng.randint(0, 0xFF), rng.randint(0, 0xFFFF)]])
            groups = [0xFF00 | (flags << 4) | scope, 0] + tail
            if flags == 3:  # präfixbasiert (RFC 3306): ff3s:00LL:<64-Bit-Präfix>:<Gruppen-ID>
                scope = max(scope, 2)
                groups = [0xFF30 | scope, 0x0040, 0x2001, 0x0DB8, rng.randint(1, 0xFFFF), rng.randint(0, 0xFFFF),
                          0, rng.randint(1, 0xFFFF)]
        key = SCOPES[groups[0] & 0xF][0]
        return Task(
            kind="mc_scope", difficulty=difficulty, title="Multicast-Scope bestimmen",
            question="Wie weit reicht diese Multicast-Adresse (Scope)?",
            display=compress(groups), ip=groups_to_int(groups),
            fields=[Field("scope", "Scope", "", "choice", key, choices=list(SCOPE_CHOICES))],
            hint="ff am Anfang = Multicast. Die dritte Hex-Ziffer sind Flags, die vierte Hex-Ziffer ist der Scope – "
                 "je größer die Ziffer, desto weiter reicht die Gruppe.",
        )

    @staticmethod
    def _range_prefix(difficulty: str, rng: random.Random) -> int:
        if difficulty == "leicht":
            return rng.choice([48, 64])
        if difficulty == "mittel":
            return rng.choice([32, 48, 52, 56, 60, 64])
        return rng.choice([p for p in range(41, 64) if p % 4] + [52, 56, 60])

    def _make_bereich6(self, difficulty: str, rng: random.Random) -> Task:
        prefix = self._range_prefix(difficulty, rng)
        groups = [0x2001, 0x0DB8] + [rng.randint(1, 0xFFFF) for _ in range(6)]
        net = network_of(groups, prefix)
        last = int_to_groups(groups_to_int(net) | (ALL_128 >> prefix))
        first_text, last_text = compress(net), compress(last)
        return Task(
            kind="bereich6", difficulty=difficulty, title="Erste und letzte Adresse eines Präfixes",
            question="Welche Adressen umfasst dieses Präfix? Gib die erste und die letzte Adresse an.",
            display=f"{compress(net)}/{prefix}", ip=groups_to_int(net), prefix=prefix,
            fields=[Field("erste", "Erste Adresse", placeholder_for("ipv6", first_text), "ipv6", first_text),
                    Field("letzte", "Letzte Adresse", placeholder_for("ipv6", last_text), "ipv6", last_text)],
            hint="Erste Adresse = das Präfix selbst (alle Bits hinter /n sind 0). Letzte Adresse: alle Bits hinter /n "
                 "auf 1 – volle Gruppen werden ffff, in der angebrochenen Gruppe nur die hinteren Bits der Ziffer.",
        )

    def _make_im_praefix(self, difficulty: str, rng: random.Random) -> Task:
        prefix = self._range_prefix(difficulty, rng)
        groups = [0x2001, 0x0DB8] + [rng.randint(1, 0xFFFF) for _ in range(6)]
        net = groups_to_int(network_of(groups, prefix))
        size = 1 << (128 - prefix)
        inside = rng.random() < 0.5
        if inside:
            address = net + rng.randrange(size)
        else:
            # knapp daneben: Nachbarblock oder das letzte Präfix-Bit gekippt
            neighbour = net + size if (net + 2 * size) < (1 << 128) and rng.random() < 0.5 else net - size
            address = neighbour + rng.randrange(size)
        expected = "ja" if inside else "nein"
        return Task(
            kind="im_praefix", difficulty=difficulty, title="Liegt die Adresse im Präfix?",
            question="Gehört diese Adresse zum angegebenen Präfix?",
            display=compress(int_to_groups(address)), ip=address, ip2=net, prefix=prefix,
            fields=[Field("drin", "Im Präfix?", "", "bool", expected,
                          choices=[("ja", "Ja, liegt im Präfix"), ("nein", "Nein, liegt außerhalb")])],
            hint="Nur die ersten n Bit zählen: Adresse und Präfix bis zur Präfixlänge vergleichen – volle Gruppen direkt, "
                 "in der angebrochenen Gruppe die Hex-Ziffer binär.",
            given=[("Präfix", f"{compress(int_to_groups(net))}/{prefix}")],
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
            digits = f"{groups[full_groups]:04x}"
            whole, odd = divmod(rest_bits, 4)
            kept = f"die {'erste Hex-Ziffer' if whole == 1 else f'ersten {whole} Hex-Ziffern'} „{digits[:whole]}“"
            if odd == 0:
                detail = f"= {kept}"
            else:
                d = int(digits[whole], 16)
                masked = d & (0xF << (4 - odd)) & 0xF
                which = "nächsten" if whole else "ersten"
                detail = ((f"= {kept} und " if whole else "= ")
                          + f"{'das erste Bit' if odd == 1 else f'die ersten {odd} Bit'} der {which} Hex-Ziffer: "
                          + f"{digits[whole]} = {d:04b} → {masked:04b} = {masked:x}")
            partial = (f"Gruppe {full_groups + 1} = {digits}: Die ersten {rest_bits} Bit bleiben ({detail}), "
                       f"der Rest wird 0 → {net[full_groups]:04x}.")
        else:
            partial = f"Die Grenze liegt genau zwischen Gruppe {full_groups} und {full_groups + 1} – keine Teilgruppe."
        steps = [
            Step("Präfixlänge in Gruppen umrechnen",
                 f"/{prefix} = {prefix} Bit = {_groups_text(full_groups)} (je 16 Bit)"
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
                 (f"{mono(task.display)} ist gekürzt {mono(compress(groups))} – " if task.display != compress(groups) else "")
                 + f"{mono(compress(groups))} beginnt mit {mono(first)}."),
            Step("Bereiche kennen",
                 "<br>".join(f"{TYPES[k][1]} → {TYPES[k][0]}" for k in ("gua", "linklocal", "ula", "multicast", "loopback", "sitelocal"))),
            Step("Zuordnen",
                 f"{mono(first)} liegt im Bereich {rng_text}." if kind != "loopback"
                 else f"{mono(compress(groups))} ist genau die Loopback-Adresse ::1."),
            Step("Bedeutung", f"{name}: {desc}."),
            Step("Ergebnis", mono(name)),
        ]
        return Solution({"typ": kind}, name, steps)

    def _solve_subnetz(self, task: Task) -> Solution:
        base = int_to_groups(task.ip)
        old = task.prefix or 48
        new = task.subnet_count or 64
        bits = new - old
        k = task.subnet_index or 0
        sub = list(base)
        sub[3] = base[3] | (k << (64 - new))
        result = f"{compress(sub)}/{new}"
        div_lines, m = [], k
        while m > 0:
            r = m % 16
            div_lines.append(f"{m} ÷ 16 = {m // 16} Rest {r}" + (f" (= {HEX[r]})" if r >= 10 else ""))
            m //= 16
        digits = bits // 4
        hex_k = f"{k:0{digits}x}"
        first_digit = (old - 48) // 4 + 1  # erste Hex-Ziffer der Subnetz-ID innerhalb der vierten Gruppe
        if digits == 4:
            where = "Die Subnetz-ID ist die ganze vierte Gruppe (vier Hex-Ziffern)."
        elif digits == 1:
            where = f"Die Subnetz-ID ist die {first_digit}. Hex-Ziffer der vierten Gruppe."
        else:
            where = f"Die Subnetz-ID sind die Hex-Ziffern {first_digit}–{first_digit + digits - 1} der vierten Gruppe."
        padded = f", auf {digits} Stellen aufgefüllt: {mono(hex_k)}" if len(f"{k:x}") < digits else ""
        count = f"{2 ** bits:,}".replace(",", ".")
        steps = [
            Step("Aufbau erkennen",
                 f"{mono(compress(base) + '/' + str(old))} → /{new}: {new} − {old} = {bits} Bit Subnetz-ID, "
                 f"also 2<sup>{bits}</sup> = {count} Subnetze. {where}"),
            Step("Subnetznummer in Hex umrechnen",
                 (("<br>".join(div_lines) + f"<br>Reste von unten nach oben: {mono(f'{k:x}')}") if div_lines else "Nr. 0 → 0")
                 + f" (dezimal {k} = hex {k:x}{padded})."),
            Step("In die vierte Gruppe eintragen",
                 f"Vierte Gruppe: {mono(f'{base[3]:04x}')} → {mono(f'{sub[3]:04x}')}<br>"
                 f"{mono(':'.join(f'{g:04x}' for g in sub[:4]))} – alle Bits hinter /{new} bleiben 0."),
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
        keys = {f.key for f in task.fields}
        if "mac" in keys:
            return self._solve_eui64_mac(task)
        if "adresse" in keys:
            return self._solve_eui64_address(task)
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

    def _solve_eui64_address(self, task: Task) -> Solution:
        """Link-Local-Adresse bzw. SLAAC-Adresse aus MAC: Interface-ID bilden, Präfix davorsetzen."""
        mac = [(task.ip >> (8 * (5 - i))) & 0xFF for i in range(6)]
        first, flipped = mac[0], mac[0] ^ 0x02
        groups = eui64_groups(mac)
        left = ":".join(f"{b:02x}" for b in mac[:3])
        right = ":".join(f"{b:02x}" for b in mac[3:])
        if task.ip2 is not None:
            net = int_to_groups(task.ip2)[:4]
            prefix_text = f"Das angekündigte Präfix {mono(compress(net + [0, 0, 0, 0]) + '/64')} liefert die ersten vier Gruppen"
        else:
            net = [0xFE80, 0, 0, 0]
            prefix_text = f"Link-Local-Adressen beginnen immer mit {mono('fe80::/64')}, also mit den Gruppen fe80:0:0:0"
        address = net + groups
        result = compress(address)
        steps = [
            Step("MAC teilen, ff:fe einfügen",
                 f"{mono(mac_text(mac))} → {mono(left)} | {mono(right)} → {mono(left + ':ff:fe:' + right)} (64 Bit)."),
            Step("U/L-Bit kippen",
                 f"Im ersten Byte wird das Bit mit Wert 2 umgedreht: {mono(f'{first:02x}')} = {first:08b} → "
                 f"{flipped:08b} = {mono(f'{flipped:02x}')}."),
            Step("Interface-ID in vier Gruppen",
                 f"{mono(':'.join(f'{g:04x}' for g in groups))} = {mono(iid_text([0, 0, 0, 0] + groups))}"),
            Step("Präfix davorsetzen",
                 f"{prefix_text}:<br>{mono(full_form(address))}"),
            Step("Kürzen", f"{mono(full_form(address))} → {mono(result)}"),
        ]
        return Solution({"adresse": result}, result, steps)

    def _solve_eui64_mac(self, task: Task) -> Solution:
        """Rückwärts: aus der Interface-ID die MAC-Adresse (ff:fe streichen, U/L-Bit zurückkippen)."""
        mac = [(task.ip >> (8 * (5 - i))) & 0xFF for i in range(6)]
        groups = eui64_groups(mac)
        octets = [b for g in groups for b in (g >> 8, g & 0xFF)]
        flipped, original = octets[0], octets[0] ^ 0x02
        result = mac_text(mac)
        steps = [
            Step("Interface-ID ausschreiben",
                 (f"{mono(task.display)} → " if task.display != ":".join(f"{g:04x}" for g in groups) else "")
                 + f"{mono(':'.join(f'{g:04x}' for g in groups))} = acht Bytes "
                 f"{mono(' '.join(f'{b:02x}' for b in octets))}."),
            Step("ff:fe streichen",
                 f"Die Bytes 4 und 5 sind das eingefügte {mono('ff fe')} – weg damit: "
                 f"{mono(' '.join(f'{b:02x}' for b in octets[:3] + octets[5:]))} (48 Bit)."),
            Step("U/L-Bit zurückkippen",
                 f"Im ersten Byte das Bit mit Wert 2 wieder umdrehen: {mono(f'{flipped:02x}')} = {flipped:08b} → "
                 f"{original:08b} = {mono(f'{original:02x}')}."),
            Step("Als MAC-Adresse schreiben", f"Sechs Bytes mit Doppelpunkten: {mono(result)}"),
            Step("Ergebnis",
                 f"MAC-Adresse {mono(result.upper())}. Probe: vorwärts ergibt sie wieder die Interface-ID {mono(task.display)}."),
        ]
        return Solution({"mac": result}, result.upper(), steps)

    def _solve_solicited_node(self, task: Task) -> Solution:
        groups = int_to_groups(task.ip)
        sn = solicited_node(groups)
        last6 = f"{groups[6] & 0xFF:02x}{groups[7]:04x}"
        result = compress(sn)
        steps = [
            Step("Wozu die Gruppe?",
                 "Neighbor Discovery (Adressauflösung, Duplicate Address Detection) fragt nicht per Broadcast, sondern "
                 "an die Solicited-Node-Gruppe: Sie erreicht nur Geräte, deren Adressen dieselben letzten 24 Bit haben."),
            Step("Adresse ausschreiben", mono(full_form(groups))),
            Step("Letzte 24 Bit nehmen",
                 f"Die letzten sechs Hex-Ziffern: …{groups[6]:04x}:{groups[7]:04x} → {mono(last6[:2] + ':' + last6[2:])}."),
            Step("An die Vorsilbe hängen",
                 f"Vorsilbe ff02:0000:0000:0000:0000:0001:ff… + {last6}:<br>{mono(full_form(sn))}"),
            Step("Kürzen", f"{mono(full_form(sn))} → {mono(result)}"),
        ]
        return Solution({"adresse": result}, result, steps)

    def _solve_mc_scope(self, task: Task) -> Solution:
        groups = int_to_groups(task.ip)
        first = groups[0]
        flags, code = (first >> 4) & 0xF, first & 0xF
        key, name, reach = SCOPES[code]
        table = " · ".join((f"<b>{c:x} {n}</b>" if c == code else f"{c:x} {n}") for c, (_, n, _) in SCOPES.items())
        group_id = groups_to_int([0, 0, 0, 0] + groups[4:])
        known = WELL_KNOWN_GROUPS.get((first, group_id))
        steps = [
            Step("Multicast erkennen", f"{mono(compress(groups))} beginnt mit ff → Multicast (ff00::/8)."),
            Step("Flags: 3. Hex-Ziffer", FLAG_TEXT.get(flags, f"{flags:x} = {flags:04b}")),
            Step("Scope: 4. Hex-Ziffer", f"Erste Gruppe {mono(f'{first:04x}')} → Scope-Ziffer {mono(f'{code:x}')}."),
            Step("Scope zuordnen", table + " (4 = Admin-Local wird selten benutzt)."),
            Step("Ergebnis", f"{mono(name)}: {reach}." + (f" Die Gruppe selbst: {known}." if known else "")),
        ]
        return Solution({"scope": key}, name, steps)

    def _solve_bereich6(self, task: Task) -> Solution:
        net = int_to_groups(task.ip)
        prefix = task.prefix
        full, bits = range_text(prefix)
        last = int_to_groups(task.ip | (ALL_128 >> prefix))
        first_text, last_text = compress(net), compress(last)
        if bits:
            g, g_last = net[full], last[full]
            partial = (f"Gruppe {full + 1}: die ersten {bits} Bit bleiben, die übrigen {16 - bits} werden 1 – "
                       f"{mono(f'{g:04x}')} = {_bits16(g)} → {_bits16(g_last)} = {mono(f'{g_last:04x}')}.")
        else:
            partial = f"Die Grenze liegt genau zwischen Gruppe {full} und {full + 1} – keine angebrochene Gruppe."
        count = 128 - prefix
        steps = [
            Step("Präfixlänge zerlegen",
                 f"/{prefix} = {_groups_text(full)}" + (f" + {bits} Bit der nächsten Gruppe." if bits else ".")
                 + f" Dahinter folgen {count} Hostbits."),
            Step("Erste Adresse", f"Alle Bits hinter /{prefix} sind 0 – das ist das Präfix selbst: {mono(first_text)}"),
            Step("Angebrochene Gruppe", partial),
            Step("Restliche Gruppen auf ffff",
                 f"Alle Gruppen danach werden ffff:<br>{mono(full_form(last))}"),
            Step("Ergebnis",
                 f"{mono(first_text)} bis {mono(last_text)} – 2<sup>{count}</sup> Adressen."),
        ]
        return Solution({"erste": first_text, "letzte": last_text}, f"{first_text} – {last_text}", steps)

    def _solve_im_praefix(self, task: Task) -> Solution:
        address, net_int, prefix = task.ip, task.ip2 or 0, task.prefix
        a, n = int_to_groups(address), int_to_groups(net_int)
        full, bits = range_text(prefix)
        inside = (address ^ net_int) >> (128 - prefix) == 0 if prefix else True
        differing = next((i for i in range(full) if a[i] != n[i]), None)
        if differing is not None:
            groups_text = f"Gruppe {differing + 1} unterscheidet sich schon: {a[differing]:04x} ≠ {n[differing]:04x}."
        else:
            groups_text = ("Keine volle Gruppe zu vergleichen." if not full else
                           ("Die erste Gruppe stimmt überein." if full == 1 else f"Die ersten {full} Gruppen stimmen überein."))
        if bits:
            mask = (0xFFFF << (16 - bits)) & 0xFFFF
            partial = (f"Gruppe {full + 1}, die ersten {bits} Bit: Adresse {_bits16(a[full])}, Präfix {_bits16(n[full])} → "
                       f"{'gleich' if (a[full] & mask) == (n[full] & mask) else 'verschieden'} "
                       f"({(a[full] & mask) >> (16 - bits):0{bits}b} gegen {(n[full] & mask) >> (16 - bits):0{bits}b}).")
        else:
            partial = "Keine angebrochene Gruppe – die Grenze liegt genau zwischen zwei Gruppen."
        last = compress(int_to_groups(net_int | (ALL_128 >> prefix)))
        steps = [
            Step("Präfixlänge zerlegen",
                 f"/{prefix} = {_groups_text(full)}" + (f" + {bits} Bit der nächsten Gruppe." if bits else ".")),
            Step("Beide ausschreiben", f"Adresse: {mono(full_form(a))}<br>Präfix: {mono(full_form(n))}"),
            Step("Volle Gruppen vergleichen", groups_text),
            Step("Angebrochene Gruppe vergleichen", partial),
            Step("Ergebnis",
                 (f"{mono('Ja')} – die Adresse liegt im Bereich {compress(n)} bis {last}." if inside
                  else f"{mono('Nein')} – das Präfix reicht nur von {compress(n)} bis {last}.")),
        ]
        return Solution({"drin": "ja" if inside else "nein"}, "Im Präfix: " + ("Ja" if inside else "Nein"), steps)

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
                "sitelocal": addr.is_site_local,
            }
            return checks.get(expected["typ"], False)
        if kind == "subnetz":
            old, new = task.prefix or 48, task.subnet_count or 64
            base = ipaddress.IPv6Network((task.ip, old))  # strict: das Ausgangsnetz hat keine Hostbits
            k = task.subnet_index or 0
            if not 0 <= k < 2 ** (new - old):
                return False
            sub = ipaddress.IPv6Network((int(base.network_address) + k * 2 ** (128 - new), new))
            return sub.subnet_of(base) and expected["praefix"] == f"{sub.network_address.compressed}/{new}"
        if kind == "anzahl":
            return int(expected["anzahl"]) == 2 ** ((task.subnet_count or 0) - task.prefix)
        if kind == "solicited_node":
            addr = ipaddress.IPv6Address(task.ip)
            group = ipaddress.IPv6Address(int(ipaddress.IPv6Address("ff02::1:ff00:0")) | (int(addr) & 0xFFFFFF))
            return group.is_multicast and ipaddress.IPv6Address(expected["adresse"]) == group
        if kind == "mc_scope":
            addr = ipaddress.IPv6Address(task.ip)
            return addr.is_multicast and (int(addr) >> 112) & 0xF == SCOPE_CODE.get(expected["scope"], -1)
        if kind == "bereich6":
            net = ipaddress.IPv6Network((task.ip, task.prefix))  # strict: das Präfix hat keine Hostbits
            return (ipaddress.IPv6Address(expected["erste"]) == net.network_address
                    and ipaddress.IPv6Address(expected["letzte"]) == net.broadcast_address)
        if kind == "im_praefix":
            net = ipaddress.IPv6Network((task.ip2 or 0, task.prefix))
            return (ipaddress.IPv6Address(task.ip) in net) == (expected["drin"] == "ja")
        if kind == "eui64":
            mac = [(task.ip >> (8 * (5 - i))) & 0xFF for i in range(6)]
            octets = [mac[0] ^ 0x02] + mac[1:3] + [0xFF, 0xFE] + mac[3:]
            iid_int = int("".join(f"{b:02x}" for b in octets), 16)
            addr = ipaddress.IPv6Address((0xFE80 << 112) | iid_int)
            if "iid" in expected:
                groups = addr.exploded.split(":")[4:]
                return expected["iid"] == ":".join(f"{int(g, 16):x}" for g in groups)
            if "mac" in expected:
                shown = int(ipaddress.IPv6Address("::" + task.display))  # angezeigte Interface-ID
                return shown == iid_int and expected["mac"] == ":".join(f"{b:02x}" for b in mac)
            if task.ip2 is not None:  # SLAAC: Präfix aus dem Router Advertisement + Interface-ID
                net = ipaddress.IPv6Network((task.ip2, 64))
                slaac = ipaddress.IPv6Address(int(net.network_address) | iid_int)
                return slaac in net and ipaddress.IPv6Address(expected["adresse"]) == slaac
            return addr.is_link_local and ipaddress.IPv6Address(expected["adresse"]) == addr
        return False
