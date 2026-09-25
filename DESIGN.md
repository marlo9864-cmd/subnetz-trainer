# Design-Entwurf – Subnetz-Trainer

Alle Werte sind verbindlich und werden in `theme.py` (Farb-Token) und `styles/theme.qss` (Styling) umgesetzt.

## Farben

| Token          | Dark        | Light       | Verwendung                                  |
|----------------|-------------|-------------|---------------------------------------------|
| bg             | `#15171C`   | `#F3F4F7`   | Fensterhintergrund (Anthrazit)              |
| sidebar        | `#1A1D23`   | `#FFFFFF`   | Seitenleiste                                |
| card           | `#1F232B`   | `#FFFFFF`   | Karten                                      |
| card_hover     | `#252A33`   | `#F8F9FB`   | Karten/Zeilen bei Hover, Tabellenzeile B    |
| input          | `#181B21`   | `#F3F4F7`   | Eingabefelder                               |
| border         | `#2C323C`   | `#E3E6EC`   | Rahmen, Trennlinien                         |
| text           | `#ECEEF2`   | `#1B1F27`   | Primärtext                                  |
| text_muted     | `#9AA3B2`   | `#5B6474`   | Sekundärtext, Labels                        |
| text_faint     | `#6B7484`   | `#6B7385`   | Platzhalter, Nebentext (Light ≥ 4,5:1)      |
| accent         | `#7C5CFF`   | `#6A4CF5`   | Akzent (Violett): Buttons, Fokus, Netzbits  |
| accent_hover   | `#8F73FF`   | `#7B60FF`   | Button-Hover                                |
| accent_soft    | `#7C5CFF29` | `#6A4CF522` | Aktiver Sidebar-Eintrag, Badges             |
| success        | `#34D399`   | `#15803D`   | Richtig                                     |
| success_soft   | `#34D39929` | `#15803D22` | Hintergrund „richtig“                       |
| danger         | `#F87171`   | `#DC2626`   | Falsch                                      |
| danger_soft    | `#F8717129` | `#DC262622` | Hintergrund „falsch“                        |
| warning        | `#FBBF24`   | `#B45309`   | Timer-Warnung, Hinweis                      |
| hostbit        | `#3A414D`   | `#D5DAE3`   | Host-Bit-Kästchen, neutrale Badges          |
| hostbit_text   | `#B4BCC9`   | `#4B5565`   | Ziffern in Host-Bits                        |
| shadow         | `rgba(0,0,0,0.38)` | `rgba(25,35,60,0.12)` | Kartenschatten                |

## Abstände (4-px-Raster)

- Seitenleiste: Breite **232 px**, Innenabstand 16 px, Einträge 44 px hoch, Radius 12 px
- Seiteninhalt: Außenabstand **32 px**, Abstand zwischen Karten **20 px**
- Karten: Radius **16 px**, Innenabstand **24 px**, Schatten Blur 32 / Offset (0, 10)
- Eingabefelder: Höhe **44 px**, Radius **10 px**, Rahmen 1 px, Fokus = Akzent 2 px (Qt kennt keine halben Pixel)
- Buttons: Höhe **42 px**, Radius **10 px**, Padding 0 20 px
- Bit-Kästchen: **24 × 30 px**, Radius 6 px, Abstand 3 px, Oktett-Abstand 14 px

## Schrift

| Element                  | Schrift          | Größe / Gewicht |
|--------------------------|------------------|-----------------|
| Seitentitel              | Inter            | 26 px / 600     |
| Kartentitel              | Inter            | 18 px / 600     |
| Fließtext                | Inter            | 14 px / 400     |
| Labels, Nebentext        | Inter            | 12 px / 500     |
| Sidebar-Einträge         | Inter            | 14 px / 500     |
| IP-Adresse in Aufgabe    | JetBrains Mono   | 34 px / 600     |
| IP/Maske in Lösungsweg   | JetBrains Mono   | 15 px / 600     |
| Bit-Kästchen             | JetBrains Mono   | 13 px / 600     |
| KPI-Zahlen (Statistik)   | Inter            | 30 px / 700     |

## Bewegung

- Neue Aufgabe: Einblenden 260 ms (Opacity 0 → 1, OutCubic) + 12 px nach oben
- Auswertung: Kartenrahmen/Hintergrund blendet 180 ms in Grün/Rot ein, hält 500 ms, klingt 600 ms ab
- Prüfungs-Fortschrittsbalken: Wert animiert 350 ms (OutCubic)
- Theme-Umschalter: Knopf gleitet 180 ms

## Layout-Prinzipien

- Links Seitenleiste mit Logo, 5 Navigationspunkten (Icon + Text) und Theme-Schalter oben rechts im Inhaltsbereich
- Rechts eine Seite pro Navigationspunkt (QStackedWidget), Inhalt in Karten, maximale Inhaltsbreite 1100 px zentriert
- Aufgabenkarte zentriert, IP groß in Mono, darunter Bit-Darstellung, dann Eingabefelder, dann Aktionen
- Lösungsweg als 5 aufklappbare Schritt-Karten unter der Aufgabe

## Segment-Umschalter (Thema)

- Container: Hintergrund `input`, Rahmen 1 px `border`, Radius **12 px**, Innenabstand 4 px
- Segmente: Höhe **32 px**, Radius 9 px, Padding 0 16 px, Inter 14 px / 600, Farbe `text_muted`
- Aktiv: Hintergrund `accent_soft`, Text `accent`; Hover: Text `text`, Hintergrund `card_hover`
- Einsatz: Kopfzeile der Seiten Üben und Spickzettel, Startkarte der Prüfung, Einstellungen (Thema)
