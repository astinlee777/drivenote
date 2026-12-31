#!/usr/bin/env python3
"""글 수정 반영기: site/posts.js를 고친 뒤 `python build_posts.py`를 실행하면
글 페이지·목록·홈 카드·llms·rss·sitemap을 그 내용에 맞춘다. 페이지 틀(머리말·메뉴·바닥글)은 건드리지 않는다.
여러 번 돌려도 결과가 같다. 새 글은 기존 글 폴더를 복사해 두고 실행한다(없는 폴더는 오류로 알려 준다)."""
import hashlib, html, json, pathlib, re
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime

SITE = pathlib.Path(__file__).parent / "site"
BASE = "https://car.grepmoney.com"
KST = timezone(timedelta(hours=9))
# 글 저자(개인). 화면 표기·meta·JSON-LD Person에 같은 값을 쓴다.
AUTHOR = "astin(필명 그렙머니)"
PERSON = {"@type": "Person", "@id": BASE + "/#author", "name": "astin", "alternateName": "그렙머니",
          "url": BASE + "/about/", "worksFor": {"@id": BASE + "/#org"}}
esc = lambda s: html.escape(str(s), quote=True)
read = lambda p: (SITE / p).read_text(encoding="utf-8")
def write(p, t):
    if read(p) != t: (SITE / p).write_text(t, encoding="utf-8", newline="\n"); changed.append(str(p))
changed = []

def load(path):
    t = read(path); i = t.index("const POSTS = ") + len("const POSTS = ")
    data, n = json.JSONDecoder().raw_decode(t[i:])
    return t, i, n, data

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
    """jpg 옆에 같은 이름 .webp와 640w 축소본을 만든다(없을 때만. 같은 이름의 원본을 바꾸면 webp도 지우고 실행)."""
    p = SITE/src
    if p.suffix.lower() not in (".jpg",".jpeg") or not p.exists(): return None
    try:
        from PIL import Image
        outs=[]
        for suffix,width in ((".webp",None),("-640.webp",640)):
            out = p.with_name(p.stem+suffix)
            if not out.exists():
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
# 휴대폰은 640px 파일이면 충분해 실제 폭(92vw)보다 작게 적는다(고해상도 화면이 1600px 원본을 받지 않게)
def picture(src, prefix, alt, loading="lazy", extra="", sizes="(max-width:860px) 50vw, 820px"):
    webps = ensure_webp(src)
    img = (f'<img src="{prefix}{esc(src)}" alt="{esc(alt)}" loading="{loading}" '
           f'decoding="async"{extra}{img_dims(src)}>')
    if not webps: return img
    srcset = ", ".join(f"{prefix}{esc(s)} {w}w" for s,w in sorted(webps,key=lambda x:x[1]))
    return (f'<picture><source type="image/webp" srcset="{srcset}" '
            f'sizes="{sizes}">{img}</picture>')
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
def rfc822(date_str, pid=0):
    dt = datetime.strptime(date_str, "%Y-%m-%d").replace(hour=8+(pid*7)%11, minute=(pid*23)%60, tzinfo=KST)
    return format_datetime(dt)
def plain_faq(a): return re.sub(r"==(.+?)==", r"\1", a)


# ---- 데이터 ----
_src, _, _, posts = load("posts.js")
posts.sort(key=lambda p: (p["date"], p["id"]), reverse=True)
by_id = {p["id"]: p for p in posts}
old = {p["id"]: p for p in load("posts-list.js")[3]}   # 직전 실행 때의 제목·요약
lastmod = lambda p: p.get("updated") or p["date"]

def sub1(pat, new, s, what):
    s, n = re.subn(pat, lambda m: new, s, count=1, flags=re.S)
    assert n == 1, what
    return s

