"""Aufgabenerzeugung für den Subnetz-Trainer."""
from __future__ import annotations

import random

from taskmodel import Field, Task, placeholder_for  # noqa: F401  (Re-Export für Tests/Tools)
from solver import (
    block_size,
    broadcast_address,
    first_host,
    int_to_ip,
    interesting_octet,
    last_host,
    mask_from_prefix,
    network_address,
    octet_block_size,
    on_octet_boundary,
    prefix_for_hosts,
    usable_hosts,
    vlsm_plan,
)

# Aufgabentypen: Schlüssel -> (Titel, Kurzbeschreibung für Einstellungen)
KINDS: dict[str, tuple[str, str]] = {
    "netz": ("Netzadresse", "IP + Präfix → Netzadresse"),
    "broadcast": ("Broadcast-Adresse", "IP + Präfix → Broadcast"),
    "bereich": ("Host-Bereich", "Erster und letzter Host"),
    "hosts": ("Anzahl Hosts", "Präfix → nutzbare Hosts"),
    "maske": ("Subnetzmaske", "Präfix → Maske dezimal"),
    "cidr": ("Präfixlänge", "Maske → /n"),
    "gleiches_netz": ("Gleiches Subnetz?", "Zwei IPs vergleichen"),
    "praefix_hosts": ("Präfix für Hosts", "Hostanzahl → kleinstes passendes Netz"),
    "subnetting": ("Subnetze bilden", "Netz in n Subnetze teilen"),
    "vlsm": ("VLSM", "Netz nach Hostbedarf auf Abteilungen verteilen"),
    "zusammenfassen": ("Netze zusammenfassen", "kleinste Sammelroute (Supernetting)"),
    "adressart": ("Adressart erkennen", "Netz-, Broadcast- oder Hostadresse?"),
}

DIFFICULTIES: dict[str, str] = {
    "leicht": "Leicht",
    "mittel": "Mittel",
    "schwer": "Schwer",
}

# Welche Typen sind bei welcher Schwierigkeit standardmäßig sinnvoll (neue, schwierigere Typen erst ab „Schwer“)
DEFAULT_KINDS_BY_DIFFICULTY: dict[str, list[str]] = {
    "leicht": ["netz", "broadcast", "bereich", "hosts", "maske", "cidr"],
    "mittel": ["netz", "broadcast", "bereich", "hosts", "maske", "cidr", "gleiches_netz", "praefix_hosts"],
    "schwer": list(KINDS),
}

# Aufgabentypen, bei denen der Präfix selbst die gesuchte Antwort ist
# (der Spickzettel darf dort keine Zeile hervorheben)
KINDS_WITH_PREFIX_ANSWER = {"cidr", "praefix_hosts", "vlsm", "zusammenfassen"}

# Unterkategorien: In welchem Oktett endet die Maske? (gilt für alle Typen mit IP + Präfix bzw. Maske)
OCTET_VARIANTS: dict[str, tuple[str, str]] = {
    "grenze": ("Oktettgrenze (/8, /16, /24)", "nur ganze Oktette, kein Teil-Oktett"),
    "okt2": ("2. Oktett (/9–/15)", "Grenze mitten im 2. Oktett"),
    "okt3": ("3. Oktett (/17–/23)", "Grenze mitten im 3. Oktett"),
    "okt4": ("4. Oktett (/25–/30)", "Grenze mitten im 4. Oktett"),
}
OCTET_PREFIXES: dict[str, list[int]] = {
    "grenze": [8, 16, 24],
    "okt2": list(range(9, 16)),
    "okt3": list(range(17, 24)),
    "okt4": list(range(25, 31)),
}
OCTET_KINDS = ("netz", "broadcast", "bereich", "hosts", "maske", "cidr", "gleiches_netz")
SUBNETTING_VARIANTS: dict[str, tuple[str, str]] = {
    "anzahl": ("nach Anzahl Subnetze", "Netz in n gleich große Subnetze teilen"),
    "hosts": ("nach Hosts pro Subnetz", "kleinste Subnetze für mindestens h Hosts"),
}
VARIANTS: dict[str, dict[str, tuple[str, str]]] = {
    **{kind: OCTET_VARIANTS for kind in OCTET_KINDS},
    "subnetting": SUBNETTING_VARIANTS,
}


