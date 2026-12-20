"""발행된 브리핑으로 인스타 카드(1080x1350)와 캡션을 만들어 관리자 본인 텔레그램으로만 보낸다. 토큰 0.

참여자 목록(TELEGRAM_CHAT_IDS)은 쓰지 않는다. TELEGRAM_ADMIN_ID 가 없으면 아무에게도 보내지 않는다.

사용: python scripts/cards.py --data-dir data [--name 2026-12-13-pm] [--out cards] [--no-send]
"""
import argparse
import html
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))
from common import read_json  # noqa: E402

BRAND = "오늘의 대구경북"
WEEKDAY = "월화수목금토일"
PORTALS = {"네이트", "다음", "네이버", "v.daum.net", "news.nate.com"}
CHECK_CATEGORIES = {"사건·사고", "행정·정치"}
CHECK_WORDS = ["탄핵", "학생", "고교", "혐의", "논란", "의혹", "숨"]

CSS = """*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;font-family:'Noto Sans CJK KR';word-break:keep-all;overflow-wrap:anywhere;background:#f6f3ec;color:#17202e;padding:128px 88px 96px;display:flex;flex-direction:column}
.top{display:flex;justify-content:space-between;font-size:30px;font-weight:700;color:#1d4e89}
.foot{margin-top:auto;border-top:3px solid #d9d3c5;padding-top:32px;font-size:28px;color:#667085}
.dark{background:#122c4f;color:#fff}.dark .top{color:#ffc857}.dark .foot{color:#b8c6da;border-color:#2e4a70}
.mid{margin:auto 0;padding:40px 0}
h1{font-size:104px;line-height:1.25;font-weight:900;letter-spacing:-2px}
h2{font-size:76px;line-height:1.32;font-weight:900;letter-spacing:-1.5px}
.num{font-size:150px;font-weight:900;color:#e4572e;line-height:1;margin-bottom:36px}
.tag{display:inline-block;background:#1d4e89;color:#fff;font-size:30px;font-weight:700;padding:10px 26px;border-radius:40px;margin-bottom:34px}
p{font-size:44px;line-height:1.7;margin-top:52px;color:#344054}
.dark p{color:#dbe4f0}
ol{list-style:none;margin-top:70px}li{font-size:36px;line-height:1.45;padding:22px 0;border-top:2px solid #2e4a70;display:flex;gap:26px}li b{color:#ffc857}
body.cover{padding:128px 80px 80px}
.cover .top{align-items:center;font-size:34px;color:inherit}
.badge{font-size:50px;font-weight:900;padding:12px 40px 18px;border-radius:60px}
.cover h1{font-size:100px;line-height:1.22;letter-spacing:-3px}
.cover ol{margin-top:40px}.cover li{font-size:42px;line-height:1.4;font-weight:700;padding:26px 0;gap:28px}.cover li b{font-weight:900}
.cover .foot{display:flex;justify-content:space-between;font-size:32px;font-weight:700}
.pm{background:#122c4f;color:#fff}.pm .badge{background:#ffc857;color:#122c4f}.pm li b{color:#ffc857}.pm .foot{color:#b8c6da;border-color:#2e4a70}
.am{background:#ffc857;color:#122c4f}.am .badge{background:#122c4f;color:#ffc857}.am li{border-color:rgba(18,44,79,.25)}.am li b{color:#c8401c}.am .foot{color:#3d4f6b;border-color:rgba(18,44,79,.25)}
.news-am{background:#ebe0cf;color:#2b231b}.news-am .top,.news-am .num{color:#9a4a2a}.news-am .tag{background:#6b4a34}.news-am p{color:#2b231b}.news-am .foot{color:#6a5a48;border-color:#cdbda4}
.news-pm{background:#dde4ec;color:#152238}.news-pm .top,.news-pm .num{color:#1d4e89}.news-pm p{color:#152238}.news-pm .foot{color:#4d5b70;border-color:#b7c3d2}
.end-am{background:#ffc857;color:#122c4f}.end-am .top{color:#122c4f}.end-am p{color:#122c4f}.end-am .foot{color:#3d4f6b;border-color:rgba(18,44,79,.25)}"""