CARS = {"테슬라 모델 Y": ("tesla-model-y", "모델 Y"), "현대 아반떼": ("hyundai-avante", "아반떼"), "현대 투싼": ("hyundai-tucson", "투싼"), "현대 싼타페": ("hyundai-santafe", "싼타페"), "현대 쏘나타": ("hyundai-sonata", "쏘나타"),
        "현대 그랜저": ("hyundai-grandeur", "그랜저"), "기아 쏘렌토": ("kia-sorento", "쏘렌토"), "기아 스포티지": ("kia-sportage", "스포티지"), "기아 셀토스": ("kia-seltos", "셀토스"),
        "기아 레이": ("kia-ray", r"(?<![가-힣])레이(?=[ ,·()|]|는|가|를|와|$)"), "기아 카니발": ("kia-carnival", "카니발")}
def car_links(p):
    """글에 이름이 나온 차의 가격 페이지 링크(많이 나온 순 5개). 사진 설명은 빼고 센다"""
    txt = p["title"] + "\n" + "\n".join(t for t in p["body"] if not t.strip().startswith("[사진:"))
    hits = sorted(((len(re.findall(pat, txt, re.M)), name, slug) for name, (slug, pat) in CARS.items()), key=lambda x: -x[0])
    links = [f'<a href="../../cars/{slug}/" data-track="car_click">{name}</a>' for n, name, slug in hits[:5] if n]
    if not links: return ""
    return ('<aside class="inline-guide"><span class="inline-tag">이 글에 나온 차</span><p style="margin:0;line-height:2">트림별 가격·연비·자동차세: ' + " · ".join(links)
            + ' · <a href="../../cars/" data-track="car_click">10종 한눈에 비교</a></p></aside>')

# 글 끝 다음 행동: 비용 계산기 링크
NEXT_STEP = ('<aside class="inline-guide"><span class="inline-tag">내 차 비용 직접 계산</span><p style="margin:0;line-height:2">'
             + " · ".join(f'<a style="display:inline" href="../../{u}/" data-track="next_step_click">{n}</a>'
                          for u, n in (("tools/car-cost", "신차 총비용 계산기"), ("tools/car-tax", "자동차세 계산기"), ("calculator", "유지비 비교")))
             + '</p></aside>')

