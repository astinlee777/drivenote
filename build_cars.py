#!/usr/bin/env python3
"""차종 페이지(site/cars/*)와 비교 페이지(site/cars/) 생성. 가격·연비가 바뀌면 CARS와 ASOF만 고쳐 다시 실행한다: python build_cars.py"""
import html, json, pathlib, re
from PIL import Image

SITE = pathlib.Path(__file__).parent / "site"
BASE = "https://car.grepmoney.com"
ASOF = "2026-12-29"
ko = lambda d: "{}년 {}월 {}일".format(*map(int, d.split("-")))
ASOF_KO = ko(ASOF)
KIA = "https://www.kia.com/kr/vehicles/{}/price"
HY = "https://www.hyundai.com/kr/ko/e/vehicles/{}/intro"
# 하이브리드 개별소비세 감면은 2026-12-31 반출분으로 끝났다. 값은 감면 없는 가격이고, 2026년 반출 재고차는 100만원 낮다(카니발은 원래 감면 표기가 없음)
HEV = "2026년 반출 재고차 {:,}만원"

# prices: (구분, 만원, 비고) / specs: (항목, 값) / mpg: (구분, km/L, 조건) / tax: (구분, 배기량cc 또는 None=전기차)
# compare: (가솔린 연비, 하이브리드 연비, 가솔린 가격, 하이브리드 가격, 가격 조건)
CARS = {
"hyundai-avante": dict(name="현대 아반떼", short="아반떼", kind="준중형 세단",
  intro="완전변경된 디 올 뉴 아반떼입니다. 가솔린은 2.0으로 커졌고, 하이브리드는 1.6을 씁니다.",
  prices=[("2.0 가솔린 모던",2398,""),("2.0 가솔린 프리미엄",2771,""),("2.0 가솔린 인스퍼레이션",3152,""),
          ("1.6 하이브리드 모던",3042,HEV),("1.6 하이브리드 프리미엄",3361,HEV),("1.6 하이브리드 인스퍼레이션",3699,HEV)],
  specs=[("엔진","2.0 가솔린 149마력 · 1.6 하이브리드 157마력(합산)"),("전장×전폭","4,765 × 1,855mm"),("휠베이스","2,750mm"),("승차정원","5인승")],
  mpg=[("2.0 가솔린",14.3,"16인치"),("1.6 하이브리드",21.2,"17인치")], tax=[("2.0 가솔린",1999),("1.6 하이브리드",1580)],
  compare=(14.3,21.2,2398,3042,"2027년 반출 기준"), posts=[33,27,28,9], old_photo="", pics=["hyundai-avante-n01","hyundai-avante-n02","hyundai-avante-interior-n01","hyundai-avante-interior-n02"],
  src=[("현대차 아반떼",HY.format("the-all-new-avante")),("현대차그룹 출시 보도자료","https://www.hyundaimotorgroup.com/ko/news/hyundai-motor-company-all-new-avante")]),
"hyundai-tucson": dict(name="현대 투싼", short="투싼", kind="준중형 SUV",
  intro="완전변경된 디 올 뉴 투싼입니다. 1.6 가솔린 터보와 1.6 하이브리드 두 가지이며 디젤은 없습니다.",
  prices=[("1.6 터보 H-Pick",3140,""),("1.6 터보 익스클루시브",3530,""),("1.6 터보 인스퍼레이션",3790,""),
          ("하이브리드 H-Pick",3715,HEV),("하이브리드 익스클루시브",4090,HEV),("하이브리드 인스퍼레이션",4370,HEV)],
  specs=[("엔진","1.6 가솔린 터보 193마력 · 1.6 터보 하이브리드 245마력(합산)"),("크기","이전 모델보다 전장 60mm, 전폭 40mm, 휠베이스 30mm 증가"),("트렁크","645L"),("승차정원","5인승")],
  mpg=[("1.6 가솔린 터보",12.2,"17인치 2WD"),("1.6 터보 하이브리드",17.4,"17인치 2WD")], tax=[("1.6 터보 · 하이브리드",1598)],
  compare=(12.2,17.4,3140,3715,"2027년 반출 기준"), posts=[33,10,14,9], old_photo="", pics=["hyundai-tucson-n01","hyundai-tucson-n02","hyundai-tucson-n03","hyundai-tucson-interior-n01"],
  src=[("현대차 투싼",HY.format("the-all-new-tucson")),("신형 투싼 출시 기사(오토뷰)","https://www.autoview.co.kr/ko-kr/articles/102161")]),
"hyundai-santafe": dict(name="현대 싼타페", short="싼타페", kind="중형 SUV", rank="2026년 12월 부분변경 · 11월 신규등록 10위 밖",
  intro="2026년 12월에 부분변경된 더 뉴 싼타페입니다. 2.5 가솔린 터보와 1.6 하이브리드가 있고 5·6·7인승을 고를 수 있습니다.",
  prices=[("2.5 터보 익스클루시브",3856,""),("2.5 터보 H-Pick",4229,""),("2.5 터보 XRT",4379,""),("2.5 터보 캘리그래피",4809,""),("2.5 터보 블랙 잉크",4859,""),
          ("하이브리드 익스클루시브",4314,HEV),("하이브리드 H-Pick",4693,HEV),("하이브리드 XRT",4843,HEV),("하이브리드 캘리그래피",5239,HEV),("하이브리드 블랙 잉크",5289,HEV)],
  specs=[("엔진","2.5 가솔린 터보 278마력 · 1.6 터보 하이브리드 242마력(합산)"),("전장×전폭×전고","4,880 × 1,900 × 1,720mm (루프랙 1,770mm)"),("휠베이스","2,815mm"),("승차정원","5·6·7인승")],
  mpg=[("2.5 가솔린 터보",10.6,"5인승 18인치 2WD"),("1.6 터보 하이브리드",15.6,"18인치 2WD")], tax=[("1.6 터보 하이브리드",1598),("2.5 가솔린 터보",2497)],
  compare=(10.6,15.6,3856,4314,"2027년 반출 기준"), posts=[19,33,14,9], old_photo="사진은 부분변경 전 모델입니다. 새 디자인은 공식 홈페이지에서 확인하세요.",
  pics=["hyundai-santafe","hyundai-santafe-a01","hyundai-santafe-a03","hyundai-santafe-interior"],
  src=[("더 뉴 싼타페 가격표(PDF)","https://www.hyundai.com/contents/repn-car/catalog/the-new-santafe_price.pdf"),("더 뉴 싼타페 하이브리드 가격표(PDF)","https://www.hyundai.com/contents/repn-car/catalog/the-new-santafe-hybrid_price.pdf"),("싼타페 제원표(PDF)","https://www.hyundai.com/contents/repn-car/catalog/spec/santafe-hybrid-27fl-spec.pdf")]),
"hyundai-sonata": dict(name="현대 쏘나타", short="쏘나타", kind="중형 세단",
  intro="쏘나타 디 엣지입니다. 2.0과 1.6 터보 가솔린, LPG, 하이브리드, 2.5 터보 N 라인까지 고를 수 있습니다.",
  prices=[("2.0 가솔린 프리미엄",2876,""),("2.0 가솔린 S",3028,""),("2.0 가솔린 익스클루시브",3321,""),("2.0 가솔린 인스퍼레이션",3615,""),
          ("1.6 터보 프리미엄",2943,""),("1.6 터보 S",3095,""),("1.6 터보 익스클루시브",3388,""),("1.6 터보 인스퍼레이션",3681,""),
          ("하이브리드 프리미엄",3428,HEV),("하이브리드 S",3550,HEV),("하이브리드 익스클루시브",3842,HEV),("하이브리드 인스퍼레이션",4152,HEV)],
  specs=[("엔진","2.0 가솔린 160마력 · 1.6 터보 180마력 · 2.5 터보 290마력 · 2.0 LPG 146마력 · 2.0 하이브리드 195마력(합산)"),("전장×전폭×전고","약 4,910 × 1,860 × 1,445mm"),("승차정원","5인승")],
  mpg=[("2.0 가솔린",12.6,"17인치"),("1.6 가솔린 터보",13.5,"17인치"),("2.5 가솔린 터보",11.1,"19인치"),("2.0 LPG",9.7,"17인치"),("2.0 하이브리드",19.4,"16인치")],
  tax=[("2.0 가솔린 · LPG · 하이브리드",1999),("1.6 가솔린 터보",1598),("2.5 가솔린 터보",2497)],
  compare=(12.6,19.4,2876,3428,"2027년 반출 기준"), posts=[33,28,27,9], old_photo="",
  src=[("현대차 쏘나타 디 엣지",HY.format("sonata-the-edge")),("2027 쏘나타 공식 가격표(PDF)","https://www.hyundai.com/contents/repn-car/catalog/sonata-2027-price.pdf")]),
"hyundai-grandeur": dict(name="현대 그랜저", short="그랜저", kind="준대형 세단",
  intro="2026년 5월에 부분변경된 더 뉴 그랜저입니다. 2.5와 3.5 가솔린, 3.5 LPG, 1.6 하이브리드가 있습니다.",
  prices=[("가솔린 프리미엄",4245,""),("가솔린 익스클루시브",4694,""),("가솔린 캘리그래피",5310,""),
          ("하이브리드 프리미엄",4933,HEV),("하이브리드 익스클루시브",5382,HEV),("하이브리드 캘리그래피",5999,HEV)],
  specs=[("엔진","2.5 가솔린 198마력 · 3.5 가솔린 300마력 · 3.5 LPG 240마력 · 1.6 터보 하이브리드 239마력(합산)"),("전장×전폭","5,050 × 1,880mm"),("휠베이스","2,895mm"),("승차정원","5인승")],
  mpg=[("2.5 가솔린",11.6,"18인치 2WD"),("3.5 가솔린",10.0,"18인치 2WD"),("3.5 LPG",7.7,"18인치"),("1.6 터보 하이브리드",18.4,"18인치")],
  tax=[("1.6 터보 하이브리드",1598),("2.5 가솔린",2497),("3.5 가솔린 · LPG",3470)],
  compare=(11.6,18.4,4245,4933,"2027년 반출 기준"), posts=[33,9,4,31], old_photo="사진은 부분변경 전 모델일 수 있습니다. 현행 디자인은 공식 홈페이지에서 확인하세요.",
  src=[("현대차 그랜저",HY.format("the-new-grandeur")),("그랜저 공식 제원표(PDF)","https://www.hyundai.com/contents/repn-car/catalog/spec/grandeur-hybrid-27fl-spec.pdf")]),
"kia-sorento": dict(name="기아 쏘렌토", short="쏘렌토", kind="중형 SUV",
  intro="2027년형 쏘렌토입니다. 2.5 가솔린 터보와 1.6 하이브리드가 있고 5·6·7인승을 고를 수 있습니다.",
  prices=[("2.5 터보 프레스티지",3641,""),("2.5 터보 노블레스",3966,""),("2.5 터보 시그니처",4247,""),("2.5 터보 X-Line",4341,""),
          ("하이브리드 프레스티지",4063,HEV),("하이브리드 노블레스",4399,HEV),("하이브리드 시그니처",4676,HEV),("하이브리드 X-Line",4770,HEV)],
  specs=[("엔진","2.5 가솔린 터보 281마력 · 1.6 터보 하이브리드"),("전장×전폭×전고","4,815 × 1,900 × 1,695mm"),("휠베이스","2,815mm"),("승차정원","5·6·7인승")],
  mpg=[("2.5 가솔린 터보",10.8,"18인치 2WD"),("1.6 터보 하이브리드",15.7,"5인승 2WD"),("1.6 터보 하이브리드",14.8,"6·7인승 2WD")],
  tax=[("1.6 터보 하이브리드",1598),("2.5 가솔린 터보",2497)], compare=(10.8,15.7,3641,4063,"2027년 반출 기준"), posts=[33,14,9,31], old_photo="",
  src=[("기아 쏘렌토 가격",KIA.format("sorento")),("기아 쏘렌토 제원",KIA.format("sorento").replace("price","specification"))]),
"kia-sportage": dict(name="기아 스포티지", short="스포티지", kind="준중형 SUV",
  intro="2027년형 스포티지입니다. 1.6 가솔린 터보, 2.0 LPG, 1.6 하이브리드 가운데 고를 수 있습니다.",
  prices=[("1.6 터보 프레스티지",2944,""),("1.6 터보 노블레스",3322,""),("1.6 터보 시그니처",3557,""),("2.0 LPG 프레스티지",3009,""),
          ("하이브리드 프레스티지",3536,HEV),("하이브리드 노블레스",3903,HEV),("하이브리드 시그니처",4138,HEV)],
  specs=[("엔진","1.6 가솔린 터보 180마력 · 2.0 LPG 146마력 · 1.6 터보 하이브리드"),("전장×전폭×전고","4,685 × 1,865 × 1,660mm"),("휠베이스","2,755mm"),("승차정원","5인승")],
  mpg=[("1.6 가솔린 터보",12.3,"17인치 2WD"),("2.0 LPG",9.2,"17인치 2WD"),("1.6 터보 하이브리드",16.3,"공식 최고값")],
  tax=[("1.6 터보 · 하이브리드",1598),("2.0 LPG",1999)], compare=(12.3,16.3,2944,3536,"2027년 반출 기준"), posts=[33,14,27,9], old_photo="",
  src=[("기아 스포티지 가격",KIA.format("sportage")),("기아 스포티지 제원",KIA.format("sportage").replace("price","specification"))]),
"kia-seltos": dict(name="기아 셀토스", short="셀토스", kind="소형 SUV",
  intro="2027년형 셀토스입니다. 1.6 가솔린 터보와 1.6 하이브리드가 있습니다.",
  prices=[("1.6 터보 트렌디",2575,""),("1.6 터보 프레스티지",2938,""),("1.6 터보 시그니처",3175,""),("1.6 터보 X-Line",3293,""),
          ("하이브리드 트렌디",3073,HEV),("하이브리드 프레스티지",3413,HEV),("하이브리드 시그니처",3650,HEV),("하이브리드 X-Line",3766,HEV)],
  specs=[("엔진","1.6 가솔린 터보 193마력 · 1.6 하이브리드"),("전장×전폭×전고","4,430 × 1,830 × 1,600mm (16인치)"),("휠베이스","2,690mm"),("승차정원","5인승")],
  mpg=[("1.6 가솔린 터보",12.5,"16인치 2WD"),("1.6 하이브리드",19.5,"16인치 2WD")],
  tax=[("1.6 가솔린 터보",1598),("1.6 하이브리드",1580)], compare=(12.5,19.5,2575,3073,"2027년 반출 기준"), posts=[33,27,8,14], old_photo="",
  src=[("기아 셀토스 가격",KIA.format("seltos")),("기아 셀토스 제원",KIA.format("seltos").replace("price","specification"))]),
"kia-ray": dict(name="기아 레이", short="레이", kind="경형 박스카",
  intro="2027년형 레이입니다. 1.0 가솔린 한 가지이고, 승용 모델과 짐칸을 넓힌 밴이 있습니다.",
  prices=[("승용 트렌디",1555,""),("승용 프레스티지",1815,""),("승용 시그니처",1955,""),("승용 X-Line",2060,""),("1인승 밴 트렌디",1480,"")],
  specs=[("엔진","1.0 가솔린 76마력"),("전장×전폭×전고","3,595 × 1,595 × 1,700mm"),("휠베이스","2,520mm")],
  mpg=[("1.0 가솔린",12.9,"14인치"),("1.0 가솔린",12.6,"15인치")], tax=[("1.0 가솔린",998)],
  compare=None, posts=[28,8,2,31], old_photo="",
  src=[("기아 레이 가격",KIA.format("ray")),("기아 레이 제원",KIA.format("ray").replace("price","specification"))]),
"kia-carnival": dict(name="기아 카니발", short="카니발", kind="대형 미니밴",
  intro="2027년형 카니발입니다. 3.5 가솔린이 기본이고, 455만원(9인승 기준)을 더하면 1.6 하이브리드로 바꿀 수 있습니다.",
  prices=[("9인승 가솔린 프레스티지",3686,""),("9인승 가솔린 노블레스",4121,""),("9인승 가솔린 시그니처",4456,""),("7인승 가솔린 노블레스",4382,""),("7인승 가솔린 시그니처",4738,""),
          ("9인승 하이브리드 프레스티지",4141,"455만원 추가"),("9인승 하이브리드 노블레스",4576,"455만원 추가")],
  specs=[("엔진","3.5 가솔린 294마력 · 1.6 터보 하이브리드 245마력(합산)"),("전장×전폭×전고","5,155 × 1,995 × 1,775mm (하이브리드 1,785mm)"),("휠베이스","3,090mm"),("승차정원","7·9인승")],
  mpg=[("3.5 가솔린",9.0,"9인승 18인치"),("1.6 터보 하이브리드",14.0,"9인승 18인치")],
  tax=[("1.6 터보 하이브리드",1598),("3.5 가솔린",3470)], compare=(9.0,14.0,3686,4141,"9인승 프레스티지"), posts=[4,9,14,31], old_photo="",
  src=[("기아 카니발 가격",KIA.format("carnival")),("기아 카니발 제원",KIA.format("carnival").replace("price","specification"))]),
"tesla-model-y": dict(asof="2026-12-27", name="테슬라 모델 Y", short="모델 Y", kind="중형 전기 SUV",
  intro="후륜(RWD), 롱레인지 사륜(AWD), 6인승 모델 Y L 세 가지가 팔립니다. 아래 숫자는 언론·전문 매체 자료 기준이라 주문 화면에서 다시 확인하세요.",
  prices=[("프리미엄 RWD",4999,""),("프리미엄 롱레인지 AWD",6699,""),("모델 Y L AWD (6인승)",7299,"")],
  specs=[("구동","후륜(RWD) · 사륜(AWD)"),("전장×전폭×전고","약 4,790 × 1,982 × 1,624mm (5인승)"),("승차정원","5인승 · 6인승(모델 Y L)")],
  mpg=[], ev=[("프리미엄 RWD","400km","5.6km/kWh"),("프리미엄 롱레인지 AWD","505km","5.4km/kWh"),("모델 Y L AWD","543km","확인 필요")], tax=[("전 트림",None)],
  compare=None, posts=[20,24,11,6], old_photo="",
  src=[("테슬라코리아 모델 Y","https://www.tesla.com/ko_kr/modely"),("트림별 가격·주행거리 정리(EV DBs)","https://www.evdbs.com/info-table/tesla-info/2026-10-04-model-y-juniper-compare/")]),
}

