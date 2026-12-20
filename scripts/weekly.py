"""주간 콘텐츠 5종의 인스타 카드(1080x1350)와 캡션을 만들어 관리자 본인 텔레그램으로만 보낸다. 토큰 0.

  top5     (일 저녁) 이번 주 대구경북 이슈 TOP5   ← 지난 7일 브리핑
  traffic  (수)      교통 바뀌는 것               ← 지난 7일 브리핑의 교통 기사
  deadline (월)      곧 마감되는 혜택(2주 안)     ← 혜택 수집본(benefits/items.json)
  weekend  (목)      이번 주말 뭐 하지            ← 한국관광공사 행사정보 API (DATA_GO_KR_KEY)
  housing  (화)      대구·경북 청약 일정          ← 한국부동산원 청약홈 API (DATA_GO_KR_KEY)

사용: python scripts/weekly.py --kind auto|top5|traffic|deadline|weekend|housing --data-dir data [--out weekly] [--no-send]
  auto: 실행한 요일(한국 시각)로 종류를 정한다.
"""
import argparse
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from common import notify_admin, now_kst, read_json  # noqa: E402
from weekly_art import THEMES, art, icon  # noqa: E402

BRAND = "오늘의 대구경북"
WD = "월화수목금토일"
e = html.escape
PORTALS = {"네이트", "다음", "네이버", "v.daum.net", "news.nate.com"}
BY_WEEKDAY = {0: "deadline", 1: "housing", 2: "traffic", 3: "weekend", 6: "top5"}

CSS = """*{margin:0;padding:0;box-sizing:border-box}
body{position:relative;width:1080px;height:1350px;font-family:'Noto Sans CJK KR';word-break:keep-all;overflow-wrap:anywhere;
 display:flex;flex-direction:column;padding:96px 88px 84px}
.top{display:flex;justify-content:space-between;align-items:center;font-size:30px;font-weight:700}
.mid{flex:1;display:flex;flex-direction:column;justify-content:center}
.foot{display:flex;justify-content:space-between;gap:24px;border-top:3px solid;padding-top:30px;font-size:28px}
.dark{background:var(--dark);color:var(--dark_ink)}.dark .top{color:var(--accent)}.dark .foot{color:var(--dark_sub);border-color:var(--soft)}
.light{background:var(--light);color:var(--ink)}.light .top{color:var(--ink)}.light .foot{color:var(--sub);border-color:var(--line)}
.art{display:flex;justify-content:center;margin:6px 0 26px}
.kick{display:inline-block;align-self:flex-start;background:var(--accent);color:var(--dark);font-size:32px;font-weight:900;
 padding:10px 28px;border-radius:40px;margin-bottom:26px}
h1{font-size:104px;line-height:1.14;font-weight:900;letter-spacing:-2px}
.lead{font-size:38px;line-height:1.5;color:var(--dark_sub);margin-top:24px}
ol.pv{list-style:none;margin-top:40px}
ol.pv li{display:flex;gap:22px;font-size:34px;line-height:1.4;padding:16px 0;border-top:2px solid var(--soft)}
ol.pv b{color:var(--accent);flex:0 0 44px}
.num{font-size:132px;font-weight:900;line-height:1;color:var(--pop);margin-bottom:28px}
.tag{display:inline-block;align-self:flex-start;background:var(--ink);color:var(--light);font-size:30px;font-weight:700;
 padding:10px 26px;border-radius:40px;margin-bottom:30px}
h2{font-size:66px;line-height:1.3;font-weight:900;letter-spacing:-1px}
p.body{font-size:40px;line-height:1.65;margin-top:40px;color:var(--ink)}
dl{margin-top:44px}
dl div{display:flex;gap:26px;padding:20px 0;border-top:2px solid var(--line);font-size:36px;line-height:1.45}
dt{flex:0 0 170px;font-weight:900;color:var(--sub)}dd{font-weight:500}
.dday{display:inline-block;align-self:flex-start;background:var(--pop);color:#fff;font-size:40px;font-weight:900;padding:8px 26px;border-radius:14px;margin-bottom:26px}
.end h1{font-size:92px}
.ph{width:904px;height:470px;border-radius:28px;background:var(--line);display:flex;align-items:center;justify-content:center;overflow:hidden;margin-bottom:34px;flex:none}
.ph img{max-width:100%;max-height:100%;display:block}
.badges{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:20px}
.badge{font-size:28px;font-weight:700;padding:8px 22px;border-radius:30px;background:var(--ink);color:var(--light)}
.badge.hot{background:var(--pop);color:#fff}
.info{margin-top:20px}
.info div{display:flex;gap:22px;font-size:34px;line-height:1.45;padding:10px 0}
.info b{flex:0 0 96px;color:var(--sub);font-weight:900}
p.ov{font-size:31px;line-height:1.6;color:var(--sub);margin-top:18px}
.g4{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin-top:34px}
.g4 figure{background:var(--soft);border-radius:22px;overflow:hidden}
.g4 .im{height:270px;display:flex;align-items:center;justify-content:center}
.g4.two .im{height:430px}
.g4 img{max-width:100%;max-height:100%}
.g4 figcaption{font-size:27px;font-weight:700;padding:14px 20px;color:var(--dark_ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pc h1{font-size:92px}
ul.lst{list-style:none}
ul.lst li{padding:30px 0;border-top:2px solid var(--line)}
ul.lst li:first-child{border-top:0}
ul.lst h3{font-size:46px;line-height:1.35;font-weight:900}
ul.lst .m{font-size:30px;color:var(--sub);margin-top:10px}
.lh{font-size:34px;font-weight:900;color:var(--pop);margin-bottom:14px}
.hrow{display:flex;justify-content:space-between;align-items:center;margin-bottom:24px}
.hrow .num{margin-bottom:0}
.bars{background:rgba(255,255,255,.55);border-radius:22px;padding:22px 28px;margin-bottom:30px}
.bars .bt{font-size:26px;font-weight:900;color:var(--sub);margin-bottom:8px}
.bar{display:flex;align-items:center;gap:16px;font-size:25px;margin:9px 0}
.bar .l{flex:0 0 330px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:var(--sub)}
.bar .t{flex:1;height:22px;background:var(--line);border-radius:11px;overflow:hidden}
.bar .t i{display:block;height:100%;background:var(--sub);opacity:.4;border-radius:11px}
.bar.on .l{color:var(--ink);font-weight:900}.bar.on .t i{background:var(--pop);opacity:1}
.bar .c{flex:0 0 72px;text-align:right;font-weight:700}
.chips{display:flex;flex-wrap:wrap;gap:10px;margin-top:26px}
.chips span{font-size:26px;padding:6px 16px;border-radius:10px;border:2px solid var(--line);color:var(--sub);font-weight:700}
.kind{display:flex;align-items:center;gap:24px}
.kind .tl{font-size:46px;font-weight:900;line-height:1.2}
.kind .reg{font-size:30px;font-weight:700;color:var(--sub);margin-top:4px}
.tpan{display:flex;align-items:center;gap:34px;background:rgba(255,255,255,.6);border-radius:26px;padding:34px 36px;margin-bottom:34px;position:relative}
.tpan .tl{font-size:50px;font-weight:900;line-height:1.2}
.tpan .reg{font-size:31px;font-weight:700;color:var(--sub);margin-top:8px}
.tpan .wh{display:inline-block;margin-top:16px;font-size:36px;font-weight:900;color:var(--light);background:var(--ink);border-radius:14px;padding:8px 20px}
.tpan .wh b{color:var(--pop);margin-right:12px;font-size:28px}
.tpan .no{position:absolute;right:30px;top:20px;font-size:44px;font-weight:900;color:var(--pop)}
.deco{position:absolute;left:50%;transform:translateX(-50%);bottom:132px;opacity:.16;pointer-events:none}
.deco svg{width:420px;height:294px}
.mid.tops{justify-content:flex-start;padding-top:40px}
.when{display:flex;align-items:baseline;gap:20px;background:var(--ink);color:var(--light);border-radius:20px;padding:20px 30px;margin-bottom:30px}
.when b{font-size:28px;color:var(--pop);flex:none}.when span{font-size:46px;font-weight:900;line-height:1.25}
ul.lst .k{display:inline-block;font-size:24px;font-weight:900;color:var(--light);background:var(--ink);border-radius:8px;padding:2px 12px;margin-right:10px;vertical-align:middle}"""


