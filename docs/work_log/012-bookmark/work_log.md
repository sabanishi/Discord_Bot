# ブックマーク機能の実装

## 目的

Discordのブックマーク用チャンネルに貼ったURLから、Scrapboxにブックマークページを作成できるようにする。PCとスマホの両方から、URLをコピーして貼るだけで登録できることを狙う。

## 対象

- 対象機能: ブックマーク機能
- 対象ファイル: `app/bookmark.py`、`app/discord_bot.py`、`app/config.py`、`app/runtime.py`、`tests/unit/test_bookmark.py`、`tests/unit/test_discord_bot.py`、`tests/unit/test_config.py`、`tests/unit/test_runtime.py`
- 関連仕様書: `docs/specifications/ブックマーク機能仕様.md`、`docs/specifications/アプリケーション仕様.md`

## 作業記録

### 2026-11-25

#### 実施内容

- ユーザーと要件をすり合わせ、仕様書`ブックマーク機能仕様.md`を作成した。共通仕様書へ機能一覧と環境変数`BOOKMARK_CHANNEL_ID`を追記し、`GYAZO_ACCESS_TOKEN`の用途を更新した。
- 仕様を表すテストを先に作成し、未実装により失敗することを確認した（`app.bookmark`の未存在、設定項目・Intents・`on_message`の未実装で8件失敗）。
- `app/bookmark.py`を追加した。
  - 投稿の解析（1行目がURLだけの投稿を対象にし、2行目以降を本文として保持）
  - HTMLからの`og:title`、`<title>`、`og:image`の抽出
  - Webページと画像の取得
  - Scrapboxのページ存在確認と、import APIによるページ作成
  - 添付画像またはOGP画像のGyazoアップロード
  - 投稿への返信と警告チャンネルへの通知
- `app/discord_bot.py`でMessage Content Intentを有効にし、`on_message`からブックマーク処理を呼ぶようにした。
- `app/config.py`に`bookmark_channel_id`と`gyazo_access_token`を追加した。
- `app/runtime.py`で、`BOOKMARK_CHANNEL_ID`が設定されているのに`GYAZO_ACCESS_TOKEN`がない場合に起動を止めるようにした。

#### 確認結果

- 実行したテスト: `python3 -m pytest tests/unit tests/integration`
- テスト結果: 223件成功。`test_diary_service.py::test_template_without_title_is_rejected`は除外した。作業環境ではファイル削除が許可されず、テストの後片付け（一時ファイルの削除）が失敗するためで、今回の変更とは無関係である。このとき残った`tests/unit/empty_template.txt`は`_to_delete/`へ移動した。
- 外部サービスへの接続結果:
  - 作業環境のネットワーク制限により、`scrapbox.io`への接続はできなかった。ページ存在確認とページ作成の実通信は未確認である。
  - `github.com`のページについては実際にHTMLを取得し、`og:title`と`og:image`を正しく抽出できることを確認した。OGP画像の取得は、画像ホストが許可リスト外のため確認できなかった。

#### 判断・注意事項

- 添付画像の読み込み失敗は、Gyazoアップロード失敗と同じく「画像なしで作成し、返信で通知する」扱いにした。OGP画像のダウンロード失敗は、仕様どおり通知せず画像なしで作成する。
- 1枚目の画像は、`content_type`が`image/`で始まる最初の添付ファイルとした。
- Bot自身の投稿は、`message.author == client.user`で判定して無視する。他のBotの投稿は無視しない。
- `GyazoClient`はContent-Typeを`image/png`固定で送るが、既存コードの変更は避けて流用した。
- HTMLは常にUTF-8としてデコードしている。Shift_JISなど他の文字コードのページでは、タイトルが文字化けする可能性がある。
- 運用時は、Discord Developer PortalでMessage Content Intentを有効にし、環境変数`BOOKMARK_CHANNEL_ID`と`GYAZO_ACCESS_TOKEN`を設定する必要がある。

### 2026-11-25（受付リアクションの追加）

#### 実施内容

- 処理が始まったことを投稿者がわかるように、ブックマーク対象の投稿へ処理開始前に👍リアクションを付けるようにした（`app/bookmark.py`の`handle_bookmark_message`）。
- 仕様書の「Discord通知」へ受付リアクションを追記した。
- テストを先に追加し、リアクションが処理開始前に付く仕様のテストが失敗することを確認してから実装した。

#### 確認結果

- 実行したテスト: `python3 -m pytest tests/unit tests/integration`（`test_template_without_title_is_rejected`は前回と同じ理由で除外）
- テスト結果: 全件成功
- 外部サービスへの接続結果: 接続していない。

