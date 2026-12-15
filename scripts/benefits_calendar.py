"""혜택 달력 카드(월간 달력 / 연간 12개월 띠)의 HTML을 만든다. 날짜는 수집본 기록에서만 가져온다."""
import calendar
import html
from datetime import date

e = html.escape
NUMS = "①②③④⑤⑥⑦⑧"

CAL_CSS = """
.cal{display:grid;grid-template-columns:repeat(7,1fr);margin-top:8px}
.cal .w{font-size:30px;font-weight:900;color:#1f6b4f;text-align:center;padding:12px 0}
.cal .w.su{color:#b4492a}
.cal .d{height:104px;border-top:2px solid #cfe0d6;font-size:34px;font-weight:700;text-align:center;padding-top:10px;position:relative;color:#35574a}
.cal .d.in{background:#cfe6da}
.cal .d.end{background:#1f6b4f;color:#fff;border-radius:14px;border-top-color:transparent}
.cal .d.end i{display:block;font-style:normal;font-size:30px;color:#f2c14e;line-height:1;letter-spacing:-2px;white-space:nowrap}
.cal .d.end i.n3,.cal .d.end i.n4{font-size:30px}.cal .d.end i.n5{font-size:25px}
.cal .d.today{outline:4px solid #f2c14e;outline-offset:-4px;border-radius:14px}
.leg{margin-top:26px}
.leg div{display:flex;gap:18px;align-items:baseline;padding:16px 0;border-top:2px solid #b9cfc3;font-size:34px;font-weight:700;line-height:1.35}
.leg b{color:#1f6b4f;font-size:38px;font-weight:900;flex:0 0 46px}
.leg em{display:block;font-style:normal;font-size:30px;font-weight:500;color:#4d6a5c;margin-top:4px}
.tl{margin-top:10px;position:relative;padding-bottom:30px}
.mh{display:grid;grid-template-columns:repeat(12,1fr);font-size:26px;font-weight:700;color:#4d6a5c;text-align:center;border-bottom:3px solid #b9cfc3;padding-bottom:10px}
.lane{position:relative;height:150px;border-bottom:2px solid #d4e3da}
.lane .nm{position:absolute;left:0;top:10px;font-size:32px;font-weight:700;line-height:1.2}
.lane .bar{position:absolute;top:70px;height:46px;background:#1f6b4f;border-radius:23px;color:#fff;font-size:26px;font-weight:700;line-height:46px;white-space:nowrap;overflow:hidden;text-align:center}
.lane .bar.always{background:repeating-linear-gradient(135deg,#9fc7b2 0 14px,#b9d6c6 14px 28px);color:#10261d}
.lane .bar.l{border-top-left-radius:0;border-bottom-left-radius:0}.lane .bar.r{border-top-right-radius:0;border-bottom-right-radius:0}
.grid{position:absolute;left:0;right:0;top:56px;bottom:0;display:grid;grid-template-columns:repeat(12,1fr);pointer-events:none}
.grid span{border-left:2px solid #d4e3da}
.now{position:absolute;top:56px;bottom:0;width:4px;background:#f2c14e;z-index:2}
.nowl{position:absolute;bottom:-44px;transform:translateX(-80%);white-space:nowrap;background:#f2c14e;color:#0f3d2e;font-size:24px;font-weight:900;padding:2px 14px;border-radius:20px;z-index:3}
.note{margin-top:22px;font-size:28px;color:#4d6a5c;line-height:1.5}
"""


def _d(s):
    try:
        y, m, d = (int(x) for x in str(s)[:10].split("-"))
        return date(y, m, d)
    except (ValueError, TypeError):
        return None


def _period(rec):
    return _d(rec.get("start")), _d(rec.get("end"))


