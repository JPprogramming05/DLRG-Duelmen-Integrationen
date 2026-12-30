# 0.4.0b3

- Leere DLRG-Seitenleistenansicht behoben: Home Assistant kann die Verbindung vor dem Einfügen des Panels in die Seite setzen, ohne dass der Zugriff auf den noch fehlenden Render-Bereich abbricht.
- Panel und enthaltene Karten erhalten beim ersten Rendern sowie bei späteren Zustandsänderungen die Home-Assistant-Verbindung. Regressionstests bilden die Startreihenfolge und das erneute Einfügen des Panels nach.
- Frontend neu gebaut und Ressourcen-Version auf 0.4.0b3 erhöht. Der optionale Rust-Dienst bleibt unverändert auf App-Version 0.4.0b1.

# 0.4.0b2

- Samsung MDC: Modell- und eingangsabhängige GET-Erkennung mit begrenzten Abfrageblöcken, auch bei Displays, die beim Start ausgeschaltet sind.
- Neue Entitäten nach erfolgreichem Lesen: Temperatur, Hardwarezustand, Betriebsstunden, Bildschirmgröße, Netzwerk-Standby, Helligkeit, Kontrast, Quelle, Bild-/Ton-/Energiesparmodus, Quellenwechsel, Tastensperre und URL-Launcher-Adresse.
- Diagnosesensor und Knopf zum Wiederholen der Erkennung. Diagnoseexport unterscheidet bestätigte, abgelehnte, ungültige und nicht beantwortete Befehle; keine abgefragten URLs oder Seriennummern im Export.
- Die Abfrage verändert keine Displayeinstellungen. Schreibbefehle nur bei ausdrücklich betätigten Kontrollen; einzelne Quell- und Modusoptionen können vom Modell abgelehnt werden.

# 0.4.0b1

Beta 0.4: TypeScript/Lit-Seitenleiste und optionaler Rust-Dienst für gemeinsame Alarme, Jahresstatistik und CSV. Python-Fallback bei Ausfall, unveränderte Konfigurationseinträge und v1-Archive. Anbieter- und Geräteanbindungen bleiben zunächst in Python. Installation und Rückwechsel siehe BETA_0.4.md.

# 0.3.2

- Einstellungsdialog des Alarmdisplays repariert: Der Fehler „Handler AlarmOptionsFlow doesn't support step alarmdisplay“ beim Öffnen entfällt.
- Name und GroupAlarm-/DIVERA-Quellen lassen sich wieder in bestehenden Alarmdisplay-Profilen ändern. Einträge, Gerätezuordnungen und gespeicherte Einstellungen bleiben erhalten.
- Regressionstests für das Öffnen, Speichern und die Eingabeprüfung des Alarmdisplay-Dialogs sowie die Schrittnavigation aller Einstellungsdialoge ergänzt.

# 0.3.1

- Alarmstatistik mit dauerhaften lokalen Jahresarchiven vom 01.01. bis 31.12., ohne automatische Löschung und unabhängig vom HA-Recorder ergänzt.
- Verfügbare historische Alarme aus den geladenen GroupAlarm-/DIVERA-Daten werden übernommen. Eindeutige Anbieter-IDs verhindern Doppelzählungen bei Abrufen und Neustarts.
- Checkbox „Probealarme ausschließen“, bearbeitbare Stichwörter und Kategorien ergänzt. Die Checkbox berücksichtigt auch gekennzeichnete ältere Alarme; Alarmdisplay und Auslöser bleiben unabhängig davon.
- Dashboard-Karte „DLRG Alarmstatistik“ mit Jahresauswahl, Monats-, Wochen-, Stunden- und Kategorieauswertung sowie CSV-Export ergänzt. Native Sensoren für Tag, Monat und Jahr bereitgestellt.
- Reine Terminanzeige für vorhandene HA-Kalender oder iCal-Abonnements ergänzt. Keine eigene Ausbildungs- oder Teilnehmerplanung.
- Dashboard-Karte „DLRG Nächster Termin“ mit Titelfilter, Datum, Uhrzeit, Ort, Tagesabstand und optionaler Beschreibung ergänzt. Wiederholungen, ganztägige und abgesagte Termine berücksichtigt.
- Optionale Seitenleiste „DLRG Dülmen“ mit Übersicht, Statistik und Einstellungen ergänzt. Schreibzugriffe erfordern Administratorrechte, private Kalenderlinks werden nicht über die Oberfläche oder Diagnosedaten ausgegeben.
- Beide neuen Karten werden automatisch registriert. README und Einrichtungsdokumentation erweitert.

