"""주간 콘텐츠 5종의 인스타 카드(1080x1350)와 캡션을 만들어 관리자 본인 텔레그램으로만 보낸다. 토큰 0.

  top5     (일 저녁) 이번 주 대구경북 이슈 TOP5   ← 지난 7일 브리핑
  traffic  (수)      교통 바뀌는 것               ← 지난 7일 브리핑의 교통 기사
  deadline (월)      곧 마감되는 혜택(2주 안)     ← 혜택 수집본(benefits/items.json)
  weekend  (금)      이번 주말 뭐 하지            ← 한국관광공사 행사정보 API (DATA_GO_KR_KEY)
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
from weekly_art import THEMES, art  # noqa: E402

BRAND = "오늘의 대구경북"
WD = "월화수목금토일"
e = html.escape
PORTALS = {"네이트", "다음", "네이버", "v.daum.net", "news.nate.com"}
BY_WEEKDAY = {0: "deadline", 1: "housing", 2: "traffic", 4: "weekend", 6: "top5"}

CSS = """*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;font-family:'Noto Sans CJK KR';word-break:keep-all;overflow-wrap:anywhere;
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
.end h1{font-size:92px}"""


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


def data_weekend():
    """이번 토·일에 열리는 대구·경북 축제·행사 (한국관광공사 행사정보)."""
    today = now_kst().date()
    # 금요일 이전엔 다가오는 주말, 토·일에 돌리면 지금 주말
    sat = today - timedelta(days=today.weekday() - 5) if today.weekday() >= 5 else today + timedelta(days=5 - today.weekday())
    sun = sat + timedelta(days=1)
    items, page = [], 1
    while page <= 5:
        res = api_get("https://apis.data.go.kr/B551011/KorService2/searchFestival2", {
            "MobileOS": "ETC", "MobileApp": "todaydg", "_type": "json", "numOfRows": 500, "pageNo": page,
            "eventStartDate": (today - timedelta(days=90)).strftime("%Y%m%d")})
        body = res.get("response", {}).get("body", {})
        chunk = (body.get("items") or {}).get("item") or []
        items += chunk if isinstance(chunk, list) else [chunk]
        if page * 500 >= int(body.get("totalCount") or 0):
            break
        page += 1
    out = []
    for it in items:
        addr = it.get("addr1", "")
        if not re.match(r"(대구|경상북도|경북)", addr):
            continue
        try:
            s = datetime.strptime(it["eventstartdate"], "%Y%m%d").date()
            en = datetime.strptime(it["eventenddate"], "%Y%m%d").date()
        except (KeyError, ValueError):
            continue
        if s <= sun and en >= sat:
            parts = addr.split()
            out.append({"title": it.get("title", "").strip(), "place": " ".join(parts[:2]).replace("경상북도", "경북").replace("대구광역시", "대구"),
                        "addr": addr, "start": s, "end": en, "tel": it.get("tel", ""), "id": it.get("contentid")})
    out.sort(key=lambda x: (x["end"] - x["start"]).days)  # 짧게 열리는(이번 주말에 가야 하는) 행사 먼저
    return out[:6], sat, sun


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


def data_housing():
    """대구·경북 아파트 청약: 접수가 아직 안 끝난 공고 (한국부동산원 청약홈)."""
    today = now_kst().date()
    out = []
    rows = []
    for area in ("대구", "경북"):
        page = 1
        while page <= 10:  # 서버 쪽 날짜 조건이 무시될 수 있어 지역 전체를 받아 여기서 거른다
            res = api_get("https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1/getAPTLttotPblancDetail", {
                "page": page, "perPage": 500, "cond[SUBSCRPT_AREA_CODE_NM::EQ]": area})
            chunk = res.get("data", [])
            rows += [(area, it) for it in chunk]
            if page * 500 >= int(res.get("matchCount") or res.get("totalCount") or 0) or not chunk:
                break
            page += 1
    latest = max((it.get("RCRIT_PBLANC_DE") or "" for _, it in rows), default="")
    print(f"청약 공고 {len(rows)}건 확인, 가장 최근 모집공고일 {latest}")
    for area, it in rows:
            try:
                end = date.fromisoformat(it.get("RCEPT_ENDDE") or "")
            except ValueError:
                continue
            if end < today:
                continue
            out.append({"name": it.get("HOUSE_NM", ""), "area": area, "addr": it.get("HSSPLY_ADRES", ""),
                        "homes": it.get("TOT_SUPLY_HSHLDCO"), "notice": it.get("RCRIT_PBLANC_DE", ""),
                        "special": krange(it.get("SPSPLY_RCEPT_BGNDE"), it.get("SPSPLY_RCEPT_ENDDE")),
                        "first": kdate(it.get("GNRL_RNK1_CRSPAREA_RCPTDE") or it.get("RCEPT_BGNDE")),
                        "winner": kdate(it.get("PRZWNER_PRESNATN_DE")), "builder": it.get("CNSTRCT_ENTRPS_NM", ""),
                        "url": it.get("PBLANC_URL", ""), "end": end})
    out.sort(key=lambda x: x["end"])
    return out[:6]


# ───────────────────────── 콘텐츠별 카드 ─────────────────────────

def build(kind, data_dir):
    today = now_kst().date()
    tag = "#대구 #경북 #오늘의대구경북"
    if kind == "top5":
        xs = data_top5(data_dir)
        if not xs:
            return None
        when = span_label(today - timedelta(days=6), today)
        pages = [cover(kind, "이번 주 정리", "이번 주<br>대구경북<br>이슈 TOP5", "한 주 동안 가장 많이 보도된 소식", [x["title"] for x in xs], when)]
        for i, x in enumerate(xs, 1):
            d = date.fromisoformat(x["date"])
            pages.append(item_page(kind, i, len(xs), f"{x['cat']} · {x['region']}", x["title"], body=x["summary"],
                                   rows=[("보도", f"{len(x['press'])}개 매체"), ("날짜", f"{md(d)}({WD[d.weekday()]})")],
                                   foot="출처: " + ", ".join(x["press"][:3])))
        pages.append(end_page(kind, "다음 주에도<br>정리해 드릴게요", "저장해 두고, 우리 동네 소식이 궁금하면 팔로우해 주세요."))
        cap = [f"{when} 대구·경북 이슈 TOP5", ""] + [f"{i}. {x['title']}" for i, x in enumerate(xs, 1)]
        cap += ["", "요약은 AI가 작성했습니다. 자세한 내용은 각 언론사 원문을 확인해 주세요.", f"{tag} #이번주이슈 #대구뉴스 #경북뉴스"]
        links = [f"{i}. {x['url']}" for i, x in enumerate(xs, 1) if x["url"]]
    elif kind == "traffic":
        xs = data_traffic(data_dir)
        if not xs:
            return None
        when = span_label(today - timedelta(days=6), today)
        pages = [cover(kind, "생활 정보", "교통<br>이렇게<br>바뀝니다", "노선·요금·통제·개통 소식 모음", [x["title"] for x in xs], when)]
        for i, x in enumerate(xs, 1):
            d = date.fromisoformat(x["date"])
            pages.append(item_page(kind, i, len(xs), f"교통 · {x['region']}", x["title"], body=x["summary"],
                                   rows=[("보도", f"{md(d)}({WD[d.weekday()]})")], foot="출처: " + ", ".join(x["press"][:3])))
        pages.append(end_page(kind, "출퇴근길<br>미리 확인하세요", "바뀌는 날짜와 구간은 원문과 운영기관 공지에서 꼭 다시 확인해 주세요."))
        cap = [f"이번 주 대구·경북 교통 바뀌는 것 {len(xs)}가지", ""] + [f"{i}. {x['title']}" for i, x in enumerate(xs, 1)]
        cap += ["", "정확한 날짜·구간은 원문과 운영기관 공지를 확인해 주세요.", f"{tag} #대구교통 #경북교통 #버스노선"]
        links = [f"{i}. {x['url']}" for i, x in enumerate(xs, 1) if x["url"]]
    elif kind == "deadline":
        xs = data_deadline(data_dir)
        if not xs:
            return None
        when = span_label(today, today + timedelta(days=14))
        pages = [cover(kind, "놓치면 손해", "곧<br>마감되는<br>혜택", f"2주 안에 신청이 끝나는 {len(xs)}건", [x["title"] for x in xs], when)]
        for i, x in enumerate(xs, 1):
            dd = "오늘 마감" if x["left"] == 0 else f"D-{x['left']}"
            pages.append(item_page(kind, i, len(xs), f"{x.get('field') or '지원'} · {x['region']}", x["title"], dday=dd,
                                   rows=[("마감", f"{md(x['end_d'])}({WD[x['end_d'].weekday()]})"), ("기관", x.get("agency", "")),
                                         ("신청", (x.get("how") or "").replace("\n", " ")[:30])],
                                   body=(x.get("summary") or "")[:70], foot="자세한 조건은 원문에서 확인"))
        pages.append(end_page(kind, "필요한 분께<br>공유해 주세요", "신청 조건과 서류는 기관마다 다릅니다. 원문에서 꼭 확인해 주세요."))
        cap = [f"2주 안에 마감되는 대구·경북 혜택 {len(xs)}건", ""]
        cap += [f"{i}. {x['title']} ({md(x['end_d'])} 마감, {x.get('agency', '')})" for i, x in enumerate(xs, 1)]
        cap += ["", "신청 조건·서류는 원문에서 확인해 주세요. 공공데이터 기준이라 실제 공고와 다를 수 있습니다.", f"{tag} #지원금 #정부지원금 #대구혜택 #경북혜택"]
        links = [f"{i}. {x['url']}" for i, x in enumerate(xs, 1) if x.get("url")]
    elif kind == "weekend":
        xs, sat, sun = data_weekend()
        if not xs:
            return None
        when = f"{md(sat)}(토) ~ {md(sun)}(일)"
        pages = [cover(kind, "주말 나들이", "이번 주말<br>뭐 하지?", "대구·경북에서 열리는 축제·행사", [x["title"] for x in xs], when)]
        for i, x in enumerate(xs, 1):
            period = md(x["start"]) if x["start"] == x["end"] else f"{md(x['start'])} ~ {md(x['end'])}"
            pages.append(item_page(kind, i, len(xs), x["place"], x["title"],
                                   rows=[("기간", period), ("장소", x["addr"][:34]), ("문의", x["tel"][:24])],
                                   foot="정보: 한국관광공사"))
        pages.append(end_page(kind, "즐거운<br>주말 보내세요", "행사는 날씨나 사정으로 바뀔 수 있으니 가기 전에 확인해 주세요."))
        cap = [f"이번 주말({when}) 대구·경북 축제·행사", ""] + [f"{i}. {x['title']} · {x['place']}" for i, x in enumerate(xs, 1)]
        cap += ["", "일정은 바뀔 수 있으니 가기 전에 확인해 주세요. 정보: 한국관광공사", f"{tag} #대구축제 #경북축제 #주말나들이 #대구가볼만한곳"]
        links = [f"{i}. https://korean.visitkorea.or.kr/detail/ms_detail.do?cotid={x['id']}" for i, x in enumerate(xs, 1) if x.get("id")]
    elif kind == "housing":
        xs = data_housing()
        if not xs:
            return None
        when = md(today) + f"({WD[today.weekday()]}) 기준"
        pages = [cover(kind, "내 집 마련", "대구·경북<br>청약 일정", "접수가 끝나지 않은 아파트 분양", [x["name"] for x in xs], when)]
        for i, x in enumerate(xs, 1):
            pages.append(item_page(kind, i, len(xs), f"아파트 · {x['area']}", x["name"],
                                   rows=[("위치", x["addr"][:34]), ("세대수", f"{x['homes']}세대" if x["homes"] else ""),
                                         ("특별공급", x["special"]), ("1순위", x["first"]), ("당첨 발표", x["winner"])],
                                   foot="정보: 청약홈(한국부동산원)"))
        pages.append(end_page(kind, "청약 전에<br>공고문 확인", "자격·일정은 청약홈 모집공고문이 기준입니다."))
        cap = [f"대구·경북 아파트 청약 일정 ({when})", ""] + [f"{i}. {x['name']} ({x['area']}, 접수 마감 {md(x['end'])})" for i, x in enumerate(xs, 1)]
        cap += ["", "자격·일정은 청약홈 모집공고문을 기준으로 확인해 주세요.", f"{tag} #대구청약 #경북청약 #대구아파트 #청약일정"]
        links = [f"{i}. {x['url']}" for i, x in enumerate(xs, 1) if x["url"]]
    else:
        raise ValueError(kind)
    site = os.environ.get("SITE_URL", "").strip()
    texts = ["\n".join(cap)]
    if links:
        texts.append("원문 링크 (게시 전 확인용)\n" + "\n".join(links) + (f"\n\n사이트: {site}" if site else ""))
    return pages[:10], texts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", default="auto", choices=["auto", "top5", "traffic", "deadline", "weekend", "housing"])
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
    pages, texts = built
    from cards import render, send
    paths = render(pages, args.out)
    print(f"{kind}: 카드 {len(paths)}장 생성")
    if args.no_send:
        for t in texts:
            print("----\n" + t)
        return 0
    return 0 if send(paths, texts) else 1


if __name__ == "__main__":
    sys.exit(main())
