"""수집기와 발송기가 함께 쓰는 도구. 표준 라이브러리만 사용."""
import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
CATEGORIES = ["행정·정치", "경제·산업", "부동산·개발", "교통", "사건·사고", "교육", "문화·생활"]
REGIONS = ["대구", "경북", "대구·경북"]


def now_kst():
    return datetime.now(KST).replace(microsecond=0)


def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read(40_000_000)


def clean_text(s):
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as fp:
            return json.load(fp)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path, obj, compact=False):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fp:
        if compact:
            json.dump(obj, fp, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(obj, fp, ensure_ascii=False, indent=2)
        fp.write("\n")


def chat_ids():
    return [c.strip() for c in os.environ.get("TELEGRAM_CHAT_IDS", "").split(",") if c.strip()]


def admin_chat_id():
    admin = os.environ.get("TELEGRAM_ADMIN_ID", "").strip()
    if admin:
        return admin
    ids = chat_ids()
    return ids[0] if ids else None


def telegram_send(chat_id, text, parse_html=False):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token or not chat_id:
        print("텔레그램 설정 없음: 발송 건너뜀")
        return False
    # HTML 모드는 태그가 잘리지 않게 자르지 않는다 (텔레그램 한도는 태그를 뺀 글자 수 기준).
    data = {"chat_id": chat_id, "text": text if parse_html else text[:4096], "disable_web_page_preview": "true"}
    if parse_html:
        data["parse_mode"] = "HTML"
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
                                 data=urllib.parse.urlencode(data).encode())
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = json.loads(r.read() or b"{}")
            mid = (body.get("result") or {}).get("message_id")
            print(f"텔레그램 발송 결과: {r.status} (받는 곳 {str(chat_id)[:5]}…, 메시지 번호 {mid})")
            return r.status == 200
    except urllib.error.HTTPError as e:
        print(f"텔레그램 발송 실패: {e.code} {e.read()[:300]!r}")
        return False


def notify_admin(text):
    """수집 실패, 검증 실패 같은 운영 알림은 관리자(본인)에게만 보낸다."""
    return telegram_send(admin_chat_id(), "⚠️ 오늘의 대구경북\n" + text)
