"""RSS를 모아 회차별 후보 파일(inbox)을 만든다. GitHub Actions에서 실행, 토큰 0.

사용: python scripts/collect.py --data-dir data [--slot am|pm] [--date YYYY-MM-DD]

출력 (data 브랜치):
  inbox/<날짜>-<회차>.json   발송기가 쓰는 전체 정보 (URL 포함)
  inbox/<날짜>-<회차>.txt    Claude가 읽는 압축본 (URL 없음, 묶음 번호만)
  inbox/LATEST.json          가장 최근 수집 결과와 상태
"""
import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime

sys.path.insert(0, os.path.dirname(__file__))
from common import (KST, clean_text, http_get, notify_admin, now_kst,  # noqa: E402
                    read_json, write_json)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ATOM = "{http://www.w3.org/2005/Atom}"


def parse_date(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
        return d if d.tzinfo else d.replace(tzinfo=KST)
    except (TypeError, ValueError, IndexError):
        pass
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=KST)
    except ValueError:
        pass
    m = re.search(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})[ T]+(\d{1,2}):(\d{2})(?::(\d{2}))?", s)
    if m:
        y, mo, d, h, mi, se = (int(x or 0) for x in m.groups())
        return datetime(y, mo, d, h, mi, se, tzinfo=KST)
    return None


def fix_press(press, aliases):
    """구글 뉴스가 매체명 대신 도메인을 줄 때 이름으로 바꾼다."""
    key = press.lower().removeprefix("www.")
    return aliases.get(key, press)


def parse_feed(raw, default_press):
    root = ET.fromstring(raw)
    out = []
    items = root.findall(".//item") or root.findall(f".//{ATOM}entry")
    for it in items:
        title = clean_text(it.findtext("title") or it.findtext(f"{ATOM}title"))
        link = (it.findtext("link") or "").strip()
        if not link:
            el = it.find(f"{ATOM}link")
            link = el.get("href", "") if el is not None else ""
        date_raw = (it.findtext("pubDate") or it.findtext(f"{ATOM}updated")
                    or it.findtext("{http://purl.org/dc/elements/1.1/}date") or "")
        desc = clean_text(it.findtext("description") or it.findtext(f"{ATOM}summary"))
        press = default_press
        src = it.find("source")
        if default_press is None:  # 구글 뉴스: "제목 - 매체명", 설명은 제목 반복이라 버림
            press = clean_text(src.text) if src is not None and src.text else ""
            if press and title.endswith(" - " + press):
                title = title[: -len(press) - 3].strip()
            desc = ""
        if desc.startswith(title):
            desc = desc[len(title):].strip()
        out.append({"press": press or "기타", "title": title, "url": link,
                    "date_raw": date_raw, "published": parse_date(date_raw), "desc": desc})
    return out


def norm(title):
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)|【[^】]*】|<[^>]*>", " ", title)
    return re.sub(r"[^0-9A-Za-z가-힣]", "", t)


def bigrams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)} or {s}


def jaccard(a, b):
    return len(a & b) / max(1, len(a | b))


def previous_keys(data_dir):
    """직전 회차에 실린 기사의 URL과 제목 특징. 같은 소식을 다시 싣지 않기 위해 쓴다."""
    index = read_json(os.path.join(data_dir, "briefings", "index.json"), [])
    if not index:
        return set(), []
    b = read_json(os.path.join(data_dir, "briefings", index[0]["file"]), {})
    urls, titles = set(), []
    for t in b.get("top", []):
        titles.append(t.get("title", ""))
        for s in t.get("sources", []):
            urls.add(s.get("url"))
            titles.append(s.get("title", ""))
    for x in b.get("briefs", []):
        urls.add(x.get("url"))
        titles.append(x.get("title", ""))
    return urls, [bigrams(norm(t)) for t in titles if t]


def slot_for(now):
    return "am" if now.hour < 12 else "pm"


