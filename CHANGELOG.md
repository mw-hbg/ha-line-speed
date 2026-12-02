# Changelog

## Unreleased

- New: first version. Internet speed tests against Speedtest.net servers with own asynchronous measurement (several parallel connections, warm-up not counted, in its own thread so Home Assistant stays responsive).
- New: buttons "Test complete", "Test Ping", "Test Download", "Test Upload"; sensors Ping, Download, Upload (long-term statistics, server as attributes), Jitter (disabled at first), "Last test", "Test started"; binary sensor "Test running" (test, phase, last error); switch "Schedule active".
- New: options: automatic tests off, every few hours from a start time or at fixed times; test server automatic or fixed; duration per direction.
- New: values, last error and the switch survive a restart; failed tests keep the last values.

---

- Neu: erste Version. Internet-Speedtests gegen Speedtest.net-Server mit eigener asynchroner Messung (mehrere parallele Verbindungen, Anlauf zählt nicht, in eigenem Thread, damit Home Assistant bedienbar bleibt).
- Neu: Buttons „Test komplett“, „Test Ping“, „Test Download“, „Test Upload“; Sensoren Ping, Download, Upload (Langzeitstatistik, Server als Attribute), Jitter (anfangs deaktiviert), „Letzter Test“, „Test gestartet“; Binärsensor „Test läuft“ (Test, Phase, letzter Fehler); Schalter „Zeitplan aktiv“.
- Neu: Optionen: automatische Tests aus, alle paar Stunden ab einer Startzeit oder zu festen Uhrzeiten; Testserver automatisch oder fest; Dauer je Richtung.
- Neu: Werte, letzter Fehler und der Schalter überstehen einen Neustart; fehlgeschlagene Tests behalten die letzten Werte.
