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