def octet_variant(prefix: int) -> str:
    """Unterkategorie einer Präfixlänge: Oktettgrenze oder das Oktett, in dem die Maske endet."""
    return "grenze" if prefix % 8 == 0 else f"okt{prefix // 8 + 1}"


# ----------------------------------------------------------------------------
# Zufallshilfen
# ----------------------------------------------------------------------------

def _random_prefix(difficulty: str, rng: random.Random, lo: int = 8, hi: int = 30, variant: str = "") -> int:
    if variant in OCTET_PREFIXES:
        # gewählte Unterkategorie hat Vorrang vor dem Zahlenbereich der Schwierigkeit
        chosen = [p for p in OCTET_PREFIXES[variant] if lo <= p <= hi]
        if chosen:
            return rng.choice(chosen)
    if difficulty == "leicht":
        pool = [8, 16, 24, 24, 25, 25, 26, 26, 27, 27, 28, 28, 29, 30]
    elif difficulty == "mittel":
        pool = list(range(16, 31))
    else:
        pool = list(range(8, 31))
    pool = [p for p in pool if lo <= p <= hi] or [max(lo, min(hi, 24))]
    return rng.choice(pool)


def _random_ip(rng: random.Random, prefix: int, avoid_edges: bool = True) -> int:
    """Erzeugt eine 'realistische' IPv4-Adresse, bevorzugt aus privaten Bereichen."""
    first = rng.choice([10, 10, 172, 192, 192, 192, rng.randint(1, 223)])
    if first == 172:
        second = rng.randint(16, 31)
    elif first == 192:
        second = 168
    elif first == 10:
        second = rng.randint(0, 255)
    else:
        if first == 127:
            first = 100
        second = rng.randint(0, 255)
    value = (first << 24) | (second << 16) | (rng.randint(0, 255) << 8) | rng.randint(1, 254)

    if avoid_edges and prefix <= 30:
        # Hostbits nicht alle 0 oder alle 1, sonst wäre die Aufgabe zu einfach
        net = network_address(value, prefix)
        bc = broadcast_address(value, prefix)
        if value in (net, bc):
            value = net + rng.randint(1, block_size(prefix) - 2)
    return value


def _ip_field(key: str, label: str, expected: int) -> Field:
    text = int_to_ip(expected)
    return Field(key, label, placeholder_for("ip", text), "ip", text)


def _netz_hint(prefix: int) -> str:
    if on_octet_boundary(prefix):
        n = prefix // 8
        kept = "Das erste Oktett bleibt" if n == 1 else f"Die ersten {n} Oktette bleiben"
        return (f"Die Maske /{prefix} endet genau an einer Oktettgrenze: {kept} wie in der IP, "
                f"alle weiteren Oktette werden 0.")
    return (f"Die Maske /{prefix} hat {32 - prefix} Hostbits. Setze alle Hostbits auf 0 – im interessanten "
            f"Oktett (Oktett {interesting_octet(prefix) + 1}) auf ein Vielfaches von {octet_block_size(prefix)} "
            f"abrunden, alle Oktette rechts davon werden 0.")


def _broadcast_hint(prefix: int) -> str:
    if on_octet_boundary(prefix):
        return "Erst die Netzadresse bilden, dann alle Host-Oktette auf 255 setzen."
    return (f"Erst die Netzadresse bilden. Im interessanten Oktett (Oktett {interesting_octet(prefix) + 1}) dann "
            f"Netzwert + {octet_block_size(prefix)} − 1 rechnen, alle Oktette rechts davon werden 255.")