#### 判断・注意事項

- リアクションを付けるのは、ブックマーク対象と判定した投稿（1行目がURLだけの投稿）に限った。無視する投稿にも付けると、処理されたと誤解されるため。
- リアクションの追加に失敗しても、ブックマーク処理は続ける。
- 運用時、Botにはチャンネルで「リアクションの追加」と「メッセージ履歴を読む」の権限が必要である。

### 2026-11-25（通知文の口調変更）

#### 実施内容

- 成功・失敗時の返信と警告チャンネルへの通知を、天童ケイ（ブルーアーカイブ）らしい口調に変更した。
- 口調は、ロビーボイスなどの公開情報（丁寧語、世話焼き、素直になりきれない言い回し）を参考に、オリジナルの文言として作成した。
- テストを文言の完全一致に改め、失敗することを確認してから実装した。仕様書の返信内容の表を更新した。

#### 確認結果

- 実行したテスト: `python3 -m pytest tests/unit tests/integration`（`test_template_without_title_is_rejected`は前回と同じ理由で除外）
- テスト結果: 全件成功
- 外部サービスへの接続結果: 接続していない。

#### 判断・注意事項

- 警告チャンネルへの通知は、運用者が状況を把握しやすいよう、口調を抑えてURLと原因を明記した。
- 添付画像の読み込みに失敗した場合も、画像失敗時の文言（Gyazoにアップロードできなかった旨）で通知される。

### 2026-12-03（タイトルに`[]`を含むとページ作成に失敗する問題の調査）

#### 実施内容

- ソースコードは変更せず、原因の調査だけを行った。
- 実際のエラーは、import APIが返した`status=400, body={"name":"BadRequestError","message":"Title should not use bracket ([ ] is included) at \"[AI] Soten, Fusion & Potential - Kongorea\""}`だった。
- Scrapboxのフロントエンド（`/assets/chunks/chunk-IJ7XFWAB.js`、`dedicated-worker.js`）から、上記エラー文を含むタイトル検証の定義を見つけた。検証内容は以下のとおり。
  1. 文字列であること（`Title must be a String`）
  2. 空でないこと（`Title is missing`）
  3. 長さが1以上240以下であること（`Title is too short` / `Title is too long`。長さはJavaScriptの`length`なのでUTF-16単位）
  4. 改行（`\r` `\n` `\u2028` `\u2029`）を含まないこと
  5. `.`と`/`だけで構成されていないこと（`/^[./]+$/`。`.`、`..`、`/`など）
  6. `[`または`]`を含まないこと
  7. 末尾が`.icon`（後ろの空白を含む）でないこと
  8. `http://`または`https://`を含まないこと
- `page_exists`（`GET /api/pages/:project/:title`）は、`[]`を含むタイトルでも正常に応答することを公開プロジェクトで確認した。失敗していたのは`create_page`（import API）である。

#### 確認結果

- 実行したテスト: なし（調査のみ）
- 外部サービスへの接続結果:
  - 内蔵ブラウザから公開プロジェクト（help-jp、scrapboxlab、villagepump）のAPIを読み取りで利用した。sabanishiは非公開のため読めなかった。
  - import APIへの書き込みは行っていない。

#### 判断・注意事項

- `[]`を含むタイトルの既存ページは存在する（例: scrapboxlab「[新規ページ]を作成したときに…」2023-05-22作成）。エディタでは作れるが、import APIは上記の検証で拒否する。
- 現在の実装で上記の検証に掛かるのは以下の場合である。
  - タイトルに`[`、`]`を含む（今回の事象）
  - タイトルに`http://`、`https://`を含む。特に、Webページの取得やタイトルの読み取りに失敗した場合は、URLそのものをタイトルにする仕様のため、必ず失敗する。
  - タイトルが`.icon`で終わる
  - タイトルが`.`と`/`だけで構成される
  - タイトルがUTF-16単位で240を超える
- 改行と前後の空白は`_normalize_text`で除去されるため、検証に掛からない（`\u2028`、`\u2029`もPythonの`str.split()`で分割される）。空のタイトルはURLへの置き換えになるため、空のまま送られることはない。
- タイトル全体が`.`または`..`の場合、`page_exists`のURLがyarlによって正規化され、ページ一覧のAPIを呼んでしまう。結果は「ページなし」扱いになり、その後import APIで拒否される。

### 2026-12-03（タイトルの`[]`を`()`へ置き換え）

#### 実施内容

