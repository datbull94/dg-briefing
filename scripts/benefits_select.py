"""수집한 혜택에서 카드 후보를 고른다 (코드 규칙, 토큰 0).

세 묶음:
  deadline : 날짜가 확인되고 종료일이 게시일보다 min_days 넘게 남은 신청 (45일 안)
  upcoming : 신청기한이 글로 적혔지만 곧(다음 1~2달) 시작하는 사업. 사람이 원문으로 날짜를 확인해야 함
  popular  : 상시·예산소진 혜택 중 조회수 상위
이미 카드로 만든 것(seen)은 뺀다. 대구시 RSS 공지는 혜택인지 가릴 수 없어 후보에서 뺀다.
"""
import re
from datetime import date, timedelta

TRIM = {"content": 500, "target": 300, "how": 200, "summary": 200}


def seasonal_start(text, today):
    """'매년 1~2월'처럼 글로 적힌 기한에서 시작 달을 읽는다. 지난 연도가 적힌 글은 버린다."""
    t = text or ""
    if any(int(y) < today.year for y in re.findall(r"(20\d{2})\s*년", t)):
        return None
    m = re.search(r"(\d{1,2})\s*[~\-∼]\s*\d{1,2}\s*월", t) or re.search(r"(\d{1,2})\s*월", t)
    if not m:
        return None
    month = int(m.group(1))
    return month if 1 <= month <= 12 else None


def months_ahead(today, n=2):
    return {((today.month - 1 + k) % 12) + 1 for k in range(1, n + 1)}


def compact(it, **extra):
    out = {k: (it.get(k) or "") for k in ("source", "id", "title", "summary", "target", "content", "how", "period_raw",
                                         "start", "end", "type", "url", "agency", "region", "views")}
    for k, n in TRIM.items():
        out[k] = out[k][:n]
    out.update(extra)
    return out


def views_of(it):
    try:
        return int(str(it.get("views") or 0).replace(",", ""))
    except ValueError:
        return 0


def select(items, today, seen=(), min_days=3, popular_n=15, upcoming_n=10):
    limit = today + timedelta(days=min_days)
    horizon = today + timedelta(days=45)
    nxt = months_ahead(today)
    deadline, upcoming, popular = [], [], []
    for key, it in items.items():
        if key in seen or it.get("source") not in ("gov24", "youthcenter"):
            continue
        typ = it.get("type")
        if typ == "기간" and it.get("end"):
            end = date.fromisoformat(it["end"])
            start = date.fromisoformat(it["start"]) if it.get("start") else None
            if limit <= end <= horizon and (start is None or start <= today):
                deadline.append(compact(it, pool="deadline", days_left=(end - today).days))
        elif typ == "불명":
            month = seasonal_start(it.get("period_raw"), today)
            if month in nxt:
                upcoming.append(compact(it, pool="upcoming", start_month=month, needs_check=True))
        elif typ in ("상시", "예산소진"):
            popular.append(compact(it, pool="popular", note="예산 소진 시 조기 마감" if typ == "예산소진" else ""))
    deadline.sort(key=lambda x: x["days_left"])
    upcoming.sort(key=lambda x: (x["start_month"] - today.month) % 12)
    popular.sort(key=lambda x: -views_of(x))
    return {"today": today.isoformat(), "deadline": deadline, "upcoming": upcoming[:upcoming_n], "popular": popular[:popular_n]}


def to_lines(cands):
    """Claude가 읽는 압축본. 한 줄에 한 건."""
    lines = [f"# 혜택 후보 (기준일 {cands['today']})",
             "# 형식: 묶음|키|지역|제목|대상|내용|기간|조회수  (deadline=마감 임박, upcoming=곧 시작·원문 확인 필요, popular=상시)"]
    for pool in ("deadline", "upcoming", "popular"):
        for c in cands[pool]:
            f = lambda s: re.sub(r"\s+", " ", str(s or "")).replace("|", "/")
            lines.append("|".join([pool, f"{c['source']}:{c['id']}", c["region"], f(c["title"]), f(c["target"])[:120],
                                   f(c["content"])[:200], f(c["period_raw"])[:60], str(c.get("views") or "")]))
    return "\n".join(lines) + "\n"
