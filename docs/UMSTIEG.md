# Umstieg von samsungtv_mdc

Der Domainwechsel benötigt einen bewussten Umstieg. Vorher ein Home-Assistant-Backup anlegen. Alte Display-Einträge **vor der Übernahme nicht löschen**.

1. Die aktuelle Version installieren und Home Assistant neu starten. Die neuen Dateien müssen unter `/config/custom_components/dlrg_duelmen/` liegen.
2. In **Integration hinzufügen → DLRG Dülmen Integration** erscheint bei vorhandenen alten Display-Einträgen zusätzlich **Bestehendes Display übernehmen**.
3. Das alte Display auswählen. Verbindungseinstellungen und Optionen werden übernommen. Registrierte Entitäts-IDs, benutzerdefinierte Namen, Symbole und Gerätekennungen bleiben erhalten. Erst nach der Registry-Übernahme wird der alte Konfigurationseintrag entfernt. Das Display darf für die Übernahme ausgeschaltet sein; seine Netzwerkverbindung wird anschließend regulär erneut versucht.
4. Für weitere alte Displays wiederholen. Existiert kein alter Display-Eintrag, **Samsung Flip** wählen und neu einrichten.
5. Eigene Aktionen von `samsungtv_mdc.set_ticker` auf **`dlrg_duelmen.set_ticker`** ändern. Automationen mit übernommenen Entitäts-IDs können diese weiterverwenden. Explizit gespeicherte alte Konfigurationseintrags-IDs müssen auf den neuen Eintrag zeigen.
6. Falls die frühere Installation noch einen Ordner `/config/custom_components/samsungtv_mdc/` hinterlassen hat, diesen nach erfolgreicher Übernahme aller Displays entfernen und erneut neu starten. Die neue Version benötigt ihn nicht.

Alte Durchsageneinträge werden beim ersten Einrichten einer Funktion der neuen Integration entfernt. Automatisch verwaltete Ressourcen der alten Durchsagenkarte werden aus den Dashboard-Ressourcen entfernt. Bereits platzierte Karten bitte selbst aus den betreffenden Dashboards löschen. Bei YAML-verwalteten Ressourcen muss auch deren alter Karteneintrag selbst entfernt werden; die Integration schreibt keine YAML-Dateien um. Die gespeicherten Ansageprofile unter `.storage` werden als Sicherung beibehalten, aber nicht mehr geladen oder ausgeführt.

[Zurück zur README](../README.md)
