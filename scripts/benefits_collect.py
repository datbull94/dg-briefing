"""대구·경북 혜택 공고를 공식 API·RSS에서 모아 공통 형식으로 저장한다. 토큰 0.

뉴스 수집(collect.py)과 별개다. 저장은 data 브랜치의 benefits/ 폴더에만 한다.
키는 환경변수(DATA_GO_KR_KEY, YOUTHCENTER_KEY)에서만 읽고 로그에는 주소 쿼리를 찍지 않는다.

사용: python scripts/benefits_collect.py --data-dir data [--dry-run]
  --dry-run: 저장하지 않고 응답 모양(필드 이름, 건수, 신청기한 분포)만 출력한다.
"""
import argparse
import collections
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from benefits_select import select, to_lines  # noqa: E402
from common import KST, UA, notify_admin, now_kst, read_json, write_json  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class FetchError(Exception):
    """주소(키 포함)가 메시지에 섞이지 않도록 상태만 담는다."""


def fetch(base, params=None, timeout=30, headers=None):
    url = base + ("?" + urllib.parse.urlencode(params, safe="[]:") if params else "")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(30_000_000)
    except urllib.error.HTTPError as e:
        raise FetchError(f"HTTP {e.code}") from None
    except urllib.error.URLError as e:  # 시간 초과, 연결 실패 등 (이유 종류만 적는다)
        raise FetchError(f"URLError({type(e.reason).__name__})") from None
    except Exception as e:
        raise FetchError(type(e).__name__) from None


def clean_key(key):
    """인코딩된 키(%2B 등)를 넣어도 이중 인코딩되지 않게 한다."""
    return urllib.parse.unquote(key.strip()) if "%" in key else key.strip()


# ---------- 신청 기간 해석 ----------
DATE_RE = re.compile(r"(20\d{2})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})")
YMD8_RE = re.compile(r"(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)")


def _dates(text):
    out = []
    for y, m, d in DATE_RE.findall(text) + YMD8_RE.findall(text):
        try:
            out.append(date(int(y), int(m), int(d)))
        except ValueError:
            pass
    return sorted(set(out))


RANGE_RE = re.compile(r"(20\d{2})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})\D{0,3}[~∼\-]\s*(?:(20\d{2})\s*[.\-/년]\s*)?(\d{1,2})\s*[.\-/월]\s*(\d{1,2})")


def parse_period(text):
    """신청기한 글을 (시작일, 종료일, 유형)으로. 유형: 기간·상시·예산소진·불명. 날짜는 ISO 문자열."""
    t = (text or "").strip()
    m = RANGE_RE.search(t)  # "2026.12.1.~12.31"처럼 끝 날짜에 연도가 없는 경우
    if m and "소진" not in t:
        y1, m1, d1, y2, m2, d2 = m.groups()
        try:
            start = date(int(y1), int(m1), int(d1))
            end = date(int(y2 or y1), int(m2), int(d2))
            if not y2 and end < start:
                end = date(end.year + 1, end.month, end.day)
            return start.isoformat(), end.isoformat(), "기간"
        except ValueError:
            pass
    if re.search(r"사업\s*종료|신청\s*종료|접수\s*마감|마감되었|마감됨", t):
        return None, None, "마감"
    ds = _dates(t)
    if "소진" in t:
        return (ds[0].isoformat() if len(ds) > 1 else None, ds[-1].isoformat() if ds else None, "예산소진")
    if "상시" in t and not ds:
        return None, None, "상시"
    if len(ds) >= 2:
        return ds[0].isoformat(), ds[-1].isoformat(), "기간"
    if len(ds) == 1:
        return (None, ds[0].isoformat(), "기간") if re.search(r"까지|~|∼|-\s*$", t) else (ds[0].isoformat(), None, "기간")
    if "상시" in t:
        return None, None, "상시"
    return None, None, "불명"


def region_of(agency):
    for prefix, name in CFG["agency_prefixes"].items():
        if (agency or "").startswith(prefix):
            return name
    return None