# 0.3.0

- GroupAlarm vollständig als Modul unter `custom_components/dlrg_duelmen/modules/groupalarm` aufgenommen: Organisationen, Alarmdetails, Rückmeldungen, Termine und Abfrageintervalle.
- DIVERA auf Basis von DiveraControl ergänzt: API-Key/Login, Einheiten und Nutzer, echte Alarmstichwörter, Alarmdetails, Kalender, Positionen, Verfügbarkeiten sowie Status- und Fahrzeugaktionen gemäß Kontoberechtigung.
- Gemeinsames Alarmdisplay mit auswählbaren Quellen, nativen Sensoren und vier Geräteauslösern für Automationen.
- Dashboard-Karte „DLRG Alarmdisplay“ mit visuellem Editor, Quellenauswahl über das Profil und Navigation zwischen offenen Alarmen.
- Bekannte Alarme bleiben bei Quellenausfällen sichtbar; Verbindungsfehler werden nicht als Entwarnung behandelt. Kein Wiederholen vorhandener Alarme beim Start des gemeinsamen Profils.
- Neue Karte wird wie die NINA-Karten automatisch als Dashboard-Ressource und Frontend-Modul geladen. Keine zusätzliche Seitenleiste.
- Bestehende README-Struktur beibehalten, Funktionsliste und Beschreibungen ergänzt. Lizenzen und Quellen der übernommenen Module dokumentiert.

# 0.2.4

- NINA-Karten für den aktuellen geräte-/entitätsbasierten Karteneditor registriert. Die drei Varianten werden für den NINA-Warnsensor und zugehörige Sensoren desselben Geräts als Community-Vorschläge angeboten.
- Alte Durchsagenkarte aus der browserseitigen Kartenauswahl entfernt. Die gemeinsam mit Home Assistant verwendete Kartenliste bleibt dabei erhalten.
- Verbliebene Durchsagen-Ressourcen auch bei absoluten URLs und manuell kopierten Dateipfaden bereinigt. Andere Kartenressourcen und bereits platzierte Dashboard-Karten bleiben unverändert.
- Nachträgliche Registrierung der alten Karte durch eine noch installierte Samsung-Integration wird beim Laden dieser Integration erneut bereinigt.
- Zusätzliche Tests für den neuen Karteneditor, zugehörige Entitäten, alte Registrierungen und die Startreihenfolge. Der 120-Sekunden-Abruf und die drei Layouts bleiben erhalten.

# 0.2.3

- Drei NINA-Dashboard-Karten: waagerechte Ampel (Grün/Gelb/Rot), senkrechte Ampel (Rot/Gelb/Grün) und senkrechte Ampel mit Ort und Warnungsdetails rechts daneben.
- Auswahl des Warngebiets im visuellen Karteneditor. Alle Varianten werden als eigene Karten in der Kartenauswahl angeboten und öffnen beim Anklicken die Entitätsdetails.
- Ampelzuordnung: keine passende Warnung = Grün, gering/mäßig = Gelb, schwer/extrem = Rot. Fehlende, unvollständige oder unbekannte Warnungsdaten und eine unterbrochene HA-Verbindung werden neutral dargestellt.
- Auswertung der höchsten Warnstufe aller passenden Meldungen, unabhängig von der eingestellten Sortierung. Berücksichtigt die Filter des ausgewählten Warngebiets.
- Automatische Registrierung des JavaScript-Moduls als Dashboard-Ressource und Frontend-Modul. Aktualisiert vorhandene Einträge und lässt fremde Ressourcen und YAML-Dateien unverändert.
- Abruf amtlicher Warnungen auf alle 120 Sekunden umgestellt. Die Karten verwenden die vorhandenen Home-Assistant-Zustände und verursachen keine zusätzlichen BBK-Abfragen.
- README neu gefasst: Zweck und Hinweis, Installation, Funktionen. Ausführliche Umstiegs- und Entwicklungshinweise stehen in eigenen Dokumenten.
- Zusätzliche Tests für Kartenvarianten, Zustände, Editor, sichere Textdarstellung und native Ressourcen-Auslieferung.