def theme_style(t):
    return ";".join(f"--{k}:{v}" for k, v in t.items())


def doc(t, cls, top_left, top_right, mid, foot_left, foot_right=""):
    return (f"<!doctype html><meta charset=utf-8><style>{CSS}</style>"
            f"<body class='{cls}' style='{theme_style(t)}'><div class=top><span>{top_left}</span><span>{top_right}</span></div>"
            f"<div class=mid>{mid}</div><div class=foot><span>{foot_left}</span><span>{foot_right}</span></div></body>")


def md(d):
    return f"{d.month}월 {d.day}일"


def span_label(a, b):
    return f"{md(a)}({WD[a.weekday()]}) ~ {md(b)}({WD[b.weekday()]})"


def cover(kind, kick, title, lead, preview, when):
    t = THEMES[kind]
    pv = "".join(f"<li><b>{i}</b><span>{e(x)}</span></li>" for i, x in enumerate(preview[:5], 1))
    mid = (f"<div class=art>{art(kind, t)}</div><span class=kick>{e(kick)}</span><h1>{title}</h1>"
           f"<div class=lead>{e(lead)}</div>" + (f"<ol class=pv>{pv}</ol>" if pv else ""))
    return doc(t, "dark", BRAND, e(when), mid, BRAND, "옆으로 넘겨 보기 →")


def item_page(kind, i, n, tag, title, rows=(), body="", dday="", foot=""):
    t = THEMES[kind]
    dl = "".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in rows if v)
    mid = ((f"<span class=dday>{e(dday)}</span>" if dday else f"<div class=num>{i:02d}</div>")
           + (f"<span class=tag>{e(tag)}</span>" if tag else "") + f"<h2>{e(title)}</h2>"
           + (f"<p class=body>{e(body)}</p>" if body else "") + (f"<dl>{dl}</dl>" if dl else ""))
    return doc(t, "light", BRAND, f"{i} / {n}", mid, e(foot))


def photo_cover(kind, kick, title, lead, photos, when):
    """사진 2~4장 모음 표지. 사진은 자르지 않고 칸 안에 통째로 넣는다(공공누리 제3유형: 변경 금지)."""
    t = THEMES[kind]
    photos = photos[:4] if len(photos) >= 4 else photos[:2]  # 빈 칸이 남지 않게 2장 또는 4장
    figs = "".join(f"<figure><div class=im><img src='{e(src, quote=True)}' alt=''></div><figcaption>{e(cap)}</figcaption></figure>"
                   for src, cap in photos)
    mid = (f"<span class=kick>{e(kick)}</span><h1>{title}</h1><div class=lead>{e(lead)}</div>"
           f"<div class='g4{' two' if len(photos) == 2 else ''}'>{figs}</div>")
    return doc(t, "dark pc", BRAND, e(when), mid, "사진: 한국관광공사", "옆으로 넘겨 보기 →")


def photo_page(kind, i, n, badges, title, img, info, overview, foot, tint=None, pattern=False):
    t = dict(THEMES[kind])
    if tint:  # 사진에서 뽑은 대표 색으로 배경을 칠한다 (사진 자체는 건드리지 않음)
        t.update(tint)
    ph = f"<div class=ph><img src='{e(img, quote=True)}' alt=''></div>" if img else f"<div class=ph>{art(kind, t)}</div>"
    bd = "".join(f"<span class='badge{' hot' if hot else ''}'>{e(b)}</span>" for b, hot in badges)
    rows = "".join(f"<div><b>{e(k)}</b><span>{e(v)}</span></div>" for k, v in info if v)
    mid = (ph + f"<div class=badges>{bd}</div><h2>{e(title)}</h2>" + (f"<div class=info>{rows}</div>" if rows else "")
           + (f"<p class=ov>{e(overview)}</p>" if overview else ""))
    html_ = doc(t, "light", BRAND, f"{i} / {n}", mid, e(foot))
    if pattern:  # 직접 그린 깃발·풍선 무늬를 연하게 깐다. 사진 색이 있으면 무늬도 그 색으로.
        css = _pattern_css(t["pop"], t["sub"], t["line"], ".16") if tint else PATTERN_CSS
        html_ = html_.replace("<body ", "<body data-p=1 ", 1).replace("</style>", css + "</style>", 1)
    return html_


def list_page(kind, i, n, heading, rows, foot):
    """설명이 없는 항목은 한 장에 여러 개를 모아 빈칸을 줄인다."""
    t = THEMES[kind]
    lis = "".join(f"<li><h3>{e(a)}</h3><div class=m>{e(b)}</div></li>" for a, b in rows)
    mid = f"<div class=lh>{e(heading)}</div><ul class=lst>{lis}</ul>"
    return doc(t, "light", BRAND, f"{i} / {n}", mid, e(foot))