# ---------- 출처별 수집 ----------
def collect_gov24(key, since, report):
    cfg = CFG["gov24"]
    items, total, sizes = [], None, list(cfg["per_page"])
    size = sizes.pop(0)
    page = 1
    while True:
        params = {"page": page, "perPage": size, "serviceKey": clean_key(key)}
        if since:
            params["cond[수정일시::GTE]"] = since
        try:
            body = json.loads(fetch(cfg["url"], params))
        except (FetchError, json.JSONDecodeError) as e:
            if page == 1 and sizes:  # 한 번에 받는 건수가 너무 크면 줄여서 다시
                report.append(f"gov24: perPage={size} 실패({e}), 줄여서 재시도")
                size = sizes.pop(0)
                continue
            if page == 1 and since:  # 수정일시 조건이 안 먹으면 전체로
                report.append(f"gov24: 수정일시 조건 실패({e}), 전체 수집으로 전환")
                since = None
                continue
            raise
        rows = body.get("data") or []
        total = body.get("totalCount", total)
        items += rows
        if not rows or (total is not None and len(items) >= total) or page >= 200:
            break
        page += 1
    out = []
    for r in items:
        agency = r.get("소관기관명", "")
        reg = region_of(agency)
        if not reg:
            continue
        start, end, typ = parse_period(r.get("신청기한", ""))
        out.append({"source": "gov24", "id": str(r.get("서비스ID", "")), "title": r.get("서비스명", ""),
                    "summary": r.get("서비스목적요약", ""), "target": r.get("지원대상", ""),
                    "content": r.get("지원내용", ""), "how": r.get("신청방법", ""),
                    "period_raw": r.get("신청기한", ""), "start": start, "end": end, "type": typ,
                    "period_type_api": r.get("신청기한유형", ""), "field": r.get("서비스분야", ""),
                    "views": r.get("조회수", ""), "user_type": r.get("사용자구분", ""),
                    "phone": r.get("전화문의", ""), "receiver": r.get("접수기관", ""),
                    "url": r.get("상세조회URL", ""), "agency": agency, "dept": r.get("부서명", ""),
                    "region": reg, "modified": r.get("수정일시", ""), "registered": r.get("등록일시", "")})
    report.append(f"gov24: 전체 {total}건 중 {len(items)}건 받음, 대구·경북 {len(out)}건 "
                  f"(대구 {sum(1 for o in out if o['region'] == '대구')}, 경북 {sum(1 for o in out if o['region'] == '경북')})")
    if items:
        report.append("gov24 필드: " + ", ".join(items[0].keys()))
    report.append("gov24 신청기한 유형: " + str(dict(collections.Counter(o["type"] for o in out))))
    report.append("gov24 신청기한유형(API 값): " + str(dict(collections.Counter(o["period_type_api"] for o in out))))
    report.append("gov24 API유형×해석유형: " + str(dict(collections.Counter((o["period_type_api"], o["type"]) for o in out))))
    today = now_kst().date().isoformat()
    limit = (now_kst().date() + timedelta(days=CFG["min_days_left"])).isoformat()
    openp = [o for o in out if o["type"] == "기간" and o["end"] and o["end"] >= limit]
    report.append(f"gov24 기간형 {sum(1 for o in out if o['type'] == '기간')}건 중 종료일이 {limit} 이후인 것 {len(openp)}건, 이미 지난 것 "
                  f"{sum(1 for o in out if o['type'] == '기간' and o['end'] and o['end'] < today)}건")
    for o in sorted(openp, key=lambda x: x["end"])[:12]:
        report.append(f"  - [{o['region']}] {o['title'][:40]} | {o['period_raw'][:40]} | {o['agency'][:20]}")
    unk = collections.Counter(o["period_raw"].strip()[:30] for o in out if o["type"] == "불명")
    report.append("gov24 불명 상위: " + " | ".join(f"{k}×{n}" for k, n in unk.most_common(15)))
    return out


