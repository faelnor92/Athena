# 🎛️ Athena — セルフホスト型マルチエージェント・アシスタント

![Release](https://img.shields.io/github/v/release/faelnor92/Athena?label=version&color=blue)
![CI](https://img.shields.io/github/actions/workflow/status/faelnor92/Athena/ci.yml?label=CI)
![License](https://img.shields.io/badge/license-Apache_2.0-blue.svg)

**言語：** [Français](README.fr.md) · [English](README.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md) · [中文](README.zh.md) · 日本語（このファイル）

**キーワード：** `multi-agent`, `ai-orchestrator`, `self-hosted`, `low-resource-llm`, `home-assistant`, `audiobook`, `writing-assistant`, `mcp-server`, `computer-use`, `docker-sandbox`

> [!WARNING]
> **活発に開発中**：このプロジェクトは急速に進化しています。バグ、実験的機能、互換性のない変更が起こり得ます。コントリビューション、フィードバック、バグ報告を歓迎します！

Athena はホームラボ向けのセルフホスト型 AI アシスタント兼マルチエージェント・オーケストレーターです。控えめなハードウェアでローカルモデル（または無料のクラウド API）で動作し、**すべてを UI に**集約 — 初回起動ウィザードから最後の詳細設定まで。3D アイソメトリックオフィスの Web ダッシュボード、音声サテライト（ESP32）、マルチボイス・オーディオブック付き執筆スタジオ、自動ロールバック付きエージェント・コーディング、Home Assistant と MCP の統合 — そして本物のマルチユーザー・セキュリティ（SSO、保存時暗号化、クォータ、監査）。

📖 **[完全なユーザーガイドを読む](docs/USER_GUIDE.ja.md)** — 7 言語対応 — インストール、設定、使い方をステップごとに解説。

## ✨ 主な機能

### 🧠 オーケストレーションと LLM エンジン
* **マルチモデル**：OpenAI、Anthropic、Gemini、Ollama、Groq、Mistral、Qwen、あらゆる OpenAI 互換ローカル API。
* **プロバイダー健全性スケジューラー**：飽和・故障したプロバイダーは呼び出しの*前に*外され、トラフィックは健全な代替へ直行 — 無料枠がひとつのプールとして機能します。
* **スウォーム**：専門エージェントへのセマンティック・ルーティング（ハンドオフ）、並列ツール呼び出し、サブエージェント、エージェント間討論、任意の固定パイプライン。
* **タスク分離**：実行ごとに独立した状態（ContextVars）；並列リクエストは決して干渉しません。

### 🛡️ 信頼性と再開
* **再起動しても失われない**：長時間の処理（小説の校正/翻訳、エージェント実行）はチェックポイントされ、**中断した所から再開**。起動時にバナーが再開を提案します。
* **トランザクショナルなコード編集**：コーダーの編集前に自動スナップショット。テストが失敗し続ければワンステップで**ロールバック**（自動も可）。
* **お試し期間付きスキル**：自己生成ツールは作成時にテストされ、*カナリア*期間を経て — 実際の成功を重ねて初めて採用されます。
* **コックピット**：プロバイダー健全性のライブ表示、ワンクリック**リプレイ**付き実行タイムライン、ユーザー別のトークン・コスト計測。

### 🔐 マルチユーザーとセキュリティ
* **認証**：パスワード + 任意の 2FA（TOTP）、UI から設定できる **SSO（OIDC）**、招待制登録、絶対上限付きスライディングセッション。
* **保存時暗号化**（Fernet）：会話とトレースを暗号化。鍵はあなたの管理下に。
* **ガードレール**：厳格な CSP（インラインスクリプトなし）、SSRF 対策（DNS リバインディング）、ログの機密マスキング、総当たり対策、レート制限（API と LLM）、ツール別 RBAC、**UI 内の監査ログ**。
* **ヒューマン・イン・ザ・ループ**：機密操作（シェル、削除、コード書き込み）は承認が必要 — UI、Telegram、または**スマホのプッシュ通知**で。
* **アカウント別の分離**：記憶、カレンダー、リスト、ブリーフィング、予算、LLM キーはユーザーごと。閲覧者/編集者ロール付き共有プロジェクト。

### 🌐 Web UI（PWA、7 言語）
* **初回起動ウィザード**：AI を接続（実際の接続テスト付き）、アクセスを保護、完了。
* **バーチャルオフィス（3D アイソメトリック）**：スウォーム、アクティブなエージェント、委任アニメーションを可視化。
* **すべて UI で設定可能**：約 150 の設定にライブ検索、再起動バッジ、残りはエキスパートモード — `.env` の手動編集は不要。UI と設定は 7 言語に翻訳済み。
* **内蔵ミニ IDE**（マルチタブ、ライブリロード）+ セカンドスクリーン用の分離可能な IDE ウィンドウ；カレンダー、リスト、ターミナル、メディアギャラリー。
* **プッシュ通知（PWA）**：承認と長時間タスクの完了をスマホへ、Telegram 不要。

### ✍️ 執筆スタジオとオーディオブック
* **小説工房**：章単位の**校正**（変更履歴付き）、**文学的翻訳**、物語の**一貫性**チェック、繰り返し検出 — 進捗と再開付きのバックグラウンドジョブとして。
* **マルチボイス・オーディオブック** 🎧：ナレーションと台詞を自動検出。各**キャラクターに固有の声**を割り当て可能（書籍ごとに安定した割り当て）。修正後の再実行は変更部分のみ再合成（セグメント単位の TTS キャッシュ）。
* **OnlyOffice 統合**：ブラウザで .docx を編集。

### 🧰 ツールと拡張性
* **MCP サーバー**：プログラミングなしで外部ツールを接続（Home Assistant コネクタ同梱）。
* **エージェント・コーディング**：git ツール、コードナビゲーション、Docker サンドボックス実行、診断フィードバックループ、**隔離された git worktree での並列サブタスク**、**Pull Request の準備**（プッシュは人間のまま）。
* **オンザフライのスキル作成**：AI が自分のツールをコーディング — 検証・自己テスト・試用を経て採用。
* **Computer use**：LLM 最適化ヘッドレスブラウザ；**SSH マルチホスト**管理；深いウェブリサーチ；画像/動画生成；会議の文字起こし。

### 🎨 AthenaDesign Studio
* 欲しいものを説明するだけで、Athena が HTML/CSS/JS、React、Mermaid 図を生成して**ライブプレビュー**し、Python（PPTX、グラフ）を Docker サンドボックスで実行。
* デザインシステム（CSS や URL からブランドを取り込み）、注釈、WYSIWYG スライダー、バージョン、自動修正、PDF/PPTX/HTML エクスポート、読み取り専用の共有リンク。

### 🏠 スマートホームと自動化
* **Home Assistant** ネイティブ統合（状態、アクション）+ 部屋レベルの**空間認識**（フォローミー）。
* **プロアクティブなルーティン**：ユーザー別スケジューリング、習慣マイニング（「毎朝天気を聞く → ルーティンにする？」）、webhook トリガー、深い **n8n** 統合。
* **カスタム・デイリーブリーフィング**：家族それぞれが朝のまとめの内容を選択 — 天気、**交通を考慮した出発時刻**付きの予定、タスク、買い物、未読メール、インフラ、アラート。
* **通知**：Telegram、Discord、Slack、メール、Webhooks、Web Push。

### 💾 記憶と学習
* **出典付き RAG**：セマンティック索引（ChromaDB）；記憶からの回答は**出典を明記**。
* **監視付き知識フォルダー**：テキストファイルを置くだけで自動学習（変更 = 再学習、削除 = 忘却）。
* **衛生機構付きナレッジグラフ**：再確認付きの永続的事実、矛盾解決（最新が勝つ）、時間減衰 — 記憶は何年経っても清潔なまま。
* **経験の蒸留**：過去のタスクレポートを定期的に、実行可能な教訓の短いリストへ統合。
* **バックアップと復元**：全状態をひとつのアーカイブに。

### 🎙️ 音声アシスタント（STT/TTS）
* **100% ローカル**：高速 TTS（Kokoro または任意の HTTP エンジン、**感情音声**対応）、最適化された Whisper STT、バージイン対応ウェイクワード。
* **ESP32-S3 サテライト**：ESPHome 音声サテライトが直接接続（Home Assistant 不要）、UI に YAML ジェネレーター（LED、ウェイクワード）。

## 🚀 クイックインストール（1 行）

**Linux / macOS**：
```bash
curl -sSL https://raw.githubusercontent.com/faelnor92/Athena/main/install.sh | bash
```

**Windows**（PowerShell）：
```powershell
iwr -useb https://raw.githubusercontent.com/faelnor92/Athena/main/install.ps1 | iex
```

* **Docker Compose の代替**：`docker compose up -d --build`

**起動**：`athena start` または `python3 server.py`、その後 👉 **http://localhost:8000/** を開くと初回起動ウィザードが引き継ぎます。

### ⚙️ マルチワーカー・デプロイ（スケーリング）

<details>
<summary><b>スケーリングの詳細を開く</b></summary>

共有される可変状態（アカウントとクォータ、セッション、ルーティン、招待、共有プロジェクト、ユーザー別設定）は WAL モードの共通 SQLite データベース（`athena_state.sqlite3`）にアトミック更新で保存 — つまり**複数ワーカー間で一貫**します：
```bash
uvicorn server:app --host 0.0.0.0 --port 8000 --workers 4
```
> [!NOTE]
> **マルチワーカーでの RAG。** 単一プロセスではベクトルストアは組み込み（ローカル ChromaDB）。マルチワーカーでは **`CHROMA_SERVER_HOST`**（+ `CHROMA_SERVER_PORT`）を設定：全ワーカーが同じ ChromaDB サーバーと通信します（安全な並行書き込み）。付属の `docker-compose.yml` にはこの `chroma` サービスと配線が含まれています。その他の状態はネイティブにマルチワーカー対応。

</details>

### 🔒 本番環境のセキュリティ

<details>
<summary><b>本番セキュリティの詳細とガードレールを開く</b></summary>

- **TLS 必須**：Athena を HTTPS リバースプロキシ（Caddy、Nginx、Traefik）の背後に。HTTPS 検出時（`X-Forwarded-Proto: https`）に **HSTS** を自動送出。
- **暗号鍵を `.env` の外へ**：ディスク/バックアップ盗難に備え、`DB_ENCRYPTION_KEY` はデータベースと同じ `.env` に置かず、環境変数/シークレットマネージャーで注入。
- **セキュリティヘッダー**はデフォルトで有効、**厳格な CSP**（インラインスクリプトなし）を含む — `SECURITY_HEADERS=false` で無効化、`CONTENT_SECURITY_POLICY` でカスタマイズ。
- **ガードレール**：総当たり対策（`LOGIN_MAX_FAILS`/`LOGIN_WINDOW_SECONDS`）、レート制限（IP ごと `RATE_LIMIT_PER_MIN` + アカウントごと `LLM_RATE_LIMIT_PER_MIN`）、絶対上限付きスライディングセッション（`SESSION_ABSOLUTE_HOURS`）、パスワードポリシー、**監査ログ**（設定 → 診断）、「user」アカウントが作った自動化の**管理者承認**。
- **ツール別 RBAC**：`ADMIN_ONLY_TOOLS="execute_bash_command,run_ssh_command,..."` でコード/コマンド実行を管理者に限定。
- **サプライチェーン**：Dependabot アラート、CodeQL 分析、ブロッキング pip-audit（修正可能な CVE）、CI での Trivy イメージスキャン；脆弱性報告は [SECURITY.md](SECURITY.md) を参照。
- **コンテナ**：イメージは **non-root** ユーザーで実行、`HEALTHCHECK` 付き。インストール監査：`bash scripts/security_scan.sh`。

</details>

### 📡 LLM 可観測性（オプション — OpenInference / Phoenix）

<details>
<summary><b>可観測性セットアップの詳細を開く</b></summary>

内蔵コックピット（実行トレース、使用量、監査）に加え、Athena は**標準化された LLM トレース**（OpenInference / OpenTelemetry）を **Phoenix**（Arize）— 評価機能付きのセルフホスト可能なトレースビューアー — にエクスポートできます。有効化：
```bash
pip install -r requirements-observability.txt        # オプションのパッケージ
docker compose --profile observability up -d         # Phoenix を起動（UI：http://localhost:6006）
```
その後 `.env` に：`OPENINFERENCE_ENABLED=true` と `OTEL_EXPORTER_OTLP_ENDPOINT=http://phoenix:6006/v1/traces`。デフォルト無効、影響ゼロ。

</details>

## 📄 ライセンス

**Apache 2.0** ライセンスで配布 — [LICENSE](LICENSE) を参照。自由に使用・変更・再配布できます。
