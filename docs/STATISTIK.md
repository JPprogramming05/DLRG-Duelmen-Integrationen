# Alarmstatistik

## Einrichten

Version 0.3.1 oder neuer installieren und Home Assistant neu starten. Danach unter **Geräte & Dienste → Integration hinzufügen → DLRG Dülmen Integration → Alarmstatistik** einen Namen und mindestens eine bereits eingerichtete GroupAlarm-/DIVERA-Quelle auswählen.

Die folgenden Optionen sind bei der Einrichtung und später über **Konfigurieren** verfügbar:

- **Probealarme ausschließen:** aktiviert bedeutet, erkannte Probealarme werden nicht gezählt. Voreinstellung: aktiviert.
- **Probealarm-Stichwörter:** Begriffe mit Komma oder Zeilenumbruch trennen. Die Prüfung erfolgt im Stichwort/Alarmtitel, nicht im Meldungstext, und unterscheidet keine Groß-/Kleinschreibung. „Übung“ kann ergänzt werden. „Probe“ erfasst nicht automatisch „Probenentnahme“; bekannte Zusammensetzungen wie „Probealarm“ werden ausdrücklich eingetragen.
- **Stichwort-Zuordnungen:** Je Zeile `Kategorie = Stichwort, Stichwort`. Die erste passende Kategorie gewinnt. Ohne Treffer gilt „Sonstiges“. In der DLRG-Oberfläche gibt es dafür einen Tabelleneditor.
- **Seitenleiste anzeigen:** aktiviert den Eintrag DLRG Dülmen. Er bleibt sichtbar, solange mindestens ein geladenes Statistik- oder Terminprofil diese Option aktiviert hat.

## Zeitraum und dauerhafte Speicherung

Jahresgrenzen richten sich nach der in Home Assistant eingestellten Zeitzone. Jedes Jahr umfasst den 01.01. bis 31.12. einschließlich. Ein UTC-Zeitpunkt am 31.12. kann deshalb in Deutschland bereits zum folgenden Kalenderjahr gehören.

Das private Archiv liegt unter `.storage/dlrg_duelmen.statistics.<Konfigurationseintrags-ID>` innerhalb der HA-Konfiguration. Es gehört zur Konfiguration und muss mit dieser gesichert werden. Die Integration hat keinen automatischen Löschlauf, keine rollierende Aufbewahrungsfrist und keine Anbindung an die Bereinigung des Recorders. Ein Jahreswechsel entfernt keine Daten.

Auch beim Entladen oder Entfernen eines Statistikprofils bleibt dessen Archivdatei erhalten. Ein neu angelegtes Profil besitzt eine neue Eintrags-ID und ein eigenes Archiv; es übernimmt die alte Datei nicht automatisch. Zum Wiederherstellen eines Profils die ursprüngliche Konfiguration samt Archiv aus einer Sicherung wiederherstellen. Der CSV-Export ist eine Auswertung, keine vollständige Wiederherstellungsdatei.

Es werden technische Anbieter-/Alarmkennungen zur Wiedererkennung, Zeitpunkt, Anbieter, feste Kategorie und erkannte Probealarm-Begriffe gespeichert. Meldungstexte, Adressen, Koordinaten und Personenlisten werden nicht ins Statistikarchiv übernommen. Eine Kategorie ist ein selbst gewähltes Label; dafür keine personenbezogenen Angaben verwenden.

Schreibvorgänge erfolgen vor der Veröffentlichung neuer Zähler. Bei einem Schreibfehler wird erneut gespeichert; beschädigte Archivstrukturen werden nicht absichtlich mit einem leeren Archiv überschrieben.

## Was rückwirkend übernommen wird

Die Statistik liest die Daten der bereits geladenen Anbieter-Koordinatoren, einschließlich geschlossener Alarme. Sie erzeugt keine eigenen externen API-Abfragen. Beim ersten Start und bei folgenden Änderungen werden daraus fehlende Einträge ergänzt; ein Anbieter-/Organisations-/Alarm-ID-Schlüssel verhindert Doppelzählungen.

**Das ist kein vollständiger Abruf aller historischen API-Seiten.** GroupAlarm lädt derzeit die jüngsten zehn Alarmierungen je ausgewählter Organisation. DIVERA stellt den vom `pull/all`-Endpunkt gelieferten Bestand bereit. Bereits archivierte, gelöschte oder im Abruffenster fehlende Alarme können auf diesem Weg nicht rekonstruiert werden. Datenlücken während eines Ausfalls werden nur geschlossen, soweit die Quelle die betroffenen Alarme anschließend noch liefert.

Darum weist jede Jahresauswertung auf einen möglicherweise unvollständigen API-Bestand hin. Das älteste verfügbare Datum beweist keine lückenlose Erfassung. Leere Monate bedeuten keine gespeicherten Alarmierungen, nicht den Nachweis, dass dort keine Einsätze stattgefunden haben. Alarme ohne brauchbaren ursprünglichen Zeitpunkt werden nicht einem erfundenen Datum zugeordnet.

Mehrere DIVERA-Nutzeransichten desselben Alarms derselben Einheit zählen einmal. GroupAlarm und DIVERA behalten getrennte Identitäten. Die Gesamtzahl heißt **Alarmierungen**, nicht Einsätze.

## Probenfilter und Kategorien

Probealarme werden im Archiv gekennzeichnet und bei aktiviertem Haken aus den Zählern und dem Export ausgeblendet. Das Umschalten des Hakens wirkt auch auf frühere Jahresauswertungen. Die Alarmanzeige, Rückmeldungen und Geräteauslöser werden davon nicht unterdrückt.

Neue Stichwort- oder Kategorie-Regeln können bereits gespeicherte Alarme neu zuordnen, wenn deren ursprünglicher Titel erneut von der Quelle geliefert wird. Roh-Stichwörter werden nicht dauerhaft archiviert; bei inzwischen nicht mehr verfügbaren Alarmen bleibt die frühere Kennzeichnung erhalten. Kategorien und Probealarm-Erkennung sind konfigurierbare Zuordnungen, keine amtliche Bewertung.

## Karte, Sensoren und Export

Im Dashboard **Karte hinzufügen → DLRG Alarmstatistik** und das gewünschte Profil wählen. In der Karte das Kalenderjahr und die Auswertung auswählen. Unterstützt sind Monate, Wochentage, Uhrzeiten und Kategorien. Der CSV-Export enthält je Datum, Anbieter und Kategorie die gezählte Anzahl und berücksichtigt den Probenfilter. Er enthält keine einzelnen Alarmkennungen oder Meldungstexte.

Native Sensoren: **Alarmierungen heute**, **Alarmierungen im Monat**, **Alarmierungen im Jahr**. Der Jahressensor enthält außerdem aggregierte Attribute mit `statistics: true`. Die Diagramme verwenden dasselbe Archiv wie die Sensoren.

Die JavaScript-Modul-Ressource wird automatisch eingerichtet:

```text
/dlrg_duelmen/workspace/dlrg-workspace.js?v=0.3.1
```

Die Seitenleiste ist optional. In der DLRG-Oberfläche können berechtigte Nutzer die freigegebenen Profile ansehen und exportieren. Nur Administratoren dürfen Einstellungen ändern oder eine Aktualisierung anfordern. Berechtigungen werden im Backend geprüft.
