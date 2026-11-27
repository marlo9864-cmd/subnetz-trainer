"""Lösung und Lösungsweg für Subnetting-Aufgaben.

Die Rechenlogik ist absichtlich Schritt für Schritt nachvollziehbar programmiert
(Binärdarstellung, UND-Verknüpfung, Zweierpotenzen). Das Modul ``ipaddress`` wird
ausschließlich in :func:`verify_with_ipaddress` zur Kontrolle der Ergebnisse benutzt.

Begriffe im Lösungsweg (einheitlich mit dem Spickzettel):
- „Blockgröße“ = 256 − Maskenwert im interessanten Oktett (Schrittweite der Netzadressen dort)
- „Adressen im Subnetz“ = 2^Hostbits (Gesamtzahl inkl. Netz- und Broadcast-Adresse)
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from taskmodel import normalize_input, register_field_kind

if TYPE_CHECKING:  # nur für Typprüfung
    from taskmodel import Field, Task

# ----------------------------------------------------------------------------
# Grundrechenarten für IPv4 (ohne ipaddress-Modul)
# ----------------------------------------------------------------------------

ALL_ONES = 0xFFFFFFFF


def ip_to_int(text: str) -> int:
    """'192.168.1.10' -> 3232235786. Wirft ValueError bei ungültiger Eingabe."""
    parts = text.strip().split(".")
    if len(parts) != 4:
        raise ValueError("Eine IPv4-Adresse besteht aus vier Oktetten.")
    value = 0
    for part in parts:
        if not part.isdigit():
            raise ValueError(f"Ungültiges Oktett: {part!r}")
        octet = int(part)
        if octet > 255:
            raise ValueError(f"Oktett größer als 255: {octet}")
        value = (value << 8) | octet
    return value


def int_to_ip(value: int) -> str:
    """3232235786 -> '192.168.1.10'"""
    return ".".join(str((value >> shift) & 0xFF) for shift in (24, 16, 8, 0))


def octets(value: int) -> list[int]:
    return [(value >> shift) & 0xFF for shift in (24, 16, 8, 0)]


def to_binary(value: int, sep: str = ".") -> str:
    """32-Bit-Wert als '11000000.10101000.00000001.00001010'"""
    return sep.join(f"{o:08b}" for o in octets(value))


def mask_from_prefix(prefix: int) -> int:
    """/26 -> 255.255.255.192 als Ganzzahl: erst `prefix` Einsen, dann Nullen."""
    if prefix == 0:
        return 0
    return (ALL_ONES << (32 - prefix)) & ALL_ONES


def prefix_from_mask(mask: int) -> int:
    """Zählt die führenden Einsen. Wirft ValueError, wenn die Maske Lücken hat."""
    binary = f"{mask:032b}"
    ones = binary.rstrip("0")
    if "0" in ones:
        raise ValueError("Ungültige Subnetzmaske: Einsen und Nullen sind gemischt.")
    return len(ones)


def wildcard(prefix: int) -> int:
    """Invertierte Maske: Hostbits sind 1."""
    return mask_from_prefix(prefix) ^ ALL_ONES


def network_address(ip: int, prefix: int) -> int:
    return ip & mask_from_prefix(prefix)


def broadcast_address(ip: int, prefix: int) -> int:
    return network_address(ip, prefix) | wildcard(prefix)


def block_size(prefix: int) -> int:
    """Anzahl Adressen im Subnetz (inkl. Netz + Broadcast) = 2^Hostbits."""
    return 2 ** (32 - prefix)


def usable_hosts(prefix: int) -> int:
    """Nutzbare Hosts: 2^Hostbits - 2, Sonderfälle /31 (2) und /32 (1)."""
    if prefix >= 31:
        return 2 if prefix == 31 else 1
    return block_size(prefix) - 2


def first_host(ip: int, prefix: int) -> int:
    if prefix >= 31:
        return network_address(ip, prefix)
    return network_address(ip, prefix) + 1


def last_host(ip: int, prefix: int) -> int:
    if prefix >= 31:
        return broadcast_address(ip, prefix)
    return broadcast_address(ip, prefix) - 1


def on_octet_boundary(prefix: int) -> bool:
    """True bei /8, /16, /24 (und /0, /32): Die Maske endet genau zwischen zwei Oktetten."""
    return prefix % 8 == 0


def interesting_octet(prefix: int) -> int:
    """Index (0–3) des „interessanten Oktetts“: dort ist die Maske weder 255 noch 0.

    Bei /8, /16, /24 gibt es ein solches Oktett nicht; dann wird der Index des
    ersten Host-Oktetts zurückgegeben (prefix // 8, gedeckelt auf 3).
    """
    if prefix % 8 == 0:
        return min(prefix // 8, 3)
    return prefix // 8


def octet_block_size(prefix: int) -> int:
    """Blockgröße im interessanten Oktett: 256 − Maskenwert (bei Oktettgrenze 256)."""
    return 256 - octets(mask_from_prefix(prefix))[interesting_octet(prefix)]


def ones_per_octet(prefix: int) -> list[int]:
    """/21 -> [8, 8, 5, 0]"""
    return [f"{o:08b}".count("1") for o in octets(mask_from_prefix(prefix))]


def prefix_for_hosts(hosts: int) -> int:
    """Größter Präfix (= kleinstes Netz), der `hosts` nutzbare Hosts erlaubt (klassisch, 2^h − 2)."""
    needed = hosts + 2  # Netzadresse + Broadcast
    host_bits = 0
    while 2 ** host_bits < needed:
        host_bits += 1
    return 32 - host_bits


def vlsm_plan(base: int, prefix: int, demands: list) -> list[tuple[str, int, int, int]]:
    """VLSM-Vergabe: größter Hostbedarf zuerst (gleicher Bedarf alphabetisch), jeweils das kleinste passende
    Subnetz, lückenlos ab dem Netzanfang. Liefert (Name, Hosts, Präfix, Netzadresse) in Vergabe-Reihenfolge."""
    cursor = network_address(base, prefix)
    plan = []
    for name, hosts in sorted(demands, key=lambda d: (-int(d[1]), str(d[0]))):
        p = prefix_for_hosts(int(hosts))
        plan.append((str(name), int(hosts), p, cursor))
        cursor += block_size(p)
    return plan


def common_prefix_length(a: int, b: int) -> int:
    """Anzahl gleicher Bits von links (32 = identisch)."""
    return 32 - (a ^ b).bit_length()


def address_kind(ip: int, prefix: int) -> str:
    """„netz“, „broadcast“ oder „host“ – welche Rolle die Adresse in ihrem Subnetz hat."""
    if ip == network_address(ip, prefix):
        return "netz"
    if ip == broadcast_address(ip, prefix):
        return "broadcast"
    return "host"


def powers_of_two_sum(octet: int) -> str:
    """192 -> '128 + 64'"""
    parts = [str(1 << (7 - i)) for i, bit in enumerate(f"{octet:08b}") if bit == "1"]
    return " + ".join(parts) if parts else "0"


# ----------------------------------------------------------------------------
# Prüfen von Eingaben
# ----------------------------------------------------------------------------

def normalize_answer(kind: str, text: str, strict: bool = False) -> str | None:
    """Bringt eine Nutzereingabe in die kanonische Form oder gibt None zurück.

    Zentrale Antwortprüfung für alle Themen: Der Feldtyp muss in taskmodel.FIELD_KINDS
    registriert sein (unbekannte Typen lösen einen ValueError aus, damit Fehler beim
    Anlegen eines neuen Themas sofort auffallen).
    """
    from topics import registry  # noqa: F401  (stellt sicher, dass alle Themen ihre Feldtypen registriert haben)

    return normalize_input(kind, text, strict)


def _normalize_subnetting(kind: str, text: str, strict: bool = False) -> str | None:
    """Normalisierer der Subnetting-Feldtypen ip, mask, cidr, int, bool.

    strict=True: Bei Masken wird die Präfix-Schreibweise („/24“) nicht akzeptiert –
    nötig, wenn der Präfix selbst in der Aufgabe steht.
    """
    text = text.strip().replace(",", ".").replace(" ", "")
    if not text:
        return None
    try:
        if kind == "ip":
            return int_to_ip(ip_to_int(text))
        if kind == "mask":
            if text.startswith("/") or text.isdigit():
                if strict:
                    return None
                # Präfix statt Maske eingegeben ("/24" oder "24") – gleichwertig akzeptieren
                n = int(text.lstrip("/"))
                return int_to_ip(mask_from_prefix(n)) if 0 <= n <= 32 else None
            value = ip_to_int(text)
            prefix_from_mask(value)  # prüft Gültigkeit
            return int_to_ip(value)
        if kind == "cidr":
            text = text.lstrip("/")
            n = int(text)
            if not 0 <= n <= 32:
                return None
            return str(n)
        if kind == "int":
            # Tausenderpunkte erlauben ("65.534"); Kommas wurden oben bereits zu Punkten
            return str(int(text.replace(".", "")))
        if kind == "bool":
            lowered = text.lower()
            if lowered in ("ja", "j", "yes", "y", "1", "true"):
                return "ja"
            if lowered in ("nein", "n", "no", "0", "false"):
                return "nein"
            return None
    except (ValueError, IndexError):
        return None
    return None


for _kind in ("ip", "mask", "cidr", "int", "bool"):
    register_field_kind(_kind, "", [], lambda text, strict, _k=_kind: _normalize_subnetting(_k, text, strict))


def check_field(fld: "Field", text: str) -> bool:
    return normalize_answer(fld.kind, text, getattr(fld, "strict", False)) == fld.expected


# ----------------------------------------------------------------------------
# Lösungsweg
# ----------------------------------------------------------------------------

from taskmodel import BitRow, Solution, Step, mono  # noqa: E402,F401  (gemeinsame Datenklassen)


def _plural(n: int, singular: str, plural: str) -> str:
    return singular if n == 1 else plural


def _boundary_text(prefix: int) -> str:
    """Beschreibt Netz-/Hostanteil, wenn die Maske an einer Oktettgrenze endet."""
    net_octets = prefix // 8
    host_octets = 4 - net_octets
    net_part = "Das erste Oktett ist" if net_octets == 1 else f"Die ersten {net_octets} Oktette sind"
    host_part = "das letzte Oktett" if host_octets == 1 else f"die restlichen {host_octets} Oktette"
    return (f"Die Maske endet genau an einer Oktettgrenze: {net_part} komplett Netzanteil, "
            f"{host_part} komplett Hostanteil. Ein Teil-Oktett gibt es hier nicht.")


def _host_octets_text(prefix: int) -> str:
    """'das letzte Oktett' bzw. 'die Oktette 2–4' (nur an Oktettgrenzen sinnvoll)."""
    net_octets = prefix // 8
    if net_octets == 3:
        return "das letzte Oktett"
    return f"die Oktette {net_octets + 1}–4"


def _mask_text(prefix: int) -> str:
    mask = mask_from_prefix(prefix)
    a, b, c, d = ones_per_octet(prefix)
    return (f"Der Präfix /{prefix} bedeutet: {prefix} Einsen von links, danach {32 - prefix} Nullen. "
            f"Einsen je Oktett: {a} + {b} + {c} + {d}.<br>"
            f"Dezimal ergibt das {mono(int_to_ip(mask))}.")


def _boundary_or_block_text(prefix: int) -> str:
    """Schritt „Netz- und Hostanteil erkennen“: interessantes Oktett + Blockgröße oder Oktettgrenze."""
    h = 32 - prefix
    total = block_size(prefix)
    if on_octet_boundary(prefix):
        return f"{_boundary_text(prefix)}<br>Das Subnetz hat 2<sup>{h}</sup> = {mono(str(total))} Adressen."
    io = interesting_octet(prefix)
    m = octets(mask_from_prefix(prefix))[io]
    return (f"Die ersten {prefix} Bits sind der Netzanteil (violett), die letzten {h} Bits der Hostanteil (grau). "
            f"Das „interessante Oktett“ ist Oktett {io + 1}: Dort liegt die Grenze, und dort weicht die Maske ({m}) "
            f"von 255 und 0 ab.<br>"
            f"Blockgröße im interessanten Oktett: 256 − {m} = {mono(str(256 - m))}. "
            f"Insgesamt hat das Subnetz 2<sup>{h}</sup> = {total} Adressen.")


def _mask_steps(ip: int, prefix: int) -> list[Step]:
    """Gemeinsame Schritte 1–3: IP binär, Maske, Netz-/Hostanteil."""
    mask = mask_from_prefix(prefix)
    step1 = Step(
        "IP-Adresse in Binär umwandeln",
        f"Jedes Oktett wird einzeln in 8 Bit umgerechnet:<br>"
        f"{mono(int_to_ip(ip))} &nbsp;→&nbsp; {mono(to_binary(ip))}",
        [BitRow("IP-Adresse", ip, prefix, "ip", int_to_ip(ip))],
    )
    step2 = Step(
        f"Subnetzmaske aus /{prefix} ableiten",
        _mask_text(prefix),
        [BitRow("Subnetzmaske", mask, prefix, "mask", int_to_ip(mask))],
    )
    step3 = Step("Netz- und Hostanteil erkennen", _boundary_or_block_text(prefix), [])
    return [step1, step2, step3]


def _and_step(ip: int, prefix: int) -> Step:
    net = network_address(ip, prefix)
    mask = mask_from_prefix(prefix)
    base = "Bit für Bit: Nur wo IP <b>und</b> Maske eine 1 haben, bleibt eine 1 – alle Hostbits werden 0.<br>"
    if on_octet_boundary(prefix):
        host = _host_octets_text(prefix)
        verb = "wird" if host.startswith("das") else "werden"
        quick = (f"Schneller Weg: Die Netz-Oktette bleiben unverändert, {host} {verb} komplett 0 "
                 f"→ {mono(int_to_ip(net))}.")
    else:
        io = interesting_octet(prefix)
        block = octet_block_size(prefix)
        ip_oct = octets(ip)[io]
        q, r = divmod(ip_oct, block)
        tail = " Alle Oktette rechts davon werden 0." if io < 3 else ""
        quick = (f"Schneller Weg: Den Wert im interessanten Oktett ({ip_oct}) auf das größte Vielfache von {block} "
                 f"abrunden, das nicht größer ist: {ip_oct} ÷ {block} = {q} Rest {r} → {q} × {block} = "
                 f"{mono(str(q * block))}.{tail} Ergebnis: {mono(int_to_ip(net))}.")
    return Step(
        "UND-Verknüpfung: IP AND Maske",
        base + quick,
        [
            BitRow("IP-Adresse", ip, prefix, "ip", int_to_ip(ip)),
            BitRow("Subnetzmaske", mask, prefix, "mask", int_to_ip(mask)),
            BitRow("Netzadresse", net, prefix, "result", int_to_ip(net)),
        ],
    )


def _broadcast_step(ip: int, prefix: int, title: str = "Hostbits auf 1 setzen → Broadcast") -> Step:
    net = network_address(ip, prefix)
    bc = broadcast_address(ip, prefix)
    base = "Die Broadcast-Adresse hat denselben Netzanteil wie die Netzadresse, aber alle Hostbits sind 1.<br>"
    if on_octet_boundary(prefix):
        host = _host_octets_text(prefix)
        verb = "wird" if host.startswith("das") else "werden"
        quick = f"Schneller Weg: {host[0].upper() + host[1:]} {verb} komplett 255 → {mono(int_to_ip(bc))}."
    else:
        io = interesting_octet(prefix)
        block = octet_block_size(prefix)
        net_oct = octets(net)[io]
        tail = "; alle Oktette rechts davon werden 255" if io < 3 else ""
        quick = (f"Schneller Weg: Im interessanten Oktett gilt Netzwert + Blockgröße − 1, also "
                 f"{net_oct} + {block} − 1 = {net_oct + block - 1}{tail} → {mono(int_to_ip(bc))}.")
    return Step(
        title,
        base + quick,
        [
            BitRow("Netzadresse", net, prefix, "result", int_to_ip(net)),
            BitRow("Broadcast", bc, prefix, "result", int_to_ip(bc)),
        ],
    )


def solve(task: "Task") -> Solution:
    """Berechnet Lösung und Lösungsweg für eine Aufgabe (immer fünf Schritte)."""
    kind = task.kind
    ip, prefix = task.ip, task.prefix
    answers = {f.key: f.expected for f in task.fields}

    if kind == "netz":
        net = network_address(ip, prefix)
        steps = _mask_steps(ip, prefix) + [
            _and_step(ip, prefix),
            Step("Ergebnis", f"Die Netzadresse lautet {mono(int_to_ip(net) + '/' + str(prefix))}.",
                 [BitRow("Netzadresse", net, prefix, "result", int_to_ip(net))]),
        ]
        return Solution(answers, f"Netzadresse: {int_to_ip(net)}/{prefix}", steps)

    if kind == "broadcast":
        bc = broadcast_address(ip, prefix)
        steps = _mask_steps(ip, prefix) + [_and_step(ip, prefix), _broadcast_step(ip, prefix)]
        return Solution(answers, f"Broadcast: {int_to_ip(bc)}", steps)

    if kind == "bereich":
        mask = mask_from_prefix(prefix)
        step1 = _mask_steps(ip, prefix)[0]
        step2 = Step(
            "Subnetzmaske, Netz- und Hostanteil",
            _mask_text(prefix) + "<br>" + _boundary_or_block_text(prefix),
            [BitRow("Subnetzmaske", mask, prefix, "mask", int_to_ip(mask))],
        )
        steps = [
            step1,
            step2,
            _and_step(ip, prefix),
            _broadcast_step(ip, prefix, "Broadcast bestimmen"),
            Step("Host-Bereich ableiten",
                 f"Erster Host = Netzadresse + 1 = {mono(int_to_ip(first_host(ip, prefix)))}<br>"
                 f"Letzter Host = Broadcast − 1 = {mono(int_to_ip(last_host(ip, prefix)))}<br>"
                 f"Insgesamt 2<sup>{32 - prefix}</sup> − 2 = {usable_hosts(prefix)} nutzbare Hosts."),
        ]
        return Solution(answers, f"{int_to_ip(first_host(ip, prefix))} – {int_to_ip(last_host(ip, prefix))}", steps)

    if kind == "hosts":
        hb = 32 - prefix
        total = block_size(prefix)
        steps = [
            Step("Hostbits bestimmen",
                 f"IPv4 hat 32 Bit. Bei /{prefix} bleiben 32 − {prefix} = {mono(str(hb))} Hostbits."),
            Step("Anzahl Adressen berechnen",
                 f"Jedes Hostbit verdoppelt die Anzahl: 2<sup>{hb}</sup> = {mono(str(total))} Adressen im Subnetz."),
            Step("Zwei Adressen abziehen",
                 "Die erste Adresse (alle Hostbits 0) ist die Netzadresse, die letzte (alle Hostbits 1) "
                 "der Broadcast. Beide dürfen keinem Host zugewiesen werden."),
            Step("Sonderfälle kennen",
                 "Bei /31 (Punkt-zu-Punkt-Verbindung) sind beide Adressen nutzbar (RFC 3021), /32 ist genau ein Host. "
                 "Für alle anderen Präfixe gilt 2<sup>h</sup> − 2."),
            Step("Ergebnis",
                 f"{total} − 2 = {mono(str(usable_hosts(prefix)))} nutzbare Hosts."),
        ]
        return Solution(answers, f"{usable_hosts(prefix)} nutzbare Hosts", steps)

    if kind == "maske":
        mask = mask_from_prefix(prefix)
        io = interesting_octet(prefix)
        rest = prefix % 8
        m_oct = octets(mask)[io]
        a, b, c, d = ones_per_octet(prefix)
        if rest == 0:
            part_text = "Es gibt kein Teil-Oktett – die Maske besteht nur aus 255 und 0."
        elif rest == 1:
            part_text = f"Im Oktett {io + 1} steht eine Eins: {mono(f'{m_oct:08b}')} = {mono(str(m_oct))}."
        else:
            part_text = (f"Im Oktett {io + 1} stehen {rest} Einsen: {mono(f'{m_oct:08b}')} = "
                         f"{powers_of_two_sum(m_oct)} = {mono(str(m_oct))}.")
        steps = [
            Step("Präfix verstehen",
                 f"/{prefix} heißt: Die Subnetzmaske hat {prefix} Einsen von links, gefolgt von {32 - prefix} Nullen."),
            Step("Einsen auf die Oktette verteilen",
                 f"{prefix} Einsen = {a} + {b} + {c} + {d}. Volle Oktette (8 Einsen) ergeben 255, leere Oktette 0."),
            Step("Teil-Oktett umrechnen", part_text),
            Step("Zusammensetzen",
                 f"Binär: {mono(to_binary(mask))}",
                 [BitRow("Subnetzmaske", mask, prefix, "mask", int_to_ip(mask))]),
            Step("Ergebnis", f"Subnetzmaske: {mono(int_to_ip(mask))}"),
        ]
        return Solution(answers, f"Maske: {int_to_ip(mask)}", steps)

    if kind == "cidr":
        mask = mask_from_prefix(prefix)
        counts = ones_per_octet(prefix)
        per_octet = "<br>".join(
            f"Oktett {i + 1}: {o} → {c} {_plural(c, 'Eins', 'Einsen')}"
            for i, (o, c) in enumerate(zip(octets(mask), counts))
        )
        steps = [
            Step("Maske in Binär umwandeln",
                 f"{mono(int_to_ip(mask))} → {mono(to_binary(mask))}",
                 [BitRow("Subnetzmaske", mask, prefix, "mask", int_to_ip(mask))]),
            Step("Einsen pro Oktett zählen",
                 per_octet + "<br>Merkhilfe: 255 = 8, 254 = 7, 252 = 6, 248 = 5, 240 = 4, 224 = 3, 192 = 2, 128 = 1, 0 = 0."),
            Step("Gültigkeit prüfen",
                 "Eine gültige Maske besteht aus lauter Einsen gefolgt von lauter Nullen – keine Lücken."),
            Step("Summe bilden",
                 f"{' + '.join(map(str, counts))} = {mono(str(prefix))}"),
            Step("Ergebnis", f"Präfixlänge: {mono('/' + str(prefix))}"),
        ]
        return Solution(answers, f"Präfix: /{prefix}", steps)

    if kind == "gleiches_netz":
        ip2 = task.ip2 or 0
        n1 = network_address(ip, prefix)
        n2 = network_address(ip2, prefix)
        same = n1 == n2
        steps = [
            Step("Subnetzmaske bestimmen",
                 f"/{prefix} → {mono(int_to_ip(mask_from_prefix(prefix)))}",
                 [BitRow("Subnetzmaske", mask_from_prefix(prefix), prefix, "mask", int_to_ip(mask_from_prefix(prefix)))]),
            Step("Netzadresse der ersten IP",
                 f"{mono(int_to_ip(ip))} AND Maske = {mono(int_to_ip(n1))}",
                 [BitRow("IP 1", ip, prefix, "ip", int_to_ip(ip)),
                  BitRow("Netz 1", n1, prefix, "result", int_to_ip(n1))]),
            Step("Netzadresse der zweiten IP",
                 f"{mono(int_to_ip(ip2))} AND Maske = {mono(int_to_ip(n2))}",
                 [BitRow("IP 2", ip2, prefix, "ip", int_to_ip(ip2)),
                  BitRow("Netz 2", n2, prefix, "result", int_to_ip(n2))]),
            Step("Netzanteile vergleichen",
                 ("Beide Netzadressen sind identisch – die Netzbits stimmen überein."
                  if same else
                  "Die Netzadressen unterscheiden sich – mindestens ein Netzbit ist verschieden.")),
            Step("Ergebnis",
                 (f"{mono('Ja')}, beide Adressen liegen im Subnetz {mono(int_to_ip(n1) + '/' + str(prefix))}."
                  if same else
                  f"{mono('Nein')}, die Adressen liegen in {mono(int_to_ip(n1))} und {mono(int_to_ip(n2))}.")),
        ]
        return Solution(answers, "Gleiches Subnetz: " + ("Ja" if same else "Nein"), steps)

    if kind == "praefix_hosts":
        hosts = task.hosts_needed or 0
        p = prefix_for_hosts(hosts)
        hb = 32 - p
        steps = [
            Step("Netz- und Broadcast-Adresse mitzählen",
                 f"Benötigt werden {hosts} Hosts + 2 Sonderadressen = {mono(str(hosts + 2))} Adressen."),
            Step("Nächste Zweierpotenz finden",
                 f"Gesucht ist das kleinste 2<sup>h</sup> ≥ {hosts + 2}: 2<sup>{hb - 1}</sup> = {2 ** (hb - 1)} reicht nicht, "
                 f"2<sup>{hb}</sup> = {mono(str(2 ** hb))} passt."
                 if hb > 0 else "2<sup>0</sup> = 1 Adresse reicht aus."),
            Step("Hostbits ableiten",
                 f"Also braucht man {mono(str(hb))} Hostbits."),
            Step("Präfix berechnen",
                 f"32 − {hb} = {mono('/' + str(p))}. Die zugehörige Maske ist {mono(int_to_ip(mask_from_prefix(p)))}.",
                 [BitRow("Subnetzmaske", mask_from_prefix(p), p, "mask", int_to_ip(mask_from_prefix(p)))]),
            Step("Ergebnis",
                 f"/{p} bietet {usable_hosts(p)} nutzbare Hosts – genug für {hosts}. Ein größerer Präfix wäre zu klein, "
                 f"ein kleinerer würde Adressen verschwenden."),
        ]
        return Solution(answers, f"Präfix /{p}, Maske {int_to_ip(mask_from_prefix(p))}", steps)

    if kind == "subnetting" and task.hosts_needed is not None:
        return _solve_subnetting_hosts(task, answers)

    if kind == "subnetting":
        count = task.subnet_count or 2
        k = task.subnet_index or 1
        extra_bits = (count - 1).bit_length()
        new_prefix = prefix + extra_bits
        size = block_size(new_prefix)
        base = network_address(ip, prefix)
        sub_net = base + (k - 1) * size
        sub_bc = sub_net + size - 1
        # Oktett, in dem die neuen Subnetzbits enden (bei /24 ist das Oktett 3, nicht das erste Host-Oktett)
        io = (new_prefix - 1) // 8
        step_oct = 2 ** ((io + 1) * 8 - new_prefix)
        bits_word = _plural(extra_bits, "zusätzliches Bit", "zusätzliche Bits")
        steps = [
            Step("Zusätzliche Netzbits bestimmen",
                 f"{count} Subnetze brauchen 2<sup>s</sup> ≥ {count} → s = {mono(str(extra_bits))} {bits_word} "
                 f"(2<sup>{extra_bits}</sup> = {2 ** extra_bits})."),
            Step("Neuen Präfix berechnen",
                 f"/{prefix} + {extra_bits} = {mono('/' + str(new_prefix))} → Maske {mono(int_to_ip(mask_from_prefix(new_prefix)))}",
                 [BitRow("Alte Maske", mask_from_prefix(prefix), prefix, "mask", int_to_ip(mask_from_prefix(prefix))),
                  BitRow("Neue Maske", mask_from_prefix(new_prefix), new_prefix, "mask", int_to_ip(mask_from_prefix(new_prefix)))]),
            Step("Größe der Subnetze",
                 f"Jedes Subnetz hat 2<sup>{32 - new_prefix}</sup> = {mono(str(size))} Adressen "
                 f"({usable_hosts(new_prefix)} nutzbare Hosts). Im Oktett {io + 1} wächst die Netzadresse "
                 f"von Subnetz zu Subnetz um {mono(str(step_oct))}."),
            Step(f"Subnetz Nr. {k} finden",
                 f"Start = Ausgangsnetz + ({k} − 1) × {size} Adressen = {mono(int_to_ip(base))} + {(k - 1) * size} "
                 f"= {mono(int_to_ip(sub_net))} (im Oktett {io + 1}: {octets(base)[io]} + {(k - 1) * step_oct} = {octets(sub_net)[io]})",
                 [BitRow("Ausgangsnetz", base, prefix, "ip", int_to_ip(base)),
                  BitRow(f"Subnetz {k}", sub_net, new_prefix, "result", int_to_ip(sub_net))]),
            Step("Ergebnis",
                 f"Subnetz {k}: {mono(int_to_ip(sub_net) + '/' + str(new_prefix))}, "
                 f"Broadcast {mono(int_to_ip(sub_bc))}, Hosts {int_to_ip(sub_net + 1)} – {int_to_ip(sub_bc - 1)}."),
        ]
        return Solution(answers, f"Subnetz {k}: {int_to_ip(sub_net)}/{new_prefix}", steps)

    if kind == "vlsm":
        return _solve_vlsm(task, answers)
    if kind == "zusammenfassen":
        return _solve_zusammenfassen(task, answers)
    if kind == "adressart":
        return _solve_adressart(task, answers)

    raise ValueError(f"Unbekannter Aufgabentyp: {kind}")


def _solve_vlsm(task: "Task", answers: dict[str, str]) -> Solution:
    prefix = task.prefix
    base = network_address(task.ip, prefix)
    demands = task.data.get("demands", [])
    target = task.data.get("target", "")
    plan = vlsm_plan(base, prefix, demands)
    order = " → ".join(f"{name} ({hosts})" for name, hosts, _, _ in plan)
    same = sorted({h for _, h, _, _ in plan if sum(1 for _, h2, _, _ in plan if h2 == h) > 1})
    tie = (f" Gleicher Bedarf ({', '.join(map(str, same))} Hosts): alphabetische Reihenfolge." if same else "")
    blocks = "<br>".join(f"{name}: {hosts} + 2 = {hosts + 2} → {block_size(p)} Adressen = /{p}"
                         for name, hosts, p, _ in plan)
    total = sum(block_size(p) for _, _, p, _ in plan)
    capacity = block_size(prefix)
    free = capacity - total
    lines = "<br>".join(f"{name}: {mono(int_to_ip(net) + '/' + str(p))} bis {int_to_ip(net + block_size(p) - 1)}"
                        for name, _, p, net in plan)
    name, hosts, p, net = next(entry for entry in plan if entry[0] == target)
    bc = net + block_size(p) - 1
    steps = [
        Step("Bedarf sortieren", f"Größter Bedarf zuerst: {order}.{tie}"),
        Step("Blockgröße je Abteilung",
             f"Hosts + 2 (Netz- und Broadcast-Adresse), dann die nächste Zweierpotenz:<br>{blocks}"),
        Step("Platz prüfen",
             f"{' + '.join(str(block_size(p_)) for _, _, p_, _ in plan)} = {total} von {capacity} Adressen im "
             f"/{prefix} – passt" + (f", {free} Adressen bleiben frei." if free else " genau.")),
        Step("Lückenlos vergeben",
             f"Jeder Block beginnt direkt hinter dem vorigen (große zuerst, dann liegen alle an ihren Grenzen):<br>{lines}"),
        Step("Ergebnis",
             f"Abteilung {name}: {mono(int_to_ip(net) + '/' + str(p))}, Broadcast {mono(int_to_ip(bc))}, "
             f"Hosts {int_to_ip(net + 1)} – {int_to_ip(bc - 1)}."),
    ]
    return Solution(answers, f"{name}: {int_to_ip(net)}/{p}, Broadcast {int_to_ip(bc)}", steps)


def _solve_zusammenfassen(task: "Task", answers: dict[str, str]) -> Solution:
    q = task.prefix
    count = task.subnet_count or 2
    first = task.ip
    last = task.ip2 if task.ip2 is not None else first
    p = common_prefix_length(first, last)
    summary_net = network_address(first, p)
    covered = block_size(p) // block_size(q)
    mask = mask_from_prefix(p)
    io = min(p // 8, 3)
    if covered == count:
        scope = (f"Das /{p} umfasst genau {covered} × /{q} – genau die gegebenen Netze, nichts zusätzlich.")
    else:
        before = (first - summary_net) // block_size(q)
        after = covered - count - before
        extra = []
        if before:
            extra.append(f"{before} davor (ab {int_to_ip(summary_net)})")
        if after:
            extra.append(f"{after} dahinter (bis {int_to_ip(summary_net + block_size(p) - block_size(q))})")
        if count & (count - 1):
            why = f"{count} ist keine Zweierpotenz, deshalb passen {count} Netze nie genau in eine einzige Route."
        else:
            why = (f"Genau passen würden {count} Netze nur, wenn das erste an einer Grenze von {count} × /{q} "
                   f"beginnen würde – hier liegen sie quer dazu.")
        scope = (f"Das /{p} umfasst {covered} × /{q}, also {covered - count} Netze mehr als gegeben: "
                 f"{' und '.join(extra)}. {why} Eine kleinere einzelne Route gibt es nicht; ohne Zusatznetze "
                 f"bräuchte man mehrere Routen.")
    steps = [
        Step("Erstes und letztes Netz binär",
             f"Es reicht, das erste ({mono(int_to_ip(first))}) und das letzte Netz ({mono(int_to_ip(last))}) zu "
             f"vergleichen – alle anderen liegen dazwischen.",
             [BitRow("Erstes Netz", first, q, "ip", int_to_ip(first)),
              BitRow("Letztes Netz", last, q, "ip", int_to_ip(last))]),
        Step("Gemeinsame Bits zählen",
             f"Von links stimmen {mono(str(p))} Bit überein; das erste abweichende Bit ist Bit {p + 1} "
             f"(Oktett {min(p // 8 + 1, 4)}). Daraus wird der Präfix der Sammelroute.",
             [BitRow("Sammelmaske", mask, p, "mask", int_to_ip(mask))]),
        Step("Sammelroute bilden",
             f"Netzadresse = gemeinsamer Teil, alle Bits danach 0 → {mono(int_to_ip(summary_net) + '/' + str(p))} "
             f"(Maske {int_to_ip(mask)}"
             + (f"; im Oktett {io + 1}: {octets(first)[io]} → {octets(summary_net)[io]}" if octets(first)[io] != octets(summary_net)[io] else "")
             + ").",
             [BitRow("Sammelroute", summary_net, p, "result", int_to_ip(summary_net))]),
        Step("Umfang prüfen", scope),
        Step("Ergebnis", f"Sammelroute {mono(int_to_ip(summary_net) + '/' + str(p))}."),
    ]
    return Solution(answers, f"Sammelroute {int_to_ip(summary_net)}/{p}", steps)


def _solve_adressart(task: "Task", answers: dict[str, str]) -> Solution:
    ip, prefix = task.ip, task.prefix
    net, bc = network_address(ip, prefix), broadcast_address(ip, prefix)
    kind = address_kind(ip, prefix)
    names = {"netz": "Netzadresse", "broadcast": "Broadcast-Adresse", "host": "Hostadresse"}
    hb = 32 - prefix
    if on_octet_boundary(prefix):
        block_text = (f"/{prefix} endet an einer Oktettgrenze: Die Host-Oktette sind komplett 0 (Netz) "
                      f"bzw. komplett 255 (Broadcast).")
    else:
        io = interesting_octet(prefix)
        block_text = (f"Im interessanten Oktett {io + 1} beträgt die Blockgröße {octet_block_size(prefix)}: "
                      f"{octets(ip)[io]} liegt im Block {octets(net)[io]} – {octets(bc)[io]}.")
    reason = {
        "netz": "Alle Hostbits sind 0 – die Adresse ist die Netzadresse selbst und darf keinem Gerät gehören.",
        "broadcast": "Alle Hostbits sind 1 – die Adresse ist der Broadcast des Subnetzes und darf keinem Gerät gehören.",
        "host": "Die Hostbits sind weder alle 0 noch alle 1 – eine normale Hostadresse, die ein Gerät bekommen darf.",
    }[kind]
    steps = [
        Step("Hostbits bestimmen", f"/{prefix} → 32 − {prefix} = {mono(str(hb))} Hostbits."),
        Step("Block finden", block_text),
        Step("Netz und Broadcast des Subnetzes",
             f"Netzadresse {mono(int_to_ip(net))}, Broadcast {mono(int_to_ip(bc))}.",
             [BitRow("Adresse", ip, prefix, "ip", int_to_ip(ip)),
              BitRow("Netzadresse", net, prefix, "result", int_to_ip(net)),
              BitRow("Broadcast", bc, prefix, "result", int_to_ip(bc))]),
        Step("Vergleichen", reason),
        Step("Ergebnis", f"{mono(int_to_ip(ip) + '/' + str(prefix))} ist eine {names[kind]}."),
    ]
    return Solution(answers, names[kind], steps)


def _solve_subnetting_hosts(task: "Task", answers: dict[str, str]) -> Solution:
    """Subnetting nach Hostbedarf: Hosts → Adressen → Hostbits → Präfix → Anzahl → Subnetz Nr. k."""
    prefix = task.prefix
    hosts = task.hosts_needed or 0
    k = task.subnet_index or 1
    new_prefix = prefix_for_hosts(hosts)
    hb = 32 - new_prefix
    size = block_size(new_prefix)
    subnet_bits = new_prefix - prefix
    count = 2 ** subnet_bits
    base = network_address(task.ip, prefix)
    sub_net = base + (k - 1) * size
    sub_bc = sub_net + size - 1
    io = (new_prefix - 1) // 8
    step_oct = 2 ** ((io + 1) * 8 - new_prefix)
    steps = [
        Step("Adressen je Subnetz bestimmen",
             f"{hosts} Hosts + 2 (Netz- und Broadcast-Adresse) = {mono(str(hosts + 2))} Adressen. "
             f"Kleinste passende Zweierpotenz: 2<sup>{hb}</sup> = {mono(str(size))} "
             f"(2<sup>{hb - 1}</sup> = {size // 2} wäre zu klein)."),
        Step("Neuen Präfix berechnen",
             f"{hb} {_plural(hb, 'Hostbit', 'Hostbits')} → 32 − {hb} = {mono('/' + str(new_prefix))}, "
             f"Maske {mono(int_to_ip(mask_from_prefix(new_prefix)))} ({usable_hosts(new_prefix)} nutzbare Hosts).",
             [BitRow("Alte Maske", mask_from_prefix(prefix), prefix, "mask", int_to_ip(mask_from_prefix(prefix))),
              BitRow("Neue Maske", mask_from_prefix(new_prefix), new_prefix, "mask", int_to_ip(mask_from_prefix(new_prefix)))]),
        Step("Anzahl der Subnetze",
             f"Von /{prefix} bis /{new_prefix} kommen {subnet_bits} {_plural(subnet_bits, 'Subnetzbit', 'Subnetzbits')} dazu: "
             f"2<sup>{subnet_bits}</sup> = {mono(str(count))} Subnetze. Im Oktett {io + 1} wächst die Netzadresse "
             f"von Subnetz zu Subnetz um {mono(str(step_oct))}."),
        Step(f"Subnetz Nr. {k} finden",
             f"Start = Ausgangsnetz + ({k} − 1) × {size} Adressen = {mono(int_to_ip(base))} + {(k - 1) * size} "
             f"= {mono(int_to_ip(sub_net))} (im Oktett {io + 1}: {octets(base)[io]} + {(k - 1) * step_oct} = {octets(sub_net)[io]})",
             [BitRow("Ausgangsnetz", base, prefix, "ip", int_to_ip(base)),
              BitRow(f"Subnetz {k}", sub_net, new_prefix, "result", int_to_ip(sub_net))]),
        Step("Ergebnis",
             f"/{new_prefix}, {count} Subnetze. Subnetz {k}: {mono(int_to_ip(sub_net) + '/' + str(new_prefix))}, "
             f"Broadcast {mono(int_to_ip(sub_bc))}, Hosts {int_to_ip(sub_net + 1)} – {int_to_ip(sub_bc - 1)}."),
    ]
    return Solution(answers, f"/{new_prefix}, {count} Subnetze · Subnetz {k}: {int_to_ip(sub_net)}/{new_prefix}", steps)


# ----------------------------------------------------------------------------
# Kontrolle mit dem ipaddress-Modul (nur zur Verifikation!)
# ----------------------------------------------------------------------------

def verify_with_ipaddress(task: "Task") -> bool:
    """Prüft die erwarteten Antworten einer Aufgabe gegen das Standardmodul ipaddress."""
    import ipaddress

    expected = {f.key: f.expected for f in task.fields}
    ref: dict[str, str] = {}
    kind = task.kind

    if kind in ("netz", "broadcast", "bereich", "hosts", "maske", "cidr"):
        net = ipaddress.ip_network(f"{int_to_ip(task.ip)}/{task.prefix}", strict=False)
        # hosts() nicht auflisten (bei /8 wären das 16 Mio. Adressen) – Grenzen direkt berechnen
        if net.prefixlen <= 30:
            first, last = net.network_address + 1, net.broadcast_address - 1
            host_count = net.num_addresses - 2
        else:
            first, last = net.network_address, net.broadcast_address
            host_count = net.num_addresses
        ref = {
            "netz": str(net.network_address),
            "broadcast": str(net.broadcast_address),
            "erster": str(first),
            "letzter": str(last),
            "hosts": str(host_count),
            "maske": str(net.netmask),
            "cidr": str(net.prefixlen),
        }
    elif kind == "gleiches_netz":
        n1 = ipaddress.ip_network(f"{int_to_ip(task.ip)}/{task.prefix}", strict=False)
        same = ipaddress.ip_address(int_to_ip(task.ip2 or 0)) in n1
        ref = {"gleich": "ja" if same else "nein"}
    elif kind == "praefix_hosts":
        # ipaddress kennt keine direkte Funktion; wir prüfen, dass das Netz genug Hosts hat
        p = int(expected["cidr"])
        net = ipaddress.ip_network(f"0.0.0.0/{p}")
        bigger = ipaddress.ip_network(f"0.0.0.0/{p + 1}")
        ok = net.num_addresses - 2 >= (task.hosts_needed or 0) > bigger.num_addresses - 2
        ref = {"cidr": expected["cidr"] if ok else "?", "maske": str(net.netmask)}
    elif kind == "subnetting":
        import itertools

        base = ipaddress.ip_network(f"{int_to_ip(task.ip)}/{task.prefix}", strict=False)
        new_prefix = int(expected["cidr"])
        count = 2 ** (new_prefix - base.prefixlen)
        if task.hosts_needed is not None:
            # kleinstes Subnetz mit genug Hosts: /neu reicht, /neu+1 nicht mehr
            fits = ipaddress.ip_network(f"0.0.0.0/{new_prefix}").num_addresses - 2 >= task.hosts_needed
            too_small = ipaddress.ip_network(f"0.0.0.0/{new_prefix + 1}").num_addresses - 2 < task.hosts_needed
            ok = fits and too_small
        else:
            # kleinster Präfix mit mindestens der verlangten Anzahl Subnetze
            wanted = task.subnet_count or 0
            ok = count >= wanted > count // 2
        sub = next(itertools.islice(base.subnets(new_prefix=new_prefix), (task.subnet_index or 1) - 1, None))
        ref = {"cidr": str(new_prefix) if ok else "?", "anzahl": str(count),
               "netz": str(sub.network_address), "broadcast": str(sub.broadcast_address)}

    elif kind == "vlsm":
        base = ipaddress.ip_network(f"{int_to_ip(task.ip)}/{task.prefix}", strict=False)
        cursor = int(base.network_address)
        target = None
        for name, hosts in sorted(task.data.get("demands", []), key=lambda d: (-int(d[1]), str(d[0]))):
            p = 30  # kleinstes Netz, das genug Hosts fasst
            while p > 0 and ipaddress.ip_network(f"0.0.0.0/{p}").num_addresses - 2 < int(hosts):
                p -= 1
            try:
                net = ipaddress.ip_network((cursor, p))  # strict: muss an seiner Grenze liegen
            except ValueError:
                return False
            if not net.subnet_of(base):
                return False
            if name == task.data.get("target"):
                target = net
            cursor = int(net.broadcast_address) + 1
        if target is None:
            return False
        ref = {"netz": str(target.network_address), "cidr": str(target.prefixlen), "broadcast": str(target.broadcast_address)}
    elif kind == "zusammenfassen":
        q, count = task.prefix, task.subnet_count or 0
        nets = [ipaddress.ip_network((task.ip + i * 2 ** (32 - q), q)) for i in range(count)]
        if count < 2 or int(nets[-1].network_address) != task.ip2:
            return False
        summary = nets[0]
        while not all(n.subnet_of(summary) for n in nets):
            summary = summary.supernet()
        ref = {"netz": str(summary.network_address), "cidr": str(summary.prefixlen)}
    elif kind == "adressart":
        net = ipaddress.ip_network(f"{int_to_ip(task.ip)}/{task.prefix}", strict=False)
        addr = ipaddress.ip_address(int_to_ip(task.ip))
        ref = {"art": "netz" if addr == net.network_address else ("broadcast" if addr == net.broadcast_address else "host")}

    return all(ref.get(key) == value for key, value in expected.items())