def tax(cc):
    """새 차 기준 연 자동차세(교육세 30% 포함)와 1월 연납액, 10원 단위"""
    base = 100000 if cc is None else cc * (80 if cc <= 1000 else 140 if cc <= 1600 else 200)
    year = base * 1.3
    r10 = lambda n: int(n / 10 + .5) * 10
    return r10(year), r10(year - year * .05 * 334 / 365)
assert tax(2000) == (520000, 496210) and tax(None) == (130000, 124050)  # posts/31 표와 같아야 한다

esc = lambda s: html.escape(str(s), quote=True)
won = lambda n: f"{n:,}원"
man = lambda n: f"{n:,}만원"
def table(cap, head, rows):  # "<a "로 시작하는 칸은 만들어 둔 링크라 그대로 넣는다
    esc = lambda x: x if str(x).startswith("<a ") else html.escape(str(x), quote=True)
    return (f'<div class="tbl-wrap"><table class="car-tbl"><caption>{esc(cap)}</caption><thead><tr>' + "".join(f'<th scope="col">{esc(h)}</th>' for h in head) + "</tr></thead><tbody>"
            + "".join("<tr>" + f'<th scope="row">{esc(r[0])}</th>' + "".join(f"<td>{esc(c)}</td>" for c in r[1:]) + "</tr>" for r in rows) + "</tbody></table></div>")

