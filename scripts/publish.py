"""Claude가 쓴 초안(drafts/*.json)을 최종 브리핑으로 펼치고 텔레그램으로 보낸다. 토큰 0.

초안은 URL 없이 inbox 묶음 번호(k)만 가리킨다. 여기서 inbox 전체 정보와 합쳐
설계서 형식의 briefings/<이름>.json 을 만들고 index.json(최근 60회차)을 갱신한다.

사용: python scripts/publish.py --data-dir . drafts/2026-12-09-pm.json ...
"""
import argparse
import html
import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))
from common import (CATEGORIES, REGIONS, chat_ids, notify_admin, now_kst,  # noqa: E402
                    read_json, telegram_send, write_json)

WEEKDAY = "월화수목금토일"


def copied_span(summary, sources, n=20):
    """요약에 원문 설명이 공백 빼고 n자 이상 그대로 들어갔는지 확인 (저작권 기본선)."""
    s = re.sub(r"\s+", "", summary)
    for d in sources:
        d = re.sub(r"\s+", "", d)
        for i in range(0, max(0, len(s) - n + 1)):
            if s[i:i + n] in d:
                return s[i:i + n]
    return None


def validate(draft, inbox):
    errs = []
    ks = {c["k"]: c for c in inbox["clusters"]}
    if not isinstance(draft.get("headline"), str) or not draft["headline"].strip():
        errs.append("headline 없음")
    top, briefs = draft.get("top") or [], draft.get("briefs") or []
    if not 1 <= len(top) <= 5:
        errs.append(f"주요 기사 수 {len(top)} (1~5)")
    if len(briefs) > 10:
        errs.append(f"단신 수 {len(briefs)} (최대 10)")
    used = set()
    for i, t in enumerate(top, 1):
        k = t.get("k")
        k = k if isinstance(k, list) else [k]
        if not k or any(x not in ks for x in k):
            errs.append(f"주요 {i}: 없는 묶음 번호 {k}")
        used.update(k)
        if t.get("category") not in CATEGORIES:
            errs.append(f"주요 {i}: 분야 '{t.get('category')}'")
        if t.get("region") not in REGIONS:
            errs.append(f"주요 {i}: 지역 '{t.get('region')}'")
        if not str(t.get("title", "")).strip():
            errs.append(f"주요 {i}: 제목 없음")
        summ = str(t.get("summary", ""))
        if len(summ) > 220:
            errs.append(f"주요 {i}: 요약 {len(summ)}자 (최대 220)")
        descs = [a["desc"] for x in k if x in ks for a in ks[x]["articles"]]
        span = copied_span(summ, descs)
        if span:
            errs.append(f"주요 {i}: 원문 설명을 그대로 옮김 '{span}'")
    for i, b in enumerate(briefs, 1):
        if b.get("k") not in ks:
            errs.append(f"단신 {i}: 없는 묶음 번호 {b.get('k')}")
        if b.get("category") not in CATEGORIES:
            errs.append(f"단신 {i}: 분야 '{b.get('category')}'")
        if b.get("region") not in REGIONS:
            errs.append(f"단신 {i}: 지역 '{b.get('region')}'")
    return errs


def expand(draft, inbox):
    ks = {c["k"]: c for c in inbox["clusters"]}
    top = []
    for t in draft["top"]:
        k = t["k"] if isinstance(t["k"], list) else [t["k"]]
        sources, seen = [], set()
        for x in k:
            for a in ks[x]["articles"]:
                if a["press"] in seen:  # 매체당 링크 하나
                    continue
                seen.add(a["press"])
                sources.append({"press": a["press"], "title": a["title"], "url": a["url"]})
        top.append({"title": t["title"].strip(), "summary": t.get("summary", "").strip(),
                    "category": t["category"], "region": t["region"], "sources": sources})
    briefs, used = [], set()
    for t in draft["top"]:
        used.update(t["k"] if isinstance(t["k"], list) else [t["k"]])
    for b in draft.get("briefs") or []:  # 예전 방식 초안 호환
        used.add(b["k"])
        a = ks[b["k"]]["articles"][0]
        briefs.append({"title": a["title"], "category": b["category"], "region": b["region"],
                       "press": a["press"], "url": a["url"]})
    # 전체 기사: 주요 기사로 쓰지 않은 나머지 묶음 전부, 수집 점수(중요도) 순. 분야·지역은 자동 분류.
    all_items = []
    for c in inbox["clusters"]:
        if c["k"] in used:
            continue
        a = c["articles"][0]
        others = list(dict.fromkeys(x["press"] for x in c["articles"][1:] if x["press"] != a["press"]))
        all_items.append({"title": a["title"], "press": a["press"], "url": a["url"], "more": others,
                          "published": a.get("published"), "score": c.get("score", 0), "flag": c.get("flag"),
                          "category": c.get("category", "문화·생활"), "region": c.get("region", "대구·경북"),
                          "city": c.get("city")})
    return {"date": inbox["date"], "slot": inbox["slot"], "generatedAt": now_kst().isoformat(),
            "coverage": inbox["coverage"], "headline": draft["headline"].strip(),
            "top": top, "briefs": briefs, "all": all_items, "national": inbox.get("national", [])}


