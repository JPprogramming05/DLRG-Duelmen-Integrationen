<p align="center"><img src="custom_components/dlrg_duelmen/assets/dlrg-duelmen-logo.png" width="600" alt="DLRG Dülmen e.V."></p>

# DLRG Dülmen Integrationen

Ich entwickle diese Integration für unsere Technik bei der DLRG Dülmen. Sie bringt Samsung-Displays mit MDC-Steuerung und amtliche NINA-Warnungen in Home Assistant. Die Funktionen lassen sich einzeln einrichten.

**Hinweis:** Das ist ein Community-Projekt und keine offizielle Integration von Samsung, dem BBK oder Home Assistant. Die Nutzung erfolgt auf eigene Verantwortung. Die Ampel ist unsere vereinfachte Darstellung der Warnstufen, keine offizielle BBK-Anzeige. Bei einer Warnung gelten die Angaben und Handlungsempfehlungen der herausgebenden Stelle.

Version **0.2.4** · Home Assistant **2026.11 oder neuer**

## Installation

1. In Home Assistant **Einstellungen → Marketplace → Aus Link hinzufügen** öffnen.
2. Diesen Repository-Link einfügen und als **Integration** installieren:
   ```text
   https://github.com/JPprogramming05/DLRG-Duelmen-Integrationen
   ```
3. Home Assistant neu starten und die Browserseite neu laden.
4. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen → DLRG Dülmen Integration** die gewünschte Funktion auswählen.

Updates kommen über den Marketplace. Bei manueller Installation gehört der Ordner `custom_components/dlrg_duelmen` nach `/config/custom_components/dlrg_duelmen`.

Noch auf einer Version vor 0.2.2? Bitte zuerst den [Umstiegshinweis](docs/UMSTIEG.md) lesen. Dort steht auch, wie vorhandene Displays mit ihren Entitätskennungen übernommen werden.

## Funktionen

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
/dlrg_duelmen/nina/dlrg-nina-cards.js?v=0.2.4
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

Einschalten funktioniert nur, wenn die Netzwerksteuerung auch im Standby erreichbar bleibt. Wake-on-LAN, Bildschirmübertragung und das Festlegen einer Browser-Startseite gehören nicht zum Funktionsumfang.

## Fehler melden

Bitte ein [Issue im Repository](https://github.com/JPprogramming05/DLRG-Duelmen-Integrationen/issues) öffnen und die Integrationsversion, Home-Assistant-Version und den passenden Protokolleintrag angeben. Bei Displays hilft außerdem die genaue Modellbezeichnung. Zugangsdaten und personenbezogene Inhalte vorher entfernen.

Die [Entwicklungshinweise](docs/ENTWICKLUNG.md) beschreiben Tests und technische Grundlagen. Die Display-Steuerung basiert auf [gethnet/ha-samsungtv-mdc](https://github.com/gethnet/ha-samsungtv-mdc); die ursprüngliche MIT-Lizenz bleibt erhalten.
