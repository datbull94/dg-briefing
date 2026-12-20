"""혜택 카드(1080x1350)를 만들어 관리자 본인 텔레그램으로만 보낸다. 토큰 0.

뉴스 카드(cards.py)의 그리기·발송 함수를 가져다 쓰고, 디자인과 머리말만 따로 둔다.
참여자 목록(TELEGRAM_CHAT_IDS)은 쓰지 않는다.

사용: python scripts/benefits_cards.py --draft data/benefits/drafts/2026-12-16.json --items data/benefits/items.json --out cards
"""
import argparse
import html
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))
import cards as news  # noqa: E402  (render, send 재사용. 수정하지 않음)
from benefits_check import validate  # noqa: E402
from common import KST, now_kst, read_json  # noqa: E402
import benefits_calendar as cal  # noqa: E402

BRAND = "오늘의 대구경북 · 혜택"
SOURCE_NAMES = {"gov24": "보조금24", "youthcenter": "온통청년"}
POOL_LABEL = {"deadline": "마감 임박", "upcoming": "곧 시작", "popular": "상시 신청"}
CSS = """*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;font-family:'Noto Sans CJK KR';word-break:keep-all;overflow-wrap:anywhere;background:#e9f1ec;color:#10261d;padding:128px 80px 88px;display:flex;flex-direction:column}
.top{display:flex;justify-content:space-between;align-items:center;font-size:30px;font-weight:700;color:#1f6b4f}
.mid{margin:auto 0;padding:30px 0}
.tag{display:inline-block;background:#1f6b4f;color:#fff;font-size:30px;font-weight:700;padding:10px 26px;border-radius:40px;margin-bottom:30px}
h2{font-size:68px;line-height:1.3;font-weight:900;letter-spacing:-1.5px;margin-bottom:44px}
.row{display:flex;gap:28px;padding:24px 0;border-top:2px solid #b9cfc3}
.row b{flex:0 0 120px;font-size:32px;color:#1f6b4f;font-weight:900;padding-top:4px}
.row span{font-size:40px;line-height:1.45;font-weight:500}
.caution{margin-top:26px;font-size:32px;font-weight:700;color:#b4492a}
.foot{margin-top:auto;border-top:3px solid #b9cfc3;padding-top:28px;font-size:28px;color:#4d6a5c}
body.dark{background:#0f3d2e;color:#fff}.dark .top{color:#f2c14e}.dark .foot{color:#b6d4c4;border-color:#2c6650}
.badge{background:#f2c14e;color:#0f3d2e;font-size:50px;font-weight:900;padding:12px 40px 18px;border-radius:60px}
h1{font-size:100px;line-height:1.22;font-weight:900;letter-spacing:-3px}
ol{list-style:none;margin-top:50px}li{display:flex;gap:28px;font-size:42px;line-height:1.4;font-weight:700;padding:26px 0;border-top:2px solid #2c6650}li b{color:#f2c14e;font-weight:900}
p{font-size:44px;line-height:1.7;margin-top:46px;color:#d8eadf}""" + cal.CAL_CSS


def page(body, foot, right, dark=False):
    return (f"<!doctype html><meta charset=utf-8><style>{CSS}</style><body class='{'dark' if dark else ''}'>"
            f"<div class=top><span>{BRAND}</span><span>{right}</span></div>{body}<div class=foot>{foot}</div></body>")


def build_pages(draft, items, today):
    e = html.escape
    cards = draft["cards"]
    n = len(cards)
    date = f"{today.month}월 {today.day}일"
    rows = "".join(f"<li><b>{i}</b><span>{e(c['title'])}</span></li>" for i, c in enumerate(cards, 1))
    pages = [page(f"<div class=mid><span class=badge>🎁 혜택</span><h1 style='margin-top:40px'>이번 주<br>대구·경북<br>혜택 {n}</h1><ol>{rows}</ol></div>",
                  "옆으로 넘겨 보기 →", date, True).replace("<div class=top>", "<div class=top>", 1)]
    for i, c in enumerate(cards, 1):
        rec = items[c["key"]]
        pool = c.get("pool") or ("deadline" if rec.get("type") == "기간" else "popular")
        body = (f"<div class=mid><span class=tag>{e(rec.get('region') or '')} · {POOL_LABEL.get(pool, '혜택')}</span>"
                f"<h2>{e(c['title'])}</h2>"
                f"<div class=row><b>대상</b><span>{e(c['target'])}</span></div>"
                f"<div class=row><b>혜택</b><span>{e(c['benefit'])}</span></div>"
                f"<div class=row><b>기간</b><span>{e(c['period'])}</span></div>"
                f"<div class=row><b>신청</b><span>{e(c['how'])}</span></div>"
                + (f"<div class=caution>※ {e(c['caution'])}</div>" if c.get("caution") else "") + "</div>")
        src = SOURCE_NAMES.get(rec.get("source"), "")
        agency = rec.get("agency") or ""
        pages.append(page(body, f"출처: {e(src)}{' · ' + e(agency) if agency else ''} · {today.month}월 {today.day}일 확인", f"{i} / {n}"))
    mc = cal.auto_card(draft, items, today, page)
    if mc:
        pages.append(mc)
    ags = []
    for c in cards:
        a = items[c["key"]].get("agency")
        if a and a not in ags:
            ags.append(a)
    srcs = sorted({SOURCE_NAMES.get(items[c["key"]].get("source"), "") for c in cards} - {""})
    srcline = f"출처: {e(' · '.join(srcs))}<br>{e(' · '.join(ags))}<br>{today.month}월 {today.day}일 확인"
    pages.append(page("<div class=mid><h1>놓치기 전에<br>저장해 두세요</h1><p>신청 전에 반드시 공고 원문에서 대상과 기간을 다시 확인하세요.<br><br>"
                      "내용은 확인 시점 기준이며 바뀔 수 있습니다.</p><p style='font-size:32px;color:#b6d4c4;margin-top:40px'>"
                      + srcline + "</p></div>", "요약은 AI가 작성했습니다", date, True))
    return pages


