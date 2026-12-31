# Discord Bot

さばに症候群のScrapboxプロジェクトを支援するDiscordBotです。

## ローカルでの実行方法

1. 依存パッケージをインストール

   ```bash
   pip install -r requirements.txt
   ```

2. プロジェクトルートに`.env`を用意し、必要な環境変数を設定

   ```env
   DISCORD_TOKEN=...
   DISCORD_DEFAULT_CHANNEL_ID=...
   DISCORD_ALERT_CHANNEL_ID=...
   COSENSE_PROJECT=...
   COSENSE_SID=...
   ...
   ```

3. `.env`を環境変数として`main.py`を実行

   ```bash
   set -a; source .env; set +a; python main.py
   ```

## 活動ログを手動で更新する

`.env`を環境変数として読み込み、次のコマンドを実行すると、実際の`活動ログ`ページを更新します。今日の分は途中経過として載り、日付が変わった後の更新で確定します。

```bash
set -a; source .env; set +a; python -m tools.update_activity_log
```

## 活動ログのグラフをローカルで確認する

`.env`を環境変数として読み込み、次のコマンドを実行すると、実際のデータで作ったページの見本がブラウザで開きます。ScrapboxとGyazoへの書き込みは行いません。

```bash
set -a; source .env; set +a; python -m tools.preview_activity_log --open
```

見本は`build/activity_log`に保存されます。`build/activity_log/records.csv`の数値を書き換えて次のコマンドを実行すると、Scrapboxへ接続せずにグラフだけを描き直せます。

```bash
python -m tools.preview_activity_log --records build/activity_log/records.csv --open
```
