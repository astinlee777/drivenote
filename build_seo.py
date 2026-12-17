#!/usr/bin/env python3
"""드라이브노트 SEO 빌드: posts.js에서 글별 정적 페이지, sitemap, favicon 생성 +
홈 index.html에 실제 <a href> 링크/메타를 idempotent하게 패치.
새 글 추가 후 재실행하면 된다. 외부 업로드는 하지 않는다."""
import json, subprocess, html, pathlib, re
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime

SITE = pathlib.Path.home() / "workspace/drivenote/site"
BASE = "https://car.grepmoney.com"
esc = lambda s: html.escape(str(s), quote=True)

js = ("const fs=require('fs');const src=fs.readFileSync(process.argv[1],'utf8');"
      "eval(src+';console.log(JSON.stringify(POSTS))')")
posts = json.loads(subprocess.check_output(
    ["node", "-e", js, str(SITE / "posts.js")], text=True))
posts.sort(key=lambda p: (p["date"], p["id"]), reverse=True)

CSS = """
:root{--bg:#070b12;--surface:#0e141f;--surface2:#151e2c;--text:#f4f7fb;--muted:#9aa8ba;--border:#223047;--accent:#5b9bff;--accent-soft:#122743}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"Pretendard","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;background:var(--bg);color:var(--text);line-height:1.75}
a{color:inherit;text-decoration:none}
header{border-bottom:1px solid var(--border);background:rgba(7,11,18,.92)}
.header-in{max-width:820px;margin:0 auto;padding:14px 20px;display:flex;align-items:center;gap:14px}
.logo{font-weight:900;font-size:20px;letter-spacing:.4px}
.logo .badge{background:#2563eb;color:#fff;font-size:11px;font-weight:700;padding:2px 8px;border-radius:99px;vertical-align:middle;margin-left:6px}
.home-link{margin-left:auto;font-size:13.5px;font-weight:700;color:var(--muted);border:1px solid var(--border);padding:7px 14px;border-radius:99px}
.home-link:hover{color:var(--text)}
main{max-width:820px;margin:0 auto;padding:40px 20px 60px}
.cat-badge{display:inline-block;font-size:12px;font-weight:800;color:var(--accent);background:var(--accent-soft);padding:3px 10px;border-radius:99px}
h1{font-size:clamp(27px,4.5vw,38px);line-height:1.32;letter-spacing:-.02em;margin:14px 0 10px;font-weight:900}
.meta{font-size:13.5px;color:var(--muted)}
.summary{font-size:17.5px;color:#c7d2e0;margin:18px 0 4px}
figure{margin:26px 0 8px}
figure img{width:100%;border-radius:16px;display:block;border:1px solid var(--border)}
figcaption{font-size:12.5px;color:var(--muted);text-align:right;margin-top:7px}
.body p{font-size:16.5px;margin:16px 0}
.body h2{font-size:21px;line-height:1.4;font-weight:850;letter-spacing:-.01em;margin:36px 0 12px;padding-left:13px;border-left:4px solid var(--accent)}
.body mark{background:rgba(253,224,71,.88);color:#111827;padding:1px 4px;border-radius:3px;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.body figure{margin:28px 0}
.related{margin-top:44px;border-top:1px solid var(--border);padding-top:22px}
.related h2{font-size:18px;margin-bottom:8px}
.related a{display:flex;justify-content:space-between;gap:14px;padding:13px 4px;border-bottom:1px solid var(--border);font-size:15px;transition:color .18s}
.related a:hover{color:var(--accent)}
.related a span{color:var(--muted);font-size:12.5px;white-space:nowrap}
.back{display:inline-block;margin-top:34px;font-weight:700;font-size:14px;border:1px solid var(--border);padding:10px 20px;border-radius:99px;transition:transform .2s,box-shadow .2s}
.back:hover{transform:translateY(-2px)}
footer{border-top:1px solid var(--border);background:var(--surface)}
.footer-in{max-width:820px;margin:0 auto;padding:26px 20px;color:var(--muted);font-size:12.5px}
footer a{font-weight:800;color:var(--text)}
"""

