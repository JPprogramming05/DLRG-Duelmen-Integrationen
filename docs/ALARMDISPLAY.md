# Alarmdisplay und Alarmquellen

Ab Version 0.3.0 liegen beide Anbindungen unter `custom_components/dlrg_duelmen/modules/`. Sie werden über die gemeinsame DLRG Dülmen Integration eingerichtet. Eigenständige GroupAlarm- und DiveraControl-Installationen werden nicht automatisch verändert. Wer umzieht, richtet die Zugangsdaten im DLRG-Modul ein, prüft die neuen Entitäten und deaktiviert danach die alte Anbindung, damit nicht doppelt abgefragt wird. Bestehende Automationen müssen auf die neuen Entitäten umgestellt werden.

## Einrichtung

1. Unter Geräte & Dienste die **DLRG Dülmen Integration** hinzufügen und **GroupAlarm** oder **DIVERA 24/7** wählen.
2. Zugangsdaten eintragen und die Organisationen bzw. Einheit auswählen. Bei DIVERA kann dasselbe Cluster weitere Nutzer aufnehmen; jede Nutzerbeziehung hat einen eigenen API-Key.
3. Danach über dieselbe Auswahl ein **Alarmdisplay** hinzufügen. Name und mindestens eine Alarmquelle sind Pflichtfelder.
4. Im Dashboard die Community-Karte **DLRG Alarmdisplay** und die Quellenstatus-Entität dieses Profils auswählen. Der visuelle Editor ist enthalten.

Die Quellen können über **Konfigurieren** geändert werden. Wird eine ausgewählte Quelle entfernt, gilt sie im Profil als nicht erreichbar, bis die Auswahl angepasst wurde.

```yaml
type: custom:dlrg-alarmdisplay-card
entity: sensor.dein_alarmdisplay_quellenstatus
title: Alarmdisplay Eingang
```

Die tatsächliche Entitäts-ID steht unter Geräte & Dienste am Alarmdisplay-Gerät. Bei einer englischen Installation können die erzeugten IDs anders heißen. Die Karte wird automatisch registriert; als manuelle JavaScript-Modul-Ressource dient bei Bedarf:

```text
/dlrg_duelmen/alarm/dlrg-alarmdisplay-card.js?v=0.3.0
```

Für NINA gilt weiterhin das eigene Modul und der Abruf alle 120 Sekunden. Die Durchsagenfunktion bleibt entfernt.

## Einheitliche Felder

| Feld | GroupAlarm | DIVERA |
| --- | --- | --- |
| `keyword` | `event.name` | `title` |
| `message` | `message` | `text` |
| `address` | `optionalContent.address` | `address` |
| `latitude`, `longitude` | `optionalContent.latitude`, `optionalContent.longitude` | `lat`, `lng` |
| `started_at` | `startDate` | `date` |
| `alarm_id` | Alarm-ID | Alarm-ID innerhalb der Einheit |
| Aktiv | Kein Enddatum oder Enddatum in der Zukunft | `closed` ist `false` |

Leere Felder bleiben leer. Es wird kein Stichwort aus dem Meldungstext geraten. GroupAlarm liefert detaillierte Inhalte für den letzten Alarm einer Organisation; weitere offene Alarme können nur die vom API-Listenendpunkt gelieferten Angaben enthalten. Kein automatischer Zeitablauf beendet einen weiterhin offenen Alarm.

Die interne ID enthält Anbieter, Organisation bzw. Einheit und Alarm-ID. Nur mehrere DIVERA-Nutzeransichten desselben Alarms derselben Einheit werden vereinigt. Unterschiedliche Anbieter behalten eigene IDs. Eine gemeinsame externe Einsatznummer zur anbieterübergreifenden Verknüpfung wird derzeit nicht ausgewertet.

## Entitäten und Status

Das Profil legt einen Binärsensor **Alarm aktiv** sowie Sensoren **Quellenstatus**, **Offene Alarme**, **Stichwort**, **Meldung** und **Einsatzort** an. Die Textsensoren sind auf die Home-Assistant-Zustandslänge begrenzt; die Karte verwendet die vollständigen Inhalte aus `incidents`.

| Quellenstatus | Bedeutung |
| --- | --- |
| `idle` | Alle ausgewählten Quellen erreichbar, kein offener Alarm |
| `active` | Alle Quellen erreichbar und mindestens ein offener Alarm |
| `partial` | Mindestens eine Quelle erreichbar, mindestens eine ausgefallen |
| `unavailable` | Keine ausgewählte Quelle erreichbar |

Bei Teil- oder Komplettausfall kann weiterhin ein bekannter Alarm vorhanden sein. Der Binärsensor bleibt dann an. Ohne bekannte Alarme und ohne vollständige Quellenabdeckung wird er nicht verfügbar, statt `off` zu melden. Nach einem Neustart liegen ohne erfolgreiche Quellendaten keine zuvor zwischengespeicherten Einsatztexte vor.