# ---- 글 페이지 ----
for p in posts:
    path = f"posts/{p['id']}/index.html"
    s = read(path)
    cat_href = re.search(r'class="cat-badge" href="([^"]+)"', s)[1]
    imgs = [f"{BASE}/{x}" for x in [p["img"]] + body_images(p["body"])]
    faqs = extract_faqs(p["body"])
    byline = p.get("author", AUTHOR)
    # JSON-LD: 기존 그래프에서 글에 딸린 값만 바꾼다. 저자는 편집팀(#editorial) 대신 개인(#author, Person)
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
    ld = json.loads(m[1])
    g = [x for x in ld["@graph"] if x["@type"] != "FAQPage" and x.get("@id") != BASE + "/#editorial"]
    for x in g:
        if x["@type"] == "BlogPosting":
            x.update(headline=p["title"], description=p["summary"], datePublished=p["date"], dateModified=lastmod(p), image=imgs,
                     author={"@id": BASE + "/#author"})
        if x["@type"] == "BreadcrumbList": x["itemListElement"][-1]["name"] = p["title"]
    if not any(x.get("@id") == BASE + "/#author" for x in g):
        org_i = next((i for i, x in enumerate(g) if x.get("@id") == BASE + "/#org"), -1)
        g.insert(org_i + 1, dict(PERSON))
    if faqs:
        g.append({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer",
                  "text": plain_faq(a)}} for q, a in faqs]})
    ld["@graph"] = g
    s = s.replace(m[1], json.dumps(ld, ensure_ascii=False), 1)
    # head
    s = sub1(r"<title>.*?</title>", f"<title>{esc(p['title'])} | DRIVENOTE</title>", s, "title")
    w, h = img_size(p["img"])
    for attr, key, val in (("name", "description", p["summary"]), ("property", "og:title", p["title"]), ("property", "og:description", p["summary"]),
                           ("property", "og:image", imgs[0]), ("property", "og:image:width", w), ("property", "og:image:height", h),
                           ("property", "article:published_time", p["date"]), ("property", "article:modified_time", lastmod(p)),
                           ("name", "twitter:title", p["title"]), ("name", "twitter:description", p["summary"]), ("name", "twitter:image", imgs[0])):
        s = sub1(rf'<meta {attr}="{key}" content="[^"]*">', f'<meta {attr}="{key}" content="{esc(val)}">', s, (path, key))
    # 저자 meta: 없으면 article:section 뒤에 넣고, 있으면 최신 저자로 맞춘다(본문·날짜는 건드리지 않는다)
    if '<meta property="article:author"' not in s:
        m_sec = re.search(r'<meta property="article:section" content="[^"]*">', s)
        assert m_sec, (path, "article:section")
        s = s[:m_sec.end()] + f'\n<meta property="article:author" content="{esc(byline)}">' + s[m_sec.end():]
    s = sub1(r'<meta property="article:author" content="[^"]*">', f'<meta property="article:author" content="{esc(byline)}">', s, (path, "article:author"))
    if '<meta name="author"' not in s:
        m_aa = re.search(r'<meta property="article:author" content="[^"]*">', s)
        s = s[:m_aa.end()] + f'\n<meta name="author" content="{esc(byline)}">' + s[m_aa.end():]
    s = sub1(r'<meta name="author" content="[^"]*">', f'<meta name="author" content="{esc(byline)}">', s, (path, "author"))
    # 본문 위쪽
    body_html, heads = add_h2_ids(render_body(p["body"]))
    full = p["summary"] + "\n" + "\n".join(p["body"])
    dm = re.search(r"기준일\s*(\d{4}-\d{2}-\d{2})|(\d{4}-\d{2}-\d{2})\s*기준", full)
    base_date = (dm[1] or dm[2]) if dm else lastmod(p)
    n_src = sum(len(LINK_RE.findall(t)) for t in p["body"])
    pill = f'<span class="qs-pill tone-good">출처 {n_src}개</span>' if n_src else ""
    src_box = f'<div class="qs-metric d-good"><span class="qs-label">출처</span><strong class="qs-value">{n_src}개</strong><span class="qs-sub">본문 링크 기준</span></div>' if n_src else ""
    qs = (f'<section class="qs-card" aria-label="1초 핵심 요약"><div class="qs-head"><h2 class="qs-title">1초 핵심 요약</h2>{pill}</div>'
          f'<p class="qs-lead">{esc(p["summary"])}</p><div class="qs-grid">'
          f'<a class="qs-metric d-cool" href="{cat_href}"><span class="qs-label">주제</span><strong class="qs-value">{esc(p["cat"])}</strong><span class="qs-sub">같은 분야 글 보기</span></a>'
          f'<div class="qs-metric d-good"><span class="qs-label">기준일</span><strong class="qs-value">{base_date}</strong><span class="qs-sub">{"본문에 명시된 기준일" if dm else "발행일 기준"}</span></div>'
          f'<div class="qs-metric d-mild"><span class="qs-label">분량</span><strong class="qs-value">{p["read"]}분 읽기</strong><span class="qs-sub">소제목 {len(heads)}개 · 약 {sum(map(len, p["body"])):,}자</span></div>{src_box}</div>'
          '<div class="qs-chips"><span class="qs-chips-label">핵심 항목</span>' + "".join(f'<a class="qs-chip" href="#sec-{i+1}">{t}</a>' for i, t in enumerate(heads[:3])) + "</div></section>")
    trust = (f'<div class="trust-row"><span class="trust-badge">기준일 {base_date}</span>' + (f'<span class="trust-badge">출처 링크 {n_src}개</span>' if n_src else "")
             + '<a class="trust-badge" href="../../about/">편집 원칙</a></div><p class="trust-note">' + ("본문에 연결한 제조사·공공기관 자료와 언론 보도를 기준으로 정리했습니다. " if n_src else "")
             + '가격·시세는 기준일 현재 참고용이며, 계약 전 공식 가격표를 다시 확인하세요.</p>')
    s = sub1(r"<h1>.*?</h1>", f"<h1>{esc(p['title'])}</h1>", s, "h1")
    s = sub1(r'<div class="meta">.*?</div>', f'<div class="meta">{esc(byline)} · 발행 <time datetime="{p["date"]}">{p["date"]}</time> · 수정 <time datetime="{lastmod(p)}">{lastmod(p)}</time> · {p["read"]}분 읽기</div>', s, "meta")
    s = sub1(r'<section class="qs-card".*?</section>', qs, s, "qs")
    s = sub1(r'<div class="trust-row">.*?</p>', trust, s, "trust")
    s = sub1(r'<nav class="toc".*?</nav>', '<nav class="toc" aria-label="이 글의 목차"><div class="toc-title">이 글에서 확인할 것</div><ol>'
             + "".join(f'<li><a href="#sec-{i+1}">{t}</a></li>' for i, t in enumerate(heads)) + "</ol></nav>", s, "toc")
    # 대표 사진과 본문. 본문 가운데 추천 글(inline-guide)은 지금 가리키는 글을 그대로 쓴다
    fig = (f'<figure>{picture(p["img"], "../../", p["alt"])}<figcaption>{esc(p.get("src", ""))}</figcaption></figure>')
    m = re.search(r'<aside class="inline-guide">.*?href="\.\./(\d+)/"', s, re.S)
    inline = ""
    if m:
        r = by_id[int(m[1])]
        inline = (f'<aside class="inline-guide"><span class="inline-tag">이어서 읽을 가이드</span><a href="../{r["id"]}/" data-track="related_click" data-position="inline">'
                  f'<strong>{esc(r["title"])}</strong><span>{esc(r["summary"])}</span></a></aside>')
    s = sub1(r'<figure>(?:(?!<figure>).)*?</figure>\n<div class="body">.*?</div>\n</article>',
             f'{fig}\n<div class="body">{insert_after_section(body_html, 2, inline)}{car_links(p)}{NEXT_STEP}</div>\n</article>', s, "body")
    write(path, s)

