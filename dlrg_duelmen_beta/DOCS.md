# DLRG Dülmen Beta 0.4

Diese App führt die gemeinsame Alarmverarbeitung und Statistikberechnung in Rust aus.
Die passende Integration liegt im Beta-Paket unter `custom_components/dlrg_duelmen`.
Die App kopiert oder überschreibt keine Integration und verändert keine HA-Einstellungen.

1. In der DLRG-Seitenleiste **Beta-Einstellungen → Schlüssel erzeugen** wählen.
2. Den erzeugten Schlüssel in der Konfiguration dieser App unter `token` eintragen.
3. App speichern und starten.
4. In den Beta-Einstellungen die interne Adresse und denselben Schlüssel eintragen und
   **Rust verbinden** wählen. Bei lokaler Installation lautet die Adresse üblicherweise
   `http://local-dlrg-duelmen-beta:8099`. Den tatsächlichen Hostnamen zeigt die App-Infoseite.

Die Verarbeitung wechselt bei der nächsten regulären Profilaktualisierung. An Alarm- und
Statistiksensoren zeigt `backend_engine`, welcher Weg den letzten Stand verarbeitet hat.
Die Anzeige „Rust verbunden“ beschreibt die Verbindung, nicht die Erreichbarkeit von
GroupAlarm oder DIVERA.

Kein Port muss veröffentlicht werden. Der Schlüssel wird serverseitig geprüft und nicht
an andere HA-Benutzer ausgegeben. HTTP ist für das interne App-Netz vorgesehen; bei
Betrieb auf einem anderen Rechner HTTPS über einen geeigneten Reverse-Proxy verwenden.

**Zurück:** In der DLRG-Seitenleiste **Python-Betrieb** wählen oder diese App stoppen.
Die Integration verarbeitet weiterhin über Python. Zum vollständigen Rückwechsel das
beiliegende 0.3.2-Paket installieren und HA neu starten. Profile und Archive werden nicht gelöscht.
