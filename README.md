<p align="center"><img src="custom_components/dlrg_duelmen/assets/dlrg-duelmen-logo.png" width="600" alt="DLRG Dülmen e.V."></p>

# DLRG Dülmen Integrationen

Eine gebündelte Marketplace Integration für den Betrieb des HomeAssistants der Hauptwache der DLRG Dülmen.

Derzeit eingepflegte Funktionen:

- Samsung MSC Steuerung (Bspw. Samsung Flip Displays)
- Nina Warn abfragen inkl. Orts- / Kreiskennung
- GroupAlarm mit Alarmdetails, Rückmeldungen und Terminen
- DIVERA 24/7 mit Alarmdetails, Status- und Fahrzeugfunktionen
- Gemeinsames Alarmdisplay für GroupAlarm und DIVERA als Dashboard-Karte
- Gemeinsame Alarm-Auslöser für Automationen
- Dauerhafte Jahresstatistik mit Probenfilter und CSV-Export
- Terminkarte für JET und andere Termine aus vorhandenen Kalendern
- Optionale DLRG-Oberfläche in der Seitenleiste

**Hinweis:** Das ist ein Community-Projekt und keine offizielle Integration von Samsung, dem BBK, GroupAlarm, DIVERA oder Home Assistant. Die Nutzung erfolgt auf eigene Verantwortung. Die Ampel ist unsere vereinfachte Darstellung der Warnstufen, keine offizielle BBK-Anzeige. Bei einer Warnung gelten die Angaben und Handlungsempfehlungen der herausgebenden Stelle. Das Alarmdisplay ergänzt die reguläre Alarmierung und ersetzt sie nicht.

Version **0.4.0b2** · Home Assistant **2026.11 oder neuer**

## Beta 0.4

Die neue Seitenleiste ist in TypeScript/Lit geschrieben. Ein optionaler Rust-Dienst übernimmt die gemeinsame Alarmverarbeitung, Statistik und CSV-Ausgabe. Anbieteranbindungen, NINA, Kalender und Samsung MDC bleiben in dieser Beta in Python. Bestehende Dashboard-Karten bleiben kompatibel.

Installation und Rückwechsel: [BETA_0.4.md](BETA_0.4.md). Der Rust-Dienst wird separat als lokale HA-App installiert. Ohne ihn läuft die Integration weiterhin über Python. **Diese Beta ist noch nicht auf eurer Wache erprobt.**

## Installation

1. In Home Assistant **Einstellungen → Marketplace → Aus Link hinzufügen** öffnen.
2. Diesen Repository-Link einfügen und als **Integration** installieren:
   ```text
   https://github.com/JPprogramming05/DLRG-Duelmen-Integrationen
   ```
3. Home Assistant neu starten und die Browserseite neu laden.
4. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen → DLRG Dülmen Integration** die gewünschte Funktion auswählen.

## Funktionen

### DLRG-Oberfläche

Bei der Einrichtung einer **Alarmstatistik** oder **Terminanzeige / JET** kann die Seitenleiste **DLRG Dülmen** aktiviert werden. Dort findest du die Übersicht, Jahresstatistiken und Einstellungen. Die Karten lassen sich weiterhin einzeln auf euren Dashboards verwenden.

Administratoren können in der Oberfläche Filter, Kategorien und Anzeigeoptionen ändern. Neue Funktionen und Zugangsdaten werden über Geräte & Dienste eingerichtet. Die Oberfläche bleibt sichtbar, solange mindestens ein geladenes Profil den Seitenleisteneintrag aktiviert hat.

![DLRG-Oberfläche mit synthetischen Beispieldaten](docs/workspace.png)

### Alarmstatistik

**Alarmstatistik** auswählen, einen Namen vergeben und die gewünschten GroupAlarm- und DIVERA-Quellen auswählen. Die Checkbox **Probealarme ausschließen** ist zunächst aktiviert. Die Stichwortliste lässt sich anpassen; voreingestellt sind Probe, Probealarm, Probealarme, Funkprobe und Testalarm. Groß- und Kleinschreibung spielen keine Rolle. Ganze Begriffe werden berücksichtigt, damit etwa „Probenentnahme“ nicht als Probealarm zählt.

Jedes Kalenderjahr wird vom **01.01. bis 31.12.** ausgewertet. Alte Jahre bleiben im lokalen Archiv erhalten, ohne automatische Löschung. Verfügbare ältere Alarmierungen aus den geladenen Anbieter-Daten werden anhand ihres ursprünglichen Datums übernommen. Die Schnittstellen liefern keinen garantiert vollständigen historischen Bestand; die Karte weist darauf hin. Ein erneuter Abruf desselben Alarms zählt ihn nicht doppelt.

