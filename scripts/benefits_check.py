"""Claude가 쓴 혜택 카드 문안이 수집 원본의 값과 맞는지 검사한다 (코드).

규칙: 카드에 든 숫자(금액·날짜·인원·나이)는 원본 레코드에 같은 값으로 있어야 하고,
마감이 지난 공고는 막으며, 원문 설명을 20자 이상 그대로 옮기지 않는다.
"""
import re
import sys
from datetime import date

sys.path.insert(0, __import__("os").path.dirname(__file__))
from publish import copied_span  # noqa: E402

FIELDS = ("title", "target", "benefit", "period", "how", "caution")
MAXLEN = {"title": 40, "target": 100, "benefit": 130, "period": 70, "how": 80, "caution": 60}
NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?\s*(?:만\s*원|억\s*원|천\s*원|만|억|%|원|명|세|개월|일|월|년|회|가구|곳)?")
SOURCE_FIELDS = ("title", "summary", "target", "content", "how", "period_raw", "agency")


def norm(s):
    return re.sub(r"[\s,]", "", s or "")


DATE_RE = re.compile(r"(20\d{2})\D{1,3}(\d{1,2})\D{1,3}(\d{1,2})")


def record_text(rec):
    """원본 글자 + 날짜를 '12월', '31일', '2026년' 꼴로도 풀어 둔다 (카드는 한글 표기로 쓰므로)."""
    raw = " ".join(str(rec.get(k) or "") for k in SOURCE_FIELDS) + " " + str(rec.get("start") or "") + " " + str(rec.get("end") or "")
    extra = " ".join(f"{y}년 {int(m)}월 {int(d)}일 {int(m)}월 {int(d)}일" for y, m, d in DATE_RE.findall(raw))
    return norm(raw + " " + extra)


def validate(draft, items, today):
    errs = []
    if not str(draft.get("headline", "")).strip():
        errs.append("headline 없음")
    cards = draft.get("cards") or []
    if not 1 <= len(cards) <= 3:
        errs.append(f"카드 수 {len(cards)} (1~3)")
    for i, c in enumerate(cards, 1):
        rec = items.get(c.get("key"))
        if not rec:
            errs.append(f"카드 {i}: 없는 키 {c.get('key')}")
            continue
        for f in FIELDS:
            v = str(c.get(f, "") or "")
            if f != "caution" and not v.strip():
                errs.append(f"카드 {i}: {f} 비어 있음")
            if len(v) > MAXLEN[f]:
                errs.append(f"카드 {i}: {f} {len(v)}자 (최대 {MAXLEN[f]})")
        if rec.get("type") == "마감" or (rec.get("end") and date.fromisoformat(rec["end"]) < today):
            errs.append(f"카드 {i}: 이미 마감된 공고 ({rec.get('end') or rec.get('type')})")
        base = record_text(rec)
        text = " ".join(str(c.get(f, "") or "") for f in FIELDS)
        for m in NUM_RE.finditer(text):
            tok = norm(m.group(0))
            digits = re.match(r"[\d.]+", tok).group(0)
            if (len(digits) >= 2 or tok != digits) and tok not in base:
                errs.append(f"카드 {i}: 원본에 없는 값 '{m.group(0).strip()}'")
        span = copied_span(" ".join(str(c.get(f, "") or "") for f in ("target", "benefit", "how")),
                           [rec.get("target", ""), rec.get("content", ""), rec.get("how", ""), rec.get("summary", "")])
        if span:
            errs.append(f"카드 {i}: 원문 설명을 그대로 옮김 '{span}'")
    return errs


if __name__ == "__main__":
    # 사용: python scripts/benefits_check.py <draft.json> <items.json>
    import json
    draft = json.load(open(sys.argv[1], encoding="utf-8"))
    items = json.load(open(sys.argv[2], encoding="utf-8"))
    errs = validate(draft, items, date.today() if len(sys.argv) < 4 else date.fromisoformat(sys.argv[3]))
    if errs:
        print("고칠 것:", "; ".join(errs))
        sys.exit(1)
    print("형식·원본 값 검사 통과")
