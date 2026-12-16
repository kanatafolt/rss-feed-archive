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

チャンネルとアップロード一覧のRSSが両方取得できない場合は、yt-dlp で「動画」タブの先頭15件を確認します。この場合は配信やShortsが対象外になることがあります。公開日時は null とし、後でRSSに掲載されていれば補完します。
