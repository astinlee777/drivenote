#!/usr/bin/env python3
"""신차 총비용 계산기(tools/car-cost), 두 차 비교(compare/*), 이달의 차 값(monthly) 생성: python build_tools.py
차종 숫자는 build_cars.py의 CARS, 이달의 차 값은 글 5·23·14·17의 첫 표를 그대로 읽는다. 순서: build_posts.py → build_tools.py.
2027 전기차 보조금 표는 지침 확정 전까지 drafts/에만 만든다(배포 안 됨)."""
import html, json, re
from build_cars import ASOF, ASOF_KO, BASE, CARS, SITE, CSS, esc, fill, man, table, tax, title_of, won  # 불러오면 차종 페이지도 함께 다시 만든다

FUEL = 1700       # 사이트 글과 같은 가정(원/L)
KM = 15000
CARD_CSS = """/*tool*/
main .card{background:#000;color:#fff;border-radius:18px;padding:22px;margin:18px 0}
main .card h2{font-size:17px;margin:20px 0 0}main .card h2:first-child{margin-top:0}
main .card label{display:block;font-size:13px;color:#c3c8d0;margin:14px 0 6px}
main .card input,main .card select{width:100%;box-sizing:border-box;padding:13px;border-radius:10px;border:1px solid #333;background:#151e2c;color:#fff;font-size:17px}
.row{display:grid;grid-template-columns:1fr 1fr;gap:0 14px}
.out{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:20px}
.box{background:#151e2c;border-radius:12px;padding:16px;min-width:0}.box small{color:#9fb0c3}.box b{display:block;font-size:20px;margin-top:6px}
.big{background:#fff;color:#000}.big b{font-size:26px}.big small{color:#4b5a6b}
main table :is(td,th):first-child{min-width:96px}
.note{font-size:13.5px;color:var(--muted);line-height:1.7}.note a,main p a{text-decoration:underline;text-underline-offset:3px}
@media(max-width:560px){.row,.out{grid-template-columns:1fr}}
/*tool-end*/"""