def _pattern_css(a=None, p=None, s=None, opacity=".13"):
    """직접 그린 깃발·풍선·천막 무늬. 색을 주면 그 색으로 그린다."""
    import base64
    t = THEMES["weekend"]
    a, p, s = a or t["accent"], p or t["pop"], s or t["soft"]
    tile = (f'<svg xmlns="http://www.w3.org/2000/svg" width="260" height="260" viewBox="0 0 260 260">'
            f'<g opacity="{opacity}">'
            f'<path d="M10 40 Q70 62 130 40" stroke="{s}" stroke-width="3" fill="none"/>'
            f'<polygon points="24,44 46,47 33,72" fill="{a}"/><polygon points="60,50 82,51 70,78" fill="{p}"/><polygon points="96,48 118,46 106,74" fill="{s}"/>'
            f'<ellipse cx="200" cy="70" rx="20" ry="25" fill="{p}"/><path d="M200 95 q-6 20 3 46" stroke="{s}" stroke-width="2" fill="none"/>'
            f'<polygon points="60,230 95,160 130,230" fill="{a}"/><polygon points="95,160 130,230 112,230" fill="{s}"/>'
            f'<circle cx="200" cy="200" r="8" fill="{a}"/><circle cx="230" cy="168" r="5" fill="{s}"/><circle cx="30" cy="150" r="6" fill="{p}"/>'
            f'</g></svg>')
    uri = "data:image/svg+xml;base64," + base64.b64encode(tile.encode()).decode()
    return f"body[data-p]{{background-image:url('{uri}');background-size:260px 260px}}"


PATTERN_CSS = _pattern_css()


def photo_tint(url):
    """사진의 대표 색을 뽑아 카드 배경 색 묶음을 만든다. 실패하면 None (기본 색으로)."""
    try:
        from io import BytesIO
        from PIL import Image
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            im = Image.open(BytesIO(r.read())).convert("RGB").resize((80, 80))
        pal = im.quantize(colors=6, method=Image.Quantize.MEDIANCUT)
        colors = sorted(pal.getcolors(), reverse=True)
        palette = pal.getpalette()
        def rgb(i):
            return tuple(palette[i * 3:i * 3 + 3])
        def sat(c):
            mx, mn = max(c), min(c)
            return 0 if mx == 0 else (mx - mn) / mx
        # 너무 하얗거나 검거나 탁한 색은 건너뛰고, 많이 쓰인 색 중 채도 있는 것
        cands = [rgb(i) for _, i in colors if 40 < sum(rgb(i)) / 3 < 225 and sat(rgb(i)) > 0.18] or [rgb(colors[0][1])]
        c = cands[0]
        mix = lambda w: "#%02x%02x%02x" % tuple(round(c[k] * (1 - w) + 255 * w) for k in range(3))
        dark = "#%02x%02x%02x" % tuple(round(c[k] * 0.35) for k in range(3))
        return {"light": mix(0.78), "line": mix(0.6), "ink": dark, "sub": "#%02x%02x%02x" % tuple(round(c[k] * 0.55) for k in range(3)),
                "pop": "#%02x%02x%02x" % c if sum(c) / 3 < 170 else dark}
    except Exception as err:
        print(f"사진 색 뽑기 실패: {type(err).__name__}")
        return None


def style_samples():
    """주말 행사 카드 '사진 색 + 우리 무늬' 방식을 서로 다른 행사 두 개로 한 장씩."""
    now_list, soon, sat, sun = data_weekend()
    xs = [x for x in now_list + soon if x["img"]][:2] or (now_list + soon)[:2]
    if not xs:
        return None
    pages = []
    for i, x in enumerate(xs, 1):
        period = md(x["start"]) if x["start"] == x["end"] else f"{md(x['start'])} ~ {md(x['end'])}"
        badges = [("이번 주말" if x in now_list else f"곧 열려요 · {md(x['start'])} 시작", True), (x["place"], False)]
        info = [("기간", period), ("장소", x["addr"][:30]), ("문의", x["tel"][:24])]
        pages.append(photo_page("weekend", i, len(xs), badges, x["title"], x["img"], info, x["overview"],
                                "사진·소개: 한국관광공사 (공공누리 제3유형)",
                                tint=photo_tint(x["img"]) if x["img"] else None, pattern=True))
    return pages, " / ".join(x["title"] for x in xs), True


def top5_page(i, xs, x):
    """보도량 막대(다섯 이슈 비교) + 분야 아이콘 + 보도 매체."""
    t = THEMES["top5"]
    mx = max(len(y["press"]) for y in xs) or 1
    bars = "".join(f"<div class='bar{' on' if y is x else ''}'><span class=l>{j}. {e(y['title'])}</span>"
                   f"<span class=t><i style='width:{max(6, round(len(y['press']) / mx * 100))}%'></i></span>"
                   f"<span class=c>{len(y['press'])}곳</span></div>" for j, y in enumerate(xs, 1))
    ps = x["press"]
    chips = "".join(f"<span>{e(p)}</span>" for p in ps[:6]) + (f"<span>외 {len(ps) - 6}곳</span>" if len(ps) > 6 else "")
    d = date.fromisoformat(x["date"])
    mid = (f"<div class=hrow><div class=num>{i:02d}</div>{icon(x['cat'], t['light'], t['ink'], 120)}</div>"
           f"<div class=bars><div class=bt>이번 주 보도량 · 보도한 매체 수</div>{bars}</div>"
           f"<span class=tag>{e(x['cat'])} · {e(x['region'])} · {md(d)}({WD[d.weekday()]})</span><h2>{e(x['title'])}</h2>"
           + (f"<p class=body>{e(x['summary'])}</p>" if x["summary"] else "") + f"<div class=chips>{chips}</div>")
    return doc(t, "light", BRAND, f"{i} / {len(xs)}", mid, "요약은 AI가 작성했습니다")


TRAFFIC_KINDS = [  # (아이콘, 이름표, 찾는 말) — 앞에 있는 것이 먼저
    ("요금", "요금이 바뀌어요", "요금|무료|할인|인상|환승"),
    ("통제", "통제·우회해요", "통제|차단|우회|폐쇄"),
    ("통제", "공사가 시작돼요", "착공"),
    ("개통", "새로 열려요", "개통|신설|준공|개장"),
    ("주차", "주차가 바뀌어요", "주차"),
    ("개통", "도로 사업 소식", "대교|고속도로|터널|국도|나들목|IC|도로 건설|공사"),
    ("노선", "노선·운행이 바뀌어요", "노선|개편|증편|감축|시간표|첫차|막차|정류장|운행|배차|중단|대체"),
]
RAIL = re.compile("도시철도|지하철|철도|KTX|SRT|역사|전철")
WHEN = re.compile(r"((?:내년|올해|다음\s?달|이달)\s?\d{1,2}월\s?\d{1,2}일|\d{1,2}월\s?\d{1,2}일|(?:내년|올해)\s?\d{1,2}월|\d{1,2}월|(?:내년|올해)\s?(?:상반기|하반기|초|말)|\d{1,2}일)\s?(부터|까지)")


