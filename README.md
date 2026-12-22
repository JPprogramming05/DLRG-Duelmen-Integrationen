<p align="center"><img src="custom_components/samsungtv_mdc/brand/icon@2x.png" width="180" alt="Samsung Flip Integration Logo"></p>

# Samsung Flip Integration

Samsung Flip und andere Samsung-Displays mit **MDC über TCP/IP** lokal in Home Assistant steuern. Die Erweiterung erscheint in Home Assistant als **Samsung Flip Integration**.

Dies ist eine unabhängige Community-Integration. Die Unterstützung einzelner Befehle hängt vom Displaymodell, seiner Firmware und den aktivierten MDC-Einstellungen ab. Eine eingeschaltete Netzwerkverbindung allein sagt noch nicht aus, ob MDC verfügbar ist. Smart-TV-WebSocket, AirPlay und Miracast werden nicht für die Steuerung verwendet.

## Installation über den GitHub-Link

Repository: **https://github.com/JPprogramming05/DLRG-Flip-HASS**

1. In HACS die **benutzerdefinierten Repositories** öffnen (je nach Version im Drei-Punkte-Menü). Bei Home-Assistant-Versionen mit integriertem Marketplace die entsprechende Repository-Funktion verwenden.
2. Den Repository-Link einfügen und als Typ **Integration** auswählen.
3. **Samsung Flip Integration** herunterladen und Home Assistant neu starten.
4. **Einstellungen → Geräte & Dienste → Integration hinzufügen → Samsung Flip Integration** öffnen.
5. IP-Adresse, MDC-ID und Port des eingeschalteten Displays eingeben. Standardport: **1515/TCP**. Die ID muss der Einstellung am Display entsprechen, häufig **0 oder 1**.
6. Eine PIN nur angeben, wenn das Display gesichertes MDC mit TLS verwendet. Eine PIN aktiviert den TLS-Verbindungsaufbau.

Der GitHub-Link gehört in HACS bzw. den Marketplace. Über „Integration hinzufügen“ allein kann Home Assistant keinen beliebigen GitHub-Code herunterladen.

### Vorhandene Samsung-TV-MDC-Installation

Die technische Domain bleibt `samsungtv_mdc`. Damit bleiben vorhandene Geräte- und Entitätskennungen erhalten. Die Erweiterung ersetzt die bisherige Integration dieser Domain; beide können nicht parallel installiert werden. Vor dem Wechsel eine Home-Assistant-Sicherung erstellen, das bisherige Repository in HACS entfernen **ohne die Konfiguration unter Geräte & Dienste zu löschen**, dann dieses Repository installieren und Home Assistant neu starten. Falls HACS einen Domain-Konflikt meldet, zuerst den bisherigen Download entfernen und anschließend diese Erweiterung installieren. Vorhandene Konfigurationseinträge werden beim Start mit dem neuen Code geladen.

### Manuelle Installation

Den Ordner `custom_components/samsungtv_mdc` nach `/config/custom_components/samsungtv_mdc` kopieren. Danach Home Assistant neu starten. Die ZIP-Datei des gesamten Repositorys ist kein Home-Assistant-Add-on.

## Funktionen

| Entität / Aktion | Verhalten |
| --- | --- |
| Media Player | Bestätigten Ein/Aus-Status anzeigen, Ein/Aus schalten, Lautstärke und Stummschaltung, Eingang wählen |
| Displayzustand | Aus, Startet oder Ein |
| Binärsensor | Display eingeschaltet / startet |
| Status aktualisieren | Status manuell abrufen |
| Hintergrundbeleuchtung | Optional, standardmäßig deaktiviert; nur bei erfolgreicher MDC-Abfrage verfügbar |
| Farbtemperatur | Optional in Einheiten von 100 K, standardmäßig deaktiviert |
| Laufschrift | Optionale Textentität auf der richtigen `text`-Plattform, standardmäßig deaktiviert |
| `samsungtv_mdc.set_ticker` | Vorhandene Laufschrift-Aktion bleibt erhalten; ein einzelnes Display auswählen |
| Diagnose herunterladen | Verbindungsdaten mit ausgeblendeter IP-Adresse und PIN |

Die Eingangsliste enthält allgemeine MDC-Quellen. Das Display kann eine Quelle ablehnen, die auf dem konkreten Modell nicht vorhanden ist. Die Liste ist keine automatische Erkennung der Anschlüsse.

