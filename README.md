<p align="center"><img src="custom_components/samsungtv_mdc/assets/dlrg-duelmen-logo.png" width="600" alt="DLRG Dülmen e.V."></p>

# DLRG Dülmen Integrationen

Ein Repository mit gemeinsamem Update für Samsung-Displays und Durchsagen in Home Assistant. Die Bedienung der Durchsagen erfolgt über eine **Dashboard-Karte mit Einrichtungsdialog**. Es wird kein zusätzlicher Seitenleisten-Tab angelegt.

Repository: **https://github.com/JPprogramming05/DLRG-Duelmen-Integrationen**

## Version 0.2.1

Die Installation heißt im Marketplace **DLRG Dülmen Integrationen**. Unter **Geräte & Dienste → Integration hinzufügen** heißt sie **DLRG Dülmen Integration**. Das Einrichtungsmenü enthält **Samsung Flip** und **Durchsagen**. Bestehende Display-Einträge und Entitätskennungen bleiben erhalten; die technische Domain lautet weiterhin `samsungtv_mdc`.

Diese Community-Integration wurde nicht vom Home-Assistant-Projekt geprüft. Automatisierte Tests prüfen die Software, nicht eure konkreten Lautsprecher oder Display-Firmware.

## Installieren / aktualisieren

1. Im Marketplace (oder bei älteren Installationen HACS) das Repository als benutzerdefiniertes Repository vom Typ **Integration** hinzufügen.
2. Release **0.2.1** installieren. Nach einem Update Home Assistant neu starten und das Frontend vollständig neu laden (`Strg` + `F5`; Mac: `Cmd` + `Shift` + `R`).
3. Unter **Geräte & Dienste → Integration hinzufügen → DLRG Dülmen Integration** die gewünschte Funktion auswählen.

Die Umbenennung von `DLRG-Flip-HASS` und die früheren Namen „Samsung Flip Integration“ / „Samsung Flip“ ändern die technische Domain nicht. Bereits eingerichtete Displays brauchen nicht gelöscht zu werden. Zwei Repositories mit derselben Domain können nicht parallel installiert werden. Wenn noch das ursprüngliche Samsung-TV-MDC-Repository installiert ist, dessen Download durch dieses Repository ersetzen und die vorhandenen Home-Assistant-Konfigurationseinträge behalten.

Die ZIP-Datei des Repositorys ist kein Add-on. Bei manueller Installation den Ordner `custom_components/samsungtv_mdc` nach `/config/custom_components/samsungtv_mdc` kopieren.

## Durchsagen einrichten

### Einmalig aktivieren

Unter **DLRG Dülmen Integration → Durchsagen** die Funktion auswählen. Eine zusätzliche Bestätigungsseite ist nicht erforderlich. Diese Funktion benötigt kein Samsung-Display und keine funktionierende MDC-Verbindung.

Die Integration registriert ihre Dashboard-Karte automatisch als JavaScript-Modul in den Dashboard-Ressourcen. Vorhandene Einträge dieser Karte werden aktualisiert, statt bei jedem Update weitere Ressourcen anzulegen. Bei YAML-verwalteten Ressourcen wird die Karte zusätzlich über die Frontend-Modulliste geladen; eure YAML-Dateien werden nicht geändert. Im gewünschten Dashboard **Bearbeiten → Karte hinzufügen → DLRG Durchsagen** wählen. Falls sie nach einem Neustart und Neuladen nicht angeboten wird, als JavaScript-Modul-Ressource eintragen:

```text
/dlrg_duelmen/assets/dlrg-announcement-card.js?v=0.2.1
```

Für ein manuell konfiguriertes Dashboard:

```yaml
type: custom:dlrg-announcement-card
title: DLRG Durchsagen
```

Die Karte ist eine normale Dashboard-Karte, kein eigener Tab. Mehrere Karten und Dashboards können dieselben gespeicherten Ansageprofile verwenden. Ein Profil wird auch bei geschlossenem Dashboard im Home-Assistant-Backend verwaltet.