def traffic_kind(text):
    for key, label, pat in TRAFFIC_KINDS:
        if re.search(pat, text):
            rail = RAIL.search(text) and "버스" not in text
            return ("철도" if key == "노선" and rail else key), label
    return ("철도" if RAIL.search(text) and "버스" not in text else "교통"), "교통 소식"


def traffic_when(text):
    """기사에 적힌 '언제부터/까지' 표현만 그대로 뽑는다. 없으면 빈칸(지어내지 않음)."""
    m = WHEN.search(text)
    return (re.sub(r"\s+", " ", m.group(1)) + m.group(2)) if m else ""


def traffic_page(i, n, x):
    """위쪽 큰 판: 바뀌는 종류 아이콘, 이름표, 지역·보도일, 기사에 적힌 '언제'."""
    t = THEMES["traffic"]
    text = x["title"] + " " + x["summary"]
    key, label = traffic_kind(text)
    when = traffic_when(text)
    d = date.fromisoformat(x["date"])
    mid = (f"<div class=tpan><span class=no>{i:02d}</span>{icon(key, t['light'], t['ink'], 190)}<div><div class=tl>{e(label)}</div>"
           f"<div class=reg>{e(x['region'])} · {md(d)}({WD[d.weekday()]}) 보도</div>"
           + (f"<div class=wh><b>언제</b>{e(when)}</div>" if when else "") + "</div></div>"
           + f"<h2>{e(x['title'])}</h2>" + (f"<p class=body>{e(x['summary'])}</p>" if x["summary"] else ""))
    page = doc(t, "light", BRAND, f"{i} / {n}", mid, "출처: " + ", ".join(x["press"][:3]))
    return decorate(page, "traffic")


def decorate(page, kind):
    """글은 위에서 시작하고, 아래 빈 곳에 콘텐츠 그림을 옅게 깐다."""
    page = page.replace("<div class=mid>", "<div class='mid tops'>", 1)
    return page.replace("<div class=foot>", f"<div class=deco>{art(kind, THEMES[kind])}</div><div class=foot>", 1)


def end_page(kind, msg, note):
    t = THEMES[kind]
    mid = f"<div class=art>{art(kind, t)}</div><h1>{msg}</h1><div class=lead>{e(note)}</div>"
    return doc(t, "dark end", BRAND, "", mid, "프로필 링크에서 전체 보기", "")


# ───────────────────────── 데이터 ─────────────────────────

def recent_briefings(data_dir, days=7):
    today = now_kst().date()
    index = read_json(os.path.join(data_dir, "briefings", "index.json"), [])
    out = []
    for ent in index:
        d = date.fromisoformat(ent["date"])
        if today - timedelta(days=days - 1) <= d <= today:
            b = read_json(os.path.join(data_dir, "briefings", ent["file"]))
            if b:
                out.append(b)
    return out


def presses(srcs):
    return list(dict.fromkeys(s["press"] for s in srcs if s["press"] not in PORTALS))


def norm(s):
    return re.sub(r"[^0-9A-Za-z가-힣]", "", re.sub(r"\[[^\]]*\]", "", s))


def similar(a, b):
    A = {a[i:i + 2] for i in range(len(a) - 1)}
    B = {b[i:i + 2] for i in range(len(b) - 1)}
    return len(A & B) / max(1, len(A | B))


def data_top5(data_dir):
    """지난 7일 주요 기사 중 가장 많은 매체가 다룬 5건. 비슷한 제목은 하나로."""
    picks = []
    for b in recent_briefings(data_dir):
        for t in b.get("top", []):
            ps = presses(t.get("sources", []))
            key = norm(t["title"])
            dup = next((p for p in picks if similar(p["key"], key) >= 0.45), None)
            if dup:
                dup["press"] = list(dict.fromkeys(dup["press"] + ps))
                continue
            picks.append({"key": key, "title": t["title"], "summary": t.get("summary", ""), "cat": t["category"],
                          "region": t["region"], "press": ps, "date": b["date"], "url": (t.get("sources") or [{}])[0].get("url", "")})
    picks.sort(key=lambda x: (len(x["press"]), x["date"]), reverse=True)
    return picks[:5]


TRAFFIC_WORDS = re.compile("개편|변경|통제|개통|신설|폐지|운행|요금|단축|연장|임시|공사|우회|증편|감축|무료|환승|노선|시간표|첫차|막차|정류장|주차")


def data_traffic(data_dir):
    """지난 7일 교통 기사 중 '바뀌는 것'(노선·요금·통제·개통 등)을 우선해 최대 6건."""
    seen, out = [], []
    for b in recent_briefings(data_dir):
        rows = [{"title": t["title"], "summary": t.get("summary", ""), "region": t["region"],
                 "press": presses(t.get("sources", [])), "url": (t.get("sources") or [{}])[0].get("url", ""),
                 "date": b["date"], "score": 20} for t in b.get("top", []) if t["category"] == "교통"]
        rows += [{"title": x["title"], "summary": "", "region": x.get("city") or x["region"], "press": [x["press"]] + x.get("more", []),
                  "url": x["url"], "date": b["date"], "score": x.get("score", 0)} for x in b.get("all", []) if x.get("category") == "교통"]
        for r in rows:
            if not TRAFFIC_WORDS.search(r["title"] + r["summary"]):
                continue
            k = norm(r["title"])
            if any(similar(k, s) >= 0.45 for s in seen):
                continue
            seen.append(k)
            out.append(r)
    out.sort(key=lambda r: (r["score"] + 3 * len(r["press"]), r["date"]), reverse=True)
    return out[:6]


def data_deadline(data_dir):
    """앞으로 14일 안에 신청이 끝나는 개인·가구 대상 혜택, 마감 빠른 순(같으면 조회수 순) 최대 8건."""
    today = now_kst().date()
    items = read_json(os.path.join(data_dir, "benefits", "items.json"), {}) or {}
    out = []
    for it in items.values():
        if it.get("type") != "기간" or not it.get("end") or it.get("user_type") not in (None, "개인", "개인||가구", "가구", "개인||소상공인"):
            continue
        end = date.fromisoformat(it["end"])
        if today <= end <= today + timedelta(days=14):
            facts = dict(benefit_facts(it))
            has_amount = bool(AMOUNT.search(_plain((it.get("summary") or "") + " " + (it.get("content") or ""))))
            if not has_amount and "대상" not in facts:  # 금액도 대상도 없으면 기관 운영 사업으로 보고 뺀다
                continue
            out.append({**it, "end_d": end, "left": (end - today).days})
    out.sort(key=lambda x: (x["end_d"], -(x.get("views") or 0)))
    return out[:8]


