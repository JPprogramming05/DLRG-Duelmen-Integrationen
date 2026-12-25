# Entwicklung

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

Das Testsystem verwendet Home Assistant 2026.2.3 / Python 3.13 und einen testweisen HTTP-Client-Override für die zu HA 2026.11+ passende pynina-Version. Der unterstützte Produktstand beginnt mit Home Assistant 2026.11. Die Tests prüfen native Konfigurationsabläufe, Übersetzungen, Entitäten und Geräteauslöser, simulierte BBK-HTTP-Antworten, CAP-Rücknahmen und Aktualisierungen, Filter, Fehlerbehandlung, Domain-Migration und die bestehende MDC-Steuerung. Sie ersetzen keinen Live-Test der BBK-Erreichbarkeit, eurer Firewall oder eurer Displays. GitHub veröffentlicht die Manifestversion erst nach erfolgreichen Python- und Frontend-Tests sowie Hassfest. Die Karten laufen ohne zusätzliche JavaScript-Bibliotheken; jsdom wird nur für die Tests verwendet.

Grundlage der Display-Steuerung: [gethnet/ha-samsungtv-mdc](https://github.com/gethnet/ha-samsungtv-mdc), MIT-Lizenz. Der ursprüngliche Copyright-Vermerk bleibt in `LICENSE` erhalten.

Technische Quellen: [Home Assistants NINA-Anbindung](https://www.home-assistant.io/integrations/nina/), [pynina](https://gitlab.com/DeerMaximum/pynina), [Dokumentation der BBK-Endpunkte durch bundesAPI](https://github.com/bundesAPI/nina-api), [Entity-Registry und Migration](https://contributors.home-assistant.io/core/integrations/entity-registry/).

[Zurück zur README](../README.md)
