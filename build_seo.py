#!/usr/bin/env python3
"""드라이브노트 SEO 빌드: posts.js에서 글별 정적 페이지, sitemap, favicon 생성 +
홈 index.html에 실제 <a href> 링크/메타를 idempotent하게 패치.
새 글 추가 후 재실행하면 된다. 외부 업로드는 하지 않는다."""
import json, html, pathlib, re
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime

SITE = pathlib.Path.home() / "workspace/drivenote/site"
BASE = "https://car.grepmoney.com"
esc = lambda s: html.escape(str(s), quote=True)
TODAY = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d")

# sitemap lastmod용 글 날짜: posts.js에 updated(실제 수정일)가 있으면 그 값, 없으면 발행일.
# 예전에는 max(발행일, TODAY)를 써서 재빌드할 때마다 모든 글·정적 페이지가 빌드일로 바뀌었다.
def post_lastmod(p):
    return p.get("updated") or p.get("date") or TODAY

# 정적 페이지는 내용이 실제로 바뀐 날짜를 고정으로 둔다 (빌드할 때마다 TODAY로 바뀌지 않게)
STATIC_LASTMOD = {"about/": "2026-12-16", "contact/": "2026-12-16", "privacy/": "2026-12-19",
                  "calculator/": "2026-12-24"}
CATS = [("수입차소식","imported","수입 신차 출시·가격·트림 변화를 정리합니다."),
("국산차소식","domestic","현대·기아·제네시스 등 국산 신차 소식을 전합니다."),
("신차구매 가이드","buying-guide","견적·할인·출고 기간, 사기 전에 확인할 기준."),
("자동차정보","car-info","유지비·세금·보험·소모품, 차를 타는 데 필요한 기본기."),
("중고차정보","used-car","시세·감가·허위매물, 중고차를 고르는 순서."),
("블로그소식","blog-news","드라이브노트 운영 소식과 공지.")]
CAT_SLUG = {n:slug for n,slug,_ in CATS}

# Google Tag Manager: 모든 페이지 head + body 시작에 삽입
GTM_ID = "GTM-KFBTK23N"
GTM_HEAD = """<!-- Google Tag Manager -->
<script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':
new Date().getTime(),event:'gtm.js'});var f=d.getElementsByTagName(s)[0],
j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src=
'https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);
})(window,document,'script','dataLayer','GTM-KFBTK23N');</script>
<!-- End Google Tag Manager -->"""
GTM_BODY = """<!-- Google Tag Manager (noscript) -->
<noscript><iframe src="https://www.googletagmanager.com/ns.html?id=GTM-KFBTK23N"
height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>
<!-- End Google Tag Manager (noscript) -->"""

# posts.js의 POSTS 배열은 JSON 형식이라 코드 실행 없이 그대로 읽는다.
_src = (SITE / "posts.js").read_text(encoding="utf-8")
_start = _src.index("const POSTS = ") + len("const POSTS = ")
posts, _ = json.JSONDecoder().raw_decode(_src[_start:])
posts.sort(key=lambda p: (p["date"], p["id"]), reverse=True)

CSS = """
:root{--bg:#faf6ec;--surface:#fff;--surface2:#f1ead9;--text:#111827;--muted:#64748b;--border:#e7ddc8;--accent:#2563eb;--accent-soft:#e8effe}
html[data-theme="dark"]{--bg:#070b12;--surface:#0e141f;--surface2:#151e2c;--text:#f4f7fb;--muted:#9aa8ba;--border:#223047;--accent:#e6d7b8;--accent-soft:#2e281a}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"Pretendard","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;background:var(--bg);color:var(--text);line-height:1.75}
a{color:inherit;text-decoration:none}
header{border-bottom:1px solid var(--border);background:color-mix(in srgb,var(--bg) 92%,transparent)}
.header-in{max-width:820px;margin:0 auto;padding:14px 20px;display:flex;align-items:center;gap:14px}
.logo{font-weight:900;font-size:20px;letter-spacing:.4px}
.logo .badge{background:#e6d7b8;color:#111827;font-size:11px;font-weight:700;padding:2px 8px;border-radius:99px;vertical-align:middle;margin-left:6px}
.home-link{margin-left:auto;font-size:13.5px;font-weight:700;color:var(--muted);border:1px solid var(--border);padding:7px 14px;border-radius:99px}
.home-link:hover{color:var(--text)}
main{max-width:820px;margin:0 auto;padding:40px 20px 60px}
.cat-badge{display:inline-block;font-size:12px;font-weight:800;color:var(--accent);background:var(--accent-soft);padding:3px 10px;border-radius:99px}
h1{font-size:clamp(27px,4.5vw,38px);line-height:1.32;letter-spacing:-.02em;margin:14px 0 10px;font-weight:900}
.meta{font-size:13.5px;color:var(--muted)}
.summary{font-size:17.5px;color:var(--muted);margin:18px 0 4px}
figure{margin:26px 0 8px}
figure{overflow:hidden;border-radius:16px}figure img{width:100%;height:auto;border-radius:16px;display:block;border:1px solid var(--border);transition:transform .5s cubic-bezier(.22,1,.36,1)}figure:hover img{transform:scale(1.20)}@media(prefers-reduced-motion:reduce){figure:hover img{transform:none}}
figcaption{font-size:12.5px;color:var(--muted);text-align:right;margin-top:7px}
.body p{font-size:16.5px;margin:16px 0}
.body ul.checklist{list-style:none;margin:16px 0 20px;padding:0}
.body ul.checklist li{position:relative;font-size:16.5px;line-height:1.65;margin:10px 0;padding-left:28px}
.body ul.checklist li::before{content:"□";position:absolute;left:0;top:0;color:var(--accent);font-weight:700}
.body h2{font-size:27px;line-height:1.4;font-weight:850;letter-spacing:-.01em;margin:36px 0 12px;padding-left:13px;border-left:4px solid var(--accent)}
.body h3{font-size:17px;margin:24px 0 6px;font-weight:800}
.list a{display:block;padding:14px 12px;border-bottom:1px solid var(--border);border-radius:12px;transition:background .25s,transform .25s,box-shadow .25s}.list a:hover,.list a:focus-visible{background:var(--surface);transform:translateX(6px);box-shadow:inset 3px 0 0 var(--accent)}@media(prefers-reduced-motion:reduce){.list a:hover{transform:none}}
.list span{color:var(--muted);font-size:12.5px}

/* 메뉴(카테고리·전체 글) 카드 그리드: 홈 lux-card 스타일 */
main.wide,.header-in.wide,.footer-in.wide{max-width:1240px}

.main-nav{display:flex;gap:4px;flex:1;min-width:0;overflow-x:auto;scrollbar-width:none;margin-left:18px}
.main-nav::-webkit-scrollbar{display:none}
.main-nav a{flex:none;padding:7px 12px;border-radius:99px;font-size:14.5px;font-weight:600;color:var(--muted);white-space:nowrap}
.main-nav a:hover{color:var(--text);background:var(--surface2)}
.main-nav a.active{color:#fff;background:#1f2937}
html[data-theme="dark"] .main-nav a.active{background:#eef2f7;color:#0b1220}

.main-nav{margin-left:8px;padding-right:4px}
.main-nav a{padding:7px 10px}
@media(max-width:1280px){.main-nav a{font-size:13.5px;padding:7px 8px}.header-in.wide{gap:8px}}

.nav-wrap{position:relative;flex:1;min-width:0;display:flex;align-items:center}
.nav-wrap .main-nav{flex:1}
@media(max-width:980px){.header-in.wide .nav-wrap{order:3;flex:1 1 100%}.header-in.wide .logo{margin-right:auto}}
.nav-arrow{flex:none;width:30px;height:30px;border-radius:99px;border:1px solid var(--border);background:var(--surface);color:var(--text);font-size:16px;line-height:1;cursor:pointer;display:none;align-items:center;justify-content:center;z-index:2}
.nav-arrow.show{display:inline-flex}
.main-nav{scroll-behavior:smooth}
@media(max-width:980px){.header-in.wide{flex-wrap:wrap}.main-nav{order:3;flex:1 1 100%;margin-left:0;padding:2px 0 4px}}

.back-top{display:inline-flex;align-items:center;gap:6px;margin-bottom:16px;font-size:13.5px;font-weight:700;color:var(--muted);border:1px solid var(--border);padding:7px 14px;border-radius:99px;transition:color .2s,transform .2s}
.back-top:hover{color:var(--text);transform:translateX(-2px)}
.card-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-top:28px}
@media(max-width:980px){.card-grid{grid-template-columns:repeat(2,1fr)}}
@media(max-width:620px){.card-grid{grid-template-columns:1fr}}
.lux-card{position:relative;display:flex;flex-direction:column;padding:0;overflow:hidden;background:#000;color:#fff;border:1px solid rgba(255,255,255,.09);border-radius:20px;box-shadow:0 14px 36px rgba(0,0,0,.28);height:100%}
.lux-card .ph{position:relative;overflow:hidden;aspect-ratio:4/3;flex:none;background:#000;margin-bottom:-1px}
.lux-card .ph::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:calc(54% + 1px);z-index:1;pointer-events:none;background:linear-gradient(180deg,rgba(0,0,0,0),#000 90%)}
.lux-card .ph img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .5s cubic-bezier(.22,1,.36,1)}
.lux-card:hover .ph img{transform:scale(1.20)}
.lux-card .cap{position:absolute;top:12px;left:12px;z-index:2;background:rgba(0,0,0,.46);backdrop-filter:blur(6px);color:rgba(255,255,255,.85);font-size:11.5px;padding:3px 9px;border-radius:99px}
.lux-card .card-body{padding:20px 24px 24px;display:flex;flex-direction:column;gap:10px;flex:1}
.lux-card .card-topline{display:flex;align-items:center;gap:10px}
.lux-card .cat-badge{color:#e6d7b8;background:rgba(230,215,184,.16);border:1px solid rgba(230,215,184,.32)}
.lux-card .meta{margin:0;color:rgba(255,255,255,.56);font-size:12.5px;white-space:nowrap}
.lux-card h3{font-size:20px;line-height:1.4;letter-spacing:-.02em;font-weight:800;margin:0}
.lux-card .card-summary{color:rgba(255,255,255,.68);font-size:14px;line-height:1.65;margin:0;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.lux-card .card-link{margin-top:auto;color:#e6d7b8;font-weight:800;font-size:14px}
@media(prefers-reduced-motion:reduce){.lux-card:hover .ph img{transform:none}}
.body mark{background:rgba(253,224,71,.88);color:#111827;padding:1px 4px;border-radius:3px;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.body figure{margin:28px 0}
.cta{margin-top:36px;border:1px solid var(--border);border-radius:16px;padding:20px;background:var(--surface)}.cta h2{font-size:18px;margin:0 0 8px}.cta p{color:var(--muted);font-size:14px;margin:0 0 14px}.cta a,.cta button{display:inline-block;margin:0 8px 8px 0;padding:10px 16px;border-radius:999px;background:#0078d6;color:#fff;font-weight:700;font-size:14px;border:0;cursor:pointer}.cta button{background:transparent;border:1px solid var(--border);color:var(--text)}
.related{margin-top:44px;border-top:1px solid var(--border);padding-top:22px}
.body h3{text-decoration:underline;text-underline-offset:4px}.related h2{font-size:18px;margin-bottom:8px}
.related a{display:flex;justify-content:space-between;gap:14px;padding:13px 4px;border-bottom:1px solid var(--border);font-size:15px;transition:color .18s}
.related a:hover{color:var(--accent)}
.related a span{color:var(--muted);font-size:12.5px;white-space:nowrap}
.next-step{margin-top:34px;border:1px solid var(--border);border-radius:16px;padding:20px;background:var(--surface)}
.next-step h2{font-size:18px;margin:0 0 6px}
.next-sub{color:var(--muted);font-size:13.5px;margin:0 0 14px}
.next-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.next-card{display:block;padding:14px;border:1px solid var(--border);border-radius:12px;background:var(--surface2);transition:border-color .18s,transform .18s}
.next-card:hover{border-color:var(--accent);transform:translateY(-1px)}
.next-card strong{display:block;font-size:14.5px;margin-bottom:4px}
.next-card span{display:block;color:var(--muted);font-size:12.5px;line-height:1.5}
.next-rss{margin:14px 0 0;color:var(--muted);font-size:13px}
.next-rss a{color:var(--accent);text-decoration:underline;text-underline-offset:3px}
@media(max-width:620px){.next-grid{grid-template-columns:1fr}}
.back{display:inline-block;margin-top:34px;font-weight:700;font-size:14px;border:1px solid var(--border);padding:10px 20px;border-radius:99px;transition:transform .2s,box-shadow .2s}
.back:hover{transform:translateY(-2px)}
footer{border-top:1px solid var(--border);background:var(--surface)}
.footer-in{max-width:820px;margin:0 auto;padding:26px 20px;color:var(--muted);font-size:12.5px}
footer a{font-weight:800;color:var(--text)}
.body p a,.body li a,.body td a,.body th a{color:var(--accent);text-decoration:underline;text-underline-offset:3px;word-break:break-all}
.tbl-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:22px 0;border:1px solid var(--border);border-radius:14px;background:var(--surface)}
.body table{width:100%;border-collapse:collapse;min-width:520px;font-size:14.5px;line-height:1.55}
.body table caption{caption-side:top;text-align:left;font-size:13px;font-weight:700;color:var(--muted);padding:12px 14px 8px}
.body table th,.body table td{padding:10px 12px;border-top:1px solid var(--border);text-align:left;vertical-align:top;word-break:keep-all}
.body table thead th{background:var(--surface2);color:var(--text);font-weight:800;border-top:0;white-space:nowrap}
.body table tbody th{font-weight:700;color:var(--text);background:color-mix(in srgb,var(--surface2) 55%,transparent)}
@media(max-width:620px){.body table{font-size:13.5px;min-width:440px}.body table th,.body table td{padding:9px 10px}}
.body h2{scroll-margin-top:16px}
.toc{margin:22px 0 6px;padding:16px 18px;border:1px solid var(--border);border-radius:14px;background:var(--surface)}
.toc-title{font-size:14px;font-weight:800;margin-bottom:8px;color:var(--accent)}
.toc ol{list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px 18px;padding:0;margin:0;counter-reset:toc}
.toc li{counter-increment:toc;font-size:14px;line-height:1.5}
.toc a{display:flex;gap:8px;padding:4px 0;color:var(--text)}
.toc a::before{content:counter(toc);color:var(--accent);font-weight:800;font-size:12px;min-width:16px}
.toc a:hover{color:var(--accent)}
@media(max-width:620px){.toc ol{grid-template-columns:1fr}}
.trust-row{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 4px}
.trust-badge{display:inline-flex;align-items:center;gap:4px;font-size:12.5px;font-weight:700;color:var(--text);background:var(--surface2);border:1px solid var(--border);padding:4px 10px;border-radius:99px}
a.trust-badge:hover{border-color:var(--accent);color:var(--accent)}
.trust-note{font-size:12.5px;color:var(--muted);margin:4px 0 0}
.inline-guide{margin:30px 0 6px;padding:14px 16px;border:1px solid var(--accent);border-left:4px solid var(--accent);border-radius:12px;background:var(--accent-soft)}
.inline-guide .inline-tag{display:block;font-size:11.5px;font-weight:800;color:var(--accent);margin-bottom:4px;letter-spacing:.02em}
.inline-guide a{display:block}
.inline-guide strong{display:block;font-size:15.5px;line-height:1.45}
.inline-guide a>span:last-child{display:block;font-size:13px;color:var(--muted);line-height:1.55;margin-top:4px}
/* 1초 핵심 요약 카드: grepmoney.com 종목 요약 카드의 지표 그리드·칩·신호등 톤을 DRIVENOTE 글 메타데이터에 맞춰 옮김 */
.qs-card{margin:20px 0 6px;padding:18px 18px 14px;background:var(--surface);border:1px solid var(--border);border-radius:16px}
.qs-head{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:8px}
.qs-title{font-size:15.5px;font-weight:850;letter-spacing:-.01em;margin:0}
.qs-pill{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:800;padding:4px 11px;border-radius:999px;white-space:nowrap}
.qs-pill::before{content:"";width:7px;height:7px;border-radius:50%;background:currentColor;flex:none}
.qs-lead{margin:0 0 12px;font-size:15.5px;line-height:1.65;color:var(--text);word-break:keep-all}
.qs-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
.qs-metric{display:flex;flex-direction:column;gap:2px;min-width:0;padding:11px 12px;background:var(--surface2);border:1px solid transparent;border-radius:12px}
a.qs-metric:hover{border-color:var(--accent)}
.qs-label{font-size:11.5px;color:var(--muted);display:flex;align-items:center;gap:5px}
.qs-label::before{content:"";width:6px;height:6px;border-radius:50%;background:var(--qs-dot,var(--accent));flex:none}
.qs-value{font-size:16px;font-weight:850;letter-spacing:-.02em;color:var(--text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-variant-numeric:tabular-nums}
.qs-sub{font-size:11.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.qs-chips{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:11px;padding-top:10px;border-top:1px solid var(--border)}
.qs-chips-label{font-size:11.5px;font-weight:800;color:var(--muted);margin-right:2px}
.qs-chip{font-size:12.5px;font-weight:700;color:var(--text);background:var(--surface2);border:1px solid var(--border);padding:4px 10px;border-radius:99px;max-width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.qs-chip:hover{border-color:var(--accent);color:var(--accent)}
.qs-metric.d-cool{--qs-dot:#e6d7b8}.qs-metric.d-good{--qs-dot:#4ade80}.qs-metric.d-mild{--qs-dot:#a3e635}.qs-metric.d-fair{--qs-dot:#9aa8ba}.qs-metric.d-warm{--qs-dot:#fbbf24}
.qs-metric.d-good .qs-value{color:#4ade80}.qs-metric.d-fair .qs-value{color:var(--muted)}
.tone-cool{background:rgba(230,215,184,.16);color:#e6d7b8}
.tone-good{background:rgba(34,197,94,.16);color:#4ade80}
.tone-mild{background:rgba(132,204,22,.15);color:#a3e635}
.tone-fair{background:var(--surface2);color:var(--muted)}
.tone-warm{background:rgba(245,158,11,.16);color:#fbbf24}
.tone-hot{background:rgba(239,68,68,.16);color:#f87171}
/* 낮 테마: 바깥 배경만 밝게, 내부 카드는 검정 유지 */
html:not([data-theme="dark"]) .qs-card,html:not([data-theme="dark"]) .toc,html:not([data-theme="dark"]) .cta,html:not([data-theme="dark"]) .next-step,html:not([data-theme="dark"]) .tbl-wrap{background:#23262d;color:#fff;border-color:rgba(255,255,255,.09)}
html:not([data-theme="dark"]) .qs-title,html:not([data-theme="dark"]) .qs-lead,html:not([data-theme="dark"]) .qs-value,html:not([data-theme="dark"]) .toc a,html:not([data-theme="dark"]) .cta h2,html:not([data-theme="dark"]) .next-step h2,html:not([data-theme="dark"]) .next-card strong{color:#fff}
html:not([data-theme="dark"]) .qs-label,html:not([data-theme="dark"]) .qs-sub,html:not([data-theme="dark"]) .qs-chips-label,html:not([data-theme="dark"]) .cta p,html:not([data-theme="dark"]) .next-sub,html:not([data-theme="dark"]) .next-card span{color:rgba(255,255,255,.62)}
html:not([data-theme="dark"]) .qs-metric,html:not([data-theme="dark"]) .next-card{background:#151e2c;border-color:rgba(255,255,255,.09)}
html:not([data-theme="dark"]) .qs-chips{border-top-color:rgba(255,255,255,.14)}
html:not([data-theme="dark"]) .qs-chip,html:not([data-theme="dark"]) .trust-badge{background:#151e2c;color:#fff;border-color:rgba(255,255,255,.14)}
html:not([data-theme="dark"]) .toc-title{color:#e6d7b8}
html:not([data-theme="dark"]) .body table th,html:not([data-theme="dark"]) .body table td{border-top-color:rgba(255,255,255,.14);color:#fff}
html:not([data-theme="dark"]) .body table thead th{background:#151e2c;color:#fff}
html:not([data-theme="dark"]) .body table tbody th{background:rgba(21,30,44,.55);color:#fff}
html:not([data-theme="dark"]) .body table caption{color:rgba(255,255,255,.62)}
html:not([data-theme="dark"]) .cta button{border-color:rgba(255,255,255,.22);color:#fff}
@media(max-width:620px){.qs-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.qs-lead{font-size:15px}}
"""

