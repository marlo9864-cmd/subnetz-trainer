"""Thema „Ports & Dienste“: die wichtigsten Ports, Stufe für Stufe von den Top 10 bis zu den Spezialfällen.

Die Tabelle :data:`PORTS` ist die einzige Quelle für Aufgaben, Lösungswege, Spickzettel und die
Lernstands-Gruppen (:attr:`PortsTopic.item_groups`). Jeder Eintrag hat einen stabilen Schlüssel –
er ist der Antwortwert bei ``port_dienst`` und der Eintrag im Statistikfeld ``item``.

Stufen: ``stufe1`` … ``stufe4`` sind gleichzeitig die Unterkategorien der tabellenbasierten Typen.
``port_bereich`` hängt nicht an Tabelleneinträgen und hat deshalb keine Unterkategorien.

Protokolle: ``*`` in der Anzeige markiert Sonderfälle (HTTP/3 über UDP, RDP zusätzlich UDP, LDAP auch
UDP, OpenVPN auch TCP, NFSv3 auch UDP). Diese Einträge werden nicht als TCP/UDP-Frage gestellt,
sondern im Lösungsweg erklärt.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from topics.base import Field, Solution, Step, Task, Topic, mono, placeholder_for


@dataclass(frozen=True)
class Port:
    """Ein Port eines Eintrags: Nummer, Transportprotokoll (``TCP``, ``UDP`` oder ``TCP und UDP``),
    Rolle bei Mehr-Port-Diensten und der IANA-Dienstname (für die unabhängige Kontrolle im Test)."""

    number: int
    proto: str
    role: str = ""
    iana: str = ""


@dataclass(frozen=True)
class Pair:
    """Ein Klartext→verschlüsselt-Paar (nur die acht eindeutigen Fälle)."""

    plain: str        # Schlüssel des Klartext-Eintrags
    label: str        # Name der verschlüsselten Variante
    port: int         # Port der verschlüsselten Variante
    stufe: int        # Stufe des Paars = höhere Stufe seiner beiden Einträge
    hint: str


# ----------------------------------------------------------------------------
# Die Tabelle – eine Quelle für alles
# ----------------------------------------------------------------------------

PORTS: tuple["Entry", ...] = ()


@dataclass(frozen=True)
class Entry:
    key: str
    rank: int
    stufe: int
    service: str
    family: str            # für die Distraktoren (gleiche Familie bevorzugt)
    ports: tuple[Port, ...]
    purpose: str
    encrypted: bool | None  # True = von Haus aus verschlüsselt, False = Klartext, None = nicht fragen
    proto_note: str         # Schritt 3 des Lösungswegs
    security: str           # Schritt 4 des Lösungswegs
    hint: str               # Merkhilfe ohne Lösung
    scenario: str           # vollständige Praxis-Frage für port_szenario
    scenario_port: int      # gesuchter Port im Szenario


PORTS = (
    Entry("https", 1, 1, "HTTPS", "web", (Port(443, "TCP", "", "https"),),
          "verschlüsseltes Web – HTTP über TLS", True,
          "TCP; HTTP/3 (*) läuft über UDP/QUIC.",
          "TLS verschlüsselt die Verbindung von Anfang an; HTTP/3 nutzt dafür QUIC über UDP.",
          "Das „S“ steht für TLS; HTTP/3 läuft über UDP/QUIC.",
          "Der Webshop soll nur noch verschlüsselt erreichbar sein. Welcher Port muss in der Firewall geöffnet werden?", 443),
    Entry("http", 2, 1, "HTTP", "web", (Port(80, "TCP", "", "http"),),
          "Web unverschlüsselt", False,
          "TCP.",
          "Klartext – jeder im Netz kann mitlesen. Die verschlüsselte Variante ist HTTPS auf Port 443.",
          "Die unverschlüsselte Variante des Web-Zugriffs.",
          "Ein alter Drucker hat nur eine unverschlüsselte Web-Oberfläche. Welchen Port spricht der Browser an?", 80),
    Entry("dns", 3, 1, "DNS", "namensdienst", (Port(53, "TCP und UDP", "", "domain"),),
          "Namensauflösung: Namen zu IP-Adressen", False,
          "UDP für normale Anfragen, TCP für Zonentransfer und große Antworten.",
          "Klartext – DNS-Anfragen sind mitlesbar. Verschlüsselt geht es mit DNS over TLS auf Port 853.",
          "Das Telefonbuch des Netzes: Namen zu Adressen, meist per UDP.",
          "Ein Client fragt den DNS-Server nach einem Namen. Welcher Port ist auf dem Server nötig?", 53),
    Entry("ssh", 4, 1, "SSH", "fernzugriff", (Port(22, "TCP", "", "ssh"),),
          "verschlüsselter Fernzugriff, auch SFTP/SCP", True,
          "TCP.",
          "Verschlüsselt von Anfang an – auch SFTP und SCP laufen darüber.",
          "Der verschlüsselte Nachfolger von Telnet.",
          "Ein Admin will einen Linux-Server per verschlüsselter Shell administrieren. Welcher Port muss offen sein?", 22),
    Entry("dhcp", 5, 1, "DHCP", "netzverwaltung",
          (Port(67, "UDP", "Server", "bootps"), Port(68, "UDP", "Client", "bootpc")),
          "automatische Vergabe von IP-Adressen", False,
          "UDP – Server 67, Client 68.",
          "Klartext – DHCP vergibt Adressen ohne Verschlüsselung.",
          "Server und Client nutzen aufeinanderfolgende Ports.",
          "Ein neuer Laptop wartet als DHCP-Client auf das Adressangebot des Servers. Auf welchem Port empfängt er es?",
          68),
    Entry("smtp", 6, 1, "SMTP", "mail", (Port(25, "TCP", "", "smtp"),),
          "Mailtransport zwischen Servern", False,
          "TCP.",
          "Klartext. STARTTLS kann die Verbindung nachträglich verschlüsseln; für Clients ist Submission "
          "(587/465) gedacht.",
          "Mailtransport zwischen Servern – nicht der Client-Versand.",
          "Zwei Mailserver tauschen Nachrichten aus. Welcher Port ist für den Transport nötig?", 25),
    Entry("rdp", 7, 1, "RDP", "fernzugriff", (Port(3389, "TCP", "", "ms-wbt-server"),),
          "Windows-Remotedesktop", True,
          "TCP; zusätzlich UDP (*) für den RDP-Transport.",
          "Verschlüsselt (TLS bzw. RDP-eigene Sicherheit) – der Port ist trotzdem ein beliebtes Angriffsziel.",
          "Windows-Remotedesktop, vierstellig im Bereich um 3400.",
          "Ein Techniker verbindet sich mit dem Windows-Remotedesktop eines Servers. Welcher Port muss offen sein?",
          3389),
    Entry("imap", 8, 1, "IMAP", "mail", (Port(143, "TCP", "", "imap"),),
          "Mails abrufen, sie bleiben auf dem Server", False,
          "TCP.",
          "Klartext. STARTTLS kann die Verbindung nachträglich verschlüsseln; die verschlüsselte Variante "
          "ist IMAPS auf Port 993.",
          "Mails bleiben auf dem Server; die TLS-Variante liegt im 99x-Bereich.",
          "Ein Mailclient soll Mails abrufen, sie aber auf dem Server lassen – noch ohne TLS. Welcher Port?", 143),
    Entry("pop3", 9, 1, "POP3", "mail", (Port(110, "TCP", "", "pop3"),),
          "Mails abrufen und herunterladen", False,
          "TCP.",
          "Klartext. STARTTLS kann die Verbindung nachträglich verschlüsseln; die verschlüsselte Variante "
          "ist POP3S auf Port 995.",
          "Mails werden heruntergeladen; die TLS-Variante liegt im 99x-Bereich.",
          "Ein Mailclient lädt Mails per POP3 herunter. Welcher Port?", 110),
    Entry("ftp", 10, 1, "FTP", "dateitransfer",
          (Port(21, "TCP", "Steuerung", "ftp"), Port(20, "TCP", "Daten, aktiver Modus", "ftp-data")),
          "Dateiübertragung mit getrennter Steuer- und Datenverbindung", False,
          "TCP – Steuerung 21, Daten 20.",
          "Klartext. AUTH TLS kann die Steuerverbindung nachträglich verschlüsseln; FTPS mit implizitem "
          "TLS nutzt Port 990.",
          "Zwei benachbarte Ports: Steuerung und Daten.",
          "Ein FTP-Client verbindet sich im aktiven Modus mit einem Server. Welcher Port trägt die Steuerung?", 21),

    Entry("telnet", 11, 2, "Telnet", "fernzugriff", (Port(23, "TCP", "", "telnet"),),
          "Fernzugriff im Klartext", False,
          "TCP.",
          "Klartext – Zugangsdaten reisen unverschlüsselt. Der verschlüsselte Ersatz ist SSH auf Port 22.",
          "Der Klartext-Vorgänger von SSH.",
          "Ein altes Gerät wird per Telnet administriert. Welcher Port muss offen sein?", 23),
    Entry("smtp_submission", 12, 2, "SMTP-Submission", "mail",
          (Port(587, "TCP", "STARTTLS", "submission"), Port(465, "TCP", "implizites TLS", "submissions")),
          "Mailversand vom Client", None,
          "TCP – 587 und 465.",
          "587 nutzt STARTTLS, 465 ist von Anfang an verschlüsselt (implizites TLS).",
          "Mailversand vom Client: ein Port mit STARTTLS, einer mit TLS von Anfang an.",
          "Ein Mailprogramm gibt eine Mail mit STARTTLS zum Versand an den Server. Welcher Port?", 587),
    Entry("imaps", 13, 2, "IMAPS", "mail", (Port(993, "TCP", "", "imaps"),),
          "IMAP über TLS", True,
          "TCP.",
          "IMAP über TLS – verschlüsselt von Anfang an.",
          "IMAP über TLS – im 99x-Bereich.",
          "Ein Mailclient ruft Mails per IMAPS (IMAP über TLS) ab. Welcher Port?", 993),
    Entry("pop3s", 14, 2, "POP3S", "mail", (Port(995, "TCP", "", "pop3s"),),
          "POP3 über TLS", True,
          "TCP.",
          "POP3 über TLS – verschlüsselt von Anfang an.",
          "POP3 über TLS – im 99x-Bereich.",
          "Ein Mailclient lädt Mails per POP3S (POP3 über TLS) herunter. Welcher Port?", 995),
    Entry("smb", 15, 2, "SMB", "dateitransfer", (Port(445, "TCP", "", "microsoft-ds"),),
          "Windows-Datei- und Druckerfreigabe", None,
          "TCP (SMB direkt; ältere NetBIOS-Sitzungen über TCP 139).",
          "Ab SMB 3 optional verschlüsselt (SMB Encryption); ältere Versionen sind Klartext.",
          "Windows-Datei- und Druckerfreigabe, direkt über TCP.",
          "Windows greift direkt über TCP auf eine Dateifreigabe zu. Welcher Port?", 445),
    Entry("ntp", 16, 2, "NTP", "netzverwaltung", (Port(123, "UDP", "", "ntp"),),
          "Zeitsynchronisation", False,
          "UDP.",
          "Klartext – NTP selbst verschlüsselt nicht; für Authentizität gibt es NTS (Port 4460).",
          "Zeitsynchronisation, UDP, unter 200.",
          "Ein Client synchronisiert seine Uhr mit einem Zeitserver. Welcher Port?", 123),
    Entry("snmp", 17, 2, "SNMP", "netzverwaltung",
          (Port(161, "UDP", "Abfragen", "snmp"), Port(162, "UDP", "Traps", "snmptrap")),
          "Netzwerkverwaltung und Monitoring", None,
          "UDP – 161 Abfragen, 162 Traps.",
          "SNMP v1/v2c laufen im Klartext, v3 kann verschlüsseln (authPriv).",
          "Abfragen und Traps sind zwei aufeinanderfolgende Ports.",
          "Ein Monitoring-Server fragt einen Switch per SNMP ab. Welcher Port auf dem Switch?", 161),
    Entry("ldap", 18, 2, "LDAP", "verzeichnis", (Port(389, "TCP", "", "ldap"),),
          "Verzeichnisdienst, z. B. Active Directory", False,
          "TCP; zusätzlich UDP (*) möglich.",
          "Klartext. STARTTLS kann die Verbindung nachträglich verschlüsseln; LDAPS auf Port 636 ist von "
          "Anfang an verschlüsselt.",
          "Verzeichnisdienst, zum Beispiel Active Directory.",
          "Ein Anmeldedienst fragt das Active Directory noch unverschlüsselt per LDAP nach Benutzern. "
          "Welcher Port?", 389),
    Entry("tftp", 19, 2, "TFTP", "dateitransfer", (Port(69, "UDP", "", "tftp"),),
          "einfache Dateiübertragung, z. B. PXE-Boot, Firmware", False,
          "UDP – TFTP ist einfacher und ungesichert.",
          "Klartext – kein Login, keine Verschlüsselung.",
          "Einfache Dateiübertragung per UDP, unter 100.",
          "Ein Router lädt beim PXE-Boot seine Firmware per TFTP. Welcher Port?", 69),
    Entry("syslog", 20, 2, "Syslog", "netzverwaltung", (Port(514, "UDP", "", "syslog"),),
          "Log-Meldungen sammeln", False,
          "UDP; TCP 514 ist rsh, Syslog über TCP nutzt 6514.",
          "Klartext; verschlüsselt z. B. über TLS (RFC 5425, Port 6514).",
          "Log-Meldungen per UDP; TCP auf derselben Nummer wäre rsh.",
          "Ein Router schickt seine Log-Meldungen per Syslog (UDP) an einen Sammelserver. Welcher Port?", 514),

    Entry("ldaps", 21, 3, "LDAPS", "verzeichnis", (Port(636, "TCP", "", "ldaps"),),
          "LDAP über TLS", True,
          "TCP.",
          "LDAP über TLS – verschlüsselt von Anfang an.",
          "Verzeichnisdienst über TLS.",
          "Ein Client fragt das Verzeichnis per LDAPS (LDAP über TLS) ab. Welcher Port?", 636),
    Entry("kerberos", 22, 3, "Kerberos", "verzeichnis", (Port(88, "TCP und UDP", "", "kerberos"),),
          "Anmeldung per Ticket, z. B. im Active Directory", None,
          "UDP und TCP – UDP für kleine Tickets, TCP für große.",
          "Ticket-Inhalte sind verschlüsselt, der Anmeldedialog in der Regel nicht.",
          "Anmeldung per Ticket, UDP und TCP, unter 100.",
          "Ein Windows-Client holt sich beim Anmelden ein Ticket von Kerberos. Welcher Port?", 88),
    Entry("netbios", 23, 3, "NetBIOS", "namensdienst",
          (Port(137, "UDP", "Namensdienst", "netbios-ns"), Port(138, "UDP", "Datagramme", "netbios-dgm"),
           Port(139, "TCP", "Sitzungen", "netbios-ssn")),
          "ältere Windows-Netze: Namensdienst, Datagramme, Sitzungen", False,
          "137 und 138 UDP, 139 TCP.",
          "Klartext – NetBIOS ist der alte Windows-Namens- und Sitzungsdienst.",
          "Ältere Windows-Netze: Namensdienst, Datagramme und Sitzungen.",
          "Ein älteres Windows-Netz öffnet eine NetBIOS-Sitzung. Welcher Port?", 139),
    Entry("mysql", 24, 3, "MySQL / MariaDB", "datenbank", (Port(3306, "TCP", "", "mysql"),),
          "Datenbank", None,
          "TCP.",
          "Keine eigene Verschlüsselung in der Grundkonfiguration – TLS muss aktiviert werden.",
          "Datenbank, 33xx – nicht mit RDP verwechseln.",
          "Eine Web-Anwendung verbindet sich mit MySQL. Welcher Port?", 3306),
    Entry("mssql", 25, 3, "Microsoft SQL Server", "datenbank", (Port(1433, "TCP", "", "ms-sql-s"),),
          "Datenbank", None,
          "TCP.",
          "TLS ist optional und muss in der Konfiguration aktiviert werden.",
          "Datenbank von Microsoft, vierstellig, beginnt mit 14.",
          "Ein Reporting-Tool verbindet sich mit dem Microsoft SQL Server. Welcher Port?", 1433),
    Entry("postgres", 26, 3, "PostgreSQL", "datenbank", (Port(5432, "TCP", "", "postgresql"),),
          "Datenbank", None,
          "TCP.",
          "TLS ist optional (sslmode) und muss konfiguriert werden.",
          "Datenbank, 54xx.",
          "Ein Admin verbindet sich per psql mit PostgreSQL. Welcher Port?", 5432),
    Entry("http_alt", 27, 3, "HTTP-Alternativ", "web", (Port(8080, "TCP", "", "http-alt"),),
          "Proxy, Test- und App-Server", False,
          "TCP.",
          "Klartext – 8080 ist nur ein anderer Port für HTTP, keine Verschlüsselung.",
          "Proxy, Test- und App-Server – die HTTP-Nummer doppelt.",
          "Ein Testserver läuft auf dem üblichen Alternativ-Port für HTTP. Welcher Port?", 8080),
    Entry("sip", 28, 3, "SIP", "voip",
          (Port(5060, "TCP und UDP", "Klartext", "sip"), Port(5061, "TCP", "TLS", "sips")),
          "VoIP-Signalisierung", False,
          "5060 UDP und TCP, 5061 TCP.",
          "5060 ist Klartext, 5061 nutzt TLS von Anfang an (SIPS).",
          "VoIP-Signalisierung; Klartext und TLS sind benachbarte Ports.",
          "Ein IP-Telefon meldet sich unverschlüsselt an der VoIP-Anlage. Welcher Port?", 5060),
    Entry("radius", 29, 3, "RADIUS", "netzverwaltung",
          (Port(1812, "UDP", "Authentifizierung", "radius"), Port(1813, "UDP", "Accounting", "radius-acct")),
          "Authentifizierung, Autorisierung und Accounting, z. B. WLAN mit 802.1X", None,
          "UDP – 1812 Authentifizierung, 1813 Accounting.",
          "Klartext bzw. verschleiertes Shared Secret – für Verschlüsselung gibt es RadSec (TLS).",
          "WLAN mit 802.1X: Authentifizierung und Accounting, zwei benachbarte Ports.",
          "Ein WLAN-Controller prüft Zugangsdaten über RADIUS. Welcher Port für die Authentifizierung?", 1812),
    Entry("vnc", 30, 3, "VNC", "fernzugriff", (Port(5900, "TCP", "", "rfb"),),
          "Bildschirmfernsteuerung", None,
          "TCP.",
          "Je nach Software unverschlüsselt; sicher nur über VPN oder SSH-Tunnel.",
          "Bildschirmfernsteuerung über TCP.",
          "Ein Admin steuert einen Bildschirm per VNC fern. Welcher Port muss offen sein?", 5900),

    Entry("ipsec", 31, 4, "IPsec (IKE)", "vpn",
          (Port(500, "UDP", "Schlüsselaustausch (IKE)", "isakmp"),
           Port(4500, "UDP", "NAT-Traversal", "ipsec-nat-t")),
          "VPN-Verschlüsselung auf IP-Ebene", True,
          "UDP – 500 IKE, 4500 NAT-Traversal.",
          "IKE verschlüsselt den Schlüsselaustausch; die Nutzdaten laufen über ESP verschlüsselt.",
          "VPN-Schlüsselaustausch und NAT-Traversal.",
          "Zwei Standorte bauen ein IPsec-VPN auf. Welcher Port trägt den Schlüsselaustausch?", 500),
    Entry("openvpn", 32, 4, "OpenVPN", "vpn", (Port(1194, "UDP", "", "openvpn"),),
          "VPN", True,
          "UDP; TCP (*) ist möglich.",
          "Verschlüsselt – OpenVPN nutzt TLS für die Aushandlung.",
          "VPN über UDP (auch TCP möglich).",
          "Ein OpenVPN-Client baut standardmäßig eine Verbindung über UDP auf. Welcher Port?", 1194),
    Entry("wireguard", 33, 4, "WireGuard", "vpn", (Port(51820, "UDP", "", ""),),
          "VPN; Standardport frei wählbar, liegt im dynamischen Bereich", True,
          "UDP.",
          "Verschlüsselt – WireGuard verschlüsselt jeden Tunnel.",
          "VPN mit frei wählbarem Standardport im dynamischen Bereich.",
          "Ein WireGuard-VPN nutzt den Standardport. Welcher Port?", 51820),
    Entry("l2tp", 34, 4, "L2TP", "vpn", (Port(1701, "UDP", "", "l2tp"),),
          "VPN-Tunnel", None,
          "UDP.",
          "L2TP allein verschlüsselt nicht – erst zusammen mit IPsec.",
          "VPN-Tunnel, verschlüsselt erst zusammen mit IPsec.",
          "Ein L2TP-Tunnel wird für ein VPN aufgebaut. Welcher Port?", 1701),
    Entry("pptp", 35, 4, "PPTP", "vpn", (Port(1723, "TCP", "", "pptp"),),
          "alter VPN-Standard, gilt als unsicher", None,
          "TCP; zusätzlich GRE (IP-Protokoll 47).",
          "Gilt als unsicher – PPTP ist gebrochen und sollte durch modernere VPNs ersetzt werden.",
          "Alter VPN-Standard, gilt als unsicher, nutzt zusätzlich GRE.",
          "Ein altes PPTP-VPN wird noch betrieben. Welcher Port muss offen sein?", 1723),
    Entry("nfs", 36, 4, "NFS", "dateitransfer", (Port(2049, "TCP", "", "nfs"),),
          "Netzlaufwerke unter Linux/Unix", None,
          "TCP; NFSv3 (*) auch über UDP.",
          "NFS selbst verschlüsselt nicht; mit Kerberos (krb5p) ist Verschlüsselung möglich.",
          "Netzlaufwerke unter Linux/Unix über TCP.",
          "Ein Linux-Client bindet ein NFS-Laufwerk über TCP ein. Welcher Port?", 2049),
    Entry("ipp", 37, 4, "IPP / RAW-Druck", "drucken",
          (Port(631, "TCP", "IPP", "ipp"), Port(9100, "TCP", "RAW-Druck", "pdl-datastream")),
          "Netzwerkdrucker", None,
          "TCP – 631 IPP, 9100 RAW-Druck.",
          "Oft Klartext; verschlüsselt geht es über HTTPS auf demselben Port.",
          "Netzwerkdrucker: IPP und RAW-Druck.",
          "Ein Rechner druckt über das Internet Printing Protocol (IPP). Welcher Port?", 631),
    Entry("dot", 38, 4, "DNS over TLS", "namensdienst", (Port(853, "TCP", "", "domain-s"),),
          "verschlüsseltes DNS", True,
          "TCP.",
          "Verschlüsselt – DNS over TLS.",
          "Verschlüsseltes DNS über TCP.",
          "Ein Client fragt DNS verschlüsselt über DNS over TLS ab. Welcher Port?", 853),
    Entry("ftps", 39, 4, "FTPS", "dateitransfer",
          (Port(990, "TCP", "Steuerung", "ftps"), Port(989, "TCP", "Daten", "ftps-data")),
          "FTP über TLS mit implizitem TLS", True,
          "TCP – 990 Steuerung, 989 Daten.",
          "Verschlüsselt – implizites TLS ab dem Verbindungsaufbau.",
          "FTP über TLS: Daten und Steuerung sind benachbart.",
          "Ein Client verbindet sich mit FTPS (implizites TLS). Welcher Port trägt die Steuerung?", 990),
    Entry("winrm", 40, 4, "WinRM", "fernzugriff",
          (Port(5985, "TCP", "HTTP", "wsman"), Port(5986, "TCP", "HTTPS", "wsmans")),
          "PowerShell-Remoting", None,
          "TCP – 5985 HTTP, 5986 HTTPS.",
          "5985 ist HTTP im Klartext, 5986 HTTPS mit TLS.",
          "PowerShell-Remoting: HTTP und HTTPS.",
          "Ein Admin nutzt PowerShell-Remoting über HTTPS. Welcher Port?", 5986),
)

ENTRY_BY_KEY: dict[str, Entry] = {e.key: e for e in PORTS}
TABLE_PORTS: set[int] = {p.number for e in PORTS for p in e.ports}

# Einträge mit „*“: Das Protokoll ist ein Sonderfall und wird nicht als TCP/UDP-Frage gestellt,
# sondern im Lösungsweg erklärt (HTTP/3 über UDP, RDP zusätzlich UDP, LDAP auch UDP, OpenVPN auch TCP,
# NFSv3 auch UDP).
SPECIAL_KEYS = frozenset({"https", "rdp", "ldap", "openvpn", "nfs"})

# Die acht eindeutigen Paare; Stufe = höhere Stufe der beiden Einträge
PAIRS: dict[str, Pair] = {
    "http": Pair("http", "HTTPS", 443, 1, "Derselbe Webdienst, nur mit TLS."),
    "telnet": Pair("telnet", "SSH", 22, 2, "Der verschlüsselte Fernzugriff."),
    "imap": Pair("imap", "IMAPS", 993, 2, "Die TLS-Variante von IMAP – im 99x-Bereich."),
    "pop3": Pair("pop3", "POP3S", 995, 2, "Die TLS-Variante von POP3 – im 99x-Bereich."),
    "ldap": Pair("ldap", "LDAPS", 636, 3, "LDAP über TLS."),
    "sip": Pair("sip", "SIP über TLS", 5061, 3, "Signalisierung über TLS – der Nachbarport."),
    "dns": Pair("dns", "DNS over TLS", 853, 4, "DNS over TLS liegt knapp unter den 99x-TLS-Ports."),
    "ftp": Pair("ftp", "FTPS mit implizitem TLS", 990, 4, "FTPS mit implizitem TLS – im 99x-Bereich."),
}

STUFEN_TITLES = {
    1: "Stufe 1 – Top 10",
    2: "Stufe 2 – Platz 11–20",
    3: "Stufe 3 – Platz 21–30",
    4: "Stufe 4 – Platz 31–40",
}
STUFEN_DESCS = {1: "Platz 1–10", 2: "Platz 11–20", 3: "Platz 21–30", 4: "Platz 31–40"}
STUFEN_KEYS = tuple(f"stufe{i}" for i in range(1, 5))
STUFEN_VARIANTS = {f"stufe{i}": (STUFEN_TITLES[i], STUFEN_DESCS[i]) for i in range(1, 5)}
STUFEN_KINDS = ("port_dienst", "port_nummer", "port_protokoll", "port_sicher", "port_gegenstueck", "port_szenario")

FAMILY_TITLES = {
    "web": "Web", "namensdienst": "Namensdienste", "fernzugriff": "Fernzugriff",
    "netzverwaltung": "Netzverwaltung", "mail": "Mail", "dateitransfer": "Dateiübertragung",
    "verzeichnis": "Verzeichnis und Anmeldung", "datenbank": "Datenbanken", "voip": "VoIP",
    "vpn": "VPN", "drucken": "Drucken",
}

# Hinweise, die die Antwort nicht verraten
HINT_PROTOKOLL = ("Faustregel: Anmeldung, Fernzugriff und Dateiübertragung brauchen eine zuverlässige "
                  "Verbindung (TCP); kurze Anfragen und Meldungen wie Zeit, Adressvergabe oder Logs laufen "
                  "oft verbindungslos (UDP).")
HINT_SICHER = ("„Von Haus aus verschlüsselt“ heißt: TLS bzw. Verschlüsselung ab dem ersten Paket – ohne "
               "STARTTLS oder Zusatzkonfiguration. Viele alte Protokolle sind Klartext und haben eine "
               "eigene TLS-Variante.")

# Portbereiche nach IANA (RFC 6335)
RANGES: tuple[tuple[int, int, str, str], ...] = (
    (0, 1023, "system", "System Ports (0–1023)"),
    (1024, 49151, "user", "User Ports (1024–49151)"),
    (49152, 65535, "dynamic", "Dynamic/Private Ports (49152–65535)"),
)

PROTO_KEYS = {"TCP": "tcp", "UDP": "udp", "TCP und UDP": "beide"}
PROTO_LABELS = (("tcp", "TCP"), ("udp", "UDP"), ("beide", "TCP und UDP"))

# Verwechslungsgefahren für den Spickzettel
CONFUSIONS: tuple[tuple[str, str], ...] = (
    ("3306 MySQL", "3389 RDP"),
    ("143 IMAP", "993 IMAPS"),
    ("110 POP3", "995 POP3S"),
    ("389 LDAP", "636 LDAPS"),
    ("20 FTP-Daten", "21 FTP-Steuerung"),
    ("67 DHCP-Server", "68 DHCP-Client"),
    ("161 SNMP-Abfragen", "162 SNMP-Traps"),
    ("1812 RADIUS-Auth", "1813 RADIUS-Accounting"),
    ("514/UDP Syslog", "514/TCP rsh"),
)

TLS_HINT = "99x = TLS-Varianten: 989/990 FTPS, 993 IMAPS, 995 POP3S"


# ----------------------------------------------------------------------------
# Hilfen
# ----------------------------------------------------------------------------

def port_range(number: int) -> tuple[str, str, str]:
    """(Schlüssel, Anzeigename, Bereich) für eine Portnummer."""
    for lo, hi, key, name in RANGES:
        if lo <= number <= hi:
            return key, name, f"{lo}–{hi}"
    return "", "außerhalb 0–65535", "–"


def proto_display(proto: str) -> str:
    return "UDP + TCP" if proto == "TCP und UDP" else proto


def ports_text(entry: Entry) -> str:
    """z. B. „443/TCP“ oder „67/UDP (Server), 68/UDP (Client)“."""
    parts = []
    for p in entry.ports:
        text = f"{p.number}/{proto_display(p.proto)}"
        if p.role:
            text += f" ({p.role})"
        parts.append(text)
    return ", ".join(parts)


def port_numbers(entry: Entry) -> set[int]:
    return {p.number for p in entry.ports}


def encrypted_text(entry: Entry) -> str:
    if entry.encrypted is True:
        return "ja"
    if entry.encrypted is False:
        pair = PAIRS.get(entry.key)
        if entry.key == "sip":
            return "5060 nein → 5061"
        return f"nein → {pair.port}" if pair else "nein"
    return "–"


def entries_of_stufe(stufe: int) -> list[Entry]:
    return [e for e in PORTS if e.stufe == stufe]


ITEM_GROUPS = {f"stufe{i}": [e.key for e in entries_of_stufe(i)] for i in range(1, 5)}
ITEM_GROUP_TITLES = {f"stufe{i}": STUFEN_TITLES[i] for i in range(1, 5)}


# ----------------------------------------------------------------------------
# Thema
# ----------------------------------------------------------------------------

class PortsTopic(Topic):
    key = "ports"
    title = "Ports & Dienste"
    short = "Ports"
    subtitle = "Die wichtigsten Ports lernen – Stufe für Stufe von den Top 10 bis zu den Spezialfällen."
    icon = "plug"
    kinds = {
        "port_dienst": ("Port → Dienst", "Portnummer → Dienstname (vier Antwortknöpfe)"),
        "port_nummer": ("Dienst → Port", "Dienstname → Portnummer"),
        "port_protokoll": ("Transportprotokoll", "TCP, UDP oder beides?"),
        "port_sicher": ("Verschlüsselt?", "von Haus aus verschlüsselt oder Klartext"),
        "port_gegenstueck": ("Verschlüsselte Variante", "Port der verschlüsselten Variante"),
        "port_bereich": ("Portbereich", "System, User oder Dynamic/Private?"),
        "port_szenario": ("Praxis-Szenario", "Port aus einem Praxisfall bestimmen"),
    }
    short_names = {
        "port_dienst": "Port → Dienst",
        "port_nummer": "Dienst → Port",
        "port_protokoll": "Protokoll",
        "port_sicher": "Verschlüsselt",
        "port_gegenstueck": "Gegenstück",
        "port_bereich": "Bereich",
        "port_szenario": "Szenario",
    }
    default_kinds_by_difficulty = {
        "leicht": ["port_dienst", "port_nummer"],
        "mittel": ["port_dienst", "port_nummer", "port_protokoll", "port_sicher", "port_bereich"],
        "schwer": ["port_dienst", "port_nummer", "port_protokoll", "port_sicher", "port_gegenstueck",
                   "port_bereich", "port_szenario"],
    }
    difficulty_help = ("Leicht: Stufe 1 (Top 10), Port ↔ Dienst · Mittel: Stufe 1–2, dazu Protokoll, "
                       "Verschlüsselung und Portbereiche · Schwer: alle vier Stufen und alle Aufgabentypen.")
    variants = {kind: STUFEN_VARIANTS for kind in STUFEN_KINDS}
    # Lernstand: je Gruppe die Einträge (in Tabellenreihenfolge); siehe topics/base.py
    item_groups = ITEM_GROUPS
    item_group_titles = ITEM_GROUP_TITLES

    # ------------------------------------------------------------------ Erzeugen
    def make(self, kind: str, difficulty: str, rng: random.Random, variant: str = "") -> Task:
        maker = getattr(self, f"_make_{kind}")
        task: Task = maker(difficulty, rng, variant)
        return self._finish_task(task)

    def make_item(self, kind: str, item: str, difficulty: str, rng: random.Random) -> Task | None:
        """Dieselbe Art Aufgabe noch einmal zu einem bestimmten Eintrag (Wiederholung falscher Einträge)."""
        entry = ENTRY_BY_KEY.get(item)
        if entry is None or kind not in self.kinds or kind == "port_bereich":
            return None
        maker = getattr(self, f"_make_{kind}", None)
        if maker is None:
            return None
        try:
            task = maker(difficulty, rng, "", entry)
        except (KeyError, ValueError):
            return None
        if task is None:
            return None
        return self._finish_task(task)

    def _finish_task(self, task: Task) -> Task:
        task.topic = self.key
        task.kind_label = self.kinds[task.kind][0]
        item = task.data.get("item")
        if item:
            # Stufe der Aufgabe (beim Gegenstück die Stufe des Paars, sonst die des Eintrags)
            task.variant = f"stufe{task.data.get('stufe') or ENTRY_BY_KEY[item].stufe}"
            repeat = task.data.pop("repeat_from", 0)
            if repeat:
                task.given.append(("Wiederholung", f"aus Stufe {repeat}"))
        return task

    def _stufen(self, difficulty: str, variant: str) -> list[int]:
        if variant in STUFEN_KEYS:
            return [int(variant[-1])]
        return {"leicht": [1], "mittel": [1, 2], "schwer": [1, 2, 3, 4]}.get(difficulty, [1, 2, 3, 4])

    def _pick_entry(self, difficulty: str, variant: str, rng: random.Random,
                    allowed=None) -> tuple[Entry, int]:
        """Eintrag aus den aktiven Stufen; bei gewählter Stufe ab 2 kommt etwa jede vierte Aufgabe
        aus einer tieferen Stufe (Wiederholung). Rückgabe: (Eintrag, Wiederholungs-Stufe oder 0)."""
        stufen = self._stufen(difficulty, variant)
        pool = [e for e in PORTS if e.stufe in stufen and (allowed is None or allowed(e))]
        if not pool:
            pool = [e for e in PORTS if e.stufe in stufen]
        if not pool:
            pool = list(PORTS)
        repeat_from = 0
        if variant in STUFEN_KEYS and int(variant[-1]) >= 2 and rng.random() < 0.25:
            lower = [e for e in PORTS if e.stufe < int(variant[-1]) and (allowed is None or allowed(e))]
            if lower:
                entry = rng.choice(lower)
                return entry, entry.stufe
        return rng.choice(pool), repeat_from

    def _distractors(self, entry: Entry, rng: random.Random, count: int = 3) -> list[Entry]:
        """Bevorzugt aus derselben Familie; nie zwei Optionen mit derselben Portnummer."""
        taken = port_numbers(entry)
        chosen: list[Entry] = []
        same = [e for e in PORTS if e.key != entry.key and e.family == entry.family]
        rest = [e for e in PORTS if e.key != entry.key and e.family != entry.family]
        rng.shuffle(same)
        rng.shuffle(rest)
        for pool in (same, rest):
            for cand in pool:
                if len(chosen) >= count:
                    break
                nums = port_numbers(cand)
                if nums & taken:
                    continue
                if any(nums & port_numbers(c) for c in chosen):
                    continue
                if any(c.service == cand.service for c in chosen):
                    continue
                chosen.append(cand)
                taken |= nums
        return chosen

    def _task(self, kind: str, difficulty: str, entry: Entry, question: str, display: str,
              fld: Field, hint: str, given: list[tuple[str, str]] | None = None,
              repeat_from: int = 0, **data) -> Task:
        payload = {"item": entry.key, "stufe": entry.stufe}
        payload.update(data)
        if repeat_from:
            payload["repeat_from"] = repeat_from
        return Task(kind=kind, difficulty=difficulty, title=self.kinds[kind][0], question=question,
                    display=display, fields=[fld], hint=hint, given=list(given or []), data=payload)

    # ---- port_dienst
    def _make_port_dienst(self, difficulty: str, rng: random.Random, variant: str = "",
                          entry: Entry | None = None) -> Task:
        repeat = 0
        if entry is None:
            entry, repeat = self._pick_entry(difficulty, variant, rng)
        options = [entry] + self._distractors(entry, rng)
        rng.shuffle(options)
        shown = ports_text(entry)
        singular = len(entry.ports) == 1
        question = (f"Welcher Dienst läuft auf Port {shown}?" if singular
                    else f"Welcher Dienst gehört zu diesen Ports?")
        fld = Field("dienst", "Dienst", "", "choice", entry.key,
                    choices=[(e.key, e.service) for e in options])
        hint = (f"Port {entry.ports[0].number} liegt in den {port_range(entry.ports[0].number)[1]}; gesucht "
                f"ist ein Dienst aus dem Bereich {FAMILY_TITLES[entry.family]}.")
        return self._task("port_dienst", difficulty, entry, question, shown, fld, hint,
                          [("Ports", shown)], repeat, port=entry.ports[0].number)

    # ---- port_nummer
    def _make_port_nummer(self, difficulty: str, rng: random.Random, variant: str = "",
                          entry: Entry | None = None) -> Task:
        repeat = 0
        if entry is None:
            entry, repeat = self._pick_entry(difficulty, variant, rng)
        port = rng.choice(entry.ports)
        if len(entry.ports) > 1:
            question = f"Welcher Port gehört beim Dienst {entry.service} zur Rolle „{port.role}“?"
            given = [("Dienst", entry.service), ("Rolle", port.role)]
        else:
            question = f"Welcher Port gehört zu {entry.service}?"
            given = [("Dienst", entry.service)]
        fld = Field("port", "Portnummer", placeholder_for("int", str(port.number)), "int", str(port.number))
        return self._task("port_nummer", difficulty, entry, question, entry.service, fld, entry.hint,
                          given, repeat, port=port.number, role=port.role)

    # ---- port_protokoll
    def _make_port_protokoll(self, difficulty: str, rng: random.Random, variant: str = "",
                             entry: Entry | None = None) -> Task:
        repeat = 0
        if entry is None:
            entry, repeat = self._pick_entry(difficulty, variant, rng,
                                             allowed=lambda e: e.key not in SPECIAL_KEYS)
        if entry.key in SPECIAL_KEYS:  # als Wiederholung nicht als Protokollfrage stellen
            return None
        protos = {p.proto for p in entry.ports}
        if len(protos) == 1:
            port = None
            proto = next(iter(protos))
            question = f"Welches Transportprotokoll nutzt {entry.service}?"
            display = entry.service
            given = [("Dienst", entry.service), ("Ports", ", ".join(str(p.number) for p in entry.ports))]
        else:
            port = rng.choice(entry.ports)
            proto = port.proto
            role = f" ({port.role})" if port.role else ""
            question = f"Welches Transportprotokoll nutzt {entry.service} auf Port {port.number}{role}?"
            display = f"{entry.service} · {port.number}"
            given = [("Dienst", entry.service), ("Port", str(port.number))]
        fld = Field("protokoll", "Protokoll", "", "choice", PROTO_KEYS[proto],
                    choices=[(key, label) for key, label in PROTO_LABELS])
        return self._task("port_protokoll", difficulty, entry, question, display, fld, HINT_PROTOKOLL,
                          given, repeat, port=(port.number if port else entry.ports[0].number),
                          per_port=port is not None)

    # ---- port_sicher
    def _make_port_sicher(self, difficulty: str, rng: random.Random, variant: str = "",
                          entry: Entry | None = None) -> Task:
        repeat = 0
        if entry is None:
            entry, repeat = self._pick_entry(difficulty, variant, rng,
                                             allowed=lambda e: e.encrypted is not None)
        if entry.encrypted is None:
            return None
        port = next((p for p in entry.ports if p.role == "Klartext"), entry.ports[0])
        question = f"Ist {entry.service} auf Port {port.number} von Haus aus verschlüsselt?"
        display = f"{entry.service} · {port.number}"
        expected = "verschluesselt" if entry.encrypted else "klartext"
        fld = Field("sicher", "Verschlüsselung", "", "choice", expected,
                    choices=[("verschluesselt", "von Haus aus verschlüsselt"), ("klartext", "Klartext")])
        return self._task("port_sicher", difficulty, entry, question, display, fld, HINT_SICHER,
                          [("Dienst", entry.service), ("Port", str(port.number))], repeat, port=port.number)

    # ---- port_gegenstueck
    def _make_port_gegenstueck(self, difficulty: str, rng: random.Random, variant: str = "",
                               entry: Entry | None = None) -> Task:
        repeat = 0
        if entry is not None:
            pair = PAIRS.get(entry.key)
            if pair is None:
                return None
        else:
            stufen = self._stufen(difficulty, variant)
            pool = [p for p in PAIRS.values() if p.stufe in stufen] or list(PAIRS.values())
            pair = rng.choice(pool)
            if variant in STUFEN_KEYS and int(variant[-1]) >= 2 and rng.random() < 0.25:
                lower = [p for p in PAIRS.values() if p.stufe < int(variant[-1])]
                if lower:
                    pair = rng.choice(lower)
                    repeat = pair.stufe
        plain = ENTRY_BY_KEY[pair.plain]
        plain_port = next((p.number for p in plain.ports if p.role in ("", "Steuerung", "Klartext")),
                          plain.ports[0].number)
        if pair.plain == "sip":
            plain_port = 5060
        if pair.plain == "ftp":
            plain_port = 21
        phrasing = rng.randrange(3)
        if phrasing == 0:
            question = f"Welcher Port gehört zur verschlüsselten Variante von {plain.service}?"
        elif phrasing == 1:
            question = f"{plain.service} läuft auf Port {plain_port}. Welcher Port verschlüsselt die Verbindung?"
        else:
            question = f"Unter welchem Port erreicht man {pair.label}?"
        if pair.plain == "ftp" and phrasing != 2:  # implizites TLS ausdrücklich nennen (nicht AUTH TLS auf 21)
            question = question[:-1] + f" – gemeint ist {pair.label}?"
        display = pair.label if phrasing == 2 else plain.service
        fld = Field("port", "Portnummer", placeholder_for("int", str(pair.port)), "int", str(pair.port))
        return self._task("port_gegenstueck", difficulty, plain, question, display, fld, pair.hint,
                          [("Klartext", ports_text(plain)), ("Gesucht", "Port der verschlüsselten Variante")],
                          repeat, port=pair.port, pair=pair.plain, stufe=pair.stufe)

    # ---- port_bereich
    def _make_port_bereich(self, difficulty: str, rng: random.Random, variant: str = "",
                           entry: Entry | None = None) -> Task:
        boundaries = [0, 1, 22, 80, 443, 1023, 1024, 1025, 49151, 49152, 49153, 65535]
        if rng.random() < 0.6:
            number = rng.choice(boundaries)
        else:
            number = rng.randint(0, 65535)
            for _ in range(50):
                if number not in TABLE_PORTS:
                    break
                number = rng.randint(0, 65535)
        expected = port_range(number)[0]
        fld = Field("bereich", "Portbereich", "", "choice", expected,
                    choices=[(key, name) for _lo, _hi, key, name in RANGES])
        return Task(kind="port_bereich", difficulty=difficulty, title=self.kinds["port_bereich"][0],
                    question=f"Zu welchem IANA-Portbereich gehört die Nummer {number}?",
                    display=f"Port {number}",
                    fields=[fld],
                    hint="0–1023 System Ports, 1024–49151 User Ports, ab 49152 Dynamic/Private Ports.",
                    given=[("Quelle", "IANA / RFC 6335")], topic=self.key,
                    kind_label=self.kinds["port_bereich"][0], data={"port": number})

    # ---- port_szenario
    def _make_port_szenario(self, difficulty: str, rng: random.Random, variant: str = "",
                            entry: Entry | None = None) -> Task:
        repeat = 0
        if entry is None:
            entry, repeat = self._pick_entry(difficulty, variant, rng)
        port = next((p for p in entry.ports if p.number == entry.scenario_port), entry.ports[0])
        fld = Field("port", "Portnummer", placeholder_for("int", str(port.number)), "int", str(port.number))
        # Anzeige und Angaben verraten den Dienst nicht – ihn aus dem Praxisfall zu erkennen ist die Aufgabe
        return self._task("port_szenario", difficulty, entry, entry.scenario, "Praxisfall", fld,
                          entry.hint, [("Gesucht", "Portnummer für die Firewall-Regel")], repeat,
                          port=port.number, role=port.role)

    # ------------------------------------------------------------------ Lösen
    def solve(self, task: Task) -> Solution:
        return getattr(self, f"_solve_{task.kind}")(task)

    @staticmethod
    def _answers(task: Task) -> dict[str, str]:
        return {f.key: f.expected for f in task.fields}

    def _steps(self, task: Task, entry: Entry, focus_port: int, answer: str,
               step3: str | None = None, hint: str | None = None) -> list[Step]:
        key, name, span = port_range(focus_port)
        steps = [
            Step("Port einordnen",
                 f"{mono(str(focus_port))} liegt in den {mono(name.split(' (')[0])} ({span}). "
                 "0–1023 sind System Ports, 1024–49151 User Ports, 49152–65535 Dynamic/Private Ports."),
            Step("Dienst und Zweck",
                 f"{mono(entry.service)} – {entry.purpose}.<br>Ports: {mono(ports_text(entry))}"),
            Step("Transportprotokoll", step3 or entry.proto_note),
            Step("Sicherheit und Gegenstück", entry.security),
            Step("Merkhilfe und Ergebnis",
                 f"Merkhilfe: {hint or entry.hint}<br>Ergebnis: {answer}"),
        ]
        return steps

    def _solve_port_dienst(self, task: Task) -> Solution:
        entry = ENTRY_BY_KEY[task.data["item"]]
        result = f"{mono(ports_text(entry))} = {mono(entry.service)}"
        return Solution(self._answers(task), f"{ports_text(entry)} = {entry.service}",
                        self._steps(task, entry, entry.ports[0].number, result))

    def _solve_port_nummer(self, task: Task) -> Solution:
        entry = ENTRY_BY_KEY[task.data["item"]]
        port = int(task.fields[0].expected)
        role = f" (Rolle {task.data['role']})" if task.data.get("role") else ""
        result = f"{mono(entry.service)}{role} = Port {mono(str(port))}"
        return Solution(self._answers(task), f"{entry.service} = Port {port}",
                        self._steps(task, entry, port, result))

    def _solve_port_protokoll(self, task: Task) -> Solution:
        entry = ENTRY_BY_KEY[task.data["item"]]
        port = int(task.data["port"])
        match = next((p for p in entry.ports if p.number == port), entry.ports[0])
        label = {"tcp": "TCP", "udp": "UDP", "beide": "TCP und UDP"}[task.fields[0].expected]
        note = "" if entry.proto_note.rstrip(".") in PROTO_KEYS else " " + entry.proto_note
        if task.data.get("per_port"):
            step3 = f"{entry.service} nutzt auf {mono(str(port))} {mono(proto_display(match.proto))}.{note}"
            result = f"{mono(entry.service)} auf Port {mono(str(port))} = {mono(label)}"
            summary = f"{entry.service} · {port} = {label}"
        else:
            step3 = f"{entry.service} nutzt {mono(label)}.{note}"
            result = f"{mono(entry.service)} = {mono(label)}"
            summary = f"{entry.service} = {label}"
        return Solution(self._answers(task), summary,
                        self._steps(task, entry, port, result, step3=step3))

    def _solve_port_sicher(self, task: Task) -> Solution:
        entry = ENTRY_BY_KEY[task.data["item"]]
        port = int(task.data["port"])
        label = "von Haus aus verschlüsselt" if task.fields[0].expected == "verschluesselt" else "Klartext"
        result = f"{mono(entry.service)} auf Port {mono(str(port))} = {mono(label)}"
        return Solution(self._answers(task), f"{entry.service} = {label}",
                        self._steps(task, entry, port, result))

    def _solve_port_gegenstueck(self, task: Task) -> Solution:
        pair = PAIRS[task.data["pair"]]
        plain = ENTRY_BY_KEY[pair.plain]
        port = pair.port
        step2 = (f"{mono(plain.service)} – {plain.purpose}.<br>Ports: {mono(ports_text(plain))}. "
                 f"Die verschlüsselte Variante heißt {mono(pair.label)}.")
        step3 = f"{plain.service}: {plain.proto_note} {pair.label} läuft über {mono('TCP')} (TLS braucht eine Verbindung)."
        step4 = (f"{plain.security}<br>{pair.label} verschlüsselt von Anfang an – dafür ist ein eigener "
                 f"Port nötig.")
        result = f"{mono(plain.service)} → {mono(pair.label)} = Port {mono(str(port))}"
        steps = [
            Step("Port einordnen",
                 f"{mono(str(port))} liegt in den {mono(port_range(port)[1])}. "
                 f"{plain.service} selbst nutzt einen anderen Port."),
            Step("Dienst und Zweck", step2),
            Step("Transportprotokoll", step3),
            Step("Sicherheit und Gegenstück", step4),
            Step("Merkhilfe und Ergebnis",
                 f"Merkhilfe: {pair.hint}<br>Ergebnis: {result}"),
        ]
        return Solution(self._answers(task), f"{plain.service} → {pair.label} = Port {port}", steps)

    def _solve_port_bereich(self, task: Task) -> Solution:
        number = int(task.data["port"])
        key, name, span = port_range(number)
        steps = [
            Step("Drei Bereiche kennen",
                 "Die IANA teilt die Portnummern in drei Bereiche (RFC 6335):<br>"
                 "0–1023 System Ports (Well-Known) · 1024–49151 User Ports (Registered) · "
                 "49152–65535 Dynamic/Private Ports."),
            Step("Grenzen vergleichen",
                 f"{mono(str(number))} mit den Grenzen vergleichen: 1023, 1024, 49151, 49152. "
                 f"Die Nummer liegt {'über' if number > 1023 else 'bei oder unter'} 1023 und "
                 f"{'über' if number > 49151 else 'bei oder unter'} 49151."),
            Step("Bereich zuordnen",
                 f"{mono(str(number))} gehört zu den {mono(name.split(' (')[0])} ({span})."),
            Step("Hintergrund",
                 "System Ports sind fest vergeben und unter Unix nur mit besonderen Rechten belegbar; "
                 "User Ports registriert die IANA auf Antrag; Dynamic/Private Ports vergibt das "
                 "Betriebssystem spontan für ausgehende Verbindungen."),
            Step("Merkhilfe und Ergebnis",
                 f"Merkhilfe: 1024 Nummern System, dann bis 49151 User, danach dynamisch.<br>"
                 f"Ergebnis: {mono(name)}"),
        ]
        return Solution(self._answers(task), name, steps)

    def _solve_port_szenario(self, task: Task) -> Solution:
        entry = ENTRY_BY_KEY[task.data["item"]]
        port = int(task.data["port"])
        match = next((p for p in entry.ports if p.number == port), entry.ports[0])
        role = f" (Rolle {match.role})" if match.role else ""
        result = f"{mono(entry.service)}{role} = Port {mono(str(port))}"
        return Solution(self._answers(task), f"{entry.service} = Port {port}",
                        self._steps(task, entry, port, result))

    # ------------------------------------------------------------------ Kontrolle
    def verify(self, task: Task) -> bool:
        """Unabhängige Kontrolle gegen die Tabelle (ohne socket.getservbyname – das hängt vom System ab)."""
        if len(task.fields) != 1:
            return False
        fld = task.fields[0]
        data = task.data or {}
        kind = task.kind
        if kind == "port_bereich":
            number = data.get("port")
            if not isinstance(number, int) or isinstance(number, bool) or not 0 <= number <= 65535:
                return False
            if str(number) not in task.display:
                return False
            expected = port_range(number)[0]
            return fld.kind == "choice" and fld.expected == expected
        entry = ENTRY_BY_KEY.get(data.get("item", ""))
        if entry is None:
            return False
        if kind == "port_dienst":
            if fld.kind != "choice" or fld.expected != entry.key or len(fld.choices) != 4:
                return False
            values = [value for value, _label in fld.choices]
            if len(set(values)) != 4:
                return False
            options = [ENTRY_BY_KEY.get(value) for value in values]
            if any(o is None for o in options):
                return False
            if len({o.service for o in options}) != 4:
                return False
            seen: set[int] = set()
            for option in options:
                nums = port_numbers(option)
                if nums & seen:
                    return False
                seen |= nums
            return entry.key in values
        if kind in ("port_nummer", "port_szenario"):
            value = _int_value(fld.expected)
            if fld.kind != "int" or value is None or not 0 <= value <= 65535:
                return False
            if value not in port_numbers(entry):
                return False
            role = data.get("role") or ""
            if role and not any(p.number == value and p.role == role for p in entry.ports):
                return False
            return kind != "port_szenario" or value == entry.scenario_port
        if kind == "port_protokoll":
            port = data.get("port")
            if data.get("per_port"):
                match = [p for p in entry.ports if p.number == port]
                if len(match) != 1:
                    return False
                proto = match[0].proto
            else:
                protos = {p.proto for p in entry.ports}
                if len(protos) != 1:
                    return False
                proto = next(iter(protos))
            return fld.kind == "choice" and fld.expected == PROTO_KEYS[proto]
        if kind == "port_sicher":
            if entry.encrypted is None or fld.kind != "choice":
                return False
            return fld.expected == ("verschluesselt" if entry.encrypted else "klartext")
        if kind == "port_gegenstueck":
            pair = PAIRS.get(data.get("pair", ""))
            if pair is None or pair.plain != entry.key or fld.kind != "int":
                return False
            value = _int_value(fld.expected)
            return value is not None and 0 <= value <= 65535 and value == pair.port
        return False


def _int_value(text: str) -> int | None:
    try:
        return int(str(text).strip())
    except (TypeError, ValueError):
        return None


# ----------------------------------------------------------------------------
# Spickzettel (Desktop und Web – das Web bekommt es über bridge.cheatsheet_json())
# ----------------------------------------------------------------------------

def proto_column(entry: Entry) -> str:
    """Protokoll-Spalte wie in der Tabelle, z. B. „TCP*“, „UDP + TCP“, „137, 138 UDP · 139 TCP“."""
    protos = [p.proto for p in entry.ports]
    star = "*" if entry.key in SPECIAL_KEYS else ""
    if len(set(protos)) == 1:
        return proto_display(protos[0]) + star
    groups: list[tuple[list[int], str]] = []
    for p in entry.ports:
        if groups and groups[-1][1] == p.proto:
            groups[-1][0].append(p.number)
        else:
            groups.append(([p.number], p.proto))
    return " · ".join(f"{', '.join(map(str, nums))} {proto_display(proto)}" for nums, proto in groups) + star


def cheatsheet_data() -> dict:
    """Alles für das Spickzettel-Blatt „Ports“ – nur JSON-taugliche Werte."""
    stufen = []
    for stufe in range(1, 5):
        rows = []
        for e in entries_of_stufe(stufe):
            rows.append({
                "key": e.key,
                "rank": e.rank,
                "ports": " / ".join(str(n) for n in sorted(port_numbers(e))),
                "proto": proto_column(e),
                "service": e.service,
                "purpose": e.purpose,
                "encrypted": encrypted_text(e),
                "note": e.proto_note if e.key in SPECIAL_KEYS else "",
            })
        stufen.append({"key": f"stufe{stufe}", "title": STUFEN_TITLES[stufe], "rows": rows})
    return {
        "stufen": stufen,
        "ranges": [{"from": lo, "to": hi, "name": name} for lo, hi, _key, name in RANGES],
        "tls_hint": TLS_HINT,
        "confusions": [list(c) for c in CONFUSIONS],
        "special_note": "* Sonderfall beim Protokoll – siehe Anmerkung in der Zeile.",
    }
