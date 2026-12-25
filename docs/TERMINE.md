# Terminkarte und Kalenderquellen

Die Terminanzeige ist ein Leser für eure bestehende Planung. Termine, Lernziele, Anmeldungen und Teilnehmer bleiben im ISC beziehungsweise im ausgewählten Kalender. Es gibt keine eigene Terminbearbeitung oder Ausbildungsverwaltung.

## Quelle auswählen

Unter **Geräte & Dienste → Integration hinzufügen → DLRG Dülmen Integration → Terminanzeige / JET** wählen:

- **Vorhandener HA-Kalender:** Eine bereits eingerichtete `calendar`-Entität auswählen. Die Integration fragt mit der nativen Kalender-Aktion Ereignisse für die nächsten 365 Tage ab. Sie verwendet nicht nur das einzelne Ereignis aus dem Kalenderzustand.
- **iCal-Kalenderlink:** Die Abonnement-Adresse einfügen. `webcal://` wird auf HTTPS umgesetzt. HTTP und HTTPS werden unterstützt; Zertifikate werden geprüft. Der Link wird wie ein Geheimnis behandelt und beim Bearbeiten nicht als gespeicherter Formularwert ausgegeben. Ein leer gelassenes Änderungsfeld behält den bisherigen Link.

Einen Anzeigenamen vergeben, den **Titelfilter** einstellen und bei Bedarf die Seitenleiste aktivieren. Voreinstellung für den Filter ist „JET“. Ein leerer Filter zeigt alle Termine. Mehrere Begriffe können mit Komma oder Zeilenumbruch getrennt werden; ein Treffer genügt. Die Prüfung erfolgt auf ganze Begriffe, ohne Groß-/Kleinschreibung. „Projekt“ trifft daher nicht allein wegen der Buchstabenfolge auf „JET“ zu.

## ISC-Wachplan

Unter **Eigene Dienste → persönlichen iCal-Kalenderlink erstellen** gibt es einen persönlichen Export. Dieser umfasst die eigenen eingetragenen Dienste. Für eine gemeinsame JET-Anzeige muss die Quelle alle gewünschten Termine enthalten; ein persönlicher Kalender eines einzelnen Teilnehmers reicht dafür nicht automatisch aus.

Die Kalenderfunktion ist in dieser [DLRG-Anleitung zum Wachplan](https://spaichingen-aldingen.dlrg.de/assetService/g1895/a707735/Erkl%25C3%25A4rung%2520der%2520Wachplan%2520App.pdf) beschrieben. Die Integration benötigt keinen gespeicherten ISC-Benutzernamen oder ein ISC-Passwort. Private Abonnement-Links nicht öffentlich teilen.

## Darstellung

Die Karte **DLRG Nächster Termin** im Dashboard hinzufügen und das Terminprofil auswählen. Sie zeigt Titel, Datum, Uhrzeit, Ort und Tagesabstand. Bei einem laufenden Termin steht „Läuft gerade“. Die Beschreibung ist optional aufklappbar. Zeiten werden in der HA-Zeitzone angezeigt.

Die Karte berücksichtigt ganztägige Termine sowie Wiederholungen und Ausnahmen aus iCalendar. Abgesagte Termine werden ausgelassen. Nach dem Ende eines Termins wird beim nächsten lokalen Abgleich das nächste passende Ereignis ausgewählt. Änderungen an der externen Quelle werden spätestens beim nächsten erfolgreichen Abruf übernommen.

Externe Kalenderdaten werden alle fünf Minuten gelesen. Dazwischen wird jede Minute lokal der nächste passende Termin bestimmt. Der Vorschauhorizont umfasst 365 Tage. Ein fehlender passender Termin in einem erreichbaren Kalender wird ausdrücklich als leerer Zeitraum angezeigt. Ein Abruffehler gilt dagegen als unklarer Stand; vorhandene Daten bleiben als möglicherweise veraltet erkennbar.

Der Feed ist auf 2 MiB begrenzt, um übergroße Antworten abzuweisen. Das iCalendar-Format einschließlich Zeitzonen und Wiederholungen wird mit der auch vom HA-Kalender verwendeten Bibliothek `ical` verarbeitet.

## Entität und Automationen

Das Profil liefert einen Zeitstempelsensor **Nächster Termin** mit `appointment_tracker: true`, `next_event`, `last_sync` und `source_available`. `next_event` enthält Titel, Beginn, Ende, Ganztagskennzeichen, Ort und Beschreibung. Bei einem Ausfall wird der Sensor nicht verfügbar; die Karte weist auf den unsicheren Stand hin.

Der Sensor und die bereits vorhandenen HA-Kalender lassen sich in normalen Automationen verwenden. Beispielsweise kann vor dem nächsten JET-Termin eine Schulungsraumansicht vorbereitet werden. Die Integration ändert dafür keine ISC-Daten und benötigt keinen zusätzlichen Seitenleistenpunkt, wenn nur die Karte verwendet wird.

Die Karte und die optionale DLRG-Oberfläche werden über dasselbe JavaScript-Modul geladen:

```text
/dlrg_duelmen/workspace/dlrg-workspace.js?v=0.3.1
```
