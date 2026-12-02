# Line Speed

[English](#english) · [Deutsch](#deutsch)

[![Open in the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mw-hbg&repository=ha-line-speed&category=integration)
[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=line_speed)
[![Test](https://github.com/mw-hbg/ha-line-speed/actions/workflows/test.yaml/badge.svg)](https://github.com/mw-hbg/ha-line-speed/actions/workflows/test.yaml)
[![Release](https://img.shields.io/github/v/release/mw-hbg/ha-line-speed?label=release)](https://github.com/mw-hbg/ha-line-speed/releases)
![Marketplace: add from link](https://img.shields.io/badge/Marketplace-add%20from%20link-41BDF5)
![Stage: experimental](https://img.shields.io/badge/stage-experimental-orange)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-support-FF5E5B?logo=ko-fi&logoColor=white)](https://ko-fi.com/mwhbg)

## English

Internet speed tests for Home Assistant: ping, download and upload – together or
one at a time, by button, automation or schedule. No extra app, no extra program,
everything set up in the UI.

> **Status: in development (0.x)** – experimental until version 1.0.

### What it does

| Entity | Type | |
|---|---|---|
| Test complete | Button | Ping, download and upload one after the other |
| Test Ping / Test Download / Test Upload | Buttons | Only this value |
| Ping, Download, Upload | Sensors (ms, Mbit/s) | With long-term statistics; attributes: the server used |
| Jitter | Sensor (ms) | Disabled at first – enable it if you need it |
| Last test | Timestamp | Last successful test |
| Test started | Timestamp | Start of the running or last test – shows "x seconds ago" |
| Test running | Binary sensor | Attributes: test, phase (server / ping / download / upload), last error |
| Schedule active | Switch | Pauses the automatic tests (e.g. during a video call) |

* Only one test runs at a time; pressing a button meanwhile does nothing.
* A single test only updates its own value (and "Last test").
* When a test fails, the values keep their last state – no zeros in your
  statistics. "Test running" tells when and why (`last_error`, `last_error_time`).
* The values survive a restart.

### How it measures

Against the public servers of Speedtest.net (Ookla), with the endpoints that the
long-standing `speedtest-cli` also uses – but with several parallel connections:

* **Ping / jitter:** ten small requests; ping = median, jitter = mean difference.
* **Download / upload:** 8 / 6 parallel connections for the chosen time (default
  10 s each). The first 2 seconds are not counted (warm-up).

The test runs in its own thread with its own event loop, so Home Assistant stays
responsive. Results can still differ from a test in the browser: small computers
like a Raspberry Pi can be the limit on fast lines (several hundred Mbit/s), and
Wi-Fi always is slower than a cable.

### Installation

1. Home Assistant → **Settings → Marketplace** → ⋮ → **Add from link** →
   `https://github.com/mw-hbg/ha-line-speed` (category *Integration*) – or use the
   button above.
2. Install **Line Speed** and restart Home Assistant.
3. **Settings → Devices & services → Add integration → Line Speed**.

### Options

**Settings → Devices & services → Line Speed → Configure**

| Option | |
|---|---|
| Automatic tests | *Off*, *Every few hours* or *At fixed times* (default: daily at 03:30) |
| Times | For fixed times: one or more, e.g. `03:30, 18:00` |
| Interval / start time | For every few hours: the same times every day, e.g. every 6 h from 03:30 → 03:30, 09:30, 15:30, 21:30 |
| Test server | *Automatic* (fastest of the nearest servers each time) or a fixed server – a fixed one makes the values comparable |
| Duration per direction | 5–30 s (default 10 s) plus 2 s warm-up |

Saving reloads the integration; the schedule follows at once. Automatic tests
always run the complete test.

### Examples

Statistics over months – a *Statistics graph* card:

```yaml
type: statistics-graph
entities:
  - sensor.line_speed_download
  - sensor.line_speed_upload
period: day
stat_types: [mean, min]
days_to_show: 90
```

Pause the schedule during a video call:

```yaml
actions:
  - action: switch.turn_off
    target:
      entity_id: switch.line_speed_schedule_active
```

### Data volume

One complete test transfers as much as your line manages in about 2 × 12 seconds –
on a 1 Gbit/s line that is roughly 1.5 GB download and less upload. Think of
that with volume-limited connections (e.g. mobile) and choose few tests.

### Privacy and connections

Line Speed only talks to Speedtest.net: the server list
(`www.speedtest.net/api/js/servers`, which locates you by your IP address) and the
chosen test server. Nothing else is sent; there are no accounts and no keys.

### Uninstalling

**Settings → Devices & services → Line Speed → ⋮ → Delete**, then remove it in the
Marketplace. The stored last values (`.storage/line_speed.<id>`) are removed with
the entry.

### Languages

English and German. To add a language see [TRANSLATING.md](TRANSLATING.md).

### Support

Everything I build is free and stays free. If this project is useful to you, you're welcome to buy me a coffee – entirely voluntary, nothing in return, just a thank-you that keeps me motivated. ☕ Note: payments to a private person are not tax-deductible donations.

[![Ko-fi](https://img.shields.io/badge/Ko--fi-Buy_me_a_coffee-FF5E5B?logo=ko-fi&logoColor=white)](https://ko-fi.com/mwhbg)

### License

MIT – see [LICENSE](LICENSE). Third-party services: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Not affiliated with Ookla or Speedtest.net.

## Deutsch

Internet-Speedtests für Home Assistant: Ping, Download und Upload – zusammen oder
einzeln, per Button, Automation oder Zeitplan. Keine zusätzliche App, kein
zusätzliches Programm, alles in der Oberfläche eingerichtet.

> **Status: in Entwicklung (0.x)** – experimentell bis Version 1.0.

### Was es kann

| Entität | Typ | |
|---|---|---|
| Test komplett | Button | Ping, Download und Upload nacheinander |
| Test Ping / Test Download / Test Upload | Buttons | Nur dieser Wert |
| Ping, Download, Upload | Sensoren (ms, Mbit/s) | Mit Langzeitstatistik; Attribute: der genutzte Server |
| Jitter | Sensor (ms) | Anfangs deaktiviert – bei Bedarf aktivieren |
| Letzter Test | Zeitstempel | Letzter erfolgreicher Test |
| Test gestartet | Zeitstempel | Start des laufenden bzw. letzten Tests – zeigt „vor x Sekunden“ |
| Test läuft | Binärsensor | Attribute: Test, Phase (Server / Ping / Download / Upload), letzter Fehler |
| Zeitplan aktiv | Schalter | Pausiert die automatischen Tests (z. B. während eines Videocalls) |

* Es läuft immer nur ein Test; ein Button-Druck währenddessen bewirkt nichts.
* Ein Einzeltest aktualisiert nur seinen eigenen Wert (und „Letzter Test“).
* Schlägt ein Test fehl, behalten die Werte ihren letzten Stand – keine Nullen in
  der Statistik. „Test läuft“ zeigt, wann und warum (`last_error`, `last_error_time`).
* Die Werte bleiben nach einem Neustart erhalten.

### Wie gemessen wird

Gegen die öffentlichen Server von Speedtest.net (Ookla), mit denselben Adressen,
die auch das bewährte `speedtest-cli` nutzt – aber mit mehreren parallelen
Verbindungen:

* **Ping / Jitter:** zehn kleine Anfragen; Ping = Median, Jitter = mittlere Schwankung.
* **Download / Upload:** 8 bzw. 6 parallele Verbindungen für die gewählte Zeit
  (Standard je 10 s). Die ersten 2 Sekunden zählen nicht (Anlauf).

Der Test läuft in einem eigenen Thread mit eigener Ereignisschleife, Home Assistant
bleibt also bedienbar. Die Werte können trotzdem von einem Test im Browser
abweichen: Kleine Rechner wie ein Raspberry Pi können bei schnellen Leitungen
(mehrere hundert Mbit/s) selbst die Grenze sein, und WLAN ist immer langsamer als Kabel.

### Installation

1. Home Assistant → **Einstellungen → Marketplace** → ⋮ → **Über Link hinzufügen** →
   `https://github.com/mw-hbg/ha-line-speed` (Kategorie *Integration*) – oder der
   Knopf oben.
2. **Line Speed** installieren und Home Assistant neu starten.
3. **Einstellungen → Geräte & Dienste → Integration hinzufügen → Line Speed**.

### Optionen

**Einstellungen → Geräte & Dienste → Line Speed → Konfigurieren**

| Option | |
|---|---|
| Automatische Tests | *Aus*, *Alle paar Stunden* oder *Zu festen Uhrzeiten* (Standard: täglich 03:30) |
| Uhrzeiten | Für feste Uhrzeiten: eine oder mehrere, z. B. `03:30, 18:00` |
| Intervall / Startzeit | Für „Alle paar Stunden“: jeden Tag dieselben Uhrzeiten, z. B. alle 6 h ab 03:30 → 03:30, 09:30, 15:30, 21:30 |
| Testserver | *Automatisch* (jedes Mal der schnellste der nächsten Server) oder ein fester Server – ein fester macht die Werte vergleichbar |
| Dauer je Richtung | 5–30 s (Standard 10 s) plus 2 s Anlauf |

Speichern lädt die Integration neu; der Zeitplan gilt sofort. Automatische Tests
sind immer der komplette Test.

### Beispiele

Statistik über Monate – eine Karte *Statistikdiagramm*:

```yaml
type: statistics-graph
entities:
  - sensor.line_speed_download
  - sensor.line_speed_upload
period: day
stat_types: [mean, min]
days_to_show: 90
```

Zeitplan während eines Videocalls pausieren:

```yaml
actions:
  - action: switch.turn_off
    target:
      entity_id: switch.line_speed_schedule_active
```

### Datenvolumen

Ein kompletter Test überträgt so viel, wie deine Leitung in etwa 2 × 12 Sekunden
schafft – bei 1 Gbit/s rund 1,5 GB Download und weniger Upload. Bei Anschlüssen mit
begrenztem Volumen (z. B. Mobilfunk) daran denken und wenige Tests wählen.

### Datenschutz und Verbindungen

Line Speed spricht nur mit Speedtest.net: mit der Serverliste
(`www.speedtest.net/api/js/servers`, die dich über deine IP-Adresse grob verortet)
und dem gewählten Testserver. Sonst wird nichts gesendet; es gibt keine Konten und
keine Schlüssel.

### Deinstallieren

**Einstellungen → Geräte & Dienste → Line Speed → ⋮ → Löschen**, danach im
Marketplace entfernen. Die gespeicherten letzten Werte (`.storage/line_speed.<id>`)
werden mit dem Eintrag gelöscht.

### Sprachen

Englisch und Deutsch. Eine neue Sprache: siehe [TRANSLATING.md](TRANSLATING.md).

### Unterstützen

Alles, was ich baue, ist kostenlos und bleibt es auch. Wenn dir dieses Projekt nützt, kannst du mir gern einen Kaffee ausgeben – völlig freiwillig und ohne Gegenleistung, einfach als Dankeschön, das motiviert. ☕ Hinweis: Zahlungen an eine Privatperson sind keine steuerlich absetzbaren Spenden.

[![Ko-fi](https://img.shields.io/badge/Ko--fi-Kaffee_ausgeben-FF5E5B?logo=ko-fi&logoColor=white)](https://ko-fi.com/mwhbg)

### Lizenz

MIT – siehe [LICENSE](LICENSE). Fremde Dienste: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Nicht verbunden mit Ookla oder Speedtest.net.
