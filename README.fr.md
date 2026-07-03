# 🎛️ Athena — Assistant Multi-Agents Auto-Hébergé

![Release](https://img.shields.io/github/v/release/faelnor92/Athena?label=version&color=blue)
![CI](https://img.shields.io/github/actions/workflow/status/faelnor92/Athena/ci.yml?label=CI)
![License](https://img.shields.io/badge/license-Apache_2.0-blue.svg)

**Langues :** Français (ce fichier) · [English](README.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md) · [中文](README.zh.md) · [日本語](README.ja.md)

**Mots-clés :** `multi-agent`, `ai-orchestrator`, `self-hosted`, `low-resource-llm`, `home-assistant`, `audiobook`, `writing-assistant`, `mcp-server`, `computer-use`, `docker-sandbox`

> [!WARNING]
> **Développement actif** : ce projet évolue vite. Attendez-vous à des bugs, des fonctionnalités expérimentales et de possibles changements cassants. Contributions, retours et rapports de bugs sont les bienvenus !

Athena est un assistant IA auto-hébergé et un orchestrateur multi-agents pensé pour le homelab : il tourne sur du matériel modeste avec des modèles locaux (ou les API cloud gratuites), et met **tout dans l'interface** — de l'assistant de premier lancement au dernier réglage avancé. Tableau de bord web avec bureau isométrique 3D, satellites vocaux (ESP32), atelier d'écriture avec livres audio multi-voix, codage agentique avec retour arrière automatique, intégrations Home Assistant et MCP — et une vraie sécurité multi-utilisateurs (SSO, chiffrement au repos, quotas, audit).

📖 **[Lire le guide utilisateur complet](docs/USER_GUIDE.md)** — disponible en 7 langues — pour installer, configurer et prendre en main Athena pas à pas.

## ✨ Fonctionnalités clés

### 🧠 Orchestration & moteur LLM
* **Multi-modèles** : OpenAI, Anthropic, Gemini, Ollama, Groq, Mistral, Qwen, toute API locale compatible OpenAI.
* **Scheduler de santé des fournisseurs** : un fournisseur saturé ou en panne est écarté *avant* l'appel, le trafic part directement sur un secours sain — vos quotas gratuits forment un pool unifié.
* **Essaim** : routage sémantique vers les agents spécialisés (handoffs), appels d'outils parallèles, sous-agents, débats inter-agents, pipelines rigides optionnels.
* **Isolation des tâches** : état isolé par run (ContextVars) ; les requêtes parallèles ne se marchent jamais dessus.

### 🛡️ Fiabilité & reprise
* **Rien ne se perd au redémarrage** : les opérations longues (révision/traduction de roman, runs d'agents) sont checkpointées et **reprennent où elles en étaient** ; un bandeau propose la reprise au démarrage.
* **Éditions de code transactionnelles** : snapshot automatique avant les modifications du Codeur ; si les tests restent cassés, **retour arrière** en un geste (ou automatique).
* **Compétences à l'essai** : les outils auto-générés sont testés à la création puis passent une période *canary* — adoptés seulement après plusieurs succès réels.
* **Cockpit** : santé des fournisseurs en direct, timeline des runs avec **rejeu** en un clic, télémétrie tokens & coûts par utilisateur.

### 🔐 Multi-utilisateurs & sécurité
* **Authentification** : mot de passe + 2FA optionnelle (TOTP), **SSO (OIDC)** configurable depuis l'UI, inscription sur invitation, sessions glissantes avec plafond absolu.
* **Chiffrement au repos** (Fernet) des conversations et traces ; la clé reste sous votre contrôle.
* **Garde-fous** : CSP stricte (zéro script inline), anti-SSRF (DNS rebinding), secrets caviardés dans les logs, anti-brute-force, rate limits (API et LLM), RBAC par outil, **journal d'audit dans l'UI**.
* **Human-in-the-loop** : les actions sensibles (shell, suppressions, écritures de code) demandent votre accord — dans l'UI, sur Telegram, ou en **notification push sur votre téléphone**.
* **Isolation par compte** : mémoire, agenda, listes, briefing, budget et clés LLM sont par utilisateur ; projets partagés avec rôles Lecteur/Éditeur.

### 🌐 Interface web (PWA, 7 langues)
* **Assistant de premier lancement** : connecter votre IA (avec un vrai test de connexion), sécuriser l'accès, c'est parti.
* **Bureau virtuel (isométrique 3D)** : visualisez l'essaim, les agents actifs, les animations de délégation.
* **Tout se règle dans l'UI** : ~150 réglages avec recherche en direct, badges « redémarrage requis », mode expert pour le reste — plus besoin d'éditer le `.env` à la main. Interface et réglages traduits en 7 langues.
* **Mini-IDE intégré** (multi-onglets, live-reload) + fenêtre IDE détachable pour un second écran ; agenda, listes, terminal, galerie de médias.
* **Notifications push (PWA)** : approbations et fins de tâches longues sur votre téléphone, sans Telegram.

### ✍️ Atelier d'écriture & livre audio
* **Atelier roman** : **révision** par chapitre (modifications suivies), **traduction littéraire**, vérification de **cohérence** narrative, détection des répétitions — en tâches de fond avec progression et reprise.
* **Livre audio multi-voix** 🎧 : narration et dialogues sont détectés ; chaque **personnage peut avoir sa propre voix** (attribution stable par livre). Relancer après une correction ne re-synthétise que ce qui a changé (cache TTS par segment).
* **Intégration OnlyOffice** pour éditer vos .docx dans le navigateur.

### 🧰 Outils & extensibilité
* **Serveurs MCP** : branchez des outils externes sans coder (connecteur Home Assistant vendorisé inclus).
* **Codage agentique** : outils git, navigation de code, exécution en sandbox Docker, boucle de diagnostics, **sous-tâches parallèles dans des worktrees git isolés**, et **préparation de Pull Request** (le push reste humain).
* **Création de compétences à la volée** : l'IA peut coder ses propres outils — validés, auto-testés et mis à l'essai avant adoption.
* **Computer use** : navigateur headless optimisé LLM ; administration **SSH multi-hôtes** ; recherche web approfondie ; génération d'images/vidéos ; transcription de réunions.

### 🎨 AthenaDesign Studio
* Décrivez ce que vous voulez ; Athena génère et **prévisualise en direct** du HTML/CSS/JS, du React, des diagrammes Mermaid, et exécute du Python (PPTX, graphiques) en sandbox Docker.
* Design system (importez votre charte depuis un CSS ou une URL), annotations, curseurs WYSIWYG, versions, auto-correction, export PDF/PPTX/HTML et liens de partage en lecture seule.

### 🏠 Domotique & automatisations
* Intégration **Home Assistant** native (états, actions) + **conscience spatiale** à la pièce près (follow-me).
* **Routines proactives** : planification par utilisateur, détection d'habitudes (« tu demandes la météo chaque matin → routine ? »), déclencheurs webhook, intégration **n8n** poussée.
* **Briefing quotidien *à la carte*** : chaque membre du foyer coche le contenu de son bulletin — météo, agenda avec **heures de départ selon le trafic**, tâches, courses, mails non lus, infrastructure, alertes.
* **Notifications** : Telegram, Discord, Slack, Email, Webhooks, Web Push.

### 💾 Mémoire & apprentissage
* **RAG avec citations** : indexation sémantique (ChromaDB) ; les réponses tirées de la mémoire **citent leurs sources**.
* **Dossier de connaissances surveillé** : posez-y des fichiers texte, Athena les apprend automatiquement (modifié = ré-appris, supprimé = oublié).
* **Graphe de connaissances avec hygiène** : faits durables avec re-confirmation, résolution des contradictions (le plus récent gagne) et décroissance temporelle — la mémoire reste propre au fil des années.
* **Distillation d'expérience** : les comptes-rendus de tâches passées sont périodiquement fusionnés en une courte liste de leçons actionnables.
* **Sauvegarde & restauration** : tout l'état en une archive.

### 🎙️ Assistant vocal (STT/TTS)
* **100 % local** : TTS rapide (Kokoro ou tout moteur HTTP, avec **voix émotionnelle**), STT Whisper optimisé, wake word avec barge-in.
* **Satellites ESP32-S3** : les satellites vocaux ESPHome se connectent en direct (sans Home Assistant), avec un générateur YAML (LED, wake word) dans l'UI.

## 🚀 Installation rapide (1 ligne)

**Linux / macOS** :
```bash
curl -sSL https://raw.githubusercontent.com/faelnor92/Athena/main/install.sh | bash
```

**Windows** (PowerShell) :
```powershell
iwr -useb https://raw.githubusercontent.com/faelnor92/Athena/main/install.ps1 | iex
```

* **Alternative Docker Compose** : `docker compose up -d --build`

**Démarrage** : `athena start` ou `python3 server.py`, puis ouvrez 👉 **http://localhost:8000/** — l'assistant de premier lancement prend le relais.

### ⚙️ Déploiement multi-workers (montée en charge)

<details>
<summary><b>Déplier les détails de montée en charge</b></summary>

L'état mutable partagé (comptes & quotas, sessions, routines, invitations, projets partagés, config par utilisateur) est stocké dans une base SQLite commune en mode WAL (`athena_state.sqlite3`) avec mises à jour atomiques — il est donc **cohérent entre plusieurs workers** :
```bash
uvicorn server:app --host 0.0.0.0 --port 8000 --workers 4
```
> [!NOTE]
> **RAG en multi-workers.** En mono-processus, le store vectoriel est embarqué (ChromaDB local). En multi-workers, définissez **`CHROMA_SERVER_HOST`** (+ `CHROMA_SERVER_PORT`) : tous les workers parlent alors au même serveur ChromaDB (écritures concurrentes sûres). Le `docker-compose.yml` fourni inclut déjà ce service `chroma` et son câblage. Tout le reste de l'état est nativement multi-workers.

</details>

### 🔒 Sécurité en production

<details>
<summary><b>Déplier les détails sécurité & garde-fous de production</b></summary>

- **TLS obligatoire** : placez Athena derrière un reverse proxy HTTPS (Caddy, Nginx, Traefik). Le serveur émet automatiquement **HSTS** quand il détecte HTTPS (`X-Forwarded-Proto: https`).
- **Clé de chiffrement hors `.env`** : pour résister au vol de disque/backup, injectez `DB_ENCRYPTION_KEY` via une variable d'environnement / un gestionnaire de secrets plutôt que de la laisser dans le `.env` à côté des bases.
- **En-têtes de sécurité** actifs par défaut, dont une **CSP stricte** (zéro script inline) — `SECURITY_HEADERS=false` pour désactiver, `CONTENT_SECURITY_POLICY` pour personnaliser.
- **Garde-fous** : anti-brute-force (`LOGIN_MAX_FAILS`/`LOGIN_WINDOW_SECONDS`), rate limiting (`RATE_LIMIT_PER_MIN` par IP + `LLM_RATE_LIMIT_PER_MIN` par compte), sessions glissantes avec plafond absolu (`SESSION_ABSOLUTE_HOURS`), politique de mots de passe, **journal d'audit** (Réglages → Diagnostic), et **approbation admin** des automatisations créées par les comptes « user ».
- **RBAC par outil** : `ADMIN_ONLY_TOOLS="execute_bash_command,run_ssh_command,..."` réserve l'exécution de code/commandes aux admins.
- **Chaîne d'approvisionnement** : alertes Dependabot, analyse CodeQL, pip-audit bloquant (CVE corrigeables) et scan Trivy de l'image en CI ; voir [SECURITY.md](SECURITY.md) pour signaler une vulnérabilité.
- **Conteneur** : l'image tourne en utilisateur **non-root** avec un `HEALTHCHECK`. Audit d'installation : `bash scripts/security_scan.sh`.

</details>

### 📡 Observabilité LLM (optionnelle — OpenInference / Phoenix)

<details>
<summary><b>Déplier les détails d'installation de l'observabilité</b></summary>

En plus du cockpit intégré (runs tracés, usage, audit), Athena peut exporter des **traces LLM standardisées** (OpenInference / OpenTelemetry) vers **Phoenix** (Arize), un visualiseur de traces auto-hébergeable avec évaluations. Activation :
```bash
pip install -r requirements-observability.txt        # paquets optionnels
docker compose --profile observability up -d         # démarre Phoenix (UI : http://localhost:6006)
```
puis dans `.env` : `OPENINFERENCE_ENABLED=true` et `OTEL_EXPORTER_OTLP_ENDPOINT=http://phoenix:6006/v1/traces`. Désactivé par défaut, impact nul.

</details>

## 📄 Licence

Distribué sous licence **Apache 2.0** — voir [LICENSE](LICENSE). Libre d'utilisation, de modification et de redistribution.
