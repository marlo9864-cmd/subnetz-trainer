# Subnetz-Trainer

Eine Desktop-Lern-App (Python 3 + PySide6/Qt) für Netzwerktechnik-Grundlagen, aufgebaut in **Themen**:

| Thema | Aufgabentypen | Unterkategorien (unter „Aufgaben wählen“ einzeln wählbar) |
|-------|---------------|------------------------------------------------------------|
| **IPv4-Subnetting** | Netzadresse, Broadcast, Host-Bereich, Hostanzahl, Subnetzmaske ↔ Präfix, „Gleiches Subnetz?“, Präfix für Hostanzahl, Subnetze bilden · ab „Schwer“: **VLSM**, **Netze zusammenfassen** (Sammelroute), **Adressart** (Netz/Broadcast/Host) | Oktettgrenze (/8, /16, /24), 2. Oktett (/9–/15), 3. Oktett (/17–/23), 4. Oktett (/25–/30) für alle Typen mit IP + Präfix; Subnetze bilden nach Anzahl Subnetze oder nach Hosts pro Subnetz |
| **Zahlensysteme** | Dezimal ↔ Binär, Dezimal ↔ Hex, Binär ↔ Hex, IPv4 ↔ Binär · ab „Schwer“: **Dezimal ↔ Oktal**, **Binär ↔ Oktal** | – |
| **IPv6-Grundlagen** | Adresse kürzen und ausschreiben, Netzpräfix, Interface-ID, Adresstyp (inkl. Site-Local, veraltet), Subnetz bilden, Anzahl Subnetze, EUI-64 · ab „Schwer“: **Solicited-Node-Adresse**, **Multicast-Scope**, **erste und letzte Adresse**, **„Liegt im Präfix?“** | Kürzen: eine Nullfolge / nur einzelne Nullgruppen / mehrere Folgen · Präfix: Gruppen-, Nibble-, Bitgrenze · Adresstyp: Schwerpunkt je Typ (mit Verwechslungskandidaten) · Subnetz: /48 → /64, /56 → /64, /48 → /56, /48 → /52 · EUI-64: Interface-ID, Link-Local-Adresse, SLAAC mit /64-Präfix, rückwärts MAC aus Interface-ID |
| **Ports & Dienste** | Port → Dienst (vier Knöpfe), Dienst → Port · ab „Mittel“: **Transportprotokoll**, **Verschlüsselt?**, **Portbereich** (IANA) · ab „Schwer“: **Verschlüsselte Variante** (Gegenstück), **Praxis-Szenario** – 40 Ports in vier Stufen | Stufe 1 – Top 10, Stufe 2 – Platz 11–20, Stufe 3 – Platz 21–30, Stufe 4 – Platz 31–40 (alle Typen außer Portbereich); bei Stufe 2–4 kommt etwa jede vierte Aufgabe zur Wiederholung aus den Stufen darunter |

