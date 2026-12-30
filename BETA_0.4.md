# Beta 0.4 installieren und zurückwechseln

Versionskennung: **0.4.0b3**. Grundlage ist der vorhandene Stand **0.3.2**.

In b3 ist der Start der DLRG-Seitenleistenansicht korrigiert: Das Panel nimmt die Home-Assistant-Verbindung bereits vor dem Einfügen in die Seite an. Der bisher mögliche Fehler bei `querySelectorAll` entfällt. Nach dem Update Home Assistant neu starten und die Seite bei Bedarf mit Strg+F5 neu laden. Ein separates Hotfix-Skript ist für b3 nicht erforderlich.

Diese Beta wurde mit simulierten Anbieterdaten und einem echten lokalen Rust-Prozess getestet.
Der Betrieb auf eurem HA-Rechner und an euren Displays muss noch erprobt werden.

## Was tatsächlich neu ist

| Bereich | Beta 0.4 |
| --- | --- |
| Seitenleisten-Oberfläche | TypeScript mit Lit, lokal gebaut und mitgeliefert |
| Gemeinsame Alarmzustände und Ereignisentscheidung | Wahlweise Rust oder bisheriges Python |
| Statistik: Einordnung, Jahreswerte, CSV | Wahlweise Rust oder bisheriges Python |
| Statistikarchiv | Weiterhin dieselbe HA-Store-Datei im bisherigen v1-Format |
| GroupAlarm, DIVERA, NINA, Kalender, Samsung MDC | Vorhandene Python-Anbindungen |
| Dashboard-Karten | Bestehende Kartentypen und Konfigurationen bleiben erhalten |

Der Rust-Dienst fragt keine externen Anbieter ab und führt keine Rückmeldungen oder
Gerätebefehle aus. Er verarbeitet die von der Integration gelieferten Momentaufnahmen.
Er besitzt keinen eigenen dauerhaften Zustand. Dadurch braucht der Rückwechsel keine
Datenbankmigration und nach einem Dienstneustart gibt es keinen getrennten Datenbestand.
Ein Ausfall von Home Assistant unterbricht weiterhin die Anbieterabfragen und Automationen.

## Vorbereiten

1. Ein vollständiges Home-Assistant-Backup erstellen.
2. Den bisherigen Ordner `custom_components/dlrg_duelmen` separat sichern.
3. Das beiliegende Rückkehrpaket **DLRG-Duelmen-0.3.2-Rueckkehr.zip** aufbewahren.

Die Beta verändert weder `ConfigEntry.VERSION` noch `MINOR_VERSION`, Modulkennungen,
Unique-IDs oder das Archivschema. Beim normalen Einlesen können wie bisher Daten
neu hinzukommen. Das Rückkehrpaket setzt den Programmcode zurück, kein Backup eurer
Laufzeitdaten. Fehlerhaft veränderte Laufzeitdaten lassen sich nur aus eurem Backup zurückholen.

## 1. Integration installieren

Aus dem Beta-Paket den Ordner `custom_components/dlrg_duelmen` nach
`/config/custom_components/dlrg_duelmen` kopieren. Der Pfad kann in neueren Editor-Apps
auch als `/homeassistant/custom_components/dlrg_duelmen` erscheinen. Gemeint ist der
Konfigurationsordner, in dem eure `configuration.yaml` liegt.

Home Assistant neu starten und den Browser beziehungsweise die Companion-App neu laden.
Die vorhandenen Profile bleiben eingerichtet. Die Seitenleiste zeigt **Beta 0.4**.
Zunächst läuft alles weiter im **Python-Betrieb**.

Falls die Seitenleiste fehlt: Ein bestehendes Alarmstatistik- oder Terminprofil über
Geräte & Dienste konfigurieren und dessen Seitenleistenanzeige aktivieren. Alternativ
ein entsprechendes Profil hinzufügen. Eine zusätzliche Alarmquelle ist dafür nicht nötig.

Das Paket wurde nicht automatisch auf GitHub veröffentlicht. Die Installation aus
dieser ZIP erfolgt daher zunächst manuell; die alte README beschreibt zusätzlich die
bisherige Repository-Installation.

## 2. Rust-App auf Home Assistant OS installieren

Im Home-Assistant-App-Store unter Repositories kann das folgende Repository
mit Branch-Angabe hinzugefügt werden:
`https://github.com/JPprogramming05/DLRG-Duelmen-Integrationen#beta-0.4`.
Anschließend die App **DLRG Dülmen Beta 0.4** installieren.

Alternativ ist die lokale Installation möglich:

1. Den vollständigen Ordner `dlrg_duelmen_beta` aus dem Paket nach
   `/addons/dlrg_duelmen_beta` kopieren, beispielsweise über eine App mit Zugriff auf
   lokale Apps oder über die entsprechende Samba-Freigabe. Dieser Ordner gehört
   **nicht** nach `/config/addons`.
2. Unter Einstellungen → Apps den App-Store öffnen und neu laden.
3. Unter den lokalen Apps **DLRG Dülmen Beta 0.4** installieren.
   Der erste lokale Rust-Build braucht auf einem Raspberry Pi einige Minuten und
   Internetzugang für Rust-Pakete und Container-Basisimages. Unterstützt sind amd64
   und aarch64. Ein vorgebautes Registry-Image ist in dieser ZIP nicht enthalten.
4. In der DLRG-Seitenleiste **Beta-Einstellungen → Schlüssel erzeugen** wählen.
5. Den erzeugten Schlüssel in der Rust-App unter Konfiguration → `token` eintragen,
   speichern und die App starten. Die Schlüssel müssen identisch sein.
