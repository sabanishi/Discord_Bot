# 日記テンプレートのScrapbox移行

## 目的

日記ページのテンプレートを、リポジトリ内の`template.txt`ではなくScrapbox上の`DiaryTemplate`ページで管理できるようにする。

## 対象

- 対象機能: 日記ページ作成機能、日記更新確認機能
- 対象ファイル: `app/diary.py`、`app/jobs.py`、`tests/unit/test_diary_service.py`、`tests/unit/test_jobs.py`、`tests/unit/test_main_jobs.py`
- 関連仕様書: `docs/specifications/日記ページ作成機能仕様.md`、`docs/specifications/日記更新確認機能仕様.md`

## 作業記録

### 2026-12-03

#### 実施内容

- 仕様を表すテストを先に修正・追加し、未実装により6件失敗することを確認した。
  - `build_page_from_template`がテンプレート行のリストを受け取り、全変数を展開した行を返すこと
  - 本文が空、または本文1行目が空のテンプレートを拒否すること
  - `DiaryClient.fetch_template_lines`が`/api/pages/<project>/DiaryTemplate`を取得し、タイトル行を除いた本文を返すこと
  - 作成ジョブ・確認ジョブが取得したテンプレートからページ内容を生成すること
- `app/diary.py`
  - 定数`DIARY_TEMPLATE_TITLE = "DiaryTemplate"`を追加した。
  - `build_page_from_template`の第2引数を、ファイルパスからテンプレート行のリスト`template_lines`へ変更した。
  - `DiaryClient.fetch_template_lines`を追加した（既存の`fetch_page_lines`で取得し、1行目のタイトル行を除く）。
- `app/jobs.py`の`run_create_job`と`run_check_job`で、実行のたびに`DiaryTemplate`ページを取得するようにした。
- `tests/unit/test_main_jobs.py`の`FakeDiaryClient`に`fetch_template_lines`を追加した。
- 仕様書2件へテンプレートの取得元と変数を記載した。

#### 確認結果

- 実行したテスト: `python3 -m pytest tests/unit tests/integration`
- テスト結果: 223件成功、4件失敗。失敗は`tests/unit/test_bookmark.py`の返信文言を検証する4件で、今回の変更前から失敗しており今回の変更とは無関係である。
- 外部サービスへの接続結果: 作業環境から`scrapbox.io`の名前解決ができず、実際の`DiaryTemplate`ページの取得は未確認である。

#### 判断・注意事項

- テンプレートページは日記と同じ`COSENSE_PROJECT`のプロジェクトから取得する。
- 確認ジョブも確認時点のテンプレートを使う。日中にテンプレートを編集すると、当日の未更新判定が正しく行われない可能性がある。
- テンプレート取得に失敗した場合の代替処理（`template.txt`へのフォールバックなど）は追加していない。取得失敗は既存のエラー通知の対象になる。
- `template.txt`はコードから参照されなくなったが、作業環境ではファイル削除が許可されていないため残している。

## 未完了事項

- [ ] 実環境で`DiaryTemplate`ページの取得と日記ページの作成を確認する
- [ ] 不要になった`template.txt`を削除する