### Ansageprofil auf der Karte anlegen

Als Administrator auf **Einrichten** klicken. Dort ein neues Profil anlegen oder ein vorhandenes bearbeiten:

| Einstellung | Zweck |
| --- | --- |
| Profilname | Beispielsweise Schulungsraum oder Fahrzeughalle |
| Lautsprecher | Ein oder mehrere vorhandene `media_player`-Entitäten; vorhandene Lautsprechergruppen möglichst als ein Ziel auswählen |
| TTS-Stimme | Vorhandene `tts`-Entität, z. B. die bereits eingerichtete Piper-Stimme |
| Standardtext | Fester Ansagetext oder Vorlage für die gewählte GroupAlarm-Quelle |
| Eingangston | Einer der fünf eigenen Gongs oder kein Ton |
| Lautstärke | Ansagelautstärke in Prozent |
| Wiedergabemodus | Overlay-Ansage bei kompatiblen Geräten, z. B. Sonos, oder normale Medienwiedergabe |
| Sprache | Optional; leer verwendet die Standardsprache der gewählten TTS-Stimme |
| Audio-Adresse | Optional; HA-Adresse, die von den Lautsprechern erreichbar ist |

Die Profile werden zentral unter Home Assistants `.storage` gespeichert. Konfigurationsänderungen sind Administratoren vorbehalten. Andere angemeldete Benutzer können nur Profile mit passenden Steuerungsrechten für die Lautsprecher und Leserechten für die gewählte GroupAlarm-Quelle verwenden.

Auf der Karte ein Profil wählen, bei Bedarf einen anderen Text eingeben und **Durchsage senden** drücken. **Testdurchsage** verwendet einen festen Testtext und liest keine GroupAlarm-Daten. Die Gong-Vorschau im Einrichtungsdialog spielt ausschließlich im Browser.

### Vollständige Durchsage vorhören

**Vorhören** erzeugt die komplette Audiodatei aus dem ausgewählten Gong und der gewählten TTS-Stimme. Sie wird ausschließlich im Browser wiedergegeben; es wird kein Lautsprecher angesprochen und nichts in die Ansagewarteschlange eingereiht. Die Vorhörfunktion funktioniert auch, wenn der Lautsprecher gerade ausgeschaltet ist, sofern die konfigurierte TTS-Stimme erreichbar ist.

Die Karte zeigt den eingesetzten Text sowie einen Audioplayer mit Wiedergabe/Pause. Falls der Browser automatisches Abspielen verhindert, die Wiedergabe am Player starten. Bei GroupAlarm werden die Daten beim Erstellen der Vorhörfassung eingesetzt.

Anschließend heißt der Senden-Knopf **Vorhörfassung senden**: Er verwendet exakt dieselbe Audiodatei und denselben geprüften Text. Eine spätere Änderung des GroupAlarm-Sensors verändert diese manuell geprüfte Fassung nicht. Änderungen am Texteingabefeld, der Quellenwahl oder dem Profil verwerfen die Auswahl der Vorhörfassung. Die Audiodatei bleibt höchstens fünf Minuten gültig; danach erneut vorhören. Auch eine lange Warteschlange kann dazu führen, dass eine Vorhörfassung vor ihrer Ausgabe abläuft; dann wird sie abgelehnt und nicht durch einen neuen Text ersetzt.

Ohne vorheriges Vorhören erzeugt **Durchsage senden** eine neue Fassung. Automatische GroupAlarm-Ansagen arbeiten unabhängig von der manuellen Vorhörfunktion mit den Daten des auslösenden Ereignisses.

Die Karte bestätigt das Einreihen und zeigt Vorbereitung, Übergabe an die Lautsprecher und die errechnete Wiedergabezeit. Das ist keine akustische Empfangsbestätigung des Lautsprechers.

### Die fünf Eingangstöne

Alle Töne sind eigene, mathematisch erzeugte Audiodateien. Sie liegen im Paket und werden lokal ausgeliefert.