Das Thema wird oben auf der Übungsseite, im Prüfungsmodus und in den Einstellungen umgeschaltet.
Je Thema lassen sich Aufgabentypen und Unterkategorien einzeln an- und abwählen – direkt auf der Übungsseite
(„Aufgaben wählen“) oder unter Einstellungen. Weitere Themen sind vorgesehen
(siehe [Ein neues Thema hinzufügen](#ein-neues-thema-hinzufügen)).

- **Üben** – Aufgaben mit Hinweis (Taste **H**), aufklappbarem Lösungsweg in 5 Schritt-Karten und Verlauf („Zurück“ holt die vorige Aufgabe samt Antworten zurück).
  Nach einer falschen Antwort bleibt alles bearbeitbar: rot markierte Felder korrigieren, **„Erneut prüfen“** (Enter); die Statistik zählt nur den ersten Versuch.
  **„Aufgaben wählen“** (Typen und Unterkategorien, im Web auf dem iPhone als Bottom-Sheet) und **„Nur diesen Typ üben“** mit Fokus-Chip (✕ stellt die vorige Auswahl wieder her).
  Bei Ports: **Lernstand** je Stufe („7 von 10 sicher“ – sicher = die letzten 3 Antworten zum Port richtig), Knopf
  **„Stufe 1 sitzt – weiter mit Stufe 2“**, und falsch beantwortete Ports kommen nach 3–5 Aufgaben noch einmal
- **Prüfungsmodus** – feste Aufgabenanzahl, optionales Zeitlimit, animierter Fortschritt, keine Rückmeldung pro Frage, Auswertung am Ende
- **Spickzettel** – pro Thema ein Blatt: CIDR-Tabelle, Zweierpotenzen, Rezepte; Hex-Tabelle und Stellenwerte; IPv6-Aufbau, Kürzungsregeln, Adresstypen, Präfixlängen;
  Port-Tabelle nach Stufen (mit Lernstand), Portbereiche, Merkhilfe „99x = TLS-Varianten“, Verwechslungsgefahren
- **Statistik** – Kennzahlen (auch je Thema), Trefferquote pro Aufgabentyp (Balken) und Verlauf (Linie) mit QtCharts,
  Trefferquote je Unterkategorie und **Schwachstellen** (letzte 20 Versuche je Typ/Unterkategorie, ab 5 Versuchen) mit „Üben“ und **„Schwächen üben“**
- **Einstellungen** – Dark/Light, Thema, Schwierigkeit, Aufgabentypen und Unterkategorien je Thema, Prüfungsumfang, Animationen

Die Rechenlogik ist bewusst Schritt für Schritt nachvollziehbar programmiert (Binärdarstellung,
UND-Verknüpfung, Zweierpotenzen, Division mit Rest). Die Standardbibliothek (`ipaddress`, `int()`, `format()`)
dient ausschließlich der Kontrolle in den `verify()`-Methoden und den Tests.

Der Design-Entwurf (Farbwerte, Abstände, Schriftgrößen) steht in [DESIGN.md](DESIGN.md).

---

## Auf einem anderen PC nutzen

**Nur benutzen (kein Python nötig):** Die Datei `dist\SubnetzTrainer.exe` auf den anderen PC kopieren und
starten. Fertige Pakete erzeugt `python tools/make_release.py` (oder `build_exe.bat`) im Ordner `dist\`:

| Paket | Inhalt | Für wen |
|-------|--------|---------|
| `SubnetzTrainer-1.2.1-Windows.zip` | .exe, ANLEITUNG.txt, Schriftlizenzen | Lernende, jeder Windows-PC (10/11, 64 Bit) |
| `SubnetzTrainer-1.2.1-Quellcode.zip` | kompletter Quellcode, Start-Skripte, Tests | Weiterentwicklung auf einem anderen PC |

Beim ersten Start meldet Windows SmartScreen eventuell „Der Computer wurde geschützt“ (unsignierte .exe):
„Weitere Informationen → Trotzdem ausführen“.

**Portabler Modus (USB-Stick, Schul-PC):** Eine leere Datei `portable.txt` neben die .exe legen. Dann speichert
das Programm Einstellungen (`settings.ini`) und Statistik (`stats.json`) im Ordner `daten` neben der .exe statt
im Benutzerprofil. Der Lernfortschritt wandert so mit dem Stick; auf dem PC bleiben keine Spuren.
Unter *Einstellungen → Daten* zeigt die App den aktiven Modus und die Pfade an.

**Weiterentwickeln auf einem anderen PC (mit Python 3.10+):** Quellcode kopieren oder das Quellcode-ZIP
entpacken, dann

- `setup.bat` – legt `.venv` an und installiert die Abhängigkeiten
- `start.bat` – startet die App aus dem Quellcode
- `build_exe.bat` – baut die .exe und die beiden ZIP-Pakete

---

## Web-App / iPhone

Dieselbe Anwendung gibt es als **Web-App (PWA)** im Ordner `web/`. Sie läuft komplett im Browser:
die Python-Fachlogik (taskmodel, generator, solver, topics) wird **unverändert** mit
[Pyodide](https://pyodide.org) (Python 3.14 in WebAssembly) in einem Web Worker ausgeführt –
Aufgaben, Hinweise und Lösungswege sind also exakt dieselben wie in der Desktop-App. Es gibt keinen Server:
alle Daten bleiben auf dem Gerät.

**Adresse:** https://marlo9864-cmd.github.io/subnetz-trainer/ – GitHub Pages veröffentlicht den
Ordner `web/` automatisch bei jedem Push auf `main` (Workflow `.github/workflows/pages.yml`,
Repository https://github.com/marlo9864-cmd/subnetz-trainer).

**Auf dem iPhone installieren (ohne App Store):**

1. Adresse in **Safari** öffnen und warten, bis der Ladebalken durch ist (beim ersten Mal werden ca. 15 MB
   geladen – Python-Laufzeit und Schriften; danach liegt alles im Gerätespeicher).
2. Unten auf **Teilen** (Quadrat mit Pfeil) tippen → **„Zum Home-Bildschirm“** → **Hinzufügen**.
3. Die App startet vom Home-Bildschirm im Vollbild und funktioniert **auch ohne Internet**
   (Flugmodus genügt zum Ausprobieren).

Auf Android/Desktop-Browsern: Menü → „App installieren“ bzw. „Zum Startbildschirm hinzufügen“.

**Updates:** Die App sucht beim Start, jedes Mal wenn sie wieder in den Vordergrund kommt, und alle
30 Minuten nach einer neuen Version. Gefunden wird sie im Hintergrund geladen – nur die geänderten Dateien
(meist wenige hundert KB; die Python-Laufzeit bleibt liegen). Danach erscheint oben das Banner
**„Neue Version … ist bereit – Jetzt aktualisieren“**; ohne Tippen gilt die neue Version beim nächsten Start.
Unter *Einstellungen → Version und Updates* stehen die installierte Version, der Stand und
**„Nach Updates suchen“**. Technik: `web/js/update.js` (Suche, Banner), `web/sw.js` (lädt nur Dateien mit
neuem Hash aus `precache-manifest.js`, wartet auf „Jetzt aktualisieren“); `tools/build_web.py` schreibt die
Hashes und stempelt `sw.js`, damit jeder Browser ein Update sicher erkennt.

**Daten:** Einstellungen und Statistik liegen im Browser-Speicher (localStorage) des Geräts – nicht in der
iCloud, nicht auf einem Server. Unter *Einstellungen → Daten* lässt sich die Statistik als JSON-Datei
exportieren und importieren; das Format ist dasselbe wie `stats.json` der Desktop-App, die Dateien sind
also in beide Richtungen austauschbar.

**Neue Themen erscheinen automatisch in beiden Varianten:** Ein Thema wird ausschließlich in `topics/`
angelegt und in `topics/__init__.py` eingetragen (siehe unten). Für die Web-App danach `deploy_web.bat`
ausführen – `tools/build_web.py` kopiert die Logikmodule nach `web/py/`, bündelt sie für Pyodide, erneuert
die Service-Worker-Dateiliste, und der Push löst die Veröffentlichung aus. Nur ein eigenes
Spickzettel-Blatt muss (wie in der Desktop-App) von Hand ergänzt werden: `web/js/pages/cheatsheet.js`.

**Lokal testen:**

```bash
python tools/build_web.py --serve
```

öffnet einen Testserver unter `http://localhost:8765/` (mit `?nosw` in der Adresse ohne Offline-Cache,
praktisch beim Entwickeln; ein früher registrierter Service Worker wird dabei abgemeldet und ist ab dem
nächsten Neuladen weg). `python tests/test_bridge.py` prüft die Brücke `web/py/bridge.py`
(JSON hin und zurück für alle Aufgabentypen aller Themen, Antwortprüfung).

**Aufbau von `web/`:** `index.html`, `css/app.css` (Design-Token aus DESIGN.md), `js/` (ES-Module ohne
Build-Toolchain: `app.js` Einstieg, `worker.js` Pyodide-Worker, `bridge.js` Aufrufe, `taskview.js`
Aufgabenkarte, `kindpicker.js` Aufgabenauswahl mit Unterkategorien und Bottom-Sheet, `update.js` Updates und
Hinweis-Banner, `pages/` fünf Seiten, `charts.js` SVG-Diagramme, `store.js` Speicher), `py/` (kopierte
Logik + `bridge.py` + `logic.zip`), `vendor/pyodide/` (Pyodide-Laufzeit, lokal – keine CDN-Abhängigkeit),
`fonts/`, `icons/`, `manifest.webmanifest`, `sw.js` + `precache-manifest.js` (Offline-Cache).

**GitHub einrichten (einmalig):** Repository anlegen, Remote setzen, pushen. Dann unter *Settings → Pages*
als Source **„GitHub Actions“** wählen. Ein Tag `v1.2.1` (`git tag v1.2.1 && git push origin v1.2.1`) baut
über `.github/workflows/release.yml` die Windows-.exe auf einem GitHub-Runner und hängt die ZIP-Pakete an
ein Release – die Windows-Version lässt sich so ohne den eigenen PC verteilen.

---

## Installation & Start (Entwicklung)

Voraussetzung: Python 3.10 oder neuer (getestet mit 3.14 und PySide6 6.11).

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Tests (Kontrolle der Lösungen gegen die Standardbibliothek, Textprüfungen, Offscreen-Tests der Oberfläche):

```bash
python tests/test_solver.py
```

```bash
python tests/test_zahlensysteme.py
```

```bash
python tests/test_ui.py
```

Aufgaben samt Lösungsweg als Klartext gegenlesen:

```bash
python tools/dump_tasks.py --topic zahlensysteme --all --count 2
python tools/dump_tasks.py --topic ipv6 --all --count 2 --variant alle   # jede Unterkategorie einzeln
python tools/dump_tasks.py --kind netz --variant okt3 --difficulty leicht
```

---

## Projektstruktur

```
main.py                 Start (High-DPI, Schriften, Übersetzung, Theme, Hauptfenster)
taskmodel.py            Datenmodell: Task, Field, Step, Solution (für alle Themen)
topics/__init__.py      Themen-Registry (TOPICS) – hier neue Themen eintragen
topics/base.py          Themen-Schnittstelle (Topic)
topics/subnetting.py    Thema IPv4-Subnetting (bindet generator.py + solver.py an)
topics/zahlensysteme.py Thema Zahlensysteme (Erzeugung, Lösungswege, Kontrolle)
topics/ipv6.py          Thema IPv6-Grundlagen (Kürzen, Präfix, Typen, EUI-64)
topics/ports.py         Thema Ports & Dienste (Tabelle PORTS mit 40 Einträgen = einzige Quelle für Aufgaben und Spickzettel)
generator.py            Subnetting-Aufgaben (12 Typen, Unterkategorien, 3 Schwierigkeitsgrade)
solver.py               Subnetting-Rechenlogik, Antwortprüfung, Lösungswege, ipaddress-Kontrolle
stats.py                Statistik (JSON im Benutzerprofil, tolerant gelesen, atomar geschrieben), Lernstand je Eintrag
config.py               Einstellungen (QSettings): Thema, Schwierigkeit, Typen und Unterkategorien je Thema, Fokus, Prüfung
theme.py                Farb-Token Dark/Light, Schriften, QSS-Erzeugung
resources.py            Pfadauflösung (auch in der .exe) und portabler Modus
styles/theme.qss        komplettes Styling (Token @accent, @card … werden ersetzt)
ui/main_window.py       Hauptfenster: Seitenleiste + Seitenstapel + Theme-Schalter
ui/sidebar.py           Seitenleiste mit Icons
ui/widgets.py           Karte, Bit-Kästchen, Schalter, Segment-Umschalter, Schritt-Karten …
ui/task_view.py         Aufgabenkarte (Anzeige, Eingabe, Auswertung)
ui/kind_picker.py       Aufgabenauswahl mit Unterkategorien (Popup „Aufgaben wählen“, Einstellungen), Fokus-Chip
ui/icons.py             Vektor-Icons (SVG, eingefärbt)
ui/pages/               practice, exam, cheatsheet (ein Blatt je Thema), statistics, settings
assets/fonts/           Inter + JetBrains Mono (OFL-Lizenz, siehe LICENSE-Dateien)
assets/icon.ico|png     App-Icon (erzeugt mit tools/make_icon.py)
tools/                  make_icon.py, screenshots.py (Offscreen-Screenshots), dump_tasks.py (Klartext), make_release.py (ZIP-Pakete), build_web.py (Web-App)
setup.bat / start.bat / build_exe.bat   Einrichten, Starten und Bauen auf einem PC mit Python
deploy_web.bat          Web-App bauen, committen, pushen (GitHub Pages)
tests/                  test_solver.py, test_zahlensysteme.py, test_ipv6.py, test_topics_api.py, test_ui.py, test_portable.py, test_bridge.py,
                        test_variants.py, test_unterkategorien.py, test_neue_typen.py, test_schwaechen.py, test_oktal.py, test_ports.py,
                        test_web_build.py
SubnetzTrainer.spec     PyInstaller-Spezifikation
web/                    Web-App (PWA) – siehe Abschnitt „Web-App / iPhone“; web/py/bridge.py ist die Brücke zur Logik
.github/workflows/      pages.yml (Web-App veröffentlichen), release.yml (Windows-.exe bei Tag v*)
```

Statistikdatei: `%APPDATA%\ITT-NET\Subnetz-Trainer\stats.json`
(der genaue Pfad steht in der App unter *Einstellungen → Daten*; Einstellungen liegen in der Registry unter
`HKCU\Software\ITT-NET\Subnetz-Trainer`).

---

## Ein neues Thema hinzufügen

Alle Seiten arbeiten nur über die Registry in `topics/__init__.py`. Ein Thema besteht aus einer Klasse:

1. `topics/<name>.py` anlegen und von `topics.base.Topic` erben. Klassenattribute füllen:
   `key`, `title`, `short` (für den Umschalter), `subtitle`, `icon` (Name aus `ui/icons.py`, erscheint im Umschalter),
   `kinds` (Typ → Titel, Kurzbeschreibung), `short_names` (für Diagramme), `default_kinds_by_difficulty`, `difficulty_help`.
   Die Typ-Schlüssel müssen über alle Themen eindeutig sein.
2. Drei Methoden umsetzen:
   - `make(kind, difficulty, rng) -> Task` erzeugt eine Aufgabe (`taskmodel.Task`, nur Schlüsselwort-Argumente:
     `kind`, `difficulty`, `title`, `question`, `display`, `fields`, `hint`, optional `given`).
     `topic` und `kind_label` trägt die Registry automatisch nach. Die Zahlenfelder `ip`/`prefix` und
     `show_bits` (32-Bit-Kästchen) sind optional und nur für Subnetting gedacht.
     Weitere JSON-taugliche Angaben (Listen, Texte, kleine Zahlen) passen in `data` (z. B. der VLSM-Bedarf).
     Felder (`taskmodel.Field`) gibt es beliebig viele; Feldtypen: `ip`, `mask`, `cidr`, `int`, `bool`, `choice`, `bin`, `hex`,
     `oct`, `ipbin`, `ipv6`, `ipv6_full`, `ipv6_prefix`, `ipv6_iid`, `mac`. Ein `bool`- oder `choice`-Feld (Auswahlknöpfe) muss das einzige Feld
     sein und bringt seine Knöpfe über `choices=[(wert, text), …]` mit.
     Einen **eigenen Feldtyp** meldest du einmal mit `taskmodel.register_field_kind(kind, eingabe_regex, beispiele, normalisierer)` an;
     Eingabefeld, Platzhalter (`placeholder_for`) und Antwortprüfung kennen ihn danach. Unbekannte Typen lösen einen Fehler aus.
   - `solve(task) -> Solution` liefert die Antworten, eine Kurzfassung und **genau fünf** `Step`-Objekte
     (HTML-Teilmenge: `<b>`, `<br>`, `<sup>`, `<sub>`; Zahlen mit `mono()` hervorheben).
   - `verify(task) -> bool` prüft die erwarteten Antworten unabhängig (Standardbibliothek erlaubt).
   - Optional **Unterkategorien**: `variants = {typ: {schlüssel: (Titel, Kurzbeschreibung)}}`. Für diese Typen ruft die
     Registry `make(kind, difficulty, rng, variant)` auf (`variant` = gewählter Schlüssel oder `""`); eine gewählte
     Unterkategorie hat Vorrang vor dem Zahlenbereich der Schwierigkeit. `make` trägt die Unterkategorie in `Task.variant` ein
     (auch ohne Vorgabe – für Statistik und „Nur diesen Typ üben“). Themen ohne Unterkategorien bleiben bei drei Argumenten.
   - Optional **Lernstand**: Hängen Aufgaben an festen Einträgen (z. B. einzelnen Ports), trägt `make` den Eintrag in
     `Task.data["item"]` ein; die Statistik speichert ihn je Versuch (Feld `item`). `item_groups = {gruppe: [eintrag, …]}`
     mit `item_group_titles` lässt Übungsseite und Spickzettel „x von n sicher“ je Gruppe zeigen; ist eine Gruppe
     komplett sicher, schlägt die Übungsseite die nächste vor (Unterkategorie gleichen Namens, sonst Schwierigkeit + 1).
     `make_item(kind, item, difficulty, rng)` stellt einen falsch beantworteten Eintrag nach 3–5 Aufgaben erneut
     (`registry.generate_item`, im Web `generate_item_json`). Vorbild: `topics/ports.py`.
3. In `topics/__init__.py` die Klasse in `TOPICS` aufnehmen.
4. In `tools/build_web.py` die Datei in `LOGIC_FILES` eintragen (sonst fehlt das Thema in der Web-App).
5. Optional: ein Spickzettel-Blatt in `ui/pages/cheatsheet.py` (`sheets`-Dict) und `web/js/pages/cheatsheet.js`,
   ein Icon in `ui/icons.py` und `web/js/icons.js` (gleicher SVG-Pfad) und Tests in `tests/`.

Üben, Prüfung, Statistik (auch je Thema), Einstellungen (Themenumschalter, Typenliste, Schwierigkeitstext) und
`tools/dump_tasks.py` übernehmen das neue Thema automatisch. `topics/zahlensysteme.py` ist ein vollständiges
Beispiel, `tests/test_topics_api.py` zeigt ein Mini-Thema mit vier Feldern, eigenem Feldtyp und Ja/Nein-Feld.

---

## Tastatur

| Taste          | Wirkung                                   |
|----------------|-------------------------------------------|
| Enter          | Antwort prüfen / nach falscher Antwort erneut prüfen / nach dem Lösen nächste Aufgabe |
| Tab            | nächstes Eingabefeld                      |
| H              | Hinweis anzeigen (Üben)                   |
| Alt + ← / →    | Vorige / nächste Aufgabe im Verlauf (Üben) |
| Strg + 1 … 5   | Seite wechseln                            |
| Strg + D       | Dunkel/Hell umschalten                    |

Antworten dürfen in gängigen Schreibweisen eingegeben werden: Binär mit Leerzeichen oder `0b`,
Hex mit `0x`, `h` oder klein geschrieben, Zahlen mit Tausenderpunkt, Präfix als `/24` oder `24`,
IPv6 in jeder gültigen Schreibweise (beim Kürzen muss die Antwort selbst schon die Kurzform sein),
Oktal mit oder ohne `0o`, MAC-Adressen mit `:`, `-`, Cisco-Punkten (`001a.2b3c.4d5e`) oder ohne Trenner.

---

## Eine einzelne .exe bauen (PyInstaller)

1. Abhängigkeiten installieren (enthält PyInstaller):

   ```bash
   pip install -r requirements.txt
   ```

2. Bauen – **Variante A**, ein einziger Befehl (Windows, Trennzeichen bei `--add-data` ist `;`):

   ```bash
   pyinstaller --noconfirm --clean --onefile --windowed --name SubnetzTrainer --icon assets/icon.ico --add-data "assets/fonts;assets/fonts" --add-data "assets/icon.ico;assets" --add-data "assets/icon.png;assets" --add-data "styles/theme.qss;styles" --hidden-import PySide6.QtCharts --hidden-import PySide6.QtSvg main.py
   ```

   Damit auch die Qt-eigenen Texte (Rechtsklick-Menü der Eingabefelder) in der .exe deutsch sind,
   zusätzlich die Übersetzungsdatei einbinden. Ihren Pfad zeigt dieser Befehl an:

   ```bash
   python -c "from PySide6.QtCore import QLibraryInfo; print(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))"
   ```

   Dann an den Befehl oben anhängen: `--add-data "<dieser Pfad>\qtbase_de.qm;assets/translations"`.

   **Variante B**, über die mitgelieferte Spezifikation (bindet die Übersetzung automatisch ein, schließt
   nicht benötigte Qt-Module aus und erzeugt dadurch eine deutlich kleinere Datei):

   ```bash
   pyinstaller --noconfirm --clean SubnetzTrainer.spec
   ```

   Falls `pyinstaller` nicht im PATH liegt: `python -m PyInstaller …` verwenden.

3. Ergebnis: `dist\SubnetzTrainer.exe` – eine Datei, ohne Konsolenfenster, mit eigenem Icon.
   Schriften (`assets/fonts`) und Stylesheet (`styles/theme.qss`) sind eingebettet; `resources.py`
   löst die Pfade zur Laufzeit über `sys._MEIPASS` auf.

Hinweise:

- `--onefile` entpackt beim Start in einen temporären Ordner; der erste Start dauert daher ein paar Sekunden.
- Falls Windows SmartScreen warnt: Das ist bei unsignierten .exe-Dateien normal („Weitere Informationen → Trotzdem ausführen“).
- App-Icon neu erzeugen: `python tools/make_icon.py`.
- Screenshots aller Seiten ohne Fenster erzeugen: `python tools/screenshots.py screens`.

---

## Lizenzen der Schriften

- Inter – SIL Open Font License 1.1 (`assets/fonts/LICENSE-Inter.txt`)
- JetBrains Mono – SIL Open Font License 1.1 (`assets/fonts/LICENSE-JetBrainsMono.txt`)
