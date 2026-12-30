# Prüfstand Beta 0.4 (0.4.0b1)

Stand: 26.12.2026. Grundlage: vorhandener Workspace-Stand 0.3.2.

| Prüfung | Ergebnis |
| --- | --- |
| Python / Home-Assistant-Testsystem | 176 Tests bestanden |
| Browserkomponenten / jsdom | 46 Tests bestanden |
| Rust-Kern | 5 Tests bestanden |
| TypeScript | Typprüfung und gebündelter Browser-Build bestanden |
| Rust | Lokaler Linux-Build (Rust 1.97.0) und Clippy ohne Warnungen bestanden |
| Python | Ruff-Prüfung und Formatprüfung bestanden |
| App-Startskript | Shell-Syntaxprüfung bestanden |

Die Transporttests starten den tatsächlich gebauten Rust-Dienst. Geprüft wurden
Token- und Protokollprüfung, Alarmbeginn und Änderungen, Umschalten zwischen Rust
und Python, echter Dienstausfall, Wiederaufnahme nach einem Fehler, unterdrückte
Wiederholversuche, Quellenfehler ohne falsche Entwarnung sowie fehlende doppelte
Alarmereignisse beim Wechsel. Jahresgrenzen in Europe/Berlin, Probealarmfilter,
Archivfortschreibung und CSV wurden zwischen Rust und Python verglichen.

Nichtadministratoren dürfen den Verarbeitungsweg nicht umstellen. Statusantworten
geben weder den gespeicherten Schlüssel noch nichtadministrativen Nutzern die
Dienstadresse zurück. Fehlerprotokolle enthalten keine Transport-Schlüssel.

Konfigurationsabläufe einschließlich Versionsnummern, Anbieteranbindungen,
Übersetzungen, MDC-Treiber, Migration und Entitätskennungen wurden mit dem
Ausgangsstand auf unveränderte Dateien verglichen. Das Statistikarchiv bleibt
im bisherigen HA-Store-v1-Format. Das Rückkehrpaket enthält den Ausgangscode
bytegleich, ohne Versions- oder Datenmigration.

Die HA-Tests verwenden weiterhin den bereits vorhandenen Teststand Home Assistant
2026.2.3 / Python 3.13 mit den dokumentierten Test-Overrides. Die unterstützte
Produktversion beginnt unverändert mit HA 2026.11. Ein Test gegen den tatsächlichen
HA-Stand der Wache, echte Anbieterzugänge und Samsung-Displays fand nicht statt.

Ein Docker-Daemon war in der Arbeitsumgebung nicht verfügbar. Der App-Container
wurde hier nicht gebaut oder unter Supervisor gestartet; aarch64 wurde hier nicht
kompiliert. Der vorbereitete GitHub-Workflow enthält diese Container-Builds für
amd64 und arm64. Er wurde nicht auf GitHub ausgeführt oder veröffentlicht.

Ein Rückwechsel durch Neuinstallation von 0.3.2 auf eurer laufenden HA-Installation
wurde nicht durchgeführt. Deshalb vor der Installation ein vollständiges HA-Backup
erstellen. Das Rückkehrpaket ersetzt Programmdateien, kein Backup eurer Laufzeitdaten.

## MDC-Erweiterung 0.4.0b2

Lokaler Prüfungslauf mit CPython 3.13 und dem bisherigen HA-Teststand:
179 Tests bestanden, drei Transporttests des unveränderten Rust-Dienstes wurden
lokal mangels gebauter Rust-Binärdatei nicht ausgeführt. Ruff-Prüfung und
-Formatprüfung bestanden. Die neue Testgruppe deckt GET-Abfrageform, die Trennung
von Ablehnung und Timeout, Rückgabewertprüfung, spätere Entitätserstellung bei
Standby-Start, explizite Schreibaktionen und Wiedererkennung ohne SET-Befehle ab.
Der Rust-Dienst bleibt auf 0.4.0b1; die GitHub-CI führt weiterhin sämtliche Tests
einschließlich der Rust- und Container-Prüfungen aus. Echte Flip-Modelle in der
Wache konnten nicht getestet werden.

## Panel-Start 0.4.0b3

Am 30.12.2026 auf dem GitHub-Stand 0.4.0b2 geprüft: TypeScript-Typprüfung,
Frontend-Build und sämtliche 47 Frontend-Tests bestanden. Der neue Regressionstest
setzt die HA-Eigenschaften vor dem Einfügen des Panels in die Seite. Mit dem
unveränderten b2-Bundle bricht er mit demselben `querySelectorAll`-Fehler wie im
Browser ab; mit dem Fix prüft er das erste Rendern einer JET-Karte, nachfolgende
Zustandsänderungen und das Entfernen und erneute Einfügen des Panels.

Die Anbieteranbindungen, Python-Laufzeitlogik, gespeicherten Datenformate und der
Rust-Dienst wurden gegenüber b2 nicht geändert. Die Veröffentlichung erfolgt
über die vorhandene GitHub-CI erst nach deren vollständigen Prüfungen. Ein Test
auf der laufenden Home-Assistant-Installation der Wache fand hier nicht statt.