def api_get(url, params):
    key = urllib.parse.unquote(os.environ.get("DATA_GO_KR_KEY", "").strip())
    if not key:
        raise RuntimeError("DATA_GO_KR_KEY 없음")
    q = urllib.parse.urlencode({**params, "serviceKey": key})
    last = None
    for _ in range(3):  # 공공 API가 가끔 느려서 기다렸다 두 번 더 시도한다
        try:
            with urllib.request.urlopen(url + "?" + q, timeout=90) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as err:  # 주소에 키가 들어 있으니 상태와 짧은 사유만 남긴다
            body = err.read(300).decode("utf-8", "replace")
            raise RuntimeError(f"HTTP {err.code} {re.sub(r'[^가-힣A-Za-z_ ]', '', body)[:120]}") from None
        except (TimeoutError, urllib.error.URLError, OSError) as err:
            last = type(err).__name__
    raise RuntimeError(f"응답 없음({last})")


def first_sentence(text, limit=130):
    """소개글 첫 문장만. 너무 길면 싣지 않는다(문장을 중간에서 자르지 않기 위해)."""
    t = re.sub(r"<[^>]+>", " ", text or "")
    t = re.sub(r"\s+", " ", t).strip()
    m = re.match(r"(.+?(?:다|요)\.)(\s|$)", t)
    s1 = m.group(1) if m else t
    return s1 if len(s1) <= limit else ""


def first_phone(raw):
    """'054-631-2999<br>02-2135-8505' 처럼 여러 번호가 붙어 오면 첫 번호만."""
    m = re.search(r"\d{2,4}-\d{3,4}-\d{4}", re.sub(r"<[^>]+>", " ", raw or ""))
    return m.group(0) if m else re.sub(r"<[^>]+>", " ", raw or "").strip()[:20]


def festival_detail(cid):
    base = {"MobileOS": "ETC", "MobileApp": "todaydg", "_type": "json"}
    try:
        res = api_get("https://apis.data.go.kr/B551011/KorService2/detailCommon2", {**base, "contentId": cid})
        it = ((res.get("response", {}).get("body", {}).get("items") or {}).get("item") or [{}])[0]
        return first_sentence(it.get("overview", "")), (it.get("homepage") or "")
    except Exception as err:
        print(f"행사 소개 받기 실패 {cid}: {err}")
        return "", ""


def data_weekend():
    """이번 토·일에 열리는 대구·경북 축제·행사, 그리고 2주 안에 시작하는 행사 (한국관광공사)."""
    today = now_kst().date()
    # 금요일 이전엔 다가오는 주말, 토·일에 돌리면 지금 주말
    sat = today - timedelta(days=today.weekday() - 5) if today.weekday() >= 5 else today + timedelta(days=5 - today.weekday())
    sun = sat + timedelta(days=1)
    items, page = [], 1
    while page <= 5:
        res = api_get("https://apis.data.go.kr/B551011/KorService2/searchFestival2", {
            "MobileOS": "ETC", "MobileApp": "todaydg", "_type": "json", "numOfRows": 300, "pageNo": page,
            "eventStartDate": (today - timedelta(days=120)).strftime("%Y%m%d")})
        body = res.get("response", {}).get("body", {})
        chunk = (body.get("items") or {}).get("item") or []
        items += chunk if isinstance(chunk, list) else [chunk]
        if page * 300 >= int(body.get("totalCount") or 0):
            break
        page += 1
    now_list, soon = [], []
    for it in items:
        addr = it.get("addr1", "")
        if not re.match(r"(대구|경상북도|경북)", addr):
            continue
        try:
            s = datetime.strptime(it["eventstartdate"], "%Y%m%d").date()
            en = datetime.strptime(it["eventenddate"], "%Y%m%d").date()
        except (KeyError, ValueError):
            continue
        parts = addr.split()
        row = {"title": it.get("title", "").strip(), "addr": addr,
               "place": " ".join(parts[:2]).replace("경상북도", "경북").replace("대구광역시", "대구"),
               "start": s, "end": en, "tel": first_phone(it.get("tel", "")), "id": it.get("contentid"),
               # 공공누리 유형이 확인된 사진만 쓴다 (제1·제3유형: 출처 표시하면 사용 가능)
               "img": (it.get("firstimage") or "") if it.get("cpyrhtDivCd") in ("Type1", "Type3") else ""}
        if s <= sun and en >= sat:
            now_list.append(row)
        elif sun < s <= sun + timedelta(days=14):
            soon.append(row)
    now_list.sort(key=lambda x: ((x["end"] - x["start"]).days, not x["img"]))  # 이번 주말에만 하는 행사 먼저
    soon.sort(key=lambda x: x["start"])
    now_list = now_list[:5]
    soon = soon[: max(0, 7 - len(now_list))][:4]
    for r in now_list + soon:
        r["overview"], r["homepage"] = festival_detail(r["id"])
    return now_list, soon, sat, sun


def kdate(v):
    """'2026-12-22' → '12월 22일(화)'. 형식이 다르면 그대로."""
    try:
        d = date.fromisoformat((v or "").strip()[:10])
        return f"{md(d)}({WD[d.weekday()]})"
    except ValueError:
        return (v or "").strip()


def krange(a, b):
    a, b = kdate(a), kdate(b)
    return a if not b or a == b else (f"{a} ~ {b}" if a else b)


def housing_rows(endpoint, area):
    rows, page = [], 1
    while page <= 10:  # 서버 쪽 날짜 조건이 무시될 수 있어 지역 전체를 받아 여기서 거른다
        res = api_get(f"https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1/{endpoint}", {
            "page": page, "perPage": 500, "cond[SUBSCRPT_AREA_CODE_NM::EQ]": area})
        chunk = res.get("data", [])
        rows += chunk
        if page * 500 >= int(res.get("matchCount") or res.get("totalCount") or 0) or not chunk:
            break
        page += 1
    return rows


