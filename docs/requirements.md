# 予約番号通知 Bot – 要件定義書（個人利用向け）

クリニックの予約番号をスクレイピングし、自分の順番が近づいたら LINE で通知する個人専用 Bot の要件定義書。

---

## 1. システム概要

- LINE Bot に自分の予約番号を登録すると、クリニックの「現在の呼び出し番号」と比較して通知を行う
- バッチ Lambda が 1 分おきに外部サイトをスクレイピングして最新番号を取得
- Webhook Lambda はユーザー操作（利用開始 / 利用停止 / 予約番号設定 / 現在番号問い合わせ）を担当
- 予約番号の **5 人前〜1 人前** の段階で自動通知（計 5 回）
- 自分の番号が呼ばれたら通知して **監視を自動停止**
- **個人専用（1 ユーザーのみ）** の構成

---

## 2. ユーザーフロー

1. LINE Bot を友達追加（公開せず自分専用）
2. リッチメニューから **「開始」** を送信
3. Bot が「予約番号を送ってください」と案内
4. 自分の予約番号（例: 57）をメッセージ送信
5. 監視 ON（is_active = true）+ **EventBridge ルール有効化**
6. バッチが 1 分おきにスクレイピング開始
7. 5 番前 → 4 番前 → 3 番前 → 2 番前 → 1 番前 で順次通知
8. 自分の番号が呼ばれたら「番号が呼ばれました」通知 → 監視自動停止
9. 状況確認は **「確認」** でいつでも可能
10. **「停止」** で手動停止も可能

---

## 3. 機能一覧

### 3.1 利用開始

- リッチメニューからテキスト送信（`"開始"` / `"受付開始"` / `"利用開始"`）で発火
- Bot が「予約番号を送ってください」と返信
- ユーザーが数字をテキスト送信すると予約番号として登録
- `is_active = true`、`last_notified_number = 0` に更新
- **EventBridge ルールを有効化** → バッチ Lambda が 1 分おきに起動開始
- Bot が「予約番号{N}番で監視を開始しました」と返信

### 3.2 利用停止

- リッチメニューからテキスト送信（`"停止"` / `"監視停止"` / `"利用停止"`）で発火
- `is_active = false` に更新
- **EventBridge ルールを無効化** → バッチ Lambda の起動自体が停止（コスト 0 円）
- Bot が「監視を停止しました」と返信

### 3.3 現在の呼び出し番号確認

- リッチメニューからテキスト送信（`"確認"` / `"状況確認"` / `"現在"`）で発火
- DynamoDB の GlobalStatusCache から最新の呼び出し番号を取得
- データがある場合:「現在の呼び出し番号: {N}番」と返信
- データがない場合:「まだ呼び出し番号のデータがありません」と返信

### 3.4 自動段階通知（5 回 + 到達 1 回）

reservation_number = N のとき、以下のタイミングで通知する。

| タイミング | 通知メッセージ |
|------------|----------------|
| 5 番前 (N-5) | 「あなたの番号まであと 5 人です。そろそろクリニックにお越しください。」 |
| 4 番前 (N-4) | 「あなたの番号まであと 4 人です。」 |
| 3 番前 (N-3) | 「あなたの番号まであと 3 人です。」 |
| 2 番前 (N-2) | 「あなたの番号まであと 2 人です。まもなく呼ばれます。」 |
| 1 番前 (N-1) | 「次があなたの番号です！」 |
| 到達 (N)     | 「あなたの番号が呼ばれました！」 → **監視自動停止** |

- `last_notified_number` により重複通知を防止

### 3.5 未知のテキスト

- コマンドでも数字でもないテキストが送られた場合、「数字で予約番号を送ってください」と返信

---

## 4. スクレイピング仕様

### 4.1 対象サイト

- **URL**: 環境変数 `CLINIC_URL` で設定（`infra/envs/locals.tf` で管理）
- **システム**: クリニック予約管理システム

### 4.2 対象 HTML 要素

| セレクタ | 内容 |
|----------|------|
| `#smpcurrent` | 現在の呼び出し番号表示エリア |

- 正規表現 `(\d+)\s*番` で番号を抽出

### 4.3 注意事項

- 受付時間外は呼び出し番号ではなく案内文が表示される
- 番号をパースできない場合は該当回をスキップする

### 4.4 エラー処理

- エクスポネンシャルバックオフで **3 回リトライ**（1s → 2s → 4s）
- HTTP タイムアウト: 10 秒
- 3 回とも失敗した場合は該当回をスキップ（次回バッチで再試行）

---

## 5. DynamoDB テーブル設計

### 5.1 UserStatus テーブル

1 ユーザー前提のため **pk は `"me"` 固定**。

| キー | 型 | 説明 |
|------|------|------|
| pk | string | `"me"` 固定 |
| reservation_number | number | 自分の予約番号（例: 57） |
| is_active | boolean | 監視 ON/OFF |
| last_notified_number | number | 最後に通知した「現在番号」 |
| updated_at | number | UNIX タイム |

```json
{
  "pk": "me",
  "reservation_number": 57,
  "is_active": true,
  "last_notified_number": 52,
  "updated_at": 1730000000
}
```

### 5.2 GlobalStatusCache テーブル

| キー | 型 | 説明 |
|------|------|------|
| pk | string | `"current_status"` 固定 |
| current_number | number | 最新の呼び出し番号 |
| last_fetch_at | number | スクレイピング時刻（UNIX タイム） |