ORG_DESC = "좋은 차보다, 나에게 맞는 차를 고르는 법. 수입차·국산차 신차 소식, 신차 구매 가이드, 자동차정보, 중고차 정보를 판단 기준 중심으로 정리하는 한국어 자동차 블로그."
# 조직 정보는 저장소에 실제로 있는 값만 쓴다: 소개/문의 페이지, 홈 설명, favicon.svg(로고 PNG 파생),
# 그리고 운영 중인 채널(grepmoney.com, blog.naver.com/autovive). 이메일·전화는 저장소에 없어 넣지 않는다.
ORG = {"@type":"Organization","@id":BASE+"/#org","name":"DRIVENOTE",
       "alternateName":"드라이브노트","url":BASE+"/",
       "description":ORG_DESC,
       "logo":{"@type":"ImageObject","@id":BASE+"/#logo","url":BASE+"/logo-512.png",
               "contentUrl":BASE+"/logo-512.png","width":512,"height":512,"caption":"DRIVENOTE 로고"},
       "image":{"@id":BASE+"/#logo"},
       "contactPoint":{"@type":"ContactPoint","contactType":"editorial",
                       "url":BASE+"/contact/","availableLanguage":"ko"},
       "sameAs":["https://grepmoney.com/","https://blog.naver.com/autovive"],
       "knowsAbout":["자동차","신차 구매 가이드","전기차","중고차"],
       "parentOrganization":{"@type":"Organization","name":"그렙머니",
                             "alternateName":"grepmoney","url":"https://grepmoney.com/"}}
# 글의 작성자 표기는 모든 글에 있는 '드라이브노트 편집팀'(홈 Blog JSON-LD와 같은 명칭)만 사용한다.
EDITORIAL = {"@type":"Organization","@id":BASE+"/#editorial","name":"드라이브노트 편집팀",
             "url":BASE+"/about/","parentOrganization":{"@id":BASE+"/#org"}}

def ensure_logo_png():
    """favicon.svg와 같은 도형의 512px PNG 로고(logo-512.png)를 만든다."""
    out = SITE / "logo-512.png"
    if out.exists(): return
    try:
        from PIL import Image, ImageDraw
        S = 4; W = 512 * S; k = W / 64.0
        im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, W - 1, W - 1], radius=14 * k, fill=(14, 20, 31, 255))
        d.ellipse([12 * k, 12 * k, 52 * k, 52 * k], outline=(91, 155, 255, 255), width=round(5 * k))
        r = 6 * k
        d.ellipse([32 * k - r, 32 * k - r, 32 * k + r, 32 * k + r], fill=(91, 155, 255, 255))
        w = round(5 * k); cap = w / 2
        for x1, y1, x2, y2 in [(13, 27, 26, 27), (38, 27, 51, 27), (32, 38, 32, 51)]:
            d.line([x1 * k, y1 * k, x2 * k, y2 * k], fill=(91, 155, 255, 255), width=w)
            for cx, cy in [(x1 * k, y1 * k), (x2 * k, y2 * k)]:
                d.ellipse([cx - cap, cy - cap, cx + cap, cy + cap], fill=(91, 155, 255, 255))
        im.resize((512, 512), Image.LANCZOS).save(out, "PNG", optimize=True)
    except Exception as e:
        print("logo-512.png 생성 실패:", e)
ensure_logo_png()
def img_dims(src):
    try:
        from PIL import Image
        with Image.open(SITE/src) as im: return f' width="{im.width}" height="{im.height}"'
    except Exception: return ""
def img_size(src):
    try:
        from PIL import Image
        with Image.open(SITE/src) as im: return im.width, im.height
    except Exception: return None
def og_image_size_tags(src):
    sz = img_size(src) if src else None
    if not sz: return ""
    return f'\n<meta property="og:image:width" content="{sz[0]}">\n<meta property="og:image:height" content="{sz[1]}">'
def ensure_webp(src):
    """jpg 옆에 같은 이름 .webp와 640w 축소본을 만든다(원본보다 오래됐을 때만)."""
    p = SITE/src
    if p.suffix.lower() not in (".jpg",".jpeg") or not p.exists(): return None
    try:
        from PIL import Image
        outs=[]
        for suffix,width in ((".webp",None),("-640.webp",640)):
            out = p.with_name(p.stem+suffix)
            if not out.exists() or out.stat().st_mtime < p.stat().st_mtime:
                with Image.open(p) as im:
                    im = im.convert("RGB")
                    if width and im.width > width:
                        im = im.resize((width,round(im.height*width/im.width)))
                    im.save(out,"WEBP",quality=80,method=4)
            outs.append((out.relative_to(SITE).as_posix(),
                         min(width,Image.open(p).width) if width else Image.open(p).width))
        return outs
    except Exception:
        return None
def picture(src, prefix, alt, loading="lazy", extra=""):
    webps = ensure_webp(src)
    img = (f'<img src="{prefix}{esc(src)}" alt="{esc(alt)}" loading="{loading}" '
           f'decoding="async"{extra}{img_dims(src)}>')
    if not webps: return img
    srcset = ", ".join(f"{prefix}{esc(s)} {w}w" for s,w in sorted(webps,key=lambda x:x[1]))
    return (f'<picture><source type="image/webp" srcset="{srcset}" '
            f'sizes="(max-width:860px) 100vw, 820px">{img}</picture>')
LINK_RE = re.compile(r"\[\[링크:\s*([^|\]\n]+?)\s*\|\s*(https?://[^\s\]|]+)\s*\]\]")
# 내부 링크: [[내부링크: 문구 | ../../calculator/]] — 같은 사이트의 상대 경로로 연결한다. 외부 출처 개수에는 넣지 않는다.
INTERNAL_RE = re.compile(r"\[\[내부링크:\s*([^|\]\n]+?)\s*\|\s*([^\s\]|]+)\s*\]\]")

def linkify(escaped):
    """이스케이프된 문장 안의 [[링크: 문구 | URL]]을 외부 링크 <a>로, [[내부링크: 문구 | 경로]]를 내부 링크로 바꾼다."""
    escaped = INTERNAL_RE.sub(
        lambda m: f'<a href="{m.group(2)}" data-track="next_step_click">{m.group(1)}</a>',
        escaped)
    return LINK_RE.sub(
        lambda m: f'<a href="{m.group(2)}" target="_blank" rel="noopener noreferrer" data-track="source_click">{m.group(1)}</a>',
        escaped)

def highlight(text):
    """==문장== 마커를 형광펜 <mark>로, [[링크: 문구 | URL]]을 외부 출처 링크로 변환 (이스케이프 후 적용)."""
    return re.sub(r"==(.+?)==", r"<mark>\1</mark>", linkify(esc(text)), flags=re.S)

def render_table(marker):
    """'[표: 제목\n헤더1 | 헤더2\n행1 | 값]' 마커를 가로 스크롤 가능한 <table>로 변환."""
    inner = marker.strip()
    if inner.startswith("[표:"): inner = inner[3:]
    if inner.endswith("]"): inner = inner[:-1]
    lines = [ln.strip() for ln in inner.strip().split("\n") if ln.strip()]
    if len(lines) < 2: return ""
    cap, rows = lines[0], [[c.strip() for c in ln.split("|")] for ln in lines[1:]]
    head, body = rows[0], rows[1:]
    out = ['<div class="tbl-wrap"><table>']
    if cap: out.append(f'<caption>{esc(cap)}</caption>')
    out.append('<thead><tr>' + ''.join(f'<th scope="col">{highlight(c)}</th>' for c in head) + '</tr></thead><tbody>')
    for r in body:
        cells = [f'<th scope="row">{highlight(r[0] if r else "")}</th>'] + [f'<td>{highlight(c)}</td>' for c in r[1:]]
        out.append('<tr>' + ''.join(cells) + '</tr>')
    out.append('</tbody></table></div>')
    return ''.join(out)

