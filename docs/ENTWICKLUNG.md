# Entwicklung

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install uv
.venv/bin/uv pip install --override tests/constraints.txt -r requirements_test.txt
.venv/bin/ruff check .
.venv/bin/ruff format --check .
cargo build --manifest-path dlrg_duelmen_beta/Cargo.toml --locked
cargo test --manifest-path dlrg_duelmen_beta/Cargo.toml --locked
.venv/bin/pytest -q --timeout=30
npm ci --ignore-scripts
npm run check
npm run build
npm test
```

Das Testsystem verwendet Home Assistant 2026.2.3 / Python 3.13 und einen testweisen HTTP-Client-Override für die zu HA 2026.11+ passende pynina-Version. Der unterstützte Produktstand beginnt mit Home Assistant 2026.11. Die Tests prüfen native Konfigurationsabläufe, Übersetzungen, Entitäten und Geräteauslöser, simulierte BBK-HTTP-Antworten, CAP-Rücknahmen und Aktualisierungen, Filter, Fehlerbehandlung, Domain-Migration und die bestehende MDC-Steuerung. Sie ersetzen keinen Live-Test der BBK-Erreichbarkeit, eurer Firewall oder eurer Displays. Der vorbereitete GitHub-Workflow veröffentlicht die Manifestversion erst nach erfolgreichen Python-, Frontend- und Rust-Tests, App-Container-Builds sowie Hassfest. Beta-Versionen werden als Vorabversion ohne Latest-Markierung veröffentlicht. Die TypeScript-Oberfläche bündelt Lit lokal; jsdom wird nur für Tests verwendet. Neue Transporttests starten den tatsächlich gebauten Rust-Dienst und prüfen den Wechsel zu Python sowie die Archivkompatibilität.

Grundlage der Display-Steuerung: [gethnet/ha-samsungtv-mdc](https://github.com/gethnet/ha-samsungtv-mdc), MIT-Lizenz. Der ursprüngliche Copyright-Vermerk bleibt in `LICENSE` erhalten.

Technische Quellen: [Home Assistants NINA-Anbindung](https://www.home-assistant.io/integrations/nina/), [pynina](https://gitlab.com/DeerMaximum/pynina), [Dokumentation der BBK-Endpunkte durch bundesAPI](https://github.com/bundesAPI/nina-api), [Entity-Registry und Migration](https://contributors.home-assistant.io/core/integrations/entity-registry/).

[Zurück zur README](../README.md)
