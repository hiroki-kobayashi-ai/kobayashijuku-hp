# 有限会社小林塾 コーポレートサイト

- 公開先：https://kobayashijuku.co.jp/ （GitHub Pages）
- HTMLは `build.py` が作ります。手で直すのは次だけです。
  - お知らせ：`data/news.json`（新しいものを上に）
  - 制作動画：`data/videos.json`（YouTubeチャンネルに公開した動画は毎朝自動で追加）
  - 制作実績：`data/works.json`（画像は `img/works/`）
  - SNS・チャンネル・GA4：`data/site.json`
  - コラム：`column/posts/YYYY-MM-DD-名前.md`（先頭に title / date / tag / description）
- 更新は GitHub Actions（`.github/workflows/build.yml`）が毎朝6:10と、上のファイルを変えたときに自動で行います。

## 規約・個人情報・特商法のページ（2026-12-23 法務部）

- `terms.html`・`privacy.html`・`tokushoho.html`・`kiyaku*.html` は、**公開中のHTMLが正本**です。HTMLを直接直します。`build.py` の中の同じページの文は古い版で、公開中のページには使われません。
- 正本の文は、マイドライブ「10_法務部」の文書です。文を変えるときは、法務部の文書を先に直し、改定日を書き足します。
- 値段や条件を変えたら、`tokushoho.html` と各規約の金額もそろえます。
- 日付の決まった切り替え：【済み】2027年1月1日に動画の「初回80%OFF」、飲食店キャンペーン、採用まるごとスターターセットを終えた（2026年12月24日 小林さん決定。延長なし）。フォーム営業代行の「10万円引き」は期限未定のため、そのまま。2027年2月1日に法定研修動画を19,800円（税別）へ。
