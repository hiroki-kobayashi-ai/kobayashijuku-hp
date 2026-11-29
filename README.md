# 有限会社小林塾 コーポレートサイト

- 公開先：https://kobayashijuku.co.jp/ （GitHub Pages）
- HTMLは `build.py` が作ります。手で直すのは次だけです。
  - お知らせ：`data/news.json`（新しいものを上に）
  - 制作動画：`data/videos.json`（YouTubeチャンネルに公開した動画は毎朝自動で追加）
  - 制作実績：`data/works.json`（画像は `img/works/`）
  - SNS・チャンネル・GA4：`data/site.json`
  - コラム：`column/posts/YYYY-MM-DD-名前.md`（先頭に title / date / tag / description）
- 更新は GitHub Actions（`.github/workflows/build.yml`）が毎朝6:10と、上のファイルを変えたときに自動で行います。