def highlight(text):
    """==문장== 마커를 형광펜 <mark>로 변환 (이스케이프 후 적용)."""
    return re.sub(r"==(.+?)==", r"<mark>\1</mark>", esc(text), flags=re.S)

def render_body(body):
    """본문 문법: '■ 소제목\\n본문' 또는 '■ 소제목 — 본문' = h2,
    '[사진: 경로 | 출처 캡션 | 대체텍스트]' = 본문 사진, '==문장==' = 형광펜."""
    out = []
    for t in body:
        m = re.match(r"\[사진:\s*([^|\]]+?)\s*\|\s*([^|\]]+?)(?:\s*\|\s*([^\]]+?))?\]$", t.strip())
        if m:
            src, cap = m.group(1), m.group(2)
            alt = m.group(3) or cap
            out.append(f'<figure><img src="../../{esc(src)}" alt="{esc(alt)}" loading="lazy">'
                       f'<figcaption>{esc(cap)}</figcaption></figure>')
            continue
        if t.startswith("■"):
            rest = t[1:].strip()
            if "\n" in rest:
                head, _, text = rest.partition("\n")
            elif " — " in rest and rest.index(" — ") < 45:
                head, _, text = rest.partition(" — ")
            else:
                head, text = rest, ""
            out.append(f"<h2>{esc(head.strip())}</h2>")
            if text.strip():
                out.append(f"<p>{highlight(text.strip())}</p>")
            continue
        out.append(f"<p>{highlight(t)}</p>")
    return "".join(out)

def body_images(body):
    return [m.group(1) for t in body
            if (m := re.match(r"\[사진:\s*([^|\]]+?)\s*\|", t.strip()))]

for p in posts:
    rel = [x for x in posts if x["id"] != p["id"] and x["cat"] == p["cat"]][:3]
    if len(rel) < 3:
        rel += [x for x in posts if x["id"] != p["id"] and x not in rel][:3 - len(rel)]
    url = f"{BASE}/posts/{p['id']}/"
    img_abs = f"{BASE}/{p['img']}" if p.get("img") else ""
    alt = f"{p['title']} 관련 자동차 사진"
    ld = {
        "@context": "https://schema.org", "@type": "Article",
        "headline": p["title"], "description": p["summary"],
        "datePublished": p["date"], "dateModified": p["date"],
        "author": {"@type": "Organization", "name": "드라이브노트 편집팀"},
        "publisher": {"@type": "Organization", "name": "DRIVENOTE",
                      "url": BASE + "/"},
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "articleSection": p["cat"], "inLanguage": "ko",
    }
    all_imgs = ([img_abs] if img_abs else []) + [f"{BASE}/{s}" for s in body_images(p["body"])]
    if all_imgs:
        ld["image"] = all_imgs
    ld_json = json.dumps(ld, ensure_ascii=False)
    figure = ""
    if p.get("img"):
        figure = (f'<figure><img src="../../{esc(p["img"])}" alt="{esc(alt)}">'
                  f'<figcaption>{esc(p.get("src", ""))}</figcaption></figure>')
    related = "".join(
        f'<a href="../{r["id"]}/"><span style="color:inherit;font-size:15px;white-space:normal">{esc(r["title"])}</span>'
        f'<span>{esc(r["cat"])}</span></a>' for r in rel)
    body = render_body(p["body"])
    page = f"""<!DOCTYPE html>
<html lang="ko" data-theme="dark">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(p['title'])} | DRIVENOTE</title>
<meta name="description" content="{esc(p['summary'])}">
<link rel="canonical" href="{url}">
<link rel="icon" type="image/svg+xml" href="../../favicon.svg">
<link rel="alternate" type="application/rss+xml" title="DRIVENOTE RSS" href="../../rss.xml">
<meta property="og:type" content="article">
<meta property="og:site_name" content="DRIVENOTE">
<meta property="og:title" content="{esc(p['title'])}">
<meta property="og:description" content="{esc(p['summary'])}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img_abs}">
<meta property="article:published_time" content="{p['date']}">
<meta property="article:section" content="{esc(p['cat'])}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(p['title'])}">
<meta name="twitter:description" content="{esc(p['summary'])}">
<meta name="twitter:image" content="{img_abs}">
<script type="application/ld+json">{ld_json}</script>
<style>{CSS}</style>
</head>
<body>
<header><div class="header-in">
<a class="logo" href="../../">DRIVENOTE<span class="badge">블로그</span></a>
<a class="home-link" href="../../">홈으로</a>
</div></header>
<main>
<article>
<span class="cat-badge">{esc(p['cat'])}</span>
<h1>{esc(p['title'])}</h1>
<div class="meta">드라이브노트 편집팀 · <time datetime="{p['date']}">{p['date']}</time> · {p['read']}분 읽기</div>
<p class="summary">{esc(p['summary'])}</p>
{figure}
<div class="body">{body}</div>
</article>
<section class="related"><h2>함께 읽으면 좋은 글</h2>{related}</section>
<a class="back" href="../../">← DRIVENOTE 홈으로 돌아가기</a>
</main>
<footer><div class="footer-in">
<a href="../../">DRIVENOTE</a> · 좋은 차보다, 나에게 맞는 차를 고르는 법<br>
사진은 제조사 공식 이미지만 사용하며, 기자 촬영 사진은 사용하지 않습니다. 번호판이 보이는 사진은 가리고 모든 사진에 출처를 표기합니다.<br>
© 2026 DRIVENOTE · car.grepmoney.com
</div></footer>
</body>
</html>
"""
    d = SITE / "posts" / str(p["id"])
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(page, encoding="utf-8")