def probe_bokjiro(key, report):
    """복지로는 1단계에서 건수와 응답 모양만 본다 (보조금24로 부족할 때만 쓰기로 함)."""
    cfg = CFG["bokjiro"]
    for sido in cfg["sido"]:
        try:
            root = ET.fromstring(fetch(cfg["url"], {"serviceKey": clean_key(key), "pageNo": 1, "numOfRows": 5, "ctpvNm": sido}))
        except (FetchError, ET.ParseError) as e:
            report.append(f"복지로 {sido}: 실패({type(e).__name__} {e})")
            continue
        total = root.findtext(".//totalCount")
        tags = collections.Counter(el.tag for el in root.iter())
        item_tag = next((t for t, n in tags.items() if n > 1 and any(el.tag == t and len(el) for el in root.iter())), None)
        first = next((el for el in root.iter(item_tag)), None) if item_tag else None
        fields = ", ".join(c.tag for c in first) if first is not None else "(항목 없음)"
        report.append(f"복지로 {sido}: 전체 {total}건, 항목 태그 {item_tag}, 필드: {fields}")


def collect_youthcenter(key, report):
    cfg = CFG["youthcenter"]
    out, page = [], 1
    while page <= 50:
        params = {"apiKeyNm": clean_key(key), "pageNum": page, "pageSize": cfg["page_size"], "rtnType": "json"}
        body = json.loads(fetch(cfg["url"], params))
        result = body.get("result") or body
        rows = result.get("youthPolicyList") or []
        if not rows:
            break
        for r in rows:
            zips = [z.strip() for z in str(r.get("zipCd", "")).split(",") if z.strip()]
            regs = {("대구" if z.startswith("27") else "경북") for z in zips if z.startswith(("27", "47"))}
            # 지역코드가 대구·경북만으로 이뤄진 정책만 쓴다. 다른 지역 코드가 섞인 것은 전국·타 지역 정책이다.
            if not regs or any(not z.startswith(("27", "47")) for z in zips):
                continue
            start, end, typ = parse_period(r.get("aplyYmd", ""))
            code = str(r.get("aplyPrdSeCd", ""))
            out.append({"source": "youthcenter", "id": str(r.get("plcyNo", "")), "title": r.get("plcyNm", ""),
                        "summary": "", "target": (f"{r.get('sprtTrgtMinAge', '')}~{r.get('sprtTrgtMaxAge', '')}세"
                                   if str(r.get('sprtTrgtMaxAge', '0')) not in ("", "0") else "나이 제한 없음"),
                        "content": r.get("plcySprtCn", ""), "how": r.get("aplyUrlAddr", ""),
                        "period_raw": r.get("aplyYmd", ""), "start": start, "end": end, "type": typ,
                        "period_code": code, "url": r.get("aplyUrlAddr") or r.get("refUrlAddr1", ""),
                        "agency": "", "dept": "", "region": "대구·경북" if len(regs) > 1 else next(iter(regs)),
                        "modified": r.get("lastMdfcnDt", ""), "registered": r.get("frstRegDt", "")})
        page += 1
    report.append(f"온통청년: 대구·경북 {len(out)}건, 신청기간 유형 {dict(collections.Counter(o['type'] for o in out))}, "
                  f"구분코드 {dict(collections.Counter(o['period_code'] for o in out))}")
    return out


def collect_daegu_rss(report):
    cfg = CFG["daegu_rss"]
    last = None
    for attempt in range(1, cfg["retries"] + 1):
        try:
            root = ET.fromstring(fetch(cfg["url"], timeout=cfg["timeout"]))
            break
        except (FetchError, ET.ParseError) as e:
            last = e
            time.sleep(3 * attempt)
    else:
        report.append(f"대구시 RSS: {cfg['retries']}회 모두 실패({last}), 이번 회차는 건너뜀")
        return []
    out = []
    for it in root.iter("item"):
        link = (it.findtext("link") or "").strip()
        m = re.search(r"nttId=(\d+)", link)
        # 본문은 저장하지 않는다 (공공누리 표시가 없는 자료). 제목과 링크, 글 번호만 둔다.
        out.append({"source": "daegu_rss", "id": m.group(1) if m else link, "title": (it.findtext("title") or "").strip(),
                    "summary": "", "target": "", "content": "", "how": "", "period_raw": "", "start": None, "end": None,
                    "type": "불명", "url": link, "agency": "대구광역시", "dept": "", "region": "대구",
                    "modified": "", "registered": ""})
    report.append(f"대구시 RSS: {len(out)}건 (시도 {attempt}회째 성공)")
    return out


