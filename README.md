# reservation-watcher

クリニックの予約番号表示サイトをスクレイピングし、自分の順番が近づいたら LINE で段階通知する個人専用 Bot。

## 概要

クリニックの予約サイトから現在の呼び出し番号を取得し、自分の番号まで **5人前〜到達** まで計6回の段階通知を LINE で送信します。

```
5人前 → 4人前 → 3人前 → 2人前 → 1人前 → 呼ばれました！（自動停止）
```

## アーキテクチャ

```
                        ┌───────────────┐
                        │   DynamoDB    │
                        │ ├ UserStatus  │
                        │ └ GlobalStatus│
                        └──┬─────────┬──┘
                     read/ │         │ read/write
                     write │         │
┌──────────┐  Webhook  ┌──▼──┐   ┌──▼──────────┐  Scrape  ┌──────────────┐
│ LINE App │ ────────→ │  λ  │   │  λ  Batch   │ ───────→ │ クリニック     │
│(ユーザー) │ ←──Reply── │ WH  │   │ スクレイピング │ ←─HTML── │ 予約サイト     │
└──────────┘           └──┬──┘   └──▲───┬──────┘          └──────────────┘
                          │         │   │
                   enable/│   1分間隔│   │ Push通知
                   disable│         │   │
                        ┌─▼─────────┴┐  │   ┌──────────┐
                        │ EventBridge │  └──→│ LINE App │
                        │    Rule     │      │(ユーザー) │
                        └────────────┘      └──────────┘
```

| コンポーネント | 役割 |
|---|---|
| Lambda (Webhook) | LINE Webhook 処理。予約番号登録・停止・状況確認 |
| Lambda (Batch) | クリニックサイトのスクレイピング + 段階通知 |
| DynamoDB | ユーザー状態と呼び出し番号のキャッシュ |
| EventBridge | バッチの定期トリガー（利用開始で有効化、停止/到達で無効化） |

## ユーザーフロー

1. LINE リッチメニューから **「開始」** を送信
2. Bot が「予約番号を送ってください」と案内
3. 予約番号（例: `57`）をメッセージ送信 → 監視開始
4. 5番前〜1番前で段階通知、到達で「呼ばれました！」→ 監視自動停止
5. **「確認」** でいつでも現在の呼び出し番号を確認可能
6. **「停止」** で手動停止も可能

## 技術スタック

| 項目 | 技術 |
|---|---|
| 言語 | Python 3.13 |
| パッケージ管理 | uv |
| メッセージ API | LINE Messaging API (line-bot-sdk v3) |
| コンピューティング | AWS Lambda |
| DB | DynamoDB |
| スケジューラ | EventBridge |
| IaC | Terraform |
| スクレイピング | httpx + beautifulsoup4 |
| テスト | pytest + moto |
| リンター / 型チェック | ruff + mypy (strict) |

## ディレクトリ構成

```
.
├── backend/
│   ├── app/
│   │   ├── domain/          # ドメインモデル + 純粋ロジック
│   │   ├── port/            # Protocol 定義（DI 用インターフェース）
│   │   ├── usecase/         # ユースケース（1ファイル = 1ユースケース）
│   │   ├── infra/           # 外部依存の実装（DynamoDB, LINE, EventBridge, Scraper）
│   │   └── entrypoints/     # Lambda ハンドラ（配線のみ）
│   ├── tests/
│   │   ├── unit/            # ドメインロジック + ユースケースのテスト
│   │   ├── integration/     # moto を使った AWS 統合テスト
│   │   ├── fixtures/        # HTML フィクスチャ
│   │   ├── fakes.py         # フェイク実装
│   │   └── conftest.py
│   └── pyproject.toml
├── infra/
│   ├── envs/                # ルートモジュール（terraform apply はここ）
│   ├── lambda/              # Lambda モジュール
│   ├── dynamodb/            # DynamoDB モジュール
│   ├── eventbridge/         # EventBridge モジュール
│   ├── cloudwatch/          # CloudWatch モジュール
│   ├── setup/               # tfstate 用 S3 バケット（ローカル state）
│   └── Makefile
└── docs/
    └── requirements.md      # 要件定義書
```

## セットアップ

### 前提条件

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- [Terraform](https://www.terraform.io/) >= 1.10
- AWS CLI（プロファイル設定済み）
- LINE Messaging API チャネル

### 1. バックエンド

```bash
cd backend
uv sync
```

### 2. AWS SSM Parameter Store にパラメータを登録

```bash
aws ssm put-parameter --name /reservation-watcher/LINE_CHANNEL_ACCESS_TOKEN --value "<TOKEN>" --type SecureString
aws ssm put-parameter --name /reservation-watcher/LINE_CHANNEL_SECRET       --value "<SECRET>" --type SecureString
aws ssm put-parameter --name /reservation-watcher/LINE_USER_ID              --value "<USER_ID>" --type SecureString
aws ssm put-parameter --name /reservation-watcher/CLINIC_URL                --value "<CLINIC_URL>" --type SecureString
```

### 4. インフラ構築

```bash
# tfstate 用 S3 バケット作成（初回のみ）
cd infra
make setup-init
make setup-apply

# AWS リソース構築
make init
make plan
make apply
```

### 5. LINE 設定

1. [LINE Developers Console](https://developers.line.biz/) で Webhook URL に `terraform output` の `webhook_function_url` を設定
2. 応答設定で **応答メッセージ → オフ**、**Webhook → オン** に変更
3. Lambda コンソールで `reservation-watcher-webhook` の **パブリックアクセスのブロック** を無効化

## 開発

すべて `backend/` ディレクトリで実行します。

```bash
uv run pytest                     # テスト実行
uv run ruff check app/ tests/     # リント
uv run ruff format app/ tests/    # フォーマット
uv run mypy app/ tests/           # 型チェック
```

### デプロイ

```bash
cd infra
make apply
```

## 設計方針

### レイヤードアーキテクチャ

```
entrypoints/ ──→ usecase/ ──→ port/   (Protocol)
                            └→ domain/ (純粋関数 + モデル)
                 infra/ ──→ port/     (Protocol を実装)
                          └→ domain/  (モデルを使用)
```

- **DI（依存性注入）**: 外部依存は `port/` の Protocol で抽象化し、関数引数で注入。`patch()` / `monkeypatch` は使わない
- **ユースケース層**: ビジネスロジックは `usecase/` の `execute()` 関数に凝集。ハンドラはイベント解析と配線のみ
- **Lambda ハンドラ**: 素の `lambda_handler(event, context)` + テスト用の `handle()` 関数で構成

### テスト

- 統合テストは **BDD形式**（Given-When-Then）でユーザー視点で記述
- AWS リソースのモックには [moto](https://github.com/getmoto/moto) を使用
- `tests/fakes.py` にフェイク実装を集約

## ライセンス

Private - 個人利用