def rebuild_index(data_dir):
    bdir = os.path.join(data_dir, "briefings")
    files = sorted((f for f in os.listdir(bdir) if re.fullmatch(r"\d{4}-\d{2}-\d{2}-(am|pm)\.json", f)),
                   reverse=True)[:60]
    index = []
    for f in files:
        b = read_json(os.path.join(bdir, f), {})
        index.append({"date": b.get("date"), "slot": b.get("slot"),
                      "headline": b.get("headline", ""), "file": f})
    write_json(os.path.join(bdir, "index.json"), index)


def telegram_text(b):
    e = html.escape
    d = datetime.strptime(b["date"], "%Y-%m-%d")
    slot = "오전" if b["slot"] == "am" else "오후"
    lines = [f"<b>📰 오늘의 대구경북 · {d.month}월 {d.day}일({WEEKDAY[d.weekday()]}) {slot}</b>",
             f"<i>{e(b['headline'])}</i>", ""]
    for i, t in enumerate(b["top"], 1):
        lines.append(f"<b>{i}. {e(t['title'])}</b>  <code>{e(t['category'])}·{e(t['region'])}</code>")
        if t["summary"]:
            lines.append(e(t["summary"]))
        links = " · ".join(f'<a href="{e(s["url"], quote=True)}">{e(s["press"])}</a>' for s in t["sources"][:4])
        lines += [links, ""]
    if b.get("national"):
        lines.append("<b>🇰🇷 전국 분야별</b>")
        for g in b["national"]:
            if g["items"]:
                x = g["items"][0]
                lines.append(f'{e(g["topic"])} · <a href="{e(x["url"], quote=True)}">{e(x["title"])}</a>')
        lines.append("")
    site = os.environ.get("SITE_URL", "").strip()
    tail = f"대구·경북 기사 {len(b.get('all', [])) + len(b['briefs'])}건 더"
    if site:
        tail += f' · <a href="{e(site, quote=True)}">전체 보기</a>'
    lines.append(tail)
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=".")
    ap.add_argument("--no-send", action="store_true")
    ap.add_argument("drafts", nargs="+")
    args = ap.parse_args()

    failed = False
    for path in args.drafts:
        name = os.path.splitext(os.path.basename(path))[0]
        draft = read_json(os.path.join(args.data_dir, path))
        inbox = read_json(os.path.join(args.data_dir, "inbox", f"{name}.json"))
        if draft is None or inbox is None:
            errs = ["초안 JSON 문법 오류" if draft is None else "", "inbox 없음" if inbox is None else ""]
            errs = [x for x in errs if x]
        else:
            errs = validate(draft, inbox)
        if errs:
            failed = True
            msg = f"{name} 초안 검증 실패:\n- " + "\n- ".join(errs[:10])
            print(msg)
            notify_admin(msg)
            continue
        out = os.path.join(args.data_dir, "briefings", f"{name}.json")
        already = os.path.exists(out)
        briefing = expand(draft, inbox)
        write_json(out, briefing)
        rebuild_index(args.data_dir)
        print(f"{name}: 주요 {len(briefing['top'])}, 단신 {len(briefing['briefs'])} 발행")
        if already:
            print("이미 발행된 회차를 고친 것이므로 텔레그램은 다시 보내지 않음")
        elif not args.no_send:
            text = telegram_text(briefing)
            for cid in chat_ids():
                telegram_send(cid, text, parse_html=True)
            from mailer import send as send_mail  # 메일 설정이 없으면 건너뜀
            if send_mail(briefing, os.environ.get("SITE_URL", "").strip()) is False:
                notify_admin(f"{name} 메일 발송 실패 (텔레그램은 정상 발송). Actions 로그를 확인하세요.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
