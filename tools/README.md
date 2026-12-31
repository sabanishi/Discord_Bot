# tools

手元で実行するコマンドです。プロジェクトルートで、`.env`を環境変数として読み込んで実行します。

## 活動ログの手動更新

`活動ログ`ページを更新します。今日の分は途中経過として載ります。

```bash
set -a; source .env; set +a; python -m tools.update_activity_log
```

## 活動ログの見本作成

`活動ログ`ページの見本を`build/activity_log`に作り、ブラウザで開きます。ScrapboxとGyazoへの書き込みは行いません。

```bash
set -a; source .env; set +a; python -m tools.preview_activity_log --open
```

`records.csv`の数値を書き換えて、グラフを描き直すこともできます。

```bash
python -m tools.preview_activity_log --records build/activity_log/records.csv --open
```

## 被リンク数の警告の確認

警告の対象になるページを、Discordへ送らずに表示します。

```bash
set -a; source .env; set +a; python -m tools.check_link_warnings
```

- `--project`: Scrapboxプロジェクト名
- `--sid`: `connect.sid`の値
- `--threshold`: 警告閾値
- `--resolve-threshold`: 警告解除閾値（警告閾値未満）
- `--config-page`: 除外設定ページ名
- `--watch`: 終了せず繰り返し確認
- `--interval-seconds`: `--watch`の確認間隔（秒）

## ミラーリングの手動実行

ミラーリングを1回実行します。

```bash
set -a; source .env; set +a; python -m tools.run_mirroring
```

- `--preview`: 書き込みを行わず、対象ページと置換ルールだけを表示