| Ton | Charakter | Dauer |
| --- | --- | --- |
| Doppelgong | Zwei deutlich getrennte Glockentöne | 1,65 s |
| Dreiklang | Kurze aufsteigende Dreitonfolge | 1,85 s |
| Tiefer Wachgong | Tief beginnender, dreistufiger Aufruf | 2,25 s |
| Kurzer Hinweis | Knappes Zweitonsignal | 1,10 s |
| Sanfter Aufruf | Weicher, aufsteigender Gong | 2,20 s |

Die WAV-Dateien unter `assets/gongs/` sind unter CC0 freigegeben. `scripts/generate_gongs.py` erzeugt sie reproduzierbar.

### GroupAlarm verwenden

Die Integration nutzt eine **bereits vorhandene Home-Assistant-Entität** der bestehenden GroupAlarm-Anbindung. Sie richtet keinen weiteren GroupAlarm-Cloud-Zugang ein.

1. Im Profildialog **GroupAlarm / vorhandene HA-Quelle** öffnen.
2. Den vorhandenen Meldungssensor wählen, beispielsweise den bei euch eingerichteten Einsatzsensor.
3. Das **Meldungsattribut** auswählen bzw. eingeben, das den vorzulesenden Text enthält. Leer bedeutet: Zustand der Entität verwenden. Die angebotenen Attribute stammen aus der aktuellen Entität; Attributnamen können auch direkt eingegeben werden.
4. Einen Standardtext mit Platzhaltern setzen, beispielsweise:

```text
Achtung, Einsatz für die DLRG Dülmen. {meldung}
```

`{meldung}` ist der gewählte Meldungsinhalt, `{zustand}` der Zustand und `{quelle}` die Entitäts-ID. Einfache Attributnamen sind ebenfalls nutzbar, z. B. `{stichwort}`, wenn dieses Attribut tatsächlich existiert. Jinja-Vorlagen und Attributzugriffe wie `{objekt.eigenschaft}` werden nicht ausgeführt.

Auf der Karte **GroupAlarm-Quelle und Platzhalter verwenden** aktivieren. Dann werden die aktuellen Quelldaten beim Senden eingesetzt. Ohne diese Auswahl wird der Text wörtlich gesprochen.

**Automatisches Vorlesen ist bei neuen Profilen ausgeschaltet.** Zum Aktivieren im Profildialog **Neue Meldungen automatisch vorlesen** einschalten. Das läuft serverseitig und braucht kein geöffnetes Dashboard.

Ohne separates Auslöseattribut startet eine Änderung des Meldungsinhalts die Ansage. Optional kann eine Alarm-ID als **Auslöseattribut** verwendet werden, damit zwei getrennte Einsätze mit gleichem Text unterscheidbar sind. Gleiche Werte, leere/inaktive Meldungen und das Wiederherstellen der Entität nach Start oder Nichtverfügbarkeit lösen keine Ansage aus. Es werden beim Start keine alten Einsätze nachträglich vorgelesen.

Der **Mindestabstand** beträgt zunächst 15 Sekunden. Änderungen innerhalb dieses Zeitfensters werden übersprungen; sie werden nicht nachträglich eingereiht. Bei Bedarf den Abstand ändern. Der Meldungstext wird beim Auslösen festgehalten und späteren Änderungen nicht nachgeführt.

### Bestehende Automationen anbinden

Alternativ zur automatischen Sensorbeobachtung kann eine vorhandene Automation die Aktion `samsungtv_mdc.announce` aufrufen. Die Profil-ID steht unter den erweiterten Einstellungen des gespeicherten Profils:

```yaml
action: samsungtv_mdc.announce
data:
  profile_id: hier_die_profil_id_eintragen
  use_groupalarm: true
```

Oder einen festen Text mit `message` übergeben und `use_groupalarm: false` verwenden. Die eingebaute Automatik und eine externe Automation für denselben Alarm sollten nicht gleichzeitig dieselbe Ansage auslösen.

### Audio und Netzwerk

