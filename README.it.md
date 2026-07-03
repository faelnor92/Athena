# 🎛️ Athena — Assistente Multi-Agente Auto-Ospitato

![Release](https://img.shields.io/github/v/release/faelnor92/Athena?label=version&color=blue)
![CI](https://img.shields.io/github/actions/workflow/status/faelnor92/Athena/ci.yml?label=CI)
![License](https://img.shields.io/badge/license-Apache_2.0-blue.svg)

**Lingue:** [Français](README.fr.md) · [English](README.md) · [Español](README.es.md) · Italiano (questo file) · [Deutsch](README.de.md) · [中文](README.zh.md) · [日本語](README.ja.md)

**Parole chiave:** `multi-agent`, `ai-orchestrator`, `self-hosted`, `low-resource-llm`, `home-assistant`, `audiobook`, `writing-assistant`, `mcp-server`, `computer-use`, `docker-sandbox`

> [!WARNING]
> **Sviluppo attivo**: questo progetto evolve rapidamente. Aspettati bug, funzionalità sperimentali e possibili cambiamenti incompatibili. Contributi, feedback e segnalazioni di bug sono benvenuti!

Athena è un assistente IA auto-ospitato e un orchestratore multi-agente pensato per l'homelab: gira su hardware modesto con modelli locali (o le API cloud gratuite) e mette **tutto nell'interfaccia** — dalla procedura guidata del primo avvio all'ultima impostazione avanzata. Dashboard web con ufficio isometrico 3D, satelliti vocali (ESP32), laboratorio di scrittura con audiolibri multivoce, coding agentico con rollback automatico, integrazioni Home Assistant e MCP — e una vera sicurezza multi-utente (SSO, cifratura a riposo, quote, audit).

📖 **[Leggi la guida utente completa](docs/USER_GUIDE.it.md)** — disponibile in 7 lingue — per installare, configurare e padroneggiare Athena passo dopo passo.

## ✨ Funzionalità chiave

### 🧠 Orchestrazione e motore LLM
* **Multi-modello**: OpenAI, Anthropic, Gemini, Ollama, Groq, Mistral, Qwen, qualsiasi API locale compatibile OpenAI.
* **Scheduler di salute dei fornitori**: un fornitore saturo o guasto viene messo da parte *prima* della chiamata e il traffico va direttamente a una riserva sana — le tue quote gratuite formano un pool unificato.
* **Sciame**: instradamento semantico verso agenti specializzati (handoff), chiamate a strumenti in parallelo, sub-agenti, dibattiti tra agenti, pipeline rigide opzionali.
* **Isolamento delle attività**: stato isolato per esecuzione (ContextVars); le richieste parallele non interferiscono mai.

### 🛡️ Affidabilità e ripresa
* **Nulla si perde al riavvio**: le operazioni lunghe (revisione/traduzione di romanzi, esecuzioni di agenti) hanno checkpoint e **riprendono da dove erano rimaste**; un banner propone la ripresa all'avvio.
* **Modifiche al codice transazionali**: snapshot automatico prima delle modifiche del Programmatore; se i test restano rotti, **rollback** in un gesto (o automatico).
* **Competenze in prova**: gli strumenti auto-generati vengono testati alla creazione, poi passano un periodo *canary* — adottati solo dopo diversi successi reali.
* **Cockpit**: salute dei fornitori in diretta, cronologia delle esecuzioni con **replay** in un clic, telemetria di token e costi per utente.

### 🔐 Multi-utente e sicurezza
* **Autenticazione**: password + 2FA opzionale (TOTP), **SSO (OIDC)** configurabile dalla UI, registrazione su invito, sessioni scorrevoli con tetto assoluto.
* **Cifratura a riposo** (Fernet) di conversazioni e tracce; la chiave resta sotto il tuo controllo.
* **Salvaguardie**: CSP rigorosa (zero script inline), anti-SSRF (DNS rebinding), segreti oscurati nei log, anti-brute-force, limiti di frequenza (API e LLM), RBAC per strumento, **registro di audit nella UI**.
* **Human-in-the-loop**: le azioni sensibili (shell, cancellazioni, scritture di codice) richiedono la tua approvazione — nella UI, su Telegram o come **notifica push sul telefono**.
* **Isolamento per account**: memoria, calendario, liste, briefing, budget e chiavi LLM per utente; progetti condivisi con ruoli Lettore/Editor.

### 🌐 Interfaccia web (PWA, 7 lingue)
* **Procedura guidata al primo avvio**: collega la tua IA (con vero test di connessione), proteggi l'accesso, fatto.
* **Ufficio virtuale (isometrico 3D)**: visualizza lo sciame, gli agenti attivi, le animazioni di delega.
* **Tutto si configura nella UI**: ~150 impostazioni con ricerca in tempo reale, badge di riavvio, modalità esperto per il resto — niente più modifiche manuali al `.env`. Interfaccia e impostazioni tradotte in 7 lingue.
* **Mini-IDE integrato** (multi-scheda, live-reload) + finestra IDE staccabile per il secondo schermo; calendario, liste, terminale, galleria multimediale.
* **Notifiche push (PWA)**: approvazioni e fine delle attività lunghe sul telefono, senza Telegram.

### ✍️ Laboratorio di scrittura e audiolibro
* **Laboratorio romanzo**: **revisione** per capitoli (modifiche tracciate), **traduzione letteraria**, verifica di **coerenza** narrativa, rilevamento delle ripetizioni — come attività in background con progresso e ripresa.
* **Audiolibro multivoce** 🎧: narrazione e dialoghi vengono rilevati; ogni **personaggio può avere la propria voce** (assegnazione stabile per libro). Rilanciare dopo una correzione ri-sintetizza solo ciò che è cambiato (cache TTS per segmento).
* **Integrazione OnlyOffice** per modificare i tuoi .docx nel browser.

### 🧰 Strumenti ed estensibilità
* **Server MCP**: collega strumenti esterni senza programmare (connettore Home Assistant incluso).
* **Coding agentico**: strumenti git, navigazione del codice, esecuzione in sandbox Docker, loop di diagnostica, **sotto-attività parallele in worktree git isolati** e **preparazione di Pull Request** (il push resta umano).
* **Creazione di competenze al volo**: l'IA può programmare i propri strumenti — validati, auto-testati e messi alla prova prima dell'adozione.
* **Computer use**: browser headless ottimizzato per LLM; amministrazione **SSH multi-host**; ricerca web approfondita; generazione di immagini/video; trascrizione di riunioni.

### 🎨 AthenaDesign Studio
* Descrivi cosa vuoi; Athena genera e **mostra l'anteprima dal vivo** di HTML/CSS/JS, React, diagrammi Mermaid, ed esegue Python (PPTX, grafici) in sandbox Docker.
* Design system (importa il tuo brand da CSS o da un URL), annotazioni, cursori WYSIWYG, versioni, auto-correzione, esportazione PDF/PPTX/HTML e link di sola lettura.

### 🏠 Domotica e automazioni
* Integrazione nativa **Home Assistant** (stati, azioni) + **consapevolezza spaziale** a livello di stanza (follow-me).
* **Routine proattive**: pianificazione per utente, rilevamento delle abitudini («chiedi il meteo ogni mattina → routine?»), trigger webhook, integrazione profonda con **n8n**.
* **Briefing quotidiano *su misura***: ogni membro della famiglia spunta il contenuto del suo bollettino — meteo, agenda con **orari di partenza in base al traffico**, attività, spesa, email non lette, infrastruttura, avvisi.
* **Notifiche**: Telegram, Discord, Slack, Email, Webhook, Web Push.

### 💾 Memoria e apprendimento
* **RAG con citazioni**: indicizzazione semantica (ChromaDB); le risposte tratte dalla memoria **citano le fonti**.
* **Cartella della conoscenza sorvegliata**: lasciaci file di testo e Athena li impara automaticamente (modificato = ri-appreso, cancellato = dimenticato).
* **Grafo della conoscenza con igiene**: fatti duraturi con ri-conferma, risoluzione delle contraddizioni (vince il più recente) e decadimento temporale — la memoria resta pulita negli anni.
* **Distillazione dell'esperienza**: i resoconti delle attività passate vengono periodicamente fusi in una breve lista di lezioni azionabili.
* **Backup e ripristino**: tutto lo stato in un archivio.

### 🎙️ Assistente vocale (STT/TTS)
* **100% locale**: TTS veloce (Kokoro o qualsiasi motore HTTP, con **voce emotiva**), STT Whisper ottimizzato, wake word con barge-in.
* **Satelliti ESP32-S3**: i satelliti vocali ESPHome si collegano direttamente (senza Home Assistant), con generatore YAML (LED, wake word) nella UI.

## 🚀 Installazione rapida (1 riga)

**Linux / macOS**:
```bash
curl -sSL https://raw.githubusercontent.com/faelnor92/Athena/main/install.sh | bash
```

**Windows** (PowerShell):
```powershell
iwr -useb https://raw.githubusercontent.com/faelnor92/Athena/main/install.ps1 | iex
```

* **Alternativa Docker Compose**: `docker compose up -d --build`

**Avvio**: `athena start` o `python3 server.py`, poi apri 👉 **http://localhost:8000/** — la procedura guidata fa il resto.

### ⚙️ Deployment multi-worker (scalabilità)

<details>
<summary><b>Espandi i dettagli di scalabilità</b></summary>

Lo stato mutabile condiviso (account e quote, sessioni, routine, inviti, progetti condivisi, config per utente) è salvato in un database SQLite comune in modalità WAL (`athena_state.sqlite3`) con aggiornamenti atomici — quindi è **coerente tra più worker**:
```bash
uvicorn server:app --host 0.0.0.0 --port 8000 --workers 4
```
> [!NOTE]
> **RAG in multi-worker.** In mono-processo lo store vettoriale è embedded (ChromaDB locale). In multi-worker, imposta **`CHROMA_SERVER_HOST`** (+ `CHROMA_SERVER_PORT`): tutti i worker parlano allo stesso server ChromaDB (scritture concorrenti sicure). Il `docker-compose.yml` fornito include già questo servizio `chroma` e il suo cablaggio. Il resto dello stato è nativamente multi-worker.

</details>

### 🔒 Sicurezza in produzione

<details>
<summary><b>Espandi i dettagli di sicurezza e salvaguardie di produzione</b></summary>

- **TLS obbligatorio**: metti Athena dietro un reverse proxy HTTPS (Caddy, Nginx, Traefik). Il server emette **HSTS** automaticamente quando rileva HTTPS (`X-Forwarded-Proto: https`).
- **Chiave di cifratura fuori dal `.env`**: per resistere al furto di disco/backup, inietta `DB_ENCRYPTION_KEY` tramite variabile d'ambiente / gestore di segreti invece di lasciarla nel `.env` accanto ai database.
- **Header di sicurezza** attivi di default, inclusa una **CSP rigorosa** (zero script inline) — `SECURITY_HEADERS=false` per disattivare, `CONTENT_SECURITY_POLICY` per personalizzare.
- **Salvaguardie**: anti-brute-force (`LOGIN_MAX_FAILS`/`LOGIN_WINDOW_SECONDS`), rate limiting (`RATE_LIMIT_PER_MIN` per IP + `LLM_RATE_LIMIT_PER_MIN` per account), sessioni scorrevoli con tetto assoluto (`SESSION_ABSOLUTE_HOURS`), politica delle password, **registro di audit** (Impostazioni → Diagnostica) e **approvazione admin** delle automazioni create dagli account «user».
- **RBAC per strumento**: `ADMIN_ONLY_TOOLS="execute_bash_command,run_ssh_command,..."` riserva l'esecuzione di codice/comandi agli admin.
- **Supply chain**: avvisi Dependabot, analisi CodeQL, pip-audit bloccante (CVE correggibili) e scansione Trivy dell'immagine in CI; vedi [SECURITY.md](SECURITY.md) per segnalare vulnerabilità.
- **Container**: l'immagine gira come utente **non-root** con `HEALTHCHECK`. Audit di installazione: `bash scripts/security_scan.sh`.

</details>

### 📡 Osservabilità LLM (opzionale — OpenInference / Phoenix)

<details>
<summary><b>Espandi i dettagli di configurazione dell'osservabilità</b></summary>

Oltre al cockpit integrato (esecuzioni tracciate, uso, audit), Athena può esportare **tracce LLM standardizzate** (OpenInference / OpenTelemetry) verso **Phoenix** (Arize), un visualizzatore di tracce auto-ospitabile con valutazioni. Attivazione:
```bash
pip install -r requirements-observability.txt        # pacchetti opzionali
docker compose --profile observability up -d         # avvia Phoenix (UI: http://localhost:6006)
```
poi nel `.env`: `OPENINFERENCE_ENABLED=true` e `OTEL_EXPORTER_OTLP_ENDPOINT=http://phoenix:6006/v1/traces`. Disattivato di default, impatto nullo.

</details>

## 📄 Licenza

Distribuito sotto licenza **Apache 2.0** — vedi [LICENSE](LICENSE). Libero di usare, modificare e ridistribuire.