def presses(item):
    names = [s["press"] for s in item.get("sources", []) if s["press"] not in PORTALS]
    return list(dict.fromkeys(names))[:3]


def day_label(b):
    d = datetime.strptime(b["date"], "%Y-%m-%d")
    return f"{d.month}월 {d.day}일", WEEKDAY[d.weekday()]


def page(body, foot, right, style=""):
    return (f"<!doctype html><meta charset=utf-8><style>{CSS}</style><body class='{style}'>"
            f"<div class=top><span>{BRAND}</span><span>{right}</span></div>{body}<div class=foot>{foot}</div></body>")


def cover_page(b, date):
    """첫 장: 아침(노랑)·저녁(남색) 표시와 뉴스 목록."""
    am = b["slot"] == "am"
    rows = "".join(f"<li><b>{i}</b><span>{html.escape(t['title'])}</span></li>" for i, t in enumerate(b["top"], 1))
    return (f"<!doctype html><meta charset=utf-8><style>{CSS}</style><body class='cover {'am' if am else 'pm'}'>"
            f"<div class=top><span class=badge>{'☀ 아침' if am else '☾ 저녁'}</span><span>{date}</span></div>"
            f"<div class=mid><h1>대구·경북<br>뉴스 {len(b['top'])}</h1><ol>{rows}</ol></div>"
            f"<div class=foot><span>{BRAND}</span><span>옆으로 넘겨 보기 →</span></div></body>")


def build_pages(b):
    e = html.escape
    items = b["top"]
    day, wd = day_label(b)
    date = f"{day} ({wd})"
    pages = [cover_page(b, date)]
    for i, t in enumerate(items, 1):
        src = presses(t)
        summary = f"<p>{e(t['summary'])}</p>" if t.get("summary") else ""
        pages.append(page(
            f"<div class=mid><div class=num>{i:02d}</div><span class=tag>{e(t['category'])} · {e(t['region'])}</span>"
            f"<h2>{e(t['title'])}</h2>{summary}</div>",
            f"출처: {e(', '.join(src))}" if src else "", f"{i} / {len(items)}", f"news-{b['slot']}"))
    pages.append(page("<div class=mid><h1>도움이 됐다면<br>저장해 두세요</h1><p>우리 동네 소식을 놓치고 싶지 않다면 팔로우해 주세요."
                      "<br><br>자세한 내용은 각 언론사 원문에서 확인할 수 있습니다.</p></div>",
                      "요약은 AI가 작성했습니다", date, "end-am" if b["slot"] == "am" else "dark"))
    return pages


def caption(b):
    day, _ = day_label(b)
    slot = "오전" if b["slot"] == "am" else "오후"
    lines = [f"{day} {slot} 대구·경북 뉴스 {len(b['top'])} 📰", ""]
    lines += [f"{i}. {t['title']}" for i, t in enumerate(b["top"], 1)]
    lines += ["", "자세한 내용은 각 언론사 원문을 확인해 주세요.", "🔗 원문 링크는 프로필 링크 → '게시물 원문'에서 볼 수 있어요.",
              "#대구 #경북 #대구뉴스 #경북뉴스 #카드뉴스 #오늘의대구경북"]
    return "\n".join(lines)


def check_notice(b):
    nums = [str(i) for i, t in enumerate(b["top"], 1)
            if t["category"] in CHECK_CATEGORIES or any(w in t["title"] + t.get("summary", "") for w in CHECK_WORDS)]
    if not nums:
        return "⚠️ 요약은 AI가 작성했습니다. 게시 전에 한 번 읽어 보세요."
    return f"⚠️ 게시 전 원문 확인: {', '.join(nums)}번 (민감할 수 있는 내용)"