# 0.2.2

- Hauptintegration und Installationsordner auf `dlrg_duelmen` umgestellt. Samsung-Display-Steuerung bleibt enthalten.
- Neue Funktion „Amtliche Warnungen (NINA)“ mit Ortssuche, Auswahl des zugehörigen Warnkreises, Mindestwarnstufe, CAP-Kategorien und Sortierung nach Warnstufe oder Aktualität.
- Direkter Abruf der BBK-Warnungen und CAP-Details von `warnung.bund.de`, ohne API-Schlüssel, im Fünf-Minuten-Intervall. Ortszuordnung über das amtliche Verzeichnis mit pynina, wie in Home Assistants NINA-Anbindung.
- Warnstatus, Anzahl, erste Überschrift, höchste Warnstufe und Aktualisieren-Schaltfläche als native Entitäten. Warntexte, Handlungsanweisungen und Verweise als Attribute.
- Geräteauslöser für neue und geänderte Warnungen sowie „keine passende Warnung mehr“. Keine Wiederholung vorhandener Meldungen beim Start; Abfragefehler werden nicht als Entwarnung behandelt.
- CAP-Test-/Übungsmeldungen und abgelaufene Meldungen ausgeschlossen; Aktualisierungen und Rücknahmen anhand ihrer Referenzen verarbeitet.
- Durchsagen, Sprachausgabe, Gongs und Dashboard-Karte entfernt. Alte Durchsageneinträge und automatisch verwaltete Kartenressourcen werden beim ersten Einrichten der neuen Integration entfernt. Gespeicherte Profile bleiben als Sicherung erhalten.
- Übernahmeassistent für bestehende Samsung-Display-Einträge mit Erhalt registrierter Entitäts- und Gerätekennungen. Aktionsnamen wechseln auf `dlrg_duelmen`; Umstiegshinweise im README beachten.
- Neue Home-Assistant-Tests für Einrichtung, Ortswechsel, Filter, API-Fehler, Geräteauslöser und Registry-Migration. Voraussetzung: Home Assistant 2026.11 oder neuer.

# 0.2.1

- Dashboard-Karte zusätzlich als native Lovelace-Modulressource registriert. Vorhandene lokale Ressourcen werden auf die neue Version aktualisiert und doppelte Einträge dieser Karte bereinigt; fremde Ressourcen und YAML-Dateien bleiben erhalten.
- Explizite Menübeschriftungen für Samsung Flip und Durchsagen verhindern leere Auswahlzeilen bei fehlenden oder veralteten Übersetzungen.
- Eigener Menüschritt für die Funktionsauswahl, damit dort kein alter Display-Einrichtungstext erscheint.
- Durchsagen werden direkt durch die Auswahl aktiviert; die zusätzliche leere Bestätigungsseite entfällt. Bestehende Durchsageneinträge und Profile bleiben erhalten.
- Zusätzliche Tests prüfen echte Dashboard-Ressourcen, Updates, YAML-Modus, HTTP-Auslieferung der JavaScript-Datei und geladene Menüübersetzungen.

# 0.2.0

- Neue Dashboard-Karte „DLRG Durchsagen“ mit Einrichtungsdialog und gespeicherten Ansageprofilen. Kein zusätzlicher Seitenleisten-Tab.
- Wahl von Lautsprechern, vorhandener TTS-Stimme (z. B. Piper), Text, Lautstärke und Wiedergabemodus.
- Fünf eigene Eingangstöne mit Browser-Vorschau; Gong und Sprache werden zu einer WAV-Datei zusammengefügt.
- Vollständige Vorhörfunktion im Browser ohne Lautsprecherausgabe; danach kann exakt die geprüfte Audiodatei gesendet werden, auch wenn sich GroupAlarm-Daten zwischenzeitlich ändern.
- Optionale serverseitige GroupAlarm-Automatik über vorhandene Home-Assistant-Entitäten, mit Meldungs-/Auslöseattribut, Platzhaltern, Duplikatprüfung und Mindestabstand.
- Begrenzte Ansagewarteschlange, geschützte Profilverwaltung, Berechtigungsprüfung und kurzlebige Audio-Adressen.
- Durchsagen können unabhängig von einer Samsung-Display-Verbindung aktiviert werden. Die Integration heißt wieder DLRG Dülmen Integration; das Einrichtungsmenü enthält Samsung Flip und Durchsagen.
- Automatische Kartenbereitstellung, zusätzliche Backend-/Frontend-Tests und Audio-Rundlaufprüfung mit Home Assistants TTS-Schnittstelle und FFmpeg.

