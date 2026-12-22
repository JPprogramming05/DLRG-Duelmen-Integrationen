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