# sitemap: 홈 + 글 전부
urls = [(BASE + "/", max(p["date"] for p in posts), "1.0")] + [
    (f"{BASE}/posts/{p['id']}/", p["date"], "0.8") for p in posts]
sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + "".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{d}</lastmod>\n"
                     f"    <priority>{pr}</priority>\n  </url>\n"
                     for u, d, pr in urls)
           + "</urlset>\n")
(SITE / "sitemap.xml").write_text(sitemap, encoding="utf-8")

# rss.xml: RSS 2.0 피드 (글 전부, 최신순)
KST = timezone(timedelta(hours=9))
def rfc822(date_str):
    dt = datetime.strptime(date_str, "%Y-%m-%d").replace(hour=9, tzinfo=KST)
    return format_datetime(dt)
items = ""
for p in posts:
    link = f"{BASE}/posts/{p['id']}/"
    items += ("  <item>\n"
              f"    <title>{esc(p['title'])}</title>\n"
              f"    <link>{link}</link>\n"
              f"    <guid isPermaLink=\"true\">{link}</guid>\n"
              f"    <description>{esc(p['summary'])}</description>\n"
              f"    <category>{esc(p['cat'])}</category>\n"
              f"    <pubDate>{rfc822(p['date'])}</pubDate>\n"
              "  </item>\n")
rss = ('<?xml version="1.0" encoding="UTF-8"?>\n'
       '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
       "<channel>\n"
       "  <title>DRIVENOTE 블로그</title>\n"
       f"  <link>{BASE}/</link>\n"
       "  <description>좋은 차보다, 나에게 맞는 차를 고르는 법 — 수입차·국산차 신차 소식부터 신차 구매 가이드, 자동차정보, 중고차 시세와 감가까지.</description>\n"
       "  <language>ko</language>\n"
       f"  <lastBuildDate>{rfc822(max(p['date'] for p in posts))}</lastBuildDate>\n"
       f'  <atom:link href="{BASE}/rss.xml" rel="self" type="application/rss+xml"/>\n'
       + items + "</channel>\n</rss>\n")
(SITE / "rss.xml").write_text(rss, encoding="utf-8")

# 404.html: Cloudflare Pages가 없는 주소에 자동으로 사용. 어느 경로에서 떠도
# 깨지지 않도록 링크는 절대 경로(/...)로 쓴다.
latest = "".join(
    f'<a href="/posts/{p["id"]}/"><span style="color:inherit;font-size:15px;white-space:normal">{esc(p["title"])}</span>'
    f'<span>{esc(p["cat"])}</span></a>' for p in posts[:5])
