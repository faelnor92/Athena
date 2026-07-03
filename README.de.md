# 🎛️ Athena — Selbstgehosteter Multi-Agenten-Assistent

![Release](https://img.shields.io/github/v/release/faelnor92/Athena?label=version&color=blue)
![CI](https://img.shields.io/github/actions/workflow/status/faelnor92/Athena/ci.yml?label=CI)
![License](https://img.shields.io/badge/license-Apache_2.0-blue.svg)

**Sprachen:** [Français](README.fr.md) · [English](README.md) · [Español](README.es.md) · [Italiano](README.it.md) · Deutsch (diese Datei) · [中文](README.zh.md) · [日本語](README.ja.md)

**Stichwörter:** `multi-agent`, `ai-orchestrator`, `self-hosted`, `low-resource-llm`, `home-assistant`, `audiobook`, `writing-assistant`, `mcp-server`, `computer-use`, `docker-sandbox`

> [!WARNING]
> **Aktive Entwicklung**: Dieses Projekt entwickelt sich schnell. Rechne mit Bugs, experimentellen Funktionen und möglichen Breaking Changes. Beiträge, Feedback und Fehlerberichte sind sehr willkommen!

Athena ist ein selbstgehosteter KI-Assistent und Multi-Agenten-Orchestrator fürs Homelab: Er läuft auf bescheidener Hardware mit lokalen Modellen (oder kostenlosen Cloud-APIs) und bringt **alles in die Oberfläche** — vom Ersteinrichtungs-Assistenten bis zur letzten erweiterten Einstellung. Web-Dashboard mit isometrischem 3D-Büro, Sprachsatelliten (ESP32), Schreibstudio mit mehrstimmigen Hörbüchern, agentisches Coding mit automatischem Rollback, Home-Assistant- und MCP-Integrationen — plus echte Mehrbenutzer-Sicherheit (SSO, Verschlüsselung im Ruhezustand, Kontingente, Audit).

📖 **[Vollständigen Benutzerleitfaden lesen](docs/USER_GUIDE.de.md)** — in 7 Sprachen verfügbar — um Athena Schritt für Schritt zu installieren, zu konfigurieren und zu meistern.

## ✨ Hauptfunktionen

### 🧠 Orchestrierung & LLM-Engine
* **Multi-Modell**: OpenAI, Anthropic, Gemini, Ollama, Groq, Mistral, Qwen, jede OpenAI-kompatible lokale API.
* **Anbieter-Gesundheits-Scheduler**: Ausgelastete oder ausgefallene Anbieter werden *vor* dem Aufruf beiseitegelegt, der Verkehr geht direkt an eine gesunde Reserve — deine Gratis-Kontingente wirken wie ein gemeinsamer Pool.
* **Schwarm**: semantisches Routing zu spezialisierten Agenten (Handoffs), parallele Werkzeugaufrufe, Sub-Agenten, Agenten-Debatten, optionale starre Pipelines.
* **Aufgaben-Isolation**: pro Lauf isolierter Zustand (ContextVars); parallele Anfragen stören sich nie.

### 🛡️ Zuverlässigkeit & Fortsetzen
* **Beim Neustart geht nichts verloren**: Lange Vorgänge (Roman-Überarbeitung/-Übersetzung, Agenten-Läufe) haben Checkpoints und **setzen dort fort, wo sie unterbrochen wurden**; ein Banner bietet die Fortsetzung beim Start an.
* **Transaktionale Code-Änderungen**: automatischer Snapshot vor den Änderungen des Coders; bleiben die Tests rot, **Rollback** mit einem Griff (oder automatisch).
* **Fähigkeiten auf Probe**: Selbst erzeugte Werkzeuge werden bei der Erstellung getestet und durchlaufen eine *Canary*-Phase — übernommen erst nach mehreren echten Erfolgen.
* **Cockpit**: Anbieter-Gesundheit live, Lauf-Zeitleiste mit Ein-Klick-**Replay**, Token- & Kosten-Telemetrie pro Nutzer.

### 🔐 Mehrbenutzer & Sicherheit
* **Authentifizierung**: Passwort + optionale 2FA (TOTP), **SSO (OIDC)** aus der UI konfigurierbar, Registrierung nur auf Einladung, gleitende Sitzungen mit harter Obergrenze.
* **Verschlüsselung im Ruhezustand** (Fernet) für Gespräche und Traces; der Schlüssel bleibt unter deiner Kontrolle.
* **Leitplanken**: strikte CSP (keine Inline-Skripte), Anti-SSRF (DNS-Rebinding), Geheimnis-Schwärzung in Logs, Anti-Brute-Force, Rate-Limits (API und LLM), RBAC pro Werkzeug, **Audit-Log in der UI**.
* **Human-in-the-Loop**: Sensible Aktionen (Shell, Löschungen, Code-Schreibzugriffe) brauchen deine Freigabe — in der UI, auf Telegram oder als **Push-Benachrichtigung auf dem Handy**.
* **Isolation pro Konto**: Gedächtnis, Kalender, Listen, Briefing, Budget und LLM-Schlüssel sind pro Nutzer; geteilte Projekte mit Leser/Editor-Rollen.

### 🌐 Web-UI (PWA, 7 Sprachen)
* **Ersteinrichtungs-Assistent**: KI verbinden (mit echtem Verbindungstest), Zugang absichern, fertig.
* **Virtuelles Büro (isometrisch 3D)**: Schwarm, aktive Agenten und Delegations-Animationen visualisieren.
* **Alles in der UI konfigurierbar**: ~150 Einstellungen mit Live-Suche, Neustart-Badges, Expertenmodus für den Rest — kein manuelles `.env`-Editieren mehr. Oberfläche und Einstellungen in 7 Sprachen übersetzt.
* **Eingebaute Mini-IDE** (Multi-Tab, Live-Reload) + abdockbares IDE-Fenster für den Zweitbildschirm; Kalender, Listen, Terminal, Mediengalerie.
* **Push-Benachrichtigungen (PWA)**: Freigaben und das Ende langer Aufgaben auf dem Handy, ohne Telegram.

### ✍️ Schreibstudio & Hörbuch
* **Roman-Werkstatt**: kapitelweise **Überarbeitung** (nachverfolgte Änderungen), **literarische Übersetzung**, narrative **Kohärenz**-Prüfung, Wiederholungs-Erkennung — als Hintergrund-Jobs mit Fortschritt und Fortsetzung.
* **Mehrstimmiges Hörbuch** 🎧: Erzählung und Dialoge werden erkannt; jede **Figur kann ihre eigene Stimme** bekommen (stabile Zuordnung pro Buch). Ein Neustart nach einer Korrektur synthetisiert nur das Geänderte neu (TTS-Cache pro Segment).
* **OnlyOffice-Integration** zum Bearbeiten deiner .docx im Browser.

### 🧰 Werkzeuge & Erweiterbarkeit
* **MCP-Server**: externe Werkzeuge ohne Programmierung anschließen (Home-Assistant-Konnektor enthalten).
* **Agentisches Coding**: Git-Werkzeuge, Code-Navigation, Docker-Sandbox-Ausführung, Diagnose-Feedback-Schleife, **parallele Teilaufgaben in isolierten Git-Worktrees** und **Pull-Request-Vorbereitung** (das Pushen bleibt menschlich).
* **Fähigkeiten on-the-fly**: Die KI kann eigene Werkzeuge programmieren — validiert, selbstgetestet und auf Probe vor der Übernahme.
* **Computer Use**: LLM-optimierter Headless-Browser; **SSH-Multi-Host**-Administration; tiefe Web-Recherche; Bild-/Videogenerierung; Meeting-Transkription.

### 🎨 AthenaDesign Studio
* Beschreibe, was du willst; Athena generiert und zeigt **live Vorschauen** von HTML/CSS/JS, React, Mermaid-Diagrammen und führt Python (PPTX, Diagramme) in einer Docker-Sandbox aus.
* Design-System (Marke aus CSS oder URL importieren), Anmerkungen, WYSIWYG-Regler, Versionen, Auto-Korrektur, PDF/PPTX/HTML-Export und Nur-Lese-Freigabelinks.

### 🏠 Smart Home & Automatisierungen
* Native **Home-Assistant**-Integration (Zustände, Aktionen) + **räumliches Bewusstsein** auf Zimmerebene (Follow-me).
* **Proaktive Routinen**: Planung pro Nutzer, Gewohnheits-Erkennung („du fragst jeden Morgen nach dem Wetter → Routine?“), Webhook-Trigger, tiefe **n8n**-Integration.
* **Tägliches Briefing *à la carte***: Jedes Haushaltsmitglied hakt an, was sein Morgenbulletin enthält — Wetter, Termine mit **verkehrsabhängigen Abfahrtszeiten**, Aufgaben, Einkäufe, ungelesene Mails, Infrastruktur, Alarme.
* **Benachrichtigungen**: Telegram, Discord, Slack, E-Mail, Webhooks, Web Push.

### 💾 Gedächtnis & Lernen
* **RAG mit Quellenangaben**: semantische Indexierung (ChromaDB); Antworten aus dem Gedächtnis **nennen ihre Quellen**.
* **Überwachter Wissensordner**: Textdateien hineinlegen, Athena lernt sie automatisch (geändert = neu gelernt, gelöscht = vergessen).
* **Wissensgraph mit Hygiene**: dauerhafte Fakten mit Re-Bestätigung, Widerspruchsauflösung (das Jüngste gewinnt) und zeitlichem Verblassen — das Gedächtnis bleibt über Jahre sauber.
* **Erfahrungs-Destillation**: Berichte vergangener Aufgaben werden periodisch zu einer kurzen Liste umsetzbarer Lehren verschmolzen.
* **Backup & Wiederherstellung**: der gesamte Zustand in einem Archiv.

### 🎙️ Sprachassistent (STT/TTS)
* **100 % lokal**: schnelles TTS (Kokoro oder jede HTTP-Engine, mit **emotionaler Stimme**), optimiertes Whisper-STT, Wake Word mit Barge-in.
* **ESP32-S3-Satelliten**: ESPHome-Sprachsatelliten verbinden sich direkt (ohne Home Assistant), mit YAML-Generator (LEDs, Wake Word) in der UI.

## 🚀 Schnellinstallation (1 Zeile)

**Linux / macOS**:
```bash
curl -sSL https://raw.githubusercontent.com/faelnor92/Athena/main/install.sh | bash
```

**Windows** (PowerShell):
```powershell
iwr -useb https://raw.githubusercontent.com/faelnor92/Athena/main/install.ps1 | iex
```

* **Docker-Compose-Alternative**: `docker compose up -d --build`

**Start**: `athena start` oder `python3 server.py`, dann öffne 👉 **http://localhost:8000/** — der Ersteinrichtungs-Assistent übernimmt.

### ⚙️ Multi-Worker-Deployment (Skalierung)

<details>
<summary><b>Skalierungs-Details ausklappen</b></summary>

Gemeinsam genutzter veränderlicher Zustand (Konten & Kontingente, Sitzungen, Routinen, Einladungen, geteilte Projekte, Konfiguration pro Nutzer) liegt in einer gemeinsamen SQLite-Datenbank im WAL-Modus (`athena_state.sqlite3`) mit atomaren Updates — also **konsistent über mehrere Worker**:
```bash
uvicorn server:app --host 0.0.0.0 --port 8000 --workers 4
```
> [!NOTE]
> **RAG im Multi-Worker-Modus.** Im Einzelprozess ist der Vektorspeicher eingebettet (lokales ChromaDB). Für Multi-Worker setze **`CHROMA_SERVER_HOST`** (+ `CHROMA_SERVER_PORT`): Alle Worker sprechen dann mit demselben ChromaDB-Server (sichere parallele Schreibzugriffe). Die mitgelieferte `docker-compose.yml` enthält diesen `chroma`-Dienst samt Verkabelung bereits. Der restliche Zustand ist nativ multi-worker-sicher.

</details>

### 🔒 Produktions-Sicherheit

<details>
<summary><b>Sicherheits-Details & Leitplanken für die Produktion ausklappen</b></summary>

- **TLS erforderlich**: Setze Athena hinter einen HTTPS-Reverse-Proxy (Caddy, Nginx, Traefik). Der Server sendet automatisch **HSTS**, wenn er HTTPS erkennt (`X-Forwarded-Proto: https`).
- **Verschlüsselungsschlüssel außerhalb der `.env`**: Um Disk-/Backup-Diebstahl zu widerstehen, injiziere `DB_ENCRYPTION_KEY` per Umgebungsvariable / Secret-Manager, statt ihn in der `.env` neben den Datenbanken zu lassen.
- **Sicherheits-Header** standardmäßig aktiv, inklusive **strikter CSP** (keine Inline-Skripte) — `SECURITY_HEADERS=false` zum Deaktivieren, `CONTENT_SECURITY_POLICY` zum Anpassen.
- **Leitplanken**: Anti-Brute-Force (`LOGIN_MAX_FAILS`/`LOGIN_WINDOW_SECONDS`), Rate-Limiting (`RATE_LIMIT_PER_MIN` pro IP + `LLM_RATE_LIMIT_PER_MIN` pro Konto), gleitende Sitzungen mit absoluter Obergrenze (`SESSION_ABSOLUTE_HOURS`), Passwort-Richtlinie, **Audit-Log** (Einstellungen → Diagnose) und **Admin-Freigabe** von Automatisierungen, die „user“-Konten erstellen.
- **RBAC pro Werkzeug**: `ADMIN_ONLY_TOOLS="execute_bash_command,run_ssh_command,..."` beschränkt Code-/Befehlsausführung auf Admins.
- **Lieferkette**: Dependabot-Alarme, CodeQL-Analyse, blockierendes pip-audit (behebbare CVEs) und Trivy-Image-Scan in der CI; siehe [SECURITY.md](SECURITY.md) zum Melden von Schwachstellen.
- **Container**: Das Image läuft als **Non-Root**-Nutzer mit `HEALTHCHECK`. Installations-Audit: `bash scripts/security_scan.sh`.

</details>

### 📡 LLM-Observability (optional — OpenInference / Phoenix)

<details>
<summary><b>Observability-Einrichtungsdetails ausklappen</b></summary>

Zusätzlich zum eingebauten Cockpit (getrackte Läufe, Nutzung, Audit) kann Athena **standardisierte LLM-Traces** (OpenInference / OpenTelemetry) an **Phoenix** (Arize) exportieren, einen selbst hostbaren Trace-Viewer mit Auswertungen. Aktivierung:
```bash
pip install -r requirements-observability.txt        # optionale Pakete
docker compose --profile observability up -d         # startet Phoenix (UI: http://localhost:6006)
```
dann in der `.env`: `OPENINFERENCE_ENABLED=true` und `OTEL_EXPORTER_OTLP_ENDPOINT=http://phoenix:6006/v1/traces`. Standardmäßig deaktiviert, ohne Auswirkung.

</details>

## 📄 Lizenz

Verteilt unter der **Apache-2.0**-Lizenz — siehe [LICENSE](LICENSE). Frei zu nutzen, zu ändern und weiterzugeben.
