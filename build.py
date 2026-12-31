#!/usr/bin/env python3
"""有限会社小林塾 コーポレートサイト 生成スクリプト

GitHub Actions が毎朝（と更新のたび）にこれを動かします。
- data/*.json（お知らせ・動画・実績・SNS）を読み込む
- YouTube チャンネルの新しい動画を RSS から取ってきて「制作動画」に自動で足す
- column/posts/*.md（コラム）から記事ページと一覧を作る
- sitemap.xml を作る
手で直すのは data/ と column/posts/ だけ。HTML は毎回ここから作り直されます。
"""
import json, os, re, html, datetime, urllib.request, xml.etree.ElementTree as ET
import markdown

ROOT = os.path.dirname(os.path.abspath(__file__))
D = lambda *p: os.path.join(ROOT, *p)
SITE = json.load(open(D("data/site.json"), encoding="utf-8"))
NEWS = json.load(open(D("data/news.json"), encoding="utf-8"))
VIDEOS = json.load(open(D("data/videos.json"), encoding="utf-8"))
WORKS = json.load(open(D("data/works.json"), encoding="utf-8"))
TOOLS = json.load(open(D("data/tools.json"), encoding="utf-8"))
TOOL_PAGES = json.load(open(D("data/tool_pages.json"), encoding="utf-8"))
# 配信停止の受付（Google Apps Script「配信停止ワンクリック受付」）。停止ページのボタンからここへ渡す
KENSHU_FORM = "https://docs.google.com/forms/d/e/1FAIpQLSc4FPcE27VcJZc3EBrnrPLHBOFdlMI2JYNULoJR8luGvZJ-bQ/formResponse"  # 研修動画パック申込（Googleフォーム。回答は「研修動画パック 申込台帳」、info@に通知）
KENSHU_ENTRY = "office:986059278,corp:508472672,service:271511105,staff:443478163,name:1969556201,mail:1740414534,tel:912001286,billto:1116768584,note:1989813311,page:85261896"
STOP_GAS = "https://script.google.com/macros/s/AKfycbzv9s1SZk8yDh6ub-DyRQD8i3nqAfpp2yr6ncIVzJKxEb3aEyWbxVALZEN5mT9CF15eTA/exec"
BASE = SITE["url"].rstrip("/") + "/"
DRAMA = "https://drama.lasalle2023.com/"
EIGYO = "https://eigyo.kobayashijuku.co.jp/"
KEIRI = "https://night-money-client-desk.emuroistarvirtue.chatgpt.site/general/"
LASALLE = "https://lasalle2023.com/"
SRC = "?src=kjhp"
TODAY = datetime.date.today().isoformat()
import hashlib
VER = hashlib.md5((open(os.path.join(ROOT,"assets/style.css"),"rb").read() + open(os.path.join(ROOT,"assets/main.js"),"rb").read())).hexdigest()[:8]
esc = html.escape