def parse_faq(text):
    """'Q. 질문? A. 답' 및 '### 질문?\\n답' 형태를 (질문,답) 목록으로. 실패 시 []."""
    text=text.strip()
    if "###" in text:
        out=[]
        for chunk in re.split(r"###\s*", text)[1:]:
            q,sep,a=chunk.partition("\n")
            if sep and q.strip() and a.strip():
                out.append((q.strip(), " ".join(a.split())))
        if out: return out
    parts = re.split(r"(?:^|\s)Q\d*\.\s*", text)
    out=[]
    for part in parts[1:]:
        m=re.split(r"\s*A\.\s*",part,maxsplit=1)
        if len(m)==1 and "?" in part:  # 'Q. 질문? 답' (A. 없음)
            q,_,a=part.partition("?"); m=[q+"?",a]
        if len(m)==2 and m[0].strip() and m[1].strip():
            out.append((m[0].strip(),m[1].strip()))
    return out

def extract_faqs(body):
    faqs=[]
    for t in body:
        if t.strip().startswith("[표:"): continue
        txt=t[1:].strip() if t.startswith("■") else t.strip()
        if "자주 묻는 질문" in txt.split("\n")[0] and "\n" in txt:
            faqs+=parse_faq(txt.split("\n",1)[1])
        elif txt.startswith("Q. ") or re.match(r"Q\d+\.",txt):
            faqs+=parse_faq(txt)
    return faqs

def render_paragraph(text):
    """□ 체크리스트 항목을 한 문단에 붙이지 않고 항목별 리스트로 렌더링."""
    text = text.strip()
    if "□" not in text:
        return f"<p>{highlight(text)}</p>"
    preamble, _, rest = text.partition("□")
    items = [x.strip() for x in re.split(r"\s*□\s*", "□" + rest) if x.strip()]
    note = ""
    if items:
        last = items[-1]
        # 마지막 항목 뒤 줄바꿈으로 이어지는 맺음말은 리스트 밖 문단으로
        if "\n" in last:
            last, _, tail = last.partition("\n")
            items[-1] = last.strip()
            note = " ".join(tail.split())
        # '...있는가. 기준일 ...'처럼 항목 뒤에 붙은 기준일 맺음말 분리
        m = re.search(r"\.\s+(기준일\s.+)$", items[-1], flags=re.S)
        if m:
            note = m.group(1).strip()
            items[-1] = items[-1][:m.start() + 1].strip()
    out = []
    if preamble.strip():
        out.append(f"<p>{highlight(preamble.strip())}</p>")
    out.append('<ul class="checklist">' + "".join(
        f"<li>{highlight(' '.join(x.split()))}</li>" for x in items) + "</ul>")
    if note:
        out.append(f"<p>{highlight(note)}</p>")
    return "".join(out)

def render_body(body):
    """본문 문법: '■ 소제목\\n본문' 또는 '■ 소제목 — 본문' = h2,
    '[사진: 경로 | 출처 캡션 | 대체텍스트]' = 본문 사진, '==문장==' = 형광펜."""
    out = []
    for t in body:
        if t.strip().startswith("[표:"):
            out.append(render_table(t))
            continue
        m = re.match(r"\[사진:\s*([^|\]]+?)\s*\|\s*([^|\]]+?)(?:\s*\|\s*([^\]]+?))?\]$", t.strip())
        if m:
            src, cap = m.group(1), m.group(2)
            alt = m.group(3) or cap
            out.append(f'<figure>{picture(src,"../../",alt)}'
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
                faqs=parse_faq(text) if "자주 묻는 질문" in head else []
                if faqs:
                    for q,a in faqs:
                        out.append(f"<h3>{esc(q)}</h3><p>{highlight(a)}</p>")
                else:
                    out.append(render_paragraph(text))
            continue
        if t.strip().startswith("Q. ") or re.match(r"Q\d+\.",t.strip()):
            faqs=parse_faq(t)
            if faqs:
                for q,a in faqs:
                    out.append(f"<h3>{esc(q)}</h3><p>{highlight(a)}</p>")
                continue
        out.append(render_paragraph(t))
    return "".join(out)

def body_images(body):
    return [m.group(1) for t in body
            if (m := re.match(r"\[사진:\s*([^|\]]+?)\s*\|", t.strip()))]

def add_h2_ids(body_html):
    """본문 h2에 sec-N id를 붙이고 목차용 소제목 목록을 돌려준다."""
    heads = []
    def repl(m):
        hid = f"sec-{len(heads)+1}"
        heads.append(re.sub(r"<[^>]+>", "", m.group(1)))
        return f'<h2 id="{hid}">{m.group(1)}</h2>'
    return re.sub(r"<h2>(.*?)</h2>", repl, body_html, flags=re.S), heads

def insert_after_section(body_html, sec_no, snippet):
    """sec_no번째 h2 섹션 뒤(다음 h2 앞)에 snippet을 넣는다. 다음 h2가 없으면 끝에 붙인다."""
    if not snippet: return body_html
    marks = [m.start() for m in re.finditer(r'<h2 id="sec-', body_html)]
    if len(marks) > sec_no:
        pos = marks[sec_no]
        return body_html[:pos] + snippet + body_html[pos:]
    return body_html + snippet

# 관련 가이드: 같은 카테고리만 반복하지 않고 제목·요약의 주제어가 겹치는 글을 우선한다.
_STOPWORDS = set("그리고 그러나 하지만 때문 경우 위해 대해 대한 것이 있는 없는 같은 다른 모든 어떤 이런 그런 이번 기준 확인 비교 순서 정리 방법 글 차 자동차".split())
def _guide_tokens(text):
    return {w for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", text or "") if w not in _STOPWORDS}
_GUIDE_TOKENS = {x["id"]: _guide_tokens(x["title"] + " " + x["summary"]) for x in posts}
def related_guides(p, n=3):
    mine = _GUIDE_TOKENS[p["id"]]
    scored = []
    for x in posts:
        if x["id"] == p["id"]: continue
        overlap = len(mine & _GUIDE_TOKENS[x["id"]])
        scored.append((overlap * 3 + (1 if x["cat"] == p["cat"] else 0), x["date"], x["id"], x))
    scored.sort(key=lambda t: (t[0], t[1], t[2]), reverse=True)
    return [t[3] for t in scored[:n]]

for p in posts:
    # 가장 잘 맞는 1편은 본문 중간 인라인 카드로, 나머지 3편은 하단 관련 가이드로(중복 없음)
    rel_all = related_guides(p, 4)
    inline_guide = rel_all[0] if rel_all else None
    rel = rel_all[1:4]
    url = f"{BASE}/posts/{p['id']}/"
    img_abs = f"{BASE}/{p['img']}" if p.get("img") else ""
    og_wh = og_image_size_tags(p.get("img", ""))
    alt = p["alt"]
    ld = {
        "@type": "BlogPosting",
        "headline": p["title"], "description": p["summary"],
        "datePublished": p["date"], "dateModified": post_lastmod(p),
        "author": {"@id": BASE+"/#editorial"},
        "publisher": {"@id": BASE+"/#org"},
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "articleSection": p["cat"], "inLanguage": "ko",
    }
    all_imgs = ([img_abs] if img_abs else []) + [f"{BASE}/{s}" for s in body_images(p["body"])]
    if all_imgs:
        ld["image"] = all_imgs
    graph=[ORG,EDITORIAL,ld,
      {"@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"홈","item":BASE+"/"},
        {"@type":"ListItem","position":2,"name":p["cat"],"item":f"{BASE}/category/{CAT_SLUG.get(p['cat'],'')}/"},
        {"@type":"ListItem","position":3,"name":p["title"],"item":url}]}]
    faqs=extract_faqs(p["body"])
    if faqs:
        graph.append({"@type":"FAQPage","mainEntity":[
          {"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":re.sub(r"==(.+?)==",r"\1",a)}} for q,a in faqs]})
    ld_json = json.dumps({"@context":"https://schema.org","@graph":graph}, ensure_ascii=False)
    figure = ""
    if p.get("img"):
        figure = (f'<figure>{picture(p["img"],"../../",alt,loading="eager",extra=" fetchpriority=\"high\"")}'
                  f'<figcaption>{esc(p.get("src", ""))}</figcaption></figure>')
    related = "".join(
        f'<a href="../{r["id"]}/" data-track="related_click" data-position="bottom"><span style="color:inherit;font-size:15px;white-space:normal">{esc(r["title"])}</span>'
        f'<span>{esc(r["cat"])}</span></a>' for r in rel)
    body_html, heads = add_h2_ids(render_body(p["body"]))
    lastmod = post_lastmod(p)
    # 기준일: 요약·본문에 명시된 '기준일 YYYY-MM-DD' / 'YYYY-MM-DD 기준'을 우선 쓰고, 없으면 글 날짜
    _full = p["summary"] + "\n" + "\n".join(p["body"])
    _dm = re.search(r"기준일\s*(\d{4}-\d{2}-\d{2})|(\d{4}-\d{2}-\d{2})\s*기준", _full)
    base_date = (_dm.group(1) or _dm.group(2)) if _dm else lastmod
    source_count = sum(len(LINK_RE.findall(t)) for t in p["body"])
    trust_badges = [f'<span class="trust-badge">기준일 {base_date}</span>']
    if source_count:
        trust_badges.append(f'<span class="trust-badge">공식 출처 링크 {source_count}개</span>')
    trust_badges.append('<a class="trust-badge" href="../../about/">편집 원칙</a>')
    trust_row = ('<div class="trust-row">' + "".join(trust_badges) + '</div>'
                 '<p class="trust-note">제조사 공식 발표·공공기관 자료를 기준으로 정리했습니다. '
                 '가격·시세는 기준일 현재 참고용이며, 계약 전 공식 가격표를 다시 확인하세요.</p>')
    # 1초 핵심 요약 카드: 글의 실제 메타데이터(분류·기준일·분량·소제목·출처 링크 수)만으로 만든 중립 배지.
    # 점수·등급처럼 보이는 값은 만들지 않고, 확인 가능한 사실만 신호등 톤으로 보여 준다.
    if source_count >= 2:
        qs_pill = f'<span class="qs-pill tone-good">공식 출처 {source_count}개 확인</span>'
    elif source_count == 1:
        qs_pill = '<span class="qs-pill tone-mild">공식 출처 1개 확인</span>'
    else:
        qs_pill = '<span class="qs-pill tone-cool">편집팀 정리</span>'
    qs_chars = sum(len(t) for t in p["body"])
    qs_date_sub = "본문에 명시된 기준일" if _dm else "발행일 기준"
    qs_metrics = (
        f'<a class="qs-metric d-cool" href="../../category/{CAT_SLUG.get(p["cat"], "")}/">'
        f'<span class="qs-label">주제</span><strong class="qs-value">{esc(p["cat"])}</strong>'
        f'<span class="qs-sub">같은 분야 글 보기</span></a>'
        f'<div class="qs-metric d-good"><span class="qs-label">기준일</span>'
        f'<strong class="qs-value">{esc(base_date)}</strong><span class="qs-sub">{qs_date_sub}</span></div>'
        f'<div class="qs-metric d-mild"><span class="qs-label">분량</span>'
        f'<strong class="qs-value">{p["read"]}분 읽기</strong><span class="qs-sub">소제목 {len(heads)}개 · 약 {qs_chars:,}자</span></div>'
        f'<div class="qs-metric d-{"good" if source_count else "fair"}"><span class="qs-label">공식 출처</span>'
        f'<strong class="qs-value">{source_count}개</strong><span class="qs-sub">본문 링크 기준</span></div>'
    )
    qs_chips = ""
    if heads:
        qs_chips = ('<div class="qs-chips"><span class="qs-chips-label">핵심 항목</span>'
                    + "".join(f'<a class="qs-chip" href="#sec-{i+1}">{esc(h)}</a>' for i, h in enumerate(heads[:3]))
                    + '</div>')
    qs_card = (f'<section class="qs-card" aria-label="1초 핵심 요약"><div class="qs-head">'
               f'<h2 class="qs-title">1초 핵심 요약</h2>{qs_pill}</div>'
               f'<p class="qs-lead">{esc(p["summary"])}</p>'
               f'<div class="qs-grid">{qs_metrics}</div>{qs_chips}</section>')
    toc = ('<nav class="toc" aria-label="이 글의 목차"><div class="toc-title">이 글에서 확인할 것</div><ol>'
           + "".join(f'<li><a href="#sec-{i+1}">{h}</a></li>' for i, h in enumerate(heads))
           + '</ol></nav>') if heads else ""
    inline_html = ""
    if inline_guide:
        inline_html = (f'<aside class="inline-guide"><span class="inline-tag">이어서 읽을 가이드</span>'
                       f'<a href="../{inline_guide["id"]}/" data-track="related_click" data-position="inline">'
                       f'<strong>{esc(inline_guide["title"])}</strong>'
                       f'<span>{esc(inline_guide["summary"])}</span></a></aside>')
    body = insert_after_section(body_html, 2, inline_html)
    next_step = (
        '<section class="next-step" aria-label="유지비·구매 가이드·소식"><h2>이어서 확인할 가이드</h2>'
        '<p class="next-sub">이 글과 함께 보면 판단이 쉬워지는 기준을 모았습니다.</p>'
        '<div class="next-grid">'
        '<a class="next-card" href="../../calculator/" data-track="next_step_click"><strong>유지비 비교 계산기</strong><span>내연기관 vs 전기차 1년 비용</span></a>'
        '<a class="next-card" href="../../category/car-info/" data-track="next_step_click"><strong>유지비·세금·보험</strong><span>연비·자동차세·보유 비용 기준</span></a>'
        '<a class="next-card" href="../../category/buying-guide/" data-track="next_step_click"><strong>신차 구매 체크리스트</strong><span>견적·할인·출고 기간 확인 순서</span></a>'
        '<a class="next-card" href="../../#suggestSec" data-track="next_step_click"><strong>글감 제안·정정 요청</strong><span>궁금한 주제를 남겨 주세요</span></a>'
        '</div>'
        '<p class="next-rss">새 글 소식은 <a href="../../rss.xml">RSS 피드</a>에서 받아볼 수 있습니다.</p>'
        '</section>'
    )
    # GTM dataLayer 이벤트: 관련 가이드·외부 출처·다음 단계 클릭, 링크 복사
    post_script = ('<script>(function(){window.dataLayer=window.dataLayer||[];'
        'document.querySelectorAll("[data-track]").forEach(function(el){'
        'el.addEventListener("click",function(){window.dataLayer.push({event:el.getAttribute("data-track"),'
        'post_id:%d,link_url:el.getAttribute("href")||"",'
        'link_text:(el.textContent||"").trim().slice(0,80),'
        'position:el.getAttribute("data-position")||""});});});'
        'var b=document.getElementById("copyLinkBtn");'
        'if(b){b.addEventListener("click",function(){'
        'var ok=function(){window.dataLayer.push({event:"copy_link",post_id:%d,page_path:location.pathname});};'
        'if(navigator.clipboard&&navigator.clipboard.writeText){'
        'navigator.clipboard.writeText(location.href).then(ok,function(){});}else{ok();}'
        'b.textContent="링크 복사됐어요";});}'
        '})();</script>') % (p["id"], p["id"])
    _nav_cats=[("전체","posts"),("수입차소식","category/imported"),("국산차소식","category/domestic"),("신차구매 가이드","category/buying-guide"),("자동차정보","category/car-info"),("중고차정보","category/used-car"),("블로그소식","category/blog-news")]
    _cur="category/"+CAT_SLUG.get(p['cat'],'')
    post_nav='<span class="nav-wrap"><button class="nav-arrow nav-prev" aria-label="메뉴 이전">‹</button><nav class="main-nav" aria-label="메인 메뉴">'+"".join(f'<a class="{"active" if slug==_cur else ""}" href="../../{slug}/">{name}</a>' for name,slug in _nav_cats)+'</nav><button class="nav-arrow nav-next" aria-label="메뉴 다음">›</button></span>'
    page = f"""<!DOCTYPE html>
<html lang="ko" data-theme="dark">
<head>
<script>try{var t=localStorage.getItem('drivenote-theme');if(t)document.documentElement.dataset.theme=t;}catch(e){}</script>
{GTM_HEAD}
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
<meta property="og:locale" content="ko_KR">
<meta property="og:image" content="{img_abs}">{og_wh}
<meta property="article:published_time" content="{p['date']}">
<meta property="article:modified_time" content="{lastmod}">
<meta property="article:section" content="{esc(p['cat'])}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(p['title'])}">
<meta name="twitter:description" content="{esc(p['summary'])}">
<meta name="twitter:image" content="{img_abs}">
<script type="application/ld+json">{ld_json}</script>
<style>{CSS}</style>
</head>
<body>
{GTM_BODY}
<header><div class="header-in wide">
<a class="logo" href="../../">DRIVENOTE<span class="badge">블로그</span></a>
{post_nav}
</div></header>
<main>
<article>
<a class="back-top" href="../../category/{CAT_SLUG.get(p['cat'],'')}/">← {esc(p['cat'])} 목록으로</a><br>
<a class="cat-badge" href="../../category/{CAT_SLUG.get(p['cat'],'')}/">{esc(p['cat'])}</a>
<h1>{esc(p['title'])}</h1>
<div class="meta">드라이브노트 편집팀 · 발행 <time datetime="{p['date']}">{p['date']}</time> · 수정 <time datetime="{lastmod}">{lastmod}</time> · {p['read']}분 읽기</div>
{qs_card}
{trust_row}
{toc}
{figure}
<div class="body">{body}</div>
</article>
<section class="cta"><h2>차 고르기, 숫자부터 확인하세요</h2><p>가격·제원·보조금은 기준일에 따라 달라집니다. 계약 전 제조사 공식 가격표로 다시 확인하세요.</p><a href="../../category/{CAT_SLUG.get(p['cat'],'')}/" data-track="category_click">{esc(p['cat'])} 글 더 보기</a><button type="button" id="copyLinkBtn">이 글 링크 복사</button></section>
<section class="related"><h2>관련 가이드</h2>{related}</section>
{next_step}
<a class="back" href="../../">← DRIVENOTE 홈으로 돌아가기</a>
</main>
<footer><div class="footer-in">
<a href="../../">DRIVENOTE</a> · 좋은 차보다, 나에게 맞는 차를 고르는 법<br>
사진은 제조사 공식 이미지만 사용하며, 기자 촬영 사진은 사용하지 않습니다. 번호판이 보이는 사진은 가리고 모든 사진에 출처를 표기합니다.<br>
© 2026 DRIVENOTE · car.grepmoney.com · <a href="https://grepmoney.com/">그렙머니</a> · <a href="../../calculator/">유지비 계산기</a> · <a href="../../about/">소개</a> · <a href="../../contact/">문의</a> · <a href="../../privacy/">개인정보처리방침</a>
</div></footer>
{post_script}
</body>
</html>
"""
    d = SITE / "posts" / str(p["id"])
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(page, encoding="utf-8")


