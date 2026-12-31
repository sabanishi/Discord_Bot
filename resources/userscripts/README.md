# UserScript

## 活動ログのホバー表示（activity_log.user.js）

`活動ログ`ページのグラフにマウスを重ねると、その位置の値を表示します。

1. `活動ログ`ページを手動更新

   ```bash
   set -a; source .env; set +a; python -m tools.update_activity_log
   ```

2. スクリプトをScrapboxのコードブロックの形でコピー（macOS）

   ```bash
   { echo 'code:script.js'; sed 's/^/ /' resources/userscripts/activity_log.user.js; } | pbcopy
   ```

3. Scrapboxに`活動ログでホバー表示を行うUserScript`ページを作り、貼り付け

4. 自分のユーザー名のページに次の2行を追加し、Scrapboxを再読み込み

   ```text
   code:script.js
    import('/api/code/<プロジェクト名>/活動ログでホバー表示を行うUserScript/script.js')
   ```

`app/activity_log/charts.py`でグラフの配置を変えた場合は、スクリプトの定数も合わせて変え、登録し直してください。