# ---------------- YouTube の新着を自動で取り込む ----------------
def fetch_youtube():
    known = {v["id"] for v in VIDEOS}
    added = []
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    for ch in SITE.get("youtube_channels", []):
        try:
            url = "https://www.youtube.com/feeds/videos.xml?channel_id=" + ch["id"]
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read()
            for e in ET.fromstring(raw).findall("a:entry", ns):
                vid = e.find("yt:videoId", ns).text
                title = e.find("a:title", ns).text or ""
                pub = (e.find("a:published", ns).text or "")[:10]
                if vid in known:
                    continue
                title = re.sub(r"[（(]AIショートドラマ見本[）)]", "", title).strip()
                added.append({"id": vid, "title": title, "tag": "新着", "date": pub, "auto": True})
                known.add(vid)
        except Exception as ex:  # 取れない日は前回のまま
            print("youtube skip:", ch.get("name"), ex)
    if added:
        added.sort(key=lambda v: v.get("date", ""), reverse=True)
        VIDEOS[:0] = added
        json.dump(VIDEOS, open(D("data/videos.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print("youtube added:", [a["id"] for a in added])

# ---------------- Instagram の最新投稿を自動で取り込む ----------------
# GitHub の Secrets に IG_TOKEN（Instagramの長期アクセストークン）を入れると動く。無いときは何もしない。
def fetch_instagram():
    tok = os.environ.get("IG_TOKEN", "").strip()
    if not tok:
        return
    try:
        q = "https://graph.instagram.com/me/media?fields=id,caption,media_type,media_url,thumbnail_url,permalink,timestamp&limit=12&access_token=" + tok
        items = json.loads(urllib.request.urlopen(q, timeout=30).read()).get("data", [])
        os.makedirs(D("img/ig"), exist_ok=True)
        out = []
        for it in items:
            src = it.get("thumbnail_url") if it.get("media_type") == "VIDEO" else it.get("media_url")
            if not src:
                continue
            fn = f"img/ig/{it['id']}.jpg"
            if not os.path.exists(D(fn)):
                open(D(fn), "wb").write(urllib.request.urlopen(src, timeout=30).read())
            cap = (it.get("caption") or "").split("\n")[0][:60]
            out.append({"img": fn, "url": it["permalink"], "caption": cap, "date": it.get("timestamp", "")[:10], "video": it.get("media_type") == "VIDEO"})
            if len(out) >= 8:
                break
        if out:
            json.dump(out, open(D("data/instagram.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            print("instagram:", len(out))
        # トークンの有効期限（60日）を延ばす
        urllib.request.urlopen("https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token=" + tok, timeout=30).read()
    except Exception as ex:
        print("instagram skip:", ex)

def ig_grid():
    p = D("data/instagram.json")
    if not os.path.exists(p):
        return ""
    items = json.load(open(p, encoding="utf-8"))
    if not items:
        return ""
    cells = "".join(f'<a class="ig rv" href="{it["url"]}" target="_blank" rel="noopener"><img loading="lazy" src="{it["img"]}" alt="{esc(it["caption"])}">{"<i>▶</i>" if it.get("video") else ""}</a>' for it in items)
    return f'<div class="igs">{cells}</div>'

# ---------------- コラム ----------------
def load_posts():
    posts = []
    pdir = D("column/posts")
    for fn in sorted(os.listdir(pdir), reverse=True):
        if not fn.endswith(".md"):
            continue
        txt = open(os.path.join(pdir, fn), encoding="utf-8").read()
        m = re.match(r"---\n(.*?)\n---\n(.*)", txt, re.S)
        meta, body = {}, txt
        if m:
            for line in m.group(1).splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
            body = m.group(2)
        if meta.get("draft") == "true":
            continue
        slug = fn[:-3]
        posts.append({"slug": slug, "title": meta.get("title", slug), "date": meta.get("date", slug[:10]),
                      "tag": meta.get("tag", "コラム"), "desc": meta.get("description", ""),
                      "html": markdown.markdown(body, extensions=["extra", "sane_lists"])})
    posts.sort(key=lambda p: p["date"], reverse=True)
    return posts

TAGCLS = {"ホームページ": "t1", "動画": "t2", "営業": "t3", "経理": "t4"}
def eycls(tag): return TAGCLS.get(tag, "t1")
COLIMG = {"ホームページ": "2026-11-29-hp-hiyou.jpg", "動画": "2026-11-28-short-drama.jpg", "営業": "2026-11-27-form-eigyo.jpg", "経理": "2026-12-01-ryoshusho-seiri.jpg"}  # 2026-12-04 小林さん依頼：分野ごとの実写の写真（記事専用の写真が無いときに使う）
def colimg(p):
    """記事ごとの写真 assets/col/<slug>.jpg があればそれ、無ければ分野の写真"""
    if os.path.exists(D(f"assets/col/{p['slug']}.jpg")):
        return p["slug"] + ".jpg"
    return COLIMG.get(p["tag"])

# ---------------- アイコン ----------------
ICON = {
 "video": '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="13" height="14" rx="2"/><path d="M16 10l5-3v10l-5-3z"/></svg>',
 "web": '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M7 6.5h.01M10 6.5h.01"/></svg>',
 "sns": '<svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="5"/><circle cx="12" cy="12" r="3.6"/><path d="M16.6 7.4h.01"/></svg>',
 "recruit": '<svg viewBox="0 0 24 24"><circle cx="9" cy="8" r="3.2"/><path d="M3.5 19c.8-3.3 3-5 5.5-5s4.7 1.7 5.5 5M16 8h5M18.5 5.5v5"/></svg>',
 "sales": '<svg viewBox="0 0 24 24"><path d="M3 11l18-7-7 18-2.5-7.5z"/><path d="M11.5 14.5L21 4"/></svg>',
 "keiri": '<svg viewBox="0 0 24 24"><rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8.5 7h7M8.5 11h7M8.5 15h4"/></svg>',
 "ai": '<svg viewBox="0 0 24 24"><rect x="6" y="7" width="12" height="11" rx="3"/><path d="M12 3v4M9.5 12h.01M14.5 12h.01M9.5 15h5M3 12h3M18 12h3"/></svg>',
}
LASALLE_CYBER = "https://hoken.lasalle2023.com/cyber/"
LASALLE_CYBER_SRC = "https://hoken.lasalle2023.com/cyber/?src=kj_hp"
LASALLE_HOKEN = "https://hoken.lasalle2023.com/ninchisho/?src=kj_hp#soudan"
LINE_URL = "https://line.me/R/ti/p/@946zxquu"
LINE_SVG = '<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor"><path d="M12 3C6.5 3 2 6.6 2 11c0 3.9 3.5 7.2 8.3 7.9.3.1.8.2.9.5.1.3.1.7 0 1l-.1.9c0 .3-.2 1 .9.5s5.9-3.5 8.1-6C21.4 14.2 22 12.7 22 11c0-4.4-4.5-8-10-8z"/></svg>'
SNSI = {
 "youtube": '<svg viewBox="0 0 24 24"><path d="M23 7.2a3 3 0 0 0-2.1-2.1C19 4.6 12 4.6 12 4.6s-7 0-8.9.5A3 3 0 0 0 1 7.2 31 31 0 0 0 .5 12a31 31 0 0 0 .5 4.8 3 3 0 0 0 2.1 2.1c1.9.5 8.9.5 8.9.5s7 0 8.9-.5a3 3 0 0 0 2.1-2.1 31 31 0 0 0 .5-4.8 31 31 0 0 0-.5-4.8zM9.8 15.1V8.9l5.8 3.1z"/></svg>',
 "instagram": '<svg viewBox="0 0 24 24"><path d="M12 2.2c3.2 0 3.6 0 4.8.1 3.2.1 4.8 1.7 4.9 4.9.1 1.3.1 1.6.1 4.8s0 3.6-.1 4.8c-.1 3.2-1.7 4.8-4.9 4.9-1.3.1-1.6.1-4.8.1s-3.6 0-4.8-.1c-3.3-.1-4.8-1.7-4.9-4.9C2.2 15.6 2.2 15.2 2.2 12s0-3.6.1-4.8C2.4 3.9 3.9 2.4 7.2 2.3 8.4 2.2 8.8 2.2 12 2.2zm0 4.8a5 5 0 1 0 0 10 5 5 0 0 0 0-10zm0 8.2a3.2 3.2 0 1 1 0-6.4 3.2 3.2 0 0 1 0 6.4zM17.2 5.6a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4z"/></svg>',
 "x": '<svg viewBox="0 0 24 24"><path d="M18.2 2.3h3.4l-7.4 8.4 8.7 11.5h-6.8l-5.3-7-6.1 7H1.3l7.9-9L.9 2.3h7l4.8 6.4zm-1.2 17.9h1.9L7 4.2H5z"/></svg>',
}

NAV = [("index.html", "トップ"), ("services.html", "サービス"), ("jimukyoku/", "AI事務局"), ("works.html", "制作実績"),
       ("price.html", "料金"), ("column/index.html", "コラム"), ("tools/", "無料ツール集"), ("company.html", "会社概要")]

JIM_VIDS = {"long": "kxpZxA4MoQ0", "fuku": "-mX4iMBwkUU", "kaikei": "SWBoJpaORBY", "shika": "XZWy9LT-bA8", "plan3": "oObKLi9YFFE", "d_fuku": "dzLQa79cx3A", "d_kaikei": "FXJqiFSrX7E", "d_shika": "xqHFHJNb3TY"}
JSTYLE = """<style>
.vd.wide .th{aspect-ratio:16/9}
.jmain{max-width:860px}.jmain .vd{width:100%}.jmain .tt{font-size:16px}
.jex{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}.jex .vd{width:100%}
.jnums{grid-template-columns:repeat(3,1fr)}
.jplans{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;align-items:stretch}
.jp{background:#fff;border:1px solid var(--line);border-radius:var(--radius);overflow:hidden;display:flex;flex-direction:column}
.jp.main{outline:3px solid var(--accent)}
.jh{color:#fff;padding:20px 22px;position:relative}.jh small{font-size:12px;opacity:.85;font-weight:700}.jh h3{font-family:"Noto Serif JP",serif;font-size:26px;margin:2px 0 4px}.jh p{font-size:13.5px;color:#DCE4F0;margin:0}
.jh .rib{position:absolute;right:16px;top:16px;background:var(--accent);color:#fff;font-size:12px;font-weight:700;padding:2px 10px;border-radius:6px}
.jp ul{list-style:none;padding:18px 22px;margin:0;flex:1;display:grid;gap:8px;align-content:start}
.jp li{font-size:14.5px;padding-left:20px;position:relative;line-height:1.6}.jp li:before{content:"✓";position:absolute;left:0;color:var(--accent);font-weight:900}
.jpr{border-top:1px solid var(--line);padding:16px 22px;font-size:14px}.jpr b{font-family:"Noto Serif JP",serif;font-size:26px}.jpr span{display:block;font-size:12.5px;color:var(--mute);margin-top:4px}
.jcustom{margin-top:22px;background:#FDF3EC;border:2px solid var(--accent);border-radius:var(--radius);padding:18px 22px;font-size:15px}.jcustom b{display:inline-block;background:var(--accent);color:#fff;border-radius:6px;padding:2px 10px;margin-right:10px;font-size:13px}
.jsafe{display:grid;grid-template-columns:repeat(4,1fr);gap:18px}.jsafe>div{background:var(--bg2);border-radius:var(--radius);padding:22px}.jsafe b{font-size:16px}.jsafe p{font-size:14px;color:var(--ink2);margin:8px 0 0}
@media(max-width:900px){.jplans,.jex,.jsafe,.jnums{grid-template-columns:1fr}}
</style>"""

def ga_tag():
    gid = SITE.get("ga_id", "")
    if not gid:
        return ""
    # 社内の確認用：?nostat=1 で開いた端末は計測しない（?nostat=0 で解除）。?src=xxx は流入元として記録
    return ('<script>(function(){var q=new URLSearchParams(location.search),n=q.get("nostat");'
            'try{if(n==="1")localStorage.setItem("lp_nostat","1");if(n==="0")localStorage.removeItem("lp_nostat");if(localStorage.getItem("lp_nostat")==="1")return;}catch(e){}'
            f'var s=document.createElement("script");s.async=1;s.src="https://www.googletagmanager.com/gtag/js?id={gid}";document.head.appendChild(s);'
            'window.dataLayer=window.dataLayer||[];window.gtag=function(){dataLayer.push(arguments)};gtag("js",new Date());'
            f'var c={{}},src=q.get("src");if(src){{c.campaign_source=src;c.campaign_medium="referral";}}gtag("config","{gid}",c);'
            # 2026-12-10 申込の計測：メール・電話・LINEのボタンを押したら記録（研修ページなど全ページ共通）
            'document.addEventListener("click",function(e){var a=e.target&&e.target.closest?e.target.closest("a[href]"):null;if(!a)return;'
            'var h=a.getAttribute("href")||"",m=h.indexOf("mailto:")===0?"mail":h.indexOf("tel:")===0?"tel":/line\\.me\\//.test(h)?"line":"";'
            'if(m)gtag("event","contact_click",{method:m,page_path:location.pathname,transport_type:"beacon"});},true);'
            '})();</script>')

def org_ld():
    return json.dumps({
        "@context": "https://schema.org", "@type": "Organization", "name": SITE["name"], "url": BASE,
        "logo": BASE + "assets/favicon.svg", "email": "info@kobayashijuku.co.jp", "telephone": "+81-50-3696-4531",
        "address": {"@type": "PostalAddress", "postalCode": "062-0932", "addressRegion": "北海道",
                    "addressLocality": "札幌市豊平区", "streetAddress": "平岸2条5丁目2番19号", "addressCountry": "JP"},
        "sameAs": [s["url"] for s in SITE["sns"]]}, ensure_ascii=False)

def page(path, title, desc, body, active="", light=False, extra_head=""):
    depth = path.count("/")
    pre = "../" * depth
    nav = "".join(f'<a href="{pre}{h}"{" aria-current=\"page\"" if h == active else ""}>{t}</a>' for h, t in NAV)
    kcur = ' aria-current="page"' if path.startswith("kenshu/") else ""
    nav = nav.replace(f'<a href="{pre}tools/"', f'<div class="nd"><a href="{pre}kenshu/"{kcur}>法定研修動画</a><div class="ndm"><a href="{pre}kenshu/">障害福祉の法定研修動画</a><a href="{pre}kenshu/kaigo/">介護の法定研修動画</a></div></div><a href="{pre}tools/"', 1)
    soc = "".join(f'<a href="{s["url"]}" target="_blank" rel="noopener" aria-label="{s["label"]}">{SNSI[s["type"]]}</a>' for s in SITE["sns"])
    canon = BASE + ("" if path == "index.html" else path)
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canon}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="{'article' if path.startswith('column/') and path != 'column/index.html' else 'website'}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{BASE}assets/ogp.png">
<meta property="og:site_name" content="{SITE['name']}">
<meta property="og:locale" content="ja_JP">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{pre}assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@1,500;1,600&family=Noto+Sans+JP:wght@400;500;700&family=Noto+Serif+JP:wght@600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{pre}assets/style.css?v={VER}">
<script type="application/ld+json">{org_ld()}</script>
{extra_head}{ga_tag()}
</head>
<body>
<header class="hd{' light' if light else ''}"><div class="wrap">
  <a class="logo" href="{pre}index.html"><span class="mk">塾</span><span><b>有限会社小林塾</b><small>KOBAYASHIJUKU</small></span></a>
  <input type="checkbox" id="mn"><label for="mn" class="mnb" aria-label="メニュー"><span></span></label>
  <nav class="nav">{nav}<a class="btn sm" href="{pre}contact.html">お問い合わせ</a></nav>
</div></header>
<main>
{body.replace('{{pre}}', pre)}
</main>
<footer class="ft"><div class="wrap">
  <div class="g">
    <div><a class="logo" href="{pre}index.html"><span class="mk">塾</span><span><b>有限会社小林塾</b><small>KOBAYASHIJUKU</small></span></a>
      〒062-0932 北海道札幌市豊平区平岸2条5丁目2番19号（平岸オフィス）<br>TEL 050-3696-4531<br>info@kobayashijuku.co.jp<div class="soc">{soc}</div></div>
    <div><h4>SITE</h4><a href="{pre}services.html">サービス</a><a href="{pre}works.html">制作実績</a><a href="{pre}price.html">料金</a><a href="{pre}column/index.html">コラム</a><a href="{pre}news.html">お知らせ</a></div>
    <div><h4>COMPANY</h4><a href="{pre}company.html">会社概要</a><a href="{pre}contact.html">お問い合わせ</a><a href="{pre}privacy.html">個人情報の取り扱い</a><a href="{pre}terms.html">ビジネスツール利用規約</a><a href="{pre}tokushoho.html">特定商取引法に基づく表記</a></div>
    <div><h4>SERVICE SITE</h4><a href="{DRAMA}{SRC}" target="_blank" rel="noopener">AIショートドラマ制作</a><a href="{EIGYO}{SRC}" target="_blank" rel="noopener">フォーム営業代行</a><a href="{KEIRI}{SRC}" target="_blank" rel="noopener">ひとり経理</a><a href="{pre}shachojuku/">AI社長塾（オンラインAI講座）</a><a href="{pre}jimukyoku/">AI事務局（御社専用AI）</a><a href="{pre}kenshu/">障害福祉の法定研修動画</a><a href="{pre}kenshu/kaigo/">介護の法定研修動画</a><a href="{pre}tools/">無料ツール集</a></div>
    <div><h4>GROUP｜保険・資金繰り</h4><a href="{LASALLE}" target="_blank" rel="noopener">ラサール＆パートナーズ（会社HP）</a><a href="{LASALLE_HOKEN}" target="_blank" rel="noopener">あらゆる保険の相談（個人向け）</a><a href="{LASALLE_CYBER_SRC}" target="_blank" rel="noopener">個人事業主・法人のリスク対策</a><a href="{LASALLE}" target="_blank" rel="noopener">資金繰り・銀行融資・資金調達</a></div>
  </div>
  <div class="cp"><span>© 有限会社小林塾 All Rights Reserved.</span><span>表示の料金はすべて税別です。</span></div>
</div></footer>
<a class="totop" href="#" aria-label="ページの先頭へ">↑</a>
<div class="modal" role="dialog" aria-label="動画"><button aria-label="閉じる">×</button><div class="fr"></div></div>
<script src="{pre}assets/main.js?v={VER}"></script>
</body>
</html>
"""

def label(jp, en):
    return f'<div class="label"><span class="en">{en}</span>{jp}</div>'

def cta():
    return f"""<section><div class="wrap"><div class="cta-b rv">
  <div><div class="label" style="color:#F4B48E"><span class="en">Contact</span>お問い合わせ</div>
  <h2 style="margin-top:14px">まずは、困っていることを<br>一言だけお聞かせください。</h2>
  <p>「人が足りない」「何から始めればいいか分からない」でも大丈夫です。合う形と料金を無料でご提案します。</p></div>
  <div class="bt"><a class="btn lnb" href="{LINE_URL}" target="_blank" rel="noopener">{LINE_SVG}LINEで相談する</a><a class="btn arw" href="{{{{pre}}}}contact.html">お問い合わせはこちら</a><a class="tel" href="tel:05036964531">050-3696-4531<small>お電話でのご相談も承ります</small></a></div>
</div></div></section>"""

def vid_cards(vs, n=None):
    out = []
    for v in (vs[:n] if n else vs):
        out.append(f'<button class="vd" data-id="{v["id"]}"><div class="th"><img loading="lazy" src="https://i.ytimg.com/vi/{v["id"]}/oardefault.jpg" alt="{esc(v["title"])}"><span class="tg">{esc(v.get("tag",""))}</span><span class="pl"></span></div><div class="tt">{esc(v["title"])}</div></button>')
    return '<div class="vids">' + "".join(out) + "</div>"

def work_cards(ws, cls="works"):
    out = []
    for i, w in enumerate(ws):
        out.append(f'<a class="wk rv d{i%3+1}" href="{w["url"]}{SRC}" target="_blank" rel="noopener"><div class="fr"><div class="bar"><i></i><i></i><i></i></div><div class="sc"><img loading="lazy" src="{{{{pre}}}}{w["img"]}" alt="{esc(w["title"])}"></div></div><div class="meta"><div class="kd">{esc(w["kind"])}</div><h3>{esc(w["title"])}</h3><p>{esc(w["desc"])}</p><div class="cl">{esc(w["client"])}</div></div></a>')
    return f'<div class="{cls}">' + "".join(out) + "</div>"

def news_list(ns, n=None):
    out = []
    for x in (ns[:n] if n else ns):
        d = x["date"].replace("-", ".")
        if x.get("url"):
            u = x["url"] if x["url"].startswith("http") else "{{pre}}" + x["url"]
            ext = ' target="_blank" rel="noopener"' if x["url"].startswith("http") else ""
            out.append(f'<li><a href="{u}"{ext}><time>{d}</time><span>{esc(x["title"])}</span></a></li>')
        else:
            out.append(f'<li><span class="r"><time>{d}</time><span>{esc(x["title"])}</span></span></li>')
    return '<ul class="news">' + "".join(out) + "</ul>"

def col_cards(ps, n=None):
    out = []
    for p in (ps[:n] if n else ps):
        out.append(f'<a class="col" href="{{{{pre}}}}column/{p["slug"]}.html" data-tag="{esc(p["tag"])}"><div class="ey {eycls(p["tag"])}">{('<img loading="lazy" src="{{pre}}assets/col/' + colimg(p) + '" alt="">' + '<b>' + esc(p["tag"]) + '</b>') if colimg(p) else esc(p["tag"])}</div><div><span class="tg">{esc(p["tag"])}</span><h3>{esc(p["title"])}</h3><time>{p["date"].replace("-", ".")}</time></div></a>')
    return '<div class="cols">' + "".join(out) + "</div>"

SERVICES = [
    ("video", "AIショートドラマ・動画制作", "お店・会社の広告や採用を、30秒のショートドラマに。撮影・出演・ロケは不要です。", "1本1万円〜", "services.html#drama"),
    ("web", "ホームページ・LP制作", "動画を最初の画面に置き、問い合わせボタンまで迷わない作り。このサイトも当社制作です。", "49,800円〜", "services.html#web"),
    ("sns", "Instagram投稿代行・保守", "月8本の投稿予約、キャプション作成、毎月のご報告。作ったページの修正もお任せください。", "月5,000円〜", "services.html#sns"),
    ("recruit", "採用まるごとスターターセット", "採用ページ・動画・投稿代行をひとまとめに。歯科・介護・飲食・農業の見本があります。", "初月4.98万円〜", "services.html#saiyou"),
    ("sales", "フォーム営業代行", "企業の問い合わせフォームへ営業文をお届け。リストづくりから送信までお任せいただけます。", "1通10円〜", "services.html#eigyo"),
    ("keiri", "ひとり経理", "個人事業主・フリーランスの毎月の経理整理。AIが読み取り、担当者が点検します。", "月980円〜", "services.html#keiri"),
]

EC_PRICING = next(t["pricing"] for group in TOOLS for t in group["items"] if t["name"] == "EC発送アシスト")


def ec_card_price():
    entry = EC_PRICING["plans"]["入門"]["annual"]
    return f"有料版 年{entry:,}円〜（税別）・月払いもあります"


def ec_pass_note():
    name = EC_PRICING["pass_plan"]
    pages = EC_PRICING["plans"][name]["annual_pages"]
    return f"EC発送アシストは{name}プラン（AI読み取り 年{pages:,}枚）まで含みます。"


def ec_pricing_section():
    rows = []
    for name, plan in EC_PRICING["plans"].items():
        if "annual" in plan:
            cost, quota = [], []
            for key, period in (("monthly", "月"), ("annual", "年")):
                if key in plan:
                    cost.append(f"{period}{plan[key]:,}円（税別）")
                    quota.append(f"{period}{plan[key + '_pages']:,}枚")
            if "monthly" not in plan:
                name += "<small>年払いのみ</small>"
        elif "pack_price" in plan:
            name += "<small>都度購入</small>"
            cost = [f'{plan["pack_price"]:,}円（税別）']
            quota = [f'{plan["pack_pages"]:,}枚', "<small>使い切り・何回でも購入可</small>"]
        else:
            name += f'<small>月{plan["over_monthly_orders"]:,}件超</small>'
            cost, quota = ["個別見積"], ["—"]
        rows.append(f'<tr><th scope="row">{name}</th><td>{"<br>".join(cost)}</td><td>{"<br>".join(quota)}</td></tr>')
    return f'''<section class="ec-pricing" id="pricing" aria-labelledby="ec-pricing-title"><div class="ec-inner">
      <h2 id="ec-pricing-title">有料版の料金</h2>
      <p>納品書・注文伝票を入れるだけで、AIが読み取り、送り状・発送通知・会計・電子取引の保存まで仕上がります。</p>
      <p class="ec-limit"><strong>CSVの取り込み・手入力は、どのプランでも無制限です。枚数の上限があるのはAIの読み取りだけです。</strong></p>
      <table aria-labelledby="ec-pricing-title"><thead><tr><th scope="col">プラン</th><th scope="col">料金</th><th scope="col">AI読み取り</th></tr></thead>
      <tbody>{"".join(rows)}</tbody></table>
      <p>全部入りパスは年98,000円（税別）です。{ec_pass_note()}上位プランは差額、追加パックは別料金でご利用いただけます。</p>
    </div></section>'''



def build(posts):
    sns_cards = "".join(f'<a class="sn {s["type"]} rv" href="{s["url"]}" target="_blank" rel="noopener"><span class="ic">{SNSI[s["type"]]}</span><span><b>{esc(s["label"])}　{esc(s["name"])}</b><small>{esc(s["note"])}</small></span></a>' for s in SITE["sns"])
    svc = "".join(f'<a class="sv rv d{i%3+1}" href="{u}"><span class="no">— 0{i+1}</span><span class="ic">{ICON[k]}</span><h3>{t}</h3><p>{d}</p><div class="pr">{p}<span class="tx">（税別）</span><i>詳しく →</i></div></a>' for i, (k, t, d, p, u) in enumerate(SERVICES))
    marquee = "".join(f"<span>{w}</span>" for w in ["AI社長塾", "AI事務局", "AI導入支援", "AIショートドラマ", "ホームページ制作", "LP制作", "Instagram運用", "採用支援", "フォーム営業代行", "ひとり経理"] * 2)

    HERO_RIGHT = (f'<div class="hero-v rv d2"><button class="vd wide" data-id="{JIM_VIDS["long"]}"><div class="th"><img src="https://i.ytimg.com/vi/{JIM_VIDS["long"]}/hqdefault.jpg" alt="AI事務局でここまでできる"><span class="tg">AI事務局の紹介 約3分40秒</span><span class="pl"></span></div><div class="tt">AI事務局でここまでできる（ライト・スタンダード・フル伴走）</div></button></div>' if JIM_VIDS["long"] else "")
    index = f"""
<section class="hero"><div class="wrap">
  <div>
    <span class="kick rv"><i></i>札幌から、全国の小さな会社へ</span>
    <h1 class="rv d1"><span class="nw">人手が足りない</span><span class="nw">会社に、</span><br><span class="ac nw">AIでまわる</span><span class="nw"><span class="ac">仕組み</span>を。</span></h1>
    <p class="sub rv d2">まずは<b>AI社長塾</b>で、社長と社員がAIに仕事を任せられるように。次に<b>AI事務局</b>で、会社の事務がAIで回る仕組みに。人を増やさずに、会社を回します。</p>
    <div class="cta rv d3"><a class="btn arw" href="jimukyoku/">AI事務局を見る</a><a class="btn line" href="shachojuku/">AI社長塾を見る</a></div>
  </div>
  {HERO_RIGHT}
  <div class="phones" aria-hidden="true" style="{'display:none' if JIM_VIDS['long'] else ''}">
    <figure class="ph-v a"><video src="img/v2.mp4" poster="img/v2.jpg" autoplay muted loop playsinline preload="metadata"></video><figcaption>紙芝居型｜工場の採用</figcaption></figure>
    <figure class="ph-v b"><video src="img/v1.mp4" poster="img/v1.jpg" autoplay muted loop playsinline preload="metadata"></video><figcaption>ドラマ型｜学習塾の集客</figcaption></figure>
    <figure class="ph-v c"><video src="img/v3.mp4" poster="img/v3.jpg" autoplay muted loop playsinline preload="metadata"></video><figcaption>ドラマ型｜葬儀社の集客</figcaption></figure>
  </div>
</div><div class="scroll">SCROLL</div></section>
<div class="mq"><div class="mq-in">{marquee}</div></div>

<section class="two"><div class="wrap">
  <div class="sh rv"><div>{label("AIで会社を回す、2つのステップ","2 Steps")}<h2 class="t">学んで、任せて、回す。</h2></div></div>
  <div class="two-g">
    <a class="two-c rv" href="shachojuku/"><span class="two-n">STEP 1</span><h3>AI社長塾</h3><p class="two-cp">社長と社員が、AIに仕事を任せられるように。</p><p>オンライン90分×4回。使うAIも内容も御社に合わせて組み立て、「AI社員」を1人つくります。</p><div class="two-pr"><b>49,800</b>円（税別）〜／1名</div><i>講座の詳細 →</i></a>
    <div class="two-ar" aria-hidden="true">→</div>
    <a class="two-c hot rv d1" href="jimukyoku/"><span class="two-n">STEP 2</span><h3>AI事務局</h3><p class="two-cp">会社の事務が、AIで回る仕組みに。</p><p>社員の質問にはAIが答え、請求書・入金・期限はAIが毎朝進める。社長は確認箱で承認するだけ。</p><div class="two-pr">導入 <b>198,000</b>円＋月額 <b>29,800</b>円（税別）〜</div><i>動画・料金を見る →</i></a>
  </div>
  <p class="two-nt rv">AI社長塾を受講した会社は、受講料をAI事務局の導入費から差し引きます。</p>
</div></section>

<section class="aij"><div class="wrap">
  <div class="aij-in rv">
    <div>
      <div class="label" style="color:#F4B48E"><span class="en">AI President School</span>AI研修・AI導入のトライアル</div>
      <h2>AI社長塾</h2>
      <p class="cp"><span class="nw">社員を1人雇う前に、</span><br><span class="nw">「AI社員」を1人</span><span class="nw">つくりませんか。</span></p>
      <p>社長も、社長が任せた幹部・社員の方も受講できます。業種は問いません。使うAIも学ぶ内容も、アンケートと無料面談で御社に合わせて組み立てるオンライン講座です。社員研修としても、AI導入のトライアルとしてもお使いいただけます。私たち自身が、この仕組みで少人数の会社を回しています。</p>
      <ul class="aij-pt"><li><b>オンライン90分×4回</b>。1回目から自社の仕事で</li><li><b>ChatGPT・Claude・Codex・Claude Code</b>から1つ選べる</li><li><b>1名から開講</b>。同じ会社の2人目からは29,800円（税別）</li></ul>
    </div>
    <div class="aij-pr">
      <span>受講料（1名）</span><b>49,800<small>円（税別）</small></b>
      <p>アンケートと無料面談（30分）は無料。中級・上級は、そのまま自社のAI導入の第一歩になります。</p>
      <a class="btn arw" href="shachojuku/">講座の詳細を見る</a><a class="btn line w" href="shachojuku/#apply">無料アンケートに答える</a>
    </div>
  </div>
</div></section>

<section class="aij aij2"><div class="wrap">
  <div class="aij-in rv">
    <div>
      <div class="label" style="color:#F4B48E"><span class="en">AI Office</span>御社専用AIの導入・伴走</div>
      <h2>AI事務局</h2>
      <p class="cp"><span class="nw">人を増やさず、</span><span class="nw">事務局を持つ。</span></p>
      <p>御社の規程・マニュアルや小林塾の業務ソフトとつないで、AIが働く事務局をつくります。窓口ひとつから始めて、会社全体まで広げられます。</p>
      <ul class="aij-pt"><li><b>ライト</b>：AI相談窓口か、決まった事務3つから。約2週間で稼働</li><li><b>スタンダード</b>：小林塾のソフトとつながり、事務がまるごと回る（主力）</li><li><b>フル伴走</b>：御社のPCにAIエージェントが常駐し、他社ソフトも画面操作</li></ul>
    </div>
    <div class="aij-pr">
      <span>ライト（導入費）</span><b>198,000<small>円（税別）〜</small></b>
      <p><b style="color:#fff">＋月額29,800円（税別）〜</b><br>答え方は「AIがそのまま答える」「確認してから返す」の2通り。3分40秒の紹介動画をご覧ください。</p>
      <a class="btn arw" href="jimukyoku/">動画と料金を見る</a><a class="btn line w" href="contact.html?s=AI%E4%BA%8B%E5%8B%99%E5%B1%80%E3%81%AE%E5%B0%8E%E5%85%A5%E3%81%AE%E7%9B%B8%E8%AB%87">導入の相談をする</a>
    </div>
  </div>
</div></section>

<section class="bg2"><div class="wrap">
  <div class="sh rv"><div>{label("サービス","Services")}<h2 class="t">動画・ホームページ・営業・経理も、<br>必要なところだけ選べます。</h2></div><a class="more" href="services.html">サービス一覧</a></div>
  <div class="svc">{svc}</div>
</div></section>

<section><div class="wrap concept">
  <div class="rv">{label("私たちについて","About")}<h2 style="margin-top:18px">作って終わり、<br>にしない。</h2></div>
  <div class="rv d1"><p>動画を作ったら、置く場所（ホームページ・LP）をつくり、届ける（投稿・営業）。見た人数・押した人数まで数えて、次の一手につなげます。</p><p>私たち自身も少人数で、AIを使って動画・ホームページ・営業・経理を回しています。お客さまにお出しするのは、自社で使って確かめた仕組みです。</p>
  <div class="nums"><div class="num"><b><span data-count="7">7</span><small>事業</small></b><em>AI研修・動画・Web・SNS・採用・営業・経理</em></div><div class="num"><b><span data-count="10000">10,000</span><small>件/日</small></b><em>フォーム営業の最大処理件数</em></div><div class="num hot"><b><span data-count="2000">2,000</span><small>円〜（税別）</small></b><em>30秒動画のお試し<br>12/31お申し込み分まで</em></div><div class="num"><b><span data-count="49800">49,800</span><small>円〜（税別）</small></b><em>ホームページ制作（5ページ程度）</em></div></div></div>
</div></section>

<section class="grp"><div class="wrap">
  <div class="grp-in rv">
    <div class="grp-h">
      <div class="label"><span class="en">Group Company</span>お金と会社を守るご相談</div>
      <h2><span class="nw">保険・資金繰りの</span><span class="nw">ことは、</span><br><span class="nw">グループ会社</span><span class="nw ac">ラサール＆</span><span class="nw"><span class="ac">パートナーズ</span>へ。</span></h2>
      <p>売上をつくる仕組みは小林塾。会社とお金を守る備えは、グループの保険代理店・ラサール＆パートナーズがご相談に乗ります。ご相談は無料です。</p>
    </div>
    <div class="grp-c">
      <a class="gc" href="{LASALLE_HOKEN}" target="_blank" rel="noopener"><b>あらゆる保険の相談（個人向け）</b><span>医療・がん・認知症・介護・死亡保障・車・家。今の保険の見直しも</span></a>
      <a class="gc" href="{LASALLE_CYBER_SRC}" target="_blank" rel="noopener"><b>個人事業主・法人の保険</b><span>休業・賠償・役員や従業員の保障など、事業のリスク対策</span></a>
      <a class="gc" href="{LASALLE_CYBER_SRC}" target="_blank" rel="noopener"><b>サイバー・情報漏えい対策</b><span>取引先から「セキュリティは大丈夫？」と聞かれたら</span></a>
      <a class="gc" href="{LASALLE}" target="_blank" rel="noopener"><b>資金繰り・銀行融資・資金調達</b><span>決算書を見ながら、資金繰りと借入れの考え方をご相談</span></a>
    </div>
    <div class="grp-b"><a class="btn arw" href="{LASALLE}" target="_blank" rel="noopener">ラサール＆パートナーズへ</a><a class="btn line" href="{LASALLE_HOKEN}" target="_blank" rel="noopener">あらゆる保険の相談（個人向け）</a><a class="btn line" href="{LASALLE_CYBER_SRC}" target="_blank" rel="noopener">個人事業主・法人のリスク対策</a></div>
  </div>
</div></section>

<section class="dark"><div class="wrap">
  <div class="sh rv"><div><div class="label" style="color:#F4B48E"><span class="en">Movies</span>制作動画</div><h2 class="t">30秒で、伝わる。</h2><p class="lead">業種ごとに作ったショートドラマの見本です。押すとこの画面で再生します。新しい動画はYouTubeに公開すると自動でここに並びます。</p></div><a class="more" href="works.html#movies" style="color:#fff">すべて見る</a></div>
  <div class="rv">{vid_cards(VIDEOS, 8)}</div>
</div></section>

<section><div class="wrap">
  <div class="sh rv"><div>{label("制作実績","Works")}<h2 class="t">私たちが作ったページ</h2></div><a class="more" href="works.html">制作実績一覧</a></div>
  {work_cards(WORKS[:3])}
</div></section>

<section class="bg2"><div class="wrap">
  <div class="sh rv"><div>{label("ご依頼の流れ","Flow")}<h2 class="t">ご相談から、公開まで。</h2></div></div>
  <div class="steps">
    <div class="st rv"><b>01</b><h3>お問い合わせ</h3><p>メール・お電話・各サービスのページから。ご相談は無料です。</p></div>
    <div class="st rv d1"><b>02</b><h3>ご提案・お見積り</h3><p>目的とご予算をうかがい、合う組み合わせと料金をご案内します。</p></div>
    <div class="st rv d2"><b>03</b><h3>お申し込み</h3><p>内容にご納得いただいてから。サービスにより前払いとなります。</p></div>
    <div class="st rv d3"><b>04</b><h3>制作・運用開始</h3><p>完成後も、反応を見ながら改善を続けます。</p></div>
  </div>
</div></section>

<section><div class="wrap split">
  <div class="rv"><div class="sh" style="margin-bottom:26px"><div>{label("お知らせ","News")}</div><a class="more" href="news.html">一覧</a></div>{news_list(NEWS, 5)}</div>
  <div class="rv d1"><div class="sh" style="margin-bottom:26px"><div>{label("コラム","Column")}</div><a class="more" href="column/index.html">一覧</a></div>{col_cards(posts, 3)}</div>
</div></section>

<section class="dark"><div class="wrap">
  <div class="sh rv"><div><div class="label" style="color:#F4B48E"><span class="en">Follow us</span>SNS</div><h2 class="t">日々の制作は、SNSで。</h2></div></div>
  <div class="sns">{sns_cards}</div>
  {ig_grid()}
</div></section>
{cta()}
"""
    write("index.html", page("index.html", "有限会社小林塾｜AI社長塾・AI事務局・AIショートドラマ・ホームページ制作（札幌）",
          "札幌の有限会社小林塾。AI研修「AI社長塾」、御社専用AIの導入・伴走「AI事務局」、AIショートドラマ（1本1万円〜・税別）、ホームページ制作（49,800円〜・税別）、Instagram投稿代行、採用支援、フォーム営業代行、ひとり経理。", index, "index.html"))

    # ---- サービス ----
    SVG_SHACHO = '<svg viewBox="0 0 330 560" role="img" aria-label="AI社長塾の進み方とゴールの図" xmlns="http://www.w3.org/2000/svg"><text x="165" y="18" font-size="14" font-weight="700" fill="#121C30" text-anchor="middle" dominant-baseline="central">AI社長塾の進み方（90分×4回）</text><rect x="15" y="36" width="300" height="48" rx="10" fill="#fff" stroke="#D9DCE2"/><text x="165" y="53" font-size="13" font-weight="700" fill="#121C30" text-anchor="middle" dominant-baseline="central">無料アンケート・無料面談30分</text><text x="165" y="71" font-size="11" font-weight="400" fill="#6B7485" text-anchor="middle" dominant-baseline="central">使うAIと、任せたい仕事を決める</text><path d="M165 86V96" stroke="#D2582E" stroke-width="2" fill="none"/><path d="M160 94L165 101L170 94" stroke="#D2582E" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/><rect x="15" y="104" width="300" height="50" rx="10" fill="#fff" stroke="#D9DCE2"/><circle cx="42" cy="129" r="15" fill="#D2582E"/><text x="42" y="129" font-size="14" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">1</text><text x="68" y="121" font-size="13" font-weight="700" fill="#121C30" text-anchor="start" dominant-baseline="central">任せる仕事を決める</text><text x="68" y="139" font-size="11" font-weight="400" fill="#6B7485" text-anchor="start" dominant-baseline="central">仕事の棚卸し・AIを自社で動かす</text><path d="M42 154V162" stroke="#D2582E" stroke-width="2"/><rect x="15" y="162" width="300" height="50" rx="10" fill="#fff" stroke="#D9DCE2"/><circle cx="42" cy="187" r="15" fill="#D2582E"/><text x="42" y="187" font-size="14" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">2</text><text x="68" y="179" font-size="13" font-weight="700" fill="#121C30" text-anchor="start" dominant-baseline="central">任せ方を身につける</text><text x="68" y="197" font-size="11" font-weight="400" fill="#6B7485" text-anchor="start" dominant-baseline="central">指示の型・資料や手本の渡し方</text><path d="M42 212V220" stroke="#D2582E" stroke-width="2"/><rect x="15" y="220" width="300" height="50" rx="10" fill="#fff" stroke="#D9DCE2"/><circle cx="42" cy="245" r="15" fill="#D2582E"/><text x="42" y="245" font-size="14" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">3</text><text x="68" y="237" font-size="13" font-weight="700" fill="#121C30" text-anchor="start" dominant-baseline="central">AI社員を1人つくる</text><text x="68" y="255" font-size="11" font-weight="400" fill="#6B7485" text-anchor="start" dominant-baseline="central">くり返す仕事をAIに任せる</text><path d="M42 270V278" stroke="#D2582E" stroke-width="2"/><rect x="15" y="278" width="300" height="50" rx="10" fill="#fff" stroke="#D9DCE2"/><circle cx="42" cy="303" r="15" fill="#D2582E"/><text x="42" y="303" font-size="14" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">4</text><text x="68" y="295" font-size="13" font-weight="700" fill="#121C30" text-anchor="start" dominant-baseline="central">会社の仕組みにする</text><text x="68" y="313" font-size="11" font-weight="400" fill="#6B7485" text-anchor="start" dominant-baseline="central">確かめ方・社内ルール・計画</text><path d="M165 330V342" stroke="#D2582E" stroke-width="2" fill="none"/><path d="M160 340L165 347L170 340" stroke="#D2582E" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/><rect x="15" y="350" width="300" height="122" rx="12" fill="#16233B"/><text x="165" y="370" font-size="12" font-weight="700" fill="#C49A4A" text-anchor="middle" dominant-baseline="central">4回のゴール</text><text x="165" y="396" font-size="12.5" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">社長と社員が、AIに仕事を任せられる</text><text x="165" y="420" font-size="12.5" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">AI社員が1人、社内で動き出す</text><text x="165" y="444" font-size="12.5" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">大きな投資の前に、AIの働きを確かめる</text><path d="M165 474V492" stroke="#D2582E" stroke-width="2" stroke-dasharray="4 3"/><rect x="15" y="494" width="300" height="58" rx="10" fill="#F6E6D9" stroke="#D2582E"/><text x="165" y="513" font-size="13" font-weight="700" fill="#8A3517" text-anchor="middle" dominant-baseline="central">次の一歩：AI事務局</text><text x="165" y="534" font-size="11" font-weight="400" fill="#8A3517" text-anchor="middle" dominant-baseline="central">会社全体の仕組みへ（受講料は導入費から差し引き）</text></svg>'
    SVG_JIM = '<svg viewBox="0 0 330 610" role="img" aria-label="AI事務局のしくみとゴールの図" xmlns="http://www.w3.org/2000/svg"><text x="165" y="18" font-size="14" font-weight="700" fill="#121C30" text-anchor="middle" dominant-baseline="central">AI事務局のしくみ</text><rect x="15" y="34" width="94" height="38" rx="19" fill="#fff" stroke="#D9DCE2"/><text x="62" y="53" font-size="11.5" font-weight="700" fill="#121C30" text-anchor="middle" dominant-baseline="central">メールの請求書</text><rect x="118" y="34" width="94" height="38" rx="19" fill="#fff" stroke="#D9DCE2"/><text x="165" y="53" font-size="11.5" font-weight="700" fill="#121C30" text-anchor="middle" dominant-baseline="central">社員の質問</text><rect x="221" y="34" width="94" height="38" rx="19" fill="#fff" stroke="#D9DCE2"/><text x="268" y="53" font-size="11.5" font-weight="700" fill="#121C30" text-anchor="middle" dominant-baseline="central">成約・入金</text><path d="M62 72V84H268V72M165 72V84" stroke="#D2582E" stroke-width="2" fill="none"/><path d="M165 84V94" stroke="#D2582E" stroke-width="2" fill="none"/><path d="M160 92L165 99L170 92" stroke="#D2582E" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/><rect x="15" y="100" width="300" height="80" rx="12" fill="#16233B"/><text x="165" y="122" font-size="15" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">御社専用AI</text><text x="165" y="146" font-size="11.5" font-weight="400" fill="#E8EBF1" text-anchor="middle" dominant-baseline="central">規程・FAQ・台帳を読んで下書きする</text><text x="165" y="165" font-size="11" font-weight="400" fill="#B9C0CC" text-anchor="middle" dominant-baseline="central">（RAG・AIエージェント）</text><path d="M165 180V194" stroke="#D2582E" stroke-width="2" fill="none"/><path d="M160 192L165 199L170 192" stroke="#D2582E" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/><rect x="15" y="200" width="300" height="60" rx="12" fill="#F6E6D9" stroke="#D2582E" stroke-width="1.5"/><text x="165" y="220" font-size="15" font-weight="700" fill="#8A3517" text-anchor="middle" dominant-baseline="central">確認箱</text><text x="165" y="243" font-size="12" font-weight="400" fill="#8A3517" text-anchor="middle" dominant-baseline="central">承認する ／ 直す ／ 後で</text><path d="M165 260V274" stroke="#D2582E" stroke-width="2" fill="none"/><path d="M160 272L165 279L170 272" stroke="#D2582E" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/><rect x="15" y="280" width="300" height="52" rx="10" fill="#fff" stroke="#D9DCE2"/><text x="165" y="298" font-size="13" font-weight="700" fill="#121C30" text-anchor="middle" dominant-baseline="central">社長・担当者が見て承認</text><text x="165" y="317" font-size="11" font-weight="400" fill="#6B7485" text-anchor="middle" dominant-baseline="central">（ヒューマン・イン・ザ・ループ）</text><path d="M165 332V346" stroke="#D2582E" stroke-width="2" fill="none"/><path d="M160 344L165 351L170 344" stroke="#D2582E" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/><rect x="15" y="352" width="300" height="52" rx="10" fill="#fff" stroke="#D9DCE2"/><text x="165" y="370" font-size="13" font-weight="700" fill="#121C30" text-anchor="middle" dominant-baseline="central">実行・記録</text><text x="165" y="389" font-size="11" font-weight="400" fill="#6B7485" text-anchor="middle" dominant-baseline="central">メール送信・帳簿登録・回答の返信</text><text x="165" y="424" font-size="11" font-weight="700" fill="#D2582E" text-anchor="middle" dominant-baseline="central">↻ 承認した答えがたまり、使うほど御社に詳しくなる</text><rect x="15" y="446" width="300" height="148" rx="12" fill="#16233B"/><text x="165" y="468" font-size="12" font-weight="700" fill="#C49A4A" text-anchor="middle" dominant-baseline="central">導入後のゴール</text><text x="165" y="496" font-size="12.5" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">社長の事務は、毎朝の確認だけに</text><text x="165" y="521" font-size="12.5" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">請求・入金・期限の漏れをなくす</text><text x="165" y="546" font-size="12.5" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">社員の質問に、AIがまず答える</text><text x="165" y="571" font-size="12.5" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central">人を増やさず、事務局を持つ</text></svg>'
    def biz(id_, kd, title, img, intro, items, buttons):
        im = (f'<div class="fig">{img}</div>' if img.startswith("<svg") else f'<div class="im"><img loading="lazy" src="{img}" alt=""></div>') if img else ""
        lis = "".join(f"<li>{x}</li>" for x in items)
        return f'<div class="biz rv" id="{id_}"><div><span class="kd">{kd}</span><h2>{title}</h2>{im}</div><div><p>{intro}</p><ul>{lis}</ul><div class="row">{buttons}</div></div></div>'
    b = lambda u, t, c="btn arw": f'<a class="{c}" href="{u}"{" target=\"_blank\" rel=\"noopener\"" if u.startswith("http") else ""}>{t}</a>'
    services = f"""
<div class="ph"><div class="wrap"><div class="crumb"><a href="index.html">トップ</a> ／ サービス</div>{label("サービス","Services")}<h1>サービス</h1><p>動画で知ってもらい、ホームページで信頼してもらい、投稿と営業で届ける。必要なところだけ選べます。料金はすべて税別です。</p><span class="en">Services</span></div></div>
<section class="ent-s"><div class="wrap">
  <a class="camp rv" href="{DRAMA}inshoku/?src=kj_hp_services#sample" target="_blank" rel="noopener"><span class="tg">12月31日お申し込み分まで</span><b>飲食店の方へ｜お店の写真7枚で、忘年会・新年会の予約案内を30秒動画に。</b><span class="pr">紙芝居型 1本2,000円（税別）<br><small style="font-weight:500">飲食店さま限定・何本でも</small></span><i>飲食店の予約動画の見本を見る →</i></a>
  <h2 class="ent-h rv">今いちばん困っていることから、お選びください。</h2>
  <div class="ents rv">
    <a href="{DRAMA}inshoku/?src=kj_hp_ent#sample" target="_blank" rel="noopener"><b>お店の予約を増やしたい</b><span>飲食店向け 30秒動画の見本と料金</span></a>
    <a href="#saiyou"><b>採用の応募を増やしたい</b><span>採用ページ＋動画＋投稿代行のセット</span></a>
    <a href="#eigyo"><b>法人の新規客を開拓したい</b><span>フォーム営業代行（1通10円〜・税別）</span></a>
    <a href="#ai"><b>AIを仕事に使いたい・導入したい</b><span>AI研修・AI導入のトライアル「AI社長塾」</span></a>
    <a href="#jimukyoku"><b>事務をAIに任せたい</b><span>御社専用AIの導入・伴走「AI事務局」</span></a>
    <a href="#keiri"><b>経理を軽くしたい</b><span>ひとり経理（月980円〜・税別）</span></a>
    <a href="#web"><b>ホームページを作りたい</b><span>49,800円〜（税別）・このサイトも当社制作</span></a>
  </div>
</div></section>
<section style="padding-top:20px"><div class="wrap">
{biz("ai","AI TRAINING / AI導入","AI社長塾（AI研修・AI導入のトライアル）",SVG_SHACHO,"社長はもちろん、社長が任せた幹部・社員の方も受講できます。業種は問いません。使うAIも、学ぶ内容も、始める場所も、アンケートと無料面談で御社に合わせて組み立てるオンライン講座です。初級は社員研修として、中級・上級は「AI社員」づくりや自社専用ツールづくりまで進むため、AI導入のトライアルとしてもお使いいただけます。私たち自身が、この仕組みで少人数の会社を回しています。",["<b>4回のゴール：</b>社長と社員が、AIに仕事を任せられるようになること。そして、くり返す仕事を任せる「AI社員」が1人、社内で動き出すこと","受講料：90分×4回 49,800円（税別）／同じ会社の2人目から29,800円（税別）","アンケートと無料面談（30分）で内容を決定。1回目から自社の仕事を題材に進めます","ChatGPT・Claude（初級・中級）、Codex・Claude Code（上級）から1つ選べます（各AIの有料プランのご契約が受講条件です）","1名から開講。1人の個別講座、または社内の皆さんで1社貸切","5回・6回・10回のプランもご用意しています","受講後は「AI事務局」で御社専用AIの導入へ進めます（受講料は導入費から差し引きます）"], b("shachojuku/","講座の詳細を見る")+b("shachojuku/#apply","無料アンケートに答える","btn line"))}
{biz("jimukyoku","AI OFFICE / 導入・伴走","AI事務局（御社専用AIの導入・伴走）",SVG_JIM,"御社の規程・よくある質問・顧客台帳・業務の流れを、AIが読める形に整えます。そのうえで、社内の相談窓口や、請求書の取り込み・入金の確認・届出の期限などの事務を、AIが毎日自動で進める仕組みを作ります。AIが下書きした結果は「確認箱」に並び、社長や担当者は見て承認するだけ。承認した答えは蓄積され、使うほど御社に詳しくなります。人を増やさずに、御社専用の事務局を持てます。",["<b>導入後のゴール：</b>社長の事務は毎朝の確認だけに。請求・入金・期限の漏れをなくし、社員の質問にはAIがまず答える。人を増やさずに事務局を持つこと","ライト：導入198,000円（税別）＋月額29,800円（税別）　自動で回す事務3つ（請求書の取り込み・入金の確認・届出の期限）または社内相談窓口1つ。約2週間で稼働","スタンダード：導入498,000円（税別）＋月額79,800円（税別）　小林塾のソフト（全部入りパス）込み。事務の自動化すべて＋社内相談窓口＋成約から入金までの流れ＋業績の見える化。月1回の定例と毎月の成果レポート。約1〜1.5か月で稼働","フル伴走：導入980,000円（税別）＋月額198,000円（税別）　御社のPCにAIエージェントが常駐し、今お使いの他社ソフト・Excelも画面操作で動かします。部署ごとの確認箱と振り分け、会議後の自動記録、毎週の定例と社員研修（6か月）。約2〜3か月で稼働","規程・よくある質問・顧客台帳を、AIが読める形に整える作業は導入費に含みます","<b>答え方は2通り：</b>「AIがそのまま答える」（御社の規程・FAQ・承認済みの過去の回答をもとに、その場で根拠つきで回答）と、「確認してから返す」（AIの下書きを管理者が確認箱で承認してから回答）。質問の種類ごとに選べ、お金・人事・安全に関わる質問は自動で確認に回します","使う技術：社内の資料を探して答えるAI（RAG）、作業を自分で進めるAI（AIエージェント）、大事な所だけ人が確認する仕組み（ヒューマン・イン・ザ・ループ）。AIはClaudeを標準に、ChatGPTにも対応します","ふだんお使いのツールとつなぎます：Gmail・Googleドライブ、Slack・Chatwork・LINE WORKS・LINE公式アカウントなど（Microsoft Teamsはご相談ください）","AIに任せる範囲（自動・確認してから・AIは触らない）は、導入時に社長と一緒に決めます。メールの送信や帳簿への登録は、必ず承認のあとに実行します","御社専用のアプリ・ソフトを作り、AIに動かしてもらう個別対応もできます（スタンダード以上・個別見積）","AI社長塾を受講した会社は、受講料を導入費から差し引きます","月額には、小林塾のソフトに組み込んだAI（読み取り等）の利用料を含みます。御社でお使いのAI（Claude・ChatGPT等）は御社でのご契約です"], b("contact.html?s=AI%E4%BA%8B%E5%8B%99%E5%B1%80%E3%81%AE%E5%B0%8E%E5%85%A5%E3%81%AE%E7%9B%B8%E8%AB%87","導入の相談をする")+b("jimukyoku/","くわしく見る（動画・料金）","btn line"))}
{biz("drama","VIDEO","AIショートドラマ・動画制作","img/v1.jpg","お店・会社・スクールの広告や採用を、AIで作る30秒のショートドラマに。写真をつないで見せる「紙芝居型」と、人物が動いて話す「ドラマ型」があります。",["紙芝居型：1本1万円〜（税別）","ドラマ型：1本3万円〜（税別）","12月31日お申し込み分まで、初回1本80%OFF（紙芝居型2,000円・ドラマ型6,000円（税別））","飲食店さまは特別キャンペーンで、12月31日お申し込み分まで何本でも同じ料金（紙芝居型2,000円・ドラマ型6,000円（税別））。飲食店以外の方の割引は初回1本のみです","構成案（あらすじとセリフ）は無料でお送りします"], b(DRAMA+SRC,"見本と料金を見る")+b("works.html#movies","制作動画を見る","btn line"))}
{biz("web","WEB","ホームページ・LP制作","img/works/drama.jpg","会社・お店の顔になるホームページと、動画の受け皿になる1枚のページ（LP）を作ります。スマホで見やすく、問い合わせボタンまで迷わない作りにします。",["ホームページ制作：49,800円〜（税別）　5ページ程度（トップ・サービス・料金・会社案内・問い合わせ）","LP制作（1ページ）：5万円〜（税別）　アクセス計測つき","独自ドメイン・SSL（鍵マーク）の設定もご相談ください","お知らせ・コラム・動画の自動更新にも対応（このサイトと同じ仕組み）","動く会社案内・ホームページ（ひとり制作部）：スタンダード49,800円〜／プレミアム148,000円／フラッグシップ398,000円〜（税別）"], b("contact.html?s=%E3%83%9B%E3%83%BC%E3%83%A0%E3%83%9A%E3%83%BC%E3%82%B8%E3%83%BBLP%E5%88%B6%E4%BD%9C%E3%81%AE%E7%9B%B8%E8%AB%87","制作の相談をする")+b("works.html","制作実績を見る","btn line"))}
{biz("sns","SNS","Instagram投稿代行・保守","",
     "作った動画やページを、届け続けるところまでお任せください。",["Instagram投稿代行：月1万円〜（税別）　月8本の投稿予約・キャプション・ストーリーズ誘導・月1回のご報告（動画の制作費は別）","保守・更新：月5,000円〜（税別）　文字・写真・料金などの小さな修正（月2回まで）、毎月のアクセス報告"], b("contact.html?s=Instagram%E6%8A%95%E7%A8%BF%E4%BB%A3%E8%A1%8C%E3%83%BB%E4%BF%9D%E5%AE%88%E3%81%AE%E7%9B%B8%E8%AB%87","相談する"))}
{biz("saiyou","RECRUIT","採用まるごとスターターセット","img/works/shika.jpg","求人サイトに載せて待つだけでは応募が来ない時代に。採用ページ・動画・投稿代行をひとまとめにして、働く様子が伝わる発信を続けます。",["紙芝居型コース：初月4.98万円、2か月目から月2.5万円（税別）","ドラマ型コース：初月6.5万円、2か月目から月3.5万円（税別）","最低契約期間なし"], b(DRAMA+"saiyou/shika/"+SRC,"歯科医院向け","btn line")+b(DRAMA+"saiyou/kaigo/sample/"+SRC,"介護事業所向け","btn line")+b(DRAMA+"saiyou/"+SRC,"牧場・農業法人向け","btn line"))}
{biz("eigyo","SALES","フォーム営業代行","img/works/eigyo.jpg","企業の「お問い合わせフォーム」へ営業文をお届けします。テレアポや飛び込みの負担を減らし、業種・地域を絞ってまとめてご案内できます。",["お手持ちのリストへの送信：1通10円（税別）","送り先リストづくりから当社で：1通15円（税別）","送信完了300通から。営業文面づくりは無料","初回は前金（ご入金確認後に開始）"], b(EIGYO+SRC,"詳しく見る"))}
{biz("keiri","ACCOUNTING","ひとり経理","","個人事業主・フリーランスの毎月の経理を、AIと一緒に整えます。領収書や明細をAIが読み取り、不明点はご本人が確認、担当者が点検します。",["月980円〜（税別）、初期費用980円（税別）","1か月ごとの自動更新","確定申告書の作成・税務代理は含みません"], b(KEIRI+SRC,"詳しく見る"))}
{biz("shigyo","FOR PROFESSIONALS","士業事務所向け 相続・事業承継の集客","img/works/souzoku.jpg","税理士・司法書士・行政書士の事務所さま向けに、相続・事業承継のご相談を集めるページ・動画・Instagram運用をまとめてご用意します。",["事務所名入りの相続相談ページ","相続の不安を描いたショートドラマ","LINE相談・予約への導線"], b(DRAMA+"souzoku/sample/"+SRC,"ページの見本を見る","btn line"))}
{biz("group","GROUP COMPANY","保険・資金繰りのご相談（ラサール＆パートナーズ）","","個人事業主・法人の保険、資金繰り・銀行融資・資金調達、サイバーなどのリスク対策は、グループ会社の保険代理店「ラサール＆パートナーズ株式会社」がご相談に乗ります。ご相談は無料です。",["あらゆる保険の相談（個人向け）：医療・がん・認知症・介護・死亡保障・車・家など","個人事業主・法人の保険：休業・賠償・役員や従業員の保障など、事業のリスク対策","サイバー・情報漏えい対策","資金繰り・銀行融資・資金調達のご相談"], b(LASALLE,"会社ホームページ")+b(LASALLE_HOKEN,"あらゆる保険の相談（個人向け）","btn line")+b(LASALLE_CYBER_SRC,"個人事業主・法人のリスク対策","btn line"))}
{biz("edu","EDUCATION","教育事業「BEAT」","","ラップで覚える学習プログラムと、MCバトル大会「BEAT杯」を運営しています。小林塾の原点である教育を、いまの形で続けています。",[], "")}
</div></section>{cta()}"""
    write("services.html", page("services.html", "サービス｜有限会社小林塾", "AI社長塾、AI事務局（御社専用AIの導入・伴走）、AIショートドラマ・動画制作、ホームページ・LP制作、Instagram投稿代行、採用まるごとスターターセット、フォーム営業代行、ひとり経理。", services, "services.html"))

    # ---- 制作実績 ----
    works = f"""
<div class="ph"><div class="wrap"><div class="crumb"><a href="index.html">トップ</a> ／ 制作実績</div>{label("制作実績","Works")}<h1>制作実績</h1><p>当社で制作・運用しているページと動画です。見本と書いたものは、業種ごとの提案用に作ったページです。</p><span class="en">Works</span></div></div>
<section><div class="wrap">{label("ページ","Web")}<h2 class="t" style="margin-bottom:48px">ホームページ・LP</h2>{work_cards(WORKS,"works two")}</div></section>
<section id="clients"><div class="wrap">{label("お取引先の業種","Clients")}<h2 class="t" style="margin-bottom:16px">さまざまな業種のお客さまと</h2><p class="lead" style="margin-bottom:28px">制作・AI導入・研修などでお取引のある業種です（お客さまのお名前は控えています）。</p><div style="display:flex;flex-wrap:wrap;gap:10px">{"".join(f'<span style="display:inline-block;padding:10px 18px;border:1px solid rgba(0,0,0,.14);border-radius:999px;font-weight:600;font-size:15px">{x}</span>' for x in ["大手チェーン学習塾","介護福祉施設","障害福祉施設","病院","歯科医院","税理士事務所","行政書士事務所","ソフトウェア開発会社","飲食店","保険代理店","ECショップ"])}</div></div></section>
<section class="dark" id="movies"><div class="wrap"><div class="label" style="color:#F4B48E"><span class="en">Movies</span>制作動画</div><h2 class="t" style="margin-bottom:16px">ショートドラマ</h2><p class="lead" style="margin-bottom:40px">押すとこの画面で再生します。YouTubeに新しく公開した動画は、毎朝自動でここに追加されます。</p>{vid_cards(VIDEOS)}</div></section>{cta()}"""
    write("works.html", page("works.html", "制作実績｜有限会社小林塾", "有限会社小林塾が制作したホームページ・LP・AIショートドラマの実績。", works, "works.html"))

    # ---- 料金 ----
    def tbl(rows):
        r = "".join(f'<tr><td>{a}<span class="sub">{s}</span></td><td class="y">{c}</td></tr>' for a, s, c in rows)
        return f'<table class="tbl rv"><thead><tr><th>内容</th><th style="text-align:right">料金</th></tr></thead><tbody>{r}</tbody></table>'
    price = f"""
<div class="ph"><div class="wrap"><div class="crumb"><a href="index.html">トップ</a> ／ 料金</div>{label("料金","Price")}<h1>料金</h1><p>主なサービスの料金です。表示はすべて税別です。内容に合わせて正式なお見積りをお出しします。</p><span class="en">Price</span></div></div>
<section><div class="wrap">
<h3 class="ptitle">AI社長塾（AI研修・AI導入のトライアル）</h3>{tbl([("受講料（1人目）","オンライン90分×4回・内容は御社に合わせて組み立て","49,800円（税別）"),("同じ会社の2人目から","1社貸切で一緒に受講","29,800円（税別）"),("回数を増やすプラン","5回／6回／10回","62,000円／74,000円／120,000円（税別）")])}
<h3 class="ptitle">AI事務局（御社専用AIの導入・伴走）</h3>{tbl([("ライト","事務の自動化3つ、または社内相談窓口1つ・約2週間で稼働","導入198,000円＋月額29,800円（税別）"),("スタンダード","小林塾のソフト（全部入りパス）込み・事務の自動化すべて・社内相談窓口・成約から入金までの流れ・月1回の定例・約1〜1.5か月で稼働","導入498,000円＋月額79,800円（税別）"),("フル伴走","御社のPCにAIエージェント常駐（他社ソフト・Excelも画面操作）・部署ごとの確認箱・会議後の自動記録・毎週の定例と社員研修（6か月）・約2〜3か月で稼働","導入980,000円＋月額198,000円（税別）"),("御社専用のアプリ・ソフト開発","スタンダード以上（ライトは軽微なものなら）","個別見積"),("AI社長塾の受講料","受講済みの会社は導入費から差し引き","差し引き")])}<p class="note" style="margin-top:10px">月額には小林塾のソフトに組み込んだAIの利用料を含みます。御社でお使いのAI（Claude・ChatGPT等）は御社でのご契約です。<a href="jimukyoku/">AI事務局のくわしい説明</a></p>
<h3 class="ptitle">動画制作（30秒1本あたり）</h3>{tbl([("紙芝居型","写真をつないで見せる動画","1万円〜（税別）"),("ドラマ型","人物が動いて話す動画","3万円〜（税別）"),("初回1本80%OFF","飲食店以外の方・初回1本のみ。12月31日お申し込み分まで（早期終了あり）","2,000円〜（税別）"),("飲食店さま特別キャンペーン","何本でも同じ料金。12月31日お申し込み分まで","1本2,000円〜（税別）")])}
<h3 class="ptitle">ホームページ・LP・SNS</h3>{tbl([("ホームページ制作","5ページ程度・スマホ対応・動画の埋め込み","49,800円〜（税別）"),("LP制作（1ページ）","動画・予約／問い合わせボタン・アクセス計測","5万円〜（税別）"),("保守・更新","小さな修正（月2回まで）・毎月のアクセス報告","月5,000円〜（税別）"),("Instagram投稿代行","月8本の投稿予約・キャプション・月1回のご報告（動画制作費は別）","月1万円〜（税別）")])}
<h3 class="ptitle">採用まるごとスターターセット</h3>{tbl([("紙芝居型コース","採用ページ・動画・投稿代行・保守","初月4.98万円／2か月目から月2.5万円（税別）"),("ドラマ型コース","採用ページ・動画・投稿代行・保守","初月6.5万円／2か月目から月3.5万円（税別）")])}
<h3 class="ptitle">フォーム営業代行</h3>{tbl([("お手持ちのリストへの送信","送信完了分のみご請求・300通から","1通10円（税別）"),("送り先リストづくりから","業種・地域のご指定に合わせて作成","1通15円（税別）")])}
<h3 class="ptitle">ひとり経理（個人事業主・フリーランス向け）</h3>{tbl([("SMART","月30件を目安・AI中心の整理","月980円（税別）"),("STANDARD","月100件を目安・人手確認10件","月2,980円（税別）"),("FULL","月250件を目安・人手確認30件","月4,980円（税別）")])}
<p class="note">※料金・内容は変更になる場合があります。最新の内容は各サービスのページ、または正式なお見積りでご確認ください。</p>
</div></section>{cta()}"""
    write("price.html", page("price.html", "料金｜有限会社小林塾", "有限会社小林塾の主なサービスの料金（すべて税別）。ホームページ制作49,800円〜、AIショートドラマ1本1万円〜。", price, "price.html"))

    # ---- 会社概要 ----
    company = f"""
<div class="ph"><div class="wrap"><div class="crumb"><a href="index.html">トップ</a> ／ 会社概要</div>{label("会社概要","Company")}<h1>会社概要</h1><p>札幌から、中小企業と個人事業主の「手が回らない」を引き受けています。</p><span class="en">Company</span></div></div>
<section><div class="wrap msg">
  <blockquote class="rv">人を増やさなくても、<br>仕事は回せる。</blockquote>
  <div class="rv d1"><p>小さな会社ほど、社長や少ないスタッフが営業も採用も発信も抱えています。良い商品やサービスがあっても、伝える時間が足りない。私たちはその「伝える・届ける・整える」の部分を、AIを使って手の届く料金でお引き受けしています。</p>
  <p>私たち自身も、少人数で動画・ホームページ・営業・経理を回しています。お客さまにお出しするのは、自社で使って確かめた仕組みです。</p><p class="sign">有限会社小林塾　代表　小林 弘毅</p></div>
</div></section>
<section class="bg2"><div class="wrap">{label("会社情報","Profile")}<h2 class="t" style="margin-bottom:40px">会社情報</h2>
<dl class="dl rv"><dt>会社名</dt><dd>有限会社小林塾</dd><dt>代表者</dt><dd>小林 弘毅</dd><dt>所在地</dt><dd>〒062-0932　北海道札幌市豊平区平岸2条5丁目2番19号（平岸オフィス）</dd><dt>電話</dt><dd>050-3696-4531</dd><dt>メール</dt><dd>info@kobayashijuku.co.jp</dd><dt>事業内容</dt><dd>AIショートドラマ・動画制作／ホームページ・LP制作、保守／Instagram投稿代行／採用支援／フォーム営業代行／ひとり経理（個人事業主向け経理整理）／教育事業（BEAT）</dd><dt>グループ会社</dt><dd><a href="{LASALLE}" target="_blank" rel="noopener">ラサール＆パートナーズ株式会社</a>（保険代理店）</dd></dl>
</div></section>{cta()}"""
    write("company.html", page("company.html", "会社概要｜有限会社小林塾", "有限会社小林塾の会社概要。北海道札幌市中央区。", company, "company.html"))

    # ---- お問い合わせ ----
    contact = f"""
<div class="ph"><div class="wrap"><div class="crumb"><a href="index.html">トップ</a> ／ お問い合わせ</div>{label("お問い合わせ","Contact")}<h1>お問い合わせ</h1><p>ご相談・お見積りは無料です。LINEがいちばん気軽です。メールでは、会社名・お名前・ご相談内容をお書き添えください。</p><span class="en">Contact</span></div></div>
<section><div class="wrap"><div class="ct">
  <div class="cc ln rv"><h3>LINE</h3><p>いちばん気軽です。友だち追加して、ひとことメッセージを送ってください。</p><a class="btn lnb" href="{LINE_URL}" target="_blank" rel="noopener">{LINE_SVG}LINEで相談する</a><small>LINE ID：@946zxquu</small></div>
  <div class="cc rv"><h3>メール</h3><p>資料のやり取りに便利です。2営業日以内にお返事します。</p><a class="big" href="mailto:info@kobayashijuku.co.jp?subject=%E3%81%8A%E5%95%8F%E3%81%84%E5%90%88%E3%82%8F%E3%81%9B%EF%BC%88%E3%83%9B%E3%83%BC%E3%83%A0%E3%83%9A%E3%83%BC%E3%82%B8%E3%82%88%E3%82%8A%EF%BC%89">info@kobayashijuku.co.jp</a></div>
  <div class="cc rv d1"><h3>お電話</h3><p>出られないときは、折り返しご連絡します。</p><a class="big" href="tel:05036964531">050-3696-4531</a></div>
  <div class="cc rv d3"><h3>各サービスのページから</h3><p>料金表や見本を見ながら、そのままお申し込みいただけます。</p><a class="btn sm arw" href="{DRAMA}{SRC}" target="_blank" rel="noopener">動画・ホームページ</a><div style="height:10px"></div><a class="btn sm arw" href="{EIGYO}{SRC}" target="_blank" rel="noopener">フォーム営業代行</a></div>
</div></div></section>
<script>(function(){{var t=new URLSearchParams(location.search).get("s");if(!t)return;t=t.slice(0,60);
var b=document.createElement("div");b.className="sel";b.textContent="ご相談内容："+t;var ct=document.querySelector(".ct");ct.parentNode.insertBefore(b,ct);
document.querySelectorAll('a[href^="mailto:"]').forEach(function(a){{a.href="mailto:info@kobayashijuku.co.jp?subject="+encodeURIComponent("【HP】"+t)+"&body="+encodeURIComponent("ご相談内容："+t+"\\n会社名：\\nお名前：\\n\\n")}});
document.querySelectorAll('a[href*="line.me/R/ti/p/@946zxquu"]').forEach(function(a){{a.href="https://line.me/R/oaMessage/@946zxquu/?"+encodeURIComponent("【"+t+"】について相談したいです。")}});
try{{if(window.gtag)gtag("event","contact_from_service",{{s:t}})}}catch(e){{}}}})();</script>
<section class="bg2 faq"><div class="wrap">{label("よくあるご質問","FAQ")}<h2 class="t" style="margin-bottom:30px">よくあるご質問</h2>
  <details><summary>札幌以外の会社でも頼めますか。</summary><p>はい。全国からご依頼いただけます。打ち合わせはメール・お電話・オンラインで進めます。</p></details>
  <details><summary>一つのサービスだけでも頼めますか。</summary><p>はい。動画1本、ホームページだけ、投稿代行だけのご依頼も大丈夫です。</p></details>
  <details><summary>支払い方法は何がありますか。</summary><p>主に銀行振込です。サービスにより前払いとなります。詳しくはお見積りの際にご案内します。</p></details>
  <details><summary>今あるホームページの作り直しもできますか。</summary><p>はい。今の内容を生かしながら、スマホで見やすく、問い合わせにつながる形に作り直します。</p></details>
  <details><summary>作ったあと、自分で更新できますか。</summary><p>文字や写真の修正は、保守（月5,000円〜・税別）で当社が代わりに行います。お知らせ・コラム・動画の一覧は自動で更新される仕組みにもできます。</p></details>
</div></section>"""
    write("contact.html", page("contact.html", "お問い合わせ｜有限会社小林塾", "有限会社小林塾へのお問い合わせ。LINE @946zxquu、メール info@kobayashijuku.co.jp、電話 050-3696-4531。", contact, ""))

    # ---- お知らせ ----
    news = f"""<div class="ph"><div class="wrap"><div class="crumb"><a href="index.html">トップ</a> ／ お知らせ</div>{label("お知らせ","News")}<h1>お知らせ</h1><span class="en">News</span></div></div>
<section><div class="wrap" style="max-width:900px">{news_list(NEWS)}</div></section>"""
    write("news.html", page("news.html", "お知らせ｜有限会社小林塾", "有限会社小林塾からのお知らせ。", news))

    # ---- コラム一覧・記事 ----
    tags = sorted({p["tag"] for p in posts})
    tagbtn = '<div class="taglist"><button class="on" data-tag="">すべて</button>' + "".join(f'<button data-tag="{esc(t)}">{esc(t)}</button>' for t in tags) + "</div>"
    colidx = f"""<div class="ph"><div class="wrap"><div class="crumb"><a href="../index.html">トップ</a> ／ コラム</div>{label("コラム","Column")}<h1>コラム</h1><p>動画・ホームページ・営業・経理について、小さな会社の目線で書いています。</p><span class="en">Column</span></div></div>
<section><div class="wrap" style="max-width:960px">{tagbtn}{col_cards(posts)}</div></section>"""
    write("column/index.html", page("column/index.html", "コラム｜有限会社小林塾", "動画・ホームページ・営業・経理のコラム。", colidx, "column/index.html"))
    for i, p in enumerate(posts):
        rel = [q for q in posts if q["slug"] != p["slug"]][:3]
        url = BASE + f"column/{p['slug']}.html"
        ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": p["title"], "datePublished": p["date"],
                         "author": {"@type": "Organization", "name": SITE["name"]}, "publisher": {"@type": "Organization", "name": SITE["name"]},
                         "mainEntityOfPage": url}, ensure_ascii=False)
        art = f"""<section style="padding-top:150px"><div class="wrap"><article class="article">
<div class="crumb" style="color:var(--mute)"><a href="../index.html" style="color:var(--mute)">トップ</a> ／ <a href="index.html" style="color:var(--mute)">コラム</a></div>
<div class="ah"><span class="tg">{esc(p['tag'])}</span><time>{p['date'].replace('-', '.')}</time><h1 class="serif" style="font-size:clamp(26px,3.4vw,38px);margin-top:12px">{esc(p['title'])}</h1></div>
{(f'<div class="ey ph"><img src="../assets/col/{colimg(p)}" alt="{esc(p["title"])}" width="1200" height="670"></div>') if colimg(p) else f'<div class="ey {eycls(p["tag"])}">{esc(p["title"])}</div>'}
<div class="prose">{p['html']}</div>
<div class="share"><b style="font-size:13px">この記事をシェア</b><a href="https://x.com/intent/post?url={url}&text={urllib.request.quote(p['title'])}" target="_blank" rel="noopener">X</a><a href="https://social-plugins.line.me/lineit/share?url={url}" target="_blank" rel="noopener">LINE</a><a href="https://www.facebook.com/sharer/sharer.php?u={url}" target="_blank" rel="noopener">Facebook</a></div>
</article>
<div style="max-width:780px;margin:70px auto 0">{label("ほかのコラム","More")}<div style="margin-top:24px">{col_cards(rel)}</div></div>
</div></section>{cta()}"""
        write(f"column/{p['slug']}.html", page(f"column/{p['slug']}.html", f"{p['title']}｜有限会社小林塾", p["desc"], art, "column/index.html", light=True,
                                               extra_head=f'<script type="application/ld+json">{ld}</script>\n'))

    # ---- AI事務局 LP（2026-12-08）：無料ツール集・サービスの欄は残し、詳しい説明と動画はここに置く ----
    JS = "contact.html?s=" + urllib.request.quote("AI事務局の導入の相談")
    jbtn = lambda t="導入の相談をする（無料）": f'<a class="btn arw" href="{{{{pre}}}}{JS}">{t}</a>'
    def jvd(vid, tag, title):
        if not vid:
            return ""
        return f'<button class="vd wide rv" data-id="{vid}"><div class="th"><img loading="lazy" src="https://i.ytimg.com/vi/{vid}/hqdefault.jpg" alt="{esc(title)}"><span class="tg">{tag}</span><span class="pl"></span></div><div class="tt">{esc(title)}</div></button>'
    ex = "".join(jvd(v, "約45秒", t) for v, t in [(JIM_VIDS["fuku"], "障害福祉事業所の例｜職員の質問に答える"), (JIM_VIDS["kaikei"], "会計事務所の例｜顧問先の質問に答える"), (JIM_VIDS["shika"], "歯科医院の例｜スタッフの質問に答える")])
    ex2 = "".join(jvd(v, "約30秒", t) for v, t in [(JIM_VIDS["d_fuku"], "障害福祉事業所の例｜今日やることを承認"), (JIM_VIDS["d_kaikei"], "会計事務所の例｜今日やることを承認"), (JIM_VIDS["d_shika"], "歯科医院の例｜今日やることを承認")])
    jim = f"""
<div class="ph"><div class="wrap"><div class="crumb"><a href="../index.html">トップ</a> ／ AI事務局</div>{label("御社専用AIの導入・伴走","AI Office")}
<h1>人を増やさず、<br>御社専用の事務局を持つ。</h1>
<p>社員の質問にはAIがまず答え、請求書の取り込みや入金の確認は毎朝AIが進める。社長は「確認箱」に並んだものを見て、承認するだけ。御社の規程やマニュアル、小林塾の業務ソフトとつないで、AIが働く事務局をつくります。</p>
<div class="nums jnums" style="margin-top:34px"><div class="num"><b>3<small>段階</small></b><em>ライト・スタンダード・フル伴走<br>窓口ひとつからでも始められます</em></div><div class="num hot"><b>約2<small>週間〜</small></b><em>ライトなら、約2週間で稼働</em></div><div class="num"><b>確認<small>だけ</small></b><em>社長の事務は、毎朝の確認箱だけに</em></div></div>
<div class="cta" style="margin-top:30px">{jbtn()}<a class="btn line w" href="../shachojuku/">AI社長塾から始める</a></div>
<span class="en">AI Office</span></div></div>

<section><div class="wrap">{label("3分で分かるAI事務局","Movie")}<h2 class="t" style="margin-bottom:12px">AI事務局で、ここまでできます。</h2>
<p class="lead" style="margin-bottom:30px">見本の会社1社で、ライト → スタンダード → フル伴走と、AIに任せられる仕事が増えていく様子をご覧ください。</p>
<div class="jmain">{jvd(JIM_VIDS["long"], "約3分40秒", "AI事務局でここまでできる（3段階）")}</div>
</div></section>

<section class="bg2"><div class="wrap">{label("3つの段階","Plans")}<h2 class="t" style="margin-bottom:12px">窓口ひとつから。会社全体まで。</h2>
<p class="lead" style="margin-bottom:34px">上に行くほど、AIに任せられる仕事が増えます。料金はすべて税別です。</p>
<div class="jmain" style="margin:0 0 34px">{jvd(JIM_VIDS["plan3"], "約2分30秒", "3つのプランと選びかた（動画）")}</div>
<div class="jplans">
<div class="jp rv"><div class="jh" style="background:#3f6ea8"><small>初級</small><h3>ライト</h3><p>まず、窓口ひとつから</p></div><ul>
<li>「AI相談窓口」か「決まった事務3つ」のどちらか</li><li>決まった事務：請求書の取り込み・入金の確認・届出の期限</li><li>関係するソフトは1つと数えます（くわしくはご相談）</li><li>規程・よくある質問 20項目まで</li><li>チャットでご相談</li></ul>
<div class="jpr">導入 <b>198,000</b>円（税別）<br>月額 <b>29,800</b>円（税別）<span>約2週間で稼働</span></div></div>
<div class="jp main rv d1"><div class="jh" style="background:#23497d"><span class="rib">主力</span><small>中級</small><h3>スタンダード</h3><p>小林塾のソフトとつながって、事務が回る</p></div><ul>
<li>小林塾の業務ソフト（全部入りパス）込み</li><li>AIエージェントが小林塾のソフトをすべて使います</li><li>事務の自動化すべて＋社内相談窓口</li><li>当番表・確認箱・業務ポータル（業績の見える化）</li><li>成約から入金までの流れ</li><li>他社ソフトとはCSVで連携（API連携は個別見積）</li><li>月1回の定例と毎月の成果レポート</li></ul>
<div class="jpr">導入 <b>498,000</b>円（税別）<br>月額 <b>79,800</b>円（税別）<span>約1〜1.5か月で稼働</span></div></div>
<div class="jp rv d2"><div class="jh" style="background:#14325a"><small>上級</small><h3>フル伴走</h3><p>御社のパソコンで、AIが作業までこなす</p></div><ul>
<li>スタンダードのすべて</li><li>御社のパソコンにAIエージェントが常駐</li><li>今お使いの他社ソフト・Excelも画面操作で入力・集計</li><li>部署ごとの確認箱と振り分け</li><li>会議後の自動記録</li><li>毎週の定例と社員研修（伴走6か月）</li></ul>
<div class="jpr">導入 <b>980,000</b>円（税別）<br>月額 <b>198,000</b>円（税別）<span>構築 約2〜3か月＋伴走6か月</span></div></div>
</div>
<div class="jcustom rv"><b>個別対応</b>御社専用のアプリ・ソフトを作り、AIに動かしてもらうこともできます（スタンダード以上。ライトは軽微なものなら）。内容に合わせて個別にお見積りします。</div>
<p class="note" style="margin-top:16px">※AI社長塾（49,800円（税別））を受講した会社は、受講料を導入費から差し引きます。<br>※月額には、小林塾のソフトに組み込んだAI（請求書の読み取り・当番表で動く処理など）の利用料を含みます。御社でお使いになるAI（Claude・ChatGPTなど）は御社でのご契約となります。すでにお使いの有料サービス（Slack・Google Workspace・販売管理ソフトなど）も御社のご負担のままです。</p>
<div style="margin-top:28px">{jbtn()}</div>
</div></section>

<section><div class="wrap">{label("業種別の例","Examples")}<h2 class="t" style="margin-bottom:12px">答え方は、2通りから選べます。</h2>
<p class="lead" style="margin-bottom:30px">手順や書式のことは<b>AIがそのまま答える</b>。お金・人事・安全に関わることは<b>AIが下書きを作り、管理者が確認してから返す</b>。質問の種類ごとに決められます。</p>
<div class="jex">{ex}</div>
<h3 style="font-size:19px;margin:44px 0 10px">毎朝の「今日やること」を、確認して承認するだけ</h3>
<p class="lead" style="margin-bottom:24px">請求・期限・ご相談の下書きをAIが先に並べます。業種別の見本で、朝の流れを30秒でご覧ください。</p>
<div class="jex">{ex2}</div>
</div></section>

<section class="bg2"><div class="wrap">{label("使う技術とつなぐツール","Technology")}<h2 class="t" style="margin-bottom:30px">専門用語も、ひと言で。</h2>
<table class="tbl rv"><thead><tr><th>言葉</th><th>ひと言でいうと</th></tr></thead><tbody>
<tr><td><b>RAG（ラグ）</b></td><td>御社の規程・マニュアル・過去の回答を探して、根拠つきで答えるAI</td></tr>
<tr><td><b>AIエージェント</b></td><td>指示を待たずに、決まった作業を自分で進めるAI</td></tr>
<tr><td><b>ヒューマン・イン・ザ・ループ</b></td><td>大事なところだけ人が確認・承認する仕組み（確認箱）</td></tr>
<tr><td><b>当番表</b></td><td>「毎朝8時に請求書の取り込み」など、AIが動く時刻を決めた表</td></tr>
<tr><td><b>つなぐツール</b></td><td>Gmail・Googleドライブ、Slack・Chatwork・LINE WORKS・LINE公式アカウントなど（Microsoft Teamsはご相談ください）</td></tr>
</tbody></table></div></section>

<section><div class="wrap">{label("守りの仕組み","Safety")}<h2 class="t" style="margin-bottom:30px">任せる範囲は、社長が決めます。</h2>
<div class="jsafe">
<div class="rv"><b>任せる範囲表</b><p>導入時に「AIに任せる／確認してから／AIは触らない」を社長と一緒に決めます。</p></div>
<div class="rv d1"><b>送る前に必ず確認</b><p>メールの送信や帳簿への登録は、確認箱で承認してから実行します。</p></div>
<div class="rv d2"><b>送金・削除はさせない</b><p>振込や送金、データの削除はAIにさせません。</p></div>
<div class="rv d3"><b>記録と停止ボタン</b><p>AIが何をしたかはすべて記録に残り、停止ボタンでいつでも止められます。</p></div>
</div></div></section>

<section class="bg2"><div class="wrap">
  <div class="sh rv"><div>{label("導入の流れ","Flow")}<h2 class="t">ご相談から、稼働まで。</h2></div></div>
  <div class="steps">
    <div class="st rv"><b>01</b><h3>無料面談（30分）</h3><p>今の事務と、AIに任せたい仕事をうかがいます。AI社長塾からの方もこちらから。</p></div>
    <div class="st rv d1"><b>02</b><h3>棚卸しと任せる範囲</h3><p>データや規程がどこにあるかを一覧にし、任せる範囲を社長と決めます。</p></div>
    <div class="st rv d2"><b>03</b><h3>整備と組み込み</h3><p>規程・よくある質問・顧客台帳をAIが読める形に整え、当番表と確認箱を設定します。</p></div>
    <div class="st rv d3"><b>04</b><h3>試運転・本番</h3><p>全件を確認箱に出して答えを確かめてから本番へ。その後も毎月改善します。</p></div>
  </div>
</div></section>

<section class="faq"><div class="wrap">{label("よくあるご質問","FAQ")}<h2 class="t" style="margin-bottom:30px">よくあるご質問</h2>
  <details><summary>小林塾のソフト以外は使えませんか。</summary><p>スタンダードは小林塾の業務ソフト（全部入りパス）を使っていただく形で、他社ソフトとはCSVで連携します。今お使いの他社ソフトやExcelをAIに画面操作で動かしてほしい場合は、フル伴走をお選びください。API連携は個別にお見積りします。</p></details>
  <details><summary>ソフト代は別にかかりますか。</summary><p>小林塾のソフトは月額に含みます（ライトは使う分だけ、スタンダード・フル伴走は全部入りパス）。すでにお使いの他社ソフトや有料サービスは、御社のご契約のままです。</p></details>
  <details><summary>AIの契約はどうなりますか。</summary><p>小林塾のソフトに組み込んだAIの利用料は月額に含みます。御社の社員の方が使うAI（Claude・ChatGPTなど）や、フル伴走でパソコンに置くAIエージェントは、御社でご契約いただきます。AIはClaudeを標準に、ChatGPTにも対応します。</p></details>
  <details><summary>うちの会社専用のソフトも作ってもらえますか。</summary><p>はい。スタンダード以上（ライトは軽微なものなら）で、御社専用のアプリ・ソフトを作り、AIに動かしてもらうこともできます。内容に合わせて個別にお見積りします。</p></details>
  <details><summary>社員が数人の小さな会社でも使えますか。</summary><p>はい。ライトは窓口ひとつから始められ、約2週間で稼働します。まずAI社長塾で社長と社員がAIに慣れてから進める方法もあります。</p></details>
</div></section>

<section class="bg2"><div class="wrap"><div class="cta-b rv">
  <div><div class="label" style="color:#F4B48E"><span class="en">Contact</span>導入のご相談</div>
  <h2 style="margin-top:14px">求人を出しても来ない。<br>だから、AIの事務局を持つ。</h2>
  <p>まずは30分の無料面談で、AIに任せられる事務を一緒に洗い出します。</p></div>
  <div class="bt"><a class="btn arw" href="{{{{pre}}}}{JS}">導入の相談をする（無料）</a><a class="tel" href="tel:05036964531">050-3696-4531<small>お電話でのご相談も承ります</small></a></div>
</div></div></section>"""
    write("jimukyoku/index.html", page("jimukyoku/index.html", "AI事務局｜御社専用AIの導入・伴走（RAG・AIエージェント）｜有限会社小林塾",
        "社員の質問にAIが答え、請求書の取り込みや入金の確認をAIが毎朝進める。社長は確認箱で承認するだけ。ライト（導入198,000円＋月額29,800円・税別）から、スタンダード・フル伴走まで。", jim, "jimukyoku/", extra_head=JSTYLE))

    # ---- 障害福祉 法定研修動画パック ----
    KS = "contact.html?s=" + urllib.request.quote("障害福祉の法定研修動画パック")
    kbtn = lambda t="お申し込みフォームへ": '<a class="btn arw" href="#order">' + t + '</a>'
    kenshu = f"""
<div class="ph"><div class="wrap"><div class="crumb"><a href="../index.html">トップ</a> ／ 障害福祉の法定研修動画パック</div>{label("障害福祉事業所の方へ","Training")}
<h1>法定研修を、<br>スマホで「見るだけ」に。</h1>
<p>虐待防止・身体拘束等の適正化・感染症・業務継続計画（BCP）。報酬の減算につながる4つのテーマの研修を、約5分の動画4本と、自動でたまる受講記録でまとめて準備します。</p>
<div class="nums" style="margin-top:34px"><div class="num hot"><b>4,900<small>円（税別）</small></b><em>標準版（全部入り）・1事業所の買い切り<br>通常19,800円（税別）。2027年1月31日お申し込み分まで</em></div><div class="num"><b>12<small>本</small></b><em>4テーマ×3本（基礎編・場面別編・判断ワーク編、各約5分）</em></div><div class="num"><b>0<small>枚</small></b><em>出席簿の手書き。受講記録は自動で一覧に</em></div><div class="num"><b>490<small>円</small></b><em>職員10名なら、1人あたり（税別）<br>人数が増えても料金は同じ</em></div></div>
<div style="margin-top:22px;display:inline-flex;align-items:center;gap:12px;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.35);border-radius:999px;padding:8px 20px 8px 8px;font-size:15px"><b style="background:#e8a33d;color:#1b2b54;border-radius:999px;padding:4px 12px;font-size:13px">全プラン</b>管理者さま専用の使い方動画（約8分）付き。届いたその日から迷わず回せます</div>
<div class="cta" style="margin-top:30px">{kbtn()}<span style="font-size:13px;opacity:.85">お申し込みはメール1通で完了・お振込み確認後 約5営業日で納品</span></div>
<span class="en">Training</span></div></div>

<section style="padding:26px 0 0"><div class="wrap"><a href="#houdei" style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;justify-content:space-between;background:#eef6f2;border:2px solid #2f8a6a;border-radius:14px;padding:20px 26px;text-decoration:none;color:inherit">
<div><b style="display:inline-block;background:#2f8a6a;color:#fff;font-size:12px;letter-spacing:.08em;padding:3px 10px;border-radius:4px;margin-bottom:8px">放課後等デイサービス・児童発達支援の事業所さまへ</b>
<div style="font-size:19px;font-weight:700;line-height:1.5">「安全計画・送迎」の研修を加えた<br>5テーマを、同じ料金でお届けします</div>
<div style="font-size:13px;opacity:.8;margin-top:4px">安全計画の策定・研修と訓練、送迎時の乗降の所在確認・安全装置まで。5テーマ・1事業所 4,900円（税別）です。</div></div>
<span class="btn arw" style="pointer-events:none">くわしく見る</span></a></div></section>

<section style="padding:26px 0 0"><div class="wrap"><a href="{{{{pre}}}}kenshu/kaigo/" style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;justify-content:space-between;background:#eef3fb;border:2px solid #2f5f9a;border-radius:14px;padding:20px 26px;text-decoration:none;color:inherit">
<div><b style="display:inline-block;background:#2f5f9a;color:#fff;font-size:12px;letter-spacing:.08em;padding:3px 10px;border-radius:4px;margin-bottom:8px">介護事業所の方へ</b>
<div style="font-size:19px;font-weight:700;line-height:1.5">介護保険サービス向けの<br>「介護の法定研修動画パック」はこちら</div>
<div style="font-size:13px;opacity:.8;margin-top:4px">特養・老健・グループホーム・通所・訪問・居宅介護支援などの運営基準に合わせた別のパックです。</div></div>
<span class="btn arw" style="pointer-events:none">くわしく見る</span></a></div></section>

<section style="padding:26px 0"><div class="wrap"><a href="{{{{pre}}}}tools/" style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;justify-content:space-between;background:#fff7e8;border:2px solid #e8a33d;border-radius:14px;padding:20px 26px;text-decoration:none;color:inherit">
<div><b style="display:inline-block;background:#d4603a;color:#fff;font-size:12px;letter-spacing:.08em;padding:3px 10px;border-radius:4px;margin-bottom:8px">今なら</b>
<div style="font-size:19px;font-weight:700;line-height:1.5">障害福祉事業所の経営・運営に使える<br>無料ソフトをプレゼント中</div>
<div style="font-size:13px;opacity:.8;margin-top:4px">勤怠・シフト、請求書づくり、委員会の議事録、給与計算など、日々の事務に使えるソフトを無料でお使いいただけます。</div></div>
<span class="btn arw" style="pointer-events:none">無料ソフトを見る</span></a></div></section>

<section><div class="wrap split">
  <div class="rv">{label("見本","Sample")}<h2 style="margin-top:18px">まずは60秒、<br>見てください。</h2><p>虐待防止の回の見本です。最後の画面に、貴事業所の名前が入ります。本編は約5分で、最後に確認テストがあります。</p><p class="note">※見本の映像・音声はAIで作成しています。</p></div>
  <div class="rv d1" style="max-width:300px"><button class="vd" data-id="aIK2_FNcEIM"><div class="th"><img loading="lazy" src="https://i.ytimg.com/vi/aIK2_FNcEIM/oardefault.jpg" alt="虐待防止研修の見本"><span class="tg">見本・約60秒</span><span class="pl"></span></div><div class="tt">障害福祉事業所向け｜虐待防止研修（見本）</div></button></div>
</div></section>

<section class="bg2"><div class="wrap">{label("2つのプラン","Plans")}<h2 class="t" style="margin-bottom:20px">シンプル版と標準版。<br>2027年1月31日までは、標準版が4,900円（税別）。</h2>
<p class="lead" style="margin-bottom:30px">シンプル版は、各テーマ1本の動画と記録・ひな形のセット。標準版は、各テーマ3本の動画に、集合研修キット・訓練キット・記録の様式まで入った全部入りです。2027年1月31日お申し込み分までは、標準版を4,900円（税別）でお届けします。2月からはシンプル版9,800円（税別）・標準版19,800円（税別）で、シンプル版から標準版へは差額の10,000円（税別）で切り替えられます。</p>
<table class="tbl rv"><thead><tr><th>届くもの</th><th>シンプル版<br>9,800円（税別）<br><small>2027年2月から</small></th><th style="text-align:right">標準版<br>19,800円 → 今だけ4,900円（税別）</th></tr></thead><tbody>
<tr><td>研修動画</td><td>4本（各テーマの基礎編）</td><td class="y">12本（基礎編・場面別編・判断ワーク編）</td></tr>
<tr><td>確認テスト・受講記録の一覧</td><td>4テーマ分</td><td class="y">12本分</td></tr>
<tr><td>法定要件の対応表・印刷用の資料</td><td>○</td><td class="y">○</td></tr>
<tr><td>指針・BCPのひな形（記入例つき）・委員会の議事録ひな形</td><td>○</td><td class="y">○</td></tr>
<tr><td>集合研修キット（60分・120分の進行ガイド・「当たる？当たらない？」カード・事例シート・ロールプレイ台本）</td><td>—</td><td class="y">○</td></tr>
<tr><td>訓練キット（グループホーム・日中活動・居宅介護・相談支援ごとの机上訓練シナリオ・訓練記録票）</td><td>—</td><td class="y">○</td></tr>
<tr><td>研修記録票・受講報告書・未受講者フォロー票</td><td>—</td><td class="y">○</td></tr>
<tr><td>御社専用の研修ページ（職員用・管理者用）</td><td>○</td><td class="y">○</td></tr>
<tr><td>管理者専用の使い方動画（章ごと6本＋通し版）</td><td>○</td><td class="y">○</td></tr>
<tr><td>放デイ・児発の5本目「安全計画・送迎」</td><td>○</td><td class="y">○</td></tr>
</tbody></table>
<p class="note">※標準版の場面別編・判断ワーク編の動画は、準備ができしだい順次お届けします。</p>
<div style="margin-top:30px">{kbtn()}</div></div></section>
<section class="bg2"><div class="wrap">{label("御社専用の研修ページ","Your page")}<h2 class="t" style="margin-bottom:16px">全プランに、御社専用の研修ページが付きます。</h2>
<p class="lead" style="margin-bottom:26px">お届けするのは、ファイルの入ったフォルダだけではありません。職員さんが開くページと、管理者さまが開くページの2つをお作りします。職員さんは「見る」「テストに答える」を押すだけ。管理者さまは、受講状況も資料も、このページから開けます。</p>
<div style="display:grid;grid-template-columns:minmax(0,2.2fr) minmax(0,1fr);gap:24px;align-items:end" class="rv kportal">
<figure style="margin:0"><img src="/img/kenshu/portal_admin.jpg" alt="管理者用ページの画面（見本）" loading="lazy" style="width:100%;border-radius:12px;border:1px solid var(--line);box-shadow:0 10px 30px rgba(0,0,0,.08)"><figcaption style="font-size:13px;color:var(--mute);margin-top:8px"><b>管理者用ページ</b>：受講状況を開く・職員用ページのQRとアドレス・資料とひな形・使い方の動画</figcaption></figure>
<figure style="margin:0;max-width:300px;justify-self:center"><div style="background:#111;border-radius:34px;padding:10px"><img src="/img/kenshu/portal_staff.jpg" alt="職員用ページの画面（見本）" loading="lazy" style="width:100%;border-radius:26px;display:block"></div><figcaption style="font-size:13px;color:var(--mute);margin-top:8px"><b>職員用ページ</b>：スマホで開いて、見る → テストに答える</figcaption></figure>
</div>
<ul style="margin:26px 0 0;padding-left:1.2em;line-height:2">
<li>職員さんには、QRコードを休憩室に貼るか、アドレスをLINE・メールで送るだけ。アプリもログインもいりません。</li>
<li>テーマごとに、動画・確認テスト・配布資料が並びます。どこまで見たかも、ひと目で分かります。</li>
<li>管理者用ページには、受講状況・法定要件の対応表・指針とBCPの記入例・議事録のひな形・使い方の動画がまとまっています。</li>
<li>どちらのページも、アドレスを知っている方だけが開けます。検索には出ません。</li>
</ul>
<p class="note">※画面は見本です。お届けするページには、貴事業所の名前が入ります。</p>
<style>@media(max-width:720px){{.kportal{{grid-template-columns:1fr!important}}}}</style>
</div></section>
<section><div class="wrap">{label("管理者さま専用の使い方動画","Manager's guide")}<h2 class="t" style="margin-bottom:16px">届いたその日から、迷わず回せる。<br>管理者さま専用の「使い方動画」付き。</h2>
<p class="lead" style="margin-bottom:26px">研修の担当になったけれど、何から始めればいいか分からない。そんな管理者さまのために、届いてから記録を残すまでを、実際の画面で一つずつ説明する動画をお付けしています。章ごとに6本、通しで約8分。動画を見ながらそのまま手を動かせば、年間計画・職員への配り方・受講の確認・運営指導の前の記録までそろいます。</p>
<div style="display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:28px;align-items:center" class="rv kman">
<figure style="margin:0"><video controls preload="none" playsinline poster="/img/kenshu/manual/sf_poster.jpg" style="width:100%;border-radius:12px;border:1px solid var(--line);box-shadow:0 10px 30px rgba(0,0,0,.08);background:#000"><source src="/img/kenshu/manual/sf_sample.mp4" type="video/mp4"></video><figcaption style="font-size:13px;color:var(--mute);margin-top:8px">見本：使い方動画「0 全体像」（約70秒・音声つき）</figcaption></figure>
<div><ul style="margin:0;padding-left:1.2em;line-height:2.1">
<li><b>実際の画面で説明</b>：受講記録のシート・研修ページ・ひな形を、そのまま映して見せます</li>
<li><b>回数がひと目で分かる</b>：テーマ・サービス別の委員会・研修・訓練の回数を表で確かめられます</li>
<li><b>章ごとに見られる</b>：今やる所だけ、1〜2分で見直せます</li>
<li><b>パソコンが苦手でも大丈夫</b>：押す場所に赤い印。字幕つきで音を出せない所でも見られます</li>
<li><b>全プランに付きます</b>：同じ内容のPDFマニュアルも付いています</li>
</ul></div></div>
<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:14px;margin-top:30px" class="rv"><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/sf_ch0.jpg" alt="使い方動画 0 全体像の画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">0 全体像</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約1分10秒</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">5つの手順と、管理者用ページ・職員用ページの使い分け</div></div></div><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/sf_ch1.jpg" alt="使い方動画 1 準備の画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">1 準備</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約1分50秒</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">職員名簿の入れ方、テーマ・サービス別の回数、年間計画の立て方</div></div></div><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/sf_ch2.jpg" alt="使い方動画 2 動画を見てもらうの画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">2 動画を見てもらう</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約1分10秒</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">3つの見せ方、QRコード・アドレスの配り方、見る期間の決め方</div></div></div><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/sf_ch3.jpg" alt="使い方動画 3 受講を確認するの画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">3 受講を確認する</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約1分15秒</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">受講状況シートの見方、未受講の人への声かけ、研修記録票</div></div></div><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/sf_ch4.jpg" alt="使い方動画 4 話し合い・訓練の画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">4 話し合い・訓練</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約1分20秒</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">60分・120分コースの進め方、カード、机上訓練（標準版）</div></div></div><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/sf_ch5.jpg" alt="使い方動画 5 記録・見直しの画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">5 記録・見直し</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約1分</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">研修記録ファイル、運営指導の前のチェック8項目、委員会</div></div></div></div>
<style>@media(max-width:720px){{.kman{{grid-template-columns:1fr!important}}}}</style>
</div></section>
<section><div class="wrap">{label("使い方の流れ","How to use")}<h2 class="t" style="margin-bottom:16px">買ったあと、誰が・いつ・何をするか。</h2>
<p class="lead" style="margin-bottom:26px">オレンジが管理者、青が職員のすることです。1から順に進めれば、研修から記録までそろいます。<i class="fstd">標準版</i>の印は標準版だけの教材です。</p>
<div class="flw"><div class="fs"><div class="fh"><span>1</span>準備</div><div class="fb fm"><b>管理者</b>早見表で回数を確かめ、年間計画を立てる。指針・BCPをひな形で整え、職員用ページを職員に配る</div><div class="fb fe"><b>職員</b>案内を受け取る（スマホがあれば準備は不要）</div></div><div class="fs"><div class="fh"><span>2</span>動画を見る</div><div class="fb fm"><b>管理者</b>見る期間（例：2週間）を決めて職員に伝える</div><div class="fb fe"><b>職員</b>スマホで動画を見る（各約5分）。<i class="fstd">標準版</i>は基礎編→場面別編→判断ワーク編の順</div></div><div class="fs"><div class="fh"><span>3</span>確認する</div><div class="fb fm"><b>管理者</b>受講記録の一覧で、まだの職員を確かめて声をかける。<i class="fstd">標準版</i>未受講者フォロー票に残す</div><div class="fb fe"><b>職員</b>動画の最後のQRコード、または職員用ページから、確認テスト5問に答える（受講記録に自動で残る）</div></div><div class="fs"><div class="fh"><span>4</span>話し合う・訓練する<i class="fstd">標準版</i></div><div class="fb fm"><b>管理者</b>集合研修キットで進行する（60分・120分）。訓練キットで机上訓練を行う</div><div class="fb fe"><b>職員</b>カード・事例シートで話し合う。訓練で役割を受け持つ</div></div><div class="fs"><div class="fh"><span>5</span>記録・見直し</div><div class="fb fm"><b>管理者</b>受講記録・対応表・研修記録票をそろえる。委員会で指針・BCPを見直し、職員に知らせる</div><div class="fb fe"><b>職員</b>見直した指針・BCPの周知を受ける。<i class="fstd">標準版</i>受講報告書を書く</div></div></div><p class="floop">↻ 新しく職員を採用したときと、年2回目の研修は、2からくり返します。</p></div></section>

<section><div class="wrap">{label("届くもの","Contents")}<h2 class="t" style="margin-bottom:34px">買えば、研修の準備がまとめて終わります。</h2>
<table class="tbl rv"><thead><tr><th>届くもの</th><th style="text-align:right">内容</th></tr></thead><tbody>
<tr><td>研修動画（標準版は12本・シンプル版は4本）<span class="sub">虐待防止／身体拘束等の適正化／感染症の予防とまん延防止／業務継続計画（BCP）。標準版は各テーマ3本（基礎編・場面別編・判断ワーク編）</span></td><td class="y">各 約5分</td></tr>
<tr><td>管理者専用の使い方動画<span class="sub">届いてから記録を残すまでを、章ごとに見られる動画（6本・通しで約8分）。準備・職員への配り方・受講状況の見方・記録のそろえ方まで、見ればそのまま進められます。管理者用ページからいつでも見られます</span></td><td class="y">全プラン</td></tr>
<tr><td>放デイ・児発の事業所さまは、5本目「安全計画・送迎」つき<span class="sub">安全計画・設備の安全点検・研修と訓練・保護者への周知・送迎時の乗降の所在確認・安全装置の点検。安全計画のひな形（記入例つき）・乗降チェック表・ヒヤリ・ハット記録用紙もお付けします</span></td><td class="y">同じ料金</td></tr>
<tr><td>スマホの確認テスト<span class="sub">動画の最後のQRコードから、名前・キーワード・5問に答えるだけ</span></td><td class="y">各5問</td></tr>
<tr><td>受講記録の一覧<span class="sub">氏名・受講日時・点数が自動でたまり、まだ見ていない職員も分かります</span></td><td class="y">自動</td></tr>
<tr><td>法定要件の対応表<span class="sub">「必ずやること」と、動画のどこで扱うか、事業所で足すことを1枚に</span></td><td class="y">テーマごと</td></tr>
<tr><td>印刷用の資料<span class="sub">配布資料・紙の確認テスト・受講記録シート・委員会の議事録ひな型・研修記録ファイルの表紙</span></td><td class="y">PDF</td></tr>
<tr><td>指針・BCPのひな形（記入例つき）<span class="sub">虐待防止のための指針／身体拘束等の適正化のための指針／感染症の予防及びまん延の防止のための指針／業務継続計画（BCP）。基準に沿った記入例が入ったWordなので、事業所名と体制を直すだけで使えます</span></td><td class="y">4種・Word</td></tr>
<tr><td>委員会・訓練の記録ひな形<span class="sub">虐待防止委員会／身体拘束適正化検討委員会／感染対策委員会の議事録、BCPの研修・訓練記録</span></td><td class="y">4種</td></tr>
<tr><td>御社専用の研修ページ<span class="sub">職員用（動画・確認テスト・資料）と管理者用（受講状況・資料・ひな形）の2ページ。アドレスを知っている方だけが開け、検索には出ません</span></td><td class="y">全プラン</td></tr>
<tr><td>ご利用マニュアル<span class="sub">管理者向け（PDF・印刷して手元に置けます）と、職員向け（研修の受け方）</span></td><td class="y">2冊</td></tr>
<tr><td>事業所名入り<span class="sub">動画の最後の画面と資料に、貴事業所の名前が入ります</span></td><td class="y">標準</td></tr>
</tbody></table>
<div style="margin-top:30px">{kbtn()}</div></div></section>

<section><div class="wrap">{label("準備はいりません","No prep")}<h2 class="t" style="margin-bottom:34px">講師も、資料づくりも、集合も、いりません。</h2>
<table class="tbl rv"><thead><tr><th>これまで</th><th style="text-align:right">このパックなら</th></tr></thead><tbody>
<tr><td>講師役の職員が、法令を調べて資料を作る</td><td class="y">動画と配布資料がそろっています</td></tr>
<tr><td>シフトを調整して、全員を集める</td><td class="y">各自のスマホで、空いた時間に約5分</td></tr>
<tr><td>出席簿を回して、名前を書いてもらう</td><td class="y">確認テストに答えると受講記録が自動で</td></tr>
<tr><td>指針・委員会の議事録・訓練の記録を一から作る</td><td class="y">記入例つきのひな形をお渡しします</td></tr>
<tr><td>監査の前に、書類を探してまとめる</td><td class="y">表紙・対応表・記録が1冊にそろいます</td></tr>
</tbody></table></div></section>

<section class="bg2"><div class="wrap">{label("1人あたりの費用","Per person")}<h2 class="t" style="margin-bottom:20px">職員が多いほど、1人あたりは安くなります。</h2>
<p class="lead" style="margin-bottom:30px">料金は1事業所の買い切りです。職員が何人でも、月額はかかりません。</p>
<table class="tbl rv"><thead><tr><th>職員数</th><th>1人あたり（標準版・今だけ4,900円の場合）</th><th style="text-align:right">1人あたり（標準版・通常19,800円の場合）</th></tr></thead><tbody>
<tr><td>5名</td><td>980円</td><td class="y">3,960円</td></tr>
<tr><td>10名</td><td>490円</td><td class="y">1,980円</td></tr>
<tr><td>20名</td><td>245円</td><td class="y">990円</td></tr>
<tr><td>30名</td><td>163円</td><td class="y">660円</td></tr>
</tbody></table>
<p class="note">金額はすべて税別。1円未満は切り捨て。月額制のeラーニング（例：1人月500円）なら、職員10名で年60,000円（税別）ほどかかります。</p>
<div style="margin-top:30px">{kbtn()}</div></div></section>

<section><div class="wrap">{label("義務ごとにそろうもの","Checklist")}<h2 class="t" style="margin-bottom:20px">減算対策の4テーマ。<br>研修・委員会・指針・訓練の書類がそろいます。</h2>
<p class="lead" style="margin-bottom:30px">虐待防止・身体拘束等の適正化・感染症・BCPの4つは、取り組みが足りないと報酬の減算の対象になるテーマです。研修だけでなく、委員会・指針・訓練なども求められています。このパックで用意できるものを、テーマごとにまとめました。</p>
<table class="tbl rv"><thead><tr><th>テーマ</th><th>研修</th><th>委員会</th><th>指針・計画</th><th style="text-align:right">訓練・記録</th></tr></thead><tbody>
<tr><td>虐待防止</td><td>動画・配布資料・確認テスト</td><td>虐待防止委員会の議事録ひな形</td><td>指針の記入例（Word）</td><td class="y">受講記録・記録ファイル表紙</td></tr>
<tr><td>身体拘束等の適正化</td><td>動画・配布資料・確認テスト</td><td>身体拘束適正化検討委員会の議事録ひな形</td><td>指針の記入例（Word）</td><td class="y">受講記録・記録ファイル表紙</td></tr>
<tr><td>感染症の予防とまん延防止</td><td>動画・配布資料・確認テスト</td><td>感染対策委員会の議事録ひな形</td><td>指針の記入例（Word）</td><td class="y">受講記録・訓練は対応表でご案内</td></tr>
<tr><td>業務継続計画（BCP）</td><td>動画・配布資料・確認テスト</td><td>—</td><td>BCPの記入例（Word）</td><td class="y">研修・訓練記録ひな形</td></tr>
</tbody></table>
<p class="note">委員会の開催や訓練の実施、指針の事業所に合わせた手直しは、事業所で行っていただく部分です。何をいつすればよいかは、テーマごとの対応表でご案内します。</p>
<div style="margin-top:30px">{kbtn()}</div></div></section>

<section id="houdei"><div class="wrap">{label("放課後等デイサービス・児童発達支援","For children")}<h2 class="t" style="margin-bottom:20px">放デイ・児発の事業所さまは、<br>「安全計画・送迎」を加えた5テーマで。</h2>
<p class="lead" style="margin-bottom:30px">放課後等デイサービス・児童発達支援では、4つのテーマに加えて、安全計画の策定と、それにもとづく研修・訓練、送迎時の所在確認が義務になっています。5本目の動画と書類をお付けして、5テーマ・1事業所 <b>4,900円（税別）</b>でお届けします。</p>
<table class="tbl rv"><thead><tr><th>義務の内容</th><th>根拠</th><th style="text-align:right">このパックでは</th></tr></thead><tbody>
<tr><td>安全計画を作り、計画どおりに実施する<span class="sub">設備の安全点検・安全についての指導・職員の研修と訓練</span></td><td>指定通所支援の基準 第40条の2</td><td class="y">安全計画のひな形（記入例つき）</td></tr>
<tr><td>職員への周知と、研修・訓練の定期的な実施</td><td>同 第40条の2 第2項</td><td class="y">研修動画・確認テスト・受講記録</td></tr>
<tr><td>保護者への周知・定期的な見直し</td><td>同 第40条の2 第3項・第4項</td><td class="y">保護者向けの案内文ひな形</td></tr>
<tr><td>車に乗るとき・降りるときの所在確認</td><td>同 第40条の3 第1項</td><td class="y">乗降チェック表</td></tr>
<tr><td>3列以上の送迎車の安全装置と、それを使った確認</td><td>同 第40条の3 第2項</td><td class="y">動画で手順と点検をご説明</td></tr>
<tr><td>ヒヤリ・ハットの収集と再発防止</td><td>こども家庭庁 事務連絡（令和5年7月4日）</td><td class="y">ヒヤリ・ハット記録用紙</td></tr>
</tbody></table>
<p class="note">児童福祉法に基づく指定通所支援の事業等の人員、設備及び運営に関する基準（平成24年厚生労働省令第15号）。放課後等デイサービスは第71条で準用。法令の内容は、厚生労働省・こども家庭庁の基準・通知などの公的資料にもとづき、出典を明記しています。</p>
<div style="margin-top:30px">{kbtn()}</div></div></section>

<section class="bg2"><div class="wrap">{label("法定研修の決まり","Rules")}<h2 class="t" style="margin-bottom:20px">回数と記録が、決まりのポイントです。</h2>
<p class="lead" style="margin-bottom:30px">障害福祉サービスの研修は、テーマとサービスの種類ごとに回数が決められています。虐待防止・身体拘束等の適正化は「年1回以上」と「新しく職員を採用したとき」、感染症は生活介護・就労系・グループホームなどで「年2回以上」です。内容（参加者の名簿・資料）は記録しておきます。<sup>※1</sup></p>
<table class="tbl rv"><thead><tr><th>決まり</th><th style="text-align:right">このパックでは</th></tr></thead><tbody>
<tr><td>決められた回数の研修<span class="sub">年1回または年2回以上。サービス別の早見表をご覧ください</span></td><td class="y">何度でも視聴可</td></tr>
<tr><td>新しく採用したときの研修</td><td class="y">採用した日に視聴可</td></tr>
<tr><td>参加者の名簿と資料の記録</td><td class="y">受講記録が自動</td></tr>
<tr><td>事業所の指針に基づいた研修<sup>※2</sup><span class="sub">自分の事業所の指針の読み合わせなど</span></td><td class="y">対応表で案内</td></tr>
</tbody></table>
<p class="note">※1 研修の目的・回数・記録については、<a href="https://www.city.hirakata.osaka.jp/cmsfiles/contents/0000051/51035/02_siryou_gyakutai.pdf" target="_blank" rel="noopener">枚方市の集団指導資料</a>、<a href="https://www.pref.wakayama.lg.jp/prefg/040400/groupsidou_d/fil/file120.pdf" target="_blank" rel="noopener">和歌山県の留意事項</a>などによります。サービスごとの回数は、下の早見表をご覧ください。<br>※2 事業所ごとの指針の確認や、委員会での研修計画の承認は、事業所で行っていただく部分です。対応表で、何をすればよいかをご案内します。</p>
</div></section>
<section><div class="wrap">{label("サービス別の早見表","By service")}<h2 class="t" style="margin-bottom:20px">どの研修を、年に何回。<br>サービスごとの一覧です。</h2>
<p class="lead" style="margin-bottom:24px">自分の事業所の行を見れば、テーマごとに何回やればよいかが分かります。赤字は年2回以上のところです。</p>
<p class="frqh">表は横にスクロールできます →</p><div class="frqw"><table class="tbl frq"><thead><tr><th>サービス</th><th>虐待防止</th><th>身体拘束等の適正化</th><th>感染症</th><th>BCP</th></tr></thead><tbody><tr><td class="frqn">居宅介護・重度訪問介護など（訪問系）</td><td><b>研修</b> 年1回以上＋新規採用時<br><b>委員会</b> 少なくとも年1回<br><b>訓練</b> —</td><td><b>研修</b> 年1回以上＋新規採用時<br><b>委員会</b> 少なくとも年1回<br><b>訓練</b> —</td><td><b>研修</b> 年1回以上<br><b>委員会</b> おおむね6か月に1回以上<br><b>訓練</b> 年1回以上</td><td><b>研修</b> 年1回以上<br><b>委員会</b> —<br><b>訓練</b> 年1回以上</td></tr><tr><td class="frqn">生活介護・短期入所・就労移行支援・就労継続支援A型／B型・共同生活援助（グループホーム）</td><td><b>研修</b> 年1回以上＋新規採用時<br><b>委員会</b> 少なくとも年1回<br><b>訓練</b> —</td><td><b>研修</b> 年1回以上＋新規採用時<br><b>委員会</b> 少なくとも年1回<br><b>訓練</b> —</td><td><b>研修</b> <em>年2回以上</em><br><b>委員会</b> おおむね3か月に1回以上<br><b>訓練</b> <em>年2回以上</em></td><td><b>研修</b> 年1回以上<br><b>委員会</b> —<br><b>訓練</b> 年1回以上</td></tr><tr><td class="frqn">障害者支援施設</td><td><b>研修</b> 年1回以上＋新規採用時<br><b>委員会</b> 少なくとも年1回<br><b>訓練</b> —</td><td><b>研修</b> 年1回以上＋新規採用時<br><b>委員会</b> 少なくとも年1回<br><b>訓練</b> —</td><td><b>研修</b> <em>年2回以上</em><br><b>委員会</b> おおむね3か月に1回以上<br><b>訓練</b> <em>年2回以上</em></td><td><b>研修</b> <em>年2回以上</em><br><b>委員会</b> —<br><b>訓練</b> <em>年2回以上</em></td></tr></tbody></table></div><p class="note">出典：障害者の日常生活及び社会生活を総合的に支援するための法律に基づく指定障害福祉サービスの事業等の人員、設備及び運営に関する基準（平成18年厚生労働省令第171号）と、その解釈通知（障発第1206001号）、障害者支援施設の基準の解釈通知。身体拘束等の適正化の委員会は、虐待防止の委員会と一体で開いてもかまいません。障害児通所支援（放課後等デイサービスなど）・相談支援は、それぞれの基準で定められています。</p></div></section>

<section><div class="wrap">{label("オーダーメイド","Custom")}<h2 class="t" style="margin-bottom:14px">ご要望に合わせた研修動画も、1本からお作りします。</h2>
<p class="lead">このほか、事業所さまのご要望に合わせたオーダーメイドの研修動画も制作しております。<br>1本5分以内で、2,000円（税別）です。ご希望のテーマがございましたら、お気軽にお申し付けください。</p>
<p class="note">法令の内容は、厚生労働省の基準・通知などの公的資料にもとづき、出典を明記しています。ご相談は下のお申し込みフォームの「ご要望・ご質問」欄、または info@kobayashijuku.co.jp へどうぞ。</p></div></section>

<section><div class="wrap">{label("ほかの教材との違い","Compare")}<h2 class="t" style="margin-bottom:34px">見せて終わり、にしない。</h2>
<table class="tbl rv"><thead><tr><th>比べるところ</th><th>一般的な研修DVD・動画</th><th style="text-align:right">このパック</th></tr></thead><tbody>
<tr><td>受講の記録</td><td>事業所で出席簿を作る</td><td class="y">スマホで答えると自動で一覧に</td></tr>
<tr><td>理解の確認</td><td>なし</td><td class="y">キーワードと5問の確認テストで確認・記録</td></tr>
<tr><td>見ていない職員</td><td>管理者が数える</td><td class="y">一覧で分かる</td></tr>
<tr><td>監査で出す書類</td><td>自分でまとめる</td><td class="y">表紙・目次・記録がそろう</td></tr>
<tr><td>事業所名</td><td>入らない</td><td class="y">最後の画面と資料に入る</td></tr>
<tr><td>指針・委員会・訓練の書類</td><td>別に用意する</td><td class="y">記入例つきのひな形つき</td></tr>
<tr><td>料金</td><td>月額・人数ごとが多い</td><td class="y">1事業所の買い切り</td></tr>
</tbody></table>
<div style="margin-top:30px">{kbtn()}</div></div></section>

<section id="order"><div class="wrap">{label("お申し込みフォーム","Order form")}<h2 class="t" style="margin-bottom:14px">このページから、そのままお申し込みいただけます。</h2>
<p class="lead" style="margin-bottom:30px">送信後、当社からご請求書をメールでお送りします。お振込みの確認後、約5営業日で納品します。</p>
<form class="kf rv" id="kform" novalidate>
<div class="kf-g"><label>事業所名<em>必須</em><input name="office" required maxlength="100" placeholder="例：グループホーム ひかり"></label>
<label>法人名<input name="corp" maxlength="100" placeholder="例：株式会社〇〇"></label>
<label>サービスの種類<select name="service"><option value="">選んでください</option><option>共同生活援助（グループホーム）</option><option>生活介護</option><option>就労継続支援A型</option><option>就労継続支援B型</option><option>就労移行支援</option><option>居宅介護・重度訪問介護</option><option>放課後等デイサービス</option><option>児童発達支援</option><option>短期入所</option><option>施設入所支援</option><option>相談支援</option><option>その他</option></select></label>
<label>プラン<em>必須</em><select name="plan" required><option value="">選んでください</option><option>標準版（全部入り）今だけ 4,900円（税別）</option><option>シンプル版から標準版へ切り替え（差額 10,000円（税別））</option></select></label>
<label>職員数（おおよそ）<input name="staff" maxlength="20" placeholder="例：12名"></label>
<label>ご担当者名<em>必須</em><input name="name" required maxlength="60" placeholder="例：山田 花子"></label>
<label>メールアドレス<em>必須</em><input name="mail" type="email" required maxlength="120" placeholder="例：info@example.jp"></label>
<label>電話番号<input name="tel" type="tel" maxlength="30" placeholder="例：011-000-0000"></label>
<label>請求書の宛名<input name="billto" maxlength="100" placeholder="空欄なら法人名・事業所名で作成します"></label></div>
<label class="kf-w">ご要望・ご質問<textarea name="note" rows="4" maxlength="1000" placeholder="複数の事業所でのお申し込み、年2回の研修が必要など、何でもお書きください"></textarea></label>
<input name="website" class="kf-hp" tabindex="-1" autocomplete="off" aria-hidden="true">
<label class="kf-c"><input type="checkbox" id="kagree" required> <a href="{{{{pre}}}}privacy.html" target="_blank" rel="noopener">個人情報の取り扱い</a>に同意します</label>
<p class="kf-p">標準版（全部入り）・1事業所 <b>19,800円 → 4,900円（税別）</b>（2027年1月31日お申し込み分まで）<br>2027年2月からはシンプル版 9,800円／標準版 19,800円（税別）です。<br>放課後等デイサービス・児童発達支援は「安全計画・送迎」を加えた5テーマで、同じ料金です。</p>
<button class="btn arw" type="submit" id="ksend">この内容で申し込む</button>
<p class="kf-m" id="kmsg" role="status"></p>
</form>
<script>(function(){{var f=document.getElementById("kform"),m=document.getElementById("kmsg"),b=document.getElementById("ksend");f.addEventListener("submit",function(e){{e.preventDefault();m.className="kf-m";if(!f.office.value.trim()||!f.name.value.trim()||!/^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/.test(f.mail.value.trim())||!f.plan.value){{m.textContent="プラン・事業所名・ご担当者名・メールアドレスをご入力ください。";m.className="kf-m ng";return;}}if(f.website.value){{f.innerHTML="<p>送信しました。</p>";return;}}if(!document.getElementById("kagree").checked){{m.textContent="個人情報の取り扱いへの同意にチェックをお願いします。";m.className="kf-m ng";return;}}var d=new URLSearchParams(),fd=new FormData(f);fd.set("page",location.href);fd.set("note","【障害福祉版】"+f.plan.value+"\\n"+(fd.get("note")||""));"{KENSHU_ENTRY}".split(",").forEach(function(x){{var k=x.split(":");d.append("entry."+k[1],fd.get(k[0])||"")}});b.disabled=true;b.textContent="送信しています…";fetch("{KENSHU_FORM}",{{method:"POST",mode:"no-cors",body:d}}).then(function(){{try{{if(window.gtag)gtag("event","generate_lead",{{form:"kenshu"}})}}catch(x){{}}f.innerHTML='<div class="kf-ok"><b>お申し込みを受け付けました。</b><p>ご入力のメールアドレスに、当社から1営業日以内にご請求書をお送りします。届かない場合は info@kobayashijuku.co.jp または 050-3696-4531 までご連絡ください。</p></div>';}}).catch(function(){{b.disabled=false;b.textContent="この内容で申し込む";m.textContent="送信できませんでした。お手数ですが info@kobayashijuku.co.jp へメールでお申し込みください。";m.className="kf-m ng";}});}});}})();</script>
</div></section>

<section class="bg2"><div class="wrap">
  <div class="sh rv"><div>{label("お申し込みの流れ","Flow")}<h2 class="t">フォーム送信から、約5営業日で。</h2></div></div>
  <div class="steps">
    <div class="st rv"><b>01</b><h3>お申し込み</h3><p>このページのフォームか、メール・お電話でお申し込みください。</p></div>
    <div class="st rv d1"><b>02</b><h3>ご請求書</h3><p>当社からご請求書をメールでお送りします。</p></div>
    <div class="st rv d2"><b>03</b><h3>お振込み</h3><p>銀行振込です。お振込みを確認してから制作に入ります。</p></div>
    <div class="st rv d3"><b>04</b><h3>納品</h3><p>約5営業日で、事業所名入りの動画・受講ページ・資料をお届けします。</p></div>
  </div>
  <div style="margin-top:34px">{kbtn()}</div>
</div></section>

<section class="faq"><div class="wrap">{label("よくあるご質問","FAQ")}<h2 class="t" style="margin-bottom:30px">よくあるご質問</h2>
  <details><summary>動画を見るだけで、法定研修をしたことになりますか。</summary><p>研修の回数と記録は、このパックの動画と受講記録で残せます。あわせて、事業所の指針の確認など、事業所で行っていただく部分を対応表でご案内します。</p></details>
  <details><summary>1本約5分で足りますか。</summary><p>今回調べた自治体の資料では、研修の時間についての決まりは見当たりませんでした。求められているのは、回数・新規採用時の実施・記録です。短いので、忙しい現場でも全員が見やすい長さにしています。</p></details>
  <details><summary>スマホを持っていない職員がいます。</summary><p>事業所のパソコンやタブレットでも見られます。紙の確認テストと受講記録シートもお付けします。</p></details>
  <details><summary>放課後等デイサービス（児童発達支援）です。安全計画の研修も入っていますか。</summary><p>はい。放デイ・児発の事業所さまには、5本目「安全計画・送迎」の動画と、安全計画のひな形（記入例つき）・乗降チェック表などをお付けして、5テーマを同じ4,900円（税別）でお届けします。お申し込みフォームの「サービスの種類」で放課後等デイサービス・児童発達支援をお選びください。</p></details>
  <details><summary>シンプル版と標準版の違いは何ですか。</summary><p>シンプル版は各テーマ1本の動画と記録・ひな形のセットです。標準版は各テーマ3本の動画に、集合研修キット・訓練キット・記録の様式まで入った全部入りです。2027年1月31日お申し込み分までは、標準版を4,900円（税別）でお届けします。</p></details>
  <details><summary>年に2回研修が必要なサービスです。</summary><p>同じ動画を何度でもご覧いただけます。2回目も受講記録に残ります。</p></details>
</div></section>

<section class="bg2"><div class="wrap">{label("採用のご協力","Recruit")}<h2 class="t" style="margin-bottom:14px">御社の採用にも、ご協力できます。</h2>
<p class="lead" style="margin-bottom:28px">人が足りない、応募が来ない。研修とあわせて、職員さんの採用もお手伝いしています。採用ページ・紹介動画・SNSへの投稿をまとめてご用意します。業種別の見本をご覧ください。</p>
<div style="display:flex;flex-wrap:wrap;gap:12px"><a class="btn arw" href="{DRAMA}saiyou/kaigo/sample/?src=kenshu_lp" target="_blank" rel="noopener">介護・福祉事業所の採用ページ見本</a><a class="btn line" href="{DRAMA}saiyou/shika/?src=kenshu_lp" target="_blank" rel="noopener">歯科医院の見本</a><a class="btn line" href="{DRAMA}saiyou/?src=kenshu_lp" target="_blank" rel="noopener">牧場・農業法人の見本</a></div>
<p class="note" style="margin-top:16px">採用まるごとスターターセット：初月4.98万円、2か月目から月2.5万円（税別）〜。最低契約期間なし。</p>
</div></section>

<section><div class="wrap"><div class="cta-b rv">
  <div><div class="label" style="color:#F4B48E"><span class="en">Order</span>お申し込み</div>
  <h2 style="margin-top:14px">研修の準備と記録を、<br>まとめて終わらせませんか。</h2>
  <p>シンプル版 9,800円（税別）／標準版 19,800円（税別）。2027年1月31日お申し込み分までは、全部入りの標準版を4,900円（税別）でお届けします。放課後等デイサービス・児童発達支援は、安全計画・送迎を加えた5テーマで同じ料金です。</p></div>
  <div class="bt"><a class="btn arw" href="{{{{pre}}}}{KS}">お申し込み・お問い合わせ</a><a class="tel" href="mailto:info@kobayashijuku.co.jp?subject=%E6%B3%95%E5%AE%9A%E7%A0%94%E4%BF%AE%E5%8B%95%E7%94%BB%E3%83%91%E3%83%83%E3%82%AF%E3%81%AE%E7%94%B3%E3%81%97%E8%BE%BC%E3%81%BF">info@kobayashijuku.co.jp<small>メールでもお申し込みいただけます</small></a><a class="tel" href="tel:05036964531">050-3696-4531<small>お電話でのご相談も承ります</small></a></div>
</div></div></section>"""
    write("kenshu/index.html", page("kenshu/index.html", "障害福祉の法定研修動画パック｜有限会社小林塾",
        "障害福祉事業所向け。虐待防止・身体拘束等の適正化・感染症・BCPの研修動画（シンプル版4本、標準版は4テーマ×3本の12本、各約5分）と集合研修・訓練キット、スマホの確認テスト・自動の受講記録・法定要件の対応表、指針・BCP・委員会議事録のひな形（記入例つき）。準備不要・1事業所の買い切り。シンプル版9,800円（税別）・標準版19,800円（税別）、2027年1月31日お申し込み分までは標準版4,900円（税別）。放課後等デイサービス・児童発達支援は安全計画・送迎を加えた5テーマで同じ料金。", kenshu))

    # ---- 介護版 法定研修動画パック（2026-12-09 下書き：料金は承認後に確定） ----
    KP_BASIC_N, KP_STD_N, KP_UNTIL = "9,800", "19,800", "2027年1月31日"  # 通常価格（税別）と、半額キャンペーンの期限
    KP_CAMP = "4,900"  # 期限までは標準版（全部入り）をこの料金（税別）。障害福祉版と同じ
    KP_DIFF = f"{int(KP_STD_N.replace(',', '')) - int(KP_BASIC_N.replace(',', '')):,}"
    KKS = "contact.html?s=" + urllib.request.quote("介護の法定研修動画パック")
    kkbtn = lambda t="お申し込みフォームへ": '<a class="btn arw" href="#order">' + t + '</a>'
    def kk_per(n):
        f = lambda p: f"{int(p.replace(',', ''))//n:,}円"
        return f"<tr><td>{n}名</td><td>{f(KP_CAMP)}</td><td class=\"y\">{f(KP_STD_N)}</td></tr>"
    kaigo = f"""
<div class="ph"><div class="wrap"><div class="crumb"><a href="../../index.html">トップ</a> ／ 介護の法定研修動画パック</div>{label("介護事業所の方へ","Care training")}
<h1>介護の法定研修を、<br>動画12本と研修キットで、まるごと。</h1>
<p>虐待防止・身体拘束等の適正化・感染症・業務継続計画（BCP）。4つのテーマを、各3本（基礎編・場面別編・判断ワーク編）の動画と、集合研修・訓練の進め方、記録の様式までそろえてお届けします。</p>
<div class="nums" style="margin-top:34px"><div class="num hot"><b>{KP_CAMP}<small>円（税別）</small></b><em>標準版（全部入り）・1事業所の買い切り<br>通常{KP_STD_N}円（税別）。{KP_UNTIL}お申し込み分まで</em></div><div class="num"><b>12<small>本</small></b><em>4テーマ×3本（各約5分）<br>施設・在宅・通所・ケアマネの場面入り</em></div><div class="num"><b>年2<small>回</small></b><em>施設・居住系の年2回研修に。<br>1回目60分・2回目120分の進め方つき</em></div><div class="num"><b>8<small>本</small></b><em>サービス別の机上訓練シナリオ<br>（感染症・自然災害）</em></div></div>
<div style="margin-top:22px;display:inline-flex;align-items:center;gap:12px;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.35);border-radius:999px;padding:8px 20px 8px 8px;font-size:15px"><b style="background:#e8a33d;color:#1b2b54;border-radius:999px;padding:4px 12px;font-size:13px">全プラン</b>管理者さま専用の使い方動画（約8分）付き。届いたその日から迷わず回せます</div>
<div class="cta" style="margin-top:30px">{kkbtn()}<span style="font-size:13px;opacity:.85">お申し込みはフォーム1回で完了・お振込み確認後 約5営業日で納品</span></div>
<span class="en">Care</span></div></div>

<section style="padding:26px 0 0"><div class="wrap"><a href="{{{{pre}}}}tools/" style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;justify-content:space-between;background:#fff7e8;border:2px solid #e8a33d;border-radius:14px;padding:20px 26px;text-decoration:none;color:inherit">
<div><b style="display:inline-block;background:#d4603a;color:#fff;font-size:12px;letter-spacing:.08em;padding:3px 10px;border-radius:4px;margin-bottom:8px">今なら</b>
<div style="font-size:19px;font-weight:700;line-height:1.5">介護事業所の経営・運営に使える<br>無料ソフト（約30本）をプレゼント中</div>
<div style="font-size:13px;opacity:.8;margin-top:4px">勤怠・シフト、給与・年末調整、請求書づくり、委員会の議事録、資金繰りなど、日々の事務に使えるソフトを無料でお使いいただけます。</div></div>
<span class="btn arw" style="pointer-events:none">無料ソフトを見る</span></a></div></section>

<section style="padding:26px 0"><div class="wrap"><div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;justify-content:space-between;background:#eef3fb;border:2px solid #2f5f9a;border-radius:14px;padding:20px 26px">
<div><b style="display:inline-block;background:#2f5f9a;color:#fff;font-size:12px;letter-spacing:.08em;padding:3px 10px;border-radius:4px;margin-bottom:8px">2027年4月の改正にも</b>
<div style="font-size:19px;font-weight:700;line-height:1.5">2027年4月の報酬改定にも、<br>内容が決まりしだい資料を無料で更新します</div>
<div style="font-size:13px;opacity:.8;margin-top:4px">令和6年度改定の経過措置が終わるもの（福祉用具貸与・居宅療養管理指導・施設の協力医療機関）と、令和9年度改定の案を分けてご案内しています。</div></div></div></div></section>

<section><div class="wrap split">
  <div class="rv">{label("見本","Sample")}<h2 style="margin-top:18px">まずは60秒、<br>見てください。</h2><p>同じシリーズの障害福祉事業所向け「虐待防止」の回の見本です。介護版も同じ作りで、場面を施設・在宅・通所・ケアマネの現場に合わせています。最後の画面に、貴事業所の名前が入ります。本編は約5分です。</p><p class="note">※見本は障害福祉事業所の例です。映像・音声はAIで作成しています。</p></div>
  <div class="rv d1" style="max-width:300px"><button class="vd" data-id="aIK2_FNcEIM"><div class="th"><img loading="lazy" src="https://i.ytimg.com/vi/aIK2_FNcEIM/oardefault.jpg" alt="虐待防止研修の見本"><span class="tg">見本・約60秒</span><span class="pl"></span></div><div class="tt">虐待防止研修（見本・障害福祉事業所の例）</div></button></div>
</div></section>

<section><div class="wrap">{label("2つのプラン","Plans")}<h2 class="t" style="margin-bottom:20px">{KP_UNTIL}までは、<br>全部入りの標準版を{KP_CAMP}円（税別）で。</h2>
<p class="lead" style="margin-bottom:30px">{KP_UNTIL}お申し込み分までは、動画12本とキット一式の標準版を{KP_CAMP}円（税別）でお届けします。2027年2月からは、シンプル版{KP_BASIC_N}円（税別）・標準版{KP_STD_N}円（税別）の2つのプランになり、シンプル版から標準版へは差額の{KP_DIFF}円（税別）で切り替えられます。</p>
<table class="tbl rv"><thead><tr><th>届くもの</th><th>シンプル版<br>{KP_BASIC_N}円（税別）<br><small>2027年2月から</small></th><th style="text-align:right">標準版<br>{KP_STD_N}円 → 今だけ{KP_CAMP}円（税別）</th></tr></thead><tbody>
<tr><td>研修動画</td><td>4本（各テーマの基礎編）</td><td class="y">12本（基礎編・場面別編・判断ワーク編）</td></tr>
<tr><td>確認テストと受講記録（スマホで答えると自動で記録。印刷用も付き）</td><td>4本</td><td class="y">12本</td></tr>
<tr><td>研修記録票・受講報告書</td><td>○</td><td class="y">○</td></tr>
<tr><td>法定要件の対応表</td><td>○</td><td class="y">○</td></tr>
<tr><td>御社専用の研修ページ（職員用・管理者用）</td><td>○</td><td class="y">○</td></tr>
<tr><td>管理者マニュアル（PDF）と管理者専用の使い方動画</td><td>○</td><td class="y">○</td></tr>
<tr><td>集合研修キット（60分・120分の進行ガイド・カード・事例シート・ロールプレイ台本）</td><td>—</td><td class="y">○</td></tr>
<tr><td>訓練キット（サービス別の机上訓練シナリオ8本・役割カード・訓練記録票）</td><td>—</td><td class="y">○</td></tr>
<tr><td>未受講者フォロー票・委員会議事録の様式</td><td>—</td><td class="y">○</td></tr>
<tr><td>シンプル版からの切り替え</td><td>—</td><td class="y">差額 {KP_DIFF}円（税別）</td></tr>
</tbody></table>
<p class="note">※標準版の場面別編・判断ワーク編の動画は、準備ができしだい順次お届けします。</p>
<div style="margin-top:30px">{kkbtn()}</div></div></section>
<section class="bg2"><div class="wrap">{label("御社専用の研修ページ","Your page")}<h2 class="t" style="margin-bottom:16px">全プランに、御社専用の研修ページが付きます。</h2>
<p class="lead" style="margin-bottom:26px">お届けするのは、ファイルの入ったフォルダだけではありません。職員さんが開くページと、管理者さまが開くページの2つをお作りします。職員さんはスマホでページを開いて、動画を見るだけ。管理者さまは、資料もひな形も使い方の動画も、このページから開けます。</p>
<div style="display:grid;grid-template-columns:minmax(0,2.2fr) minmax(0,1fr);gap:24px;align-items:end" class="rv kportal">
<figure style="margin:0"><img src="/img/kenshu/portal_admin_kaigo.jpg" alt="管理者用ページの画面（見本）" loading="lazy" style="width:100%;border-radius:12px;border:1px solid var(--line);box-shadow:0 10px 30px rgba(0,0,0,.08)"><figcaption style="font-size:13px;color:var(--mute);margin-top:8px"><b>管理者用ページ</b>：職員用ページのQRとアドレス・資料とひな形・使い方の動画</figcaption></figure>
<figure style="margin:0;max-width:300px;justify-self:center"><div style="background:#111;border-radius:34px;padding:10px"><img src="/img/kenshu/portal_staff_kaigo.jpg" alt="職員用ページの画面（見本）" loading="lazy" style="width:100%;border-radius:26px;display:block"></div><figcaption style="font-size:13px;color:var(--mute);margin-top:8px"><b>職員用ページ</b>：スマホで開いて、テーマごとに動画を見る</figcaption></figure>
</div>
<ul style="margin:26px 0 0;padding-left:1.2em;line-height:2">
<li>職員さんには、QRコードを休憩室に貼るか、アドレスをLINE・メールで送るだけ。アプリもログインもいりません。</li>
<li>テーマごとに、動画・確認テスト・配布資料が並びます。どこまで見たかも、ひと目で分かります。</li>
<li>管理者用ページには、法定要件の対応表・記録の様式・使い方の動画がまとまっています。</li>
<li>どちらのページも、アドレスを知っている方だけが開けます。検索には出ません。</li>
</ul>
<p class="note">※画面は見本です。お届けするページには、貴事業所の名前が入ります。</p>
<style>@media(max-width:720px){{.kportal{{grid-template-columns:1fr!important}}}}</style>
</div></section>
<section><div class="wrap">{label("管理者さま専用の使い方動画","Manager's guide")}<h2 class="t" style="margin-bottom:16px">届いたその日から、迷わず回せる。<br>管理者さま専用の「使い方動画」付き。</h2>
<p class="lead" style="margin-bottom:26px">研修の担当になったけれど、何から始めればいいか分からない。そんな管理者さまのために、届いてから記録を残すまでを、実際の画面で一つずつ説明する動画をお付けしています。章ごとに6本、通しで約8分。動画を見ながらそのまま手を動かせば、年間計画・職員への配り方・受講の確認・運営指導の前の記録までそろいます。</p>
<div style="display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:28px;align-items:center" class="rv kman">
<figure style="margin:0"><video controls preload="none" playsinline poster="/img/kenshu/manual/kg_poster.jpg" style="width:100%;border-radius:12px;border:1px solid var(--line);box-shadow:0 10px 30px rgba(0,0,0,.08);background:#000"><source src="/img/kenshu/manual/kg_sample.mp4" type="video/mp4"></video><figcaption style="font-size:13px;color:var(--mute);margin-top:8px">見本：使い方動画「0 全体像」（約70秒・音声つき）</figcaption></figure>
<div><ul style="margin:0;padding-left:1.2em;line-height:2.1">
<li><b>実際の画面で説明</b>：受講記録のシート・研修ページ・ひな形を、そのまま映して見せます</li>
<li><b>回数がひと目で分かる</b>：テーマ・サービス別の委員会・研修・訓練の回数を表で確かめられます</li>
<li><b>章ごとに見られる</b>：今やる所だけ、1〜2分で見直せます</li>
<li><b>パソコンが苦手でも大丈夫</b>：押す場所に赤い印。字幕つきで音を出せない所でも見られます</li>
<li><b>全プランに付きます</b>：同じ内容のPDFマニュアルも付いています</li>
</ul></div></div>
<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:14px;margin-top:30px" class="rv"><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/kg_ch0.jpg" alt="使い方動画 0 全体像の画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">0 全体像</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約1分10秒</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">5つの手順と、管理者用ページ・職員用ページの使い分け</div></div></div><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/kg_ch1.jpg" alt="使い方動画 1 準備の画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">1 準備</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約2分20秒</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">職員名簿、サービス別の回数（施設・居住系／訪問・通所）、年1回・年2回の年間計画</div></div></div><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/kg_ch2.jpg" alt="使い方動画 2 動画を見てもらうの画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">2 動画を見てもらう</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約1分05秒</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">3つの見せ方、職員用ページの配り方、見る期間の決め方</div></div></div><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/kg_ch3.jpg" alt="使い方動画 3 受講を確認するの画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">3 受講を確認する</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約1分20秒</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">受講状況シートの見方、5問全問正解で修了、印刷用テストの使い方</div></div></div><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/kg_ch4.jpg" alt="使い方動画 4 話し合い・訓練の画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">4 話し合い・訓練</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約1分20秒</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">60分・120分コースの進め方、カード、サービス別の机上訓練（標準版）</div></div></div><div style="background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden"><img src="/img/kenshu/manual/kg_ch5.jpg" alt="使い方動画 5 記録・見直しの画面" loading="lazy" style="width:100%;display:block;aspect-ratio:16/9;object-fit:cover"><div style="padding:12px 14px"><b style="font-size:15px">5 記録・見直し</b><span style="font-size:12px;color:var(--mute);margin-left:8px">約1分</span><div style="font-size:13px;line-height:1.7;margin-top:4px;color:var(--mute)">研修記録ファイル、運営指導の前のチェック8項目、委員会</div></div></div></div>
<style>@media(max-width:720px){{.kman{{grid-template-columns:1fr!important}}}}</style>
</div></section>
<section><div class="wrap">{label("使い方の流れ","How to use")}<h2 class="t" style="margin-bottom:16px">買ったあと、誰が・いつ・何をするか。</h2>
<p class="lead" style="margin-bottom:26px">オレンジが管理者、青が職員のすることです。1から順に進めれば、研修から記録までそろいます。<i class="fstd">標準版</i>の印は標準版だけの教材です。</p>
<div class="flw"><div class="fs"><div class="fh"><span>1</span>準備</div><div class="fb fm"><b>管理者</b>早見表と管理者マニュアル・使い方の動画で回数を確かめ、年間計画を立てる。職員用ページと確認テストを配る</div><div class="fb fe"><b>職員</b>職員用ページを受け取る（スマホがあれば準備は不要）</div></div><div class="fs"><div class="fh"><span>2</span>動画を見る</div><div class="fb fm"><b>管理者</b>見る期間（例：2週間）を決めて職員に伝える</div><div class="fb fe"><b>職員</b>職員用ページで動画を見る（各約5分）。<i class="fstd">標準版</i>は基礎編→場面別編→判断ワーク編の順</div></div><div class="fs"><div class="fh"><span>3</span>確認する</div><div class="fb fm"><b>管理者</b>確認テストを確かめ、研修記録票に記入。まだの職員に声をかける。<i class="fstd">標準版</i>未受講者フォロー票に残す</div><div class="fb fe"><b>職員</b>職員用ページから確認テスト（5問）に答える。受講日・点数が自動で記録されます</div></div><div class="fs"><div class="fh"><span>4</span>話し合う・訓練する<i class="fstd">標準版</i></div><div class="fb fm"><b>管理者</b>集合研修キットで進行する（60分・120分）。訓練キットのシナリオで机上訓練を行う</div><div class="fb fe"><b>職員</b>カード・事例シートで話し合う。訓練で役割カードの役を受け持つ</div></div><div class="fs"><div class="fh"><span>5</span>記録・見直し</div><div class="fb fm"><b>管理者</b>研修記録票・対応表・訓練記録票をそろえる。委員会で指針・BCPを見直し、職員に知らせる</div><div class="fb fe"><b>職員</b>見直した指針・BCPの周知を受ける</div></div></div><p class="floop">↻ 新しく職員を採用したときと、年2回目の研修は、2からくり返します。</p></div></section>

<section class="bg2"><div class="wrap">{label("届くもの","Contents")}<h2 class="t" style="margin-bottom:34px">標準版は、動画を見せて終わりにしない一式です。</h2>
<table class="tbl rv"><thead><tr><th>届くもの</th><th style="text-align:right">内容</th></tr></thead><tbody>
<tr><td>研修動画 12本<span class="sub">4テーマそれぞれに、基礎編（決まりと基本）・場面別編（施設・通所・訪問・ケアマネの場面）・判断ワーク編（「これは当たる？」を考える）</span></td><td class="y">各 約5分</td></tr>
<tr><td>確認テスト<span class="sub">動画ごとに5問とキーワード。全問正解で修了、間違えた問題は動画を見直して解き直し</span></td><td class="y">12枚</td></tr>
<tr><td>集合研修キット<span class="sub">60分・120分の進行ガイド、「当たる？当たらない？」カード（各テーマ8枚）、事例シート、ロールプレイ台本、指針の読み合わせシート</span></td><td class="y">4テーマ分</td></tr>
<tr><td>訓練キット<span class="sub">施設・通所・訪問・居宅介護支援ごとの机上訓練シナリオ（感染症・自然災害）、役割カード、訓練記録票</span></td><td class="y">8本</td></tr>
<tr><td>記録の様式<span class="sub">研修記録票（実施時間・未受講者・理解度の確認の欄つき）、受講報告書、未受講者フォロー票、委員会議事録（周知の欄つき）</span></td><td class="y">4種</td></tr>
<tr><td>御社専用の研修ページ<span class="sub">職員用（テーマごとの動画・確認テスト・資料）と管理者用（資料・ひな形・使い方の動画）の2ページ。アドレスを知っている方だけが開け、検索には出ません</span></td><td class="y">全プラン</td></tr>
<tr><td>管理者専用の使い方動画<span class="sub">届いてから記録を残すまでを、章ごとに見られる動画。準備・職員への配り方・確認テストの確かめ方・記録のそろえ方まで、見ればそのまま進められます</span></td><td class="y">全プラン</td></tr>
<tr><td>管理者マニュアル<span class="sub">サービス別の委員会・研修・訓練の回数、年間計画の例、運営指導の前にそろえておく記録のチェック表</span></td><td class="y">1冊</td></tr>
<tr><td>法定要件の対応表<span class="sub">「必ずやること」と、動画・教材のどこで扱うか、事業所で足すことを1枚に。場面ごとに出典つき</span></td><td class="y">テーマごと</td></tr>
<tr><td>事業所名入り<span class="sub">動画の最後の画面と資料に、貴事業所の名前が入ります</span></td><td class="y">標準</td></tr>
</tbody></table>
<div style="margin-top:30px">{kkbtn()}</div></div></section>

<section><div class="wrap">{label("サービス別の決まり","Rules")}<h2 class="t" style="margin-bottom:20px">施設・居住系は年2回。<br>サービスごとの回数に合わせて使えます。</h2>
<p class="lead" style="margin-bottom:30px">介護保険の運営基準と解釈通知では、テーマとサービスの種類ごとに、研修・委員会・訓練の回数が決められています。</p>
<table class="tbl rv"><thead><tr><th>テーマ</th><th>委員会</th><th>研修</th><th style="text-align:right">訓練</th></tr></thead><tbody>
<tr><td>虐待防止</td><td>定期的に開催</td><td>年1回以上＋新規採用時<span class="sub">施設・居住系は年2回以上</span></td><td class="y">—</td></tr>
<tr><td>身体拘束等の適正化</td><td>3か月に1回以上<span class="sub">施設・居住系・短期入所・小規模多機能など</span></td><td>年2回以上＋新規採用時<span class="sub">訪問・通所・居宅介護支援などは、禁止と記録（令和6年4月〜）</span></td><td class="y">—</td></tr>
<tr><td>感染症の予防とまん延防止</td><td>6か月に1回以上<span class="sub">施設は3か月に1回以上</span></td><td>年1回以上<span class="sub">施設・居住系は年2回以上</span></td><td class="y">年1回以上<span class="sub">施設・居住系は年2回以上</span></td></tr>
<tr><td>業務継続計画（BCP）</td><td>—</td><td>年1回以上<span class="sub">施設・居住系は年2回以上</span></td><td class="y">年1回以上<span class="sub">施設・居住系は年2回以上</span></td></tr>
</tbody></table>
<p class="note">法令の内容は、厚生労働省の基準・通知などの公的資料にもとづき、出典を明記しています。委員会の開催、訓練の実施、指針・計画の事業所に合わせた手直しは、事業所で行っていただく部分です。何をいつすればよいかは、管理者マニュアルと対応表でご案内します。</p>
<div style="margin-top:30px">{kkbtn()}</div></div></section>

<section><div class="wrap">{label("サービス別の早見表","By service")}<h2 class="t" style="margin-bottom:20px">どの研修を、年に何回。<br>施設・サービスごとの一覧です。</h2>
<p class="lead" style="margin-bottom:24px">自分の事業所の行を見れば、テーマごとに何回やればよいかが分かります。赤字は年2回以上のところです。</p>
<p class="frqh">表は横にスクロールできます →</p><div class="frqw"><table class="tbl frq"><thead><tr><th>サービス</th><th>虐待防止</th><th>身体拘束等の適正化</th><th>感染症</th><th>BCP</th></tr></thead><tbody><tr><td class="frqn">特別養護老人ホーム・介護老人保健施設・介護医療院</td><td><b>研修</b> <em>年2回以上</em>＋新規採用時<br><b>委員会</b> 定期的に開催<br><b>訓練</b> —</td><td><b>研修</b> <em>年2回以上</em>＋新規採用時<br><b>委員会</b> 3か月に1回以上<br><b>訓練</b> —</td><td><b>研修</b> <em>年2回以上</em><br><b>委員会</b> おおむね3か月に1回以上<br><b>訓練</b> <em>年2回以上</em></td><td><b>研修</b> <em>年2回以上</em><br><b>委員会</b> —<br><b>訓練</b> <em>年2回以上</em></td></tr><tr><td class="frqn">認知症グループホーム・特定施設（有料老人ホームなど）</td><td><b>研修</b> <em>年2回以上</em>＋新規採用時<br><b>委員会</b> 定期的に開催<br><b>訓練</b> —</td><td><b>研修</b> <em>年2回以上</em>＋新規採用時<br><b>委員会</b> 3か月に1回以上<br><b>訓練</b> —</td><td><b>研修</b> <em>年2回以上</em><br><b>委員会</b> おおむね6か月に1回以上<br><b>訓練</b> <em>年2回以上</em></td><td><b>研修</b> <em>年2回以上</em><br><b>委員会</b> —<br><b>訓練</b> <em>年2回以上</em></td></tr><tr><td class="frqn">訪問介護・通所介護・居宅介護支援など</td><td><b>研修</b> 年1回以上＋新規採用時<br><b>委員会</b> 定期的に開催<br><b>訓練</b> —</td><td>禁止と、やむを得ず行ったときの記録（令和6年4月〜）</td><td><b>研修</b> 年1回以上<br><b>委員会</b> おおむね6か月に1回以上<br><b>訓練</b> 年1回以上</td><td><b>研修</b> 年1回以上<br><b>委員会</b> —<br><b>訓練</b> 年1回以上</td></tr></tbody></table></div><p class="note">出典：介護保険の各サービスの運営基準と、その解釈通知（指定居宅サービス等の基準について〈老企第25号〉など）。短期入所・小規模多機能型居宅介護・看護小規模多機能型居宅介護の身体拘束等の適正化は、施設と同じく委員会3か月に1回以上・研修年2回以上＋新規採用時です。</p></div></section>
<section class="bg2"><div class="wrap">{label("年2回の研修","Twice a year")}<h2 class="t" style="margin-bottom:20px">1回目と2回目で、中身を変えられます。</h2>
<table class="tbl rv"><thead><tr><th>回</th><th>時間</th><th style="text-align:right">進め方</th></tr></thead><tbody>
<tr><td>1回目</td><td>60分</td><td class="y">基礎編・場面別編 → 事例シートで話し合い → カード → 確認テスト・受講報告書</td></tr>
<tr><td>2回目</td><td>120分</td><td class="y">事前に基礎編 → 判断ワーク編を一時停止しながら → ロールプレイ → 指針の読み合わせ → まとめ</td></tr>
<tr><td>新規採用時</td><td>各自</td><td class="y">4テーマの基礎編と確認テスト。未受講者フォロー票で記録</td></tr>
</tbody></table>
<div style="margin-top:30px">{kkbtn()}</div></div></section>

<section><div class="wrap">{label("1人あたりの費用","Per person")}<h2 class="t" style="margin-bottom:20px">職員が多いほど、1人あたりは安くなります。</h2>
<p class="lead" style="margin-bottom:30px">料金は1事業所の買い切りです。職員が何人でも、月額はかかりません。</p>
<table class="tbl rv"><thead><tr><th>職員数</th><th>1人あたり（今だけ{KP_CAMP}円の場合）</th><th style="text-align:right">1人あたり（通常{KP_STD_N}円の場合）</th></tr></thead><tbody>
{kk_per(10)}{kk_per(20)}{kk_per(30)}{kk_per(50)}
</tbody></table>
<p class="note">金額はすべて税別。1円未満は切り捨て。</p>
<div style="margin-top:30px">{kkbtn()}</div></div></section>

<section class="bg2"><div class="wrap">{label("ほかの教材との違い","Compare")}<h2 class="t" style="margin-bottom:34px">動画・話し合い・訓練・記録まで、ひとつに。</h2>
<table class="tbl rv"><thead><tr><th>比べるところ</th><th>スライド・資料の教材</th><th>月額のeラーニング</th><th style="text-align:right">このパック</th></tr></thead><tbody>
<tr><td>講師役</td><td>職員が読み上げる</td><td>不要</td><td class="y">不要（動画）</td></tr>
<tr><td>集合研修・話し合い</td><td>自分で組み立てる</td><td>なし</td><td class="y">60分・120分の進行ガイドとカード</td></tr>
<tr><td>訓練（感染症・BCP）</td><td>別に用意する</td><td>なし</td><td class="y">サービス別の机上訓練シナリオ</td></tr>
<tr><td>理解の確認</td><td>なし</td><td>テストあり</td><td class="y">全問正解で修了＋受講報告書</td></tr>
<tr><td>記録の様式</td><td>一部</td><td>受講履歴</td><td class="y">研修記録票・未受講者フォロー票・議事録</td></tr>
<tr><td>料金</td><td>買い切り</td><td>月額・人数ごと</td><td class="y">1事業所の買い切り</td></tr>
</tbody></table>
<div style="margin-top:30px">{kkbtn()}</div></div></section>

<section><div class="wrap">{label("オーダーメイド","Custom")}<h2 class="t" style="margin-bottom:14px">ご要望に合わせた研修動画も、1本からお作りします。</h2>
<p class="lead">事業所さまのご要望に合わせたオーダーメイドの研修動画も制作しております。1本5分以内で、2,000円（税別）です。ご希望のテーマがございましたら、お気軽にお申し付けください。</p>
<p class="note">法令の内容は、厚生労働省の基準・通知などの公的資料にもとづき、出典を明記しています。</p></div></section>

<section id="order"><div class="wrap">{label("お申し込みフォーム","Order form")}<h2 class="t" style="margin-bottom:14px">このページから、そのままお申し込みいただけます。</h2>
<p class="lead" style="margin-bottom:30px">送信後、当社からご請求書をメールでお送りします。お振込みの確認後、約5営業日で納品します。</p>
<form class="kf rv" id="kform" novalidate>
<div class="kf-g"><label>事業所名<em>必須</em><input name="office" required maxlength="100" placeholder="例：デイサービス ひかり"></label>
<label>法人名<input name="corp" maxlength="100" placeholder="例：株式会社〇〇"></label>
<label>サービスの種類<select name="service"><option value="">選んでください</option><option>介護老人福祉施設（特養）</option><option>介護老人保健施設</option><option>介護医療院</option><option>認知症対応型共同生活介護（グループホーム）</option><option>特定施設（有料老人ホーム等）</option><option>小規模多機能・看護小規模多機能</option><option>短期入所</option><option>通所介護・通所リハビリ・地域密着型通所介護</option><option>訪問介護・訪問入浴・訪問看護</option><option>居宅介護支援</option><option>福祉用具貸与・販売</option><option>その他</option></select></label>
<label>プラン<em>必須</em><select name="plan" required><option value="">選んでください</option><option>標準版（全部入り）今だけ {KP_CAMP}円（税別）</option><option>シンプル版から標準版へ切り替え（差額 {KP_DIFF}円（税別））</option></select></label>
<label>職員数（おおよそ）<input name="staff" maxlength="20" placeholder="例：25名"></label>
<label>ご担当者名<em>必須</em><input name="name" required maxlength="60" placeholder="例：山田 花子"></label>
<label>メールアドレス<em>必須</em><input name="mail" type="email" required maxlength="120" placeholder="例：info@example.jp"></label>
<label>電話番号<input name="tel" type="tel" maxlength="30" placeholder="例：011-000-0000"></label>
<label>請求書の宛名<input name="billto" maxlength="100" placeholder="空欄なら法人名・事業所名で作成します"></label></div>
<label class="kf-w">ご要望・ご質問<textarea name="note" rows="4" maxlength="1000" placeholder="複数の事業所でのお申し込みなど、何でもお書きください"></textarea></label>
<input name="website" class="kf-hp" tabindex="-1" autocomplete="off" aria-hidden="true">
<label class="kf-c"><input type="checkbox" id="kagree" required> <a href="{{{{pre}}}}privacy.html" target="_blank" rel="noopener">個人情報の取り扱い</a>に同意します</label>
<p class="kf-p">介護版 4テーマ・1事業所 <b>標準版（全部入り）{KP_STD_N}円 → {KP_CAMP}円（税別）</b>（{KP_UNTIL}お申し込み分まで）<br>2027年2月からはシンプル版 {KP_BASIC_N}円／標準版 {KP_STD_N}円（税別）です。</p>
<button class="btn arw" type="submit" id="ksend">この内容で申し込む</button>
<p class="kf-m" id="kmsg" role="status"></p>
</form>
<script>(function(){{var f=document.getElementById("kform"),m=document.getElementById("kmsg"),b=document.getElementById("ksend");f.addEventListener("submit",function(e){{e.preventDefault();m.className="kf-m";if(!f.office.value.trim()||!f.name.value.trim()||!/^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/.test(f.mail.value.trim())||!f.plan.value){{m.textContent="プラン・事業所名・ご担当者名・メールアドレスをご入力ください。";m.className="kf-m ng";return;}}if(f.website.value){{f.innerHTML="<p>送信しました。</p>";return;}}if(!document.getElementById("kagree").checked){{m.textContent="個人情報の取り扱いへの同意にチェックをお願いします。";m.className="kf-m ng";return;}}var d=new URLSearchParams(),fd=new FormData(f);fd.set("page",location.href);fd.set("note","【介護版】"+f.plan.value+"\\n"+(fd.get("note")||""));"{KENSHU_ENTRY}".split(",").forEach(function(x){{var k=x.split(":");d.append("entry."+k[1],fd.get(k[0])||"")}});b.disabled=true;b.textContent="送信しています…";fetch("{KENSHU_FORM}",{{method:"POST",mode:"no-cors",body:d}}).then(function(){{try{{if(window.gtag)gtag("event","generate_lead",{{form:"kenshu_kaigo"}})}}catch(x){{}}f.innerHTML='<div class="kf-ok"><b>お申し込みを受け付けました。</b><p>ご入力のメールアドレスに、当社から1営業日以内にご請求書をお送りします。届かない場合は info@kobayashijuku.co.jp または 050-3696-4531 までご連絡ください。</p></div>';}}).catch(function(){{b.disabled=false;b.textContent="この内容で申し込む";m.textContent="送信できませんでした。お手数ですが info@kobayashijuku.co.jp へメールでお申し込みください。";m.className="kf-m ng";}});}});}})();</script>
</div></section>

<section class="bg2"><div class="wrap">
  <div class="sh rv"><div>{label("お申し込みの流れ","Flow")}<h2 class="t">フォーム送信から、約5営業日で。</h2></div></div>
  <div class="steps">
    <div class="st rv"><b>01</b><h3>お申し込み</h3><p>このページのフォームか、メール・お電話でお申し込みください。</p></div>
    <div class="st rv d1"><b>02</b><h3>ご請求書</h3><p>当社からご請求書をメールでお送りします。</p></div>
    <div class="st rv d2"><b>03</b><h3>お振込み</h3><p>銀行振込です。お振込みを確認してから準備に入ります。</p></div>
    <div class="st rv d3"><b>04</b><h3>納品</h3><p>約5営業日で、事業所名入りの動画・テスト・キット・様式をお届けします。</p></div>
  </div>
  <div style="margin-top:34px">{kkbtn()}</div>
</div></section>

<section class="faq"><div class="wrap">{label("よくあるご質問","FAQ")}<h2 class="t" style="margin-bottom:30px">よくあるご質問</h2>
  <details><summary>施設で年2回の研修が必要です。同じ動画で2回目をしてもよいですか。</summary><p>同じ教材を時期を分けて使うことを禁じる国の規定は見当たりません。このパックでは、1回目（60分）と2回目（120分）で使う動画・事例・テストを変えられるようにしているので、別の研修として記録できます。</p></details>
  <details><summary>訪問介護・通所介護・居宅介護支援でも使えますか。</summary><p>使えます。場面別編に訪問・通所・ケアマネジャーの場面が入っています。管理者マニュアルに、サービスごとの研修・委員会・訓練の回数をまとめています。</p></details>
  <details><summary>感染症とBCPの「訓練」も、動画で済みますか。</summary><p>訓練は、動画を見るだけでは行ったことになりません。サービス別の机上訓練シナリオと役割カード・訓練記録票をお付けしているので、それに沿って行い、記録してください。</p></details>
  <details><summary>シンプル版を買ったあとで、標準版にできますか。</summary><p>できます。差額の{KP_DIFF}円（税別）で、場面別編・判断ワーク編の動画8本と、集合研修キット・訓練キット・様式をお届けします。お申し込みフォームで「シンプル版から標準版へ切り替え」をお選びください。</p></details>
  <details><summary>2027年4月の改正には対応していますか。</summary><p>経過措置が終わるものと、令和9年度改定の案を分けてご案内しています。改定の内容が決まりしだい、資料を無料で更新します。</p></details>
</div></section>

<section><div class="wrap"><div class="cta-b rv">
  <div><div class="label" style="color:#F4B48E"><span class="en">Order</span>お申し込み</div>
  <h2 style="margin-top:14px">介護の法定研修の準備と記録を、<br>まとめて終わらせませんか。</h2>
  <p>介護版 4テーマ・1事業所 シンプル版 {KP_BASIC_N}円（税別）／標準版 {KP_STD_N}円（税別）。{KP_UNTIL}お申し込み分までは、全部入りの標準版を{KP_CAMP}円（税別）でお届けします。シンプル版から標準版へは差額 {KP_DIFF}円（税別）で切り替えられます。</p></div>
  <div class="bt"><a class="btn arw" href="#order">お申し込みフォームへ</a><a class="tel" href="mailto:info@kobayashijuku.co.jp?subject=%E4%BB%8B%E8%AD%B7%E3%81%AE%E6%B3%95%E5%AE%9A%E7%A0%94%E4%BF%AE%E5%8B%95%E7%94%BB%E3%83%91%E3%83%83%E3%82%AF">info@kobayashijuku.co.jp<small>メールでもお申し込みいただけます</small></a><a class="tel" href="tel:05036964531">050-3696-4531<small>お電話でのご相談も承ります</small></a></div>
</div></div></section>"""
    write("kenshu/kaigo/index.html", page("kenshu/kaigo/index.html", "介護の法定研修動画パック｜有限会社小林塾",
        f"介護事業所向け。虐待防止・身体拘束等の適正化・感染症・BCPの研修動画（シンプル版4本、標準版は4テーマ×3本の12本、各約5分）と、集合研修キット（60分・120分）・サービス別の訓練シナリオ・記録の様式・管理者マニュアル。1事業所の買い切り。シンプル版{KP_BASIC_N}円（税別）・標準版{KP_STD_N}円（税別）、{KP_UNTIL}お申し込み分までは標準版{KP_CAMP}円（税別）、シンプル版から標準版へは差額{KP_DIFF}円（税別）。", kaigo))

    # ---- 無料ツール集（2026-12-04）：見本画面は誰でも見られる。使うのはLINEで友だち登録→使いたいツールを送ってもらってから ----
    LINE_ID = "@946zxquu"
    def line_msg(t):
        return "https://line.me/R/oaMessage/" + urllib.request.quote(LINE_ID) + "/?" + urllib.request.quote(t)
    # 無料版のWeb版（2026-12-07）：入口の /free/<ID>/ で開く（ログイン→小林塾LINEの合言葉→お一人さま1本）。PCアプリのショート量産工場はLINEのまま
    FREE_WEB_IDS = {"aikensaku","bukken","chukosha","denshichobo","gijiroku","hojinkeiri","hojinshinkoku","hojokin","hoken","kensetsu","kensetsunote","kintai","kojishashin","kuchikomi","kyuyo","mitsumori","oishou","portal","ryoyohi","sakidori","shikinguri","shinkoku","shokyaku","shuppin","souzoku","souzokujunbi","tenokori"}
    def free_url(t, src="hp_tools"):
        m = re.search(r"[?&]app=([a-z0-9]+)", (t.get("pro") or {}).get("url", ""))
        if m and m.group(1) in FREE_WEB_IDS:
            return f"https://app.kobayashijuku.co.jp/free/{m.group(1)}/?src={src}"
        return line_msg(t["name"] + "を使いたい")
    def free_note(t):
        if free_url(t).startswith("https://app."):
            return "無料版は、LINEで小林塾を友だち登録すると、あいさつメッセージに「合言葉」が届きます。「無料版を使いたい」から開いて合言葉を入れると、ブラウザですぐお使いいただけます（いまはお一人さま1本限定です）。"
        return f"無料版は、LINEで友だち登録のあと「{esc(t['name'])}を使いたい」と送っていただくと、使い方とファイルをお送りします（いまはお一人さま1本限定です）。"
    def pro_box(t):
        pr = t["pro"]
        price = ec_card_price() if t["name"] == "EC発送アシスト" else pr["price"]
        return (f'<div class="tl-pro"><p class="tl-pro-h">{esc(pr.get("head") or "有料版なら、申請書づくりまで")}<span>{esc(price)}</span></p><ul>'
                + "".join(f'<li>{esc(x)}</li>' for x in pr["points"]) + '</ul></div>')
    def tslug(t):
        return t["img"].rsplit(".", 1)[0]
    def tool_card(t):
        shot = (f'<a class="tl-shot" href="{{{{pre}}}}tools/{esc(t["img"])}" target="_blank" rel="noopener"><img loading="lazy" src="{{{{pre}}}}tools/{esc(t["img"])}" alt="{esc(t["name"])}の見本画面"><span>見本画面を見る</span></a>'
                if t.get("img") else '<div class="tl-shot none"><span>見本画面は近日掲載</span></div>')
        head = (f'<div class="tl-c rv">{shot}<div class="tl-b"><p class="tl-w">{esc(t.get("who") or t["for"])}</p>' + (f'<p class="tl-paid">{esc(t["paid"])}</p>' if t.get("paid") else '') + f'<div class="tl-h"><i>{ICON.get(t["icon"], ICON["keiri"])}</i><h3>{esc(t["name"])}</h3></div>'
                f'<p>{esc(t["desc"])}</p>' + (f'<a class="tl-vid" data-tool="{esc(t["name"])}" href="{{{{pre}}}}tools/{tslug(t)}/#video">紹介動画を見る</a>' if t.get("video") and t["name"] in TOOL_PAGES else ''))
        want = f'<a class="tl-go" data-tool="{esc(t["name"])}" href="{free_url(t)}" target="_blank" rel="noopener">{LINE_SVG}'
        if t.get("url"):
            return head + f'<a class="tl-go tl-paid-go" href="{esc(t["url"])}" target="_blank" rel="noopener">くわしく見る</a></div></div>'
        more = (f'<a class="tl-more" data-tool="{esc(t["name"])}" href="{{{{pre}}}}tools/{tslug(t)}/">くわしく見る</a>' if t["name"] in TOOL_PAGES else '')
        if t.get("pro"):
            return (head + pro_box(t) + '<div class="tl-btns">' + more + want + '無料版を使いたい</a>'
                    f'<a class="tl-pro-go" data-tool="{esc(t["name"])}" href="{esc(t["pro"]["url"])}" target="_blank" rel="noopener">有料版を申し込む</a></div></div></div>')
        return head + '<div class="tl-btns">' + more + want + 'このツールを使いたい</a></div></div></div>'
    # ---- 一覧の上に「集客の目玉」と「お悩み・業種から選ぶ」を足す（2026-12-06 小林さん承認。一覧はそのまま残す） ----
    tbyname = {t["name"]: t for c in TOOLS for t in c["items"]}
    def tlink(n):
        t = tbyname[n]
        href = t["url"] if t.get("url") else "{{pre}}tools/" + tslug(t) + "/"
        tgt = ' target="_blank" rel="noopener"' if t.get("url") else ""
        return (f'<a class="pk-t" href="{esc(href)}"{tgt} data-tool="{esc(n)}"><b>{esc(n)}</b><span>{esc(t["desc"][:46])}{"…" if len(t["desc"]) > 46 else ""}</span>'
                + ('<em>有料版あり</em>' if t.get("pro") else '') + '</a>')
    NEEDS = [
        ("集客", "お客さんを増やしたい", ["AI検索 表示アップナビ", "口コミ集め・返信ノート", "ショート量産工場", "物件入稿アシスト", "中古車 掲載アシスト", "出品文アシスト", "EC発送アシスト"]),
        ("経理（個人）", "帳簿と確定申告を自分で", ["申告ナビ", "節税・法人化ナビ", "見積書・請求書・領収書メーカー", "電子帳簿保存ノート", "先取り貯金ノート", "ひとり経理"]),
        ("経理（会社）", "決算と法人税を社内で", ["法人ひとり経理", "法人申告ナビ", "見積書・請求書・領収書メーカー", "資金繰りノート", "電子帳簿保存ノート", "議事録メーカー"]),
        ("人を雇う", "シフトと給与を整えたい", ["勤怠・シフトノート", "給与・年末調整ノート", "償却資産・給与支払報告書ノート", "業務ポータル"]),
        ("補助金・許可", "制度と申請の条件を調べたい", ["補助金・助成金セルフチェック", "建設業許可 セルフチェック", "工事台帳・経審ナビ"]),
        ("家族・相続", "保険と相続に備えたい", ["保険の見直しノート", "相続の準備ノート", "相続税申告ナビ（保険の比較つき）", "追証・不足金シミュレーター"]),
    ]
    INDS = [
        ("税理士・司法書士・行政書士", ["議事録メーカー", "相続税申告ナビ（保険の比較つき）", "補助金・助成金セルフチェック", "建設業許可 セルフチェック", "AI検索 表示アップナビ", "電子帳簿保存ノート"]),
        ("歯科医院", ["口コミ集め・返信ノート", "AI検索 表示アップナビ", "ショート量産工場", "勤怠・シフトノート", "給与・年末調整ノート", "資金繰りノート"]),
        ("病院・クリニック・薬局", ["口コミ集め・返信ノート", "AI検索 表示アップナビ", "勤怠・シフトノート", "給与・年末調整ノート", "電子帳簿保存ノート", "補助金・助成金セルフチェック"]),
        ("介護・障害福祉", ["勤怠・シフトノート", "給与・年末調整ノート", "業務ポータル", "補助金・助成金セルフチェック", "資金繰りノート"]),
        ("農業・酪農", ["申告ナビ", "補助金・助成金セルフチェック", "資金繰りノート", "節税・法人化ナビ", "先取り貯金ノート"]),
        ("IT・Web・人材・営業の会社", ["AI検索 表示アップナビ", "ショート量産工場", "見積書・請求書・領収書メーカー", "法人ひとり経理", "業務ポータル"]),
        ("飲食店・小売店", ["口コミ集め・返信ノート", "AI検索 表示アップナビ", "ショート量産工場", "勤怠・シフトノート", "申告ナビ"]),
        ("整骨院・接骨院", ["療養費 入金照合ノート", "口コミ集め・返信ノート", "AI検索 表示アップナビ", "申告ナビ", "勤怠・シフトノート"]),
        ("建設業", ["工事台帳・経審ナビ", "工事写真台帳メーカー", "建設業許可 セルフチェック", "補助金・助成金セルフチェック", "見積書・請求書・領収書メーカー"]),
        ("不動産会社", ["物件入稿アシスト", "AI検索 表示アップナビ", "口コミ集め・返信ノート", "見積書・請求書・領収書メーカー"]),
        ("中古車販売店", ["中古車 掲載アシスト", "AI検索 表示アップナビ", "口コミ集め・返信ノート", "見積書・請求書・領収書メーカー"]),
        ("ネットショップ", ["出品文アシスト", "EC発送アシスト", "ショート量産工場", "AI検索 表示アップナビ", "申告ナビ"]),
        ("小さな会社・個人事業主", ["見積書・請求書・領収書メーカー", "資金繰りノート", "節税・法人化ナビ", "補助金・助成金セルフチェック", "電子帳簿保存ノート"]),
    ]
    chips_n = "".join(f'<button type="button" class="pk-c" data-k="n{i}"><b>{esc(a)}</b><small>{esc(b)}</small></button>' for i, (a, b, _) in enumerate(NEEDS))
    chips_i = "".join(f'<button type="button" class="pk-c pk-i" data-k="i{i}">{esc(a)}</button>' for i, (a, _) in enumerate(INDS))
    panels = "".join(f'<div class="pk-p" id="pk-n{i}"><p class="pk-h">「{esc(a)}」におすすめ</p><div class="pk-g">' + "".join(tlink(n) for n in ns) + '</div></div>' for i, (a, _, ns) in enumerate(NEEDS))
    panels += "".join(f'<div class="pk-p" id="pk-i{i}"><p class="pk-h">{esc(a)}におすすめ</p><div class="pk-g">' + "".join(tlink(n) for n in ns) + '</div></div>' for i, (a, ns) in enumerate(INDS))
    ai = tbyname["AI検索 表示アップナビ"]
    published_count = sum(1 for t in tbyname.values() if (t.get("pro") or {}).get("url"))
    rounded_count = (published_count + 5) // 10 * 10
    feature = f"""<section style="padding-bottom:0"><div class="wrap"><div class="tfe rv">
<div class="tfe-b"><span class="tfe-tag">注目の集客ツール</span><h2>ChatGPTやGoogleのAIに<br>「おすすめの◯◯は？」と聞かれたとき、<br><span>御社の名前は出ますか？</span></h2>
<p>AIで探して決めるお客さまが増えています。<b>AI検索 表示アップナビ</b>は、AIに紹介されるための材料がそろっているかを調べ、直す順番を一覧にします。</p>
<div class="tfe-btns"><a class="tl-more" href="{{{{pre}}}}tools/{tslug(ai)}/">くわしく見る</a><a class="tl-go" data-tool="AI検索 表示アップナビ" href="{free_url(ai, "hp_tools_feature")}" target="_blank" rel="noopener">{LINE_SVG}無料版を使いたい</a><a class="tl-pro-go" data-tool="AI検索 表示アップナビ" href="{esc(ai["pro"]["url"].replace("src=hp_tools", "src=hp_tools_feature"))}" target="_blank" rel="noopener">有料版を申し込む</a></div></div>
<a class="tfe-s" href="{{{{pre}}}}tools/{tslug(ai)}/"><img loading="lazy" src="{{{{pre}}}}tools/{esc(ai["img"])}" alt="AI検索 表示アップナビの画面"></a></div></div></section>
<section style="padding-top:18px;padding-bottom:0"><div class="wrap"><div class="tap rv"><div class="tap-l"><span class="tap-tag">全部入りパス</span>
<h2>小林塾の有料版を1本ずつ全部そろえると<span class="nw">年約50万円（税別）</span>。全部入りパスなら<b class="nw">年98,000円（税別）</b></h2>
<p>経理・申告・給与・補助金・集客まで、公開中の有料版約{rounded_count}本がすべて使えます。これから増える有料版も追加料金なしで入ります。ご契約1つで、本人を含め3人まで使えます。</p>
<p>有料版の公開後、{ec_pass_note()}上位プランは差額、追加パックは別料金です。</p>
<div class="tap-btns"><a class="tl-pro-go" data-tool="全部入りパス" href="https://app.kobayashijuku.co.jp/?src=hp_allpass" target="_blank" rel="noopener">全部入りパスを申し込む</a></div></div>
<div class="tap-r"><div class="tap-row"><b>1本ずつそろえた場合</b><s>年約50万円（税別）</s></div><div class="tap-row tap-hi"><b>全部入りパス</b><strong>年98,000円（税別）</strong></div><small>年払いのみ。税込107,800円。</small></div></div></div></section>
<section style="padding-bottom:10px"><div class="wrap"><div class="pk rv"><h2 class="pk-tt">お悩みから選ぶ</h2><div class="pk-row">{chips_n}</div>
<h2 class="pk-tt" style="margin-top:22px">業種から選ぶ</h2><div class="pk-row">{chips_i}</div>{panels}
<p class="pk-all">すべてのツールは、この下の一覧からご覧いただけます。</p></div></div></section>
<section style="padding-top:10px;padding-bottom:10px"><div class="wrap"><div class="tjm rv"><span class="tjm-tag">導入のご相談受付中</span>
<h2>無料ツールで作ったデータを、AIが自動で処理。<br><span>社長は、確認するだけ。</span></h2>
<p><b>AI事務局</b>は、この無料ツール集のソフトを使って、AIが毎日の事務を自動で進めるサービスです。AIが処理した結果が「確認箱」に並び、社長は見て承認するだけで事務が進みます。</p>
<ul><li>メールで届いた請求書・領収書の添付を読み取り、帳簿（法人ひとり経理・申告ナビ）に入れる候補を作る</li><li>給与を振り込む前に、先月との差を点検し、気になる人だけを知らせる</li><li>入金が遅れている相手への確認文や、口コミへの返信案を下書きする</li><li>算定基礎届・年末調整・償却資産など、届出の期限と準備を知らせる</li></ul>
<p style="margin-top:14px">御社の規程や業務の流れをAIが読める形に整えるところから、私たちが一緒に作ります。導入198,000円＋月額29,800円（税別）から。AI社長塾を受講した会社は、受講料を導入費から差し引きます。</p>
<div class="tjm-btns"><a class="tl-more" href="{{{{pre}}}}jimukyoku/">くわしく見る（動画・料金）</a><a class="tl-go" data-tool="AI事務局" href="{line_msg("AI事務局の導入を相談したい")}" target="_blank" rel="noopener">{LINE_SVG}LINEで相談する</a></div></div></div></section>"""
    nt = sum(len(c["items"]) for c in TOOLS)
    cats = "".join(f'<section class="{"bg2" if i % 2 else ""}"><div class="wrap"><h2 class="t tl-cat">{esc(c["cat"])}<small>{len(c["items"])}本</small></h2><div class="tl-g">' + "".join(tool_card(t) for t in c["items"]) + '</div></div></section>' for i, c in enumerate(TOOLS))
    tools = f"""
<div class="ph"><div class="wrap"><div class="crumb"><a href="../index.html">トップ</a> ／ 無料ツール集</div>{label("無料でお使いいただけます","Free tools")}
<h1>経理も、集客も、書類づくりも。<br>約30本の無料ツール集</h1>
<p>集客・経理・申告・給与・建設業・補助金・保険・相続まで。有料ソフトと同じ水準を目指して作った、当社の業務ツールです。見本画面はどなたでもご覧いただけます。</p>
<div class="tl-how rv"><div><b>1</b>LINEで「小林塾」を友だち登録</div><div><b>2</b>あいさつメッセージで「合言葉」が届く</div><div><b>3</b>「無料版を使いたい」から開いて、合言葉を入れるとすぐ使えます</div></div>
<p class="tl-limit rv">いまはお好きな<b>1本</b>をお選びください（<b>お一人さま1本限定</b>）</p>
<div class="cta" style="margin-top:26px"><a class="btn lnb" href="{LINE_URL}" target="_blank" rel="noopener">{LINE_SVG}LINEで友だち登録する</a><span style="font-size:13px;opacity:.85">各ツールの「無料版を使いたい」から、ブラウザですぐ開けます（インストール不要）</span></div>
<span class="en">Tools</span></div></div>
{feature}
{cats}
<section><div class="wrap"><h2 class="t tl-cat">研修動画<small>見本のみ</small></h2>
<div class="split"><div class="rv"><p>障害福祉事業所向けの法定研修（虐待防止・身体拘束等の適正化・感染症・BCP）の動画です。ここでは見本（約60秒）だけご覧いただけます。本編は有料（標準版4,900円（税別）・2027年1月31日お申し込み分まで）です。</p><a class="more" href="{{{{pre}}}}kenshu/">研修動画パックのくわしい内容</a><p style="margin-top:14px">介護事業所（特養・老健・グループホーム・通所・訪問・居宅介護支援など）向けの「介護の法定研修動画パック」もございます。</p><a class="more" href="{{{{pre}}}}kenshu/kaigo/">介護の法定研修動画パックのくわしい内容</a></div>
<div class="rv d1" style="max-width:300px"><button class="vd" data-id="aIK2_FNcEIM"><div class="th"><img loading="lazy" src="https://i.ytimg.com/vi/aIK2_FNcEIM/oardefault.jpg" alt="虐待防止研修の見本"><span class="tg">見本・約60秒</span><span class="pl"></span></div><div class="tt">虐待防止研修（見本）</div></button></div></div>
</div></section>
<section class="bg2"><div class="wrap"><div class="cta-b rv">
  <div><div class="label" style="color:#F4B48E"><span class="en">LINE</span>ご利用の申し込み</div>
  <h2 style="margin-top:14px">使いたいツールがあったら、<br>LINEで教えてください。</h2>
  <p>友だち登録のあと、使いたいツールの名前を送ってください（いまはお一人さま1本限定です）。使い方とあわせてご案内します。「どれが合うか分からない」というご相談も歓迎です。</p></div>
  <div class="bt"><a class="btn lnb" href="{LINE_URL}" target="_blank" rel="noopener">{LINE_SVG}LINEで友だち登録する</a><a class="tel" href="https://kobayashijuku.co.jp/">有限会社小林塾<small>kobayashijuku.co.jp</small></a></div>
</div>
<p class="note" style="margin-top:22px">各ツールは、ご本人が作業するための補助ツールです。税金・法律などの個別の判断は、専門家・行政機関にご確認ください。</p></div></section>
<div class="tl-m" id="tlm"><div class="tl-mb"><button class="tl-x" type="button" aria-label="閉じる">×</button><h3>スマホのLINEで読み取ってください</h3>
<img src="line-qr.png" alt="小林塾のLINE友だち登録QRコード"><p>友だち登録のあと、<br><b id="tlmt">「ツール名を使いたい」</b><br>と送ってください。使い方とファイルをお送りします。<br><small>（いまはお一人さま1本限定です）</small></p><p style="font-size:12px;color:var(--mute)">LINE ID：@946zxquu</p></div></div>
<script>(function(){{function ev(n,p){{try{{if(window.gtag)gtag("event",n,Object.assign({{transport_type:"beacon"}},p||{{}}))}}catch(e){{}}}}
document.querySelectorAll("a.tl-go").forEach(function(a){{a.addEventListener("click",function(){{var t=a.getAttribute("data-tool")||(a.closest(".tl-c")&&a.closest(".tl-c").querySelector("h3").textContent)||"";ev(a.classList.contains("tl-paid-go")?"tool_paid_click":"tool_want_click",{{tool:t}});}});}});
document.querySelectorAll("a.tl-pro-go").forEach(function(a){{a.addEventListener("click",function(){{ev("tool_pro_click",{{tool:a.getAttribute("data-tool")||""}});}});}});
document.querySelectorAll("a.tl-more").forEach(function(a){{a.addEventListener("click",function(){{ev("tool_detail_click",{{tool:a.getAttribute("data-tool")||""}});}});}});
document.querySelectorAll("a.tl-shot").forEach(function(a){{a.addEventListener("click",function(){{var c=a.closest(".tl-c");ev("tool_sample_view",{{tool:c?c.querySelector("h3").textContent:""}});}});}});
document.querySelectorAll('a[href*="line.me/R/ti/p/"]').forEach(function(a){{a.addEventListener("click",function(){{ev("tools_line_add_click");}});}});
}})();</script>
<script>(function(){{var cs=document.querySelectorAll(".pk-c");cs.forEach(function(c){{c.addEventListener("click",function(){{var k=c.getAttribute("data-k"),p=document.getElementById("pk-"+k),was=c.classList.contains("on");cs.forEach(function(x){{x.classList.remove("on")}});document.querySelectorAll(".pk-p").forEach(function(x){{x.classList.remove("on")}});if(!was){{c.classList.add("on");p.classList.add("on");try{{if(window.gtag)gtag("event","tool_pick",{{pick:c.textContent.trim().slice(0,30)}})}}catch(e){{}}}}}});}});
document.querySelectorAll("a.pk-t").forEach(function(a){{a.addEventListener("click",function(){{try{{if(window.gtag)gtag("event","tool_detail_click",{{tool:a.getAttribute("data-tool")||"",from:"pick"}})}}catch(e){{}}}});}});}})();</script>
<script>(function(){{var sp=/iPhone|iPad|iPod|Android/i.test(navigator.userAgent),m=document.getElementById("tlm");if(sp||!m)return;
function show(t){{document.getElementById("tlmt").textContent=t?"「"+t+"を使いたい」":"「使いたいツールの名前」";m.classList.add("on");}}
document.querySelectorAll('a[href*="line.me/R/"]').forEach(function(a){{a.addEventListener("click",function(e){{e.preventDefault();show(a.getAttribute("data-tool"));}});}});
m.addEventListener("click",function(e){{if(e.target===m||e.target.className==="tl-x")m.classList.remove("on");}});}})();</script>"""
    tstyle = """<style>
.tl-how{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-top:28px;max-width:760px}.tl-how div{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18);border-radius:12px;padding:14px 16px;font-size:14px;line-height:1.6}.tl-how b{display:block;color:#F4B48E;font-size:20px}
.tl-cat{display:flex;align-items:baseline;gap:12px;margin-bottom:26px}.tl-cat small{font-size:14px;color:var(--mute);font-weight:500}
.tl-g{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:20px}
.tl-c{background:#fff;border:1px solid var(--line);border-radius:var(--radius);overflow:hidden;display:flex;flex-direction:column}
.tl-shot{display:block;position:relative;aspect-ratio:16/10;background:var(--bg2);overflow:hidden;text-decoration:none}.tl-shot img{width:100%;height:100%;object-fit:cover;object-position:top}.tl-shot span{position:absolute;right:10px;bottom:10px;background:rgba(18,28,48,.82);color:#fff;font-size:12px;padding:4px 10px;border-radius:999px}.tl-shot.none{display:grid;place-items:center;aspect-ratio:16/4}.tl-shot.none span{position:static;background:none;color:var(--mute)}
.tl-b{padding:18px 20px 20px;display:flex;flex-direction:column;flex:1}.tl-h{display:flex;align-items:center;gap:10px}.tl-h i{width:34px;height:34px;flex:none;border-radius:9px;background:var(--accent2);display:grid;place-items:center}.tl-h svg{width:20px;height:20px;fill:none;stroke:var(--accent);stroke-width:1.7}.tl-h h3{margin:0;font-size:17px;line-height:1.4}
.tl-w{display:inline-block;align-self:flex-start;font-size:12px;font-weight:700;color:var(--accent);background:var(--accent2);border-radius:999px;padding:3px 10px;margin:0 0 10px!important}.tl-b p{font-size:14px;line-height:1.75;color:var(--ink2);margin:0 0 14px}
.tl-go{margin-top:auto;display:inline-flex;align-items:center;gap:8px;align-self:flex-start;font-size:14px;font-weight:700;color:#06C755;text-decoration:none;border:1.5px solid #06C755;border-radius:999px;padding:7px 16px}.tl-go svg{width:18px;height:18px}.tl-paid-go{color:#fff;background:var(--accent);border-color:var(--accent)}.tl-pro{background:#F6F2EC;border:1px solid #EADFD2;border-radius:12px;padding:12px 14px;margin:0 0 14px}.tl-pro .tl-pro-h{font-size:14px!important;font-weight:700;color:#121C30!important;margin:0 0 6px!important;display:flex;flex-wrap:wrap;gap:6px;align-items:baseline}.tl-pro-h span{font-size:12px;font-weight:700;color:var(--accent)}.tl-pro ul{margin:0;padding-left:1.2em}.tl-pro li{font-size:13px;line-height:1.65;color:var(--ink2)}.tl-btns{margin-top:auto;display:flex;flex-wrap:wrap;gap:8px}.tl-btns .tl-go{margin-top:0}.tl-pro-go{display:inline-flex;align-items:center;font-size:14px;font-weight:700;color:#fff;background:var(--accent);border:1.5px solid var(--accent);border-radius:999px;padding:7px 16px;text-decoration:none}.tl-more{display:inline-flex;align-items:center;font-size:14px;font-weight:700;color:#121C30;background:#fff;border:1.5px solid #121C30;border-radius:999px;padding:7px 16px;text-decoration:none}.tl-more:after{content:\"→\";margin-left:6px}.tl-vid{display:inline-flex;align-items:center;gap:6px;align-self:flex-start;font-size:13px;font-weight:700;color:var(--accent);text-decoration:none;margin:-4px 0 14px}.tl-vid:before{content:"\\25B6";display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:50%;background:var(--accent);color:#fff;font-size:9px;padding-left:2px;box-sizing:border-box}.tl-vid:hover{text-decoration:underline}.tl-paid{display:inline-block;align-self:flex-start;font-size:12px;font-weight:700;color:#fff;background:#121C30;border-radius:999px;padding:3px 10px;margin:0 0 10px!important}
.tfe{display:grid;grid-template-columns:1.15fr 1fr;gap:36px;align-items:center;background:linear-gradient(120deg,#16233B 0%,#0D1626 60%,#2A1A12 100%);color:#fff;border-radius:24px;padding:44px 48px}.tfe h2{font-size:clamp(20px,2.1vw,27px);line-height:1.5;margin:12px 0 14px}.tfe h2 span{color:#F4B48E}.tfe p{font-size:15px;line-height:1.9;opacity:.92;margin:0}.tfe-tag{display:inline-block;font-size:12px;font-weight:700;background:#F4B48E;color:#121C30;border-radius:999px;padding:4px 12px}.tfe-btns{display:flex;flex-wrap:wrap;gap:10px;margin-top:22px;align-items:center}.tfe-btns a{margin:0!important;align-self:center!important;height:44px;box-sizing:border-box;padding:0 20px!important;display:inline-flex;align-items:center;font-size:15px!important;opacity:1!important}.tfe-btns .tl-more{background:#fff!important;color:#121C30!important;border-color:#fff!important}.tfe-btns .tl-go{background:#06C755!important;color:#fff!important;border-color:#06C755!important}.tfe-btns .tl-go svg{fill:#fff}.tfe-btns .tl-pro-go{color:#fff!important}.tfe-s{display:block;border-radius:14px;overflow:hidden;box-shadow:0 16px 40px rgba(0,0,0,.4)}.tfe-s img{display:block;width:100%}
.pk{background:#fff;border:1px solid var(--line);border-radius:20px;padding:28px 30px}.pk-tt{font-size:18px;margin:0 0 12px}.pk-row{display:flex;flex-wrap:wrap;gap:8px}.pk-c{cursor:pointer;border:1.5px solid var(--line);background:#fff;border-radius:12px;padding:8px 14px;font-size:14px;font-weight:700;color:#121C30;text-align:left;font-family:inherit;line-height:1.4}.pk-c small{display:block;font-weight:500;font-size:12px;color:var(--mute)}.pk-c:hover{border-color:var(--accent)}.pk-c.on{border-color:var(--accent);background:var(--accent2)}.pk-i{border-radius:999px;padding:7px 16px}
.pk-p{display:none;margin-top:20px;padding-top:18px;border-top:1px dashed var(--line)}.pk-p.on{display:block}.pk-h{font-weight:700;margin:0 0 10px!important;color:var(--accent)}.pk-g{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px}.pk-t{display:block;border:1px solid var(--line);border-radius:12px;padding:12px 14px;text-decoration:none;color:#121C30;background:#FAFAF8}.pk-t:hover{border-color:var(--accent)}.pk-t b{display:block;font-size:15px}.pk-t span{display:block;font-size:12px;color:var(--ink2);line-height:1.6;margin-top:4px}.pk-t em{display:inline-block;font-style:normal;font-size:11px;font-weight:700;color:#fff;background:var(--accent);border-radius:999px;padding:1px 8px;margin-top:6px}.pk-all{font-size:13px;color:var(--mute);margin:18px 0 0!important}
.tap{display:grid;grid-template-columns:1.3fr 1fr;gap:30px;align-items:center;background:#fff;border:2px solid #121C30;border-radius:24px;padding:36px 44px}.tap-tag{display:inline-block;font-size:12px;font-weight:700;background:#C2562A;color:#fff;border-radius:999px;padding:4px 12px}.tap h2{font-size:clamp(19px,2vw,25px);line-height:1.55;margin:12px 0 12px}.tap h2 span{color:#C2562A}.tap p{font-size:15px;line-height:1.9;margin:0}.tap-btns{margin-top:18px}.tap-btns a{display:inline-flex;align-items:center;height:46px;padding:0 22px!important;font-size:15px!important;margin:0!important;background:#121C30!important;color:#fff!important;border-color:#121C30!important}.tap-r{background:#F6F2EC;border-radius:18px;padding:22px 24px}.tap-row{display:flex;justify-content:space-between;align-items:baseline;gap:10px;padding:10px 0;border-bottom:1px solid #E4DCD0;font-size:15px}.tap-row s{color:#7A7368}.tap-hi strong{font-size:20px;color:#C2562A}.tap-save{margin-top:12px;font-weight:700;font-size:16px;color:#121C30}.tap-r small{display:block;margin-top:6px;color:#7A7368;font-size:12px}
.tjm{border:2px dashed #C9A27A;background:#FFF8F1;border-radius:24px;padding:36px 44px}.tjm-tag{display:inline-block;font-size:12px;font-weight:700;background:#121C30;color:#fff;border-radius:999px;padding:4px 12px}.tjm h2{font-size:clamp(20px,2.1vw,26px);line-height:1.5;margin:12px 0 12px}.tjm h2 span{color:#C2562A}.tjm p{font-size:15px;line-height:1.9;margin:0 0 10px}.tjm ul{margin:6px 0 0;padding-left:1.3em;font-size:15px;line-height:1.9}.tjm-btns{margin-top:18px;display:flex;flex-wrap:wrap;gap:10px;align-items:center}.tjm-btns a.tl-more{background:#fff!important;color:#121C30!important;border:1.5px solid #121C30!important}.tjm-btns a{display:inline-flex;align-items:center;height:44px;padding:0 20px!important;background:#06C755!important;color:#fff!important;border-color:#06C755!important;font-size:15px!important;margin:0!important}.tjm-btns a svg{fill:#fff}
@media(max-width:900px){.tap{grid-template-columns:1fr;padding:26px 20px}.tap-row{flex-direction:column;align-items:flex-start;gap:2px}.tap-row s,.tap-row strong{white-space:nowrap}.tfe{grid-template-columns:1fr;padding:30px 24px}.pk{padding:22px 18px}.tjm{padding:26px 20px}}
@media(max-width:700px){.tl-how{grid-template-columns:1fr}}
.tl-limit{display:inline-block;margin:16px 0 0!important;background:#F4B48E;color:#121C30!important;opacity:1!important;font-weight:700;font-size:15px;border-radius:999px;padding:8px 18px}.tl-limit b{font-size:17px;color:#121C30!important}
.tl-m{display:none;position:fixed;inset:0;background:rgba(18,28,48,.55);z-index:999;align-items:center;justify-content:center;padding:16px}.tl-m.on{display:flex}
.tl-mb{background:#fff;border-radius:16px;max-width:380px;width:100%;padding:26px 24px;text-align:center;position:relative}.tl-mb img{width:200px;height:200px;margin:8px auto 10px;display:block}
.tl-mb h3{font-size:18px;margin:0 0 6px}.tl-mb p{font-size:14px;line-height:1.7;margin:0 0 8px;color:var(--ink2)}.tl-mb b{color:#06C755}.tl-x{position:absolute;right:12px;top:8px;border:0;background:none;font-size:26px;cursor:pointer;color:#888}
</style>
"""
    write("tools/index.html", page("tools/", "無料ツール集（約30本）｜有限会社小林塾",
        "集客・経理・申告・給与・建設業・補助金・保険・相続の無料ツール集。見本画面はどなたでも見られます。ご利用はLINEの友だち登録から。", tools, "tools/", extra_head=tstyle))


    # ---- ツールごとの「くわしく見る」ページ（2026-12-06 小林さん指示：各ソフトのメリット・使い方のイメージが分かり、欲しくなる説明） ----
    dstyle = tstyle + """<style>
.td-hero{display:grid;grid-template-columns:1.05fr 1fr;gap:48px;align-items:center}.td-hero h1{font-size:clamp(26px,3.4vw,40px);line-height:1.45;margin:14px 0 18px}.td-hero p.lead{font-size:16px;line-height:1.9;opacity:.92;margin:0}
.td-who{display:inline-block;font-size:13px;font-weight:700;background:#F4B48E;color:#121C30;border-radius:999px;padding:4px 14px}
.td-shot{border-radius:16px;overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,.35);background:#fff}.td-shot img{display:block;width:100%}
.td-cta{display:flex;flex-wrap:wrap;gap:10px;margin-top:26px}.td-cta a{font-size:15px;padding:12px 22px}
.td-pain{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}.td-pain div{background:#fff;border:1px solid var(--line);border-radius:14px;padding:20px 20px 20px 52px;position:relative;line-height:1.75;font-size:15px}.td-pain div:before{content:"？";position:absolute;left:16px;top:16px;width:26px;height:26px;border-radius:50%;background:var(--accent2);color:var(--accent);font-weight:700;display:grid;place-items:center;font-size:14px}
.td-ans{margin-top:22px;font-size:17px;font-weight:700;text-align:center}.td-ans b{color:var(--accent)}
.td-feat{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:18px}.td-feat div{background:#fff;border:1px solid var(--line);border-radius:14px;padding:22px}.td-feat h3{font-size:17px;margin:0 0 8px;display:flex;gap:10px;align-items:center}.td-feat h3 i{font-style:normal;width:28px;height:28px;flex:none;border-radius:8px;background:var(--accent);color:#fff;display:grid;place-items:center;font-size:14px}.td-feat p{margin:0;font-size:14px;line-height:1.8;color:var(--ink2)}
.td-step{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;counter-reset:s}.td-step div{background:#fff;border:1px solid var(--line);border-radius:14px;padding:20px;font-size:15px;line-height:1.7;position:relative}.td-step div:before{counter-increment:s;content:"STEP " counter(s);display:block;font-family:"Cormorant Garamond",serif;font-style:italic;color:var(--accent);font-size:20px;margin-bottom:6px}
.td-tb{width:100%;border-collapse:separate;border-spacing:0;background:#fff;border:1px solid var(--line);border-radius:14px;overflow:hidden;font-size:15px}.td-tb th,.td-tb td{padding:14px 16px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top;line-height:1.7}.td-tb thead th{background:#121C30;color:#fff}.td-tb thead th.pro{background:var(--accent)}.td-tb tr:last-child td{border-bottom:0}.td-tb td.c{text-align:center;font-weight:700;color:var(--accent);white-space:nowrap}.td-tb td.m{text-align:center;color:var(--mute)}
.td-mk{background:#F6F2EC;border:1px solid #EADFD2;border-radius:14px;padding:22px 24px;font-size:15px;line-height:1.85}.td-mk b{color:var(--accent)}
.td-vid{position:relative;max-width:880px;margin:0 auto;aspect-ratio:16/9;border-radius:16px;overflow:hidden;background:#000;box-shadow:0 10px 30px rgba(0,0,0,.15)}.td-vid iframe{position:absolute;inset:0;width:100%;height:100%;border:0}
.td-note{font-size:12px;color:var(--mute);margin-top:18px;line-height:1.7}
.td-nav{display:flex;flex-wrap:wrap;gap:8px}.td-nav a{font-size:13px;border:1px solid var(--line);border-radius:999px;padding:6px 14px;text-decoration:none;color:var(--ink2);background:#fff}
@media(max-width:900px){.td-hero{grid-template-columns:1fr}.td-pain{grid-template-columns:1fr}}
</style>"""
    all_tools = [t for c in TOOLS for t in c["items"] if t["name"] in TOOL_PAGES]
    for c in TOOLS:
        for t in c["items"]:
            pg = TOOL_PAGES.get(t["name"])
            if not pg:
                continue
            slug = tslug(t)
            pro = t.get("pro")
            want_url = free_url(t, "hp_tool_" + slug)
            def ctas(dark=True):
                s = f'<a class="btn lnb tl-go" data-tool="{esc(t["name"])}" href="{want_url}" target="_blank" rel="noopener">{LINE_SVG}{"無料版を使いたい" if pro else "このツールを使いたい（無料）"}</a>'
                if pro:
                    s += f'<a class="btn arw tl-pro-go" data-tool="{esc(t["name"])}" href="{esc(pro["url"].replace("src=hp_tools", "src=hp_tool_" + slug))}" target="_blank" rel="noopener">有料版を申し込む</a>'
                return f'<div class="td-cta">{s}</div>'
            feats = "".join(f'<div class="rv"><h3><i>{i+1}</i>{esc(f["t"])}</h3><p>{esc(f["d"])}</p></div>' for i, f in enumerate(pg["features"]))
            steps = "".join(f'<div class="rv">{esc(s)}</div>' for s in pg["steps"])
            pains = "".join(f'<div class="rv">{esc(p)}</div>' for p in pg["pains"])
            faq = "".join(f'<details><summary>{esc(q["q"])}</summary><p>{esc(q["a"])}</p></details>' for q in pg["faq"])
            if t["name"] == "EC発送アシスト":
                plan = ec_pricing_section()
            elif pro:
                rows = "".join(f'<tr><td>{esc(f["t"])}</td><td class="c">○</td><td class="c">○</td></tr>' for f in pg["features"])
                rows += "".join(f'<tr><td>{esc(x)}</td><td class="m">―</td><td class="c">○</td></tr>' for x in pro["points"] if "無料版のすべて" not in x)
                rows += f'<tr><td>料金</td><td class="c">無料</td><td class="c">{esc(pro["price"])}</td></tr>'
                plan_price = f'　<span style="white-space:nowrap">{esc(pro["price"])}</span>' if slug == "kyuyo" else ""
                plan = (f'<section class="bg2"><div class="wrap">{label("無料版と有料版","Plans")}<h2 class="t" style="margin:12px 0 10px">まずは無料版で。手間を減らしたくなったら有料版へ。</h2>'
                        f'<p style="margin:0 0 22px;color:var(--ink2)">{esc(pro.get("head") or "")}{plan_price}。PCとスマホで同じデータを使え、ご自身のGoogleドライブに保存されます。<b>ご契約1つで、ご本人を含め3人まで</b>（社員の方など）同じ料金でお使いいただけます。</p>'
                        f'<div style="overflow-x:auto"><table class="td-tb"><thead><tr><th>できること</th><th>無料版</th><th class="pro">有料版</th></tr></thead><tbody>{rows}</tbody></table></div>'
                        f'{ctas()}<p class="td-note">{free_note(t)}有料版はブラウザで使え、お申し込み後すぐにご利用いただけます。</p></div></section>')
            else:
                plan = (f'<section class="bg2"><div class="wrap">{label("ご利用の方法","How to start")}<h2 class="t" style="margin:12px 0 10px">無料でお使いいただけます。</h2>'
                        f'<p style="margin:0;color:var(--ink2)">{free_note(t)}AI機能つきの有料版も準備しています。</p>{ctas()}</div></section>')
            market = (f'<section><div class="wrap">{label("費用の目安","Price")}<h2 class="t" style="margin:12px 0 18px">同じ種類のソフト・サービスとくらべて</h2>'
                      f'<div class="td-mk rv">{esc(pg["market"])}<br><b>{esc(t["name"])}は、' + (f'無料版から始められ、有料版でも{esc(pro["price"])}です。' if pro else '無料でお使いいただけます。') +
                      '</b>当社の業務で実際に使うことを前提に、市販の有料ソフトと同じ水準の使いやすさを目指して作っています。</div></div></section>') if pg.get("market") else ""
            vid = (f'<section id="video" style="padding-bottom:0;scroll-margin-top:80px"><div class="wrap">{label("紹介動画","Video")}<h2 class="t" style="margin:12px 0 18px">{esc(t["name"])}が、動画でわかります</h2>'
                   f'<div class="td-vid rv"><iframe referrerpolicy="strict-origin-when-cross-origin" src="https://www.youtube-nocookie.com/embed/{esc(t["video"])}?rel=0" title="{esc(t["name"])}の紹介動画" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div></div></section>') if t.get("video") else ""
            others = "".join(f'<a href="../{tslug(o)}/">{esc(o["name"])}</a>' for o in all_tools if o["name"] != t["name"] and any(o in cc["items"] and t in cc["items"] for cc in TOOLS))
            body = f"""
<div class="ph"><div class="wrap"><div class="crumb"><a href="../../index.html">トップ</a> ／ <a href="../">無料ツール集</a> ／ {esc(t["name"])}</div>
<div class="td-hero"><div><span class="td-who">{esc(t.get("who") or t["for"])}</span><h1>{esc(pg["catch"])}</h1><p class="lead">{esc(pg["sub"])}</p>{ctas()}</div>
<div class="td-shot rv"><img src="../{esc(t["img"])}" alt="{esc(t["name"])}の画面"></div></div><span class="en">{esc(t["name"])}</span></div></div>
{vid}<section><div class="wrap">{label("こんなお悩みはありませんか","Problems")}<div class="td-pain" style="margin-top:22px">{pains}</div>
<p class="td-ans rv">その手間、<b>{esc(t["name"])}</b>で減らせます。</p></div></section>
<section class="bg2"><div class="wrap">{label("できること","Features")}<h2 class="t" style="margin:12px 0 22px">{esc(t["name"])}でできること</h2><div class="td-feat">{feats}</div></div></section>
<section><div class="wrap">{label("使い方のイメージ","How it works")}<h2 class="t" style="margin:12px 0 22px">使い方は、この流れだけ</h2><div class="td-step">{steps}</div>
<div class="td-shot rv" style="max-width:760px;margin:30px auto 0;box-shadow:0 10px 30px rgba(0,0,0,.12)"><img loading="lazy" src="../{esc(t["img"])}" alt="{esc(t["name"])}の見本画面"></div></div></section>
{plan}
{market}
<section class="bg2"><div class="wrap">{label("よくあるご質問","FAQ")}<div class="faq" style="margin-top:12px">{faq}</div></div></section>
<section><div class="wrap"><div class="cta-b rv">
  <div><div class="label" style="color:#F4B48E"><span class="en">Start</span>はじめる</div>
  <h2 style="margin-top:14px">{esc(t["name"])}を、<br>今日から使ってみませんか。</h2>
  <p>まずは無料版で、使い心地を確かめてください。「自分の会社に合うか分からない」というご相談も、LINEで歓迎です。</p></div>
  <div class="bt">{ctas().replace('class="td-cta"', 'class="td-cta" style="margin-top:0;flex-direction:column;align-items:stretch"')}</div>
</div>
<h3 style="font-size:16px;margin:40px 0 12px">同じ分野のほかのツール</h3><div class="td-nav">{others}<a href="../">無料ツール集の一覧へ</a></div>
<p class="td-note">本ツールは、ご本人が作業するための補助ツールです。税金・法律などの個別の判断は、専門家・行政機関にご確認ください。費用の目安は2026年12月に各社の公開情報を当社で確認したもので、変わることがあります。</p></div></section>
<div class="tl-m" id="tlm"><div class="tl-mb"><button class="tl-x" type="button" aria-label="閉じる">×</button><h3>スマホのLINEで読み取ってください</h3>
<img src="../line-qr.png" alt="小林塾のLINE友だち登録QRコード"><p>友だち登録のあと、<br><b id="tlmt">「ツール名を使いたい」</b><br>と送ってください。使い方とファイルをお送りします。<br><small>（いまはお一人さま1本限定です）</small></p><p style="font-size:12px;color:var(--mute)">LINE ID：@946zxquu</p></div></div>
<script>(function(){{function ev(n,p){{try{{if(window.gtag)gtag("event",n,Object.assign({{transport_type:"beacon"}},p||{{}}))}}catch(e){{}}}}
document.querySelectorAll("a.tl-go").forEach(function(a){{a.addEventListener("click",function(){{ev("tool_want_click",{{tool:a.getAttribute("data-tool")||"",from:"detail"}});}});}});
document.querySelectorAll("a.tl-pro-go").forEach(function(a){{a.addEventListener("click",function(){{ev("tool_pro_click",{{tool:a.getAttribute("data-tool")||"",from:"detail"}});}});}});
var sp=/iPhone|iPad|iPod|Android/i.test(navigator.userAgent),m=document.getElementById("tlm");if(sp||!m)return;
document.querySelectorAll('a.tl-go[href*="line.me/R/"]').forEach(function(a){{a.addEventListener("click",function(e){{e.preventDefault();document.getElementById("tlmt").textContent="「"+a.getAttribute("data-tool")+"を使いたい」";m.classList.add("on");}});}});
m.addEventListener("click",function(e){{if(e.target===m||e.target.className==="tl-x")m.classList.remove("on");}});}})();</script>"""
            extra_head = dstyle
            if slug == "kyuyo":
                extra_head += '<style>@media(max-width:600px){.td-tb{table-layout:fixed;font-size:14px}.td-tb th,.td-tb td{padding:11px 7px;overflow-wrap:anywhere}.td-tb th:nth-child(n+2){width:19%;text-align:center;white-space:nowrap}}</style>'
            if t["name"] == "EC発送アシスト":
                extra_head += '<link rel="stylesheet" href="../../assets/ec-pricing.css">'
            write(f"tools/{slug}/index.html", page(f"tools/{slug}/index.html", f"{t['name']}｜{pg['catch'][:30]}｜有限会社小林塾",
                  pg["sub"][:110], body, "tools/", extra_head=extra_head))

    # ---- 配信停止の確認ページ（2026-12-04）：メール・フォームの短いリンクの行き先。上＝無料ツール集、下＝配信停止 ----
    write("stop/index.html", stop_page("kj", "有限会社小林塾", "../tools/?src=stop"))

    # ---- 個人情報・404 ----
    privacy = """<div class="ph"><div class="wrap"><div class="crumb"><a href="index.html">トップ</a> ／ 個人情報の取り扱い</div><h1>個人情報の取り扱い</h1><span class="en">Privacy</span></div></div>
<section><div class="wrap prose" style="max-width:860px">
<p>有限会社小林塾（以下「当社」）は、お客さまの個人情報を次のとおり取り扱います。</p>
<h2>1. 取得する情報</h2><p>お問い合わせ・お申し込みの際にいただく会社名、お名前、電話番号、メールアドレス、ご相談内容などです。</p>
<h2>2. 利用の目的</h2><ul><li>お問い合わせへの回答、お見積り・ご提案のご連絡</li><li>ご依頼いただいたサービスの提供、ご請求・お支払いの確認</li><li>サービスの改善、新しいサービスのご案内</li></ul>
<h2>3. 第三者への提供</h2><p>法令に基づく場合を除き、ご本人の同意なく第三者に提供しません。サービス提供のために業務を委託する場合は、委託先を適切に管理します。</p>
<h2>4. アクセス解析</h2><p>当サイトでは、利用状況を把握するためにGoogleアナリティクスを使う場合があります。Cookieを使って匿名の情報を集めており、個人を特定するものではありません。Cookieはブラウザの設定で無効にできます。</p>
<h2>5. 開示・訂正・削除</h2><p>ご本人から個人情報の開示・訂正・削除のご依頼があった場合は、ご本人であることを確認のうえ対応します。</p>
<h2 id="business-tools">6. 小林塾 ビジネスツール（有料版）でのGoogleアカウント情報の取り扱い</h2>
<p>有料版は、お客さまがGoogleアカウントでログインした場合に限り、次の情報を扱います。</p>
<ul><li><b>ログインに使う情報：</b>Googleアカウントの名前・メールアドレス・アカウントID。ご本人の確認と、ご契約（お支払い状況）の確認だけに使います。</li>
<li><b>Googleドライブ（drive.file）：</b>有料版がお客さまのGoogleドライブに作成したファイルと、お客さまが選んだファイルだけを読み書きします。入力した内容をお客さまご自身のドライブに保存し、PCとスマホで同じデータを使うためです。ほかのファイルを見ることはありません。</li></ul>
<p>入力した内容は、お客さまのブラウザとお客さまご自身のGoogleドライブにだけ保存され、当社のサーバーには保存しません。AI機能を使った場合に限り、その処理に必要な内容だけを、当社のサーバーを通してAI（Anthropic社のClaude）へ送ります。補助金セルフチェックの「AIで下書きを書く」では会社情報・数字・見積・メモを、申告ナビの「写真・PDFからAIで読み取る」では選んだ領収書・請求書・通帳の画像やPDFを、「AIで科目の候補を付ける」では取引の日付・金額・摘要を送ります。法人ひとり経理の「写真・PDFからAIで読み取る」では選んだ領収書・請求書の画像やPDFを、「AIで科目の候補を付ける」では取引の日付・金額・摘要を、「AIで月次のまとめを書く」ではその月の集計の数字を送ります。法人申告ナビの「前期の決算書・申告書をAIで読み取る」では選んだ前期の書類のPDFや画像を、「AIで申告前の点検をする」では計算済みの決算・申告の数字（会社名・住所・口座番号・取引先名は含みません）を送ります。建設業許可セルフチェックの「書類をAIで読み取る」では選んだ書類のPDFや画像を、「AIで次にやることを書く」では診断の結果（要件ごとの判定と足りない点）を送ります。相続税申告ナビの「書類をAIで読み取る」では選んだ書類のPDFや画像を、「AIで下書きを書く」では財産の種類・金額・所在の地名・金融機関名と相続人の続柄（氏名・生年月日・番地・口座番号は含みません）を送ります。資金繰りノートの「返済予定表をAIで読み取る」では選んだ返済予定表のPDFや画像を、「AIで説明資料を書く」では月ごとの資金繰りの数字と借入の残高・返済額（会社名・口座名は含みません）を送ります。AI検索 表示アップナビ・口コミ集め・返信ノート・物件入稿アシスト・中古車 掲載アシスト・出品文アシストでは、読み取りに選んだ資料・写真と欄の名前、下書きに必要な診断結果・口コミ本文・物件や車両や商品の情報を送ります（電話番号・メールアドレス・投稿者名・所有者の氏名と住所は送る前に取り除きます）。議事録メーカー・見積書・請求書・領収書メーカー・電子帳簿保存ノート・ショート量産工場・節税・法人化ナビでは、読み取りに選んだメモ・写真・PDFと欄の名前、下書きに必要な入力内容・試算結果を送ります（議事録の人名は番号に置き換え、会社名・住所は送る前に取り除きます。見積書の読み取りでは、人名・電話番号・メールアドレスを送る前に伏せます）。第3弾の11本では、読み取りに選んだ書類・写真と欄の名前、下書きに必要な計算結果やメモを送ります。マイナンバー・氏名・住所・生年月日・口座番号・証券番号・被保険者番号・患者の氏名は読み取らず、送る前に伏せたり取り除いたりします。送った内容は当社のサーバーには残さず、Googleアカウントの情報はAIへ送りません。Googleから受け取った情報を広告に使うこと、販売すること、第三者に渡すことはありません。当社によるGoogle APIから受け取った情報の利用と他のアプリへの移転は、<a href="https://developers.google.com/terms/api-services-user-data-policy" target="_blank" rel="noopener">Google API サービスのユーザーデータに関するポリシー</a>（限定使用の要件を含む）に従います。</p>
<p>アクセスの許可は、Googleアカウントの「セキュリティ」→「サードパーティのアプリとサービス」からいつでも取り消せます。</p>
<h2 id="kenshu">7. 法定研修動画パックの受講記録（職員の皆さまの情報）の取り扱い</h2>
<p>当社は、法定研修動画パックをご利用の事業所さまから、職員の皆さまの受講記録をお預かりします。事業所さまから個人データの取扱いの委託を受ける立場として、次のとおり取り扱います。</p>
<ul>
<li><strong>お預かりする情報：</strong>職員の皆さまのお名前（職員名簿）、確認テストの回答・点数・キーワード・回答日時、管理者の方のメールアドレスです。住所・電話番号・生年月日などはお預かりしません。</li>
<li><strong>利用の目的：</strong>事業所さまの法定研修の受講状況を記録し、事業所さまにご確認いただくためだけに使います。当社の営業や広告、ほかの商品のご案内には使いません。</li>
<li><strong>管理の方法：</strong>当社が契約するGoogle Workspace（Googleドライブ・Googleフォーム・Googleスプレッドシート）で管理します。受講記録シートを開けるのは、事業所さまが指定した管理者の方と、当社の代表 小林 弘毅だけです。職員の皆さまに配る研修ページには、受講記録シートのリンクを載せません。</li>
<li><strong>受講記録シートを開く方の登録：</strong>受講記録シートは、当社に登録されたGoogleアカウントでなければ開けません。最初は、研修パックをお申し込みいただいたときのメールアドレスを登録しています。シートを見る管理者の方が増えたとき・替わったときは、その方のメールアドレス（Googleアカウント）を当社にお知らせください。登録を外したい方がいるときも、同じようにお知らせください。</li>
<li><strong>第三者への提供：</strong>法令に基づく場合を除き、お預かりした情報を第三者に提供しません。</li>
<li><strong>保管期間と削除：</strong>事業所さまが研修パックをご利用のあいだ保管します。ご依頼があったとき、またはご利用を終えるときは、受講記録シートを事業所さまにお渡ししたうえで、当社の保管分を削除します。当社がシートを開けない形をご希望の場合は、確認テストと受講記録シートを事業所さまのGoogleドライブに移します。</li>
<li><strong>漏えいなどが起きたとき：</strong>万一、お預かりした情報の漏えい・紛失などが起きた場合、またはそのおそれがある場合は、すみやかに事業所さまにご連絡し、原因の調査と再発防止に努めます。</li>
</ul>
<h2>8. お問い合わせ窓口</h2><p>有限会社小林塾　info@kobayashijuku.co.jp　050-3696-4531</p>
</div></section>"""
    write("privacy.html", page("privacy.html", "個人情報の取り扱い｜有限会社小林塾", "有限会社小林塾の個人情報の取り扱いについて。", privacy))

    # ---- ビジネスツール利用規約・特定商取引法に基づく表記（2026-12-05） ----
    terms = f"""<div class="ph"><div class="wrap"><div class="crumb"><a href="index.html">トップ</a> ／ ビジネスツール利用規約</div><h1>小林塾 ビジネスツール 利用規約</h1><span class="en">Terms</span></div></div>
<section><div class="wrap prose" style="max-width:860px">
<p>この規約は、有限会社小林塾（以下「当社」）が提供する「小林塾 ビジネスツール」の有料版（以下「本サービス」）の利用条件を定めるものです。お申し込みの時点で、この規約に同意したものとします。</p>
<h2>1. 本サービスの内容</h2><p>本サービスは、補助金セルフチェック・申告ナビ・法人ひとり経理・法人申告ナビ・建設業許可セルフチェック・相続税申告ナビ・資金繰りノート・AI検索 表示アップナビ・口コミ集め・返信ノート・物件入稿アシスト・中古車 掲載アシスト・出品文アシスト・議事録メーカー・見積書・請求書・領収書メーカー・電子帳簿保存ノート・ショート量産工場・節税・法人化ナビ・給与・年末調整ノート・償却資産・給与支払報告書ノート・工事台帳・経審ナビ・療養費 入金照合ノート・勤怠・シフトノート・業務ポータル・工事写真台帳メーカー・先取り貯金ノート・保険の見直しノート・相続の準備ノート・追証・不足金シミュレーターなど当社のソフトの有料版を、ブラウザで利用できるサービスです。Googleアカウントでログインすると、入力した内容をお客さまご自身のGoogleドライブに保存し、PCとスマホで同じデータを使えます。AI機能の内容と、ご契約の1年ごとの回数は次のとおりです。回数を超えた後も、ご自身での入力はそのままご利用いただけます。</p>
<ul><li><b>補助金セルフチェック</b>：「AIで下書きを書く」で、お客さまが入力した内容をもとにAIが事業計画書の下書きを作ります（1年30回まで）。</li><li><b>申告ナビ</b>：「写真・PDFからAIで読み取る」で、領収書・請求書・通帳の写真やPDFからAIが取引の候補を作ります（1年300枚まで）。「AIで科目の候補を付ける」で、取り込んだCSVの取引にAIが科目・税率・事業か私用かの候補を付けます（1年200回まで）。</li><li><b>法人ひとり経理</b>：「写真・PDFからAIで読み取る」で、領収書・請求書の写真やPDFからAIが仕訳の候補を作ります（1年600枚まで）。「AIで科目の候補を付ける」で、取り込んだCSVの取引にAIが科目・税率の候補を付けます（1年400回まで）。「AIで月次のまとめを書く」で、その月の数字からAIが社長向けのまとめを書きます（1年24回まで）。</li><li><b>法人申告ナビ</b>：「前期の決算書・申告書をAIで読み取る」で、前期の書類のPDFや写真からAIが引き継ぐ数字の候補を作ります（1年30回まで）。「AIで申告前の点検をする」で、計算済みの数字からAIが確認したほうがよい点を挙げます（1年20回まで）。</li><li><b>建設業許可セルフチェック</b>：「書類をAIで読み取る」で、契約書・決算書・資格証などの写真やPDFからAIが入力の候補を作ります（1年60回まで）。「AIで次にやることを書く」で、診断結果から足りない要件ごとにそろえる書類と窓口で聞くことの下書きを作ります（1年30回まで）。</li><li><b>相続税申告ナビ</b>：「書類をAIで読み取る」で、通帳・残高証明・固定資産税の書類などの写真やPDFからAIが財産一覧の候補を作ります（1年60回まで）。「AIで下書きを書く」で、財産目録の説明と遺産分割協議書の下書きを作ります（合わせて1年40回まで）。</li><li><b>資金繰りノート</b>：「返済予定表をAIで読み取る」で、返済予定表の写真やPDFからAIが元金・利息の予定の候補を作ります（1年30回まで）。「AIで説明資料を書く」で、資金繰り表の数字から銀行向けの説明資料の下書きを作ります（1年24回まで）。</li><li><b>AI検索 表示アップナビ</b>：診断結果から、ホームページの紹介文・よくある質問・Googleのお店情報の直し文の下書きを作ります（1年60回まで）。</li><li><b>口コミ集め・返信ノート</b>：口コミ1件ごとに返信文の下書きを作ります（1年600回まで、月払いは1か月50回まで）。</li><li><b>物件入稿アシスト・中古車 掲載アシスト</b>：資料の写真やPDFから掲載欄の候補を作り（1年300回まで、月払いは1か月25回まで）、掲載先ごとの紹介文・原稿の下書きを作ります（1年600回まで、月払いは1か月50回まで）。</li><li><b>出品文アシスト</b>：商品写真から商品欄の候補を作り（1年600回まで）、モールごとの商品名・説明文の下書きを作ります（1年1,200回まで）。</li><li><b>議事録メーカー</b>：会議メモから議事録の欄の候補を作り（1年30回まで）、議事録と就任承諾書の本文の下書きを作ります（1年30回まで）。</li><li><b>見積書・請求書・領収書メーカー</b>：話した内容・メモ・前の見積書の写真やPDFから明細の候補を作り（1年120回まで）、未入金の相手への入金確認の文の下書きを作ります（1年24回まで）。</li><li><b>電子帳簿保存ノート</b>：領収書・請求書などの写真やPDFから登録欄の候補を作ります（1年600回まで）。</li><li><b>ショート量産工場</b>：テーマからショート動画の台本とテロップの下書きを作ります（1年120回まで）。</li><li><b>節税・法人化ナビ</b>：ソフトの試算結果から、打ち手ごとの説明の下書きを作ります（1年30回まで）。</li><li><b>給与・年末調整ノート</b>：年末調整の書類と、算定基礎届のための給与CSV・賃金台帳の写真やPDFから欄の候補を作り（合わせて1年300回まで）、従業員向けの案内文の下書きを作ります（1年24回まで）。</li><li><b>償却資産・給与支払報告書ノート</b>：固定資産台帳・請求書から資産の欄の候補を作り（1年120回まで）、申告前に確かめる点の下書きを作ります（1年20回まで）。</li><li><b>工事台帳・経審ナビ</b>：注文書・契約書・請求書から工事台帳の欄の候補を作り（1年120回まで）、決算変更届の文章欄と経審の打ち手の説明の下書きを作ります（1年24回まで）。</li><li><b>療養費 入金照合ノート</b>：支給決定の明細から入金と明細の候補を作り（1年120回まで、月払いは1か月10回まで）、ずれの説明と問い合わせ文の下書きを作ります（1年60回まで、月払いは1か月5回まで）。</li><li><b>勤怠・シフトノート</b>：タイムカードの写真から勤怠の候補を作り（1年120回まで、月払いは1か月10回まで）、シフト表の案を作ります（1年48回まで、月払いは1か月4回まで）。</li><li><b>業務ポータル</b>：メモや写真から日報の欄の候補を作り（1年120回まで）、お知らせの文や日報のまとめの下書きを作ります（1年120回まで）。</li><li><b>工事写真台帳メーカー</b>：工事写真から工種・説明・黒板の文字の候補を作ります（1年600回まで）。</li><li><b>先取り貯金ノート</b>：計算結果から見直しの提案の下書きを作ります（1年12回まで）。</li><li><b>保険の見直しノート</b>：保険証券から契約の欄の候補を作り（1年30回まで）、保障の重なりなどの説明の下書きを作ります（1年12回まで）。</li><li><b>相続の準備ノート</b>：通帳・残高証明などから財産の欄の候補を作り（1年30回まで）、家族への手紙と財産の説明の下書きを作ります（1年12回まで）。</li><li><b>追証・不足金シミュレーター</b>：試算結果の読み方と打ち手ごとの意味の下書きを作ります（1年24回まで）。</li></ul><p>本サービスは、ソフトごとのご契約、または全部入りパス（すべての有料版をまとめたご契約）です。</p>
<h2>2. 料金とお支払い</h2><ul><li>料金はソフトごとの年額で、補助金セルフチェック・申告ナビ・建設業許可セルフチェック・資金繰りノート・議事録メーカー・見積書・請求書・領収書メーカー・電子帳簿保存ノート・ショート量産工場・勤怠・シフトノート・工事写真台帳メーカーはそれぞれ年額9,800円（税別）、税込10,780円、法人ひとり経理・法人申告ナビ・相続税申告ナビ・口コミ集め・返信ノート・節税・法人化ナビ・給与・年末調整ノート・償却資産・給与支払報告書ノート・業務ポータルはそれぞれ年額19,800円（税別）、税込21,780円です。AI検索 表示アップナビ・物件入稿アシスト・中古車 掲載アシスト・出品文アシスト・工事台帳・経審ナビ・療養費 入金照合ノートはそれぞれ年額29,800円（税別）、税込32,780円です。先取り貯金ノート・保険の見直しノート・相続の準備ノート・追証・不足金シミュレーターはそれぞれ年額2,980円（税別）、税込3,278円です。口コミ集め・返信ノートは月額1,980円（税別）、税込2,178円、物件入稿アシスト・中古車 掲載アシストは月額2,980円（税別）、税込3,278円、勤怠・シフトノートは月額980円（税別）、税込1,078円、療養費 入金照合ノートは月額2,980円（税別）、税込3,278円の月払いもあります。</li><li>全部入りパスは年額98,000円（税別）、税込107,800円の年払いのみで、公開中のすべての有料版を利用できます。ご契約期間中に新しく公開する有料版も、追加料金なしで利用できます。EC発送アシストの有料版公開後の対象は次のとおりです。{ec_pass_note()}上位プランは差額、追加パックは別料金です。AI機能の回数は、ソフトごとに1.に定める1年の回数です。単品をご契約中のお客さまが全部入りパスを申し込む場合は、ご契約中の単品の残り期間分（直近にお支払いいただいた額を、残りの日数の割合で計算した額）を全部入りパスの初回のお支払いから差し引きます。全部入りパスのご利用期間は、お申し込みの日から1年です。お支払いが済んだ時点で、差し引いた単品のご契約は終了します。</li><li>お支払いはクレジットカードで、決済はStripe（ストライプ）を通じて行います。</li><li>お申し込みの時に初回の年額をお支払いいただき、以後は1年ごとに自動で更新します。</li></ul>
<h2>3. 解約</h2><p>入口の画面の「契約の確認・解約」（お客さま用の管理画面）から、いつでも解約できます。解約すると次回の更新日以降の請求は止まり、お支払い済みの期間の終わりまでご利用いただけます。お支払い済みの年額の返金はいたしません。</p>
<h2>4. アカウント</h2><p>本サービスは、お申し込みいただいたご本人（または契約者の会社）でご利用ください。ご契約者は、入口の画面「一緒に使う人」で、ご契約者ご本人のアカウントを含め合計3アカウントまで（追加できるのは2アカウントまで。社員・ご家族の方、ご本人の別のGoogleアカウントのどちらでも）登録でき、追加の料金なしで同じソフトをご利用いただけます。登録した方のデータは、それぞれのGoogleアカウントのGoogleドライブに保存され、AIの回数はご契約の枠を共同で使います。登録した方のご利用についても、ご契約者が本規約に従って責任を負います。ログイン情報の管理はお客さまご自身で行ってください。</p>
<h2>5. データの保存</h2><p>入力した内容は、お客さまのブラウザとお客さまご自身のGoogleドライブに保存され、当社のサーバーには保存しません。AI機能で送った内容（入力内容・領収書などの画像やPDF・取引の明細）も、当社のサーバーには残しません。大切なデータは「入力JSONを保存」などで控えをお取りください。</p>
<h2>6. 禁止事項</h2><ul><li>本サービスの複製・転売・第三者への貸与</li><li>本サービスの運営を妨げる行為</li><li>法令または公序良俗に反する行為</li></ul>
<h2>7. 内容の確認について</h2><p>本サービスが示す補助額・要件・締切・税額や、AIが作った下書き・読み取り結果・科目の候補は目安です。お客さまご自身で確認・修正してからご利用ください。申請の前に、最新の公募要領・公式ページで内容をご確認ください。</p>
<h2>8. 損害賠償の上限</h2><p>本サービスが正しく動かない、データが壊れたなど、本サービスに関して当社またはお客さまが相手方に損害を与えた場合、相手方に請求できる損害賠償の額は、損害の理由や請求の種類を問わず、その損害が生じたソフトについてお客さまが当社に支払った料金（直近1年分の年額）を上限とします。この上限は、当社とお客さまのどちらにも同じように適用します。ただし、故意または重大な過失による損害は、この限りではありません。</p>
<h2>9. サービスの変更・停止</h2><p>当社は、内容の改善のため、本サービスを変更することがあります。保守や障害などやむを得ない場合は、一時的に停止することがあります。</p>
<h2>10. 規約の変更</h2><p>この規約を変更する場合は、このページでお知らせします。変更後に本サービスを利用した場合、変更に同意したものとします。</p>
<h2>11. 個人情報</h2><p>個人情報とGoogleアカウント情報の取り扱いは、<a href="privacy.html#business-tools">個人情報の取り扱い</a>のとおりです。</p>
<h2>12. 準拠法・管轄</h2><p>この規約は日本法に従います。本サービスに関して争いが生じた場合は、札幌地方裁判所を第一審の専属的合意管轄裁判所とします。</p>
<p style="color:var(--mute);font-size:14px">制定日：2026年12月5日　改定日：2026年12月8日（一緒に使う人を合計3アカウントまでに、全部入りパスへの切り替え）</p>
</div></section>"""
    write("terms.html", page("terms.html", "小林塾 ビジネスツール 利用規約｜有限会社小林塾", "小林塾 ビジネスツール（有料版）の利用規約。料金・お支払い・解約について。", terms))
    tk_rows = [("販売事業者","有限会社小林塾"),("代表者","代表　小林 弘毅"),("所在地","〒062-0932 北海道札幌市豊平区平岸2条5丁目2番19号（平岸オフィス）"),("電話番号","050-3696-4531（受付　平日10:00〜16:00）"),("メールアドレス","info@kobayashijuku.co.jp"),
      ("販売価格",f"小林塾 ビジネスツール 有料版（ソフトごとのご契約）<br>補助金セルフチェック 有料版　年額9,800円（税別）／税込10,780円<br>申告ナビ 有料版　年額9,800円（税別）／税込10,780円<br>法人ひとり経理 有料版　年額19,800円（税別）／税込21,780円<br>法人申告ナビ 有料版　年額19,800円（税別）／税込21,780円<br>建設業許可セルフチェック 有料版　年額9,800円（税別）／税込10,780円<br>相続税申告ナビ 有料版　年額19,800円（税別）／税込21,780円<br>資金繰りノート 有料版　年額9,800円（税別）／税込10,780円<br>AI検索 表示アップナビ 有料版　年額29,800円（税別）／税込32,780円<br>口コミ集め・返信ノート 有料版　年額19,800円（税別）／税込21,780円、月額1,980円（税別）／税込2,178円<br>物件入稿アシスト 有料版　年額29,800円（税別）／税込32,780円、月額2,980円（税別）／税込3,278円<br>中古車 掲載アシスト 有料版　年額29,800円（税別）／税込32,780円、月額2,980円（税別）／税込3,278円<br>出品文アシスト 有料版　年額29,800円（税別）／税込32,780円<br>議事録メーカー 有料版　年額9,800円（税別）／税込10,780円<br>見積書・請求書・領収書メーカー 有料版　年額9,800円（税別）／税込10,780円<br>電子帳簿保存ノート 有料版　年額9,800円（税別）／税込10,780円<br>ショート量産工場 有料版　年額9,800円（税別）／税込10,780円<br>節税・法人化ナビ 有料版　年額19,800円（税別）／税込21,780円<br>給与・年末調整ノート 有料版　年額19,800円（税別）／税込21,780円<br>償却資産・給与支払報告書ノート 有料版　年額19,800円（税別）／税込21,780円<br>工事台帳・経審ナビ 有料版　年額29,800円（税別）／税込32,780円<br>療養費 入金照合ノート 有料版　年額29,800円（税別）／税込32,780円、月額2,980円（税別）／税込3,278円<br>勤怠・シフトノート 有料版　年額9,800円（税別）／税込10,780円、月額980円（税別）／税込1,078円<br>業務ポータル 有料版　年額19,800円（税別）／税込21,780円<br>工事写真台帳メーカー 有料版　年額9,800円（税別）／税込10,780円<br>先取り貯金ノート 有料版　年額2,980円（税別）／税込3,278円<br>保険の見直しノート 有料版　年額2,980円（税別）／税込3,278円<br>相続の準備ノート 有料版　年額2,980円（税別）／税込3,278円<br>追証・不足金シミュレーター 有料版　年額2,980円（税別）／税込3,278円<br>全部入りパス（公開中のすべての有料版）　年額98,000円（税別）／税込107,800円<br>有料版の公開後、{ec_pass_note()}上位プランは差額、追加パックは別料金です。<br>ご利用には別途インターネット接続の通信料がかかります。"),
      ("お支払い方法","クレジットカード（Stripe）"),("お支払いの時期","お申し込みの時に初回の年額を、以後1年ごとの更新日に年額をお支払いいただきます。"),
      ("提供の時期","お申し込みの手続きが終わり次第、すぐにご利用いただけます。"),
      ("解約・返金","解約はいつでもでき、次回更新日以降の請求が止まります。サービスの性質上、お支払い済みの年額の返金はいたしません。"),
      ("動作環境","Google Chrome・Microsoft Edge・Safariの最新版（PC・スマートフォン）")]
    tk = """<div class="ph"><div class="wrap"><div class="crumb"><a href="index.html">トップ</a> ／ 特定商取引法に基づく表記</div><h1>特定商取引法に基づく表記</h1><span class="en">Legal</span></div></div>
<section><div class="wrap prose" style="max-width:860px"><table style="width:100%;border-collapse:collapse">""" + "".join(f'<tr><th style="text-align:left;vertical-align:top;padding:12px 16px 12px 0;border-bottom:1px solid #E4E6EB;width:30%;white-space:nowrap">{a}</th><td style="padding:12px 0;border-bottom:1px solid #E4E6EB">{b}</td></tr>' for a,b in tk_rows) + """</table></div></section>"""
    write("tokushoho.html", page("tokushoho.html", "特定商取引法に基づく表記｜有限会社小林塾", "有限会社小林塾 特定商取引法に基づく表記。", tk))
    nf = """<section style="padding:200px 0 140px;text-align:center"><div class="wrap"><div class="en" style="font-size:96px;color:var(--accent);line-height:1">404</div><h1 class="serif" style="margin:20px 0">ページが見つかりませんでした。</h1><p style="color:var(--mute)">移動または削除された可能性があります。</p><a class="btn arw" href="/" style="margin-top:20px">トップへ戻る</a></div></section>"""
    nfp = page("404.html", "ページが見つかりません｜有限会社小林塾", "", nf, light=True)
    write("404.html", re.sub(r'(href|src)="(?!https?:|mailto:|tel:|#|/)', r'\1="/', nfp))

    # ---- サイトマップ ----
    urls = ["", "services.html", "works.html", "price.html", "company.html", "contact.html", "news.html", "column/index.html", "privacy.html", "terms.html", "tokushoho.html", "kiyaku.html", "kiyaku-shachojuku.html", "kiyaku-kenshu.html", "kiyaku-douga.html", "kiyaku-homepage.html", "kiyaku-free.html", "kiyaku-kojin.html", "kenshu/", "kenshu/kaigo/", "shachojuku/", "tools/", "jimukyoku/"] + [f"tools/{t['img'].rsplit('.', 1)[0]}/" for c in TOOLS for t in c["items"] if t["name"] in TOOL_PAGES] + [f"column/{p['slug']}.html" for p in posts]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"  <url><loc>{BASE}{u}</loc></url>\n" for u in urls) + "</urlset>\n"
    open(D("sitemap.xml"), "w", encoding="utf-8").write(sm)
    open(D("robots.txt"), "w", encoding="utf-8").write(f"User-agent: *\nAllow: /\nDisallow: /kenshu/p/\nDisallow: /kenshu/t/\nDisallow: /preview-0166e15a5153f4bbda7474078b/\nSitemap: {BASE}sitemap.xml\n")

def stop_page(n, company, tools_url):
    """配信停止の確認ページ（小林塾・ラサール共通の形）。?k=停止キー&s=署名 を受け取り、
    「配信を停止する」を押したときだけ受付（Apps Script）へ n・k・s をそのまま渡す。自動で開かれただけでは止まらない。"""
    return f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>配信停止の確認｜{company}</title>{ga_tag() if n == "kj" else ""}
<style>body{{margin:0;font-family:"Noto Sans JP","Hiragino Sans","Yu Gothic",sans-serif;background:#F6F4EF;color:#121C30;line-height:1.8}}
.b{{max-width:460px;margin:48px auto;padding:0 18px}}.c{{background:#fff;border:1px solid #E4E6EB;border-radius:16px;padding:28px 24px}}
.co{{font-size:13px;color:#6B7485;margin:0}}h1{{font-size:20px;margin:4px 0 6px}}.k{{font-size:14px;color:#6B7485;margin:0 0 22px;word-break:break-all}}
.o{{display:block;text-decoration:none;border-radius:12px;padding:16px 18px;margin-bottom:12px;color:inherit;border:1.5px solid #E4E6EB;background:#fff;width:100%;box-sizing:border-box;text-align:left;font:inherit;cursor:pointer}}
.o b{{display:block;font-size:16px}}.o span{{font-size:13px;color:#6B7485}}.o1{{border-color:#D2582E;background:#FDF3EC}}.o1 b{{color:#D2582E}}
.n{{font-size:12px;color:#6B7485;margin:14px 0 0}}.e{{display:none;color:#A32D2D;font-size:14px}}</style></head><body>
<div class="b"><div class="c"><p class="co">{company}</p><h1>どちらにしますか？</h1><p class="k" id="k"></p>
<a class="o o1" href="{tools_url}" onclick="try{{if(window.gtag)gtag('event','stop_choose_tools',{{transport_type:'beacon'}})}}catch(e){{}}"><b>① 無料のツール集を見る</b><span>集客・経理・申告・給与・補助金・保険・相続など約30本。見本画面をご覧いただけます</span></a>
<button class="o" id="stop" type="button"><b>② 今後のご案内を停止する</b><span>押すと配信停止の受付が完了します</span></button>
<p class="e" id="e">リンクが正しくありません。お手数ですが、このメールに「配信停止」とご返信ください。</p>
<p class="n">配信停止は②を1回押すだけで完了します。</p></div></div>
<script>(function(){{var q=new URLSearchParams(location.search),k=q.get("k")||"",s=q.get("s")||"";
if(!k||!/^[0-9a-f]{{10}}$/.test(s)){{document.getElementById("e").style.display="block";document.getElementById("stop").style.display="none";return;}}
document.getElementById("k").textContent="対象："+k;
document.getElementById("stop").onclick=function(){{try{{if(window.gtag)gtag("event","stop_choose_stop",{{transport_type:"beacon"}})}}catch(e){{}}location.href="{STOP_GAS}?n={n}&k="+encodeURIComponent(k).replace(/%40/g,"@")+"&s="+s;}};}})();</script>
</body></html>"""

def write(rel, s):
    p = D(rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    _publish_page(p, s)

# Preserve the published design while continuing to refresh the original feeds.
def _publish_page(path, new_html):
    from pathlib import Path
    import re
    path = Path(path)
    if not path.is_file():
        path.write_text(new_html, encoding="utf-8")
        return
    live = path.read_text(encoding="utf-8")
    if 'name="site-edition"' not in live:
        path.write_text(new_html, encoding="utf-8")
        return
    # Only tag the parts that are updated from news and column data.
    def blocks(s, tag, cls):
        for m in re.finditer('<'+tag+r'\s+class="'+cls+r'"[^>]*>', s):
            level = 1
            for x in re.finditer(r'</?'+tag+r'(?:\s[^>]*)?>', s[m.end():]):
                level += (-1 if x[0][1]=='/' else 1)
                if not level:
                    yield m.end(),m.end()+x.start()
                    break
    for tag, cls in [('div','cols'), ('div','cls'), ('ul','news'), ('div','taglist'), ('div','ig-grid')]:
        for (a,b),(c,d) in reversed(list(zip(blocks(live,tag,cls),blocks(new_html,tag,cls)))):
            part = new_html[c:d]
            if not part.strip():continue
            # Only replace the auto-generated region on an actual feed change.
            def key(s):
                return (re.findall(r'(?:href|src|data-tag)="([^"]*)"',s),re.sub(r'\s+','',''.join(re.split(r'<[^>]*>',s))))
            if cls == 'cols':
                links = lambda body: re.findall(r'<a\b[^>]*?href="([^"]+)"',body)
                if links(live[a:b])==links(part): continue
                approved = {links(card)[0]:card for card in re.findall(r'<a\b[^>]*>.*?</a>',live[a:b],re.S) if links(card)}
                part = re.sub(r'<a\b[^>]*>.*?</a>',lambda m:approved.get((links(m[0])or[''])[0],m[0]),part,flags=re.S)
            if key(live[a:b]) != key(part):
                live = live[:a]+part+live[b:]
    if live != path.read_text(encoding="utf-8"):
        path.write_text(live, encoding="utf-8")

if __name__ == "__main__":
    if os.environ.get("NO_FETCH") != "1":
        fetch_youtube()
        fetch_instagram()
    posts = load_posts()
    build(posts)
    print("built", len(posts), "columns,", len(VIDEOS), "videos")