Probealarme bleiben im Archiv gekennzeichnet. Bei aktiviertem Haken sind sie aus den Kennzahlen ausgeschlossen. Dadurch lässt sich der Haken auch für ältere Jahresauswertungen ändern. Der Filter wirkt ausschließlich auf die Statistik. Die Zuordnung zu Kategorien kannst du ebenfalls konfigurieren.

Die Karte **DLRG Alarmstatistik** zeigt Jahreszahlen, Verteilung nach Monaten, Wochentagen, Uhrzeiten oder Kategorien sowie einen CSV-Export. Sensoren für heute, den aktuellen Monat und das aktuelle Jahr stehen für eigene Automationen bereit. Gezählt werden Alarmierungen je Anbieter; zwei Meldungen aus GroupAlarm und DIVERA sind nicht automatisch ein gemeinsamer Einsatz.

Weitere Angaben zu Archiv, Datengrundlage und Export stehen in [Alarmstatistik](docs/STATISTIK.md).

### Terminanzeige / JET

Die Termine werden weiterhin in eurem bestehenden Kalender beziehungsweise ISC-Wachplan gepflegt. Unter **Terminanzeige / JET** einen vorhandenen HA-Kalender oder einen **iCal-Kalenderlink** auswählen. Der Titelfilter ist mit „JET“ vorbelegt und kann geändert oder geleert werden.

Die Karte **DLRG Nächster Termin** zeigt den nächsten passenden oder gerade laufenden Termin mit Titel, Datum, Uhrzeit, Ort und Tagesabstand. Die Beschreibung lässt sich optional aufklappen. Wiederholungen und ganztägige Termine werden berücksichtigt. Kalenderdaten werden alle fünf Minuten neu gelesen; die Auswahl des nächsten Termins wird jede Minute abgeglichen. Fehler werden als veralteter beziehungsweise unklarer Stand angezeigt.

Beim persönlichen iCal-Link des ISC-Wachplans sind nur die eigenen eingetragenen Dienste enthalten. Für die Wachenanzeige muss die gewählte Quelle deshalb alle gewünschten JET-Termine enthalten. Die Integration liest den Kalender und verändert keine Termine oder Anmeldungen im ISC.

Die Einrichtung ist in [Terminkarte und Kalenderquellen](docs/TERMINE.md) beschrieben.

### GroupAlarm

Unter **GroupAlarm** einen Namen und den persönlichen API-Token eintragen, dann die gewünschten Organisationen auswählen. Pro Organisation gibt es den letzten Alarm mit Stichwort, Meldung, Adresse und weiteren Alarmdetails, einen Aktivstatus sowie Buttons für Zu- und Absage. Termine können bei der Einrichtung optional aktiviert werden.

