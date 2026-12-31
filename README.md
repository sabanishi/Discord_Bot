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

`.env`を環境変数として読み込み、次のコマンドを実行すると、実際のデータで作ったページの見本がブラウザで開きます。ScrapboxとGyazoへの書き込みは行いません。グラフにマウスを重ねると、その位置の値が表示されます。

```bash
set -a; source .env; set +a; python -m tools.preview_activity_log --open
```

見本は`build/activity_log`に保存されます。`build/activity_log/records.csv`の数値を書き換えて次のコマンドを実行すると、Scrapboxへ接続せずにグラフだけを描き直せます。

```bash
python -m tools.preview_activity_log --records build/activity_log/records.csv --open
```

### 活動ログのホバー表示

`活動ログ`ページのグラフにマウスを重ねたとき、その位置の値を表示するUserScriptです。

1. 手動更新を実行し、ページの画像を現在の配置で描いたものに差し替えます。
2. 次のコマンドで、Scrapboxのコードブロックの形にしたスクリプトをクリップボードへコピーします（macOS）。

   ```bash
   { echo 'code:script.js'; sed 's/^/ /' resources/userscripts/activity_log.user.js; } | pbcopy
   ```

3. Scrapboxに`活動ログでホバー表示を行うUserScript`ページを作り、貼り付けます。
4. 自分のユーザー名のページへ次の2行を追加し、Scrapboxを再読み込みします。`<プロジェクト名>`は置き換えてください。

   ```text
   code:script.js
    import('/api/code/<プロジェクト名>/活動ログでホバー表示を行うUserScript/script.js')
   ```

グラフの配置（`app/activity_log/charts.py`の定数）を変えた場合は、UserScriptの同じ定数も変え、1から登録し直してください。