# 0.1.2

- Absturz beim Schließen eines nie geöffneten oder bereits geschlossenen MDC-Clients behoben.
- Verbindungs-Timeouts, abgewiesene Verbindungen und fehlende Netzwerkroute werden im Einrichtungsdialog korrekt als Verbindungsfehler angezeigt.
- Abgebrochene Verbindungsversuche behalten ihre Abbruchmeldung; die Bereinigung verdeckt den ursprünglichen Fehler nicht mehr.
- Sechs Regressionstests verwenden die echte MDC-Bibliothek mit simulierten Netzwerkfehlern statt eines vollständig ersetzten MDC-Geräts.
- Einrichtungshinweise zu eingeschaltetem Display und aktiviertem MDC über TCP ergänzt.

# 0.1.1

- Neues Versionsschema mit identischer Versionsnummer im Manifest und GitHub-Release.
- DLRG-Dülmen-Logo in der README proportional auf 600 Pixel Breite skaliert.
- Aktive Integrationssymbole und Logos durch das bereitgestellte DLRG-Dülmen-Logo ersetzt, auch für dunkle Darstellung.
- Ursprüngliches blaues Flip-Symbol unverändert im Assets-Ordner aufbewahrt.
- Name der konkreten Geräteintegration: Samsung Flip. Marketplace-Name bleibt DLRG Dülmen Integrationen.
- Veröffentlichung eines neuen Versions-Tags erst nach erfolgreichen Tests und Hassfest.

# 2026.12.2

- Repository, Dokumentation und Support-Links auf `DLRG-Duelmen-Integrationen` aktualisiert.
- Sichtbarer Name in Home Assistant und HACS: DLRG Dülmen Integrationen.
- Bestehende technische Domain und Gerätezuordnungen bleiben erhalten.
- Display-ID als verpflichtendes Zahlen-Eingabefeld (0–254, ganze Zahlen), ohne vorausgewählten Wert bei neuen Displays.
- Eigenes Logo unverändert erhalten und zusätzliche Varianten für dunkle Darstellung eingebunden.
- Update- und Cache-Hinweise für die Logoanzeige dokumentiert.

# 2026.12.1

- Name in Home Assistant und HACS: Samsung Flip Integration.
- Eigenes Logo in lokalen Brand-Assets, Anzeige ab HA 2026.3.
- Kompatible technische Domain `samsungtv_mdc` beibehalten.
- PIN-Feld, deutsche und englische Dialoge, konsistente Sekundenintervalle.
- PIN bei Neukonfiguration geschützt beibehalten; doppelte Reloads entfernt.
- Einrichtungsprüfung mit gesonderter Behandlung von TLS, MDC-Ablehnung und Netzwerkfehlern.
- Status-Fallback auf einzelne Befehle für Geräte ohne kombinierten Status.
- Optionale Signage-Funktionen blockieren die Kernsteuerung nicht.
- Verbindungsverlust erzeugt Nichtverfügbarkeit statt scheinbar aktueller Altdaten.
- Schreibfehler werden gemeldet; unbestätigte Befehle werden nicht wiederholt.
- Sockets bei Timeout, Abbruch, fehlgeschlagener Einrichtung und Entladen schließen.
- Laufschrift auf Textplattform verschoben; Ein/Aus-Binärsensor eingebunden.
- Diagnosedaten mit geschwärzter Adresse und PIN.
- Automatisierte Home-Assistant-Tests, lokaler TCP-Protokollsimulator und CI.