# ---- 정적 페이지: 글 목록/카테고리/소개/문의/개인정보 ----
STATIC_OG_IMG = "images/bmw-x5.jpg"

def static_page(path, title, desc, body_html, depth=1, crumbs=None, items=None):
    url=f"{BASE}/{path}"
    rel="../"*depth
    crumbs = crumbs or [("홈", BASE+"/"), (title, url)]
    bc_id = url + "#breadcrumb"
    web_page = {"@type":"WebPage","name":title,"description":desc,"url":url,"inLanguage":"ko",
                "breadcrumb":{"@id":bc_id},
                "isPartOf":{"@type":"WebSite","name":"DRIVENOTE","url":BASE+"/","publisher":{"@id":BASE+"/#org"}}}
    graph = [ORG, web_page, {"@type":"BreadcrumbList","@id":bc_id,"itemListElement":[
        {"@type":"ListItem","position":i+1,"name":n,"item":u} for i,(n,u) in enumerate(crumbs)]}]
    if items is not None:
        graph.append({"@type":"ItemList","name":title,"numberOfItems":len(items),
            "itemListOrder":"https://schema.org/ItemListOrderDescending",
            "itemListElement":[{"@type":"ListItem","position":i+1,"url":f"{BASE}/posts/{p['id']}/","name":p["title"]}
                               for i,p in enumerate(items)]})
    main_nav = ""
    if True:
        _cats=[("전체","posts"),("수입차소식","category/imported"),("국산차소식","category/domestic"),("신차구매 가이드","category/buying-guide"),("자동차정보","category/car-info"),("중고차정보","category/used-car"),("블로그소식","category/blog-news")]
        _cur = path.rstrip("/")
        main_nav = '<span class="nav-wrap"><button class="nav-arrow nav-prev" aria-label="메뉴 이전">‹</button><nav class="main-nav" aria-label="메인 메뉴">'+"".join(
            f'<a class="{"active" if slug==_cur else ""}" href="{rel}{slug}/">{name}</a>' for name,slug in _cats)+'</nav><button class="nav-arrow nav-next" aria-label="메뉴 다음">›</button></span>'
    og_wh = og_image_size_tags(STATIC_OG_IMG)
    page=f"""<!DOCTYPE html>
<html lang="ko" data-theme="dark"><head>
<script>try{var t=localStorage.getItem('drivenote-theme');if(t)document.documentElement.dataset.theme=t;}catch(e){}</script>
{GTM_HEAD}
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)} | DRIVENOTE</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<link rel="icon" type="image/svg+xml" href="{rel}favicon.svg">
<link rel="alternate" type="application/rss+xml" title="DRIVENOTE RSS" href="{rel}rss.xml">
<meta property="og:type" content="website"><meta property="og:site_name" content="DRIVENOTE">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}"><meta property="og:locale" content="ko_KR"><meta property="og:image" content="{BASE}/{STATIC_OG_IMG}">{og_wh}
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{json.dumps({"@context":"https://schema.org","@graph":graph},ensure_ascii=False)}</script>
<style>{CSS}</style></head><body>
{GTM_BODY}
<header><div class="header-in{" wide" if items is not None else ""}"><a class="logo" href="{rel}">DRIVENOTE<span class="badge">블로그</span></a>
{main_nav}</div></header>
<main{" class=\"wide\"" if items is not None else ""}>{body_html}
<a class="back" href="{rel}">← DRIVENOTE 홈으로 돌아가기</a></main>
<footer><div class="footer-in{" wide" if items is not None else ""}"><a href="{rel}">DRIVENOTE</a> · 좋은 차보다, 나에게 맞는 차를 고르는 법<br>
© 2026 DRIVENOTE · car.grepmoney.com · <a href="https://grepmoney.com/">그렙머니</a> · <a href="{rel}calculator/">유지비 계산기</a> · <a href="{rel}about/">소개</a> · <a href="{rel}contact/">문의</a> · <a href="{rel}privacy/">개인정보처리방침</a>
</div></footer></body></html>
"""
    d=SITE/path; d.mkdir(parents=True,exist_ok=True)
    (d/"index.html").write_text(page,encoding="utf-8")
    return url

# ---- 자동차 유지비 계산기 (/calculator/): 100% 클라이언트 계산 정적 도구 페이지 ----
CALC_TITLE = "자동차 유지비 계산기: 내연기관차 vs 전기차 연간 비용 비교"
CALC_DESC = ("월 주행거리·연비·유가·충전요금을 넣으면 내연기관차와 전기차의 1년 에너지비와 "
             "세금·보험 등 고정비를 나란히 비교하는 무료 계산기입니다. 입력값은 브라우저 안에서만 계산됩니다.")
CALC_FAQS = [
    ("전기차가 유지비가 정말 더 싼가요?",
     "에너지비만 보면 같은 주행거리에서 전기차가 낮게 나오는 경우가 많습니다. 다만 차량 가격·감가, "
     "보험료, 타이어·정비비, 충전 환경에 따라 실제 부담은 달라집니다. 이 계산기는 에너지비와 세금·보험 등 "
     "연간 고정비만 단순 비교합니다."),
    ("기본값은 어떤 기준인가요?",
     "월 1,200km, 복합연비 13km/L, 휘발유 1,650원/L, 전비 5.5km/kWh, 충전요금 300원/kWh처럼 "
     "단순 참고용 예상치를 넣어 두었습니다. 실제 금액은 차량 표시값·주유 영수증·보험 및 세금 고지서의 "
     "숫자로 바꿔 주세요."),
    ("완속·급속 충전요금이 다른데 어떻게 넣나요?",
     "주로 이용하는 충전 방식의 평균 단가를 넣으세요. 완속과 급속 요금이 다르면 실제로 더 많이 쓰는 "
     "요금에 가깝게 넣으면 됩니다."),
]