def picture(src, alt, first=False, sizes="(max-width:700px) 50vw, 400px"):
    """640px·원본 두 크기의 WebP. 없으면 한 번 만든다(누끼 PNG는 원본 크기 하나)"""
    p = SITE / src
    with Image.open(p) as im:
        w, h = im.size
        outs = [(p.with_suffix(".webp"), w)] + ([] if src.endswith(".png") else [(p.with_name(p.stem + "-640.webp"), min(640, w))])
        for o, width in outs:
            if not o.exists():
                i = im if src.endswith(".png") else im.convert("RGB")
                i.resize((width, round(h * width / w))).save(o, "WEBP", quality=80)
    ss = ", ".join(f"../../images/{o.name} {width}w" for o, width in sorted(outs, key=lambda x: x[1]))
    load = 'fetchpriority="high"' if first else 'loading="lazy"'
    return f'<picture><source type="image/webp" srcset="{ss}" sizes="{sizes}"><img src="../../{src}" alt="{esc(alt)}" width="{w}" height="{h}" {load} decoding="async"></picture>'

CSS = """/*car*/
.tbl-wrap{margin:14px 0}
.car-tbl{width:100%;border-collapse:collapse}
.car-tbl caption{text-align:left;font-size:13.5px;opacity:.8;padding:12px 14px 8px}
.car-tbl th,.car-tbl td{padding:11px 14px;border-top:1px solid var(--border);text-align:left;font-size:15px;word-break:keep-all}
.car-tbl thead th{opacity:.8;font-size:13.5px}
.car-tbl td:last-child,.car-tbl thead th:last-child{text-align:right}
.car-key{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:18px 0}
.car-key div{background:var(--surface);border:1px solid var(--border);border-radius:14px;padding:13px}
.car-key small{display:block;color:var(--muted);font-size:13px}.car-key b{font-size:18px;word-break:keep-all}
.car-links{list-style:none;padding:0;margin:12px 0}.car-links li{border-top:1px solid var(--border)}
.car-links a{display:block;padding:12px 2px;font-weight:700}
.car-act{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0}
.car-act a{background:var(--text);color:var(--bg);padding:11px 16px;border-radius:99px;font-weight:700;font-size:14.5px}
main h2.ch{margin-top:34px}.car-hero img,.gallery img{height:auto}.car-tbl td a,.car-tbl th a{text-decoration:underline;text-underline-offset:3px}.car-src a{text-decoration:underline}
@media(max-width:480px){.car-key b{font-size:16px}.car-key div{padding:11px 9px}}
/*car-end*/"""

