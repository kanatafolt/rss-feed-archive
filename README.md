# rss-feed-archive
ホヨバゲーなどのYouTubeチャンネルの更新情報をRSSフィードで定期取得して保管するGitHub Actions用publicリポジトリ

## 取得対象の変更

[channels.csv](channels.csv) の先頭行 `handle` を残し、1行につき1つ
`@Genshin_JP` のようにハンドルを記入します。行を削除すると次回から取得を停止し、保存済みの履歴は残ります。

## 実行と保存

デフォルトブランチに反映すると GitHub Actions が毎時17分に実行を予定します。
手動実行は Actions → Archive YouTube videos → Run workflow から行えます。
APIキーは不要です。保存には GitHub Actions から実行ブランチへの直接 push が必要です。

- 初回は公開ページからチャンネルIDを取得し、`archive/@ハンドル.txt` に保存します。再取得するには該当ファイルを削除します。公開ページを取得できない場合は、このファイルに正しいチャンネルIDを1行で指定できます。
- 初回はRSSに掲載中の投稿を保存し、以降は未保存の動画IDだけを追記します。RSSから外れた過去の投稿は取得できません。配信予定、アーカイブ、Shortsなども掲載されていれば保存します。
- `archive/<チャンネルID>.jsonl` に動画ID、チャンネルID、タイトル、公開日時、動画URLを1行1件で記録します。動画本体は保存しません。
- 一部の取得に失敗しても他のチャンネルの結果は保存し、実行を失敗として報告します。

Python 3.12 で `python3 -m pip install yt-dlp==2026.12.12` を実行してください。ローカルでの取得は `python3 archive.py`、通信なしのテストは `python3 -m unittest` で実行できます。
main で channels.csv、archive.py、ワークフローのいずれかを更新したときも取得を実行します。

チャンネルとアップロード一覧のRSSが両方取得できない場合は、yt-dlp で「動画」タブの先頭15件を確認します。この場合は配信やShortsが対象外になることがあります。公開日時を取得できない場合は、初回取得時刻をその時間の00分に切り下げて `published` にUTCで保存し、`published_estimated: true` を付けます。例えば日本時間16:47に取得した場合は日本時間16:00（UTC 07:00）です。再取得時もこの値を維持し、RSSで公開日時が判明したら正確な日時に更新してフラグを削除します。

タイトルはRSSと「動画」タブで日本語表示を指定します。日本語の文字がない場合は「動画」タブの最新15件と動画IDで照合し、日本語表示のタイトルが見つかれば保存済みのタイトルも更新します。日本語版が見つからない場合は元のタイトルを維持します。機械翻訳は行いません。

## 概要欄の抜粋

`description_preview` には概要欄の空行と区切り線を除き、各行の前後の空白を取り除いて半角スペースでつなぎ、冒頭から最大120文字を1行で保存します。RSSまたは「動画」タブに概要がない場合は、初回登録時と既存データへの項目追加時に動画ページも確認します。空欄や取得失敗時は `null` を保存し、次回以降にRSSなどで取得できれば補完します。

手動実行で `refresh_previews` にチェックを入れると、登録中のチャンネルの保存済み動画も動画ページから再取得します。取得できない場合は既存の抜粋を維持します。

## サムネイル

`thumbnail_url` に YouTube のサムネイル画像（hqdefault.jpg、通常480×360）の直リンクを保存します。画像本体は保存しません。動画の削除や非公開化で画像が表示できなくなることがあります。

## 最新動画の一覧

