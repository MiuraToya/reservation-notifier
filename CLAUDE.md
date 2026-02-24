# CLAUDE.md

## プロジェクト概要

クリニックの予約番号通知 LINE Bot（個人専用・1ユーザー）。
クリニックの予約サイトをスクレイピングし、自分の番号が近づいたら LINE で段階通知する。

## ディレクトリ構成

```
backend/
├── app/
│   ├── usecase/                    # ユースケース（1ファイル = 1ユースケース）
│   │   ├── start_monitoring.py     # 予約番号登録 + 監視開始
│   │   ├── stop_monitoring.py      # 監視停止
│   │   ├── check_status.py         # 現在の呼び出し番号を確認
│   │   └── check_and_notify.py     # スクレイピング + 通知判定
│   ├── domain/                     # ドメインモデル + 純粋ロジック
│   │   ├── user_status.py          # UserStatus dataclass
│   │   ├── global_status.py        # GlobalStatus dataclass
│   │   └── notification.py         # 通知判定ロジック（NotificationResult, check_notification）
│   ├── port/                       # Protocol 定義（DI 用インターフェース）
│   │   ├── repository.py           # UserRepository
│   │   ├── scheduler.py            # BatchScheduler
│   │   ├── sender.py               # MessageSender
│   │   └── fetcher.py              # ClinicPageFetcher
│   ├── infra/                      # 外部依存の実装
│   │   ├── dynamodb.py             # DynamoDBUserRepository
│   │   ├── eventbridge.py          # EventBridgeScheduler
│   │   ├── line.py                 # LineMessageSender
│   │   └── scraper.py              # HttpClinicPageFetcher + parse_current_number
│   └── entrypoints/                # Lambda ハンドラ（配線のみ）
│       ├── webhook.py              # LINE Webhook → usecase 呼び出し
│       └── batch.py                # 定期実行 → check_and_notify 呼び出し
├── tests/
│   ├── conftest.py                 # 環境変数 + moto fixture
│   ├── fakes.py                    # 全フェイク実装
│   ├── unit/                       # 単体テスト（ドメインロジック + ユースケース）
│   ├── integration/                # 統合テスト（moto + フェイクDI）
│   └── fixtures/                   # HTMLフィクスチャ
└── pyproject.toml
```

## 依存グラフ

```
entrypoints/ ──→ usecase/ ──→ port/   (Protocol)
                            └→ domain/ (純粋関数 + モデル)
                 infra/ ──→ port/     (Protocol を実装)
                          └→ domain/  (モデルを使用)
```

各層は下の層だけに依存する。entrypoints は infra のインスタンスを生成し usecase に注入する。

## 開発コマンド

すべて `backend/` ディレクトリで実行する。

```bash
uv run pytest                    # テスト実行
uv run ruff check app/ tests/    # リント
uv run ruff format app/ tests/   # フォーマット
uv run mypy app/ tests/          # 型チェック
```

## アーキテクチャ方針

- **DI（依存性注入）**: 外部依存は `app/port/` の Protocol で抽象化し、関数引数で注入する。`patch()` / `monkeypatch` は使わない。
- **ユースケース層**: ビジネスロジックは `app/usecase/` の `execute()` 関数に凝集する。ハンドラはイベント解析と配線のみ。
- **Lambda ハンドラ**: FastAPI は使わない。素の `lambda_handler(event, context)` + テスト用の `handle()` 関数で構成する。
- **AWS モック**: テストでは moto を使う。DynamoDB・EventBridge を実際に近い形でテストする。

## テスト方針

- 統合テストは **BDD形式**（Given-When-Then）で、**ユーザー視点** で記述する。開発者しか分からない内部状態（`last_notified_number` 等）をThen節に書かない。
- テスト用の外部依存は `tests/fakes.py` にフェイク実装を置く。
- `tests/unit/` は純粋なロジック + ユースケースのテスト（moto 不要）、`tests/integration/` はAWSリソースを含むフローテスト。

## Lint / 型チェック

- ruff: `select = ["ALL"]` で全ルール有効。ignore は最小限（`D`, `COM`, `ERA`, `FBT`, `T20`, `S101`）。**ignore を追加しない。**
- mypy: `strict = true`。**ignore を追加しない。**

## 環境変数

### シークレット（SSM Parameter Store SecureString → TF data で Lambda env に注入）

| 環境変数 | 用途 | SSM パス | 使用箇所 |
|---|---|---|---|
| `LINE_CHANNEL_ACCESS_TOKEN` | LINE API アクセストークン | `/reservation-watcher/LINE_CHANNEL_ACCESS_TOKEN` | `infra/line.py` |
| `LINE_CHANNEL_SECRET` | LINE 署名検証シークレット | `/reservation-watcher/LINE_CHANNEL_SECRET` | `entrypoints/webhook.py` |
| `LINE_USER_ID` | 通知先ユーザー ID | `/reservation-watcher/LINE_USER_ID` | `infra/line.py` |
| `CLINIC_URL` | クリニックの予約ページ URL | `/reservation-watcher/CLINIC_URL` | `infra/scraper.py` |

### 非シークレット（Terraform で直接設定）

| 環境変数 | 値 | 管理方法 | 使用箇所 |
|---|---|---|---|
| `AWS_DEFAULT_REGION` | `ap-northeast-1` | TF ハードコード | `infra/dynamodb.py`, `infra/eventbridge.py` |
| `USER_STATUS_TABLE` | `UserStatus` | TF リソース参照 (`aws_dynamodb_table.user_status.name`) | `infra/dynamodb.py` |
| `GLOBAL_STATUS_CACHE_TABLE` | `GlobalStatusCache` | TF リソース参照 (`aws_dynamodb_table.global_status_cache.name`) | `infra/dynamodb.py` |
| `EVENTBRIDGE_RULE_NAME` | `scraping-batch-rule` | TF リソース参照 (`aws_cloudwatch_event_rule.batch.name`) | `infra/eventbridge.py` |

## 技術スタック

- Python 3.13.0 / uv
- LINE Messaging API (line-bot-sdk v3)
- AWS Lambda / DynamoDB / EventBridge
- boto3 / beautifulsoup4 / httpx
- pytest / moto / ruff / mypy
