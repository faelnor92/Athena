// Athena — i18n léger (sans dépendance).
// Le FR est la LANGUE DE BASE : le texte FR est celui codé en dur dans le HTML, capturé au
// premier passage. Les autres langues viennent des dictionnaires ci-dessous ; clé absente →
// repli sur le FR d'origine. Élément traduisible = attribut `data-i18n="cle"`.
// API : window.AthenaI18n.{ current(), setLang(l), apply(root), t(key) }.
(function () {
  "use strict";
  const STORE_KEY = "athena_lang";
  const SUPPORTED = ["fr", "en", "es", "it", "de", "zh", "ja"];

  // Dictionnaires (hors FR = base). Couvre pour l'instant la navigation principale (dock) ;
  // à étendre progressivement (les éléments sans traduction restent en FR — repli propre).
  const DICT = {
    en: { "dock.logs":"Logs","dock.redaction":"Writing","dock.settings":"Settings","tab.events":"👁️ Monitor (events)","tab.proxmox":"🖧 Proxmox", "dock.office":"Open Space","dock.cockpit":"Cockpit","dock.code":"Code","dock.design":"Design","dock.tasks":"Tasks","dock.more":"More","dock.graph":"Graph","dock.branches":"Branches","dock.memory":"Memory","dock.meeting":"Meetings","dock.console":"Console","dock.orchestrator":"Orchestrator",
      "group.agents":"Agents","group.connections":"Connections","group.system":"System","group.extensions":"Extensions",
      "tab.agents":"👤 Agents","tab.keys":"🔑 API Keys","tab.ssh":"🖥️ Terminal & SSH","tab.agenda":"📅 Calendar","tab.messaging":"📨 Messaging","tab.satellites":"🛰️ Voice satellites","tab.behavior":"⚙️ Behavior","tab.pricing":"💰 LLM Pricing","tab.users":"👥 Users","tab.doctor":"🩺 Diagnostics","tab.plugins":"🔌 Plugins","tab.mcp":"🧩 MCP servers","tab.routines":"🗓️ Routines","tab.workflows":"🛠️ Workflows","tab.knowledge":"📚 Knowledge" },
    es: { "dock.logs":"Registros","dock.redaction":"Escritura","dock.settings":"Ajustes","tab.events":"👁️ Vigía (eventos)","tab.proxmox":"🖧 Proxmox", "dock.office":"Open Space","dock.cockpit":"Cockpit","dock.code":"Código","dock.design":"Diseño","dock.tasks":"Tareas","dock.more":"Más","dock.graph":"Grafo","dock.branches":"Ramas","dock.memory":"Memoria","dock.meeting":"Reuniones","dock.console":"Consola","dock.orchestrator":"Orquestador",
      "group.agents":"Agentes","group.connections":"Conexiones","group.system":"Sistema","group.extensions":"Extensiones",
      "tab.agents":"👤 Agentes","tab.keys":"🔑 Claves API","tab.ssh":"🖥️ Terminal y SSH","tab.agenda":"📅 Agenda","tab.messaging":"📨 Mensajería","tab.satellites":"🛰️ Satélites de voz","tab.behavior":"⚙️ Comportamiento","tab.pricing":"💰 Precios LLM","tab.users":"👥 Usuarios","tab.doctor":"🩺 Diagnóstico","tab.plugins":"🔌 Plugins","tab.mcp":"🧩 Servidores MCP","tab.routines":"🗓️ Rutinas","tab.workflows":"🛠️ Workflows","tab.knowledge":"📚 Conocimiento" },
    it: { "dock.logs":"Log","dock.redaction":"Scrittura","dock.settings":"Impostazioni","tab.events":"👁️ Sentinella (eventi)","tab.proxmox":"🖧 Proxmox", "dock.office":"Open Space","dock.cockpit":"Cockpit","dock.code":"Codice","dock.design":"Design","dock.tasks":"Attività","dock.more":"Altro","dock.graph":"Grafo","dock.branches":"Rami","dock.memory":"Memoria","dock.meeting":"Riunioni","dock.console":"Console","dock.orchestrator":"Orchestratore",
      "group.agents":"Agenti","group.connections":"Connessioni","group.system":"Sistema","group.extensions":"Estensioni",
      "tab.agents":"👤 Agenti","tab.keys":"🔑 Chiavi API","tab.ssh":"🖥️ Terminale e SSH","tab.agenda":"📅 Calendario","tab.messaging":"📨 Messaggistica","tab.satellites":"🛰️ Satelliti vocali","tab.behavior":"⚙️ Comportamento","tab.pricing":"💰 Prezzi LLM","tab.users":"👥 Utenti","tab.doctor":"🩺 Diagnostica","tab.plugins":"🔌 Plugin","tab.mcp":"🧩 Server MCP","tab.routines":"🗓️ Routine","tab.workflows":"🛠️ Workflow","tab.knowledge":"📚 Conoscenza" },
    de: { "dock.logs":"Protokolle","dock.redaction":"Schreiben","dock.settings":"Einstellungen","tab.events":"👁️ Überwachung (Ereignisse)","tab.proxmox":"🖧 Proxmox", "dock.office":"Open Space","dock.cockpit":"Cockpit","dock.code":"Code","dock.design":"Design","dock.tasks":"Aufgaben","dock.more":"Mehr","dock.graph":"Graph","dock.branches":"Branches","dock.memory":"Speicher","dock.meeting":"Meetings","dock.console":"Konsole","dock.orchestrator":"Orchestrator",
      "group.agents":"Agenten","group.connections":"Verbindungen","group.system":"System","group.extensions":"Erweiterungen",
      "tab.agents":"👤 Agenten","tab.keys":"🔑 API-Schlüssel","tab.ssh":"🖥️ Terminal & SSH","tab.agenda":"📅 Kalender","tab.messaging":"📨 Messaging","tab.satellites":"🛰️ Sprachsatelliten","tab.behavior":"⚙️ Verhalten","tab.pricing":"💰 LLM-Preise","tab.users":"👥 Benutzer","tab.doctor":"🩺 Diagnose","tab.plugins":"🔌 Plugins","tab.mcp":"🧩 MCP-Server","tab.routines":"🗓️ Routinen","tab.workflows":"🛠️ Workflows","tab.knowledge":"📚 Wissen" },
    zh: { "dock.logs":"日志","dock.redaction":"写作","dock.settings":"设置","tab.events":"👁️ 监视（事件）","tab.proxmox":"🖧 Proxmox", "dock.office":"工作区","dock.cockpit":"驾驶舱","dock.code":"代码","dock.design":"设计","dock.tasks":"任务","dock.more":"更多","dock.graph":"图谱","dock.branches":"分支","dock.memory":"记忆","dock.meeting":"会议","dock.console":"控制台","dock.orchestrator":"编排器",
      "group.agents":"智能体","group.connections":"连接","group.system":"系统","group.extensions":"扩展",
      "tab.agents":"👤 智能体","tab.keys":"🔑 API 密钥","tab.ssh":"🖥️ 终端与 SSH","tab.agenda":"📅 日历","tab.messaging":"📨 消息","tab.satellites":"🛰️ 语音卫星","tab.behavior":"⚙️ 行为","tab.pricing":"💰 LLM 价格","tab.users":"👥 用户","tab.doctor":"🩺 诊断","tab.plugins":"🔌 插件","tab.mcp":"🧩 MCP 服务器","tab.routines":"🗓️ 例程","tab.workflows":"🛠️ 工作流","tab.knowledge":"📚 知识" },
    ja: { "dock.logs":"ログ","dock.redaction":"執筆","dock.settings":"設定","tab.events":"👁️ 監視（イベント）","tab.proxmox":"🖧 Proxmox", "dock.office":"オープンスペース","dock.cockpit":"コックピット","dock.code":"コード","dock.design":"デザイン","dock.tasks":"タスク","dock.more":"その他","dock.graph":"グラフ","dock.branches":"ブランチ","dock.memory":"メモリ","dock.meeting":"会議","dock.console":"コンソール","dock.orchestrator":"オーケストレーター",
      "group.agents":"エージェント","group.connections":"接続","group.system":"システム","group.extensions":"拡張",
      "tab.agents":"👤 エージェント","tab.keys":"🔑 API キー","tab.ssh":"🖥️ ターミナル & SSH","tab.agenda":"📅 カレンダー","tab.messaging":"📨 メッセージング","tab.satellites":"🛰️ 音声サテライト","tab.behavior":"⚙️ 動作","tab.pricing":"💰 LLM 料金","tab.users":"👥 ユーザー","tab.doctor":"🩺 診断","tab.plugins":"🔌 プラグイン","tab.mcp":"🧩 MCP サーバー","tab.routines":"🗓️ ルーティン","tab.workflows":"🛠️ ワークフロー","tab.knowledge":"📚 ナレッジ" }
  };

  // ── Réglages (panneau Comportement) — EN complet. Clés : set.<VAR> (label),
  // set.<VAR>.h (aide), setsec.<id> (titre de section). Autres langues : repli FR
  // (à étendre progressivement, comme le reste du fichier).
  Object.assign(DICT.en, {
    "setsec.exec": "Execution & guardrails", "setsec.security": "Security",
    "setsec.llmrel": "LLM reliability (timeouts, fallbacks, provider health)",
    "setsec.behavior": "Athena's behavior",
    "setsec.models": "Per-function models — global (chat · 🎨 Design · 🧩 Code are per-account in “My model & LLM keys”)",
    "setsec.memory": "Memory", "setsec.voice": "Voice",
    "setsec.skills": "Self-learned skills (trial period)", "setsec.vision": "Vision & screen",
    "setsec.home": "Home automation", "setsec.integrations": "External integrations (weather · traffic · home)",
    "setsec.coder": "Proactivity & Coder",

    "set.SANDBOX_MODE": "Execution sandbox", "set.SANDBOX_MODE.h": "Where code/commands run. “Docker” = isolated (recommended). “Local” = on the machine, no isolation.",
    "set.LLM_MAX_RETRIES": "Retries on LLM error", "set.LLM_MAX_RETRIES.h": "Attempts when the model fails (network, overload).",
    "set.SWARM_MAX_PARALLEL": "Parallel tasks (max)", "set.SWARM_MAX_PARALLEL.h": "How many tools/agents can work at the same time.",
    "set.SWARM_MAX_SECONDS": "Max time per request", "set.SWARM_MAX_SECONDS.h": "Maximum duration of one answer, in seconds. 0 = unlimited.",
    "set.SWARM_MAX_TOKENS": "Token budget per request", "set.SWARM_MAX_TOKENS.h": "Token cap per answer. 0 = unlimited.",
    "set.BUDGET_DAILY_LIMIT": "Daily budget alert (€)", "set.BUDGET_DAILY_LIMIT.h": "Warns you when today's cost exceeds this amount. 0 = disabled.",
    "set.AUTO_APPROVE_SENSITIVE": "Auto-approve sensitive actions", "set.AUTO_APPROVE_SENSITIVE.h": "If enabled, Athena runs risky actions (shell, deletions…) WITHOUT asking. Not recommended.",
    "set.SENSITIVE_TOOLS": "Sensitive tools list", "set.SENSITIVE_TOOLS.h": "Tools requiring confirmation (comma-separated). Empty = safe default list; “none” = disable all (not recommended).",
    "set.APPROVAL_TIMEOUT": "Approval timeout (s)", "set.APPROVAL_TIMEOUT.h": "Time allowed to confirm a sensitive action (Telegram/web) before it is dropped.",
    "set.APPROVAL_ASYNC": "Remote approvals (Telegram)", "set.APPROVAL_ASYNC.h": "Confirmation requests also go to Telegram/Matrix when you're away from the screen.",
    "set.ADMIN_ONLY_TOOLS": "Admin-only tools", "set.ADMIN_ONLY_TOOLS.h": "Tools forbidden to “user” accounts (comma-separated). Empty = none.",
    "set.ADMIN_PASSWORD": "Administrator password", "set.ADMIN_PASSWORD.h": "Protects access when Athena is exposed on the network. Empty = no password.",
    "set.HOST": "Listen interface", "set.HOST.h": "127.0.0.1 = this machine only. 0.0.0.0 = reachable from the local network.",
    "set.PORT": "Network port", "set.PORT.h": "Port Athena answers on (default 8000).",
    "set.ALLOWED_ORIGINS": "Allowed web origins (CORS)", "set.ALLOWED_ORIGINS.h": "Sites allowed to call the API (comma-separated). Empty = local use.",
    "set.SESSION_TTL_HOURS": "Login: inactivity window (h)", "set.SESSION_TTL_HOURS.h": "The session extends while you use Athena; after N idle hours you must log in again.",
    "set.SESSION_ABSOLUTE_HOURS": "Login: maximum duration (h)", "set.SESSION_ABSOLUTE_HOURS.h": "Hard cap of a session since login, even in continuous use (default 30 days).",
    "set.LOGIN_MAX_FAILS": "Anti-brute-force: max failures", "set.LOGIN_MAX_FAILS.h": "Login failures per IP before a temporary block.",
    "set.LOGIN_WINDOW_SECONDS": "Anti-brute-force: window (s)", "set.LOGIN_WINDOW_SECONDS.h": "Duration of the failure-counting window (and of the block).",
    "set.MIN_PASSWORD_LENGTH": "Minimum password length", "set.MIN_PASSWORD_LENGTH.h": "For accounts created/changed in Athena.",
    "set.MAX_UPLOAD_MB": "Max uploaded file size (MB)", "set.MAX_UPLOAD_MB.h": "Upload limit (documents, images).",
    "set.RATE_LIMIT_PER_MIN": "Max API requests /min/IP", "set.RATE_LIMIT_PER_MIN.h": "General anti-abuse guardrail. 0 = disabled.",
    "set.LLM_RATE_LIMIT_PER_MIN": "Max AI requests /min/account", "set.LLM_RATE_LIMIT_PER_MIN.h": "Caps LLM-consuming calls (anti wallet-drain if an account is compromised). 0 = disabled.",
    "set.TELEGRAM_REQUIRE_PAIRING": "Require Telegram pairing", "set.TELEGRAM_REQUIRE_PAIRING.h": "Requires approval before a Telegram account can talk to Athena.",
    "set.ACTIVE_WORKSPACE_DIR": "Working folder", "set.ACTIVE_WORKSPACE_DIR.h": "Where Athena reads/writes files. Empty = “workspace/” folder.",
    "set.LLM_REQUEST_TIMEOUT": "Per-request LLM timeout (s)", "set.LLM_REQUEST_TIMEOUT.h": "A slow endpoint fails fast instead of blocking the answer for minutes. 0 = no limit.",
    "set.LLM_MAX_TOKENS": "Max answer length (tokens)", "set.LLM_MAX_TOKENS.h": "Generation cap per LLM call.",
    "set.STREAM_TOKENS": "Live answer (streaming)", "set.STREAM_TOKENS.h": "Shows the answer as it is generated (minimal latency).",
    "set.SWARM_MAX_TURNS": "Max turns per request", "set.SWARM_MAX_TURNS.h": "Maximum reasoning/tool steps before a forced conclusion.",
    "set.SWARM_REPEAT_LIMIT": "Tool anti-repeat", "set.SWARM_REPEAT_LIMIT.h": "Max executions of the SAME identical tool call in one task (anti-loop). 0 = off.",
    "set.UTILITY_MODEL": "Utility model (internal tasks)", "set.UTILITY_MODEL.h": "Small model for fast internal decisions (summaries, extraction). Empty = fast model, else the agent's model.",
    "set.LLM_HEALTH_RL_COOLDOWN": "Cooldown after a 429 (s)", "set.LLM_HEALTH_RL_COOLDOWN.h": "A rate-limited provider is set aside for this long — Athena goes straight to a healthy fallback.",
    "set.LLM_HEALTH_COOLDOWN": "Cooldown after repeated failures (s)", "set.LLM_HEALTH_COOLDOWN.h": "How long a model is set aside after several consecutive errors.",
    "set.LLM_HEALTH_FAILS": "Failures before set-aside", "set.LLM_HEALTH_FAILS.h": "Consecutive errors before a model is temporarily set aside.",
    "set.TOOL_ROUTER": "Exposed-tools selection", "set.TOOL_ROUTER.h": "“Semantic” understands all languages and paraphrases (embeddings); “keywords” = simpler, FR/EN only.",
    "set.TOOL_FILTER_ENABLED": "Filter tools by relevance", "set.TOOL_FILTER_ENABLED.h": "Only exposes tools useful for the request (big token savings). A hidden tool stays executable.",
    "set.TOOL_FILTER_MIN": "Filter trigger threshold", "set.TOOL_FILTER_MIN.h": "The filter only kicks in above N available tools.",
    "set.AUTO_CONTINUE": "Act without waiting for “go ahead”", "set.AUTO_CONTINUE.h": "When Athena announces an action, it runs it directly (unless it asks you a question).",
    "set.AUTO_CONTINUE_MAX": "Max auto-continuations", "set.AUTO_CONTINUE_MAX.h": "Automatic re-prompts per turn (anti-loop).",
    "set.DELEGATION_ROUTER": "Route to the right agent", "set.DELEGATION_ROUTER.h": "Athena hands the task to the best specialist (Coder, Author…).",
    "set.AGENTS_FULL_TOOLS": "All tools for all agents", "set.AGENTS_FULL_TOOLS.h": "Every agent can access ALL tools (the relevance filter manages exposure). Disable to go back to per-agent tool lists (agents.yaml).",
    "set.AUTO_CRITIC": "Self-review of answers", "set.AUTO_CRITIC.h": "Athena re-reads and fixes its answer before giving it to you (slower, more reliable).",
    "set.USER_MODELING": "Evolving user profile", "set.USER_MODELING.h": "Athena remembers your preferences to personalize answers.",
    "set.SELF_IMPROVE": "Learning from experience", "set.SELF_IMPROVE.h": "Athena draws lessons from past tasks to improve over time.",
    "set.SELF_IMPROVE_SKILLS": "Auto-create/repair tools", "set.SELF_IMPROVE_SKILLS.h": "Athena can create new tools (validated) and repair broken ones.",
    "set.TOOL_SCRIPTS": "Tool chaining via script", "set.TOOL_SCRIPTS.h": "Lets Athena chain several tools in one script (complex tasks).",
    "set.PROMPT_CACHE": "Prompt cache", "set.PROMPT_CACHE.h": "Reuses context for speed / lower cost (Anthropic).",
    "set.EXPERIENCE_MAX": "Experience memories kept", "set.EXPERIENCE_MAX.h": "Number of experience reports kept for self-improvement.",
    "set.DOC_MAX_CHUNKS": "Max passages per document", "set.DOC_MAX_CHUNKS.h": "When analyzing a long document, how many passages at most.",
    "set.VISION_MODEL": "Vision (image analysis)", "set.VISION_MODEL.h": "Multimodal model that “sees” images (e.g. custom/chat-gemma).",
    "set.OCR_MODEL": "OCR (text from images/PDF)", "set.OCR_MODEL.h": "Transcribes text from scanned images/PDFs. Empty = the vision model above.",
    "set.DOCUMENT_MODEL": "Writing (revise/translate)", "set.DOCUMENT_MODEL.h": "Writing workshop (novels). Empty = Athena's model.",
    "set.FAST_MODEL": "Fast (internal micro-decisions)", "set.FAST_MODEL.h": "Small model for quick internal decisions. Empty = the agent's model.",
    "set.FALLBACK_MODELS": "Fallbacks (if the main model fails)", "set.FALLBACK_MODELS.h": "Models tried in order when the main one fails (comma-separated).",
    "set.MEMORY_MAX_MESSAGES": "Conversation compaction", "set.MEMORY_MAX_MESSAGES.h": "Beyond N messages, the conversation is summarized to stay fast. 0 = never.",
    "set.MEMORY_KEEP_RECENT": "Recent messages kept intact", "set.MEMORY_KEEP_RECENT.h": "How many recent messages are kept verbatim during compaction.",
    "set.GRAPH_AUTO_EXTRACT": "Graph memory: learn facts", "set.GRAPH_AUTO_EXTRACT.h": "Athena remembers durable facts from conversations (relations, preferences, places…).",
    "set.GRAPH_CONTEXT_INJECT": "Graph memory: use facts", "set.GRAPH_CONTEXT_INJECT.h": "Injects relevant “what I already know” at the start of each answer.",
    "set.GRAPH_FACT_TTL_DAYS": "Fact lifetime (days)", "set.GRAPH_FACT_TTL_DAYS.h": "A fact never re-confirmed for N days fades away (archived). Re-mentioned facts stay alive.",
    "set.GRAPH_CONSOLIDATE_HOURS": "Memory cleanup (hours)", "set.GRAPH_CONSOLIDATE_HOURS.h": "Consolidation frequency (duplicate merge, stale facts). 0 = disabled.",
    "set.GRAPH_MEMORY_MAX": "Max number of facts", "set.GRAPH_MEMORY_MAX.h": "Maximum size of the graph memory per user.",
    "set.RAG_WATCH_DIR": "Watched knowledge folder", "set.RAG_WATCH_DIR.h": "Any text file (txt, md, csv…) dropped here is learned automatically (changed = re-learned, deleted = forgotten). E.g. workspace/knowledge. Empty = off.",
    "set.RAG_WATCH_INTERVAL_MIN": "Folder scan frequency (min)", "set.RAG_WATCH_INTERVAL_MIN.h": "How often the watched folder is checked.",
    "set.EMBEDDING_PROVIDER": "Memory search engine", "set.EMBEDDING_PROVIDER.h": "“Local” works everywhere without setup. “Endpoint” = better search (e.g. bge-m3) if you have a server.",
    "set.EMBEDDING_MODEL": "Embedding model (if endpoint)", "set.EMBEDDING_MODEL.h": "E.g. bge-m3 or qwen3-embedding. Only used with the “Endpoint” engine.",
    "set.EMBEDDING_API_BASE": "Embeddings URL", "set.EMBEDDING_API_BASE.h": "Empty = reuses your main model URL (CUSTOM_LLM_API_BASE).",
    "set.VOICE_EMOTION_TAGS": "Emotional voice", "set.VOICE_EMOTION_TAGS.h": "Athena colors its voice by tone (joy, empathy…). TTS server and voice choice: Settings → 🛰️ Satellites.",
    "set.TTS_CACHE_MAX_MB": "Audio cache (MB)", "set.TTS_CACHE_MAX_MB.h": "Already-synthesized sentences are reused (regenerating an audiobook only redoes changed parts).",
    "set.AUDIOBOOK_VOICES": "Audiobook voices (JSON)", "set.AUDIOBOOK_VOICES.h": "🎧 button of the Writing tab. E.g. {\"narration\":\"af_heart\",\"dialogue\":\"am_adam\"} — or per-character: {\"narration\":\"…\",\"personnages\":{\"Alice\":\"af_nova\"},\"pool\":[\"am_adam\"]}. Empty = the configured TTS voice for everything.",
    "set.RUN_COMPLETED_NOTIFY": "Notify when long tasks finish", "set.RUN_COMPLETED_NOTIFY.h": "Pings you (Telegram/webhook/push) when a task started outside the live chat (routine, API, closed page) completes.",
    "set.RUN_COMPLETED_VOICE_MIN_S": "Voice announcement from (s)", "set.RUN_COMPLETED_VOICE_MIN_S.h": "A voice task longer than N seconds is announced on the satellite when done.",
    "set.SKILL_MIN_TOOL_CALLS": "Learning threshold", "set.SKILL_MIN_TOOL_CALLS.h": "A skill is only considered for substantial tasks (≥ N tool calls) — avoids noise.",
    "set.SKILL_CANARY_PROMOTE": "Successes before adoption", "set.SKILL_CANARY_PROMOTE.h": "A new skill is on trial: adopted for good after N successful real uses.",
    "set.SKILL_CANARY_MAX_FAILS": "Failures before removal", "set.SKILL_CANARY_MAX_FAILS.h": "A trial skill failing N times is removed automatically.",
    "set.COMPUTER_USE": "Screen capture", "set.COMPUTER_USE.h": "Lets Athena capture/analyze the screen. Useless on a headless server.",
    "set.PRESENCE_ENTITY": "Current room (Home Assistant)", "set.PRESENCE_ENTITY.h": "HA entity showing which room you're in (for follow-me). Empty = off.",
    "set.N8N_API_URL": "n8n — instance URL", "set.N8N_API_URL.h": "Root of your n8n (e.g. https://n8n.local), WITHOUT /api/v1. Enables workflow discovery/management.",
    "set.N8N_API_KEY": "n8n — API key", "set.N8N_API_KEY.h": "n8n → Settings → n8n API → Create API key. Mutations require your approval. Private host: add it to NET_GUARD_ALLOW_HOSTS.",
    "set.N8N_VERIFY_TLS": "n8n — verify TLS certificate", "set.N8N_VERIFY_TLS.h": "Only uncheck if your n8n uses self-signed HTTPS.",
    "set.N8N_WORKFLOWS": "Allowed webhook workflows (no API)", "set.N8N_WORKFLOWS.h": "Optional if the API is set up. JSON {\"name\": \"webhook url\"} for trigger_workflow.",
    "set.WEATHER_CITY": "City (weather)", "set.WEATHER_CITY.h": "Default city for weather and briefing. Empty = derived from the coordinates below if set.",
    "set.WEATHER_LAT": "Latitude (hyperlocal weather)", "set.WEATHER_LAT.h": "Precise position for block-level weather (e.g. 48.5839). Empty = city is used.",
    "set.WEATHER_LON": "Longitude (hyperlocal weather)", "set.WEATHER_LON.h": "Precise position (e.g. 7.7455). Set together with latitude.",
    "set.TOMTOM_API_KEY": "TomTom key (road traffic)", "set.TOMTOM_API_KEY.h": "Car travel time with jams + incidents. Free key at developer.tomtom.com.",
    "set.HOME_ADDRESS": "Home address (departure)", "set.HOME_ADDRESS.h": "Starting point for the briefing's DEPARTURE ALERTS (“leave at 6:26pm for your 7pm meeting”). Empty = weather city.",
    "set.DEPARTURE_BUFFER_MIN": "Buffer before departure (min)", "set.DEPARTURE_BUFFER_MIN.h": "Minutes added to the trip (getting ready, parking) to compute the departure time.",
    "set.HABIT_MINING": "Routine suggestions (habits)", "set.HABIT_MINING.h": "Athena spots your recurring same-time requests and offers to create routines.",
    "set.CODE_REVIEW": "Auto code review", "set.CODE_REVIEW.h": "After tests, the Coder re-reads its changes (security + quality) and fixes issues before concluding.",
    "set.SWARM_VERIFY_SOFT_LIMIT": "Verification attempts cap", "set.SWARM_VERIFY_SOFT_LIMIT.h": "Max test/verify attempts per task before a forced conclusion (anti-loop).",
    "set.SWARM_ROLLBACK_AFTER_FAILS": "Test failures before rollback", "set.SWARM_ROLLBACK_AFTER_FAILS.h": "After N consecutive test failures, the Coder is invited to undo its edits (auto snapshot taken before each edit series). 0 = never.",
    "set.SWARM_AUTO_ROLLBACK": "AUTOMATIC rollback", "set.SWARM_AUTO_ROLLBACK.h": "At the threshold above, edits are undone automatically (autonomous mode) instead of a suggestion.",
    "set.SANDBOX_ALLOW_NETWORK": "Network in the throwaway sandbox", "set.SANDBOX_ALLOW_NETWORK.h": "Allows network access to sandboxed code (pip install…). Off = maximum isolation.",
    "set.DEV_CONTAINER_NETWORK": "Dev container network (projects)", "set.DEV_CONTAINER_NETWORK.h": "The persistent Code-space container (git/pip/npm). “bridge” = network on, “none” = off.",
  });

  const LABELS = { fr:"Français", en:"English", es:"Español", it:"Italiano", de:"Deutsch", zh:"中文", ja:"日本語" };

  function detect() {
    try {
      const saved = localStorage.getItem(STORE_KEY);
      if (saved && SUPPORTED.includes(saved)) return saved;
      const nav = (navigator.language || "fr").slice(0, 2).toLowerCase();
      return SUPPORTED.includes(nav) ? nav : "fr";
    } catch (e) { return "fr"; }
  }
  let lang = detect();

  function t(key) {
    if (lang === "fr") return null;            // base : pas de surcharge
    const d = DICT[lang] || {};
    return Object.prototype.hasOwnProperty.call(d, key) ? d[key] : null;
  }

  function apply(root) {
    (root || document).querySelectorAll("[data-i18n]").forEach(function (el) {
      if (el._i18nFr === undefined) el._i18nFr = el.textContent;  // capture la base FR une fois
      const key = el.getAttribute("data-i18n");
      const v = t(key);
      el.textContent = (v != null) ? v : el._i18nFr;              // sinon repli FR d'origine
    });
  }

  function setLang(l) {
    if (!SUPPORTED.includes(l)) return;
    lang = l;
    try { localStorage.setItem(STORE_KEY, l); } catch (e) {}
    document.documentElement.setAttribute("lang", l);
    apply();
  }

  window.AthenaI18n = { current: function () { return lang; }, setLang: setLang, apply: apply, t: t, SUPPORTED: SUPPORTED, LABELS: LABELS };

  document.addEventListener("DOMContentLoaded", function () {
    document.documentElement.setAttribute("lang", lang);
    apply();
    // Câble un éventuel sélecteur de langue présent dans la page.
    const sel = document.getElementById("lang-select");
    if (sel) {
      sel.value = lang;
      sel.addEventListener("change", function () { setLang(sel.value); });
    }
  });
})();