page404 = f"""<!DOCTYPE html>
<html lang="ko" data-theme="dark">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>페이지를 찾을 수 없어요 | DRIVENOTE</title>
<meta name="robots" content="noindex">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="alternate" type="application/rss+xml" title="DRIVENOTE RSS" href="/rss.xml">
<style>{CSS}
.notfound{{text-align:center;padding:36px 0 8px}}
.notfound .code{{font-size:64px;font-weight:900;color:var(--accent);line-height:1}}
.notfound p{{color:var(--muted);margin-top:10px}}
</style>
</head>
<body>
<header><div class="header-in">
<a class="logo" href="/">DRIVENOTE<span class="badge">블로그</span></a>
<a class="home-link" href="/">홈으로</a>
</div></header>
<main>
<div class="notfound">
<div class="code">404</div>
<h1>페이지를 찾을 수 없어요</h1>
<p>주소가 바뀌었거나 삭제된 글일 수 있어요. 아래 최신 글부터 둘러보세요.</p>
<a class="back" href="/">← DRIVENOTE 홈으로 돌아가기</a>
</div>
<section class="related"><h2>최신 글</h2>{latest}</section>
</main>
<footer><div class="footer-in">
<a href="/">DRIVENOTE</a> · 좋은 차보다, 나에게 맞는 차를 고르는 법<br>
© 2026 DRIVENOTE · car.grepmoney.com
</div></footer>
</body>
</html>
"""
(SITE / "404.html").write_text(page404, encoding="utf-8")

