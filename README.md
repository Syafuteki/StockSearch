# StockSearch (日本株・日足スイング通知)

J-Quants API v2 から東証銘柄のデータを取得し、日足ベースのブレイクアウトスクリーニングを行い、Discord 通知するローカルシステムです。

## 構成
- `apps/collector`: 銘柄マスタ・日足収集（UPSERT）
- `apps/features`: 指標計算（UPSERT）
- `apps/screener`: YAMLルール適用、signals保存（決定論）
- `apps/notifier`: Discord通知、alerts保存
- `apps/evaluator`: 翌1/3/5日リターンと5日maxDD保存
- `apps/llm_agent`: LM Studioで説明生成・改善案生成（提案のみ）
- `apps/scheduler.py`: 引け後一括実行（完了次第通知）
- `libs/jquants_client.py`: J-Quants API v2 クライアント（ヘッダ `x-api-key`）
- `libs/rules.py`: YAMLバリデーション + `rule_versions` 管理

## セットアップ
```bash
cp .env.example .env
# .envの値を編集
```

```bash
docker compose -f infra/docker-compose.yml up --build
```

別ターミナルで初期化:
```bash
docker compose -f infra/docker-compose.yml run --rm app alembic upgrade head
```

## 実行
```bash
docker compose -f infra/docker-compose.yml run --rm app python -m apps.scheduler
```

- 実行条件: 平日かつ 15:30 以降
- 固定時刻送信ではなく、処理完了後すぐ通知

## 環境変数
- `DATABASE_URL`
- `JQUANTS_API_KEY`
- `DISCORD_WEBHOOK_URL`
- `LMSTUDIO_BASE_URL` (例 `http://host.docker.internal:1234`)
- `LMSTUDIO_MODEL` (既定 `gpt-oss-20b`)

## ルール管理
- `config/rules_v1.yaml` をDB `rule_versions` に保存
- 新規YAMLを追加して `ensure_rule_version` を呼ぶと active 切替
- LLM改善案は `llm_proposals.status=proposed` で保存され、自動適用しない

## 制約
- 取引日判定は v1 で土日除外のみ（祝日は未対応）
- J-Quants API仕様差分がある場合は `libs/jquants_client.py` と本READMEの認証記述を合わせて修正してください

## テスト
```bash
pytest -q
```