```json
{
  "pk": "current_status",
  "current_number": 52,
  "last_fetch_at": 1730000123
}
```

---

## 6. バッチ処理（スクレイピング Lambda）

### 6.1 実行条件

- **EventBridge ルールが有効なときのみ起動**（利用開始で有効化、停止/到達で無効化）
- 1 分間隔で実行

### 6.2 処理フロー

1. クリニックサイトをスクレイピング（エクスポネンシャルバックオフ 3 回リトライ）
2. 番号をパースできなければスキップ
3. `current_number` を GlobalStatusCache に書き込み
4. UserStatus の `reservation_number` と比較
5. 通知条件を満たしたら LINE Push Message 送信
6. `last_notified_number` を更新
7. 番号到達時: 通知 + `is_active = false` + **EventBridge ルール無効化**

---

## 7. 通知ロジック

```python
NOTIFICATION_THRESHOLD = 5

if current_number >= reservation_number:
    # 番号到達 → 通知して監視停止
    send_push_message("あなたの番号が呼ばれました!")
    update_user_status(is_active=False)
    disable_eventbridge_rule()
elif current_number >= reservation_number - NOTIFICATION_THRESHOLD:
    if current_number > last_notified_number:
        # 段階通知
        remaining = reservation_number - current_number
        send_push_message(get_notification_message(remaining))
        update_last_notified_number(current_number)
```

---

## 8. Webhook Lambda 仕様

### 8.1 対応イベント

| イベント | コマンド | 処理 |
|----------|----------|------|
| テキストメッセージ | `"開始"` / `"受付開始"` / `"利用開始"` | 予約番号入力を促す |
| テキストメッセージ | `"停止"` / `"監視停止"` / `"利用停止"` | 監視停止 + EventBridge ルール無効化 |
| テキストメッセージ | `"確認"` / `"状況確認"` / `"現在"` | 現在の呼び出し番号を返信 |
| テキストメッセージ | 数字 | 予約番号として登録 + 監視開始 + EventBridge ルール有効化 |
| テキストメッセージ | その他 | 「数字で予約番号を送ってください」と返信 |

### 8.2 署名検証

HMAC-SHA256 で LINE 署名を自前検証する。

```python
secret = os.environ["LINE_CHANNEL_SECRET"]
expected = b64encode(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()).decode()
return hmac.compare_digest(signature, expected)
```

### 8.3 公開方法

- Lambda Function URL（`authorization_type = "NONE"`）で公開
- Lambda Function URL は body を Base64 エンコードして送る場合があるため、`isBase64Encoded` フラグを確認してデコード

### 8.4 必要な権限

- DynamoDB（UserStatus / GlobalStatusCache テーブルの読み書き）
- EventBridge（ルールの有効化/無効化）

---

## 9. リッチメニュー

| ボタン | 送信テキスト |
|--------|-------------|
| 利用開始 | `"開始"` |
| 利用停止 | `"停止"` |
| 現在の呼び出し番号 | `"確認"` |

---

## 10. システム構成

| コンポーネント | 役割 |
|----------------|------|
| Lambda（Webhook） | LINE Webhook 処理 + EventBridge ルール ON/OFF 制御 |
| Lambda（バッチ） | スクレイピング + 通知 + 到達時の EventBridge ルール無効化 |
| DynamoDB | 2 テーブル（UserStatus, GlobalStatusCache） |
| EventBridge | 1 分間隔バッチトリガー（利用開始で有効化、停止/到達で無効化） |
| SSM Parameter Store | LINE シークレットの管理（SecureString） |
| Terraform | インフラ管理（モジュール構成） |

---

## 11. 技術スタック

| 項目 | 技術 |
|------|------|
| 言語 | Python 3.13 |
| パッケージ管理 | uv |
| メッセージ API | LINE Messaging API (line-bot-sdk v3) |
| DB | DynamoDB |
| コンピューティング | AWS Lambda |
| スケジューラ | EventBridge |
| スクレイピング | httpx + beautifulsoup4 |
| IaC | Terraform >= 1.10 |
| リンター | ruff (`select = ["ALL"]`) |
| 型チェック | mypy (`strict = true`) |
| テスト | pytest + moto |

---

## 12. ディレクトリ構成

```
reservation-watcher/
├── backend/
│   ├── app/
│   │   ├── domain/          # ドメインモデル + 純粋ロジック
│   │   ├── port/            # Protocol 定義（DI 用インターフェース）
│   │   ├── usecase/         # ユースケース（1ファイル = 1ユースケース）
│   │   ├── infra/           # 外部依存の実装
│   │   └── entrypoints/     # Lambda ハンドラ（配線のみ）
│   ├── tests/
│   │   ├── unit/            # ドメインロジック + ユースケースのテスト
│   │   ├── integration/     # moto を使った AWS 統合テスト
│   │   ├── fixtures/        # HTML フィクスチャ
│   │   └── fakes.py         # フェイク実装
│   └── pyproject.toml
├── infra/
│   ├── envs/                # ルートモジュール（terraform apply はここ）
│   ├── lambda/              # Lambda モジュール
│   ├── dynamodb/            # DynamoDB モジュール
│   ├── eventbridge/         # EventBridge モジュール
│   ├── cloudwatch/          # CloudWatch モジュール
│   ├── setup/               # tfstate 用 S3 バケット
│   └── Makefile
└── requirements.md          # 本ドキュメント
```