Attribute: `alarm_display: true`, `incidents` (Liste normalisierter Alarme), `source_status` (Verfügbarkeit je Konfigurationseintrag), `all_available`, `status`. Jeder Alarm trägt außerdem `source`, `provider`, `unit`, `entry_id` und `stale`. Die Kartenressource ist öffentlich abrufbarer Programmcode und enthält keine Einsatzdaten; Inhalte werden über die angemeldete Home-Assistant-Verbindung bezogen. Das Profil speichert keine Alarmtexte zusätzlich auf der Festplatte. Andere Entitäten, Recorder und eigene Automationen können Daten gemäß ihrer Konfiguration speichern.

Die Anzeige reagiert auf Koordinatoränderungen und gleicht ihre Quellen spätestens alle fünf Sekunden lokal ab. Externe Abfragen erfolgen ausschließlich durch die Anbieter-Koordinatoren: GroupAlarm 30 Sekunden plus standardmäßig 3 Sekunden für neue Alarmierungen; DIVERA 60 bzw. 30 Sekunden. Änderungen an diesen Intervallen wirken entsprechend auf die Reaktionszeit. GroupAlarm berücksichtigt Rate-Limits und verlängert bei Fehlern das Abfrageintervall.

## Automationen

Am Alarmdisplay-Gerät stehen vier Auslöser zur Verfügung:

- **Neuer Alarm eingegangen**: pro neuer Quell-ID. Enthält den jeweiligen Alarm.
- **Alarmdaten geändert**: Stichwort, Meldung, Adresse oder Position geändert.
- **Erster Alarm aktiv**: Wechsel ohne offenen Alarm zu mindestens einem neu eingegangenen Alarm. Geeignet, um das Display einzuschalten. Eine zweite Meldung während eines laufenden Alarms erzeugt diesen Auslöser nicht erneut.
- **Alle Alarme beendet**: kein offener Alarm mehr und alle ausgewählten Quellen erreichbar.

Neue Quellen werden zunächst eingelesen, ohne vorhandene Alarme als neue Eingänge zu wiederholen. Wer auch beim HA-Start eine Ansicht setzen möchte, kann den Zustand des Binärsensors mit einem Home-Assistant-Startauslöser auswerten. Kein Gerätetrigger wird allein durch den Start des Profils ausgelöst.

Alle vier Auslöser nutzen `dlrg_duelmen_alarm` mit `device_id`, `config_entry_id`, `type` und `incident`. `incident` ist bei `alarms_cleared` leer (`null`), sonst enthält es die oben beschriebenen Felder. Für eine Meldungsvorlage aus einem Geräteauslöser ist beispielsweise `{{ trigger.event.data.incident.keyword }}` verwendbar.

DIVERA-Nutzergeräte behalten eigene Auslöser für geöffnet, geändert, geschlossen und alle geschlossen. GroupAlarm stellt zusätzlich `dlrg_duelmen_groupalarm_new_alarm` und `dlrg_duelmen_groupalarm_auth_failed` bereit.

## Aktionen der Anbieter

GroupAlarm: `dlrg_duelmen.groupalarm_send_alarm_feedback` mit den Feldern der Originalintegration, wahlweise als Service mit Rückgabewert. Die Zu-/Absage-Buttons beziehen sich auf den letzten Alarm der Organisation.

DIVERA stellt diese Aktionen bereit; die Benutzerrechte werden vom API-Client geprüft:

- `divera_request_refresh`
- `divera_post_vehicle_status`
- `divera_post_alarm`, `divera_put_alarm`, `divera_post_close_alarm`, `divera_post_confirm_alarm`
- `divera_post_message`, `divera_post_news`
- `divera_post_using_vehicle_property`, `divera_post_using_vehicle_crew`
- `divera_post_user_status`

Alle liegen in der Domain `dlrg_duelmen`. Der Aktionseditor beschreibt die jeweiligen Felder. Schreibzugriffe laufen nur auf Anforderung, nie beim Anzeigen einer Karte. Ein fehlgeschlagener Schreibzugriff wird nicht automatisch wiederholt, um doppelte Alarmierungen oder Nachrichten nach einem Timeout zu vermeiden.

## Herkunft und Prüfung

Die GroupAlarm-Funktionen stammen aus [GamingonTour1/ha-groupalarm-api](https://github.com/GamingonTour1/ha-groupalarm-api), die DIVERA-Funktionen aus [moehrem/DiveraControl](https://github.com/moehrem/DiveraControl). Beide Anbieter-Module bleiben Apache-2.0-lizenziert. Revisionen und Anpassungen stehen in [NOTICE](../NOTICE), die Lizenztexte liegen in den Modulverzeichnissen.

Tests verwenden synthetische Alarme und nachgebildete API-Antworten. Echte Konten, eine Alarmzustellung an Einsatzkräfte und ein bestimmtes Wanddisplay sind damit nicht geprüft. Für die Abnahme zuerst mit einer angekündigten Übungsmeldung arbeiten; der Betrieb der regulären Alarmierung bleibt unabhängig.