def calculator_page():
    url = BASE + "/calculator/"
    faq_ld = {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
        for q, a in CALC_FAQS]}
    graph = [ORG,
             {"@type": "WebPage", "@id": url + "#webpage", "name": CALC_TITLE, "description": CALC_DESC,
              "url": url, "inLanguage": "ko",
              "breadcrumb": {"@id": url + "#breadcrumb"},
              "isPartOf": {"@type": "WebSite", "name": "DRIVENOTE", "url": BASE + "/",
                           "publisher": {"@id": BASE + "/#org"}}},
             {"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": [
                 {"@type": "ListItem", "position": 1, "name": "홈", "item": BASE + "/"},
                 {"@type": "ListItem", "position": 2, "name": "유지비 계산기", "item": url}]},
             faq_ld]
    ld_json = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)
    og_wh = og_image_size_tags(STATIC_OG_IMG)
    faq_html = "".join(f"<dt>{esc(q)}</dt><dd>{esc(a)}</dd>" for q, a in CALC_FAQS)
    _kw = ("유지비", "전기차", "자동차세", "보험", "연비", "보조금")
    _rel = [p for p in posts if any(k in p["title"] or k in p["summary"] for k in _kw)][:2]
    rel_html = "".join(
        f'<li><a href="../posts/{p["id"]}/" data-track="next_step_click">{esc(p["title"])}</a></li>' for p in _rel)
    calc_css = """
:root{--bg:#faf6ec;--surface:#fff;--surface2:#f1ead9;--text:#111827;--muted:#64748b;--border:#e7ddc8;--accent:#2563eb;--accent-soft:#e8effe;--shadow:0 8px 28px rgba(15,23,42,.09)}
html[data-theme="dark"]{--bg:#070b12;--surface:#0e141f;--surface2:#151e2c;--text:#f4f7fb;--muted:#9aa8ba;--border:#223047;--accent:#e6d7b8;--accent-soft:#2e281a;--shadow:0 10px 30px rgba(0,0,0,.32)}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"Pretendard","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;background:var(--bg);color:var(--text);line-height:1.7}
a{color:inherit;text-decoration:none}
button{font:inherit;cursor:pointer;background:none;border:none;color:inherit}
header{position:sticky;top:0;z-index:10;border-bottom:1px solid var(--border);background:color-mix(in srgb,var(--bg) 92%,transparent);backdrop-filter:blur(12px)}
.header-in{max-width:820px;margin:0 auto;padding:13px 20px;display:flex;align-items:center;gap:10px}
.logo{font-weight:900;font-size:20px;letter-spacing:.4px;white-space:nowrap}
.logo .badge{background:#e6d7b8;color:#111827;font-size:11px;font-weight:700;padding:2px 8px;border-radius:99px;vertical-align:middle;margin-left:6px}
.home-link{margin-left:auto;font-size:13.5px;font-weight:700;color:var(--muted);border:1px solid var(--border);padding:7px 14px;border-radius:99px}
.icon-btn{width:36px;height:36px;border-radius:50%;display:grid;place-items:center;background:var(--surface2);border:1px solid var(--border);flex:none}
.icon-btn svg{width:18px;height:18px;stroke:var(--text);fill:none;stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round}
main{max-width:820px;margin:0 auto;padding:32px 20px 60px}
.crumbs{font-size:12.5px;color:var(--muted);margin-bottom:12px}
.crumbs a{text-decoration:underline;text-underline-offset:3px}
.cat-badge{display:inline-block;font-size:12px;font-weight:800;color:var(--accent);background:var(--accent-soft);padding:3px 10px;border-radius:99px}
h1{font-size:clamp(26px,4.5vw,36px);line-height:1.3;letter-spacing:-.02em;margin:12px 0 10px;font-weight:900}
.summary{font-size:16px;color:var(--muted);margin:0 0 14px;word-break:keep-all}
.trust-row{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 22px}
.trust-badge{display:inline-flex;align-items:center;gap:4px;font-size:12.5px;font-weight:700;color:var(--muted);background:var(--surface2);border:1px solid var(--border);padding:4px 10px;border-radius:99px}
.trust-badge.warm{color:#b45309;background:rgba(245,158,11,.14);border-color:rgba(245,158,11,.38)}
html[data-theme="dark"] .trust-badge.warm{color:#fbbf24}
a.trust-badge:hover{border-color:var(--accent);color:var(--accent)}
.calc-card,.result-card{background:var(--surface);border:1px solid var(--border);border-radius:18px;box-shadow:var(--shadow)}
.calc-card{padding:20px 18px 12px}
.result-card{padding:20px 18px;margin-top:18px}
.calc-block{padding:14px 0 10px;border-top:1px dashed var(--border)}
.calc-block:first-child{border-top:0;padding-top:0}
.calc-block h2{font-size:16px;font-weight:850;display:flex;align-items:center;gap:8px}
.calc-block h2 .n{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:50%;font-size:12px;font-weight:900;background:var(--accent-soft);color:var(--accent);flex:none}
.calc-block p.hint{font-size:12.5px;color:var(--muted);margin:2px 0 8px}
.fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:8px 0 4px}
.fields.three{grid-template-columns:repeat(3,minmax(0,1fr))}
.field{display:flex;flex-direction:column;gap:5px;min-width:0}
.field label{font-size:12.5px;font-weight:700;color:var(--muted)}
.field .inp{display:flex;align-items:center;gap:6px;border:1px solid var(--border);border-radius:12px;background:var(--surface2);padding:0 12px}
.field .inp:focus-within{border-color:var(--accent)}
.field input{flex:1;min-width:0;width:100%;border:0;background:transparent;color:var(--text);font:inherit;font-weight:800;font-size:17px;padding:11px 0;outline:none;font-variant-numeric:tabular-nums}
.field .unit{font-size:12.5px;font-weight:700;color:var(--muted);white-space:nowrap}
.calc-actions{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;padding:12px 0 8px}
.calc-actions p{font-size:12px;color:var(--muted)}
.reset-btn{font-size:12.5px;font-weight:700;border:1px solid var(--border);border-radius:99px;padding:7px 14px;color:var(--muted)}
.reset-btn:hover{border-color:var(--accent);color:var(--accent)}
.res-head{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:6px}
.res-head h2{font-size:17px;font-weight:850}
.pill{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;font-weight:800;padding:5px 12px;border-radius:999px;white-space:nowrap}
.pill::before{content:"";width:8px;height:8px;border-radius:50%;background:currentColor;flex:none}
.pill.tone-good{background:rgba(34,197,94,.15);color:#15803d}
.pill.tone-warm{background:rgba(245,158,11,.16);color:#b45309}
.pill.tone-cool{background:var(--accent-soft);color:var(--accent)}
.pill.tone-fair{background:var(--surface2);color:var(--muted)}
html[data-theme="dark"] .pill.tone-good{background:rgba(34,197,94,.16);color:#4ade80}
html[data-theme="dark"] .pill.tone-warm{background:rgba(245,158,11,.16);color:#fbbf24}
.res-lead{font-size:13.5px;color:var(--muted);margin:0 0 14px;word-break:keep-all}
.res-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-bottom:14px}
.res-metric{background:var(--surface2);border-radius:13px;padding:11px 12px;display:flex;flex-direction:column;gap:2px;min-width:0}
.res-metric span{font-size:11.5px;color:var(--muted)}
.res-metric strong{font-size:16.5px;font-weight:850;letter-spacing:-.02em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-variant-numeric:tabular-nums}
.res-metric strong.good{color:#15803d}
html[data-theme="dark"] .res-metric strong.good{color:#4ade80}
.res-metric strong.warm{color:#b45309}
html[data-theme="dark"] .res-metric strong.warm{color:#fbbf24}
.res-metric small{font-size:11px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tbl-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch;border:1px solid var(--border);border-radius:14px;background:var(--surface)}
table{width:100%;border-collapse:collapse;min-width:520px;font-size:14px;line-height:1.55}
caption{caption-side:top;text-align:left;font-size:13px;font-weight:700;color:var(--muted);padding:11px 13px 8px}
th,td{padding:10px 12px;border-top:1px solid var(--border);text-align:left;white-space:nowrap;font-variant-numeric:tabular-nums}
thead th{background:var(--surface2);font-weight:800;border-top:0}
tbody th{font-weight:700}
tbody td small{display:block;font-size:11px;color:var(--muted);font-weight:600}
tbody tr.sum th,tbody tr.sum td{font-weight:850}
tbody tr.sum th{color:var(--accent)}
.res-note{font-size:12px;line-height:1.65;color:var(--muted);margin-top:12px;word-break:keep-all}
.calc-faq{margin-top:34px}
.calc-faq h2{font-size:19px;font-weight:850;margin-bottom:8px}
.calc-faq dt{font-size:15px;font-weight:800;margin-top:14px}
.calc-faq dd{font-size:14px;color:var(--muted);margin:4px 0 0;word-break:keep-all}
.calc-info{margin-top:28px;border-top:1px solid var(--border);padding-top:18px}
.calc-info h2{font-size:16.5px;font-weight:850;margin-bottom:8px}
.calc-info ul{padding-left:18px;color:var(--muted);font-size:13.5px;display:grid;gap:4px}
.calc-info a{color:var(--accent);text-decoration:underline;text-underline-offset:3px}
.back{display:inline-block;margin-top:30px;font-weight:700;font-size:14px;border:1px solid var(--border);padding:10px 20px;border-radius:99px}
footer{border-top:1px solid var(--border);background:var(--surface);margin-top:46px}
.footer-in{max-width:820px;margin:0 auto;padding:24px 20px;color:var(--muted);font-size:12.5px}
footer a{font-weight:800;color:var(--text)}
@media(max-width:620px){.fields,.fields.three{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.field input{font-size:16px}.res-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.calc-card,.result-card{padding:16px 14px}}
"""
    calc_js = """
(function(){
  var DEFAULTS={drive:1200,years:5,iceEff:13,fuelPrice:1650,iceFixed:900000,evEff:5.5,elecPrice:300,evFixed:800000};
  var IDS=Object.keys(DEFAULTS);
  var $=function(id){return document.getElementById(id);};
  var fmt=function(n){return Math.round(n).toLocaleString('ko-KR');};
  var won=function(n){return fmt(n)+'원';};
  function num(id){var v=parseFloat($(id).value);return isFinite(v)&&v>=0?v:0;}
  function compute(v){
    var years=Math.max(1,v.years||1);
    var annual=v.drive*12;
    var iceE=v.iceEff>0?annual/v.iceEff*v.fuelPrice:null;
    var evE=v.evEff>0?annual/v.evEff*v.elecPrice:null;
    var iceT=iceE===null?null:iceE+v.iceFixed;
    var evT=evE===null?null:evE+v.evFixed;
    var diff=(iceT===null||evT===null)?null:iceT-evT;
    return {annual:annual,years:years,
      iceEnergy:iceE,evEnergy:evE,iceTotal:iceT,evTotal:evT,diff:diff,
      icePer100:(iceE===null||!annual)?null:iceE/annual*100,
      evPer100:(evE===null||!annual)?null:evE/annual*100,
      icePeriod:iceT===null?null:iceT*years,evPeriod:evT===null?null:evT*years};
  }
  function cellDiff(d){
    if(d===null||!isFinite(d)||Math.round(d)===0) return '-';
    var label=d>0?'전기차 저렴':'내연기관차 저렴';
    return fmt(d)+'원<small>'+label+'</small>';
  }
  function render(v){
    var r=compute(v);
    var pill=$('verdictPill'), lead=$('verdictLead');
    var ok=r.diff!==null&&isFinite(r.diff);
    var base=ok?Math.max(r.iceTotal,r.evTotal):0;
    if(!ok){pill.className='pill tone-cool';pill.textContent='연비·전비를 1 이상 입력해 주세요';}
    else if(Math.abs(r.diff)<base*0.01){pill.className='pill tone-cool';pill.textContent='1년 비용이 거의 같아요';}
    else if(r.diff>0){pill.className='pill tone-good';pill.textContent='전기차가 1년에 '+won(r.diff)+' 저렴';}
    else{pill.className='pill tone-warm';pill.textContent='내연기관차가 1년에 '+won(-r.diff)+' 저렴';}
    if(ok&&Math.abs(r.diff)>=base*0.01){
      lead.textContent='월 '+fmt(v.drive)+'km(연 '+fmt(r.annual)+'km) 기준, '+r.years+'년 누적 차이는 '+won(Math.abs(r.diff)*r.years)+'입니다. 차량 가격·감가·정비비는 제외한 단순 참고용 예상치입니다.';
    }else if(ok){
      lead.textContent='입력한 조건에서는 1년 비용 차이가 거의 없습니다. 단순 참고용 예상치입니다.';
    }else{
      lead.textContent='연비나 전비가 0이면 에너지비를 계산할 수 없습니다.';
    }
    var dcls=ok?(r.diff>0?'good':'warm'):'';
    $('mIce').textContent=r.iceTotal===null?'-':won(r.iceTotal);
    $('mIceSub').textContent=r.iceTotal===null?'연비를 확인해 주세요':'에너지 '+won(r.iceEnergy)+' + 고정비 '+won(v.iceFixed);
    $('mEv').textContent=r.evTotal===null?'-':won(r.evTotal);
    $('mEvSub').textContent=r.evTotal===null?'전비를 확인해 주세요':'에너지 '+won(r.evEnergy)+' + 고정비 '+won(v.evFixed);
    $('mDiff').textContent=ok?won(Math.abs(r.diff)):'-';
    $('mDiff').className=dcls;
    $('mDiffSub').textContent=ok?(Math.abs(r.diff)<base*0.01?'거의 같음':(r.diff>0?'전기차가 저렴':'내연기관차가 저렴')):'-';
    $('mPer').textContent=ok?won(Math.abs(r.diff)*r.years):'-';
    $('mPer').className=dcls;
    $('mPerSub').textContent=r.years+'년 단순 합산';
    $('tAnnual').textContent=fmt(r.annual)+'km';
    $('tIceRate').textContent=fmt(v.fuelPrice)+'원/L';
    $('tEvRate').textContent=fmt(v.elecPrice)+'원/kWh';
    $('tIce100').textContent=r.icePer100===null?'-':won(r.icePer100);
    $('tEv100').textContent=r.evPer100===null?'-':won(r.evPer100);
    $('tD100').innerHTML=cellDiff(r.icePer100===null||r.evPer100===null?null:r.icePer100-r.evPer100);
    $('tIceE').textContent=r.iceEnergy===null?'-':won(r.iceEnergy);
    $('tEvE').textContent=r.evEnergy===null?'-':won(r.evEnergy);
    $('tDE').innerHTML=cellDiff(r.iceEnergy===null||r.evEnergy===null?null:r.iceEnergy-r.evEnergy);
    $('tIceF').textContent=won(v.iceFixed);
    $('tEvF').textContent=won(v.evFixed);
    $('tDF').innerHTML=cellDiff(v.iceFixed-v.evFixed);
    $('tIceT').textContent=r.iceTotal===null?'-':won(r.iceTotal);
    $('tEvT').textContent=r.evTotal===null?'-':won(r.evTotal);
    $('tDT').innerHTML=cellDiff(r.diff);
    $('tIceP').textContent=r.icePeriod===null?'-':won(r.icePeriod);
    $('tEvP').textContent=r.evPeriod===null?'-':won(r.evPeriod);
    $('tDP').innerHTML=cellDiff(ok?r.diff*r.years:null);
    $('tIceM').textContent=r.iceTotal===null?'-':won(r.iceTotal/12);
    $('tEvM').textContent=r.evTotal===null?'-':won(r.evTotal/12);
    $('tDM').innerHTML=cellDiff(ok?r.diff/12:null);
    $('tCap').textContent=String(r.years)+'년 기준 비교 (연 주행 '+fmt(r.annual)+'km)';
    return r;
  }
  function read(){
    var v={};IDS.forEach(function(id){v[id]=num(id);});
    v.years=Math.max(1,Math.round(v.years));
    return v;
  }
  var timer=null;
  function schedule(){
    if(timer)clearTimeout(timer);
    timer=setTimeout(function(){
      var r=render(read());
      if(r.diff!==null){window.dataLayer=window.dataLayer||[];window.dataLayer.push({event:'calculator_calc',ice_annual:Math.round(r.iceTotal),ev_annual:Math.round(r.evTotal),annual_diff:Math.round(r.diff)});}
    },600);
  }
  IDS.forEach(function(id){$(id).addEventListener('input',schedule);});
  $('resetBtn').addEventListener('click',function(){IDS.forEach(function(id){$(id).value=DEFAULTS[id];});render(read());});
  document.querySelectorAll('[data-track]').forEach(function(el){
    el.addEventListener('click',function(){window.dataLayer=window.dataLayer||[];window.dataLayer.push({event:el.getAttribute('data-track'),page_path:location.pathname,link_url:el.getAttribute('href')||'',link_text:(el.textContent||'').trim().slice(0,80)});});
  });
  function setTheme(t){document.documentElement.dataset.theme=t;$('themeToggle').innerHTML=t==='dark'?'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>':'<svg viewBox="0 0 24 24"><path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/></svg>';try{localStorage.setItem('drivenote-theme',t);}catch(e){}}
  $('themeToggle').addEventListener('click',function(){setTheme(document.documentElement.dataset.theme==='dark'?'light':'dark');});
  var saved=null;try{saved=localStorage.getItem('drivenote-theme');}catch(e){}
  setTheme(saved||'dark');
  render(read());
})();
"""
    page = ("""<!DOCTYPE html>
<html lang="ko" data-theme="dark">
<head>
<script>try{var t=localStorage.getItem('drivenote-theme');if(t)document.documentElement.dataset.theme=t;}catch(e){}</script>
__GTM_HEAD__
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__ | DRIVENOTE</title>
<meta name="description" content="__DESC__">
<link rel="canonical" href="__URL__">
<link rel="icon" type="image/svg+xml" href="../favicon.svg">
<link rel="alternate" type="application/rss+xml" title="DRIVENOTE RSS" href="../rss.xml">
<meta property="og:type" content="website">
<meta property="og:site_name" content="DRIVENOTE">
<meta property="og:title" content="__TITLE__">
<meta property="og:description" content="__DESC__">
<meta property="og:url" content="__URL__">
<meta property="og:locale" content="ko_KR">
<meta property="og:image" content="__BASE__/__OGIMG__">__OGWH__
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">__LD__</script>
<style>__CSS__</style>
</head>
<body>
__GTM_BODY__
<header><div class="header-in">
<a class="logo" href="../">DRIVENOTE<span class="badge">도구</span></a>
<a class="home-link" href="../">홈으로</a>
<button class="icon-btn" id="themeToggle" type="button" aria-label="다크 모드 전환"></button>
</div></header>
<main>
<nav class="crumbs" aria-label="위치"><a href="../">홈</a> › <span>유지비 계산기</span></nav>
<span class="cat-badge">자동차 도구</span>
<h1>내연기관차 vs 전기차<br>연간 유지비 계산기</h1>
<p class="summary">월 주행거리와 연비·유가·충전요금을 넣으면 내연기관차와 전기차의 1년 에너지비와 세금·보험 등 고정비를 나란히 비교합니다. 입력값은 서버로 보내지 않고 브라우저 안에서만 계산합니다.</p>
<div class="trust-row"><span class="trust-badge warm">단순 참고용 예상치</span><span class="trust-badge">브라우저에서만 계산</span><span class="trust-badge">업데이트 2026-12-24</span><a class="trust-badge" href="../about/">편집 원칙</a></div>

<section class="calc-card" aria-label="유지비 입력">
<div class="calc-block">
<h2><span class="n">1</span>주행 조건</h2>
<div class="fields">
<div class="field"><label for="drive">월 평균 주행거리</label><div class="inp"><input id="drive" type="number" inputmode="numeric" min="0" step="50" value="1200"><span class="unit">km</span></div></div>
<div class="field"><label for="years">비교 기간</label><div class="inp"><input id="years" type="number" inputmode="numeric" min="1" max="20" step="1" value="5"><span class="unit">년</span></div></div>
</div>
</div>
<div class="calc-block">
<h2><span class="n">2</span>내연기관차</h2>
<p class="hint">차량 표시 복합연비와 주유소 가격을 넣으세요.</p>
<div class="fields">
<div class="field"><label for="iceEff">복합연비</label><div class="inp"><input id="iceEff" type="number" inputmode="decimal" min="0" step="0.1" value="13"><span class="unit">km/L</span></div></div>
<div class="field"><label for="fuelPrice">휘발유 가격</label><div class="inp"><input id="fuelPrice" type="number" inputmode="numeric" min="0" step="10" value="1650"><span class="unit">원/L</span></div></div>
<div class="field"><label for="iceFixed">1년 세금·보험 등 고정비</label><div class="inp"><input id="iceFixed" type="number" inputmode="numeric" min="0" step="10000" value="900000"><span class="unit">원</span></div></div>
</div>
</div>
<div class="calc-block">
<h2><span class="n">3</span>전기차</h2>
<p class="hint">차량 표시 전비와 주로 쓰는 충전요금을 넣으세요.</p>
<div class="fields">
<div class="field"><label for="evEff">전비</label><div class="inp"><input id="evEff" type="number" inputmode="decimal" min="0" step="0.1" value="5.5"><span class="unit">km/kWh</span></div></div>
<div class="field"><label for="elecPrice">충전 전기요금</label><div class="inp"><input id="elecPrice" type="number" inputmode="numeric" min="0" step="10" value="300"><span class="unit">원/kWh</span></div></div>
<div class="field"><label for="evFixed">1년 세금·보험 등 고정비</label><div class="inp"><input id="evFixed" type="number" inputmode="numeric" min="0" step="10000" value="800000"><span class="unit">원</span></div></div>
</div>
</div>
<div class="calc-actions"><p>기본값은 단순 참고용 예상치입니다. 실제 고지서·표시값으로 바꿔 보세요.</p><button class="reset-btn" id="resetBtn" type="button">기본값으로 되돌리기</button></div>
</section>

<section class="result-card" aria-label="비교 결과">
<div class="res-head"><h2>비교 결과</h2><span class="pill tone-fair" id="verdictPill" aria-live="polite">계산 중…</span></div><p class="res-lead" id="verdictLead" aria-live="polite"></p>
<div class="res-grid">
<div class="res-metric"><span>내연기관차 1년 합계</span><strong id="mIce">-</strong><small id="mIceSub"></small></div>
<div class="res-metric"><span>전기차 1년 합계</span><strong id="mEv">-</strong><small id="mEvSub"></small></div>
<div class="res-metric"><span>1년 차이</span><strong id="mDiff">-</strong><small id="mDiffSub"></small></div>
<div class="res-metric"><span>누적 차이</span><strong id="mPer">-</strong><small id="mPerSub"></small></div>
</div>
<div class="tbl-wrap"><table>
<caption id="tCap">비교</caption>
<thead><tr><th scope="col">항목</th><th scope="col">내연기관차</th><th scope="col">전기차</th><th scope="col">차이(내연−전기)</th></tr></thead>
<tbody>
<tr><th scope="row">연간 주행거리</th><td id="tAnnual">-</td><td>같음</td><td>-</td></tr>
<tr><th scope="row">에너지 단가</th><td id="tIceRate">-</td><td id="tEvRate">-</td><td>-</td></tr>
<tr><th scope="row">100km당 에너지비</th><td id="tIce100">-</td><td id="tEv100">-</td><td id="tD100">-</td></tr>
<tr><th scope="row">1년 에너지비</th><td id="tIceE">-</td><td id="tEvE">-</td><td id="tDE">-</td></tr>
<tr><th scope="row">1년 고정비(세금·보험 등)</th><td id="tIceF">-</td><td id="tEvF">-</td><td id="tDF">-</td></tr>
<tr class="sum"><th scope="row">1년 합계</th><td id="tIceT">-</td><td id="tEvT">-</td><td id="tDT">-</td></tr>
<tr class="sum"><th scope="row">누적 합계</th><td id="tIceP">-</td><td id="tEvP">-</td><td id="tDP">-</td></tr>
<tr><th scope="row">월 평균(1년 합계÷12)</th><td id="tIceM">-</td><td id="tEvM">-</td><td id="tDM">-</td></tr>
</tbody>
</table></div>
<p class="res-note">계산식: 연간 주행거리 = 월 주행거리 × 12 · 에너지비 = 연간 주행거리 ÷ 연비(전비) × 단가 · 합계 = 에너지비 + 고정비. 차량 구입 가격, 감가, 정비·타이어·소모품, 세금·보험료의 연도별 변동, 충전 손실은 반영하지 않았습니다. 기본값은 단순 참고용 예상치이므로 계약·예산 판단은 실제 고지서와 견적으로 확인하세요.</p>
</section>

<section class="calc-faq">
<h2>자주 묻는 질문</h2>
<dl>__FAQ__</dl>
</section>

<div class="calc-info">
<h2>같이 보면 좋은 글</h2>
<ul>
<li><a href="../category/car-info/" data-track="next_step_click">자동차정보: 유지비·세금·보험·소모품 기준</a></li>
<li><a href="../category/buying-guide/" data-track="next_step_click">신차구매 가이드: 견적·할인·출고 기간 확인 순서</a></li>
__REL__
</ul>
</div>
<a class="back" href="../">← DRIVENOTE 홈으로 돌아가기</a>
</main>
<footer><div class="footer-in">
<a href="../">DRIVENOTE</a> · 좋은 차보다, 나에게 맞는 차를 고르는 법<br>
© 2026 DRIVENOTE · car.grepmoney.com · <a href="https://grepmoney.com/">그렙머니</a> · <a href="../calculator/">유지비 계산기</a> · <a href="../about/">소개</a> · <a href="../contact/">문의</a> · <a href="../privacy/">개인정보처리방침</a>
</div></footer>
<script>__JS__</script>
</body>
</html>
""".replace("__GTM_HEAD__", GTM_HEAD).replace("__GTM_BODY__", GTM_BODY)
      .replace("__TITLE__", esc(CALC_TITLE)).replace("__DESC__", esc(CALC_DESC))
      .replace("__URL__", url).replace("__BASE__", BASE).replace("__OGIMG__", STATIC_OG_IMG)
      .replace("__OGWH__", og_wh).replace("__LD__", ld_json)
      .replace("__CSS__", calc_css).replace("__FAQ__", faq_html).replace("__REL__", rel_html)
      .replace("__JS__", calc_js))
    # JS 없이(크롤러·느린 연결)도 기본값 결과가 보이도록 초기 HTML에 기본값 계산 결과를 미리 채운다.
    # 계산 규칙은 페이지 안 스크립트의 compute()와 같다.
    D = dict(drive=1200, years=5, iceEff=13.0, fuelPrice=1650, iceFixed=900000, evEff=5.5, elecPrice=300, evFixed=800000)
    wonf = lambda n: f"{int(n + 0.5):,}원"
    _ann = D["drive"] * 12
    _ie = _ann / D["iceEff"] * D["fuelPrice"]
    _ve = _ann / D["evEff"] * D["elecPrice"]
    _it = _ie + D["iceFixed"]
    _vt = _ve + D["evFixed"]
    _df = _it - _vt
    _dcls = "good" if _df > 0 else "warm"
    _dsub = "전기차가 저렴" if _df > 0 else "내연기관차가 저렴"
    _pilltxt = (f"전기차가 1년에 {wonf(_df)} 저렴" if _df > 0 else f"내연기관차가 1년에 {wonf(-_df)} 저렴")
    _leadtxt = (f"월 {D['drive']:,}km(연 {_ann:,}km) 기준, {D['years']}년 누적 차이는 {wonf(abs(_df) * D['years'])}입니다. "
                "차량 가격·감가·정비비는 제외한 단순 참고용 예상치입니다.")
    _dc = lambda d: f"{int(d + 0.5):,}원<small>{_dsub}</small>"
    for _a, _b in [
        ('<span class="pill tone-fair" id="verdictPill" aria-live="polite">계산 중…</span>',
         f'<span class="pill tone-{_dcls}" id="verdictPill">{_pilltxt}</span>'),
        ('<p class="res-lead" id="verdictLead" aria-live="polite"></p>',
         f'<p class="res-lead" id="verdictLead" aria-live="polite">{_leadtxt}</p>'),
        ('<strong id="mIce">-</strong>', f'<strong id="mIce">{wonf(_it)}</strong>'),
        ('<small id="mIceSub"></small>', f'<small id="mIceSub">에너지 {wonf(_ie)} + 고정비 {wonf(D["iceFixed"])}</small>'),
        ('<strong id="mEv">-</strong>', f'<strong id="mEv">{wonf(_vt)}</strong>'),
        ('<small id="mEvSub"></small>', f'<small id="mEvSub">에너지 {wonf(_ve)} + 고정비 {wonf(D["evFixed"])}</small>'),
        ('<strong id="mDiff">-</strong>', f'<strong id="mDiff" class="{_dcls}">{wonf(abs(_df))}</strong>'),
        ('<small id="mDiffSub"></small>', f'<small id="mDiffSub">{_dsub}</small>'),
        ('<strong id="mPer">-</strong>', f'<strong id="mPer" class="{_dcls}">{wonf(abs(_df) * D["years"])}</strong>'),
        ('<small id="mPerSub"></small>', f'<small id="mPerSub">{D["years"]}년 단순 합산</small>'),
        ('<caption id="tCap">비교</caption>', f'<caption id="tCap">{D["years"]}년 기준 비교 (연 주행 {_ann:,}km)</caption>'),
        ('<td id="tAnnual">-</td>', f'<td id="tAnnual">{_ann:,}km</td>'),
        ('<td id="tIceRate">-</td>', f'<td id="tIceRate">{D["fuelPrice"]:,}원/L</td>'),
        ('<td id="tEvRate">-</td>', f'<td id="tEvRate">{D["elecPrice"]:,}원/kWh</td>'),
        ('<td id="tIce100">-</td>', f'<td id="tIce100">{wonf(_ie / _ann * 100)}</td>'),
        ('<td id="tEv100">-</td>', f'<td id="tEv100">{wonf(_ve / _ann * 100)}</td>'),
        ('<td id="tD100">-</td>', f'<td id="tD100">{_dc(_ie / _ann * 100 - _ve / _ann * 100)}</td>'),
        ('<td id="tIceE">-</td>', f'<td id="tIceE">{wonf(_ie)}</td>'),
        ('<td id="tEvE">-</td>', f'<td id="tEvE">{wonf(_ve)}</td>'),
        ('<td id="tDE">-</td>', f'<td id="tDE">{_dc(_ie - _ve)}</td>'),
        ('<td id="tIceF">-</td>', f'<td id="tIceF">{wonf(D["iceFixed"])}</td>'),
        ('<td id="tEvF">-</td>', f'<td id="tEvF">{wonf(D["evFixed"])}</td>'),
        ('<td id="tDF">-</td>', f'<td id="tDF">{_dc(D["iceFixed"] - D["evFixed"])}</td>'),
        ('<td id="tIceT">-</td>', f'<td id="tIceT">{wonf(_it)}</td>'),
        ('<td id="tEvT">-</td>', f'<td id="tEvT">{wonf(_vt)}</td>'),
        ('<td id="tDT">-</td>', f'<td id="tDT">{_dc(_df)}</td>'),
        ('<td id="tIceP">-</td>', f'<td id="tIceP">{wonf(_it * D["years"])}</td>'),
        ('<td id="tEvP">-</td>', f'<td id="tEvP">{wonf(_vt * D["years"])}</td>'),
        ('<td id="tDP">-</td>', f'<td id="tDP">{_dc(_df * D["years"])}</td>'),
        ('<td id="tIceM">-</td>', f'<td id="tIceM">{wonf(_it / 12)}</td>'),
        ('<td id="tEvM">-</td>', f'<td id="tEvM">{wonf(_vt / 12)}</td>'),
        ('<td id="tDM">-</td>', f'<td id="tDM">{_dc(_df / 12)}</td>'),
    ]:
        page = page.replace(_a, _b)
    d = SITE / "calculator"
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(page, encoding="utf-8")
    return url

