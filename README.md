<p align="center"><img src="custom_components/dlrg_duelmen/assets/dlrg-duelmen-logo.png" width="600" alt="DLRG Dülmen e.V."></p>

# DLRG Dülmen Integrationen

## Version 0.2.2

Eine Home-Assistant-Integration für **Samsung Flip / Samsung MDC** und **amtliche Warnungen (NINA / BBK)**. Beide Funktionen werden unter **Einstellungen → Geräte & Dienste → Integration hinzufügen → DLRG Dülmen Integration** eingerichtet. Ein eigener Seitenleisten-Tab wird nicht angelegt.

Repository: https://github.com/JPprogramming05/DLRG-Duelmen-Integrationen

Voraussetzung: **Home Assistant 2026.11 oder neuer**. Die technische Domain und der Installationsordner heißen ab dieser Version **`dlrg_duelmen`**. Die Durchsagen-Funktion der Versionen 0.2.0/0.2.1 ist vorerst entfernt.

## Installation und Aktualisierung

1. Das Repository im Marketplace als benutzerdefiniertes Repository vom Typ **Integration** hinzufügen.
2. Release **0.2.2** installieren, Home Assistant neu starten und die Browserseite vollständig neu laden.
3. Unter **Geräte & Dienste → Integration hinzufügen → DLRG Dülmen Integration** die gewünschte Funktion auswählen.

Bei manueller Installation den Ordner `custom_components/dlrg_duelmen` nach `/config/custom_components/dlrg_duelmen` kopieren. Das Repository ist kein Add-on.

### Umstieg von samsungtv_mdc

Der Domainwechsel benötigt einen bewussten Umstieg. Vorher ein Home-Assistant-Backup anlegen. Alte Display-Einträge **vor der Übernahme nicht löschen**.

1. Version 0.2.2 installieren und Home Assistant neu starten. Die neuen Dateien müssen unter `/config/custom_components/dlrg_duelmen/` liegen.
2. In **Integration hinzufügen → DLRG Dülmen Integration** erscheint bei vorhandenen alten Display-Einträgen zusätzlich **Bestehendes Display übernehmen**.
3. Das alte Display auswählen. Verbindungseinstellungen und Optionen werden übernommen. Registrierte Entitäts-IDs, benutzerdefinierte Namen, Symbole und Gerätekennungen bleiben erhalten. Erst nach der Registry-Übernahme wird der alte Konfigurationseintrag entfernt. Das Display darf für die Übernahme ausgeschaltet sein; seine Netzwerkverbindung wird anschließend regulär erneut versucht.
4. Für weitere alte Displays wiederholen. Existiert kein alter Display-Eintrag, **Samsung Flip** wählen und neu einrichten.
5. Eigene Aktionen von `samsungtv_mdc.set_ticker` auf **`dlrg_duelmen.set_ticker`** ändern. Automationen mit übernommenen Entitäts-IDs können diese weiterverwenden. Explizit gespeicherte alte Konfigurationseintrags-IDs müssen auf den neuen Eintrag zeigen.
6. Falls die frühere Installation noch einen Ordner `/config/custom_components/samsungtv_mdc/` hinterlassen hat, diesen nach erfolgreicher Übernahme aller Displays entfernen und erneut neu starten. Die neue Version benötigt ihn nicht.

Alte Durchsageneinträge werden beim ersten Einrichten einer Funktion der neuen Integration entfernt. Automatisch verwaltete Ressourcen der alten Durchsagenkarte werden aus den Dashboard-Ressourcen entfernt. Bereits platzierte Karten bitte selbst aus den betreffenden Dashboards löschen. Bei YAML-verwalteten Ressourcen muss auch deren alter Karteneintrag selbst entfernt werden; die Integration schreibt keine YAML-Dateien um. Die gespeicherten Ansageprofile unter `.storage` werden als Sicherung beibehalten, aber nicht mehr geladen oder ausgeführt.

## Amtliche Warnungen (NINA)

### Einrichtung

1. **Integration hinzufügen → DLRG Dülmen Integration → Amtliche Warnungen (NINA)** wählen.
2. Einen Ortsnamen suchen, beispielsweise **Dülmen**. Mindestens zwei Zeichen eingeben. Bei zu vielen Treffern den Namen genauer angeben.
3. Den Ort aus der Trefferliste auswählen.
4. Mindestwarnstufe, Kategorien und Sortierung einstellen. Die Standardeinstellung berücksichtigt **alle Warnstufen und Kategorien** und sortiert die höchste Warnstufe nach oben.
5. Speichern. Es ist kein API-Schlüssel und keine separate NINA-Konfiguration notwendig.