def coverage_start(data_dir, now, cfg):
    """직전 회차가 끝난 시각부터. 회차를 건너뛰었어도 최대 24시간까지만."""
    earliest = now - timedelta(hours=cfg["max_window_hours"])
    start = None
    index = read_json(os.path.join(data_dir, "briefings", "index.json"), [])
    if index:
        last = read_json(os.path.join(data_dir, "briefings", index[0]["file"]), {})
        to = (last.get("coverage") or {}).get("to")
        start = parse_date(to) if to else None
    if start is None:
        start = now - timedelta(hours=cfg["default_window_hours"])
    return max(start, earliest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--slot", choices=["am", "pm"])
    ap.add_argument("--date")
    ap.add_argument("--force", action="store_true", help="같은 회차 수집본이 있어도 다시 수집")
    ap.add_argument("--trace", help="이 문자열이 URL에 든 기사가 어느 단계에서 빠지는지 출력 (파일은 쓰지 않음)")
    ap.add_argument("--window", help="추적용 기간 'ISO시작,ISO끝'")
    args = ap.parse_args()

    cfg = read_json(os.path.join(ROOT, "config", "feeds.json"))
    now = now_kst()
    slot = args.slot or slot_for(now)
    date = args.date or now.strftime("%Y-%m-%d")
    name = f"{date}-{slot}"
    if args.trace:
        args.force = True
    if not args.trace and os.path.exists(os.path.join(args.data_dir, "briefings", f"{name}.json")):
        print(f"{name} 은 이미 발행됨: 수집 건너뜀")
        return 0
    if not args.force and os.path.exists(os.path.join(args.data_dir, "inbox", f"{name}.json")):
        print(f"{name} 수집본이 이미 있음: 건너뜀 (다시 하려면 --force)")
        return 0
    start = coverage_start(args.data_dir, now, cfg)
    if args.window:
        a, b = args.window.split(",")
        start, now = parse_date(a), parse_date(b)
    trace = lambda msg: print(f"[추적] {msg}") if args.trace else None

    # 1) 수집
    articles, feed_status, unparsed = [], [], []
    for f in cfg["feeds"]:
        label = f["press"] or "구글뉴스"
        try:
            st, raw = http_get(f["url"])
            items = parse_feed(raw, f["press"])
            for a in items:
                a["press"] = fix_press(a["press"], cfg.get("press_aliases", {}))
            feed_status.append({"feed": label, "url": f["url"], "ok": True, "items": len(items)})
            for a in items:
                if a["published"] is None:
                    unparsed.append(f"{label}: {a['date_raw'][:40]}")
            articles += items
        except Exception as e:  # 피드 하나가 죽어도 나머지는 계속
            feed_status.append({"feed": label, "url": f["url"], "ok": False, "error": f"{type(e).__name__}: {e}"[:200]})
    ok_feeds = sum(1 for s in feed_status if s["ok"])
    if args.trace:
        for fs in feed_status:
            print(f"  피드 {fs['feed']}: {'정상 ' + str(fs.get('items')) + '건' if fs['ok'] else '실패 ' + fs.get('error', '')} {fs['url'][:70]}")
    print(f"피드 {ok_feeds}/{len(feed_status)} 정상, 기사 {len(articles)}건, 날짜 해석 실패 {len(unparsed)}건")
    if unparsed:
        print("날짜 해석 실패 예:", unparsed[:3])

    # 2) 거르기: 기간, 지역, 제외 패턴, 중복 URL
    excl = re.compile("|".join(cfg["exclude_title_patterns"]))
    region = re.compile("|".join(map(re.escape, cfg["region_keywords"])))
    flagre = re.compile("|".join(cfg["flag_patterns"]))
    prev_urls, prev_keys = previous_keys(args.data_dir)
    seen, kept, repeated = set(), [], 0
    hits = [a for a in articles if args.trace and args.trace in a["url"]]
    for a in hits:
        trace(f"피드에서 발견: {a['press']} | {a['title']} | 날짜원문={a['date_raw']!r} → {a['published']}")
    if args.trace and not hits:
        trace("어느 피드에도 이 기사가 없음")
    for a in articles:
        tr = args.trace and args.trace in a["url"]
        if not a["title"] or not a["url"] or a["url"] in seen:
            if tr: trace("제목/URL 없음 또는 같은 URL 중복")
            continue
        if a["url"] in prev_urls or any(jaccard(bigrams(norm(a["title"])), k) >= 0.5 for k in prev_keys):
            repeated += 1
            if tr: trace("직전 회차와 겹쳐 제외")
            continue
        if a["published"] is None or not (start < a["published"] <= now + timedelta(minutes=10)):
            if tr: trace(f"기간 밖 ({start}~{now})")
            continue
        if excl.search(a["title"]):
            if tr: trace("제외 패턴에 걸림")
            continue
        if not region.search(a["title"] + " " + a["desc"]):
            if tr: trace("지역 키워드 없음")
            continue
        if tr: trace("필터 통과")
        seen.add(a["url"])
        m = flagre.search(a["title"])
        a["flag"] = m.group(0) if m else None
        a["key"] = bigrams(norm(a["title"]))
        kept.append(a)

    # 3) 같은 사건 묶기 (제목 유사도). 설명이 있는 지역지 기사를 대표로 먼저 둔다.
    kept.sort(key=lambda a: (a["desc"] == "", -a["published"].timestamp()))
    clusters = []
    for a in kept:
        for c in clusters:
            if jaccard(a["key"], c["key"]) >= 0.4:
                c["arts"].append(a)
                break
        else:
            clusters.append({"key": a["key"], "arts": [a]})

    boost = re.compile("|".join(map(re.escape, cfg.get("boost_patterns", []))) or "(?!)")
    demote = re.compile("|".join(map(re.escape, cfg.get("demote_patterns", []))) or "(?!)")

    def score(c):
        """여러 매체 보도, 단독·속보, 생활 영향 단어는 올리고 홍보성 단어는 내린다."""
        presses = {x["press"] for x in c["arts"]}
        head = c["arts"][0]
        text = head["title"] + " " + head["desc"][:120]
        pts = (len(presses) * 3 + (4 if any(x["flag"] for x in c["arts"]) else 0)
               + (1 if head["desc"] else 0)
               + (2 if boost.search(text) else 0) - (3 if demote.search(head["title"]) else 0))
        return (pts, max(x["published"] for x in c["arts"]))

    clusters.sort(key=score, reverse=True)
    if args.trace:
        for i, c in enumerate(clusters, 1):
            if any(args.trace in x["url"] for x in c["arts"]):
                trace(f"묶음 순위 {i}/{len(clusters)}위, 점수 {score(c)[0]} (상한 {cfg['max_clusters']}위), 묶인 기사 {len(c['arts'])}건")
        cut = clusters[cfg["max_clusters"] - 1] if len(clusters) >= cfg["max_clusters"] else None
        if cut: trace(f"60위 묶음 점수 {score(cut)[0]}, 전체 묶음 {len(clusters)}개, 점수별 개수 " + str(__import__('collections').Counter(score(c)[0] for c in clusters).most_common()))
        return 0
    clusters = clusters[: cfg["max_clusters"]]

    # 4) 상태 판정
    if ok_feeds < cfg["min_ok_feeds"]:
        status = "failed"
    elif not clusters:
        status = "empty"
    else:
        status = "ok"

    os.makedirs(os.path.join(args.data_dir, "inbox"), exist_ok=True)
    coverage = {"from": start.isoformat(), "to": now.isoformat()}
    full = {"name": name, "date": date, "slot": slot, "collectedAt": now.isoformat(),
            "coverage": coverage, "status": status, "feeds": feed_status, "clusters": []}
    lines = [f"# {name} 후보 {len(clusters)}묶음 (기간 {start:%m-%d %H:%M}~{now:%m-%d %H:%M})",
             f"# 1~{cfg.get('full_clusters', 60)}번 형식: 번호|표시|매체들|제목|설명(앞부분)",
             f"# {cfg.get('full_clusters', 60) + 1}번부터 형식: 번호|제목 (점수가 낮은 후보. 중요해 보이면 골라도 됨)"]
    for k, c in enumerate(clusters, 1):
        arts = [{"press": x["press"], "title": x["title"], "url": x["url"],
                 "published": x["published"].isoformat(), "desc": x["desc"][:300]} for x in c["arts"]]
        full["clusters"].append({"k": k, "articles": arts})
        flags = ",".join(sorted({x["flag"] for x in c["arts"] if x["flag"]}))
        plist = list(dict.fromkeys(x["press"] for x in c["arts"]))
        presses = ",".join(plist[:3]) + (f"+{len(plist) - 3}" if len(plist) > 3 else "")
        desc = next((x["desc"] for x in c["arts"] if x["desc"]), "")[:80]
        if k <= cfg.get("full_clusters", 60):
            lines.append(f"{k}|{flags}|{presses}|{c['arts'][0]['title']}|{desc}")
        else:
            lines.append(f"{k}|{c['arts'][0]['title']}")

    if status == "ok":
        write_json(os.path.join(args.data_dir, "inbox", f"{name}.json"), full, compact=True)
        with open(os.path.join(args.data_dir, "inbox", f"{name}.txt"), "w", encoding="utf-8") as fp:
            fp.write("\n".join(lines) + "\n")
    write_json(os.path.join(args.data_dir, "inbox", "LATEST.json"),
               {"name": name, "status": status, "clusters": len(clusters),
                "okFeeds": ok_feeds, "totalFeeds": len(feed_status), "collectedAt": now.isoformat()})
    print(f"결과: {name} {status}, 묶음 {len(clusters)}개 (기사 {len(kept)}건, 직전 회차와 겹쳐 제외 {repeated}건)")

    if status == "failed":
        bad = ", ".join(s["feed"] for s in feed_status if not s["ok"])
        notify_admin(f"{name} 수집 실패: 정상 피드 {ok_feeds}/{len(feed_status)}\n오류: {bad}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