def post_list(items, rel):
    def card(p):
        return (f'<a class="lux-card" href="{rel}posts/{p["id"]}/">'
          f'<span class="ph"><img src="{rel}{esc(p["img"])}" alt="{esc(p.get("alt",""))}" loading="lazy">'
          f'<span class="cap">{esc(p.get("src",""))}</span></span>'
          f'<span class="card-body"><span class="card-topline"><span class="cat-badge">{esc(p["cat"])}</span>'
          f'<span class="meta">{p["date"]} · {p.get("read","")}분 읽기</span></span>'
          f'<h3>{esc(p["title"])}</h3><span class="card-summary">{esc(p["summary"])}</span>'
          f'<span class="card-link">자세히 보기 →</span></span></a>')
    return '<div class="card-grid">'+"".join(card(p) for p in items)+"</div>"

extra_urls=[]
LATEST = max(post_lastmod(x) for x in posts)
extra_urls.append((static_page("posts/","전체 글 목록","드라이브노트 전체 글 목록",
  f"<h1>전체 글 목록</h1><p class=\"summary\">최신순 {len(posts)}편</p>"+post_list(posts,"../"),
  crumbs=[("홈", BASE+"/"), ("전체 글 목록", BASE+"/posts/")], items=posts),LATEST,"0.9"))