def source_links(b):
    return "\n".join(f"{i}. {t['sources'][0]['url']}" for i, t in enumerate(b["top"], 1) if t.get("sources"))


def render(pages, out):
    from playwright.sync_api import sync_playwright
    os.makedirs(out, exist_ok=True)
    paths = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        tab = browser.new_page(viewport={"width": 1080, "height": 1350})
        for i, content in enumerate(pages, 1):
            tab.set_content(content)
            tab.evaluate("document.fonts.ready")
            # 사진이 있는 카드는 사진을 다 받은 뒤 찍는다 (최대 20초)
            tab.evaluate("""() => Promise.race([new Promise(r => setTimeout(r, 20000)),
                Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; })))])""")
            # 글이 길어 넘치면 가운데 영역만 조금씩 줄인다.
            tab.evaluate("""() => { const m = document.querySelector('.mid'); let z = 1;
                while (document.body.scrollHeight > 1350 && z > 0.5) { z -= 0.03; m.style.zoom = z; } }""")
            path = os.path.join(out, f"card_{i}.jpg")
            tab.screenshot(path=path, type="jpeg", quality=92)
            paths.append(path)
        browser.close()
    return paths


def send(paths, texts):
    """관리자 본인에게만 보낸다. 참여자 목록으로 대신 보내지 않는다."""
    import requests
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    admin = os.environ.get("TELEGRAM_ADMIN_ID", "").strip()
    if not token or not admin:
        print("TELEGRAM_BOT_TOKEN 또는 TELEGRAM_ADMIN_ID 없음: 아무에게도 보내지 않음")
        return False
    api = f"https://api.telegram.org/bot{token}/"
    files = {f"f{i}": open(p, "rb") for i, p in enumerate(paths)}
    media = [{"type": "photo", "media": f"attach://{k}"} for k in files]
    # 오류 메시지에 토큰이 든 주소가 섞이지 않게 상태 코드만 출력한다.
    try:
        codes = [requests.post(api + "sendMediaGroup", data={"chat_id": admin, "media": json.dumps(media)},
                               files=files, timeout=120).status_code]
        for text in texts:
            codes.append(requests.post(api + "sendMessage", timeout=30, data={
                "chat_id": admin, "text": text[:4096], "disable_web_page_preview": "true"}).status_code)
    except requests.RequestException as err:
        print(f"텔레그램 발송 실패: {type(err).__name__}")
        return False
    print(f"텔레그램 발송 결과: {codes}")
    return all(c == 200 for c in codes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--name", help="회차 이름 (비우면 가장 최근 발행분)")
    ap.add_argument("--out", default="cards")
    ap.add_argument("--no-send", action="store_true")
    args = ap.parse_args()

    bdir = os.path.join(args.data_dir, "briefings")
    name = args.name
    if not name:
        index = read_json(os.path.join(bdir, "index.json"), [])
        name = index[0]["file"].removesuffix(".json") if index else ""
    b = read_json(os.path.join(bdir, f"{name}.json"))
    if not b or not b.get("top"):
        print(f"발행된 브리핑 없음: {name}")
        return 1
    paths = render(build_pages(b)[:10], args.out)
    print(f"{name}: 카드 {len(paths)}장 생성")
    if args.no_send:
        return 0
    texts = [caption(b), check_notice(b) + "\n\n원문 링크\n" + source_links(b)]
    ok = send(paths, texts)
    if ok:
        from posts import record
        day, wd = day_label(b)
        items = [{"title": t["title"], "links": [{"label": s["press"], "url": s["url"]} for s in t.get("sources", [])
                                                  if s["press"] not in PORTALS][:4]} for t in b["top"]]
        record(args.data_dir, f"{name}-briefing", f"briefing-{b['slot']}",
               f"{day}({wd}) {'아침' if b['slot'] == 'am' else '저녁'} 대구·경북 뉴스 {len(b['top'])}", items)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
