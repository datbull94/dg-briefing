"""브리핑을 메일로 보낸다 (Gmail SMTP, 앱 비밀번호). 표준 라이브러리만 사용, 토큰 0.

필요한 환경 변수 (GitHub 시크릿):
  GMAIL_USER          보내는 Gmail 주소
  GMAIL_APP_PASSWORD  Gmail 앱 비밀번호 (16자리, 일반 비밀번호 아님)
  EMAIL_TO            받는 주소. 여러 개면 쉼표로 구분. 받는 사람끼리 서로 주소가 보이지 않게 숨은 참조로 보낸다.
하나라도 없으면 메일은 건너뛴다.

시험: python scripts/mailer.py --test <브리핑 json 경로>
"""
import argparse
import html
import os
import smtplib
import sys
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr

sys.path.insert(0, os.path.dirname(__file__))
from common import read_json  # noqa: E402

WEEKDAY = "월화수목금토일"
ACCENT = "#b4442e"


def recipients():
    return [x.strip() for x in os.environ.get("EMAIL_TO", "").split(",") if x.strip()]


def build(b, site=""):
    e = html.escape
    d = datetime.strptime(b["date"], "%Y-%m-%d")
    slot = "오전" if b["slot"] == "am" else "오후"
    when = f"{d.month}월 {d.day}일({WEEKDAY[d.weekday()]}) {slot}"
    subject = f"[대구경북 브리핑] {when} · {b['headline']}"[:120]

    def link(url, text, style=""):
        return f'<a href="{e(url, quote=True)}" style="color:{ACCENT};text-decoration:none;{style}">{e(text)}</a>'

    cards = []
    for i, t in enumerate(b["top"], 1):
        srcs = " · ".join(link(s["url"], s["press"]) for s in t["sources"][:4])
        summary = f'<p style="margin:6px 0 8px;font-size:15px;line-height:1.6;color:#333;">{e(t["summary"])}</p>' if t.get("summary") else ""
        cards.append(f"""
<tr><td style="padding:14px 16px;border:1px solid #e4e0d6;border-radius:12px;background:#fff;">
  <div style="font-size:12px;color:{ACCENT};font-weight:700;">{i}. {e(t['category'])} · {e(t['region'])}</div>
  <div style="font-size:17px;font-weight:700;line-height:1.45;margin-top:4px;color:#1d1f22;">{e(t['title'])}</div>
  {summary}
  <div style="font-size:13px;color:#6b6f76;">원문: {srcs}</div>
</td></tr><tr><td style="height:10px;"></td></tr>""")

    national = []
    for g in b.get("national", []):
        if not g.get("items"):
            continue
        items = "".join(
            f'<li style="margin:3px 0;font-size:14px;line-height:1.5;">{link(x["url"], x["title"], "color:#1d1f22;")}'
            f' <span style="color:#9a9ea6;font-size:12px;">{e(x["press"])}</span></li>' for x in g["items"])
        national.append(f'<div style="margin-top:10px;font-size:12px;font-weight:700;color:{ACCENT};">{e(g["topic"])}</div>'
                        f'<ul style="margin:2px 0 0;padding-left:18px;">{items}</ul>')

    more = len(b.get("all", [])) + len(b.get("briefs", []))
    site_btn = (f'<a href="{e(site, quote=True)}" style="display:inline-block;padding:10px 18px;border-radius:10px;'
                f'background:{ACCENT};color:#fff;text-decoration:none;font-weight:700;">대구·경북 기사 {more}건 더 보기</a>'
                if site else f'<span style="color:#6b6f76;">대구·경북 기사 {more}건은 사이트에서 볼 수 있습니다.</span>')

    body = f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;background:#f6f4ef;font-family:-apple-system,'Apple SD Gothic Neo','Malgun Gothic',sans-serif;color:#1d1f22;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f6f4ef;"><tr><td align="center" style="padding:20px 12px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;">
<tr><td style="padding-bottom:4px;font-size:13px;font-weight:700;color:{ACCENT};letter-spacing:1px;">대구경북 브리핑</td></tr>
<tr><td style="font-size:22px;font-weight:800;padding-bottom:6px;">{e(when)}</td></tr>
<tr><td style="font-size:16px;font-weight:700;padding-bottom:16px;line-height:1.5;">{e(b['headline'])}</td></tr>
<tr><td style="font-size:13px;font-weight:700;color:#6b6f76;padding-bottom:8px;">대구·경북 주요 기사</td></tr>
{''.join(cards)}
{f'<tr><td style="padding:6px 16px 14px;border:1px solid #e4e0d6;border-radius:12px;background:#fff;"><div style="font-size:13px;font-weight:700;color:#6b6f76;padding-top:8px;">전국 분야별 주요 뉴스</div>{"".join(national)}</td></tr><tr><td style="height:14px;"></td></tr>' if national else ''}
<tr><td align="center" style="padding:6px 0 18px;">{site_btn}</td></tr>
<tr><td style="font-size:12px;color:#9a9ea6;line-height:1.7;border-top:1px solid #e4e0d6;padding-top:12px;">
요약은 AI가 기사 제목과 소개글을 바탕으로 작성했으며 틀릴 수 있습니다. 중요한 내용은 원문을 확인하세요.<br>
기사 저작권은 각 언론사에 있습니다. 개인 열람용입니다.</td></tr>
</table></td></tr></table></body></html>"""

    lines = [f"대구경북 브리핑 · {when}", b["headline"], ""]
    for i, t in enumerate(b["top"], 1):
        lines += [f"{i}. {t['title']} [{t['category']}·{t['region']}]"]
        if t.get("summary"):
            lines.append(t["summary"])
        lines += [f"- {s['press']}: {s['url']}" for s in t["sources"][:4]] + [""]
    for g in b.get("national", []):
        if g.get("items"):
            lines.append(f"[전국 {g['topic']}] " + g["items"][0]["title"])
    if site:
        lines += ["", f"대구·경북 기사 {more}건 더 보기: {site}"]
    return subject, body, "\n".join(lines)


def send(b, site="", subject_prefix=""):
    user, pw, to = os.environ.get("GMAIL_USER", "").strip(), os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", ""), recipients()
    if not (user and pw and to):
        print("메일 설정 없음: 메일 발송 건너뜀")
        return None
    subject, body, text = build(b, site)
    msg = EmailMessage()
    msg["Subject"] = subject_prefix + subject
    msg["From"] = formataddr(("대구경북 브리핑", user))
    msg["To"] = formataddr(("대구경북 브리핑 받는 분", user))
    msg["Bcc"] = ", ".join(to)
    msg.set_content(text)
    msg.add_alternative(body, subtype="html")
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
            s.login(user, pw)
            s.send_message(msg)
        print(f"메일 발송 완료: {len(to)}명")
        return True
    except Exception as ex:  # 메일 실패가 텔레그램·발행을 막지 않게 한다
        print(f"메일 발송 실패: {type(ex).__name__}: {str(ex)[:200]}")
        return False


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", required=True, help="보낼 브리핑 json 경로")
    ap.add_argument("--preview", help="보내지 않고 이 경로에 HTML만 저장")
    a = ap.parse_args()
    b = read_json(a.test)
    site = os.environ.get("SITE_URL", "").strip()
    if a.preview:
        subj, body, text = build(b, site)
        open(a.preview, "w", encoding="utf-8").write(body)
        print(subj)
        sys.exit(0)
    ok = send(b, site, subject_prefix="[시험] ")
    sys.exit(0 if ok else 1)