Gong, kurze Pause und TTS-Sprachausgabe werden vor der Ausgabe zu **einer WAV-Datei** kombiniert. So kann eine zweite Wiedergabe nicht den Gong abschneiden. Mehrere Ansagen teilen eine serverseitige Warteschlange mit höchstens zehn wartenden Einträgen. Texte sind auf 1.500 Zeichen begrenzt; Sprachausgaben über 90 Sekunden werden abgelehnt, statt still gekürzt zu werden. Die gesamte Datei darf höchstens 100 Sekunden lang sein.

**Overlay:** Bei unterstützten Geräten nutzt die Integration `announce: true`, mit der gewünschten Lautstärke im `extra.volume`-Parameter. Ob laufende Musik weiterläuft bzw. wiederhergestellt wird, ist eine Funktion der jeweiligen Lautsprecherintegration. Nicht unterstützte Ziele werden vor der Ausgabe abgelehnt.

**Normale Wiedergabe:** Die laufenden Medien werden unterbrochen. Die bisherige Lautstärke wird nach der Ausgabe bzw. bei einem Wiedergabefehler wiederhergestellt, soweit sie bekannt und das Gerät erreichbar ist. Eine automatische Wiederaufnahme vorheriger Medien wird in diesem Modus nicht zugesagt.

Die Lautsprecher müssen die von Home Assistant ermittelte Audio-Adresse erreichen können. Bei VLANs, Reverse-Proxies oder ungeeigneter automatischer Adresswahl im Profil eine passende **Home-Assistant-Audio-Adresse** hinterlegen. Bei Sonos muss zusätzlich die vorhandene Sonos-Anbindung einschließlich ihrer Ansagefunktionen funktionieren. Piper muss als funktionierende TTS-Entität eingerichtet sein; eine bloß installierte, noch nicht konfigurierte Piper-Erweiterung reicht nicht.

Dynamische Sprachdateien liegen nur kurzzeitig im Arbeitsspeicher und sind über zufällige, nach fünf Minuten ablaufende Audio-Adressen abrufbar. Die Dateien werden nicht im öffentlichen statischen Asset-Ordner abgelegt. Das Deaktivieren der Durchsagen leert die Warteschlange und entfernt die Audio-Adressen. Bereits an Lautsprecher übergebene Audiodateien können am Gerät zu Ende laufen.

## Samsung Flip

Unter **DLRG Dülmen Integration → Samsung Flip** ein eingeschaltetes Display hinzufügen. IP/Hostname, MDC-ID und Port angeben. Die MDC-ID ist ein verpflichtendes Zahlen-Eingabefeld für ganze Zahlen von **0 bis 254**, ohne vorausgewählten Wert. Standardport: **1515/TCP**. Eine PIN nur bei TLS-gesichertem MDC eintragen.

| Entität / Aktion | Funktion |
| --- | --- |
| Media Player | Bestätigter Ein/Aus-Status, Ein/Aus, Lautstärke, Stummschaltung, Eingang |
| Displayzustand / Binärsensor | Aus, Startet oder Ein |
| Status aktualisieren | Manuelle Statusabfrage |
| Hintergrundbeleuchtung / Farbtemperatur | Optionale, standardmäßig deaktivierte Entitäten; nur bei erfolgreicher Abfrage verfügbar |
| Laufschrift / `samsungtv_mdc.set_ticker` | Optional, nur bei Unterstützung durch das Display |
| Diagnose | Verbindungsdaten mit ausgeblendeter Adresse und PIN |

Abfrageintervall unter **Konfigurieren**: 15–900 Sekunden. Verbindungsdaten unter **Neu konfigurieren**. Eine PIN wird nicht vorausgefüllt: weglassen behält sie; ausdrücklich ein leeres PIN-Feld absenden deaktiviert TLS.