def data_housing():
    """대구·경북 아파트 청약(일반분양)과 무순위·잔여세대: 접수가 아직 안 끝난 공고 (한국부동산원 청약홈)."""
    today = now_kst().date()
    out, seen = [], 0
    for area in ("대구", "경북"):
        for endpoint, kind in (("getAPTLttotPblancDetail", "apt"), ("getRemndrLttotPblancDetail", "remndr")):
            rows = housing_rows(endpoint, area)
            seen += len(rows)
            for it in rows:
                if kind == "apt":
                    bgn, end_s = it.get("RCEPT_BGNDE"), it.get("RCEPT_ENDDE")
                    label = "일반분양"
                    when = kdate(it.get("GNRL_RNK1_CRSPAREA_RCPTDE") or bgn)
                    special = krange(it.get("SPSPLY_RCEPT_BGNDE"), it.get("SPSPLY_RCEPT_ENDDE"))
                else:
                    bgn = it.get("SUBSCRPT_RCEPT_BGNDE") or it.get("GNRL_RCEPT_BGNDE")
                    end_s = it.get("SUBSCRPT_RCEPT_ENDDE") or it.get("GNRL_RCEPT_ENDDE")
                    label = it.get("HOUSE_SECD_NM") or "무순위·잔여세대"
                    when = krange(bgn, end_s)
                    special = ""
                try:
                    end = date.fromisoformat((end_s or "")[:10])
                except ValueError:
                    continue
                if end < today:
                    continue
                out.append({"name": it.get("HOUSE_NM", ""), "area": area, "label": label, "addr": it.get("HSSPLY_ADRES", ""),
                            "homes": it.get("TOT_SUPLY_HSHLDCO"), "special": special, "first": when,
                            "winner": kdate(it.get("PRZWNER_PRESNATN_DE")), "url": it.get("PBLANC_URL", ""), "end": end,
                            "kind": kind})
    print(f"청약 공고 {seen}건 확인, 접수 중·예정 {len(out)}건")
    out.sort(key=lambda x: x["end"])
    return out[:6]


# ───────────────────────── 콘텐츠별 카드 ─────────────────────────

LINK_LINE = "🔗 원문 링크는 프로필 링크 → '게시물 원문'에서 볼 수 있어요."


def clean(text, limit):
    """공고 원문의 표시(<…>, ○, ※, '대상 :')를 걷어 내고 한 줄로 줄인다."""
    t = re.sub(r"<[^>]{0,40}>|\[[^\]]{0,20}\]|[○●□■▶※◆◇☞]", " ", text or "")
    t = re.sub(r"(^|\s)[-–]\s+", " ", t)
    t = re.sub(r"^(지원\s*)?(대상|내용)\s*[:：]\s*", "", t.strip())
    t = re.sub(r"\s+", " ", t).strip(" -:")
    return t if len(t) <= limit else t[:limit].rsplit(" ", 1)[0] + "…"


AMOUNT = re.compile(r"((?:월|연|1일|하루|1인당|1인|가구당|최대|1회)\s?(?:최대\s?)?)?(\d[\d,]*(?:\.\d+)?\s?(?:천만|백만|만|억)?\s?원)(\s?(?:이내|한도))?")
FORMS = re.compile(r"(지역사랑상품권|[가-힣]{2,4}사랑(?:상품권|카드)?|온누리상품권|상품권|바우처|현금|포인트)")
STATUS = ["전세사기 피해자", "북한이탈주민", "신혼부부", "임산부", "출산가정", "한부모", "다자녀", "청년", "어르신", "노인", "장애인",
          "농업인", "어업인", "소상공인", "자영업자", "대학생", "근로자", "저소득", "기초생활수급자", "차상위"]
HOW = {"정부24온라인신청": "정부24 온라인", "온라인신청": "온라인", "방문신청": "방문", "우편신청": "우편", "전화신청": "전화",
       "팩스신청": "팩스", "이메일신청": "이메일"}


def _plain(t):
    t = re.sub(r"[□■○●◦∘⦁•ㅇㆍ※◆◇▶☞*]", " ", t or "")
    t = re.sub(r"^\s*\([^)]{1,8}\)\s*", "", t)  # 앞머리 '(교육지원)' 같은 꼬리표
    return re.sub(r"\s+", " ", t).strip()


def benefit_facts(x):
    """공고 원문을 자르지 않고, 핵심만 뽑아 짧은 구절로 만든다. 못 뽑으면 그 줄은 빼고 지어내지 않는다."""
    body = _plain((x.get("summary") or "") + " " + (x.get("content") or ""))
    rows = []
    # 지원: 금액 + 횟수 + 지급 형태
    m = AMOUNT.search(body)
    if m:
        amt = ((m.group(1) or "") + m.group(2).replace(" ", "") + (m.group(3) or "")).strip()
        extra = []
        days = re.search(r"최대\s?(\d{1,3})\s?일", body)
        if days and amt.startswith(("1일", "하루")):
            extra.append(f"최대 {days.group(1)}일")
        if "1회" in body and "1회" not in amt:
            extra.append("1회")
        f = FORMS.search(body)
        if f:
            form = f.group(1)
            extra.append(form + "상품권" if form.endswith("사랑") else form)
        rows.append(("지원", amt + (f" ({', '.join(extra)})" if extra else "")))
    else:
        sm = _plain(x.get("summary"))
        raw = x.get("content") or ""
        main = re.search(r"\(주요\s?내용\)\s*([^\n]+)", raw)
        lines = [_plain(l).lstrip("-·ㅇ ").strip() for l in raw.splitlines()]
        done = re.compile(r"(지원|제공|감면|지급|운영|대여|할인|면제|보조|등|\))$")
        pick = ""
        if sm and len(sm) <= 40 and done.search(sm):
            pick = sm
        elif main and len(_plain(main.group(1))) <= 45:
            pick = _plain(main.group(1))
        else:  # 완결된 첫 줄 (문장을 자르지 않기 위해 45자 넘으면 쓰지 않음)
            pick = next((l for l in lines if 8 <= len(l) <= 45 and done.search(l)), "")
        if pick:
            rows.append(("지원", pick))
    # 대상: 거주지 · 나이 · 자격
    tgt = _plain(x.get("target")) or body
    parts = []
    r = re.search(r"([가-힣]{2,6}(?:광역시|특별시|시|군|구))\s?(?:에\s?)?(?:주민등록|거주|주소)", tgt)
    if r:
        parts.append(f"{r.group(1)} 거주")
    a = re.search(r"(\d{1,2})\s?[~∼\-]\s?(\d{1,2})\s?세", tgt) or re.search(r"만?\s?(\d{1,2})\s?세\s?(이상|이하|미만)", tgt)
    if a:
        parts.append(f"{a.group(1)}~{a.group(2)}세" if a.group(2).isdigit() else f"{a.group(1)}세 {a.group(2)}")
    st = [w for w in STATUS if w in (x.get("title", "") + " " + tgt)]
    parts += st[:2]
    if parts:
        rows.append(("대상", " · ".join(dict.fromkeys(parts))))
    # 신청 방법
    hows = [HOW.get(h.strip(), "") for h in (x.get("how") or "").split("||")]
    hows = [h for h in dict.fromkeys(hows) if h]
    if hows:
        rows.append(("신청", " · ".join(hows)))
    # 문의: 첫 번째 '부서/번호'
    ph = (x.get("phone") or "").split("||")[0]
    if "/" in ph:
        dept, num = ph.rsplit("/", 1)
        dept = dept.split()[-1] if dept.split() else dept
        rows.append(("문의", f"{dept} {num.strip()}"))
    else:  # 연락처가 없으면 사업 누리집 주소라도 (정부24 공통 주소는 제외)
        host = re.sub(r"^www\.", "", re.sub(r"^https?://", "", x.get("url") or "").split("/")[0])
        if host and "gov.kr" != host and not host.endswith("plus.gov.kr"):
            rows.append(("안내", host))
    return rows