def page(path, title, desc, b, kind="WebPage", og="images/hyundai-tucson-n01.jpg", script="", crumbs=(), root=SITE):
    """차종 페이지 틀에 본문을 넣어 site/<path>/index.html로 쓴다"""
    s = (SITE / "cars/kia-ray/index.html").read_text(encoding="utf-8")
    url = f"{BASE}/{path}/"
    s = fill(s, b, title, desc, url, f"{BASE}/{og}", [{"@type": kind, "@id": url + "#page", "url": url, "name": title, "description": desc, "inLanguage": "ko", "dateModified": ASOF}
             | ({"applicationCategory": "FinanceApplication", "operatingSystem": "Web", "isAccessibleForFree": True, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"}} if kind == "WebApplication" else {})],
             [("홈", BASE + "/"), *crumbs, (title, url)], path.split("/")[-1])
    s = s.replace("</style>", CARD_CSS + "\n</style>", 1)
    if script: s = s.replace("</body>", f"<script>{script}</script></body>", 1)
    if not path.startswith("compare"):  # 메뉴 강조: 틀은 차종 페이지라 '차종별 가격'이 켜져 있다
        s = s.replace('<a class="active" href="../../cars/">', '<a class="" href="../../cars/">', 1)
        if path == "tools/car-cost": s = s.replace('<a class="" href="../../tools/car-cost/">계산기', '<a class="active" href="../../tools/car-cost/">계산기', 1)
    if path.count("/") == 0: s = s.replace("../../", "../")
    p = root / path / "index.html"; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding="utf-8", newline="\n")
    return title, url, desc

# ---- 신차 총비용 계산기 ----
# 트림 이름에 들어 있는 말 → (배기량, 연비 km/L 또는 전비 km/kWh). 연비는 그 엔진에서 가장 좋은 사양
ENG = {"hyundai-avante": [("가솔린", 1999, 14.3), ("하이브리드", 1580, 21.2)], "hyundai-tucson": [("하이브리드", 1598, 17.4), ("터보", 1598, 12.2)],
       "hyundai-santafe": [("하이브리드", 1598, 15.6), ("터보", 2497, 10.6)], "hyundai-sonata": [("하이브리드", 1999, 19.4), ("2.0", 1999, 12.6), ("1.6 터보", 1598, 13.5)],
       "hyundai-grandeur": [("하이브리드", 1598, 18.4), ("가솔린", 2497, 11.6)], "kia-sorento": [("하이브리드", 1598, 15.7), ("터보", 2497, 10.8)],
       "kia-sportage": [("하이브리드", 1598, 16.3), ("LPG", 1999, 9.2), ("터보", 1598, 12.3)], "kia-seltos": [("하이브리드", 1580, 19.5), ("터보", 1598, 12.5)],
       "kia-ray": [("승용", 998, 12.9)], "kia-carnival": [("하이브리드", 1598, 14.0), ("가솔린", 3470, 9.0)], "tesla-model-y": [("RWD", 0, 5.6), ("롱레인지", 0, 5.4)]}
def trims(k):
    out = []
    for n, v, _ in CARS[k]["prices"]:
        e = next((e for e in ENG[k] if e[0] in n), None)
        if e: out.append([n, v, e[1], e[2]])
        else: assert "밴" in n or "모델 Y L" in n, (k, n)   # 화물차와 전비를 확인하지 못한 트림은 뺀다
        assert not e or not e[1] or e[1] in [c for _, c in CARS[k]["tax"]], (k, n, "배기량")
    return out
DATA = {k: {"n": c["name"], "t": trims(k)} for k, c in CARS.items()}

def acq(price, cc):
    """취득세(만원): 부가세를 뺀 값의 7%, 경차는 4%에서 75만원까지 면제"""
    return max(0, price / 1.1 * .04 - 75) if 0 < cc < 1000 else price / 1.1 * .07
assert round(acq(4000, 2000), 1) == 254.5 and acq(1555, 998) == 0   # 글 9의 표와 같아야 한다

JS = "const D=" + json.dumps(DATA, ensure_ascii=False, separators=(",", ":")) + """;
const $=i=>document.getElementById(i),v=i=>Math.max(0,parseFloat($(i).value)||0),man=n=>Math.round(n).toLocaleString('ko-KR')+'만원';
function cost(o){ // 금액은 만원, 유가·전기요금은 원
  const car=o.price+o.opt,cc=o.cc;
  const acq=cc>0&&cc<1000?Math.max(0,car/1.1*.04-75):car/1.1*.07;
  const loan=Math.max(0,car-o.sub-o.down),r=o.rate/1200,n=Math.max(1,Math.round(o.months));
  const pay=loan?(r?loan*r/(1-Math.pow(1+r,-n)):loan/n):0;
  const tax=(cc?cc*(cc<=1000?80:cc<=1600?140:200):100000)*1.3/1e4;
  const fuel=o.eff>0?o.km/o.eff*o.unit/1e4:0,run=tax+fuel+o.ins;
  return {acq,loan,pay,interest:pay*n-loan,tax,fuel,run,first:Math.min(o.down,car-o.sub)+acq+pay*Math.min(12,n)+run,month:pay+run/12,after:run/12};
}
const T=()=>D[$('car').value].t[$('trim').value];
function fillTrim(){$('trim').innerHTML=D[$('car').value].t.map((t,i)=>`<option value="${i}">${t[0]} · ${t[1].toLocaleString('ko-KR')}만원</option>`).join('');}
function setTrim(){const t=T(),ev=!t[2],lpg=t[0].includes('LPG');$('eff').value=t[3];$('effL').textContent=ev?'전비 (km/kWh)':'복합연비 (km/L)';$('unitL').textContent=ev?'충전요금 (원/kWh)':lpg?'LPG 가격 (원/L, 직접 입력)':'휘발유 가격 (원/L)';$('unit').value=ev?300:lpg?'':1810;$('subBox').hidden=!ev;if(!ev)$('sub').value=0;}
function calc(){const t=T(),r=cost({price:t[1],cc:t[2],opt:v('opt'),sub:v('sub'),down:v('down'),rate:v('rate'),months:v('months'),km:v('km'),eff:v('eff'),unit:v('unit'),ins:v('ins')});
  $('oFirst').textContent=man(r.first);$('oMonth').textContent=man(r.month);$('oAfter').textContent=man(r.after);$('oAcq').textContent=man(r.acq);$('oPay').textContent=man(r.pay);$('oInt').textContent=man(r.interest);$('oTax').textContent=man(r.tax);$('oFuel').textContent=v('unit')?man(r.fuel):'가격을 넣어 주세요';}
$('car').innerHTML=Object.entries(D).map(([k,c])=>`<option value="${k}">${c.n}</option>`).join('');
const q=new URLSearchParams(location.search).get('car');$('car').value=D[q]?q:'kia-sorento';
$('car').addEventListener('change',()=>{fillTrim();setTrim();calc();});$('trim').addEventListener('change',()=>{setTrim();calc();});
document.querySelectorAll('main .card input').forEach(e=>e.addEventListener('input',calc));fillTrim();setTrim();calc();"""
field = lambda i, label, val, step="1": f'<div><label for="{i}"{f" id={i}L" if i in ("eff", "unit") else ""}>{label}</label><input id="{i}" type="number" inputmode="decimal" min="0" step="{step}" value="{val}"></div>'
box = lambda i, label, big="": f'<div class="box{big}"><small>{label}</small><b id="{i}">-</b></div>'
def cost_page():
    b = ['<a class="back-top" href="../../cars/">← 차종별 가격 비교</a>', "<h1>신차 총비용 계산기<br>첫해 얼마, 매달 얼마?</h1>", f'<div class="meta">차값 기준일 {ASOF_KO}</div>',
         '<p class="summary">차를 고르면 취득세, 월 할부금, 자동차세, 기름값, 보험료를 더해 첫해에 드는 돈과 매달 드는 돈을 보여줍니다. 입력값은 브라우저 안에서만 계산합니다.</p>',
         '<section class="card" aria-label="총비용 계산"><h2>1. 어떤 차인가요</h2><div class="row"><div><label for="car">차종</label><select id="car"></select></div><div><label for="trim">트림</label><select id="trim"></select></div>'
         + field("opt", "옵션 가격 (만원)", 0, "10") + '<div id="subBox" hidden><label for="sub">전기차 보조금, 국비+지자체 (만원)</label><input id="sub" type="number" inputmode="decimal" min="0" step="10" value="0"></div></div>'
         + '<h2>2. 어떻게 사나요</h2><div class="row">' + field("down", "처음에 내는 돈 (만원)", 1000, "100") + field("rate", "할부 금리 (연 %)", 5, "0.1") + field("months", "할부 기간 (개월)", 60, "12") + "</div>"
         + '<h2>3. 얼마나 타나요</h2><div class="row">' + field("km", "1년 주행거리 (km)", KM, "1000") + field("eff", "복합연비 (km/L)", "", "0.1") + field("unit", "휘발유 가격 (원/L)", 1810, "10") + field("ins", "1년 보험료 (만원, 예시값)", 80, "5") + "</div>"
         + '<div class="out" aria-live="polite">' + box("oFirst", "첫해에 드는 돈", " big") + box("oMonth", "할부 기간에 매달 드는 돈", " big") + box("oAcq", "취득세(한 번)") + box("oPay", "월 할부금") + box("oInt", "할부 이자 합계") + box("oFuel", "1년 기름값·충전비") + box("oTax", "1년 자동차세") + box("oAfter", "할부가 끝난 뒤 매달") + "</div></section>",
         '<h2 class="ch">어떻게 계산하나</h2>',
         "<p>첫해에 드는 돈은 처음에 내는 돈, 취득세, 12개월 할부금, 자동차세, 기름값, 보험료를 더한 값입니다. 매달 드는 돈은 월 할부금에 자동차세·기름값·보험료를 12로 나눈 값을 더했습니다.</p>",
         table("계산에 쓴 기준", ["항목", "기준"], [("취득세", "부가세를 뺀 차값의 7%. 경차는 4%이고 75만원까지 면제(2027년 말까지)"), ("할부금", "매달 같은 금액을 갚는 방식"), ("자동차세", "새 차, 비영업용, 교육세 포함"), ("하이브리드 차값", "세금 감면이 끝난 2027년 반출 기준"), ("휘발유 1,810원", "2026년 12월 넷째 주 전국 평균(오피넷)"), ("보험료 80만원", "예시값. 나이와 경력에 따라 크게 다름")]),
         '<p class="note">탁송료, 공채, 번호판 비용, 정비비, 감가는 넣지 않았습니다. 다자녀 감면도 뺐습니다. 전기차 취득세 감면(2027년 최대 90만원, 12월 29일 국회 통과)은 공포 전이라 넣지 않았으니, 전기차는 취득세에서 90만원까지 빼고 보세요. 연비는 그 엔진에서 가장 좋은 사양이라 큰 휠이나 사륜구동을 고르면 낮춰 넣으세요. 보조금은 <a href="https://ev.or.kr/" target="_blank" rel="noopener">무공해차 통합누리집</a>에서 확인하세요.</p>',
         '<h2 class="ch">함께 볼 글</h2><ul class="car-links">' + "".join(f'<li><a href="../../posts/{i}/">{esc(title_of(i))}</a></li>' for i in (9, 33, 4, 2)) + '<li><a href="../../calculator/">내연기관차와 전기차 유지비 비교 계산기</a></li><li><a href="../../tools/car-tax/">자동차세 연납 계산기</a></li></ul>',
         '<a class="back" href="../../">← DRIVENOTE 홈으로 돌아가기</a>']
    return page("tools/car-cost", "신차 총비용 계산기: 첫해 비용과 월 비용", "차종과 트림을 고르면 취득세, 월 할부금, 자동차세, 기름값, 보험료를 더해 첫해에 드는 돈과 매달 드는 돈을 계산합니다. 국산 인기 차종과 모델 Y 가격이 들어 있습니다.", b, "WebApplication", script=JS)

# ---- 두 차 비교 ----
def total(price, cc, eff, years):
    """차값 + 취득세 + 기름값 + 자동차세(3년차부터 해마다 5% 경감, 최대 50%), 만원"""
    road = sum(tax(cc)[0] / 1e4 * (1 - min(.5, max(0, y - 2) * .05)) for y in range(1, years + 1))
    return price + acq(price, cc) + KM / eff * FUEL / 1e4 * years + road
PAIRS = {
"sorento-vs-santafe": ("kia-sorento", "hyundai-santafe", "가격과 유지비만 보면 쏘렌토가 유리합니다. 싼타페는 12월에 부분변경된 새 모델이라 에어백 10개와 페달 오조작 안전 보조가 기본입니다. 크기는 싼타페가 65mm 길고 휠베이스는 2,815mm로 같습니다.",
   "새 디자인과 기본 안전 장비에 200만원 넘게 더 쓸 뜻이 있으면 싼타페, 아니면 쏘렌토부터 견적을 받아 보세요."),
"tucson-vs-sportage": ("hyundai-tucson", "kia-sportage", "투싼은 완전변경된 새 모델이고 하이브리드 연비가 1.1km/L 좋습니다. 스포티지는 차값이 낮고 하이브리드 출고도 빠릅니다. 12월 기준 스포티지는 4~5주, 투싼은 약 3개월입니다.",
   "빨리 받고 싶거나 값이 먼저면 스포티지, 새 모델과 넓은 트렁크(645L)가 먼저면 투싼이 맞습니다."),
"avante-vs-sonata": ("hyundai-avante", "hyundai-sonata", "아반떼는 차값과 기름값이 모두 적게 듭니다. 쏘나타는 길이가 약 145mm 더 길어 뒷자리와 트렁크에서 여유가 있습니다.",
   "혼자나 둘이 타면 아반떼로 충분합니다. 뒷자리에 어른이 자주 타면 쏘나타를 직접 앉아 보고 고르세요."),
}
def josa(w, a, b): return w + (a if (ord(w[-1]) - 0xAC00) % 28 else b)
def compare_page(slug):
    a, c, diff, pick = PAIRS[slug]; A, C = CARS[a], CARS[c]; na, nc = A["short"], C["short"]
    def spec(k, hev):
        g, h, pg, ph, _ = CARS[k]["compare"]; price, eff = (ph, h) if hev else (pg, g)
        t = next(t for t in DATA[k]["t"] if t[1] == price and t[3] == eff)
        return price, t[2], eff, t[0]
    b = [f'<a class="back-top" href="../">← 두 차 비교</a>', f"<h1>{na}와 {nc} 비교<br>몇 년 타면 어느 쪽이 이득일까</h1>".replace("투싼와", "투싼과"), f'<div class="meta">기준일 {ASOF_KO} · 시작 트림 기준</div>']
    body, leads = [], []
    for hev, label in ((False, "가솔린"), (True, "하이브리드")):
        x, y = spec(a, hev), spec(c, hev); rows = [("시작 트림", x[3], y[3]), ("차값", man(x[0]), man(y[0])), ("복합연비", f"{x[2]}km/L", f"{y[2]}km/L"), ("1년 자동차세", won(tax(x[1])[0]), won(tax(y[1])[0]))]
        d = {}
        for n in (3, 5, 10):
            p, q = total(*x[:3], n), total(*y[:3], n); d[n] = q - p
            rows.append((f"{n}년 총비용", man(round(p)), man(round(q))))
        cheap, dear = (na, nc) if d[5] > 0 else (nc, na)
        cross = next((n for n in range(1, 31) if (total(*x[:3], n) < total(*y[:3], n)) != (d[3] > 0)), None)
        leads.append(f"{label}은 {josa(cheap, '이', '가')} 약 {abs(d[5]):.0f}만원".replace("하이브리드은", "하이브리드는"))
        txt = f"<strong>5년을 타면 {josa(cheap, '이', '가')} 약 {abs(d[5]):.0f}만원 적게 듭니다.</strong> "
        txt += f"약 {cross}년째부터는 {josa(dear, '이', '가')} 더 적게 듭니다." if cross else f"차값과 유지비를 합치면 30년을 타도 순서가 바뀌지 않습니다."
        body += [f'<h2 class="ch">{label}끼리 비교하면</h2>', table(f"1년 {KM:,}km, 휘발유 1L {FUEL:,}원 기준", ["항목", na, nc], rows), f"<p>{txt}</p>"]
    desc = f"5년을 타면 {leads[0]}, {leads[1]} 적게 듭니다. 차값, 취득세, 기름값, 자동차세를 더해 3년·5년·10년 총비용을 비교했습니다."
    b += [f'<p class="summary">{esc(desc)}</p>', *body, '<h2 class="ch">돈 말고 다른 점</h2>', f"<p>{esc(diff)}</p>", '<h2 class="ch">이렇게 고르세요</h2>', f"<p>{esc(pick)}</p>",
          '<p class="note">총비용은 차값, 취득세, 기름값, 자동차세를 더한 값입니다. 보험료, 정비비, 할부 이자, 중고로 팔 때 값은 넣지 않았습니다. 시작 트림의 기본 품목이 서로 달라 같은 옵션으로 맞추면 차이가 바뀔 수 있습니다. 하이브리드는 세금 감면이 끝난 2027년 반출 가격입니다.</p>',
          f'<div class="car-act"><a href="../../tools/car-cost/?car={a}" data-track="car_cost_click">{na} 비용 계산하기</a><a href="../../tools/car-cost/?car={c}" data-track="car_cost_click">{nc} 비용 계산하기</a></div>',
          '<h2 class="ch">더 자세히 보기</h2><ul class="car-links">' + "".join(f'<li><a href="../../cars/{k}/">{CARS[k]["name"]} 트림별 가격과 제원</a></li>' for k in (a, c)) + "".join(f'<li><a href="../{s}/">{names(s)}</a></li>' for s in PAIRS if s != slug) + f'<li><a href="../../posts/33/">{esc(title_of(33))}</a></li></ul>',
          '<p class="meta car-src">가격과 연비는 제조사 가격표 기준이고, 출처는 각 차종 페이지 아래에 있습니다.</p>', '<a class="back" href="../../">← DRIVENOTE 홈으로 돌아가기</a>']
    pic = {"kia-sorento": "images/kia-sorento-a07.jpg", "hyundai-tucson": "images/hyundai-tucson-n01.jpg", "hyundai-avante": "images/hyundai-avante-n01.jpg"}[a]
    return page(f"compare/{slug}", f"{names(slug)}: 5년 총비용과 고르는 법", desc, b, og=pic, crumbs=[("두 차 비교", BASE + "/compare/")])
def names(slug): return " vs ".join(CARS[k]["short"] for k in PAIRS[slug][:2])
def compare_index(done):
    b = ['<a class="back-top" href="../../">← 홈으로</a>', "<h1>두 차 비교</h1>", f'<div class="meta">기준일 {ASOF_KO}</div>', '<p class="summary">많이 고민하는 두 차를 같은 조건에 놓고, 몇 년 타면 어느 쪽이 돈이 덜 드는지 계산했습니다.</p>',
         '<ul class="car-links">' + "".join(f'<li><a href="../../compare/{s}/">{names(s)}<br><span class="note" style="font-weight:400">{esc(d)}</span></a></li>' for s, (_, _, d) in zip(PAIRS, done)) + "</ul>",
         '<div class="car-act"><a href="../../cars/">인기 차종 가격 비교</a><a href="../../tools/car-cost/">신차 총비용 계산기</a></div>', '<a class="back" href="../../">← DRIVENOTE 홈으로 돌아가기</a>']
    return page("compare", "두 차 비교: 몇 년 타면 어느 쪽이 이득일까", "쏘렌토와 싼타페, 투싼과 스포티지, 아반떼와 쏘나타를 차값, 취득세, 기름값, 자동차세까지 더해 비교했습니다.", b, "CollectionPage")

# ---- 이달의 차 값 ----
def monthly():
    t = (SITE / "posts.js").read_text(encoding="utf-8"); posts = {p["id"]: p for p in json.JSONDecoder().raw_decode(t[t.index("const POSTS = ") + 14:])[0]}
    plain = lambda x: re.sub(r"\[\[(?:내부)?링크: ([^|\]]+) \|[^\]]+\]\]", r"\1", x).replace("==", "")
    secs, months = [], set()
    for i, head in ((5, "국산차 할인"), (23, "수입차 할인율"), (14, "신차 출고 대기 기간"), (17, "중고차 시세")):
        p = posts[i]; m = int(re.search(r"(\d+)월", p["title"])[1]); y = int((p.get("updated") or p["date"])[:4]); months.add((y, m))
        lead = re.search(r"==(.+?)==", p["body"][0])[1]
        cap, *lines = next(x for x in p["body"] if x.startswith("[표:"))[4:-1].strip().split("\n"); rows = [[plain(c.strip()) for c in l.split("|")] for l in lines]
        secs += [f'<h2 class="ch">{head}</h2>', f"<p>{esc(lead)}</p>", table(plain(cap), rows[0], rows[1:]), f'<p class="note">확인일 {p.get("updated") or p["date"]} · <a href="../../posts/{i}/">조건과 출처 자세히 보기</a></p>']
    assert len(months) == 1, ("글 5·23·14·17의 달이 서로 다르다", months)
    (y, m), = months; ym = f"{y}년 {m}월"
    b = ['<a class="back-top" href="../../">← 홈으로</a>', f"<h1>이달의 차 값<br>{ym}</h1>", f'<div class="meta">매달 같은 주소에서 새 숫자로 바꿉니다</div>', '<p class="summary">차를 사기 전에 볼 네 가지, 국산차 할인과 수입차 할인율, 출고 대기 기간, 중고차 시세를 한곳에 모았습니다.</p>', *secs,
         '<div class="car-act"><a href="../../tools/car-cost/">신차 총비용 계산기</a><a href="../../compare/">두 차 비교</a></div>', '<p class="note">할인과 출고 기간은 영업점 재고에 따라 다릅니다. 계약 전에 견적서로 확인하세요.</p>', '<a class="back" href="../../">← DRIVENOTE 홈으로 돌아가기</a>']
    return page("monthly", f"이달의 차 값: {ym} 할인·출고·중고 시세", f"{ym} 국산차 할인, 수입차 할인율, 신차 출고 대기 기간, 중고차 시세를 표로 모았습니다. 매달 같은 주소에서 갱신합니다.", b, og="images/kia-sorento-a07.jpg")

# ---- 전기차 보조금 표 (2027 지침이 확정되면 공개) ----
# (차종·트림, 세제혜택 후 가격, 2026 국비, 2027 국비). 2027 칸을 모두 채우고 GUIDE에 확정 지침 주소를 넣으면 site/ev-subsidy/로 나간다.
# 가격은 제조사 가격표 2026-12-01 기준, 국비는 ev.or.kr 2026-12-29 조회. 2027년 1월에 가격도 다시 확인할 것
GUIDE = ""
EVS = [("기아 레이 EV 라이트", 2852, 457, None), ("기아 EV3 에어 스탠다드", 3995, 479, None), ("기아 EV3 에어 롱레인지", 4415, 565, None),
       ("기아 EV4 에어 스탠다드 (17인치)", 4042, 522, None), ("기아 EV4 에어 롱레인지", 4462, 565, None), ("기아 EV5 에어 스탠다드 (18인치)", 4183, 466, None), ("기아 EV5 에어 롱레인지", 4603, 562, None),
       ("기아 EV6 라이트 스탠다드", 4360, 511, None), ("기아 EV6 라이트 롱레인지 (19인치)", 4760, 580, None), ("현대 코나 일렉트릭 E-Value+", 4152, 437, None),
       ("현대 아이오닉 5 E-Value+", 4735, 493, None), ("현대 아이오닉 6 E-Value+ 스탠다드", 4856, 570, None), ("현대 아이오닉 6 E-Lite 롱레인지 (18인치)", 5064, 580, None), ("테슬라 모델 Y 프리미엄 RWD", 4999, 180, None)]
def ev_page():
    ready = bool(GUIDE) and all(x[3] is not None for x in EVS)
    rows = [(n, man(p), man(a), man(p - a), man(b) if b is not None else "미정", man(p - b) if b is not None else "미정") for n, p, a, b in sorted(EVS, key=lambda x: x[1])]
    b = ['<a class="back-top" href="../../">← 홈으로</a>', "<h1>2027년 전기차 보조금<br>차종별로 얼마에 사나</h1>", f'<div class="meta">기준일 {ASOF_KO}</div>', '<p class="summary">차종별 국비 보조금과 국비를 뺀 가격입니다. 지자체 보조금은 지역마다 달라 넣지 않았으니, 표의 금액에서 우리 지역 지원금을 한 번 더 빼면 됩니다.</p>',
         table("국비 보조금과 국비를 뺀 가격", ["차종", "차값", "2026 국비", "2026 국비 뺀 값", "2027 국비", "2027 국비 뺀 값"], rows),
         '<p class="note">차값은 제조사 가격표의 세제혜택 후 가격입니다. 휠 크기와 구동방식에 따라 국비가 달라집니다. 출처: <a href="https://ev.or.kr/" target="_blank" rel="noopener">무공해차 통합누리집</a>' + (f' · <a href="{GUIDE}" target="_blank" rel="noopener">2027년 보조금 지침</a>' if GUIDE else "") + "</p>",
         '<div class="car-act"><a href="../../tools/car-cost/?car=tesla-model-y">보조금 넣고 총비용 계산하기</a><a href="../../posts/25/">바뀌는 기준 보기</a></div>', '<a class="back" href="../../">← DRIVENOTE 홈으로 돌아가기</a>']
    r = page("ev-subsidy", "2027년 전기차 보조금: 차종별 국비와 국비 뺀 가격", "국산 인기 전기차와 모델 Y의 국비 보조금, 국비를 뺀 가격을 표로 정리했습니다.", b, og="images/hyundai-ioniq5-a04.jpg", root=SITE if ready else SITE.parent / "drafts")
    return [r] if ready else []

if __name__ == "__main__":
    pairs = [compare_page(s) for s in PAIRS]
    done = [cost_page(), compare_index(pairs), *pairs, monthly(), *ev_page()]
    sm = SITE / "sitemap.xml"; t = sm.read_text(encoding="utf-8")
    for _, u, _ in done: t = re.sub(rf"  <url>\n    <loc>{re.escape(u)}</loc>.*?</url>\n", "", t, flags=re.S)
    sm.write_text(t.replace("</urlset>", "".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{ASOF}</lastmod>\n    <priority>0.8</priority>\n  </url>\n" for _, u, _ in done) + "</urlset>"), encoding="utf-8", newline="\n")
    ll = SITE / "llms.txt"; t = re.sub(r"## 계산기·비교\n.*?(?=## 안내)", "", ll.read_text(encoding="utf-8"), flags=re.S)
    ll.write_text(t.replace("## 안내", "## 계산기·비교\n\n" + "".join(f"- [{n}]({u}): {d}\n" for n, u, d in done) + "\n## 안내", 1), encoding="utf-8", newline="\n")
    print(*[(n, d) for n, _, d in done], sep="\n")