- ユーザーの指示により、ブックマークページのタイトルに含まれる`[`を`(`へ、`]`を`)`へ置き換えるようにした（`app/bookmark.py`の`replace_title_brackets`。`BookmarkService.create_bookmark`でタイトル決定直後に適用）。
- 置き換え後のタイトルで、同名ページの確認、ページ作成、ページ本文1行目、返信するURLを扱う。
- 仕様書の「Webページ情報の取得」へ置き換えの仕様を追記した。
- テストを先に3件追加し、未実装により失敗することを確認してから実装した。
  - `[AI] Soten, Fusion & Potential - Kongorea`が`(AI) Soten, Fusion & Potential - Kongorea`として作成されること（タイトル、本文1行目、ページURL）
  - 複数・不対の`[` `]`もすべて置き換えること
  - 同名ページの確認が置き換え後のタイトルで行われること

#### 確認結果

- 実行したテスト: `python3 -m pytest tests/unit tests/integration`
- テスト結果: 226件成功、4件失敗。失敗は`HandleBookmarkMessageTests`の返信文言を検証する4件で、今回の変更前から失敗しており今回の変更とは無関係である。
- 外部サービスへの接続結果: 作業環境から`scrapbox.io`へ接続できないため、実際のページ作成は未確認である。

#### 判断・注意事項

- 置き換えの対象は指示どおり`[` `]`だけとした。import APIの他の検証（`http://`・`https://`を含む、`.icon`で終わる、`.`と`/`のみ、240超）への対応は行っていない。
- URLをタイトルにする場合も置き換えは適用されるが、`https://`を含むため引き続きimport APIで拒否される。

### 2026-12-10（YouTubeの動画ページをoEmbedで扱う）

#### 実施内容

- `https://www.youtube.com/watch?v=4SGuenXU4Ac`と`https://mebuki.moe/app/t/TX9-rGziKQ`のブックマーク失敗について原因を調査した。
- ユーザーの指示により、YouTubeの動画ページだけを特別扱いするようにした（`app/bookmark.py`）。
  - `_is_youtube_watch_url`: ホストが`www.youtube.com`または`youtube.com`、パスが`/watch`のURLを判定する。
  - `WebPageFetcher.fetch_youtube_title`: oEmbed API（`https://www.youtube.com/oembed?url=...&format=json`）から`title`を取得する。取得失敗、JSON不正、`title`なし・空の場合は`None`を返す。
  - `BookmarkService._fetch_metadata`: YouTubeの動画ページでoEmbedのタイトルを取得できた場合は、画像URLなしのメタデータを返す。取得できない場合は従来どおりHTMLを取得する。
  - `WebFetcher`プロトコルへ`fetch_youtube_title`を追加した。
- 仕様書の「Webページ情報の取得」「画像」へYouTubeの扱いを追記した。
- テストを先に追加し、未実装により失敗することを確認してから実装した。
  - oEmbedのタイトルでページを作成し、HTML・サムネイルを取得せず、ページが「タイトル」「[URL]」「投稿2行目以降」になること
  - `youtube.com/watch`（wwwなし）も対象になること
  - 添付画像はGyazoへアップロードして載せること
  - oEmbedのタイトルの`[]`も`()`へ置き換えること
  - oEmbedで取得できない場合はHTMLのタイトルとog:imageで作成すること
  - `youtu.be`、`m.youtube.com`、`/shorts/`は従来どおりHTMLを使うこと
  - `fetch_youtube_title`が正しいエンドポイントを呼び、タイトルを正規化して返すこと、失敗時に`None`を返すこと

#### 確認結果

- 実行したテスト: `python3 -m pytest tests/unit tests/integration`
- テスト結果: 234件成功、4件失敗。失敗は`HandleBookmarkMessageTests`の返信文言を検証する4件で、今回の変更前から失敗しており今回の変更とは無関係である。
- 外部サービスへの接続結果: 作業環境から`www.youtube.com`、`mebuki.moe`、`scrapbox.io`へ接続できないため、Botと同じ条件での取得と実際のページ作成は未確認である。
  - WebFetch経由で、対象動画のoEmbedが`title`「【Claude Code】AIで動画編集する！やり方全部見せます【Opus5.5・Remotion・ElevenLabs】」を返すことを確認した。
  - WebFetch経由で、`https://mebuki.moe/app/t/TX9-rGziKQ`の`<title>`と`og:title`がサイト共通の「めぶき☆ちゃんねる」、`og:image`がサイトのロゴであることを確認した。

#### 判断・注意事項