def title_of(i):
    s = (SITE / f"posts/{i}/index.html").read_text(encoding="utf-8")
    return html.unescape(re.search(r"<title>(.*?)</title>", s)[1]).replace(" | DRIVENOTE", "")

def build(slug, c):
    p = SITE / "cars" / slug / "index.html"
    s = (p if p.exists() else SITE / "cars/kia-sorento/index.html").read_text(encoding="utf-8")  # 새 차종은 쏘렌토 틀로 시작
    p.parent.mkdir(exist_ok=True)
    url = f"{BASE}/cars/{slug}/"
    ASOF = c.get("asof", globals()["ASOF"]); ASOF_KO = ko(ASOF)
    lo, hi = min(x[1] for x in c["prices"]), max(x[1] for x in c["prices"])
    lo_name = min(c["prices"], key=lambda x: x[1])[0]
    if slug == "kia-ray": lo, lo_name = 1555, "승용 트렌디"
    taxes = [tax(cc)[0] for _, cc in c["tax"]]
    eff = f"최대 {max(m[1] for m in c['mpg'])}km/L" if c["mpg"] else "400~543km"
    eff_label = "복합연비" if c["mpg"] else "인증 주행거리"
    taxtxt = won(min(taxes)) + ("부터" if len(taxes) > 1 else "")
    title = f"{c['name']} 가격·{'연비' if c['mpg'] else '주행거리'}·자동차세"
    desc = f"{c['name']} 가격은 {man(lo)}부터({lo_name}), {eff_label} {eff}, 연 자동차세 {taxtxt}입니다. {ASOF_KO} 기준 트림별 가격과 제원을 표로 정리했습니다."
    rank = c.get("rank") or re.search(r'<div class="meta">(2026년 11월 신규등록.*?)</div>', s)[1]
    cat_href, cat = re.search(r'cat-badge" href="([^"]+)">([^<]+)', s).groups()
    hero = re.search(r'<div class="car-hero">(?:<picture>.*?)?<img src="\.\./\.\./(images/[^"?]+)[^"]*"', s)
    hero = None if "rank" in c else hero and hero[1]
    pics = [f"images/{x}.jpg" for x in c["pics"]] if "pics" in c else re.findall(r'<figure>(?:<picture>.*?)?<img src="\.\./\.\./(images/[^"?]+)[^"]*"', s)
    og = f"{BASE}/{pics[0] if pics else hero or "logo-512.png"}"

    b = [f'<a class="back-top" href="../">← 차종별 가격 비교</a><br>\n<a class="cat-badge" href="{cat_href}">{cat}</a>',
         f"<h1>{esc(c['name'])} 가격·제원</h1>", f'<div class="meta">{rank}</div>']
    if hero: b.append(f'<div class="car-hero">{picture(hero, c["name"], True, "(max-width:760px) 85vw, 560px")}</div>')
    if c["old_photo"]: b.append(f'<p class="meta">{esc(c["old_photo"])}</p>')
    b += [f'<p class="summary">{esc(c["intro"])}</p>',
          f'<div class="car-key"><div><small>시작 가격</small><b>{man(lo)}</b></div><div><small>{eff_label}</small><b>{eff}</b></div><div><small>연 자동차세</small><b>{taxtxt}</b></div></div>',
          '<h2 class="ch">트림별 가격</h2>',
          table(f"{ASOF_KO} 확인, 옵션·탁송료·등록비 제외", ["트림", "비고", "가격"], [(n, k.format(v - 100) or "-", man(v)) for n, v, k in c["prices"]])]
    if c["compare"]:
        g, h, pg, ph, cond = c["compare"]
        litre = round(15000 / g - 15000 / h)
        b += ['<h2 class="ch">가솔린과 하이브리드, 얼마나 차이 날까</h2>',
              f"<p>시작 가격은 하이브리드가 <strong>{man(ph - pg)}</strong> 비쌉니다({esc(cond)}). {'' if "9인승" in cond else '하이브리드 개별소비세 감면이 2026년 12월 31일 반출분으로 끝나 감면 없는 가격으로 비교했습니다. '}1년에 15,000km를 타면 공인 복합연비 기준으로 기름을 약 <strong>{litre}L</strong> 덜 씁니다. 휘발유가 L당 1,700원이면 1년에 약 {round(litre * 1700 / 10000)}만원이고, 차이를 돌려받는 데 약 {(ph - pg) / (litre * 1700 / 10000):.1f}년이 걸립니다.</p>"]
    if c["mpg"]:
        b += ['<h2 class="ch">복합연비</h2>', table("정부 신고 연비, 휠 크기와 구동 방식에 따라 다름", ["엔진", "조건", "복합연비"], [(n, k, f"{v}km/L") for n, v, k in c["mpg"]])]
    else:
        b += ['<h2 class="ch">인증 주행거리</h2>', table("복합 기준, 겨울에는 더 짧아집니다", ["트림", "전비", "주행거리"], [(n, e, d) for n, d, e in c["ev"]])]
    cc0 = c["tax"][0][1]
    b += ['<h2 class="ch">1년 자동차세</h2>',
          table("새 차(1~2년차) 비영업용 기준, 지방교육세 포함", ["엔진", "1년 세금", "1월에 미리 내면"], [(n + (f" ({cc:,}cc)" if cc else ""), won(tax(cc)[0]), won(tax(cc)[1])) for n, cc in c["tax"]]),
          "<p>1월에 한꺼번에 내면 약 4.58%를 아낍니다. 2027년 납부 기간은 1월 16일부터 2월 1일까지입니다.</p>",
          f'<div class="car-act"><a href="../../tools/car-tax/?{"cc=%d" % cc0 if cc0 else "type=ev"}" data-track="car_tax_click">자동차세 계산하기</a><a href="../../tools/car-cost/?car={slug}" data-track="car_cost_click">첫해·월 비용 계산하기</a></div>',
          '<h2 class="ch">제원</h2>', '<table class="spec-tbl">' + "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in [("차급", c["kind"])] + c["specs"]) + "</table>"]
    if pics:
        b += ['<h2 class="ch">사진</h2>', '<div class="gallery">' + "".join(f'<figure>{picture(x, c["name"] + (" 실내" if "interior" in x else " 외관"))}</figure>' for x in pics) + "</div>",
              f'<p class="meta">사진 출처: {esc(c["name"].split()[0])} 공식 이미지</p>']
    maker = {"현대": "005380", "기아": "000270"}.get(c["name"].split()[0])
    if maker:
        b.append(f'<div class="car-act"><a href="https://grepmoney.com/stock/{maker}?utm_source=car_grepmoney&utm_medium=cars" data-track="car_stock_click">{c["name"].split()[0]}자동차 주가·순이익 보기</a></div>')
    b += ['<h2 class="ch">사기 전에 읽어 볼 글</h2>', '<ul class="car-links">' + "".join(f'<li><a href="../../posts/{i}/" data-track="car_post_click">{esc(title_of(i))}</a></li>' for i in c["posts"]) + "</ul>",
          f'<p class="meta car-src">기준일 {ASOF_KO}. 출처: ' + " · ".join(f'<a href="{esc(u)}" target="_blank" rel="noopener">{esc(n)}</a>' for n, u in c["src"]) + ". 가격과 구성은 바뀔 수 있으니 계약 전에 공식 가격표를 확인하세요.</p>",
          '<a class="back" href="../../">← DRIVENOTE 홈으로 돌아가기</a>']
    crumbs = [("홈", BASE + "/"), ("차종별 가격", BASE + "/cars/"), (c["name"], url)]
    page = {"@type": "WebPage", "@id": url + "#page", "url": url, "name": title, "description": desc, "inLanguage": "ko", "dateModified": ASOF, "primaryImageOfPage": og}
    p.write_text(fill(s, b, title, desc, url, og, [page], crumbs, slug), encoding="utf-8", newline="\n")
    return title, url, desc

def fill(s, b, title, desc, url, og, nodes, crumbs, slug):
    """페이지 틀 s에 본문·제목·설명·구조화 데이터를 채운다"""
    s = re.sub(r"<main[^>]*>.*?</main>", lambda m: "<main>\n" + "\n".join(b) + "\n</main>", s, count=1, flags=re.S)
    s = re.sub(r"<title>.*?</title>", f"<title>{esc(title)} | DRIVENOTE</title>", s, count=1)
    def meta(s, attr, key, val):
        s, n = re.subn(rf'(<meta {attr}="{re.escape(key)}" content=")[^"]*', lambda m: m[1] + esc(val), s); assert n == 1, (slug, key, n); return s
    s = meta(s, "name", "description", desc)
    for k, v in (("og:type", "website"), ("og:title", title), ("og:description", desc), ("og:url", url), ("og:image", og)): s = meta(s, "property", k, v)
    for k, v in (("twitter:title", title), ("twitter:description", desc), ("twitter:image", og)): s = meta(s, "name", k, v)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*', lambda m: m[1] + url, s)
    s = re.sub(r'<meta property="(?:og:image:(?:width|height)|article:[a-z_]+)"[^>]*>\n?', "", s)
    nodes[0]["publisher"] = {"@type": "Organization", "@id": BASE + "/#org", "name": "DRIVENOTE", "url": BASE + "/"}
    ld = {"@context": "https://schema.org", "@graph": nodes + [{"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(crumbs, 1)]}]}
    blocks = re.findall(r'<script type="application/ld\+json">.*?</script>', s, re.S); assert blocks
    s = s.replace(blocks[0], '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>", 1)
    for x in blocks[1:]: s = s.replace(x, "", 1)
    s = re.sub(r'post_id:27|car:"[^"]*"', f'car:"{slug}"', s)
    return re.sub(r"/\*car\*/.*?/\*car-end\*/\n?", "", s, flags=re.S).replace("</style>", CSS + "\n</style>", 1)

def build_index():
    """10종을 한 표로 비교하는 /cars/. 순서는 홈의 신규등록 순위를 따른다"""
    home = (SITE / "index.html").read_text(encoding="utf-8")
    rank = re.findall(r'<a class="rank-name" href="cars/([\w-]+)/">.*?<span class="rank-num">([\d,]+)대', home)
    extra = [k for k, c in CARS.items() if "rank" in c]
    assert {k for k, _ in rank} | set(extra) == set(CARS), "홈 순위와 CARS가 다르다"
    url, title = f"{BASE}/cars/", "인기 차종 10종 가격·연비·자동차세 비교"
    rows, hev = [], []
    for k, n in rank + [(k, None) for k in extra]:
        c = CARS[k]; name = f'<a href="{k}/">{esc(c["name"])}</a>'
        low = 1555 if k == "kia-ray" else min(x[1] for x in c["prices"])
        t = [tax(cc)[0] for _, cc in c["tax"]]
        if n: rows.append((name, man(low), f"{max(m[1] for m in c['mpg'])}km/L" if c["mpg"] else "전기 400~543km", won(min(t)), f"{n}대"))
        if c["compare"]:
            g, h, pg, ph, cond = c["compare"]; year = (15000 / g - 15000 / h) * 1700 / 10000
            hev.append(((ph - pg) / year, (name, man(ph - pg), f"약 {year:.0f}만원", f"약 {(ph - pg) / year:.1f}년", cond)))
    hev.sort(key=lambda x: x[0])
    lows = sorted((min(x[1] for x in c["prices"]) if k != "kia-ray" else 1555, c["short"]) for k, c in CARS.items())
    best = max(((m[1], c["short"]) for c in CARS.values() for m in c["mpg"]))
    also = " · ".join(f'<a href="{k}/">{esc(CARS[k]["name"])}</a> {man(min(x[1] for x in CARS[k]["prices"]))}부터' for k in extra)
    first = html.unescape(re.search(r">(.*?)</a>", hev[0][1][0])[1])
    desc = f"가장 싼 차는 {lows[0][1]} {man(lows[0][0])}, 연비가 가장 좋은 차는 {best[1]} {best[0]}km/L입니다. 2026년 11월 많이 등록된 10종을 한 표로 비교했습니다."
    b = ['<a class="back-top" href="../">← 홈으로</a>', "<h1>인기 차종 10종 가격·연비·자동차세 비교</h1>",
         f'<div class="meta">기준일 {ASOF_KO} · 2026년 11월 신규등록 순</div>', f'<p class="summary">{esc(desc)} 차 이름을 누르면 트림별 가격과 제원을 볼 수 있습니다.</p>',
         '<h2 class="ch">어떤 차가 얼마부터 시작하나</h2>',
         table("시작 가격은 가장 싼 트림, 연비는 그 차에서 가장 좋은 엔진, 자동차세는 새 차 1년분(교육세 포함) 중 가장 적은 금액", ["차종", "시작 가격", "최고 연비", "자동차세", "11월 등록"], rows),
         f'<p class="car-src">10위 밖이지만 많이 비교하는 차: {also}</p>',
         '<h2 class="ch">하이브리드 웃돈은 몇 년이면 돌려받나</h2>',
         f"<p>1년에 15,000km를 타고 휘발유가 1L에 1,700원이라면, 시작 트림끼리 비교했을 때 <strong>{esc(first)}</strong>의 회수 기간이 약 {hev[0][0]:.1f}년으로 가장 짧습니다. 보유할 기간이 표의 기간보다 짧으면 연료비만으로는 차액을 다 돌려받기 어렵습니다.</p>",
         table("공인 복합연비로 계산, 세금·보험·중고 시세 차이는 뺐습니다", ["차종", "가격 차이", "1년 연료비 차이", "회수 기간", "가격 조건"], [r for _, r in hev]),
         '<p class="car-src">하이브리드 가격은 개별소비세 감면이 끝난 2027년 반출 기준입니다. 2026년에 공장에서 나온 재고차는 100만원 낮습니다(카니발 제외). <a href="../posts/33/">차종별 인상 전후 가격</a>과 <a href="../compare/">두 차 비교</a>도 함께 보세요.</p>',
         '<h2 class="ch">표를 볼 때 주의할 점</h2>',
         "<p>가격에는 옵션·탁송료·등록비가 빠져 있습니다. 휠이 커지거나 사륜구동을 고르면 연비가 내려갑니다. 하이브리드 재고차를 산다면 공장 반출일이 2026년인지 확인하세요.</p>",
         f'<div class="car-act"><a href="../tools/car-tax/" data-track="car_tax_click">자동차세 계산하기</a><a href="../tools/car-cost/" data-track="car_cost_click">첫해·월 비용 계산하기</a></div>',
         '<h2 class="ch">함께 볼 글</h2>', '<ul class="car-links">' + "".join(f'<li><a href="../posts/{i}/" data-track="car_post_click">{esc(title_of(i))}</a></li>' for i in (33, 14, 9, 27)) + "</ul>",
         '<p class="meta car-src">가격과 연비의 출처는 각 차종 페이지 아래에 있습니다. 가격은 바뀔 수 있으니 계약 전에 공식 가격표를 확인하세요.</p>',
         '<a class="back" href="../">← DRIVENOTE 홈으로 돌아가기</a>']
    s = (SITE / "cars/kia-ray/index.html").read_text(encoding="utf-8").replace("../../", "../")
    og = f"{BASE}/images/hyundai-tucson-n01.jpg"
    nodes = [{"@type": "CollectionPage", "@id": url + "#page", "url": url, "name": title, "description": desc, "inLanguage": "ko", "dateModified": ASOF, "primaryImageOfPage": og},
             {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i, "name": CARS[k]["name"], "url": f"{BASE}/cars/{k}/"} for i, (k, _) in enumerate(rank, 1)]}]
    (SITE / "cars/index.html").write_text(fill(s, b, title, desc, url, og, nodes, [("홈", BASE + "/"), ("차종별 가격", url)], "index"), encoding="utf-8", newline="\n")
    return title, url, desc

done = [build(k, v) for k, v in CARS.items()]
done.insert(0, build_index())

# 사이트맵·llms.txt에 차종 페이지 등록
sm = SITE / "sitemap.xml"; t = sm.read_text(encoding="utf-8")
t = re.sub(r"  <url>\n    <loc>[^<]*/cars/[^<]*</loc>.*?</url>\n", "", t, flags=re.S)
t = t.replace("</urlset>", "".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{ASOF}</lastmod>\n    <priority>0.8</priority>\n  </url>\n" for _, u, _ in done) + "</urlset>")
sm.write_text(t, encoding="utf-8", newline="\n")
ll = SITE / "llms.txt"; t = ll.read_text(encoding="utf-8")
t = re.sub(r"## 차종별 가격·제원\n.*?(?=## 안내)", "", t, flags=re.S)
t = t.replace("## 안내", "## 차종별 가격·제원\n\n" + "".join(f"- [{n}]({u}): {d}\n" for n, u, d in done) + "\n## 안내", 1)
if "/tools/car-tax/" not in t: t = t.replace(f"- [문의]({BASE}/contact/)", f"- [자동차세 계산기]({BASE}/tools/car-tax/)\n- [문의]({BASE}/contact/)", 1)
ll.write_text(t, encoding="utf-8", newline="\n")
print(len(done), "페이지 생성(차종 + 비교)")