- Display zur Ersteinrichtung einschalten und MDC über TCP aktivieren. Ein ausgeschaltetes oder unerreichbares Gerät wird nicht fälschlich als unterstützt eingerichtet.
- Ein Ping oder offener Port allein beweist keine gültige MDC-Verbindung. IP, Port, MDC-ID und Zugriff zwischen HA und Display prüfen.
- Bei abgelehntem Gesamtstatus versucht die Integration einzelne MDC-Abfragen. Abgelehnte optionale Funktionen blockieren die Kernsteuerung nicht.
- Bei Verbindungsverlust werden Entitäten nicht verfügbar. Ein fehlgeschlagener Schreibbefehl wird nicht automatisch wiederholt, weil er bereits am Gerät angekommen sein kann.
- Einschalten über MDC benötigt erreichbare Netzwerksteuerung im Standby. Wake-on-LAN wird nicht hinzugefügt.
- Die allgemeine Eingangsliste ist keine automatische Erkennung der tatsächlichen Anschlüsse. Browser-Startseite, Bildschirmübertragung und Firmwareänderung sind keine MDC-Funktionen dieser Erweiterung.
- Der in Version 0.1.2 behobene `NoneType.close`-Fehler bei nie geöffneten Verbindungen bleibt behoben.

## Logos

Das bereitgestellte DLRG-Dülmen-Logo steht im README mit 600 Pixel Breite sowie als Symbol und Logo in den `brand/`-Dateien für helle und dunkle Oberflächen. Kleine Symbole im Marketplace und in der Geräteauswahl teilen sich die Integrationsgrafik. Das ursprüngliche blaue Flip-Symbol bleibt unverändert im `assets/`-Ordner erhalten.

## Entwicklung und Prüfumfang

Mindestens Home Assistant **2026.2.3**, lokale Integrationslogos ab **2026.3**. Die automatisierten Tests verwenden Home Assistant **2026.2.3**, Python **3.13**, Node.js und FFmpeg. Eure konkrete HA-Version, Piper-Installation und Lautsprecher brauchen weiterhin einen Funktionstest.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install uv
.venv/bin/uv pip install --override tests/constraints.txt -r requirements_test.txt
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
npm ci --ignore-scripts
npm test
```

FFmpeg muss auf dem Testsystem installiert sein. Die Node-Abhängigkeiten dienen nur den Frontend-Tests. Die Karte selbst benötigt zur Laufzeit keine npm-Pakete und lädt keine Bibliotheken von einem CDN.

Getestet werden Display-Einrichtung und MDC-Verbindungsfehler, Profilpersistenz, Änderungen konkurrierender Konfigurationen, Berechtigungen, GroupAlarm-Auslösung und Duplikate, Audio-Dateien, HTTP-Bytebereiche, echte TTS-Schnittstelle mit Teststimme und FFmpeg, Lautstärke-Wiederherstellung, Durchsagen ohne Display sowie die Bedienung der Karte, ihres Dialogs und der vollständigen Browser-Vorhörfunktion. Dabei wird auch geprüft, dass Vorhören keinen Lautsprecher anspricht und anschließendes Senden exakt die geprüfte Audiodatei verwendet. Diese Prüfungen spielen keine echten Durchsagen auf eurer Anlage ab.

GitHub veröffentlicht neue Versions-Tags erst nach erfolgreichen Backend-Tests, Frontend-Tests und Hassfest. Frühere Kalender-Testversionen gegebenenfalls durch Auswahl des gewünschten Releases ersetzen.

Grundlage der Display-Steuerung: [gethnet/ha-samsungtv-mdc](https://github.com/gethnet/ha-samsungtv-mdc), MIT-Lizenz. Der ursprüngliche Copyright-Vermerk bleibt in `LICENSE` erhalten.

Technische Referenzen: [Sonos-Durchsagen](https://www.home-assistant.io/integrations/sonos/), [TTS](https://www.home-assistant.io/integrations/tts/), [Custom Cards](https://developers.home-assistant.io/docs/frontend/custom-ui/custom-card/), [lokale Integrationslogos](https://developers.home-assistant.io/blog/2026/02/24/brands-proxy-api/).