- YouTubeの失敗原因は、Botの実行環境で取得したHTMLが動画ページでないこと（同意画面、ボット判定など）か、取得失敗でURLがタイトルになりimport APIに拒否されたことと推定した。実際のエラー文は未確認である。
- mebuki.moeは、スレッドごとのタイトルがHTMLのメタ情報にないため、全スレッドが同じタイトルになる。2件目以降は同名ページとして作成されない。今回は対応していない。
- 対象URLの形、添付画像の扱い、oEmbed失敗時の扱いはユーザーに確認して決めた（`www.youtube.com/watch`のみ、添付画像は使う、失敗時はHTML取得へ切り替え）。oEmbed失敗時は従来の処理そのものになるため、og:imageのサムネイルも載る。

### 2026-12-10（めぶき☆ちゃんねるのスレッドをDiscordの埋め込みで扱う）

#### 実施内容

- めぶき☆ちゃんねるのスレッドのタイトル取得方法を調査した。
  - 未ログインでスレッドURLを開くとトップページが返り、HTMLのタイトル・`og:title`はサイト共通の「めぶき☆ちゃんねる」、`og:image`はロゴである。スレッドのタイトルはHTMLに含まれない。
  - サイトのJSに`/api/thread/{ID}/messages`があることを確認したが、未ログインでの呼び出しは作業環境の権限判断で拒否され、試していない。
  - 利用規約第3条第15号（サービスの機能を介さずにAPIサーバーへ直接アクセスする行為）、第18号（投稿者の許可なく他サービスへ転載・複製する行為）に当たるため、ログインしてAPIから取得する方式はユーザーと相談のうえ採用しなかった。
  - Discordにリンクを貼るとスレッドのタイトルと画像が埋め込みで表示されることから、Discordが付ける埋め込みを使う方式をユーザーと決めた。
- `app/bookmark.py`
  - `_is_mebuki_thread_url`: ホストが`mebuki.moe`、パスが`/app/t/`で始まるURLを判定する。
  - `metadata_from_embed`: 埋め込みのタイトル（正規化）と画像（`image.proxy_url`、`image.url`、`thumbnail.proxy_url`、`thumbnail.url`の順）を`PageMetadata`にする。
  - `DiscordEmbedWaiter`: 投稿に埋め込みがあればそれを使い、なければ`message_edit`イベントで同じメッセージに埋め込みが付くのを最大30秒待つ。タイムアウト時は`None`を返す。
  - `BookmarkService.create_bookmark`に`embed_metadata`を追加し、タイトルがあればWebページを取得せずに使う。なければ従来どおり取得する。
  - `handle_bookmark_message`に`embed_waiter`を追加し、めぶきのスレッドURLのときだけ埋め込みを待つ。待つのは👍のリアクション後で、待機中の例外も従来の失敗通知に含まれる。
  - `BookmarkMessage`プロトコルに`id`と`embeds`を追加した。
- `app/discord_bot.py`: `DiscordEmbedWaiter(self.client)`を`handle_bookmark_message`へ渡すようにした。
- 仕様書の「Webページ情報の取得」「画像」「Discord通知」へ追記した。
- テストを先に追加し、未実装により失敗すること（`DiscordEmbedWaiter`等のImportError）を確認してから実装した。
  - 埋め込みのタイトルと画像でページを作成し、Webページを取得しないこと（タイトル、ページ本文、Gyazoへのアップロード内容）
  - 添付画像が埋め込みの画像より優先されること
  - 埋め込みに画像がない場合は画像行なしで作成されること
  - 埋め込みのタイトルの`[]`も置き換えること
  - 埋め込みがない場合、タイトルがない場合は従来のルートになること
  - `metadata_from_embed`の画像の優先順位と、空のタイトルの扱い
  - `DiscordEmbedWaiter`が既存の埋め込みを待たずに使うこと、別メッセージや埋め込みなしの更新を無視すること、タイムアウトで`None`を返すこと、`message_edit`を30秒で待つこと
  - `handle_bookmark_message`がめぶきのスレッドURLだけ、リアクション後に埋め込みを待つこと
  - `DiscordBot.on_message`が`DiscordEmbedWaiter(bot.client)`を渡すこと

#### 確認結果

- 実行したテスト: `python3 -m pytest tests/unit tests/integration`
- テスト結果: 249件成功、4件失敗。失敗は`HandleBookmarkMessageTests`の返信文言を検証する4件で、今回の変更前から失敗しており今回の変更とは無関係である。
- 外部サービスへの接続結果: Discord、Scrapbox、Gyazoへの実接続は行っていない。実際に埋め込みの更新イベントが届くことと、プロキシURLから画像を取得できることは未確認である。

#### 判断・注意事項