for name,slug,desc in CATS:
    items=[p for p in posts if p["cat"]==name]
    cat_last = max((post_lastmod(x) for x in items), default=LATEST)
    extra_urls.append((static_page(f"category/{slug}/",name,desc,
      f'<h1>{esc(name)}</h1><p class="summary">{esc(desc)}</p>'+post_list(items,"../../"),depth=2,
      crumbs=[("홈", BASE+"/"), (name, f"{BASE}/category/{slug}/")], items=items),cat_last,"0.8"))
extra_urls.append((static_page("about/","블로그 소개","드라이브노트 소개와 운영 원칙, 사진 출처 규칙",
  """<h1>블로그 소개</h1><div class="body">
  <p>드라이브노트는 수입차·국산차 신차 소식부터 신차 구매 가이드, 자동차정보, 중고차 시세와 감가까지, 차를 고르는 순간에 필요한 판단 기준을 정리하는 블로그입니다.</p>
  <h2>운영 원칙</h2><p>가격·제원·출시 일정은 제조사 공식 발표와 공공기관 안내를 기준으로 쓰고 확인 시점을 함께 적습니다. 시세·할인처럼 시점마다 달라지는 숫자는 단정하지 않고 판단 기준과 확인 순서를 알려드립니다. 특정 제조사나 업체를 편들지 않고 차급·방식·조건으로 비교합니다.</p>
  <h2>사진 출처 규칙</h2><p>사진은 제조사 공식 이미지만 사용하고 기자가 촬영한 사진은 사용하지 않습니다. 번호판이 보이는 사진은 가리고 모든 사진에 출처를 표기합니다.</p>
  <p>안내 캐릭터는 AI로 만든 가상 캐릭터이며 실존 인물이 아닙니다.</p></div>""",
  crumbs=[("홈", BASE+"/"), ("블로그 소개", BASE+"/about/")]),STATIC_LASTMOD["about/"],"0.6"))
extra_urls.append((static_page("contact/","문의","드라이브노트 정정 요청·출처 문의·글감 제안 안내",
  """<h1>문의</h1><div class="body">
  <p>정정 요청, 출처 문의, 글감 제안, 제휴 문의는 <a href="mailto:juslang.team@gmail.com">juslang.team@gmail.com</a>으로 보내 주세요.</p>
  <p>정정 요청은 글 주소와 틀린 부분을 함께 적어 주시면 빨리 확인할 수 있습니다. 공식 자료를 다시 확인한 뒤 반영합니다.</p></div>""",
  crumbs=[("홈", BASE+"/"), ("문의", BASE+"/contact/")]),STATIC_LASTMOD["contact/"],"0.6"))
extra_urls.append((static_page("privacy/","개인정보처리방침","드라이브노트 개인정보처리방침",
  """<h1>개인정보처리방침</h1><div class="body">
  <p>드라이브노트(car.grepmoney.com)는 방문자의 개인정보를 직접 수집하지 않습니다. 회원 가입, 댓글 계정, 문의 폼을 통한 개인정보 수집이 없습니다. 이메일로 문의하시면 답변을 위해 메일 주소와 내용을 확인하며, 다른 용도로 쓰지 않습니다.</p>
  <h2>쿠키와 광고</h2><p>이 사이트는 다크 모드 설정 같은 화면 표시 설정을 방문자 브라우저에 저장할 수 있습니다. 방문 통계 측정을 위해 Google Tag Manager를 사용하며, 이를 통해 연결된 측정 도구가 쿠키를 사용할 수 있습니다. 향후 Google AdSense 등 제3자 광고가 도입되면 광고 사업자가 쿠키를 사용해 맞춤형 광고를 제공할 수 있습니다. 쿠키 사용 여부는 브라우저 설정에서 변경할 수 있습니다.</p>
  <h2>외부 링크</h2><p>글에 포함된 외부 사이트 링크의 개인정보 처리는 해당 사이트의 방침을 따릅니다.</p>
  <p>이 방침은 2026년 12월 16일부터 적용되며, 2026년 12월 19일 방문 통계 측정 도구 내용을 반영해 개정했고, 내용이 바뀌면 이 페이지에 공지합니다.</p></div>""",
  crumbs=[("홈", BASE+"/"), ("개인정보처리방침", BASE+"/privacy/")]),STATIC_LASTMOD["privacy/"],"0.6"))
extra_urls.append((calculator_page(),STATIC_LASTMOD["calculator/"],"0.7"))
extra_urls.append((BASE+"/tools/car-tax/","2026-12-26","0.7"))

# llms.txt
llms=["# DRIVENOTE","","> 좋은 차보다, 나에게 맞는 차를 고르는 법. 수입차·국산차 신차 소식, 신차 구매 가이드, 자동차정보, 중고차 정보를 판단 기준 중심으로 정리하는 한국어 자동차 블로그.","",
"사진은 제조사 공식 이미지만 사용하고 출처를 표기합니다. 가격·시세 등 변하는 숫자는 글의 기준일 현재 참고 자료입니다.","",
"## 카테고리",""]+[f"- [{n}]({BASE}/category/{s}/): {d}" for n,s,d in CATS]+["","## 전체 글",""]+[
 f"- [{p['title']}]({BASE}/posts/{p['id']}/): {p['summary']}" for p in posts]+["","## 안내","",
 f"- [소개]({BASE}/about/)",f"- [유지비 계산기]({BASE}/calculator/)",f"- [문의]({BASE}/contact/)",f"- [개인정보처리방침]({BASE}/privacy/)",f"- [RSS]({BASE}/rss.xml)",
 f"- [전체 글 본문(llms-full.txt)]({BASE}/llms-full.txt)",""]
(SITE/"llms.txt").write_text("\n".join(llms),encoding="utf-8")

# llms-full.txt: 글 본문 전체(마커 제거)
def plain_text(text):
    t = INTERNAL_RE.sub(lambda m: f"{m.group(1)} ({m.group(2)})", text)
    t = LINK_RE.sub(lambda m: f"{m.group(1)} ({m.group(2)})", t)
    return re.sub(r"==(.+?)==", r"\1", t, flags=re.S)

def plain_body(body):
    out=[]
    for t in body:
        if t.strip().startswith("[표:"):
            inner=t.strip()[3:]
            if inner.endswith("]"): inner=inner[:-1]
            lines=[ln.strip() for ln in inner.strip().split("\n") if ln.strip()]
            if lines: out.append("[표] "+lines[0]+"\n"+"\n".join(lines[1:]))
            continue
        m=re.match(r"\[사진:\s*([^|\]]+?)\s*\|\s*([^|\]]+?)(?:\s*\|\s*([^\]]+?))?\]$",t.strip())
        if m:
            out.append(f"[{m.group(3) or m.group(2)} — {m.group(2)}]"); continue
        txt=plain_text(t.strip())
        if txt.startswith("■"): txt="## "+txt[1:].strip()
        out.append(txt)
    return "\n\n".join(out)
full=["# DRIVENOTE 전체 글","","모브랜드: 그렙머니(https://grepmoney.com/) · 사진은 제조사 공식 이미지만 사용하고 출처를 표기합니다.",""]
for p in posts:
    full += [f"# {p['title']}","",f"URL: {BASE}/posts/{p['id']}/ · 분류: {p['cat']} · 발행: {p['date']}","",
             p["summary"],"",plain_body(p["body"]),"","---",""]
(SITE/"llms-full.txt").write_text("\n".join(full),encoding="utf-8")

# ---- 홈 목록용 경량 데이터: posts-list.js(메타만) + posts-body.js(본문, 지연 로딩) ----
_cat_block = _src[_src.index("const CATEGORIES = "):_src.index("const POSTS = ")].rstrip()
# 홈 index.html의 popScore()와 같은 규칙: 제목+본문에서 인기 차종 키워드가 처음 나오는 순서(없으면 99)
POP_KEYWORDS = ["모델 Y","투싼","아반떼","스포티지","쏘렌토","셀토스","레이","카니발","쏘나타","싼타페","그랜저"]
def pop_score(p):
    txt = p["title"] + " " + " ".join(p.get("body", []))
    for i, k in enumerate(POP_KEYWORDS):
        if k in txt: return i
    return 99
_meta = [dict({k: v for k, v in p.items() if k != "body"}, popScore=pop_score(p)) for p in posts]
_img_dims = {}
def _add_dim(rel):
    if rel and rel not in _img_dims:
        sz = img_size(rel)
        if sz: _img_dims[rel] = [sz[0], sz[1]]
for _p in posts:
    _add_dim(_p.get("img", ""))
    for _s in body_images(_p["body"]): _add_dim(_s)
for _s in ("images/bmw-x5.jpg","images/hyundai-grandeur.jpg","images/kia-ev6.jpg",
           "images/hyundai-tucson.jpg","images/kia-k5.jpg","images/genesis-g80.jpg"):
    _add_dim(_s)
_list_js = ("// 자동 생성 파일(build_seo.py): 홈 목록 렌더용 글 메타데이터와 이미지 치수입니다.\n"
            "// 글 추가·수정은 posts.js를 고친 뒤 build_seo.py를 다시 실행하세요.\n"
            + _cat_block + "\nconst POSTS = "
            + json.dumps(_meta, ensure_ascii=False, separators=(",", ":")) + ";\n"
            + "const IMG_DIMS = " + json.dumps(_img_dims, ensure_ascii=False, separators=(",", ":")) + ";\n")
(SITE / "posts-list.js").write_text(_list_js, encoding="utf-8")
_body_map = {str(p["id"]): p["body"] for p in posts}
_body_js = ("// 자동 생성 파일(build_seo.py): 글 본문(홈 검색·모달용).\n"
            "// 홈에서는 검색을 열거나 모달을 열 때만 지연 로딩합니다. 원본은 posts.js입니다.\n"
            "const POST_BODIES = "
            + json.dumps(_body_map, ensure_ascii=False, separators=(",", ":")) + ";\n")
(SITE / "posts-body.js").write_text(_body_js, encoding="utf-8")

# ads.txt: grepmoney.com 공개 ads.txt와 같은 게시자 ID (광고 카드 자체는 미삽입)
(SITE/"ads.txt").write_text(
  "google.com, pub-1419264248147409, DIRECT, f08c47fec0942fa0\n",encoding="utf-8")

# _headers (Cloudflare Pages)
(SITE/"_headers").write_text("""/*
  Strict-Transport-Security: max-age=31536000; includeSubDomains
  X-Frame-Options: SAMEORIGIN
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()
  Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline' https://www.googletagmanager.com https://www.google-analytics.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data: https:; connect-src 'self' https://www.google-analytics.com https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com; frame-src https://www.googletagmanager.com; frame-ancestors 'self'; base-uri 'self'; form-action 'self'
/images/*
  Cache-Control: public, max-age=2592000, stale-while-revalidate=86400
/posts.js
  Cache-Control: public, max-age=3600, stale-while-revalidate=86400
/posts-list.js
  Cache-Control: public, max-age=3600, stale-while-revalidate=86400
/posts-body.js
  Cache-Control: public, max-age=3600, stale-while-revalidate=86400
/*.xml
  Cache-Control: public, max-age=3600, stale-while-revalidate=86400
/*.txt
  Cache-Control: public, max-age=3600, stale-while-revalidate=86400
""",encoding="utf-8")

# sitemap: 홈 + 글 전부
urls = [(BASE + "/", LATEST, "1.0")] + extra_urls + [
    (f"{BASE}/posts/{p['id']}/", post_lastmod(p), "0.8") for p in posts]
sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + "".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{d}</lastmod>\n"
                     f"    <priority>{pr}</priority>\n  </url>\n"
                     for u, d, pr in urls)
           + "</urlset>\n")
(SITE / "sitemap.xml").write_text(sitemap, encoding="utf-8")

# rss.xml: RSS 2.0 피드 (글 전부, 최신순)
KST = timezone(timedelta(hours=9))
def rfc822(date_str, pid=0):
    dt = datetime.strptime(date_str, "%Y-%m-%d").replace(hour=8+(pid*7)%11, minute=(pid*23)%60, tzinfo=KST)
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
              f"    <pubDate>{rfc822(p['date'], p['id'])}</pubDate>\n"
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
<script>try{var t=localStorage.getItem('drivenote-theme');if(t)document.documentElement.dataset.theme=t;}catch(e){}</script>
{GTM_HEAD}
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
{GTM_BODY}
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
© 2026 DRIVENOTE · car.grepmoney.com · <a href="https://grepmoney.com/">그렙머니</a>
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

# Google Tag Manager (head + body 시작, 중복 삽입 방지)
if "<!-- Google Tag Manager -->" not in idx:
    idx = idx.replace("<head>", "<head>\n" + GTM_HEAD, 1)
if "<!-- Google Tag Manager (noscript) -->" not in idx:
    idx = re.sub(r"(<body[^>]*>)", r"\1\n" + GTM_BODY, idx, count=1)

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
                  '<img class="hero-bg" src="images/bmw-x5.jpg" alt="BMW X5">')

# 카드 alt 보완
idx = idx.replace('alt="${esc(post.title)}" loading="lazy"',
                  'alt="${esc(post.alt)}" loading="lazy"')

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


# og:site_name + WebSite/Organization JSON-LD
if 'og:site_name' not in idx:
    idx = idx.replace('<meta property="og:type" content="website">',
        '<meta property="og:type" content="website">\n<meta property="og:site_name" content="DRIVENOTE">')
home_ld = json.dumps({"@context":"https://schema.org","@graph":[
  {"@type":"WebSite","name":"DRIVENOTE","url":BASE+"/","inLanguage":"ko",
   "description":ORG_DESC,
   "publisher":{"@id":BASE+"/#org"}, "author":{"@id":BASE+"/#editorial"}},
  ORG, EDITORIAL]}, ensure_ascii=False)
idx = re.sub(r'<script type="application/ld\+json">.*?</script>',
             '<script type="application/ld+json">'+home_ld+'</script>', idx, count=1, flags=re.S)