[Reel Shelf](https://kanatafolt.github.io/rss-feed-archive/) は登録中の全動画を新着順に表示します。初期表示は「動画」のみです。「各最新1本」で各チャンネルの新着を比較できます。[ゲーム別](https://kanatafolt.github.io/rss-feed-archive/#games) は行ごとに左右にスクロールできます。ゲーム選択と検索は表示を切り替えても維持します。推定日時が同じ場合はファイル内で先にある動画を優先します。

Settings → Pages → Source は GitHub Actions を使用します。独立した Publish video list が取得処理の終了後（一部失敗時も含む）に main の保存データから再生成します。新しいチャンネルは取得後にハンドル名で表示されます。表示名は build_pages.py の NAMES で指定できます。

ローカル確認には python3 build_pages.py を実行し、python3 -m http.server 8000 --directory _site で配信します。

公開時のみ channel_icons.py で公式チャンネルの画像を取得します。取得できない場合は略称を表示します。

### 画面の復元

改修前のタグは [pages-v1](https://github.com/kanatafolt/rss-feed-archive/tree/pages-v1) です。今後も大きな変更の前に公開中のコミットに新しいタグを付けます。
作業ツリーがクリーンな最新の main から復元用ブランチを作り、次の操作で表示部分だけを戻せます。archive/、channels.csv、収集処理はそのまま残ります。

```sh
git restore --source=pages-v1 -- web/ build_pages.py .github/workflows/pages.yml
python3 build_pages.py
git diff --stat
```

確認後、変更をコミットして main に反映すると再公開されます。旧版のワークフローは channel_icons.py を使用しません。

## 動画種別

Archive YouTube videos は archive.py による取得後、保存コミット前に python3 classify.py を実行します。各 JSONL の各行に video_type を記録します。分類済みの動画は再照会しません。種別なしと unknown は毎回同じ手順で判別するため、過去分も対象です。

- short はショート、live はライブ（アーカイブを含む）、video は通常動画です。
- YouTube の shorts、streams、videos タブの先頭各90件を順に動画IDで照合します。未解決のものは視聴ページで同じ動画IDの isLiveContent が true なら live とします。
- 照合できない動画は unknown にし、次回再試行します。削除・非公開、タブの掲載範囲外などで未判定が残る場合があります。
- 全タブで種別を1つ選択します。タブ移動時は選択を保ち、再読み込みで「動画」に戻ります。「各最新1本」は絞り込み後に各ゲームの先頭を表示します。ブラウザでは種別の調査を行いません。

分類導入前の復元地点は [pages-v5](https://github.com/kanatafolt/rss-feed-archive/tree/pages-v5) です。表示だけ戻す場合は git restore --source=pages-v5 -- web/ build_pages.py を使います。分類も停止する場合は archive.py と .github/workflows/youtube.yml も同じタグから復元できます。archive/ は巻き戻さず、蓄積した動画を保持してください。

## 公開日時の補完と新着

チャンネルRSSの公開日時がない場合、分類時に published.py が動画種別ごとの再生リストRSS（UULF、UUSH、UULV、動画は人気順の UULP も対象）を確認します。チャンネルIDと動画IDが一致し、タイムゾーンを含む published が取れた場合だけ推定値を置き換えます。取得できなければ推定表示を維持し、次回も照合します。

初回の一括補完では85本を上記RSSから、掲載範囲を外れた残り3本を公式再生リストのRSSから復元しました（[照合記録](https://github.com/kanatafolt/rss-feed-archive/actions/runs/50214100955)）。既存の確定日時は維持しています。復元地点は pages-v6 です。

新着は日本時間の朝5時から始まる日を基準に、前日の朝5時から現在までです。未来の日時は除外します。端末の時計と保存された公開日時を使い、表示時にYouTubeへ日時の問い合わせは行いません。

## シリーズ別

[シリーズ別](https://kanatafolt.github.io/rss-feed-archive/#series) では、ゲームごとに全シリーズを展開し、各行を新着順に横スクロールできます。ライブはゲームごとに1行で表示します。

公開時に series.py の VIDEOS と SHORTS でゲームごとにタイトルを照合します。文字列は部分一致、組は表示名と正規表現です。上から最初に一致した分類を採用し、該当しない作品や新しいゲームは「その他」に入ります。表記変更は同じ規則に別名を追加すると、保存済みの動画にも次回の公開時に反映されます。収集した原本は変更しません。