**Räumliche Auflösung:** Das amtliche Verzeichnis ordnet den Ort dem zugehörigen Kreis bzw. der kreisfreien Stadt zu. Die BBK-Dashboard-Schnittstelle stellt die Übersicht auf dieser Ebene bereit. Für Dülmen werden damit Meldungen des Warngebiets Kreis Coesfeld abgerufen. Die Auswahl ist kein punktgenauer Standort- oder Umkreisfilter. Welche Teilgebiete eine Meldung tatsächlich betrifft, steht im Attribut `areas` der jeweiligen Warnung. Zwei Orte desselben Warnkreises benötigen keinen zweiten Eintrag.

Der Abruf erfolgt alle **fünf Minuten**, nicht per Push. Eine Aktualisieren-Schaltfläche steht für manuelle Abfragen zur Verfügung. Benötigt werden ausgehende HTTPS-Verbindungen zu `warnung.bund.de` und bei der Einrichtung zum amtlichen Ortsverzeichnis von Destatis/XRepository.

### Filter und Sortierung

- **Mindestwarnstufe:** Alle, gering oder höher, mäßig oder höher, schwer oder höher, nur extrem. Meldungen mit unbekannter Warnstufe erscheinen bei „Alle Warnstufen“.
- **Kategorien:** Optionale CAP-Kategorien, beispielsweise Wetter, Feuer, Gesundheit, Verkehr oder Infrastruktur. Leer bedeutet alle Kategorien. Ein Kategorienfilter kann Meldungen ausschließen; nicht jede Meldung ist so detailliert kategorisiert, wie ihr Titel vermuten lässt.
- **Sortierung:** Warnstufe zuerst oder neueste zuerst. Bei gleicher Priorität wird nach Sendezeit und Kennung stabil sortiert.

Filter und Sortierung unter **Konfigurieren** ändern. Für einen anderen Ort **Neu konfigurieren** verwenden. Mehrere unterschiedliche Warnkreise lassen sich als getrennte Einträge anlegen.

### Entitäten

| Entität | Inhalt |
| --- | --- |
| Binärsensor „Amtliche Warnung“ | Aktiv, sobald mindestens eine passende Warnung vorliegt |
| Sensor „Anzahl Warnungen“ | Anzahl der nach den eingestellten Filtern aktiven Meldungen |
| Sensor „Erste Warnung“ | Überschrift der ersten Meldung nach der eingestellten Sortierung |
| Sensor „Höchste Warnstufe“ | Höchste Warnstufe aller passenden Meldungen, unabhängig von der Sortierung |
| Button „Warnungen aktualisieren“ | Manuelle Aktualisierung |

Der Binärsensor enthält `location`, `region_code` und die Liste `warnings`. Jede Meldung enthält `id`, `headline`, `severity`, `categories`, `description`, `instruction`, `sender`, `areas`, `sent`, `start`, `expires`, `url`, `message_type` und `references`. Beschreibungen und Handlungsanweisungen können das von der Quelle gelieferte HTML enthalten.

Ein Abfragefehler führt zu **nicht verfügbaren** Entitäten. Er bedeutet nicht „keine Warnung“. Bestehende Daten werden bei einer fehlgeschlagenen oder unvollständigen Abfrage nicht als erfolgreich geleerte Meldungsliste behandelt.

### Automationen ohne YAML

Im Automationseditor **Auslöser hinzufügen → Gerät** wählen und das eingerichtete **NINA-Ortsgerät** auswählen. Verfügbar sind:

- **Neue amtliche Warnung**: Eine zusätzliche passende Meldung ist seit der letzten erfolgreichen Abfrage hinzugekommen. Das funktioniert auch, wenn der Warn-Binärsensor bereits aktiv ist.
- **Amtliche Warnung aktualisiert**: Inhalt einer bekannten Meldung hat sich geändert oder eine CAP-Aktualisierung verweist auf eine zuvor bekannte Meldung.
- **Keine passende Warnung mehr**: Nach einer erfolgreichen Abfrage ist die zuvor nicht leere, gefilterte Meldungsliste leer. Das kann auch durch Ablauf oder Rücknahme geschehen. Es ist kein Nachweis einer ausdrücklich versendeten Entwarnung.

Beim ersten erfolgreichen Abruf nach dem Start werden vorhandene Warnungen angezeigt, aber **nicht nachträglich als neue Ereignisse ausgelöst**. Wiederholte identische Abfragen erzeugen keine weiteren Auslöser. CAP-Test-/Übungsmeldungen werden nicht als reale Warnungen verwendet. Nach einer zwischenzeitlich fehlgeschlagenen Abfrage werden Änderungen gegenüber dem letzten erfolgreichen Stand ausgewertet.

### Ereignisse und Textvorlagen

Zusätzlich wird das Ereignis **`dlrg_duelmen_warning`** veröffentlicht. Es enthält `type`, `device_id`, `config_entry_id`, `location`, `region_code` und `warning`. Bei `warnings_cleared` ist `warning` leer (`null`). Geräteauslöser stellen die Ereignisdaten ebenfalls unter `trigger.event.data` bereit.