def build(kind, data_dir):
    """(카드 HTML 목록, 텔레그램 글 목록, 게시물 원문 기록)을 돌려준다. 보낼 것이 없으면 None."""
    today = now_kst().date()
    tag = "#대구 #경북 #오늘의대구경북"
    post_items = []
    if kind == "top5":
        xs = data_top5(data_dir)
        if not xs:
            return None
        when = span_label(today - timedelta(days=6), today)
        title = f"{when} 대구·경북 이슈 TOP5"
        pages = [cover(kind, "이번 주 정리", "이번 주<br>대구경북<br>이슈 TOP5", "한 주 동안 가장 많이 보도된 소식", [x["title"] for x in xs], when)]
        for i, x in enumerate(xs, 1):
            pages.append(top5_page(i, xs, x))
            post_items.append({"title": x["title"], "links": [{"label": x["press"][0] if x["press"] else "원문", "url": x["url"]}] if x["url"] else []})
        pages.append(end_page(kind, "다음 주에도<br>정리해 드릴게요", "저장해 두고, 우리 동네 소식이 궁금하면 팔로우해 주세요."))
        cap = [title, ""] + [f"{i}. {x['title']}" for i, x in enumerate(xs, 1)]
        cap += ["", "요약은 AI가 작성했습니다.", LINK_LINE, f"{tag} #이번주이슈 #대구뉴스 #경북뉴스"]
    elif kind == "traffic":
        xs = data_traffic(data_dir)
        if not xs:
            return None
        when = span_label(today - timedelta(days=6), today)
        title = f"이번 주 대구·경북 교통 바뀌는 것 {len(xs)}가지"
        full = [x for x in xs if x["summary"]]
        brief = [x for x in xs if not x["summary"]]
        if len(brief) < 3:  # 한두 개만 남으면 목록 장이 텅 비어 보여서 각자 한 장씩
            full, brief = xs, []
        groups = [brief[i:i + 4] for i in range(0, len(brief), 4)]
        n = len(full) + len(groups)
        pages = [cover(kind, "생활 정보", "교통<br>이렇게<br>바뀝니다", "노선·요금·통제·개통 소식 모음", [x["title"] for x in xs], when)]
        for i, x in enumerate(full, 1):
            pages.append(traffic_page(i, n, x))
        for j, g in enumerate(groups, len(full) + 1):
            rows = []
            for x in g:
                w = traffic_when(x["title"])
                rows.append((x["title"], f"{traffic_kind(x['title'])[1]} · {x['region']}" + (f" · {w}" if w else "")
                             + f" · {md(date.fromisoformat(x['date']))} 보도"))
            pages.append(list_page(kind, j, n, "이것도 바뀌어요", rows, "자세한 내용은 원문에서 확인"))
        ordered = full + brief
        pages.append(end_page(kind, "출퇴근길<br>미리 확인하세요", "바뀌는 날짜와 구간은 원문과 운영기관 공지에서 꼭 다시 확인해 주세요."))
        cap = [title, ""] + [f"{i}. {x['title']}" for i, x in enumerate(ordered, 1)]
        cap += ["", "정확한 날짜·구간은 원문과 운영기관 공지를 확인해 주세요.", LINK_LINE, f"{tag} #대구교통 #경북교통 #버스노선"]
        post_items = [{"title": x["title"], "links": [{"label": (x["press"] or ["원문"])[0], "url": x["url"]}] if x["url"] else []} for x in ordered]
    elif kind == "deadline":
        xs = data_deadline(data_dir)
        if not xs:
            return None
        when = span_label(today, today + timedelta(days=14))
        title = f"2주 안에 마감되는 대구·경북 혜택 {len(xs)}건"
        pages = [cover(kind, "놓치면 손해", "곧<br>마감되는<br>혜택", f"2주 안에 신청이 끝나는 {len(xs)}건", [x["title"] for x in xs], when)]
        for i, x in enumerate(xs, 1):
            dd = "오늘 마감" if x["left"] == 0 else f"D-{x['left']}"
            src = {"gov24": "정부24", "youthcenter": "온통청년"}.get(x.get("source"), "공공데이터")
            foot = " · ".join(v for v in (x.get("agency"), f"{src} 기준", "자세한 조건은 원문에서 확인") if v)
            rows = [("마감", f"{md(x['end_d'])}({WD[x['end_d'].weekday()]})")] + benefit_facts(x)
            page = item_page(kind, i, len(xs), f"{x.get('field') or '지원'} · {x['region']}", x["title"], dday=dd, rows=rows, foot=foot)
            pages.append(decorate(page, kind) if len(rows) <= 3 else page)  # 내용이 짧을 때만 아래 그림으로 채움
            post_items.append({"title": x["title"], "links": [{"label": x.get("agency") or "원문", "url": x["url"]}] if x.get("url") else []})
        pages.append(end_page(kind, "필요한 분께<br>공유해 주세요", "신청 조건과 서류는 기관마다 다릅니다. 원문에서 꼭 확인해 주세요."))
        cap = [title, ""] + [f"{i}. {x['title']} ({md(x['end_d'])} 마감, {x.get('agency', '')})" for i, x in enumerate(xs, 1)]
        cap += ["", "공공데이터 기준이라 실제 공고와 다를 수 있습니다.", LINK_LINE, f"{tag} #지원금 #정부지원금 #대구혜택 #경북혜택"]
    elif kind == "weekend":
        now_list, soon, sat, sun = data_weekend()
        xs = now_list + soon
        if not xs:
            return None
        when = f"{md(sat)}(토) ~ {md(sun)}(일)"
        title = f"이번 주말({when}) 대구·경북 축제·행사"
        lead = f"이번 주말 {len(now_list)}곳" + (f" · 곧 열려요 {len(soon)}곳" if soon else "")
        photos = [(x["img"], x["title"]) for x in xs if x["img"]]
        if len(photos) >= 2:
            pages = [photo_cover(kind, "주말 나들이", "이번 주말<br>뭐 하지?", lead, photos, when)]
        else:
            pages = [cover(kind, "주말 나들이", "이번 주말<br>뭐 하지?", lead, [x["title"] for x in xs], when)]
        for i, x in enumerate(xs, 1):
            period = md(x["start"]) if x["start"] == x["end"] else f"{md(x['start'])} ~ {md(x['end'])}"
            if x in now_list:
                badges = [("이번 주말", True), (x["place"], False)]
                if x["end"] <= sun:
                    badges.insert(1, ("이번 주 끝나요", False))
            else:
                badges = [(f"곧 열려요 · {md(x['start'])} 시작", True), (x["place"], False)]
            pages.append(photo_page(kind, i, len(xs), badges, x["title"], x["img"],
                                    [("기간", period), ("장소", x["addr"][:30]), ("문의", x["tel"][:24])],
                                    x["overview"], "사진·소개: 한국관광공사 (공공누리 제3유형)",
                                    tint=photo_tint(x["img"]) if x["img"] else None, pattern=True))
            hp = re.search(r"https?://[^\s\"'<>]+", x["homepage"] or "")
            links = [{"label": "행사 홈페이지", "url": hp.group(0)}] if hp else []
            links.append({"label": "대한민국 구석구석", "url": f"https://korean.visitkorea.or.kr/detail/ms_detail.do?cotid={x['id']}"})
            post_items.append({"title": x["title"], "links": links})
        pages.append(end_page(kind, "즐거운<br>주말 보내세요", "행사는 날씨나 사정으로 바뀔 수 있으니 가기 전에 확인해 주세요."))
        cap = [title, ""] + [f"{i}. {x['title']} · {x['place']}" + ("" if x in now_list else f" ({md(x['start'])} 시작)") for i, x in enumerate(xs, 1)]
        cap += ["", "일정은 바뀔 수 있으니 가기 전에 확인해 주세요.", "사진·정보: 한국관광공사", LINK_LINE, f"{tag} #대구축제 #경북축제 #주말나들이 #대구가볼만한곳"]
    elif kind == "housing":
        xs = data_housing()
        if not xs:
            return None
        when = md(today) + f"({WD[today.weekday()]}) 기준"
        title = f"대구·경북 아파트 청약 일정 ({when})"
        pages = [cover(kind, "내 집 마련", "대구·경북<br>청약 일정", "일반분양·무순위·잔여세대, 접수가 남은 곳", [x["name"] for x in xs], when)]
        for i, x in enumerate(xs, 1):
            rows = [("구분", x["label"]), ("위치", x["addr"][:30]), ("세대수", f"{x['homes']}세대" if x["homes"] else ""),
                    ("특별공급", x["special"]), ("접수" if x["kind"] == "remndr" else "1순위", x["first"]), ("당첨 발표", x["winner"])]
            pages.append(item_page(kind, i, len(xs), f"{x['label']} · {x['area']}", x["name"], rows=rows,
                                   dday=f"접수 마감 {md(x['end'])}", foot="정보: 청약홈(한국부동산원)"))
            post_items.append({"title": x["name"], "links": [{"label": "모집공고", "url": x["url"]}] if x["url"] else []})
        pages.append(end_page(kind, "청약 전에<br>공고문 확인", "자격·일정은 청약홈 모집공고문이 기준입니다."))
        cap = [title, ""] + [f"{i}. {x['name']} ({x['area']} · {x['label']}, 접수 마감 {md(x['end'])})" for i, x in enumerate(xs, 1)]
        cap += ["", "자격·일정은 청약홈 모집공고문을 기준으로 확인해 주세요.", LINK_LINE, f"{tag} #대구청약 #경북청약 #무순위청약 #청약일정"]
    else:
        raise ValueError(kind)
    links = [f"{i}. {it['links'][0]['url']}" for i, it in enumerate(post_items, 1) if it["links"]]
    texts = ["\n".join(cap)]
    if links:
        texts.append("원문 링크 (게시 전 확인용)\n" + "\n".join(links))
    post = {"kind": kind, "title": title, "items": post_items}
    return pages[:10], texts, post


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", default="auto", choices=["auto", "top5", "traffic", "deadline", "weekend", "housing", "weekend_sample"])
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out", default="weekly")
    ap.add_argument("--no-send", action="store_true")
    args = ap.parse_args()
    kind = args.kind
    if kind == "auto":
        kind = BY_WEEKDAY.get(now_kst().weekday())
        if not kind:
            print("오늘은 주간 콘텐츠가 없는 요일")
            return 0
    if kind == "weekend_sample":
        from cards import render, send
        res = style_samples()
        if not res:
            print("샘플 만들 행사 없음")
            return 1
        pages, title, tinted = res
        paths = render(pages, args.out)
        print(f"샘플 {len(paths)}장 생성 ({title}, 사진 색 {'적용' if tinted else '실패'})")
        if args.no_send:
            return 0
        return 0 if send(paths, [f"[샘플] 주말 행사 카드: 우리 무늬 + 행사 사진 색 ({title})\n행사마다 바탕과 무늬 색이 사진에 맞춰 바뀝니다. 게시용 아님"]) else 1
    names = {"top5": "이번 주 TOP5", "traffic": "교통 바뀌는 것", "deadline": "곧 마감되는 혜택", "weekend": "주말 행사", "housing": "청약 일정"}
    try:
        built = build(kind, args.data_dir)
    except Exception as err:
        msg = f"주간 콘텐츠 '{names[kind]}'를 만들지 못했습니다: {err}"
        print(msg)
        if not args.no_send:
            notify_admin(msg)
        return 1
    if not built:
        msg = f"주간 콘텐츠 '{names[kind]}': 이번 주는 해당 소식이 없어 건너뜁니다."
        print(msg)
        if not args.no_send:
            notify_admin(msg)
        return 0
    pages, texts, post = built
    from cards import render, send
    from posts import record
    paths = render(pages, args.out)
    print(f"{kind}: 카드 {len(paths)}장 생성")
    if args.no_send:
        for t in texts:
            print("----\n" + t)
        return 0
    ok = send(paths, texts)
    if ok:
        record(args.data_dir, f"{now_kst():%Y-%m-%d}-{kind}", kind, post["title"], post["items"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