# ----------------------------------------------------------------------------
# Erzeugung der einzelnen Typen
# ----------------------------------------------------------------------------

def _make_netz(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    prefix = _random_prefix(difficulty, rng, variant=variant)
    ip = _random_ip(rng, prefix)
    return Task(
        kind="netz", variant=octet_variant(prefix), difficulty=difficulty, title="Netzadresse bestimmen", show_bits=True,
        question="In welchem Netz liegt diese Adresse? Gib die Netzadresse an.",
        ip=ip, prefix=prefix, display=f"{int_to_ip(ip)} /{prefix}",
        fields=[_ip_field("netz", "Netzadresse", network_address(ip, prefix))],
        hint=_netz_hint(prefix),
    )


def _make_broadcast(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    prefix = _random_prefix(difficulty, rng, variant=variant)
    ip = _random_ip(rng, prefix)
    return Task(
        kind="broadcast", variant=octet_variant(prefix), difficulty=difficulty, title="Broadcast-Adresse bestimmen", show_bits=True,
        question="Wie lautet die Broadcast-Adresse des Subnetzes, in dem diese Adresse liegt?",
        ip=ip, prefix=prefix, display=f"{int_to_ip(ip)} /{prefix}",
        fields=[_ip_field("broadcast", "Broadcast-Adresse", broadcast_address(ip, prefix))],
        hint=_broadcast_hint(prefix),
    )


def _make_bereich(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    prefix = _random_prefix(difficulty, rng, hi=30, variant=variant)
    ip = _random_ip(rng, prefix)
    return Task(
        kind="bereich", variant=octet_variant(prefix), difficulty=difficulty, title="Host-Bereich bestimmen", show_bits=True,
        question="Welche Adressen können in diesem Subnetz an Hosts vergeben werden?",
        ip=ip, prefix=prefix, display=f"{int_to_ip(ip)} /{prefix}",
        fields=[
            _ip_field("erster", "Erster Host", first_host(ip, prefix)),
            _ip_field("letzter", "Letzter Host", last_host(ip, prefix)),
        ],
        hint="Erst Netzadresse (alle Hostbits 0) und Broadcast (alle Hostbits 1) bestimmen. "
             "Erster Host = Netzadresse + 1, letzter Host = Broadcast − 1.",
    )


def _make_hosts(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    prefix = _random_prefix(difficulty, rng, lo=8, hi=30, variant=variant)
    ip = _random_ip(rng, prefix)
    expected = str(usable_hosts(prefix))
    return Task(
        kind="hosts", variant=octet_variant(prefix), difficulty=difficulty, title="Nutzbare Hosts zählen", show_bits=True,
        question="Wie viele Hosts können in diesem Subnetz maximal adressiert werden?",
        ip=ip, prefix=prefix, display=f"{int_to_ip(ip)} /{prefix}",
        fields=[Field("hosts", "Nutzbare Hosts", placeholder_for("int", expected), "int", expected)],
        hint=f"Hostbits = 32 − {prefix}. Adressen = 2^Hostbits, davon zwei abziehen (Netzadresse und Broadcast).",
    )


def _make_maske(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    prefix = _random_prefix(difficulty, rng, lo=8, hi=30, variant=variant)
    mask = mask_from_prefix(prefix)
    expected = int_to_ip(mask)
    if on_octet_boundary(prefix):
        n = prefix // 8
        hint = (f"{prefix} Einsen = {n} {'volles Oktett' if n == 1 else 'volle Oktette'} (255), "
                f"die übrigen Oktette sind 0 – ein Teil-Oktett gibt es nicht.")
    else:
        hint = f"{prefix} Einsen von links. Volle Oktette = 255; das Teil-Oktett aus 128, 64, 32, … zusammensetzen."
    return Task(
        kind="maske", variant=octet_variant(prefix), difficulty=difficulty, title="Subnetzmaske ableiten",
        question="Wie lautet die Subnetzmaske in Dezimalschreibweise?",
        ip=mask, prefix=prefix, display=f"/{prefix}",
        fields=[Field("maske", "Subnetzmaske", placeholder_for("mask", expected), "mask", expected, strict=True)],
        hint=hint,
        show_bits=False,
    )


def _make_cidr(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    prefix = _random_prefix(difficulty, rng, lo=8, hi=30, variant=variant)
    mask = mask_from_prefix(prefix)
    return Task(
        kind="cidr", variant=octet_variant(prefix), difficulty=difficulty, title="Präfixlänge bestimmen",
        question="Welche Präfixlänge (CIDR-Schreibweise /n) gehört zu dieser Subnetzmaske?",
        ip=mask, prefix=prefix, display=int_to_ip(mask),
        fields=[Field("cidr", "Präfixlänge", placeholder_for("cidr", str(prefix)), "cidr", str(prefix))],
        hint="Einsen zählen: 255 = 8, 254 = 7, 252 = 6, 248 = 5, 240 = 4, 224 = 3, 192 = 2, 128 = 1.",
        show_bits=False,
    )


def _make_gleiches_netz(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    # ohne Vorgabe /16–/29; mit gewählter Unterkategorie auch das 2. Oktett (ab /9 – das Nachbarnetz
    # bleibt trotzdem im selben ersten Oktett)
    prefix = _random_prefix(difficulty, rng, lo=9 if variant else 16, hi=29, variant=variant)
    ip = _random_ip(rng, prefix)
    net = network_address(ip, prefix)
    size = block_size(prefix)
    first_octet = ip >> 24
    if rng.random() < 0.5:
        # gleiches Netz, anderer Host
        ip2 = net + rng.randint(1, size - 2)
        while ip2 == ip:
            ip2 = net + rng.randint(1, size - 2)
        expected = "ja"
    else:
        # Nachbarnetz – absichtlich nah dran (gleiches erstes Oktett), damit man rechnen muss
        def in_range(candidate: int) -> bool:
            return 0 <= candidate <= 0xFFFFFFFF and (candidate >> 24) == first_octet

        offset = rng.choice([1, 1, 2, -1, -1, -2])
        other = net + offset * size
        if not in_range(other):
            other = net - size if in_range(net - size) else net + size
        ip2 = other + rng.randint(1, size - 2)
        expected = "nein"
    return Task(
        kind="gleiches_netz", variant=octet_variant(prefix), difficulty=difficulty, title="Gleiches Subnetz?", show_bits=True,
        question="Liegen die beiden Adressen im selben Subnetz?",
        ip=ip, prefix=prefix, ip2=ip2,
        display=f"{int_to_ip(ip)}  ·  {int_to_ip(ip2)}",
        given=[("Subnetzmaske", f"/{prefix}  ({int_to_ip(mask_from_prefix(prefix))})")],
        fields=[Field("gleich", "Gleiches Subnetz?", "", "bool", expected,
                      choices=[("ja", "Ja, gleiches Subnetz"), ("nein", "Nein, verschieden")])],
        hint="Bilde für beide Adressen die Netzadresse (IP AND Maske) und vergleiche.",
    )


def _make_praefix_hosts(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    # Präfix höchstens /29, damit immer mindestens 3 Hosts verlangt werden
    # (bei 2 Hosts würde die RFC-3021-Ausnahme /31 die klassische Antwort /30 infrage stellen)
    if difficulty == "leicht":
        prefix = rng.randint(24, 29)
    elif difficulty == "mittel":
        prefix = rng.randint(20, 29)
    else:
        prefix = rng.randint(16, 29)
    lo = usable_hosts(prefix + 1) + 1
    hi = usable_hosts(prefix)
    hosts = rng.randint(lo, hi)
    p = prefix_for_hosts(hosts)
    mask_text = int_to_ip(mask_from_prefix(p))
    return Task(
        kind="praefix_hosts", difficulty=difficulty, title="Präfix für Hostanzahl",
        question=f"Ein Subnetz soll mindestens {hosts} Hosts aufnehmen. Welche Präfixlänge ergibt das kleinste "
                 f"Subnetz, das dafür ausreicht?",
        ip=0, prefix=p, hosts_needed=hosts, display=f"{hosts} Hosts",
        fields=[
            Field("cidr", "Präfixlänge", placeholder_for("cidr", str(p)), "cidr", str(p)),
            Field("maske", "Subnetzmaske", placeholder_for("mask", mask_text), "mask", mask_text),
        ],
        hint=f"{hosts} + 2 Adressen nötig → nächste Zweierpotenz → Hostbits → 32 − Hostbits.",
        show_bits=False,
    )


def _make_subnetting(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    if not variant:
        # ohne Vorgabe: bis „Mittel“ nach Anzahl Subnetze, bei „Schwer“ beide Arten
        variant = rng.choice(["anzahl", "hosts"]) if difficulty == "schwer" else "anzahl"
    if variant == "hosts":
        return _make_subnetting_hosts(difficulty, rng)
    if difficulty == "leicht":
        prefix = 24
    elif difficulty == "mittel":
        prefix = rng.choice([16, 20, 24, 24])
    else:
        prefix = rng.randint(16, 26)
    extra = rng.randint(1, min(4, 30 - prefix))
    count = 2 ** extra
    k = rng.randint(1, count)
    ip = _random_ip(rng, prefix, avoid_edges=False)
    base = network_address(ip, prefix)
    new_prefix = prefix + extra
    size = block_size(new_prefix)
    sub_net = base + (k - 1) * size
    return Task(
        kind="subnetting", variant="anzahl", difficulty=difficulty, title="Subnetze bilden", show_bits=True,
        question=f"Das Netz soll in {count} gleich große Subnetze aufgeteilt werden. "
                 f"Bestimme den neuen Präfix sowie Netz- und Broadcast-Adresse von Subnetz Nr. {k} "
                 f"(das erste Subnetz ist Nr. 1).",
        ip=base, prefix=prefix, subnet_count=count, subnet_index=k,
        display=f"{int_to_ip(base)} /{prefix}",
        given=[("Anzahl Subnetze", str(count)), ("Gesuchtes Subnetz", f"Nr. {k} von {count}")],
        fields=[
            Field("cidr", "Neuer Präfix", placeholder_for("cidr", str(new_prefix)), "cidr", str(new_prefix)),
            _ip_field("netz", f"Netzadresse Subnetz {k}", sub_net),
            _ip_field("broadcast", f"Broadcast Subnetz {k}", sub_net + size - 1),
        ],
        hint="Anzahl Subnetze als Zweierpotenz 2^s schreiben → s Bit zum Präfix addieren. "
             "Größe eines Subnetzes = 2^(32 − neuer Präfix) Adressen; "
             "Subnetz Nr. k beginnt bei Ausgangsnetz + (k − 1) × Größe.",
    )


def _make_subnetting_hosts(difficulty: str, rng: random.Random) -> Task:
    """Subnetting nach Hostbedarf: kleinstes Subnetz für mindestens h Hosts, daraus Präfix und Anzahl."""
    if difficulty == "leicht":
        prefix = 24
        new_prefix = rng.randint(25, 29)
    elif difficulty == "mittel":
        prefix = rng.choice([16, 20, 24, 24])
        new_prefix = rng.randint(prefix + 1, min(29, prefix + 8))
    else:
        prefix = rng.randint(16, 26)
        new_prefix = rng.randint(prefix + 1, min(29, prefix + 10))
    # höchstens /29, damit immer mindestens 3 Hosts verlangt werden (bei 2 wäre /31 nach RFC 3021 strittig)
    hosts = rng.randint(usable_hosts(new_prefix + 1) + 1, usable_hosts(new_prefix))
    count = 2 ** (new_prefix - prefix)
    k = rng.randint(1, min(count, 64 if difficulty == "schwer" else 16))
    ip = _random_ip(rng, prefix, avoid_edges=False)
    base = network_address(ip, prefix)
    size = block_size(new_prefix)
    sub_net = base + (k - 1) * size
    return Task(
        kind="subnetting", variant="hosts", difficulty=difficulty, title="Subnetze nach Hostbedarf bilden",
        show_bits=True,
        question=f"Das Netz soll in möglichst kleine, gleich große Subnetze mit mindestens {hosts} Hosts je Subnetz "
                 f"aufgeteilt werden. Bestimme den neuen Präfix, die Anzahl der Subnetze sowie Netz- und "
                 f"Broadcast-Adresse von Subnetz Nr. {k} (das erste Subnetz ist Nr. 1).",
        ip=base, prefix=prefix, hosts_needed=hosts, subnet_count=count, subnet_index=k,
        display=f"{int_to_ip(base)} /{prefix}",
        given=[("Hosts je Subnetz", f"mindestens {hosts}"), ("Gesuchtes Subnetz", f"Nr. {k}")],
        fields=[
            Field("cidr", "Neuer Präfix", placeholder_for("cidr", str(new_prefix)), "cidr", str(new_prefix)),
            Field("anzahl", "Anzahl Subnetze", placeholder_for("int", str(count)), "int", str(count)),
            _ip_field("netz", f"Netzadresse Subnetz {k}", sub_net),
            _ip_field("broadcast", f"Broadcast Subnetz {k}", sub_net + size - 1),
        ],
        # keine Ziffern im Hinweis – er darf weder Präfix noch Anzahl verraten
        hint="Zu den Hosts kommen Netz- und Broadcast-Adresse dazu; die nächste Zweierpotenz ergibt die Hostbits "
             "und damit den neuen Präfix. Anzahl Subnetze = zwei hoch (neuer − alter Präfix). Subnetz Nr. k beginnt "
             "bei Ausgangsnetz + (k − 1) × Größe.",
    )


def _make_vlsm(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    """VLSM: 3–4 Abteilungen mit Hostbedarf, Vergabe der Größe nach lückenlos ab Netzanfang."""
    if difficulty == "leicht":
        prefix, count = 24, 3
    elif difficulty == "mittel":
        prefix, count = rng.choice([24, 24, 23]), rng.choice([3, 4])
    else:
        prefix, count = rng.choice([22, 23, 24]), 4
    capacity = block_size(prefix)
    sizes: list[int] = []
    for _ in range(100):  # Blockpräfixe absteigend groß, zusammen höchstens so groß wie das Netz
        sizes = [rng.randint(prefix + 1, prefix + 2)]
        while len(sizes) < count:
            sizes.append(rng.randint(sizes[-1], min(29, sizes[-1] + 2)))
        if sum(block_size(p) for p in sizes) <= capacity and sizes[-1] <= 29:
            break
    else:
        sizes = [min(29, prefix + i + 1) for i in range(count)]
    # Hostbedarf, für den genau dieser Block der kleinste passende ist (mindestens 3 Hosts, RFC 3021)
    hosts = [rng.randint(usable_hosts(p + 1) + 1, usable_hosts(p)) for p in sizes]
    if difficulty != "leicht" and rng.random() < 0.35:
        same = [i for i in range(1, count) if sizes[i] == sizes[i - 1]]
        if same:  # gleicher Bedarf -> alphabetische Reihenfolge entscheidet
            i = rng.choice(same)
            hosts[i] = hosts[i - 1]
    names = ["A", "B", "C", "D"][:count]
    rng.shuffle(hosts)  # Buchstaben nicht in Größenreihenfolge
    demands = [[name, h] for name, h in zip(names, hosts)]
    target = rng.choice(names)
    base = network_address(_random_ip(rng, prefix, avoid_edges=False), prefix)
    plan = {name: (p, net) for name, _, p, net in vlsm_plan(base, prefix, demands)}
    p, net = plan[target]
    return Task(
        kind="vlsm", difficulty=difficulty, title="VLSM: Netz nach Bedarf aufteilen",
        question=f"Das Netz wird per VLSM auf die Abteilungen verteilt: größter Hostbedarf zuerst (bei gleichem Bedarf "
                 f"alphabetisch), jeweils das kleinste passende Subnetz, lückenlos ab dem Netzanfang. Bestimme Netzadresse, "
                 f"Präfix und Broadcast von Abteilung {target}.",
        ip=base, prefix=prefix, display=f"{int_to_ip(base)} /{prefix}",
        given=[(f"Abteilung {name}", f"{h} Hosts") for name, h in demands],
        fields=[
            _ip_field("netz", f"Netzadresse {target}", net),
            Field("cidr", f"Präfix {target}", placeholder_for("cidr", str(p)), "cidr", str(p)),
            _ip_field("broadcast", f"Broadcast {target}", net + block_size(p) - 1),
        ],
        hint="Bedarf absteigend sortieren (gleicher Bedarf: alphabetisch). Je Abteilung: Hosts plus Netz- und "
             "Broadcast-Adresse → nächste Zweierpotenz = Blockgröße. Die Blöcke der Reihe nach lückenlos ab "
             "Netzanfang vergeben – jeder beginnt dort, wo der vorige endet.",
        data={"demands": demands, "target": target},
    )


def _make_zusammenfassen(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    """Supernetting: 2–8 lückenlose Netze gleicher Größe -> kleinste gemeinsame Sammelroute."""
    if difficulty == "leicht":
        q, count, aligned = 24, rng.choice([2, 4]), True
    elif difficulty == "mittel":
        q, count, aligned = rng.choice([24, 24, 16, 26]), rng.randint(2, 8), rng.random() < 0.7
    else:
        q, count, aligned = rng.randint(18, 27), rng.randint(2, 8), rng.random() < 0.5
    size = block_size(q)
    region = network_address(_random_ip(rng, max(8, q - 4), avoid_edges=False), max(8, q - 4))  # 16 Netze Platz
    if aligned:
        count = 1 << (count - 1).bit_length()  # 2, 4 oder 8 Netze ab einer passenden Grenze
        start_index = rng.randrange(0, 16, count)
    else:
        while True:  # absichtlich nicht ausgerichtet -> Sammelroute enthält zusätzliche Netze
            start_index = rng.randint(0, 16 - count)
            if count & (count - 1) or start_index % count:
                break
            count = rng.randint(2, 8)
    first = region + start_index * size
    last = first + (count - 1) * size
    p = 32 - (first ^ last).bit_length()
    summary = network_address(first, p)
    nets = ", ".join(f"{int_to_ip(first + i * size)}/{q}" for i in range(count))
    return Task(
        kind="zusammenfassen", difficulty=difficulty, title="Netze zusammenfassen (Supernetting)",
        question=f"Die {count} Netze {nets} sollen mit einer einzigen Route erreicht werden. Wie lautet die kleinste "
                 f"Sammelroute, die alle enthält?",
        ip=first, ip2=last, prefix=q, subnet_count=count,
        display=f"{int_to_ip(first)} – {int_to_ip(last)}",
        given=[("Netze", f"{count} × /{q}, lückenlos")],
        fields=[
            _ip_field("netz", "Netzadresse der Sammelroute", summary),
            Field("cidr", "Präfix der Sammelroute", placeholder_for("cidr", str(p)), "cidr", str(p)),
        ],
        hint="Erstes und letztes Netz binär untereinanderschreiben und die gleichen Bits von links zählen – das ist "
             "der Präfix. Netzadresse = gemeinsamer Teil, der Rest wird 0.",
    )


def _make_adressart(difficulty: str, rng: random.Random, variant: str = "") -> Task:
    """Netz-, Broadcast- oder Hostadresse? Ohne Bit-Anzeige – die würde die Antwort verraten."""
    prefix = _random_prefix(difficulty, rng, lo=24 if difficulty == "leicht" else 16, hi=30)
    ip = _random_ip(rng, prefix)
    net, size = network_address(ip, prefix), block_size(prefix)
    answer = rng.choice(["netz", "broadcast", "host"])
    if answer == "netz":
        ip = net
    elif answer == "broadcast":
        ip = net + size - 1
    elif difficulty != "leicht" and size >= 8 and rng.random() < 0.5:
        # sieht „rund“ aus, ist aber eine Hostadresse (Netz bzw. Broadcast eines kleineren Subnetzes)
        ip = net + size // 2 - rng.choice([0, 1])
    return Task(
        kind="adressart", difficulty=difficulty, title="Adressart erkennen",
        question="Ist diese Adresse in ihrem Subnetz die Netzadresse, die Broadcast-Adresse oder eine Hostadresse?",
        ip=ip, prefix=prefix, display=f"{int_to_ip(ip)} /{prefix}",
        fields=[Field("art", "Adressart", "", "choice", answer,
                      choices=[("netz", "Netzadresse"), ("broadcast", "Broadcast-Adresse"), ("host", "Hostadresse")])],
        hint="Bestimme Netzadresse (alle Hostbits 0) und Broadcast (alle Hostbits 1) des Subnetzes. Ist die Adresse "
             "keine von beiden, ist sie eine Hostadresse.",
        show_bits=False,
    )


_MAKERS = {
    "netz": _make_netz,
    "broadcast": _make_broadcast,
    "bereich": _make_bereich,
    "hosts": _make_hosts,
    "maske": _make_maske,
    "cidr": _make_cidr,
    "gleiches_netz": _make_gleiches_netz,
    "praefix_hosts": _make_praefix_hosts,
    "subnetting": _make_subnetting,
    "vlsm": _make_vlsm,
    "zusammenfassen": _make_zusammenfassen,
    "adressart": _make_adressart,
}


def make_task(kind: str, difficulty: str, rng: random.Random, variant: str = "") -> Task:
    """Erzeugt eine Subnetting-Aufgabe des gewünschten Typs (Einstieg für die Themen-Registry).

    ``variant``: gewählte Unterkategorie (siehe VARIANTS) oder "" = nach Schwierigkeit."""
    if variant and variant in VARIANTS.get(kind, {}):
        return _MAKERS[kind](difficulty, rng, variant)
    return _MAKERS[kind](difficulty, rng)


class TaskGenerator:
    """Erzeugt zufällige Subnetting-Aufgaben aus den aktivierten Typen (Tests und Werkzeuge)."""

    def __init__(self, seed: int | None = None) -> None:
        self.rng = random.Random(seed)
        self._last_kind: str | None = None

    def generate(self, difficulty: str = "mittel", kinds: list[str] | None = None) -> Task:
        pool = [k for k in (kinds or DEFAULT_KINDS_BY_DIFFICULTY[difficulty]) if k in _MAKERS]
        if not pool:
            pool = DEFAULT_KINDS_BY_DIFFICULTY[difficulty]
        # denselben Typ nicht zweimal hintereinander (wenn Auswahl groß genug)
        choices = [k for k in pool if k != self._last_kind] or pool
        kind = self.rng.choice(choices)
        self._last_kind = kind
        return _MAKERS[kind](difficulty, self.rng)

    def generate_kind(self, kind: str, difficulty: str = "mittel", variant: str = "") -> Task:
        self._last_kind = kind
        return make_task(kind, difficulty, self.rng, variant)