- discord.pyの`message_edit`は、更新前のメッセージがキャッシュにある場合だけ発生する。直前に`on_message`で受け取ったメッセージなので通常はキャッシュにあるが、ない場合は30秒後に従来のルートになる。
- discord.pyはキャッシュ済みのメッセージを更新時にその場で書き換えるため、`message.embeds`の確認と`wait_for`の登録の間に`await`を挟まないようにしている。
- 埋め込みを待つ間、`on_message`のタスクは最大30秒続くが、discord.pyはイベントごとにタスクを分けるため他の処理は止まらない。
- 埋め込みが来ない場合の従来のルートでは、めぶきのスレッドは「めぶき☆ちゃんねる」のタイトルになり、2件目以降は同名ページとして作成されない（ユーザーの指示どおり）。
- >>0の画像をGyazoとScrapboxへ載せることは、利用規約第3条第18号の転載・複製に当たる可能性があることをユーザーへ伝えたうえで、ユーザーの判断で採用した。

### 2026-12-10（ニコニコ動画の動画ページでOGP画像を使わない）

#### 実施内容

- ユーザーの指示により、ニコニコ動画の動画ページではYouTubeと同じくOGP画像を載せないようにした（`app/bookmark.py`）。
  - `_is_niconico_watch_url`: ホストが`www.nicovideo.jp`または`nicovideo.jp`、パスが`/watch/`で始まるURLを判定する。
  - `BookmarkService._fetch_metadata`: 上記URLでは、HTMLから読み取ったタイトルだけを使い、画像URLを`None`にする。
- 仕様書の「Webページ情報の取得」「画像」へ追記した。
- テストを先に追加し、未実装により失敗することを確認してから実装した。
  - `og:title`でページを作成し、`og:image`を取得しない（wwwあり・なし）
  - 添付画像は使う
  - `nico.ms`、`sp.nicovideo.jp`、`/user/`などは従来どおり`og:image`を使う

#### 確認結果

- 実行したテスト: `python3 -m pytest tests/unit tests/integration`
- テスト結果: 252件成功、4件失敗。失敗は`HandleBookmarkMessageTests`の返信文言を検証する4件で、今回の変更前から失敗しており今回の変更とは無関係である。
- 外部サービスへの接続結果: WebFetch経由で、`https://www.nicovideo.jp/watch/sm46314809`の`og:title`が「なぜ？謎？！ANSWER／さとうささら＆四国めたん【CeVIOカバー】」、`<title>`が末尾に「 - ニコニコ動画」が付いたものであることを確認した。Botからの取得とページ作成は未確認である。

#### 判断・注意事項

- `og:title`がユーザーの期待するタイトルと一致したため、YouTubeのようなoEmbedは使わず、タイトルは従来のHTML取得のままとした。
- 対象URLの形と添付画像の扱いは、YouTubeで確認した方針（wwwあり・なし、添付画像は使う）に合わせた。
- HTMLの取得に失敗した場合はURLがタイトルになり、従来どおりimport APIで拒否される。

### 2026-12-14

- 同じBotを使うショートカットからのURL単独投稿を受付対象にした。結果返信にはメッセージ参照があるため再処理しない。
- 受付テストで変更前の失敗と変更後の成功を確認。関連65テストのうち61件成功。既存の返信文言に関する4件は期待値と不一致。Discord・iPhoneでの実動作は未確認。

## 未完了事項

- [ ] 実環境で、ブックマーク用チャンネルからページが作成されることを確認する（ページ作成後に再取得し、内容まで確認する）。
- [ ] URLそのもの（`/`を含む）をタイトルにしたページが、import APIで正しく作成されるか確認する。→ `http://`、`https://`を含むタイトルはimport APIで拒否されることが判明した（2026-12-03）。
- [x] タイトルの`[]`を`()`へ置き換える（2026-12-03）。
- [ ] import APIのタイトル検証に掛かる残りのタイトル（URL、`.icon`終わり、`.`/`/`のみ、240超）の扱いを決めて実装する。
- [ ] 実環境で`[]`を含むタイトルのページが`()`に置き換わって作成されることを確認する。
- [ ] 実データを書き込むライブテスト（`tests/live`）を追加するか判断する。
- [ ] 成功時の通知内容を詰める（ユーザーが後で検討する）。
- [ ] `_to_delete/empty_template.txt`を削除する（ユーザー作業）。
- [ ] 実環境でYouTubeの動画ページのブックマークが「タイトル」「[URL]」の形で作成されることを確認する。
- [x] めぶき☆ちゃんねるのスレッドはDiscordの埋め込みからタイトルと画像を取る（2026-12-10）。
- [ ] 実環境で、めぶき☆ちゃんねるのスレッドのブックマークが埋め込みのタイトルと画像で作成されることを確認する。