Unter **Konfigurieren** lässt sich das Abfrageintervall zwischen 15 und 900 Sekunden ändern, auch wenn das Display offline ist. Verbindungsdaten lassen sich über **Neu konfigurieren** bearbeiten. Eine PIN wird nicht in Formularen vorausgefüllt: weglassen behält die vorhandene PIN bei; ausdrücklich ein leeres PIN-Feld absenden deaktiviert TLS.

## Verbindung und Grenzen

- Home Assistant muss das Display auf seinem MDC-TCP-Port erreichen können. Bei VLANs die entsprechende Verbindung zwischen HA und Display zulassen.
- Das Display zur Ersteinrichtung einschalten. MDC/Netzwerksteuerung muss am Gerät aktiviert sein, sofern das Modell diese Einstellung anbietet. Menünamen unterscheiden sich je nach Modell.
- Bei fehlender gültiger Antwort IP, Port und MDC-ID prüfen. Ein offener Port oder ein erfolgreicher Ping allein reichen nicht für eine gültige MDC-Verbindung.
- Wenn ein Gerät den kombinierten Statusbefehl ablehnt, versucht die Integration einzelne MDC-Abfragen. Lehnt das Gerät auch die Ein/Aus-Abfrage ab, wird es nicht fälschlich als unterstützt eingerichtet.
- Abgelehnte optionale Abfragen werden bis zum Neuladen nicht wiederholt. Ein Timeout gilt nicht als Beweis für eine fehlende Funktion.
- Bei Verbindungsverlust werden Entitäten **nicht verfügbar**. Der letzte Zustand wird nicht als weiterhin bestätigter Livezustand ausgegeben. Nach erfolgreicher Abfrage werden sie wieder verfügbar.
- Ein Schreibbefehl ohne Bestätigung wird als fehlgeschlagen bzw. unbestätigt gemeldet. Er wird nicht automatisch wiederholt, da er das Gerät bereits erreicht haben kann.
- Einschalten über MDC funktioniert nur, wenn der MDC-Netzwerkzugriff im Standby erhalten bleibt. Diese Erweiterung fügt keine Wake-on-LAN-Funktion hinzu. Das Ausschalten kann bei manchen Geräten die Verbindung vor der Bestätigung trennen; dann erscheint eine Fehlermeldung, obwohl das Gerät bereits ausgeschaltet sein kann.
- Browser, Dashboard als Startseite, Bildschirmübertragung und Änderung der Flip-Firmware gehören nicht zum Funktionsumfang. MDC stellt keine allgemeine Funktion zum Öffnen beliebiger URLs bereit.

## Logo und Versionen

Das eigene Logo liegt unter `custom_components/samsungtv_mdc/brand/` und im Repository-README. Home Assistant unterstützt die lokalen Integrationsbilder ab **2026.3**. Auf älteren Versionen kann ein Standardsymbol erscheinen. Mindestversion für den Integrationscode: **2025.4.0**. Die automatisierten Tests verwenden Home Assistant **2026.2.3**, Python **3.13** und `python-samsung-mdc==1.17.0`. Neuere HA-Versionen und echte Display-Firmware sind damit nicht automatisch verifiziert.

## Entwicklung

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install uv
.venv/bin/uv pip install --override tests/constraints.txt -r requirements_test.txt
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
```

Die Tests prüfen den Home-Assistant-Konfigurationsdialog, PIN/TLS-Fehler, doppelte Einträge, Neukonfiguration, Optionsänderungen ohne Verbindung, Wiederverbindung, nicht unterstützte Befehle, Geräteverfügbarkeit, Entitätsplattformen, Aufräumen von Verbindungen und einen MDC-TCP-Protokollablauf mit einem lokalen Display-Simulator. Ein Funktionstest an einem echten Samsung Flip ist weiterhin erforderlich.

Grundlage: [gethnet/ha-samsungtv-mdc](https://github.com/gethnet/ha-samsungtv-mdc), MIT-Lizenz. Ursprünglicher Copyright-Vermerk bleibt in `LICENSE` erhalten. MDC-Protokollbibliothek: [python-samsung-mdc](https://pypi.org/project/python-samsung-mdc/).

Technische Referenzen: [Home-Assistant-Konfigurationsdialog](https://developers.home-assistant.io/docs/config_entries_config_flow_handler/), [lokale Integrationslogos](https://developers.home-assistant.io/blog/2026/02/24/brands-proxy-api/), [HACS-Repository-Struktur](https://www.hacs.dev/docs/publish/integration/).
