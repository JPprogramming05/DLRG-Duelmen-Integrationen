# Amtliche Warnungen (NINA)

### Einrichtung

1. **Integration hinzufügen → DLRG Dülmen Integration → Amtliche Warnungen (NINA)** wählen.
2. Einen Ortsnamen suchen, beispielsweise **Dülmen**. Mindestens zwei Zeichen eingeben. Bei zu vielen Treffern den Namen genauer angeben.
3. Den Ort aus der Trefferliste auswählen.
4. Mindestwarnstufe, Kategorien und Sortierung einstellen. Die Standardeinstellung berücksichtigt **alle Warnstufen und Kategorien** und sortiert die höchste Warnstufe nach oben.
5. Speichern. Es ist kein API-Schlüssel und keine separate NINA-Konfiguration notwendig.

**Räumliche Auflösung:** Das amtliche Verzeichnis ordnet den Ort dem zugehörigen Kreis bzw. der kreisfreien Stadt zu. Die BBK-Dashboard-Schnittstelle stellt die Übersicht auf dieser Ebene bereit. Für Dülmen werden damit Meldungen des Warngebiets Kreis Coesfeld abgerufen. Die Auswahl ist kein punktgenauer Standort- oder Umkreisfilter. Welche Teilgebiete eine Meldung tatsächlich betrifft, steht im Attribut `areas` der jeweiligen Warnung. Zwei Orte desselben Warnkreises benötigen keinen zweiten Eintrag.

Der Abruf erfolgt alle **120 Sekunden**, nicht per Push. Eine Aktualisieren-Schaltfläche steht für manuelle Abfragen zur Verfügung. Benötigt werden ausgehende HTTPS-Verbindungen zu `warnung.bund.de` und bei der Einrichtung zum amtlichen Ortsverzeichnis von Destatis/XRepository.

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


[Zurück zur README](../README.md)