def caption(draft, today):
    lines = [f"{today.month}월 {today.day}일 대구·경북 신청 혜택 {len(draft['cards'])} 🎁", ""]
    lines += [f"{i}. {c['title']}" for i, c in enumerate(draft["cards"], 1)]
    lines += ["", "※ 신청 전 공고 원문에서 대상·기간을 꼭 확인하세요.",
              "🔗 원문 링크는 프로필 링크 → '게시물 원문'에서 볼 수 있어요.",
              "#대구지원금 #경북지원금 #지원금 #정부지원 #대구혜택 #경북혜택 #오늘의대구경북"]
    return "\n".join(lines)


def notice(draft, items):
    lines = ["⚠️ [혜택] 게시 전 확인: 아래 원문 링크에서 마감일·대상·금액을 직접 보세요."]
    for i, c in enumerate(draft["cards"], 1):
        rec = items[c["key"]]
        flag = " (곧 시작: 날짜 확인 필요)" if c.get("pool") == "upcoming" else ""
        lines.append(f"{i}. {rec.get('title', '')}{flag}\n{rec.get('url') or '(링크 없음)'}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", required=True)
    ap.add_argument("--items", required=True)
    ap.add_argument("--out", default="cards")
    ap.add_argument("--no-send", action="store_true")
    ap.add_argument("--sample-calendar", action="store_true", help="달력 카드 샘플 2장만 만들어 보낸다")
    args = ap.parse_args()
    draft, items = read_json(args.draft), read_json(args.items)
    if not draft or not items:
        print("초안 또는 수집본 없음")
        return 1
    today = now_kst().date()
    if args.sample_calendar:
        return sample(draft, items, today, args)
    errs = validate(draft, items, today)
    if errs:
        msg = "혜택 초안 검사 실패:\n- " + "\n- ".join(errs[:10])
        print(msg)
        if not args.no_send:
            news_send_admin(msg)
        return 1
    paths = news.render(build_pages(draft, items, today), args.out)
    print(f"카드 {len(paths)}장 생성")
    if args.no_send:
        return 0
    ok = news.send(paths, [caption(draft, today), notice(draft, items)])
    if ok:
        from posts import record
        data_dir = os.path.dirname(os.path.dirname(os.path.abspath(args.items)))
        name = os.path.splitext(os.path.basename(args.draft))[0]
        recs = [{"title": c.get("title") or items[c["key"]].get("title", ""),
                 "links": [{"label": items[c["key"]].get("agency") or "공고 원문", "url": items[c["key"]].get("url") or ""}]}
                for c in draft["cards"]]
        record(data_dir, f"benefits-{name}", "benefits", f"{today.month}월 {today.day}일 대구·경북 신청 혜택 {len(recs)}", recs)
    return 0 if ok else 1


def sample(draft, items, today, args):
    """디자인 확인용. 연간 띠에는 '예시' 가상 일정 2개가 섞여 있어 게시용이 아니다."""
    pages = []
    mc = cal.month_card(draft, items, today, page)
    if mc:
        pages.append(mc)
    ents = []
    for c in draft["cards"]:
        rec = items[c["key"]]
        s, en = cal._period(rec)
        if rec.get("type") == "기간" and s and en:
            ents.append({"name": c["title"], "start": s, "end": en})
        else:
            ents.append({"name": c["title"], "always": True})
    ents += [{"name": "(예시) 가상 혜택 A", "start": today.replace(month=3, day=1), "end": today.replace(month=4, day=15)},
             {"name": "(예시) 가상 혜택 B", "start": today.replace(month=6, day=1), "end": today.replace(year=today.year + 1, month=1, day=20)}]
    pages.append(cal.year_card(ents, today, page, "※ 샘플입니다. (예시) 두 줄은 모양을 보여 주기 위한 가상 일정입니다."))
    paths = news.render(pages, args.out)
    print(f"샘플 {len(paths)}장 생성")
    if args.no_send:
        return 0
    return 0 if news.send(paths, ["[혜택] 달력 카드 샘플입니다. 1장: 월간 달력 / 2장: 연간 12개월 띠 (게시용 아님)"]) else 1


def news_send_admin(text):
    """검사 실패 안내도 관리자에게만."""
    import requests
    token, admin = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_ADMIN_ID", "").strip()
    if token and admin:
        try:
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage", data={"chat_id": admin, "text": text[:4096]}, timeout=20)
        except requests.RequestException as err:
            print(f"안내 발송 실패: {type(err).__name__}")


if __name__ == "__main__":
    sys.exit(main())