def main():
    global CFG
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    CFG = read_json(os.path.join(ROOT, "config", "benefits.json"))

    bdir = os.path.join(args.data_dir, "benefits")
    state = read_json(os.path.join(bdir, "state.json"), {})
    store = read_json(os.path.join(bdir, "items.json"), {})
    report, ok, failed = [], 0, []
    data_key = os.environ.get("DATA_GO_KR_KEY", "").strip()
    youth_key = os.environ.get("YOUTHCENTER_KEY", "").strip()
    new = []

    if data_key:
        try:
            since = None if args.dry_run else state.get("gov24_since")
            new += collect_gov24(data_key, since, report)
            state["gov24_since"] = now_kst().strftime("%Y-%m-%d")
            ok += 1
        except Exception as e:
            failed.append(f"보조금24({type(e).__name__} {e})")
        try:
            if args.dry_run:
                probe_bokjiro(data_key, report)
        except Exception as e:
            report.append(f"복지로 시험 실패({type(e).__name__})")
    else:
        failed.append("보조금24(DATA_GO_KR_KEY 없음)")

    if youth_key:
        try:
            new += collect_youthcenter(youth_key, report)
            ok += 1
        except Exception as e:
            failed.append(f"온통청년({type(e).__name__} {e})")
    else:
        report.append("온통청년: 키(YOUTHCENTER_KEY) 없음, 건너뜀")

    rss = collect_daegu_rss(report)
    if rss:
        ok += 1
    new += rss

    for line in report:
        print(line)
    for f in failed:
        print("실패:", f)

    today = now_kst().date()
    if args.dry_run:
        preview = {f"{it['source']}:{it['id']}": it for it in new}
        cands = select(preview, today, min_days=CFG["min_days_left"])
        print("후보: " + ", ".join(f"{k} {len(cands[k])}건" for k in ("deadline", "upcoming", "popular")))
        print("CAND_JSON " + json.dumps(cands, ensure_ascii=False, separators=(",", ":")))
        print("--dry-run: 저장하지 않음")
        return 0 if ok else 1
    stamp = now_kst().isoformat()
    for it in new:
        key = f"{it['source']}:{it['id']}"
        it["fetched"] = stamp
        prev = store.get(key, {})
        it["first_seen"] = prev.get("first_seen") or stamp
        hist = list(prev.get("history", []))
        if prev and (prev.get("period_raw") != it.get("period_raw") or prev.get("end") != it.get("end")):
            hist.append({"at": stamp, "period_raw": prev.get("period_raw"), "end": prev.get("end")})
        it["history"] = hist[-10:]
        store[key] = {**prev, **it}
    write_json(os.path.join(bdir, "items.json"), store, compact=True)
    write_json(os.path.join(bdir, "state.json"), {**state, "lastRun": stamp,
               "lastSummary": report[:6], "failed": failed})
    seen = set(read_json(os.path.join(bdir, "seen.json"), []))
    cands = select(store, today, seen, CFG["min_days_left"])
    write_json(os.path.join(bdir, "candidates.json"), cands)
    with open(os.path.join(bdir, "candidates.txt"), "w", encoding="utf-8") as fp:
        fp.write(to_lines(cands))
    print(f"저장: 이번에 {len(new)}건, 누적 {len(store)}건, 후보 " + ", ".join(f"{k} {len(cands[k])}" for k in ("deadline", "upcoming", "popular")))
    if not ok:
        notify_admin("혜택 수집 실패: 모든 출처가 실패했습니다.\n" + "\n".join(failed)[:800])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