# 홈 스크립트를 경량 목록(posts-list.js)으로 (본문은 검색·모달에서 지연 로딩)
if 'src="posts.js' in idx:
    idx = idx.replace('src="posts.js', 'src="posts-list.js')

# 홈 OG: locale·이미지 치수
if 'property="og:locale"' not in idx:
    _hero_sz = img_size("images/bmw-x5.jpg") or (1200, 800)
    idx = idx.replace('<meta property="og:image" content="https://car.grepmoney.com/images/bmw-x5.jpg">',
        '<meta property="og:locale" content="ko_KR">\n'
        '<meta property="og:image" content="https://car.grepmoney.com/images/bmw-x5.jpg">\n'
        f'<meta property="og:image:width" content="{_hero_sz[0]}">\n'
        f'<meta property="og:image:height" content="{_hero_sz[1]}">')

# 메뉴/푸터 실제 주소 링크
idx = idx.replace('<button class="about-btn" onclick="openPage(\'about\')">블로그 소개</button>',
                  '<a class="about-btn" href="about/">블로그 소개</a>')
idx = idx.replace('<button onclick="openPage(\'about\')">블로그 소개</button>','<a href="about/">블로그 소개</a>')
idx = idx.replace('<button onclick="openPage(\'contact\')">문의</button>','<a href="contact/">문의</a>')
idx = idx.replace('<button onclick="openPage(\'privacy\')">개인정보처리방침</button>','<a href="privacy/">개인정보처리방침</a>')
slug_js = json.dumps(CAT_SLUG, ensure_ascii=False)
idx = idx.replace("""  $("#footerCats").innerHTML = CATEGORIES.map(c =>
    `<button onclick="setFilter('${c.name}')">${c.name}</button>`).join("");""",
  """  $("#footerCats").innerHTML = CATEGORIES.map(c =>
    `<a href="category/${CAT_SLUG[c.name]}/">${c.name}</a>`).join("");""")
idx = idx.replace("""  $("#nav").innerHTML = cats.map(c =>
    `<button class="${c===filter?'active':''}" onclick="setFilter('${c}')">${c}</button>`).join("");""",
  """  const CAT_SLUG = """+slug_js+""";
  $("#nav").innerHTML = cats.map(c => c==="전체"
    ? `<a class="${c===filter?'active':''}" href="posts/">${c}</a>`
    : `<a class="${c===filter?'active':''}" href="category/${CAT_SLUG[c]}/">${c}</a>`).join("");""")
idx = idx.replace('return `<button class="cat-card" onclick="setFilter(\'${c.name}\')">',
                  'return `<a class="cat-card" href="category/${CAT_SLUG[c.name]}/">')
idx = idx.replace('<div class="cnt">글 ${n}편 보기 →</div></div></button>`;',
                  '<div class="cnt">글 ${n}편 보기 →</div></div></a>`;')
# renderCats에서 CAT_SLUG 참조 가능하게 전역 정의 (renderNav 안 const와 별개)
if not re.search(r'const CAT_SLUG = \{[^}]*\};\nfunction renderCats', idx):
    idx = idx.replace('function renderCats(){',
      'const CAT_SLUG = '+slug_js+';\nfunction renderCats(){')

# 홈 이미지 WebP srcset (jpg 폴백 유지)
if "function webpHTML" not in idx:
    idx = idx.replace("function phHTML(post){",
      """function webpHTML(src,alt,cls=""){
  const webp = src.replace(/\\.jpe?g$/i,".webp");
  const small = src.replace(/\\.jpe?g$/i,"-640.webp");
  return `<picture><source type="image/webp" srcset="${esc(small)} 640w, ${esc(webp)} 1200w" sizes="(max-width:860px) 100vw, 820px"><img ${cls?`class="${cls}" `:""}src="${esc(src)}" alt="${esc(alt)}" loading="lazy" decoding="async"></picture>`;
}
function phHTML(post){""")
idx = idx.replace(
  'const img = post.img ? `<img src="${esc(post.img)}" alt="${esc(post.title)} 관련 자동차 사진" loading="lazy">` : "🚗";',
  'const img = post.img ? webpHTML(post.img, post.alt) : "🚗";')
idx = idx.replace(
  '<div class="cat-img"><img src="images/${imgs[c.name][0]}" alt="${c.name} 대표 자동차 사진" loading="lazy"></div>',
  '<div class="cat-img">${webpHTML("images/"+imgs[c.name][0], imgs[c.name][2])}</div>')
idx = idx.replace(
  'if (m) return `<figure><img src="${esc(m[1])}" alt="${esc(m[3] || m[2])}" loading="lazy"><figcaption>${esc(m[2])}</figcaption></figure>`;',
  'if (m) return `<figure>${webpHTML(m[1], m[3] || m[2])}<figcaption>${esc(m[2])}</figcaption></figure>`;')
# 히어로 정적 picture
if 'images/bmw-x5.webp' not in idx:
    idx = idx.replace(
      '<img class="hero-bg" src="images/bmw-x5.jpg" alt="BMW X5">',
      '<picture><source type="image/webp" srcset="images/bmw-x5-640.webp 640w, images/bmw-x5.webp 1200w" sizes="100vw">'
      '<img class="hero-bg" src="images/bmw-x5.jpg" alt="BMW X5" fetchpriority="high"></picture>')
ensure_webp("images/bmw-x5.jpg")

# ---- 홈 정적 프리렌더: JS 없이도(그리고 크롤러 1차 HTML에서도) 최신 글·카테고리 링크가 보이도록 ----
# 홈 스크립트(renderFeatured/renderPicks/renderPosts/renderNav/renderCats 등)가 만드는 것과 같은
# 마크업을 컨테이너 안에 미리 채워 둔다. JS가 돌면 innerHTML을 같은 내용으로 다시 채우므로
# 깜빡임·중복 없이 그대로 하이드레이트된다. 컨테이너별로 <!--seo-pre:ID:start/end--> 마커로 감싸
# 재빌드 때마다 최신 글로 교체한다.
def esc_js(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))

def pre_webp(src, alt, loading="lazy"):
    webp = re.sub(r"\.jpe?g$", ".webp", src, flags=re.I)
    small = re.sub(r"\.jpe?g$", "-640.webp", src, flags=re.I)
    d = _img_dims.get(src)
    dim = f' width="{d[0]}" height="{d[1]}"' if d else ""
    return (f'<picture><source type="image/webp" srcset="{esc_js(small)} 640w, {esc_js(webp)} 1200w" '
            f'sizes="(max-width:860px) 100vw, 820px"><img src="{esc_js(src)}" alt="{esc_js(alt)}"{dim} '
            f'loading="{loading}" decoding="async"></picture>')

def pre_ph(p):
    img = pre_webp(p["img"], p["alt"], "eager") if p.get("img") else "🚗"
    h = p["hue"]
    return (f'<div class="ph" style="background:linear-gradient(135deg,hsl({h},55%,42%),'
            f'hsl({(h+45)%360},60%,26%))">{img}</div>')

def pre_meta(p):
    return f'<div class="meta">{esc_js(p["date"])} · {p["read"]}분 읽기</div>'

def pre_card_body(p):
    return ('<div class="card-body">\n'
            f'    <div class="card-topline"><span class="cat-badge">{esc_js(p["cat"])}</span>{pre_meta(p)}</div>\n'
            f'    <h3>{esc_js(p["title"])}</h3><p class="card-summary">{esc_js(p["summary"])}</p>'
            '<div class="card-actions"><span class="card-link">자세히 보기</span></div>\n'
            '  </div>')

def pre_card(p):
    return f'<a class="card lux-card" href="posts/{p["id"]}/">{pre_ph(p)}{pre_card_body(p)}</a>'

PRE_CAT_ICONS = {
  "수입차소식": (210, '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.7 3.8 9S14.5 18.4 12 21c-2.5-2.6-3.8-5.7-3.8-9S9.5 5.6 12 3z"/>'),
  "국산차소식": (350, '<path d="M5 21V4"/><path d="M5 4h13l-2.5 4L18 12H5"/>'),
  "신차구매 가이드": (265, '<path d="M6 3h12v18l-2-1.5L14 21l-2-1.5L10 21l-2-1.5L6 21z"/><path d="M9 8h6M9 12h6"/>'),
  "자동차정보": (28, '<path d="M14.7 6.3a4.5 4.5 0 0 0-6 6L3 18l3 3 5.7-5.7a4.5 4.5 0 0 0 6-6L14 13l-3-3z"/>'),
  "중고차정보": (160, '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.8-3.8"/><path d="M8.5 11h5M11 8.5v5"/>'),
  "블로그소식": (42, '<path d="m3 11 14-6v14L3 13z"/><path d="M7 13v5a2 2 0 0 0 4 0v-3.5"/>'),
}
PRE_CAT_IMGS = {"수입차소식": ("bmw-x5.jpg", "BMW X5"), "국산차소식": ("hyundai-grandeur.jpg", "현대 그랜저"),
  "신차구매 가이드": ("kia-ev6.jpg", "기아 EV6"), "자동차정보": ("hyundai-tucson.jpg", "현대 투싼"),
  "중고차정보": ("kia-k5.jpg", "기아 K5"), "블로그소식": ("genesis-g80.jpg", "제네시스 G80")}

def pre_cat_icon(name):
    h, svg = PRE_CAT_ICONS.get(name, (210, '<circle cx="12" cy="12" r="8"/>'))
    return f'<div class="ic3d" style="--h:{h}"><svg viewBox="0 0 24 24">{svg}</svg></div>'

def set_inner(html_src, cid, inner):
    start = f'<!--seo-pre:{cid}:start-->'
    end = f'<!--seo-pre:{cid}:end-->'
    block = start + inner + end
    if start in html_src:
        return re.sub(re.escape(start) + r'.*?' + re.escape(end),
                      lambda m: block, html_src, count=1, flags=re.S)
    m = re.search(r'<[a-zA-Z0-9]+\b[^>]*\bid="' + re.escape(cid) + r'"[^>]*>', html_src)
    if not m:
        raise SystemExit(f"prerender: id={cid} not found in index.html")
    return html_src[:m.end()] + block + html_src[m.end():]

# 최신 글: 대표 1 + 히어로 최신 2 + 최신 목록 3 = 최신 6편
feat = posts[0]
hero_posts = posts[1:3]
latest_posts = posts[3:6]
top6_ids = {p["id"] for p in posts[:6]}
pick_posts = [p for p in posts if p.get("pick") and p["id"] not in top6_ids][:3]
_pg = sorted(posts, key=lambda p: pop_score(p))   # 홈 JS의 filtered() 기본 정렬과 같은 규칙
postgrid_posts = _pg[:9]                            # PAGE_SIZE = 9

# 대표 카드 href
idx = re.sub(r'(<a class="feat-card lux-card" id="featCard"[^>]*\bhref=")[^"]*(")',
             lambda m: m.group(1) + f'posts/{feat["id"]}/' + m.group(2), idx, count=1)
idx = set_inner(idx, "featCard", pre_ph(feat) + pre_card_body(feat))

idx = set_inner(idx, "heroLatest", "".join(
    f'<a class="hero-latest-card lux-card" href="posts/{p["id"]}/">{pre_ph(p)}{pre_card_body(p)}</a>'
    for p in hero_posts))
idx = set_inner(idx, "latestList", "".join(
    f'<a class="latest-item lux-card" href="posts/{p["id"]}/">{pre_ph(p)}{pre_card_body(p)}</a>'
    for p in latest_posts))
idx = set_inner(idx, "pickGrid", "".join(pre_card(p) for p in pick_posts))
idx = set_inner(idx, "postGrid", "".join(pre_card(p) for p in postgrid_posts))
idx = set_inner(idx, "postsCount", f'{len(posts)}편')

nav_html = '<a class="active" href="posts/">전체</a>' + "".join(
    f'<a class="" href="category/{slug}/">{esc_js(name)}</a>' for name, slug, _ in CATS)
idx = set_inner(idx, "nav", nav_html)
idx = set_inner(idx, "footerCats", "".join(
    f'<a href="category/{slug}/">{esc_js(name)}</a>' for name, slug, _ in CATS))

avg_read = int(sum(p["read"] for p in posts) / len(posts) + 0.5)
stats_html = "".join(
    f'<div class="stat"><b>{v}</b><span>{l}</span></div>' for v, l in (
        (f'{len(posts)}편', '실전 가이드'), (f'{len(CATS)}개', '다루는 분야'),
        (f'약 {avg_read}분', '글 한 편 평균')))
idx = set_inner(idx, "stats", stats_html)

cat_cards = []
for name, slug, desc in CATS:
    n = sum(1 for p in posts if p["cat"] == name)
    fn, alt = PRE_CAT_IMGS[name]
    cat_cards.append(
        f'<a class="cat-card" href="category/{slug}/">\n'
        f'      <div class="cat-img">{pre_webp("images/" + fn, alt, "eager")}</div>'
        f'<div class="cat-body">{pre_cat_icon(name)}<h3>{esc_js(name)}</h3><p>{esc_js(desc)}</p>\n'
        f'      <div class="cnt">글 {n}편 보기 →</div></div></a>')
idx = set_inner(idx, "catGrid", "".join(cat_cards))

PRE_TOPICS = ["하이브리드 vs 전기차 유지비", "첫차 보험료 줄이는 법", "겨울 타이어 교체 시기",
              "중고차 성능점검표 읽는 법", "신차 할인 조건 비교"]
idx = set_inner(idx, "chips", "".join(
    f'<button class="chip" onclick="document.getElementById(\'suggestInput\').value=\'{t}\'">{t}</button>'
    for t in PRE_TOPICS))

# visible DOM에 이미 있는 글은 noscript 아카이브에서 빼 중복 링크를 없앤다
pre_ids = {feat["id"]} | {p["id"] for p in hero_posts + latest_posts + pick_posts + postgrid_posts}

# noscript 정적 링크 목록: JS를 끈 방문자도 나머지 글과 안내 페이지에 도달
noscript = ("<!-- seo-noscript:start -->\n<noscript><nav aria-label=\"전체 글 목록(나머지)\">"
            + "".join(f'<a href="posts/{p["id"]}/">{esc(p["title"])}</a> · ' for p in posts if p["id"] not in pre_ids)
            + '<a href="about/">소개</a> · <a href="contact/">문의</a> · <a href="privacy/">개인정보처리방침</a>'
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

# 차종 페이지는 별도 스크립트가 만들고, 위에서 새로 쓴 sitemap.xml·llms.txt에 다시 등록한다
import build_cars
