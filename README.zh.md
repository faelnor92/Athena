# 🎛️ Athena — 自托管多智能体助手

![Release](https://img.shields.io/github/v/release/faelnor92/Athena?label=version&color=blue)
![CI](https://img.shields.io/github/actions/workflow/status/faelnor92/Athena/ci.yml?label=CI)
![License](https://img.shields.io/badge/license-Apache_2.0-blue.svg)

**语言：** [Français](README.fr.md) · [English](README.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md) · 中文（本文件） · [日本語](README.ja.md)

**关键词：** `multi-agent`, `ai-orchestrator`, `self-hosted`, `low-resource-llm`, `home-assistant`, `audiobook`, `writing-assistant`, `mcp-server`, `computer-use`, `docker-sandbox`

> [!WARNING]
> **积极开发中**：本项目演进很快。可能存在 bug、实验性功能和不兼容变更。欢迎贡献、反馈和错误报告！

Athena 是为 homelab 打造的自托管 AI 助手与多智能体编排器：它在普通硬件上用本地模型（或免费云 API）运行，并把**一切都放进界面** — 从首次启动向导到最后一个高级设置。Web 仪表盘（3D 等距办公室）、语音卫星（ESP32）、带多音色有声书的写作工坊、支持自动回滚的智能体编程、Home Assistant 与 MCP 集成 — 以及真正的多用户安全（SSO、静态加密、配额、审计）。

📖 **[阅读完整用户指南](docs/USER_GUIDE.zh.md)** — 提供 7 种语言 — 一步步安装、配置并掌握 Athena。

## ✨ 核心功能

### 🧠 编排与 LLM 引擎
* **多模型**：OpenAI、Anthropic、Gemini、Ollama、Groq、Mistral、Qwen，任何兼容 OpenAI 的本地 API。
* **提供商健康调度器**：限流或故障的提供商在调用*之前*就被搁置，流量直达健康的备用 — 你的免费额度形成统一的池。
* **蜂群**：语义路由到专业智能体（交接）、并行工具调用、子智能体、智能体辩论、可选的刚性流水线。
* **任务隔离**：每次运行独立状态（ContextVars）；并行请求互不干扰。

### 🛡️ 可靠性与恢复
* **重启不丢进度**：长时间操作（小说修订/翻译、智能体运行）有检查点并**从中断处继续**；启动时横幅提示恢复。
* **事务化代码编辑**：程序员修改前自动快照；测试持续失败时可一步**回滚**（可选自动）。
* **技能试用期**：自动生成的工具在创建时被测试，然后进入*金丝雀*阶段 — 多次实际成功后才被采纳。
* **驾驶舱**：提供商健康实时可见、运行时间线一键**重放**、按用户的 token 与成本遥测。

### 🔐 多用户与安全
* **认证**：密码 + 可选 2FA（TOTP）、可在 UI 中配置的 **SSO（OIDC）**、邀请制注册、带硬上限的滑动会话。
* **静态加密**（Fernet）保护对话与轨迹；密钥由你掌控。
* **护栏**：严格 CSP（零内联脚本）、防 SSRF（DNS 重绑定）、日志中密钥脱敏、防暴力破解、限流（API 与 LLM）、按工具 RBAC、**UI 内审计日志**。
* **人工在环**：敏感操作（shell、删除、代码写入）需要你的批准 — 在 UI、Telegram 或**手机推送通知**中。
* **按账户隔离**：记忆、日历、清单、晨报、预算和 LLM 密钥都按用户隔离；共享项目支持 读者/编辑 角色。

### 🌐 Web 界面（PWA，7 种语言）
* **首次启动向导**：连接你的 AI（含真实连接测试）、保护访问，完成。
* **虚拟办公室（3D 等距）**：可视化蜂群、活跃智能体、委派动画。
* **一切皆可在 UI 配置**：约 150 项设置，实时搜索、重启徽章、专家模式覆盖其余 — 无需手动编辑 `.env`。界面与设置翻译为 7 种语言。
* **内置迷你 IDE**（多标签、实时刷新）+ 可分离的 IDE 窗口用于第二屏；日历、清单、终端、媒体库。
* **推送通知（PWA）**：审批与长任务完成直达手机，无需 Telegram。

### ✍️ 写作工坊与有声书
* **小说工坊**：按章**修订**（修订跟踪）、**文学翻译**、叙事**连贯性**检查、重复检测 — 后台任务，带进度与恢复。
* **多音色有声书** 🎧：自动识别旁白与对话；每个**角色可拥有自己的声音**（按书稳定分配）。修改后重跑只重新合成变动部分（按段 TTS 缓存）。
* **OnlyOffice 集成**：在浏览器中编辑你的 .docx。

### 🧰 工具与扩展性
* **MCP 服务器**：无需编程接入外部工具（内置 Home Assistant 连接器）。
* **智能体编程**：git 工具、代码导航、Docker 沙箱执行、诊断反馈循环、**隔离 git worktree 中的并行子任务**，以及 **Pull Request 准备**（推送仍由人完成）。
* **即时技能创建**：AI 可以编写自己的工具 — 经验证、自测并试用后才采纳。
* **Computer use**：为 LLM 优化的无头浏览器；**SSH 多主机**管理；深度网络研究；图像/视频生成；会议转写。

### 🎨 AthenaDesign Studio
* 描述你的需求；Athena 生成并**实时预览** HTML/CSS/JS、React、Mermaid 图表，并在 Docker 沙箱中运行 Python（PPTX、图表）。
* 设计系统（从 CSS 或 URL 导入你的品牌）、批注、所见即所得滑块、版本、自动纠错、PDF/PPTX/HTML 导出与只读分享链接。

### 🏠 智能家居与自动化
* **Home Assistant** 原生集成（状态、操作）+ 房间级**空间感知**（follow-me）。
* **主动例程**：按用户排程、习惯挖掘（「你每天早上问天气 → 建例程？」）、webhook 触发、深度 **n8n** 集成。
* **自选晨报**：家中每个成员勾选自己晨报的内容 — 天气、含**路况出发时间**的日程、任务、购物、未读邮件、基础设施、警报。
* **通知**：Telegram、Discord、Slack、邮件、Webhooks、Web Push。

### 💾 记忆与学习
* **带引用的 RAG**：语义索引（ChromaDB）；来自记忆的回答**注明出处**。
* **受监视的知识文件夹**：放入文本文件即自动学习（修改 = 重学，删除 = 遗忘）。
* **带卫生机制的知识图谱**：持久事实带再确认、矛盾消解（最新者胜）与时间衰减 — 记忆常年保持干净。
* **经验蒸馏**：过去任务的报告定期融合成一份简短的可行经验清单。
* **备份与恢复**：全部状态归档为一个文件。

### 🎙️ 语音助手（STT/TTS）
* **100% 本地**：快速 TTS（Kokoro 或任何 HTTP 引擎，支持**情感语音**）、优化的 Whisper STT、支持打断的唤醒词。
* **ESP32-S3 卫星**：ESPHome 语音卫星直连（无需 Home Assistant），UI 内置 YAML 生成器（LED、唤醒词）。

## 🚀 快速安装（一行命令）

**Linux / macOS**：
```bash
curl -sSL https://raw.githubusercontent.com/faelnor92/Athena/main/install.sh | bash
```

**Windows**（PowerShell）：
```powershell
iwr -useb https://raw.githubusercontent.com/faelnor92/Athena/main/install.ps1 | iex
```

* **Docker Compose 方案**：`docker compose up -d --build`

**启动**：`athena start` 或 `python3 server.py`，然后打开 👉 **http://localhost:8000/** — 首次启动向导会接手余下步骤。

### ⚙️ 多 worker 部署（扩展）

<details>
<summary><b>展开扩展细节</b></summary>

共享可变状态（账户与配额、会话、例程、邀请、共享项目、按用户配置）存于 WAL 模式的公共 SQLite 数据库（`athena_state.sqlite3`），原子更新 — 因此**在多个 worker 间保持一致**：
```bash
uvicorn server:app --host 0.0.0.0 --port 8000 --workers 4
```
> [!NOTE]
> **多 worker 下的 RAG。** 单进程模式向量库为内嵌（本地 ChromaDB）。多 worker 时请设置 **`CHROMA_SERVER_HOST`**（+ `CHROMA_SERVER_PORT`）：所有 worker 连接同一 ChromaDB 服务器（并发写入安全）。附带的 `docker-compose.yml` 已包含该 `chroma` 服务及接线。其余状态原生支持多 worker。

</details>

### 🔒 生产环境安全

<details>
<summary><b>展开生产安全细节与护栏</b></summary>

- **必须 TLS**：将 Athena 置于 HTTPS 反向代理之后（Caddy、Nginx、Traefik）。检测到 HTTPS（`X-Forwarded-Proto: https`）时服务器自动发送 **HSTS**。
- **加密密钥移出 `.env`**：为抵御磁盘/备份被盗，请通过环境变量/密钥管理器注入 `DB_ENCRYPTION_KEY`，不要与数据库放在同一 `.env` 中。
- **安全响应头**默认开启，包括**严格 CSP**（零内联脚本）— `SECURITY_HEADERS=false` 关闭，`CONTENT_SECURITY_POLICY` 自定义。
- **护栏**：防暴力破解（`LOGIN_MAX_FAILS`/`LOGIN_WINDOW_SECONDS`）、限流（每 IP `RATE_LIMIT_PER_MIN` + 每账户 `LLM_RATE_LIMIT_PER_MIN`）、带绝对上限的滑动会话（`SESSION_ABSOLUTE_HOURS`）、密码策略、**审计日志**（设置 → 诊断），以及「user」账户创建的自动化需**管理员批准**。
- **按工具 RBAC**：`ADMIN_ONLY_TOOLS="execute_bash_command,run_ssh_command,..."` 将代码/命令执行限制给管理员。
- **供应链**：Dependabot 告警、CodeQL 分析、阻断式 pip-audit（可修复 CVE）与 CI 中的 Trivy 镜像扫描；漏洞报告见 [SECURITY.md](SECURITY.md)。
- **容器**：镜像以**非 root** 用户运行并带 `HEALTHCHECK`。安装审计：`bash scripts/security_scan.sh`。

</details>

### 📡 LLM 可观测性（可选 — OpenInference / Phoenix）

<details>
<summary><b>展开可观测性配置细节</b></summary>

在内置驾驶舱（运行追踪、用量、审计）之外，Athena 可将**标准化 LLM 轨迹**（OpenInference / OpenTelemetry）导出到 **Phoenix**（Arize），一个可自托管、带评估的轨迹查看器。启用：
```bash
pip install -r requirements-observability.txt        # 可选包
docker compose --profile observability up -d         # 启动 Phoenix（UI：http://localhost:6006）
```
然后在 `.env`：`OPENINFERENCE_ENABLED=true` 和 `OTEL_EXPORTER_OTLP_ENDPOINT=http://phoenix:6006/v1/traces`。默认关闭，零影响。

</details>

## 📄 许可证

以 **Apache 2.0** 许可证分发 — 见 [LICENSE](LICENSE)。可自由使用、修改和再分发。