def month_card(draft, items, today, page, month=None):
    """이번 달 달력: 신청 기간은 연한 색, 마감일은 진한 칸+번호. 기간이 달 밖으로 이어지면 ◀ ▶."""
    y, m = (month or (today.year, today.month))
    first, last = date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    ents = []
    for c in draft["cards"]:
        rec = items[c["key"]]
        s, en = _period(rec)
        if rec.get("type") == "기간" and en and first <= en <= last and (s is None or s <= last):
            ents.append((c, rec, s, en))
    if not ents:
        return None
    ends = {}
    for i, (_, _, _, en) in enumerate(ents, 1):
        if first <= en <= last:
            ends.setdefault(en, []).append(i)  # 같은 날 끝나는 항목은 번호를 모두 모은다
    cal = calendar.Calendar(firstweekday=6)
    cells = "".join(f"<div class='w{' su' if i == 0 else ''}'>{w}</div>" for i, w in enumerate("일월화수목금토"))
    for day in cal.itermonthdates(y, m):
        if day.month != m:
            cells += "<div class=d></div>"
            continue
        cls = "d"
        if any((s is None or s <= day) and day <= en for _, _, s, en in ents):
            cls += " in"
        inner = str(day.day)
        if day in ends:
            cls += " end"
            nums = "".join(NUMS[n - 1] for n in ends[day])
            inner = f"{day.day}<i class='n{min(len(ends[day]), 5)}'>{nums}</i>"
        if day == today:
            cls += " today"
        cells += f"<div class='{cls}'>{inner}</div>"
    leg = ""
    for i, (c, rec, s, en) in enumerate(ents, 1):
        left = "◀ " if s and s < first else ""
        right = " ▶" if en > last else ""
        rng = f"{left}{(s.month, s.day) if s else ''}"
        rng = (f"{left}{s.month}월 {s.day}일 ~ {en.month}월 {en.day}일{right}" if s else f"~ {en.month}월 {en.day}일{right}")
        if s and s.year < y:
            rng = f"{left}{s.year}년 {s.month}월 {s.day}일 ~ {en.month}월 {en.day}일{right}"
        leg += f"<div><b>{NUMS[i - 1]}</b><span>{e(c['title'])}<em>{rng} · {en.month}월 {en.day}일 마감</em></span></div>"
    body = (f"<div class=mid><span class=tag>{m}월 신청 달력</span><h2 style='margin-bottom:16px'>마감일을 달력에 표시했어요</h2>"
            f"<div class=cal>{cells}</div><div class=leg>{leg}</div></div>")
    return page(body, "● 진한 칸 = 마감일 · 연한 칸 = 신청 가능 기간 · 노란 테두리 = 오늘", f"{m}월")


def auto_card(draft, items, today, page):
    """마감월이 모두 같으면 그 달의 월간 달력, 여러 달이면 12개월 띠. 날짜 확정 항목이 없으면 None."""
    dated, always = [], []
    for c in draft["cards"]:
        rec = items[c["key"]]
        s, en = _period(rec)
        if rec.get("type") == "기간" and en and en >= today:
            dated.append({"name": c["title"], "start": s or en, "end": en})
        elif rec.get("type") in ("상시", "예산소진"):
            always.append({"name": c["title"], "always": True})
    if not dated:
        return None
    months = {(it["end"].year, it["end"].month) for it in dated}
    if len(months) == 1:
        return month_card(draft, items, today, page, month=next(iter(months)))
    return year_card((dated + always)[:6], today, page)


def year_card(entries, today, page, sample_note=""):
    """연간 12개월 띠: entries = [{'name','start','end','always'}]. 해를 벗어나면 ◀ ▶."""
    y = today.year
    y0, y1 = date(y, 1, 1), date(y, 12, 31)
    span = (y1 - y0).days + 1
    pct = lambda d: (d - y0).days / span * 100
    lanes = ""
    for it in entries:
        s, en = it.get("start"), it.get("end")
        l = ""
        if it.get("always"):
            lo, hi, cls, lab = 0, 100, "bar always", "상시 신청"
        else:
            cls = "bar"
            lo, hi = pct(max(s, y0)), pct(min(en, y1)) + 100 / span
            lab = f"{s.month}/{s.day} ~ {en.month}/{en.day}"
            if s < y0:
                cls += " l"; lab = "◀ " + lab
            if en > y1:
                cls += " r"; lab += " ▶"
        lanes += (f"<div class=lane><div class=nm>{e(it['name'])}</div>"
                  f"<div class='{cls}' style='left:{lo:.2f}%;width:{max(hi - lo, 13):.2f}%'>{e(lab)}</div></div>")
    mh = "".join(f"<span>{i}월</span>" for i in range(1, 13))
    nowx = pct(today) + 50 / span
    body = (f"<div class=mid><span class=tag>{y}년 연간 일정</span><h2 style='margin-bottom:16px'>한 해 혜택을<br>한 장으로</h2>"
            f"<div class=tl><div class=mh>{mh}</div>"
            f"<div class=grid>{'<span></span>' * 12}</div>"
            f"<div class=now style='left:{nowx:.2f}%'></div><div class=nowl style='left:{nowx:.2f}%'>오늘</div>{lanes}</div>"
            f"<div class=note>{e(sample_note)}</div></div>")
    return page(body, "막대 = 신청 기간 · ◀ ▶ = 기간이 해를 넘어 이어짐", f"{y}년")
