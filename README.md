# [GitHub Pages を開く](https://kanatafolt.github.io/rss-feed-archive/)

現在は Reel Shelf に直接移動します。左上のメニューから各機能と GitHub リポジトリを開けます。

| 機能 | 公開ページ | 開発・運用 |
| --- | --- | --- |
| Reel Shelf | [公式動画を探す](https://kanatafolt.github.io/rss-feed-archive/reel-shelf/) | [動画の収集・分類・編集](features/reel_shelf/README.md) |

## ディレクトリ

~~~
site/                      トップの転送と共通メニューの CSS・JavaScript
shared/
  menu.html                左ペインのリンク一覧
  games.json               共通のゲーム ID と表示名
  games.py                 ゲーム名の読み込み
features/
  reel_shelf/
    build.py               Reel Shelf のページ生成
    src/                   YouTube 収集・日時照合・分類・キャラ検出
    data/                  チャンネル設定、取得履歴、辞書、手動編集
    web/                   表示と編集の HTML・CSS・JavaScript
    tests/                 収集から出力までのテスト
build_site.py              全機能をまとめるビルド
.github/workflows/
  pages.yml                サイト全体を公開
  youtube.yml              Reel Shelf の定期収集
~~~

共通の [ゲーム一覧](shared/games.json) では、表示名が変わっても同じ ID を維持します。YouTube ハンドルとの対応と表示順は [Reel Shelf の設定](features/reel_shelf/data/channels.csv) にあります。動画データと編集内容は従来のハンドルと動画 ID を引き続き使います。

## ローカル確認

リポジトリ直下から Python 3.12 で実行します。テストと通常ビルドにはネットワーク接続が不要です。

~~~sh
python3 -m unittest
python3 build_site.py
python3 -m http.server 8000 --directory _site
~~~

公開対象は生成物のある `_site/` だけです。公開時は `--online` を指定してチャンネルアイコンも取得します。動画収集をローカルで実行する場合の追加依存は[機能別の説明](features/reel_shelf/README.md)を参照してください。

## 機能の追加

1. `features/<機能名>/` に独立した Python パッケージを作成し、データ・処理・画面・テストをそこに置きます。
2. その直下の `build.py` に `build(site, *, online=False)` を定義します。渡された出力先の中に `index.html` と公開用ファイルを生成します。共通ビルドが自動検出し、例えば `reel_shelf` は `_site/reel-shelf/` に出力します。リンクや静的ファイルには相対パスを使います。
3. [共通メニュー](shared/menu.html) にリンクを追加し、機能の index.html のヘッダー内に `<!-- site-menu -->` を置きます。ビルド時にメニューボタン、左ペイン、CSS、JavaScript が組み込まれます。
4. 定期収集が必要な機能には専用ワークフローを用意します。Actions の標準トークンによる push は次のワークフローを直接起動しないため、[公開ワークフロー](.github/workflows/pages.yml) の `workflow_run.workflows` に収集ワークフロー名を追加します。公開は main の最新データから全機能をまとめて行います。

## 旧版からの移行

トップ URL は Reel Shelf に転送します。旧 `#games`、`#series`、`#characters` などのブックマークは個別ページのパラメーターごと `reel-shelf/` へ転送します。外部から公開 JSON を直接読む場合は `reel-shelf/feed.json`、`reel-shelf/short.json`、`reel-shelf/live.json` を使用してください。

再編直前のタグは [pages-v19](https://github.com/kanatafolt/rss-feed-archive/tree/pages-v19) です。以前の版を確認するには `git worktree add --detach ../reel-shelf-v19 pages-v19` で別ディレクトリを作成できます。旧構成へ戻す場合は、移行後に増えた履歴や編集内容を保持したうえで、データの配置、編集先、収集・公開ワークフローも対応する構成へ戻してください。