Beispiel für eine Home-Assistant-Benachrichtigung bei neuen Warnungen aller eingerichteten Warngebiete:

```yaml
alias: Amtliche Warnung anzeigen
triggers:
  - trigger: event
    event_type: dlrg_duelmen_warning
    event_data:
      type: new_warning
actions:
  - action: persistent_notification.create
    data:
      title: "{{ trigger.event.data.location }}: {{ trigger.event.data.warning.headline }}"
      message: "{{ trigger.event.data.warning.description }}"
```

Für ein bestimmtes Warngebiet den Geräteauslöser des zugehörigen NINA-Geräts verwenden. Wer lediglich „mindestens eine Warnung aktiv“ benötigt, kann einen normalen Zustandsauslöser des Binärsensors nutzen.

## Samsung Flip

Unter **DLRG Dülmen Integration → Samsung Flip** ein eingeschaltetes Display hinzufügen. IP/Hostname, MDC-ID und Port angeben. Die MDC-ID ist ein Pflichtfeld für ganze Zahlen von **0 bis 254**, ohne vorausgewählten Wert. Standardport: **1515/TCP**. Eine PIN nur bei TLS-gesichertem MDC eintragen.

Display zur Ersteinrichtung einschalten und MDC über TCP aktivieren. IP, Port, MDC-ID und Zugriff zwischen Home Assistant und Display müssen stimmen. Ein Ping oder offener Port allein beweist keine gültige MDC-Verbindung.

| Entität / Aktion | Funktion |
| --- | --- |
| Media Player | Bestätigter Ein/Aus-Status, Ein/Aus, Lautstärke, Stummschaltung, Eingang |
| Displayzustand / Binärsensor | Aus, Startet oder Ein |
| Status aktualisieren | Manuelle Statusabfrage |
| Hintergrundbeleuchtung / Farbtemperatur | Optionale, standardmäßig deaktivierte Entitäten; modellabhängig |
| Laufschrift / `dlrg_duelmen.set_ticker` | Optional, nur bei Unterstützung durch das Display |

Abfrageintervall unter **Konfigurieren**: 15–900 Sekunden. Verbindungsdaten unter **Neu konfigurieren**. Eine PIN wird nicht vorausgefüllt: weglassen behält sie; ausdrücklich ein leeres PIN-Feld absenden deaktiviert TLS.

Bei Verbindungsverlust werden Entitäten nicht verfügbar. Einschalten über MDC benötigt erreichbare Netzwerksteuerung im Standby. Wake-on-LAN, eine Browser-Startseite und Bildschirmübertragung sind keine Funktionen dieser Erweiterung. Die Fehlerbehebung für das Schließen nie geöffneter MDC-Verbindungen bleibt enthalten.

## Ordner und Logos

Die Installation liegt unter **`/config/custom_components/dlrg_duelmen/`**. `brand/` enthält die DLRG-Logos, `translations/` die deutschen und englischen Beschriftungen, `assets/` das DLRG-Banner und das aufbewahrte ursprüngliche Flip-Symbol. Die Logos bleiben erhalten. Es gibt keine Durchsagenkarte, Gong-Dateien oder Audio-Endpunkte mehr.

## Entwicklung und Prüfumfang

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install uv
.venv/bin/uv pip install --override tests/constraints.txt -r requirements_test.txt
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
```

Das Testsystem verwendet Home Assistant 2026.2.3 / Python 3.13 und einen testweisen HTTP-Client-Override für die zu HA 2026.11+ passende pynina-Version. Der unterstützte Produktstand beginnt mit Home Assistant 2026.11. Die Tests prüfen native Konfigurationsabläufe, Übersetzungen, Entitäten und Geräteauslöser, simulierte BBK-HTTP-Antworten, CAP-Rücknahmen und Aktualisierungen, Filter, Fehlerbehandlung, Domain-Migration und die bestehende MDC-Steuerung. Sie ersetzen keinen Live-Test der BBK-Erreichbarkeit, eurer Firewall oder eurer Displays. GitHub veröffentlicht die Manifestversion erst nach erfolgreichen Tests und Hassfest.

Grundlage der Display-Steuerung: [gethnet/ha-samsungtv-mdc](https://github.com/gethnet/ha-samsungtv-mdc), MIT-Lizenz. Der ursprüngliche Copyright-Vermerk bleibt in `LICENSE` erhalten.

Technische Quellen: [Home Assistants NINA-Anbindung](https://www.home-assistant.io/integrations/nina/), [pynina](https://gitlab.com/DeerMaximum/pynina), [Dokumentation der BBK-Endpunkte durch bundesAPI](https://github.com/bundesAPI/nina-api), [Entity-Registry und Migration](https://contributors.home-assistant.io/core/integrations/entity-registry/).