6. In der DLRG-Seitenleiste als Adresse
   `http://local-dlrg-duelmen-beta:8099` und denselben Schlüssel eintragen.
   Bei Installation aus einem App-Repository hat die App einen anderen Hostnamen;
   den tatsächlichen Namen auf ihrer Infoseite übernehmen.
7. **Rust verbinden** wählen. Die Integration prüft Verbindung, Schlüssel und
   Protokoll, bevor sie die Einstellung speichert.

Die Profile wechseln bei ihrer nächsten Aktualisierung. Ohne neue Anbietermeldung
spätestens ungefähr nach fünf Sekunden am Alarmdisplay beziehungsweise nach
30 Sekunden an der Statistik. Erster Verbindungsfehler: maximal zwei Sekunden
Wartezeit; weitere Versuche werden für 15 Sekunden ausgesetzt. Python verarbeitet
in der Zwischenzeit weiter. Der Anbieterabruf bleibt bei seinen bisherigen Intervallen.

Die App braucht weder den HA-Konfigurationsordner noch Supervisor- oder
Home-Assistant-API-Rechte. Kein Host-Port muss veröffentlicht werden. Der verwendete
HTTP-Bearer-Schlüssel ist für das interne App-Netz vorgesehen. Für einen Dienst auf
einem anderen Rechner HTTPS über einen Reverse-Proxy verwenden.

## Samsung MDC: Displayfunktionen erkennen (0.4.0b2)

Der Rust-Dienst wurde hierfür nicht geändert; seine App-Version bleibt 0.4.0b1.

Den Flip einschalten und mehrere Abfrageintervalle abwarten. Die Integration liest zusätzliche Befehle gestaffelt aus, ohne die Einstellungen zu ändern. Neue Entitäten werden erst bei einer gültigen Antwort angelegt. Unter Diagnose zeigen „Bestätigte MDC-Befehle“ und der Diagnoseexport die unterstützten, abgelehnten und noch ungeklärten Befehle. Mit „MDC-Funktionen erneut erkennen“ können frühere Fehler erneut geprüft werden. Der URL-Launcher ändert nur eine eventuell unterstützte URL-Einstellung, öffnet keine Webseite und garantiert keinen Dashboard-Start. Tastensperre und URL-Launcher sind standardmäßig deaktiviert.

## 3. Prüfen

- In der Seitenleiste steht **Rust verbunden**.
- Am Alarmdisplay- und Statistiksensor heißt das Attribut `backend_engine` nach
  der nächsten Aktualisierung `rust`. Es zeigt den Verarbeitungsweg dieses Standes.
- Alte Jahreszahlen, Probenfilter und CSV-Ausgabe mit 0.3.2 vergleichen.
- Die Rust-App stoppen. Die Anzeige wechselt bei der nächsten Auswertung auf
  **Python übernimmt**; bekannte offene Alarme bleiben abhängig vom Quellenstatus
  sichtbar. Das Stoppen des Dienstes ist selbst kein neuer Alarm und keine Entwarnung.
- App wieder starten. Nach Ablauf der Wiederholpause verwendet die nächste Auswertung
  wieder Rust, ohne bereits bekannte Alarme erneut als neu zu melden.

Die Verbindungsanzeige bewertet den Rust-Dienst. Den Zustand der Alarmanbieter
zeigen weiterhin die Quellenanzeigen. Keine Probe über einen echten Anbieter
auslösen, nur um den Dienstwechsel zu prüfen.

## Zurück zu 0.3.2

**Nur den Rust-Anteil abschalten:** In den Beta-Einstellungen **Python-Betrieb**
wählen. Das geht auch bei ausgefallener App und ohne Neustart. Die nächste
Profilaktualisierung verwendet wieder Python.

**Vollständig zurück:**

1. Rust-App stoppen und ihren automatischen Start ausschalten.
2. Home Assistant stoppen.
3. Den Beta-Codeordner `custom_components/dlrg_duelmen` vollständig durch den
   gleichnamigen Ordner aus dem Rückkehrpaket ersetzen. Nicht nur einzelne Dateien
   darüberkopieren. Die Integration in Geräte & Dienste **nicht löschen**.
4. Home Assistant starten und Browser/Companion-App neu laden.

Bestehende Profile, Anbieterzugänge, Entitätskennungen und Archive werden weiterbenutzt.
Die zusätzliche Datei `.storage/dlrg_duelmen_beta_backend` wird von 0.3.2 ignoriert.
Sie kann liegen bleiben. Falls ihr die Beta später erneut installiert, verwendet sie
die zuletzt gespeicherte Beta-Einstellung; für einen ausgeschalteten Start vorher
**Python-Betrieb** wählen. Zum Wiederherstellen eines exakten Datenstands das
vollständige Backup aus der Vorbereitung verwenden.

## Entwicklung und eigener Container

```sh
npm ci --ignore-scripts
npm run check
npm run build
npm test
cargo build --manifest-path dlrg_duelmen_beta/Cargo.toml --locked
cargo test --manifest-path dlrg_duelmen_beta/Cargo.toml --locked
pytest -q
```

Rust ist als App oder eigenständig lauffähig. Eigenständiger Start:

```sh
export DLRG_BACKEND_TOKEN="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
export DLRG_BACKEND_BIND=127.0.0.1:8099
cargo run --manifest-path dlrg_duelmen_beta/Cargo.toml --locked
```

Die konfigurierte Adresse muss aus dem HA-Core-Container erreichbar sein. Dessen
`localhost` ist nicht der Container des Rust-Dienstes. Der Schlüssel wird im privaten
HA-Store gespeichert und nie in Statusantworten oder Diagnoseexporten ausgegeben.

Technische Grundlage: [HA-App-Konfiguration](https://contributors.home-assistant.io/apps/reference/configuration/)
und [App-Hostnamen und lokale Builds](https://contributors.home-assistant.io/apps/how-apps-work/).