# ---- 다른 페이지에 있는 이 글의 제목·요약·읽는 시간 ----
renames = [(o[k], by_id[i][k]) for i, o in old.items() for k in ("title", "summary") if i in by_id and o[k] != by_id[i][k]]
def card(m):
    p = by_id.get(int(m[2])); s = m[0]
    if not p or "card-body" not in s: return s
    s = re.sub(r"\d+분 읽기", f'{p["read"]}분 읽기', s)
    # 그림: 글의 대표 사진이 바뀌면 따라가고, WebP로 화면 크기에 맞게 받는다. 목록 첫 두 장만 바로 받는다
    old_img = re.search(r"<picture>.*?</picture>|<img [^>]*>", s, re.S)
    if not old_img: return s
    seen[0] += 1
    load = "eager" if 'loading="eager"' in old_img[0] and path == "index.html" or path != "index.html" and seen[0] < 3 else "lazy"
    size = re.search(r'sizes="([^"]*)"', old_img[0])
    s = s.replace(old_img[0], picture(p["img"], m[1], p["alt"], load, "", size[1] if size else "(max-width:860px) 90vw, 400px"), 1)
    return re.sub(r'<span class="cap">.*?</span>', f'<span class="cap">{esc(p.get("src", ""))}</span>', s)
for f in sorted(SITE.rglob("index.html")) + [SITE / "404.html"]:
    path = f.relative_to(SITE).as_posix(); s = read(path); seen = [0]
    for a, b in renames:
        s = s.replace(esc(a), esc(b)).replace(a, b)
    s = re.sub(r'<a [^>]*href="([^"]*)posts/(\d+)/".*?</a>', card, s, flags=re.S)
    write(path, s)

