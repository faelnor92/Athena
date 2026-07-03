# 🎛️ Athena — Asistente Multi-Agente Auto-Alojado

![Release](https://img.shields.io/github/v/release/faelnor92/Athena?label=version&color=blue)
![CI](https://img.shields.io/github/actions/workflow/status/faelnor92/Athena/ci.yml?label=CI)
![License](https://img.shields.io/badge/license-Apache_2.0-blue.svg)

**Idiomas:** [Français](README.fr.md) · [English](README.md) · Español (este archivo) · [Italiano](README.it.md) · [Deutsch](README.de.md) · [中文](README.zh.md) · [日本語](README.ja.md)

**Palabras clave:** `multi-agent`, `ai-orchestrator`, `self-hosted`, `low-resource-llm`, `home-assistant`, `audiobook`, `writing-assistant`, `mcp-server`, `computer-use`, `docker-sandbox`

> [!WARNING]
> **Desarrollo activo**: este proyecto evoluciona rápido. Espera bugs, funciones experimentales y posibles cambios incompatibles. ¡Contribuciones, comentarios e informes de errores son bienvenidos!

Athena es un asistente de IA auto-alojado y un orquestador multi-agente pensado para el homelab: funciona en hardware modesto con modelos locales (o las API cloud gratuitas) y pone **todo en la interfaz** — del asistente de primer arranque al último ajuste avanzado. Panel web con oficina isométrica 3D, satélites de voz (ESP32), taller de escritura con audiolibros multivoz, programación agéntica con reversión automática, integraciones Home Assistant y MCP — y una verdadera seguridad multiusuario (SSO, cifrado en reposo, cuotas, auditoría).

📖 **[Lee la guía de usuario completa](docs/USER_GUIDE.es.md)** — disponible en 7 idiomas — para instalar, configurar y dominar Athena paso a paso.

## ✨ Funciones clave

### 🧠 Orquestación y motor LLM
* **Multi-modelo**: OpenAI, Anthropic, Gemini, Ollama, Groq, Mistral, Qwen, cualquier API local compatible con OpenAI.
* **Planificador de salud de proveedores**: un proveedor saturado o caído se aparta *antes* de la llamada y el tráfico va directo a un respaldo sano — tus cuotas gratuitas actúan como un pool unificado.
* **Enjambre**: enrutado semántico hacia agentes especializados (handoffs), llamadas a herramientas en paralelo, sub-agentes, debates entre agentes, pipelines rígidos opcionales.
* **Aislamiento de tareas**: estado aislado por ejecución (ContextVars); las peticiones paralelas nunca interfieren.

### 🛡️ Fiabilidad y reanudación
* **Nada se pierde al reiniciar**: las operaciones largas (revisión/traducción de novelas, ejecuciones de agentes) tienen checkpoints y **se reanudan donde quedaron**; un banner ofrece reanudar al arrancar.
* **Ediciones de código transaccionales**: snapshot automático antes de los cambios del Programador; si los tests siguen rotos, **reversión** en un gesto (o automática).
* **Habilidades a prueba**: las herramientas auto-generadas se testean al crearse y pasan un período *canary* — adoptadas solo tras varios éxitos reales.
* **Cockpit**: salud de proveedores en directo, cronología de ejecuciones con **repetición** en un clic, telemetría de tokens y costes por usuario.

### 🔐 Multiusuario y seguridad
* **Autenticación**: contraseña + 2FA opcional (TOTP), **SSO (OIDC)** configurable desde la UI, registro por invitación, sesiones deslizantes con tope absoluto.
* **Cifrado en reposo** (Fernet) de conversaciones y trazas; la clave queda bajo tu control.
* **Salvaguardas**: CSP estricta (cero scripts inline), anti-SSRF (DNS rebinding), secretos censurados en logs, anti-fuerza-bruta, límites de tasa (API y LLM), RBAC por herramienta, **registro de auditoría en la UI**.
* **Human-in-the-loop**: las acciones sensibles (shell, borrados, escritura de código) requieren tu aprobación — en la UI, por Telegram o como **notificación push en tu teléfono**.
* **Aislamiento por cuenta**: memoria, agenda, listas, briefing, presupuesto y claves LLM por usuario; proyectos compartidos con roles Lector/Editor.

### 🌐 Interfaz web (PWA, 7 idiomas)
* **Asistente de primer arranque**: conecta tu IA (con prueba real de conexión), asegura el acceso, listo.
* **Oficina virtual (isométrica 3D)**: visualiza el enjambre, los agentes activos, las animaciones de delegación.
* **Todo se configura en la UI**: ~150 ajustes con búsqueda en vivo, insignias de reinicio, modo experto para el resto — sin editar el `.env` a mano. Interfaz y ajustes traducidos a 7 idiomas.
* **Mini-IDE integrado** (multi-pestaña, live-reload) + ventana IDE separable para segunda pantalla; agenda, listas, terminal, galería de medios.
* **Notificaciones push (PWA)**: aprobaciones y finales de tareas largas en tu teléfono, sin Telegram.

### ✍️ Taller de escritura y audiolibro
* **Taller de novela**: **revisión** por capítulos (cambios controlados), **traducción literaria**, verificación de **coherencia** narrativa, detección de repeticiones — como tareas de fondo con progreso y reanudación.
* **Audiolibro multivoz** 🎧: narración y diálogos se detectan; cada **personaje puede tener su propia voz** (asignación estable por libro). Relanzar tras una corrección solo re-sintetiza lo cambiado (caché TTS por segmento).
* **Integración OnlyOffice** para editar tus .docx en el navegador.

### 🧰 Herramientas y extensibilidad
* **Servidores MCP**: conecta herramientas externas sin programar (conector Home Assistant incluido).
* **Programación agéntica**: herramientas git, navegación de código, ejecución en sandbox Docker, bucle de diagnósticos, **subtareas paralelas en worktrees git aislados** y **preparación de Pull Request** (el push sigue siendo humano).
* **Creación de habilidades al vuelo**: la IA puede programar sus propias herramientas — validadas, auto-testeadas y a prueba antes de adoptarse.
* **Computer use**: navegador headless optimizado para LLM; administración **SSH multi-host**; investigación web profunda; generación de imágenes/vídeo; transcripción de reuniones.

### 🎨 AthenaDesign Studio
* Describe lo que quieres; Athena genera y **previsualiza en vivo** HTML/CSS/JS, React, diagramas Mermaid, y ejecuta Python (PPTX, gráficos) en sandbox Docker.
* Design system (importa tu marca desde CSS o una URL), anotaciones, controles WYSIWYG, versiones, auto-corrección, exportación PDF/PPTX/HTML y enlaces de solo lectura.

### 🏠 Domótica y automatizaciones
* Integración nativa de **Home Assistant** (estados, acciones) + **conciencia espacial** por habitación (follow-me).
* **Rutinas proactivas**: planificación por usuario, detección de hábitos («pides el clima cada mañana → ¿rutina?»), disparadores webhook, integración profunda con **n8n**.
* **Briefing diario *a la carta***: cada miembro del hogar marca el contenido de su boletín — clima, agenda con **horas de salida según el tráfico**, tareas, compras, correos sin leer, infraestructura, alertas.
* **Notificaciones**: Telegram, Discord, Slack, Email, Webhooks, Web Push.

### 💾 Memoria y aprendizaje
* **RAG con citas**: indexación semántica (ChromaDB); las respuestas sacadas de la memoria **citan sus fuentes**.
* **Carpeta de conocimiento vigilada**: deja archivos de texto y Athena los aprende automáticamente (modificado = re-aprendido, borrado = olvidado).
* **Grafo de conocimiento con higiene**: hechos duraderos con re-confirmación, resolución de contradicciones (gana el más reciente) y decaimiento temporal — la memoria se mantiene limpia con los años.
* **Destilación de experiencia**: los informes de tareas pasadas se fusionan periódicamente en una breve lista de lecciones accionables.
* **Copia de seguridad y restauración**: todo el estado en un archivo.

### 🎙️ Asistente de voz (STT/TTS)
* **100 % local**: TTS rápido (Kokoro o cualquier motor HTTP, con **voz emocional**), STT Whisper optimizado, wake word con barge-in.
* **Satélites ESP32-S3**: los satélites de voz ESPHome se conectan directamente (sin Home Assistant), con generador YAML (LED, wake word) en la UI.

## 🚀 Instalación rápida (1 línea)

**Linux / macOS**:
```bash
curl -sSL https://raw.githubusercontent.com/faelnor92/Athena/main/install.sh | bash
```

**Windows** (PowerShell):
```powershell
iwr -useb https://raw.githubusercontent.com/faelnor92/Athena/main/install.ps1 | iex
```

* **Alternativa Docker Compose**: `docker compose up -d --build`

**Arranque**: `athena start` o `python3 server.py`, luego abre 👉 **http://localhost:8000/** — el asistente de primer arranque hace el resto.

### ⚙️ Despliegue multi-worker (escalado)

<details>
<summary><b>Desplegar detalles de escalado</b></summary>

El estado mutable compartido (cuentas y cuotas, sesiones, rutinas, invitaciones, proyectos compartidos, config por usuario) se guarda en una base SQLite común en modo WAL (`athena_state.sqlite3`) con actualizaciones atómicas — es **coherente entre varios workers**:
```bash
uvicorn server:app --host 0.0.0.0 --port 8000 --workers 4
```
> [!NOTE]
> **RAG en multi-worker.** En mono-proceso el almacén vectorial es embebido (ChromaDB local). En multi-worker, define **`CHROMA_SERVER_HOST`** (+ `CHROMA_SERVER_PORT`): todos los workers hablan con el mismo servidor ChromaDB (escrituras concurrentes seguras). El `docker-compose.yml` incluido ya trae este servicio `chroma` y su cableado. El resto del estado es multi-worker de forma nativa.

</details>

### 🔒 Seguridad en producción

<details>
<summary><b>Desplegar detalles de seguridad y salvaguardas de producción</b></summary>

- **TLS obligatorio**: pon Athena detrás de un reverse proxy HTTPS (Caddy, Nginx, Traefik). El servidor emite **HSTS** automáticamente al detectar HTTPS (`X-Forwarded-Proto: https`).
- **Clave de cifrado fuera del `.env`**: para resistir el robo de disco/backup, inyecta `DB_ENCRYPTION_KEY` mediante variable de entorno / gestor de secretos en lugar de dejarla en el `.env` junto a las bases.
- **Cabeceras de seguridad** activas por defecto, incluida una **CSP estricta** (cero scripts inline) — `SECURITY_HEADERS=false` para desactivar, `CONTENT_SECURITY_POLICY` para personalizar.
- **Salvaguardas**: anti-fuerza-bruta (`LOGIN_MAX_FAILS`/`LOGIN_WINDOW_SECONDS`), rate limiting (`RATE_LIMIT_PER_MIN` por IP + `LLM_RATE_LIMIT_PER_MIN` por cuenta), sesiones deslizantes con tope absoluto (`SESSION_ABSOLUTE_HOURS`), política de contraseñas, **registro de auditoría** (Ajustes → Diagnóstico) y **aprobación admin** de las automatizaciones creadas por cuentas «user».
- **RBAC por herramienta**: `ADMIN_ONLY_TOOLS="execute_bash_command,run_ssh_command,..."` reserva la ejecución de código/comandos a los admins.
- **Cadena de suministro**: alertas Dependabot, análisis CodeQL, pip-audit bloqueante (CVE corregibles) y escaneo Trivy de la imagen en CI; ver [SECURITY.md](SECURITY.md) para reportar vulnerabilidades.
- **Contenedor**: la imagen corre como usuario **no-root** con `HEALTHCHECK`. Auditoría de instalación: `bash scripts/security_scan.sh`.

</details>

### 📡 Observabilidad LLM (opcional — OpenInference / Phoenix)

<details>
<summary><b>Desplegar detalles de configuración de observabilidad</b></summary>

Además del cockpit integrado (ejecuciones trazadas, uso, auditoría), Athena puede exportar **trazas LLM estandarizadas** (OpenInference / OpenTelemetry) a **Phoenix** (Arize), un visor de trazas auto-alojable con evaluaciones. Activación:
```bash
pip install -r requirements-observability.txt        # paquetes opcionales
docker compose --profile observability up -d         # arranca Phoenix (UI: http://localhost:6006)
```
luego en `.env`: `OPENINFERENCE_ENABLED=true` y `OTEL_EXPORTER_OTLP_ENDPOINT=http://phoenix:6006/v1/traces`. Desactivado por defecto, impacto nulo.

</details>

## 📄 Licencia

Distribuido bajo licencia **Apache 2.0** — ver [LICENSE](LICENSE). Libre de usar, modificar y redistribuir.