Die Anbindung übernimmt die Funktionen von [ha-groupalarm-api](https://github.com/GamingonTour1/ha-groupalarm-api). Dazu gehören Rückmeldungen mit Kommentar, die eigene Rückmeldung und der Termin-Kalender. Das normale Abfrageintervall beträgt **30 Sekunden**. Eine zusätzliche Abfrage nach neuen Alarmen läuft standardmäßig alle **3 Sekunden** und lässt sich über **Konfigurieren** ändern oder mit `0` abschalten. API-Limits und die Rechte des verwendeten Kontos gelten weiterhin.

### DIVERA 24/7

Unter **DIVERA 24/7** mit persönlichem API-Key oder den DIVERA-Zugangsdaten anmelden und bei mehreren Einheiten die passende auswählen. Gespeichert werden die benötigten API-Schlüssel, nicht das Login-Passwort. Weitere Nutzer derselben Einheit lassen sich durch erneutes Hinzufügen ergänzen.

Grundlage ist [DiveraControl](https://github.com/moehrem/DiveraControl). Die Anbindung stellt Alarme mit echtem Stichwort aus dem DIVERA-Titel, Meldungstext, Einsatzort, offenen Alarmen und Alarmverlauf bereit. Kalender, Kartenpositionen, Verfügbarkeiten und Fahrzeugstatus bleiben erhalten. Statusauswahl und Aktionen hängen von den DIVERA-Berechtigungen ab. Die zusätzlichen Aktionen befinden sich unter `dlrg_duelmen.divera_*`; Rückmeldungen, Nachrichten oder Alarmänderungen werden nur durch eine ausdrücklich ausgelöste Aktion gesendet.

Ohne offenen Alarm wird standardmäßig alle **60 Sekunden**, bei offenen Alarmen alle **30 Sekunden** abgefragt. Die Intervalle und API-Keys lassen sich über **Konfigurieren** ändern. Die Einrichtung über einen API-Key ist auch ohne gespeicherte Login-Daten möglich.

### Gemeinsames Alarmdisplay

1. GroupAlarm und/oder DIVERA wie oben einrichten.
2. Erneut **Integration hinzufügen → DLRG Dülmen Integration → Alarmdisplay** öffnen.
3. Dem Display einen Namen geben, etwa „Eingang“, und die gewünschten Alarmquellen auswählen.
4. Im Dashboard **Bearbeiten → Karte hinzufügen → DLRG Alarmdisplay** wählen und den **Quellenstatus** dieses Profils auswählen.

![Alarmdisplay mit synthetischen Übungsdaten](docs/alarmdisplay.png)

Die Karte zeigt Stichwort, Meldung, Einsatzort, Quelle und Alarmzeit. Bei mehreren offenen Alarmen kann man zwischen den Meldungen wechseln. Das Alarmdisplay benötigt keinen eigenen Seitenleisteneintrag. Mehrere Display-Profile mit unterschiedlichen Quellen sind möglich.

GroupAlarm und DIVERA liefern dieselben Felder für die Anzeige. Eine bloße Meldung „DIVERA“ wird dadurch durch das tatsächliche Stichwort ersetzt, sofern es in der Alarmierung enthalten ist. Derselbe DIVERA-Alarm für mehrere Nutzer derselben Einheit erscheint einmal. Ein GroupAlarm- und ein DIVERA-Alarm bleiben getrennte Meldungen, auch wenn sie ähnlich aussehen. Eine automatische Zusammenführung nach Uhrzeit könnte verschiedene Einsätze vermischen.

Fällt eine Quelle aus, zeigt die Karte das an. Bereits bekannte offene Alarme bleiben während des laufenden Betriebs mit einem Hinweis auf möglicherweise veraltete Daten sichtbar. Eine nicht erreichbare Quelle gilt nicht als Entwarnung. Die Karte bezieht ihre Daten aus den Anbindungen und erzeugt keine eigenen externen API-Abfragen.

Für Automationen gibt es am Alarmdisplay die Geräteauslöser **Neuer Alarm eingegangen**, **Alarmdaten geändert**, **Erster Alarm aktiv** und **Alle Alarme beendet**. Damit lässt sich beispielsweise das Display einschalten oder auf eine Einsatzansicht wechseln. Vorhandene Alarme werden beim Start des gemeinsamen Profils nicht erneut als neu gemeldet. Die Alarme lassen sich auch über die nativen Entitäten und das Ereignis `dlrg_duelmen_alarm` auswerten.

Konfiguration, Ereignisfelder und Beispiele stehen in [Alarmdisplay und Alarmquellen](docs/ALARMDISPLAY.md).

### NINA-Warnungen

**Amtliche Warnungen (NINA)** auswählen, den Ort suchen und den passenden Treffer übernehmen. Ein API-Schlüssel ist nicht nötig. Anschließend lassen sich Mindestwarnstufe, Warnkategorien und Sortierung einstellen. Ohne Filter werden alle Warnstufen und Kategorien berücksichtigt.

Die Warnungen werden **alle 120 Sekunden** direkt bei `warnung.bund.de` abgerufen. Die Übersicht gilt für den zugehörigen Kreis oder die kreisfreie Stadt. Bei Dülmen ist das der **Kreis Coesfeld**, nicht ausschließlich das Stadtgebiet. Die betroffenen Teilgebiete stehen in der jeweiligen Meldung.

Die Integration stellt Warnstatus, Anzahl, Überschrift, höchste Warnstufe und einen Button zum Aktualisieren bereit. Für Automationen gibt es am NINA-Ortsgerät die Auslöser **Neue amtliche Warnung**, **Amtliche Warnung aktualisiert** und **Keine passende Warnung mehr**. Bereits vorhandene Meldungen werden nach einem Neustart nicht erneut als neue Warnungen ausgelöst. Ein Abruffehler zählt nicht als Entwarnung.

Filter und Sortierung lassen sich über **Konfigurieren** ändern, der Ort über **Neu konfigurieren**. Weitere Angaben zu Entitäten, Ereignissen und Textvorlagen stehen in der [NINA-Dokumentation](docs/NINA.md).

### NINA-Ampelkarten

Im Dashboard **Bearbeiten → Karte hinzufügen** öffnen und das NINA-Ortsgerät bzw. den Warnsensor auswählen. Unter den Community-Vorschlägen stehen die drei Ampeln. In der Auswahl nach Kartentyp sind sie ebenfalls über **NINA** auffindbar:

| Karte | Aufbau |
| --- | --- |
| **NINA · Ampel waagerecht** | Links Grün, mittig Gelb, rechts Rot |
| **NINA · Ampel senkrecht** | Oben Rot, mittig Gelb, unten Grün |
| **NINA · Ampel mit Details** | Links die senkrechte Ampel, rechts „NINA • Ort“ und die Warnungsdetails |

![Die drei NINA-Ampelkarten mit Beispieldaten](docs/nina-karten.png)

Im Karteneditor das bereits eingerichtete Warngebiet auswählen. Ein Klick auf die Karte öffnet die Entitätsdetails. Die Karten passen sich an das helle oder dunkle Dashboard-Design an.

| Anzeige | Bedeutung |
| --- | --- |
| Grün | Keine passende Warnung vorhanden |
| Gelb | Warnstufe gering oder mäßig |
| Rot | Warnstufe schwer oder extrem |
| Grau, alle Lampen aus | Daten fehlen, die Verbindung ist unterbrochen oder eine Warnstufe ist unbekannt |

Maßgeblich ist die höchste Warnstufe aller Meldungen im **gewählten, gefilterten Warngebiet**. Die Sortierung der Meldungen ändert die Ampelfarbe nicht. Die Detailkarte zeigt die Meldung mit der höchsten Warnstufe und bei mehreren Meldungen deren Anzahl.

Die Karten werden automatisch geladen. Falls die Kartenauswahl sie nach einem Neustart und Neuladen nicht anbietet, unter den Dashboard-Ressourcen dieses **JavaScript-Modul** ergänzen:

```text
/dlrg_duelmen/nina/dlrg-nina-cards.js?v=0.4.0b2
```

Für YAML-Dashboards ist beispielsweise diese Karte möglich:

```yaml
type: custom:dlrg-nina-ampel-details
entity: binary_sensor.dein_nina_warnsensor
```

Die anderen Kartentypen heißen `custom:dlrg-nina-ampel-horizontal` und `custom:dlrg-nina-ampel-vertical`. Als Entität wird jeweils der NINA-Warn-Binärsensor dieser Integration verwendet.

### Samsung Flip und MDC-Displays

Unter **Samsung Flip** IP-Adresse, MDC-ID und Port eintragen. Das Display muss zur Einrichtung eingeschaltet und MDC über TCP aktiviert sein. Standardport ist **1515**, die MDC-ID liegt zwischen **0 und 254**. Eine PIN wird nur für gesichertes MDC benötigt.

Verfügbar sind Ein/Aus, Lautstärke, Stummschaltung, Eingang und Statusabfrage. Hintergrundbeleuchtung, Farbtemperatur und Laufschrift hängen vom Displaymodell ab und sind teilweise standardmäßig deaktiviert. Das Abfrageintervall lässt sich zwischen 15 und 900 Sekunden einstellen.

Ab Beta 0.4.0b2 erkennt die Integration weitere MDC-Funktionen mit lesenden Befehlen. Schalte den Flip ein und warte mehrere Polling-Intervalle (bei 30 Sekunden normalerweise etwa zwei Minuten). Im Gerät erscheinen nur erfolgreich gelesene zusätzliche Funktionen: Bildwerte, Eingangsquelle, Bild-/Ton-/Energiesparmodus, Panelstunden, Temperatur, Hardwarestatus, Bildschirmgröße, Netzwerk-Standby, Quellenwechsel und gegebenenfalls Tastensperre und URL-Launcher-Einstellung. Tastensperre und URL-Launcher sind vorsorglich standardmäßig deaktiviert. Bestehende Entitätskennungen und bereits deaktivierte Entitäten bleiben erhalten. Ein erfolgreiches Lesen garantiert nicht, dass alle in der MDC-Spezifikation dokumentierten Optionen auf dem Modell schreibbar sind.

Unter Diagnose gibt es die Anzahl der bestätigten Befehle und die Schaltfläche „MDC-Funktionen erneut erkennen“, etwa nach einem Firmwareupdate. Der Diagnoseexport enthält nur die Status der Befehle (keine URLs, Seriennummern oder PINs). Zeitüberschreitungen werden erneut versucht; abgelehnte/ungültige Werte werden nicht bei jedem Poll wiederholt.

Einschalten funktioniert nur, wenn die Netzwerksteuerung auch im Standby erreichbar bleibt. Wake-on-LAN, Bildschirmübertragung und das Festlegen einer Browser-Startseite gehören nicht zum Funktionsumfang.

## Fehler melden

Bitte ein [Issue im Repository](https://github.com/JPprogramming05/DLRG-Duelmen-Integrationen/issues) öffnen und die Integrationsversion, Home-Assistant-Version und den passenden Protokolleintrag angeben. Bei Displays hilft außerdem die genaue Modellbezeichnung. Zugangsdaten und personenbezogene Inhalte vorher entfernen.

Die [Entwicklungshinweise](docs/ENTWICKLUNG.md) beschreiben Tests und technische Grundlagen. Die Display-Steuerung basiert auf [gethnet/ha-samsungtv-mdc](https://github.com/gethnet/ha-samsungtv-mdc); die ursprüngliche MIT-Lizenz bleibt erhalten. GroupAlarm und DIVERA werden mit ihren Apache-2.0-Lizenzen eingebunden. Die Herkunft und Anpassungen sind in [NOTICE](NOTICE) dokumentiert.