# ---- 홈 JSON-LD 저자: 편집팀(#editorial) → 개인(#author) ----
s = read("index.html")
m = re.search(r'(<script type="application/ld\+json">)(.*?)(</script>)', s, re.S)
ld = json.loads(m[2])
g = [x for x in ld["@graph"] if x.get("@id") != BASE + "/#editorial"]
for x in g:
    if x["@type"] == "WebSite" and x.get("author", {}).get("@id") == BASE + "/#editorial":
        x["author"] = {"@id": BASE + "/#author"}
if not any(x.get("@id") == BASE + "/#author" for x in g):
    org_i = next((i for i, x in enumerate(g) if x.get("@id") == BASE + "/#org"), -1)
    g.insert(org_i + 1, dict(PERSON))
ld["@graph"] = g
s = s[:m.start(2)] + json.dumps(ld, ensure_ascii=False) + s[m.end(2):]
write("index.html", s)

# ---- 홈 목록 데이터 ----
POP = ["모델 Y","투싼","아반떼","스포티지","쏘렌토","셀토스","레이","카니발","쏘나타","싼타페","그랜저"]
def pop_score(p):
    txt = p["title"] + " " + " ".join(p["body"])
    return next((i for i, k in enumerate(POP) if k in txt), 99)
t, i, n, _ = load("posts-list.js")
dims = {x: list(img_size(x)) for p in posts for x in [p["img"]] + body_images(p["body"])}
dims |= {k: v for k, v in json.loads(re.search(r"const IMG_DIMS = (\{.*?\});", t)[1]).items() if k not in dims and (SITE / k).exists()}
mini = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
write("posts-list.js", t[:i] + mini([{k: v for k, v in p.items() if k != "body"} | {"popScore": pop_score(p)} for p in posts])
      + ";\nconst IMG_DIMS = " + mini(dims) + ";\n")
t = read("posts-body.js"); i = t.index("const POST_BODIES = ")
write("posts-body.js", t[:i] + "const POST_BODIES = " + mini({str(p["id"]): p["body"] for p in posts}) + ";\n")
s = read("index.html")
for f in ("posts-list.js", "posts-body.js"):   # 내용이 바뀌면 주소도 바뀌어 옛 캐시를 쓰지 않는다
    v = hashlib.md5(read(f).encode()).hexdigest()[:8]
    s = re.sub(rf"{re.escape(f)}\?v=\w+", f"{f}?v={v}", s)
write("index.html", s)

# ---- llms.txt, llms-full.txt, rss.xml, sitemap.xml ----
s = read("llms.txt")
s = sub1(r"## 전체 글\n\n.*?\n\n## ", "## 전체 글\n\n" + "\n".join(f"- [{p['title']}]({BASE}/posts/{p['id']}/): {p['summary']}" for p in posts) + "\n\n## ", s, "llms")
write("llms.txt", s)
s = read("llms-full.txt"); s = s[:s.index("\n# ", 5) + 1]
for p in posts:
    s += "\n".join([f"# {p['title']}", "", f"URL: {BASE}/posts/{p['id']}/ · 분류: {p['cat']} · 발행: {p['date']}", "", p["summary"], "", plain_body(p["body"]), "", "---", "", ""])
write("llms-full.txt", s.rstrip("\n") + "\n")
s = read("rss.xml"); i = s.index("  <item>")
write("rss.xml", s[:i] + "".join(f"""  <item>
    <title>{esc(p['title'])}</title>
    <link>{BASE}/posts/{p['id']}/</link>
    <guid isPermaLink="true">{BASE}/posts/{p['id']}/</guid>
    <description>{esc(p['summary'])}</description>
    <category>{esc(p['cat'])}</category>
    <pubDate>{rfc822(p['date'], p['id'])}</pubDate>
  </item>
""" for p in posts) + "</channel>\n</rss>\n")
s = read("sitemap.xml")
for p in posts:
    s = sub1(rf"(?<=/posts/{p['id']}/</loc>\n    <lastmod>)[\d-]+", lastmod(p), s, f"sitemap {p['id']}")
write("sitemap.xml", s)
print(len(posts), "편 확인, 바뀐 파일", len(changed)); print(*changed, sep="\n")