# favicon: 심플한 스티어링 휠 SVG
favicon = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<rect width="64" height="64" rx="14" fill="#0e141f"/>
<circle cx="32" cy="32" r="20" fill="none" stroke="#5b9bff" stroke-width="5"/>
<circle cx="32" cy="32" r="6" fill="#5b9bff"/>
<path d="M13 27h13M38 27h13M32 38v13" stroke="#5b9bff" stroke-width="5" stroke-linecap="round"/>
</svg>
"""
(SITE / "favicon.svg").write_text(favicon, encoding="utf-8")

# ---- 홈 index.html 패치 (idempotent) ----
idx_path = SITE / "index.html"
idx = idx_path.read_text(encoding="utf-8")
orig = idx

# 메타 보완: og:image / twitter / favicon / JSON-LD
if 'rel="icon"' not in idx:
    idx = idx.replace(
        '<meta property="og:url" content="https://car.grepmoney.com/">',
        '<meta property="og:url" content="https://car.grepmoney.com/">\n'
        '<meta property="og:image" content="https://car.grepmoney.com/images/bmw-x5.jpg">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        '<meta name="twitter:title" content="DRIVENOTE 블로그">\n'
        '<meta name="twitter:description" content="좋은 차보다, 나에게 맞는 차를 고르는 법">\n'
        '<meta name="twitter:image" content="https://car.grepmoney.com/images/bmw-x5.jpg">\n'
        '<link rel="icon" type="image/svg+xml" href="favicon.svg">\n'
        '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Blog",'
        '"name":"DRIVENOTE","url":"https://car.grepmoney.com/",'
        '"description":"수입차·국산차 신차 소식부터 신차 구매 가이드, 자동차정보, 중고차 시세와 감가까지. 드라이브노트가 판단 기준을 정리합니다.",'
        '"inLanguage":"ko","author":{"@type":"Organization","name":"드라이브노트 편집팀"}}</script>')

# RSS 자동발견 링크
if 'application/rss+xml' not in idx:
    idx = idx.replace(
        '<link rel="icon" type="image/svg+xml" href="favicon.svg">',
        '<link rel="icon" type="image/svg+xml" href="favicon.svg">\n'
        '<link rel="alternate" type="application/rss+xml" title="DRIVENOTE RSS" href="rss.xml">')

# 히어로 이미지 alt
idx = idx.replace('<img class="hero-bg" src="images/bmw-x5.jpg" alt="">',
                  '<img class="hero-bg" src="images/bmw-x5.jpg" alt="BMW X5 도로 주행 사진">')

# 카드 alt 보완
idx = idx.replace('alt="${esc(post.title)}" loading="lazy"',
                  'alt="${esc(post.title)} 관련 자동차 사진" loading="lazy"')

# 카드들을 실제 <a href>로 (팝업 대신 글 페이지)
idx = idx.replace(
    'return `<article class="card" onclick="openPost(${p.id})">${phHTML(p)}',
    'return `<a class="card" href="posts/${p.id}/">${phHTML(p)}')
idx = idx.replace(
    '<h3>${esc(p.title)}</h3><p>${esc(p.summary)}</p>${metaHTML(p)}</article>`;',
    '<h3>${esc(p.title)}</h3><p>${esc(p.summary)}</p>${metaHTML(p)}</a>`;')
idx = idx.replace('<article class="feat-card" id="featCard"></article>',
                  '<a class="feat-card" id="featCard" href="posts/"></a>')
idx = idx.replace('$("#featCard").onclick = () => openPost(feat.id);',
                  '$("#featCard").href = "posts/" + feat.id + "/";')
idx = idx.replace(
    '<article class="hero-latest-card" onclick="openPost(${p.id})">${phHTML(p)}',
    '<a class="hero-latest-card" href="posts/${p.id}/">${phHTML(p)}')
idx = idx.replace(
    '<div class="hl-body"><span class="cat-badge">${esc(p.cat)}</span><h4>${esc(p.title)}</h4>${metaHTML(p)}</div>\n    </article>`',
    '<div class="hl-body"><span class="cat-badge">${esc(p.cat)}</span><h4>${esc(p.title)}</h4>${metaHTML(p)}</div>\n    </a>`')
idx = idx.replace(
    '<article class="latest-item" onclick="openPost(${p.id})">${phHTML(p)}',
    '<a class="latest-item" href="posts/${p.id}/">${phHTML(p)}')
idx = idx.replace(
    '<div><span class="cat-badge">${esc(p.cat)}</span><h4>${esc(p.title)}</h4>${metaHTML(p)}</div>\n    </article>`',
    '<div><span class="cat-badge">${esc(p.cat)}</span><h4>${esc(p.title)}</h4>${metaHTML(p)}</div>\n    </a>`')
# 모달 관련 글도 실제 링크로
idx = idx.replace(
    '<div class="related-item" onclick="openPost(${r.id})">',
    '<a class="related-item" href="posts/${r.id}/">')
idx = idx.replace(
    '<span>${esc(r.cat)}</span></div>`).join("")}',
    '<span>${esc(r.cat)}</span></a>`).join("")}')

# 앵커 카드 표시 CSS
if "a.card,a.feat-card" not in idx:
    idx = idx.replace(
        "@media(max-width:980px)",
        "a.card,a.feat-card,a.latest-item,a.hero-latest-card{display:block}\n"
        "a.latest-item{display:flex}\n"
        "@media(max-width:980px)")

# noscript 정적 링크 목록 (JS 없이도 크롤러/방문자가 글 주소에 도달)
noscript = ("<!-- seo-noscript:start -->\n<noscript><nav aria-label=\"전체 글 목록\">"
            + "".join(f'<a href="posts/{p["id"]}/">{esc(p["title"])}</a> · ' for p in posts)
            + "</nav></noscript>\n<!-- seo-noscript:end -->")
if "seo-noscript:start" in idx:
    idx = re.sub(r"<!-- seo-noscript:start -->.*?<!-- seo-noscript:end -->",
                 noscript, idx, flags=re.S)
else:
    idx = idx.replace('<script src="posts.js"></script>',
                      noscript + '\n<script src="posts.js"></script>')

if idx != orig:
    idx_path.write_text(idx, encoding="utf-8")

print(f"{len(posts)} post pages, sitemap {len(urls)} urls, rss {len(posts)} items, "
      f"404, favicon, index patched={idx != orig}")
