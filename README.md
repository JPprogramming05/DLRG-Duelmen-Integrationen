<p align="center"><img src="custom_components/samsungtv_mdc/brand/icon@2x.png" width="180" alt="Eigenes Logo der DLRG Dülmen Integrationen"></p>

# DLRG Dülmen Integrationen

Gemeinsames Home-Assistant-Repository für die DLRG Dülmen. Eine Installation und gemeinsame Updates bilden die Grundlage für weitere Funktionen.

**Aktuell enthalten:** die lokale Steuerung von Samsung Flip und anderen Samsung-Displays mit **MDC über TCP/IP**. Weitere Gerätetypen und Dienste sind noch nicht implementiert. Die Erweiterung erscheint in HACS beziehungsweise im Marketplace und unter **Geräte & Dienste** als **DLRG Dülmen Integrationen**.

Dies ist eine unabhängige Community-Integration. Die Unterstützung einzelner Befehle hängt vom Displaymodell, seiner Firmware und den aktivierten MDC-Einstellungen ab. Eine eingeschaltete Netzwerkverbindung allein sagt noch nicht aus, ob MDC verfügbar ist. Smart-TV-WebSocket, AirPlay und Miracast werden nicht für die Steuerung verwendet.

## Installation über den GitHub-Link

Repository: **https://github.com/JPprogramming05/DLRG-Duelmen-Integrationen**

1. In HACS die **benutzerdefinierten Repositories** öffnen (je nach Version im Drei-Punkte-Menü). Bei Home-Assistant-Versionen mit integriertem Marketplace die entsprechende Repository-Funktion verwenden.
2. Den Repository-Link einfügen und als Typ **Integration** auswählen.
3. **DLRG Dülmen Integrationen** herunterladen und Home Assistant neu starten.
4. **Einstellungen → Geräte & Dienste → Integration hinzufügen → DLRG Dülmen Integrationen** öffnen.
5. IP-Adresse, MDC-ID und Port des eingeschalteten Displays eingeben. Standardport: **1515/TCP**. Die ID ist ein **verpflichtendes Zahlen-Eingabefeld ohne Schieberegler**, zulässig sind ganze Zahlen von **0 bis 254**. Bei einer neuen Einrichtung ist kein Wert vorausgewählt. Die ID muss der Einstellung am Display entsprechen, häufig **0 oder 1**. Für ein weiteres Display dieselbe Integration erneut hinzufügen.
6. Eine PIN nur angeben, wenn das Display gesichertes MDC mit TLS verwendet. Eine PIN aktiviert den TLS-Verbindungsaufbau.

Der GitHub-Link gehört in HACS bzw. den Marketplace. Über „Integration hinzufügen“ allein kann Home Assistant keinen beliebigen GitHub-Code herunterladen.

### Update nach der Repository-Umbenennung

Das Repository hieß zuvor `DLRG-Flip-HASS`. Falls HACS noch den alten Namen zeigt oder das Update nicht findet, den neuen Repository-Link in den benutzerdefinierten Repositories hinterlegen und die Repository-Informationen aktualisieren. Version **2026.12.2** oder neuer herunterladen, Home Assistant neu starten und danach die Browserseite vollständig neu laden (`Strg` + `F5`; auf dem Mac `Cmd` + `Shift` + `R`). In der Companion-App den Frontend-Cache zurücksetzen, falls die App diese Funktion anbietet.

Die Integration selbst hieß zuvor **Samsung Flip Integration**. Ihre technische Domain bleibt `samsungtv_mdc`. Bereits eingerichtete Displays müssen für diese Namensänderung nicht gelöscht oder erneut eingerichtet werden. Auch vorhandene Entitäts-IDs und die Aktion `samsungtv_mdc.set_ticker` bleiben erhalten.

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

Das eigene blau-türkise Whiteboard-Logo bleibt erhalten. Es liegt unter `custom_components/samsungtv_mdc/brand/` und wird in diesem README angezeigt. Das Integrationspaket enthält jetzt ausdrücklich alle Varianten für helle und dunkle Oberflächen sowie normale und doppelte Auflösung:

| Verwendung | Helle Darstellung | Dunkle Darstellung |
| --- | --- | --- |
| Symbol | `icon.png`, `icon@2x.png` | `dark_icon.png`, `dark_icon@2x.png` |
| Logo | `logo.png`, `logo@2x.png` | `dark_logo.png`, `dark_logo@2x.png` |

Home Assistant kann diese lokalen Bilder ab **2026.3** in **Geräte & Dienste**, der Integrationsauswahl und der Integrationsseite anzeigen. Lokale Bilder haben Vorrang vor den Herstellerbildern aus dem Home-Assistant-Brands-Verzeichnis. Das gilt auch bei beibehaltener Domain `samsungtv_mdc`. Der Hersteller des physischen Displays bleibt in den Geräteinformationen Samsung.

**Falls weiterhin der Samsung-Schriftzug erscheint:** zuerst auf Version **2026.12.2** oder neuer aktualisieren, Home Assistant neu starten und den Browser- beziehungsweise App-Frontend-Cache wie oben beschrieben aktualisieren. Außerdem prüfen, dass die Dateien tatsächlich in `/config/custom_components/samsungtv_mdc/brand/` installiert wurden und unter **Integration hinzufügen** der Eintrag **DLRG Dülmen Integrationen** ausgewählt wird. Die separate, in Home Assistant integrierte Samsung-Smart-TV-Integration behält ihr Samsung-Logo. Ein Logo auf der Marketplace-Seite vor der Installation kann je nach Marketplace-Version und Katalog zwischengespeichert sein.

Das Logo in der Benutzeroberfläche eurer konkreten Installation ist aus diesem Repository heraus nicht sichtbar überprüfbar. Die automatisierten Tests prüfen die Bilddateien im Installationspaket; die Anzeige läuft über Home Assistants native Unterstützung für lokale Integrationslogos.

Mindestversion für den Integrationscode: **2025.4.0**. Die automatisierten Funktionstests verwenden Home Assistant **2026.2.3**, Python **3.13** und `python-samsung-mdc==1.17.0`. Die lokale Logoanzeige setzt **2026.3 oder neuer** voraus. Neuere HA-Versionen und echte Display-Firmware sind damit nicht automatisch verifiziert.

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
