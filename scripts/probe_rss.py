"""GitHub Actions(해외 서버)에서 대구경북 언론사 RSS 접근 가능 여부를 시험한다.

각 매체마다
  1) 홈페이지 접속 여부
  2) 홈페이지 <link rel="alternate" type="application/rss+xml"> 로 RSS 주소 자동 탐지
  3) 흔한 RSS 경로 추측 (/rss, /rss/allArticle.xml 등)
을 시험하고, 열리는 피드의 기사 수·최신 시각·설명(description) 유무를 표로 남긴다.
표준 라이브러리만 사용.
"""
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
TIMEOUT = 15

OUTLETS_DEFAULT = [
    ("매일신문", "https://www.imaeil.com"),
    ("영남일보", "https://www.yeongnam.com"),
    ("대구일보", "https://www.idaegu.com"),
    ("경북일보", "https://www.kyongbuk.co.kr"),
    ("대구신문", "https://www.idaegu.co.kr"),
    ("경북매일", "https://www.kbmaeil.com"),
    ("경북도민일보", "https://www.hidomin.com"),
    ("대구MBC", "https://dgmbc.com"),
]

COMMON_PATHS = [
    "/rss", "/rss/", "/rss.xml", "/rss/allArticle.xml", "/rss/S1N1.xml",
    "/rss/clickTop.xml", "/feed", "/rss/rss_news.php",
]

GOOGLE_NEWS = [
    ("구글뉴스: 대구", "https://news.google.com/rss/search?q=%EB%8C%80%EA%B5%AC&hl=ko&gl=KR&ceid=KR:ko"),
    ("구글뉴스: 경북", "https://news.google.com/rss/search?q=%EA%B2%BD%EB%B6%81&hl=ko&gl=KR&ceid=KR:ko"),
]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, r.read(2_000_000), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, b"", url
    except Exception as e:  # 타임아웃, DNS, 연결 거부 등
        return f"ERR {type(e).__name__}", b"", url


def decode(raw):
    m = re.search(rb'encoding=["\']([\w-]+)', raw[:200])
    for enc in ([m.group(1).decode()] if m else []) + ["utf-8", "euc-kr", "cp949"]:
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def parse_feed(raw):
    """RSS/Atom이면 (기사수, 최신시각, 설명있는비율, 예시제목) 반환, 아니면 None."""
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return None
    items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
    if not items:
        return None
    dates, with_desc = [], 0
    for it in items:
        d = it.findtext("pubDate") or it.findtext("{http://www.w3.org/2005/Atom}updated") or ""
        try:
            dates.append(parsedate_to_datetime(d))
        except Exception:
            pass
        desc = it.findtext("description") or it.findtext("{http://www.w3.org/2005/Atom}summary") or ""
        if len(re.sub(r"<[^>]+>", "", html.unescape(desc)).strip()) >= 30:
            with_desc += 1
    title = (items[0].findtext("title") or items[0].findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
    latest = max(dates).isoformat() if dates else "-"
    return len(items), latest, round(with_desc / len(items) * 100), title[:40]


def discover(home_html, base):
    links = []
    for tag in re.findall(r"<link[^>]+>", home_html, re.I):
        if re.search(r'type=["\']application/(rss|atom)\+xml', tag, re.I):
            m = re.search(r'href=["\']([^"\']+)', tag, re.I)
            if m:
                links.append(urllib.parse.urljoin(base, html.unescape(m.group(1))))
    for m in re.finditer(r'href=["\']([^"\']*rss[^"\']*)["\']', home_html, re.I):
        links.append(urllib.parse.urljoin(base, html.unescape(m.group(1))))
    seen, out = set(), []
    for u in links:
        if u not in seen and u.startswith("http"):
            seen.add(u)
            out.append(u)
    return out[:8]


def probe_outlet(name, home):
    result = {"name": name, "home": home, "home_status": None, "feeds": [], "tried": []}
    status, raw, _ = fetch(home)
    result["home_status"] = status
    candidates = discover(decode(raw), home) if raw else []
    candidates += [home + p for p in COMMON_PATHS if home + p not in candidates]
    for url in candidates:
        st, body, final = fetch(url)
        parsed = parse_feed(body) if body else None
        result["tried"].append({"url": url, "status": st, "feed": bool(parsed)})
        if parsed:
            n, latest, desc_pct, title = parsed
            result["feeds"].append({"url": final, "items": n, "latest": latest,
                                    "desc_pct": desc_pct, "sample": title})
        if len(result["feeds"]) >= 3:
            break
    # 피드 페이지가 RSS 목록(HTML)인 경우, 그 안의 링크도 한 단계 더 시험
    if not result["feeds"]:
        for t in result["tried"]:
            if t["status"] == 200 and "rss" in t["url"].lower():
                st, body, _ = fetch(t["url"])
                for u in discover(decode(body), t["url"])[:6]:
                    st2, body2, final2 = fetch(u)
                    parsed = parse_feed(body2) if body2 else None
                    result["tried"].append({"url": u, "status": st2, "feed": bool(parsed)})
                    if parsed:
                        n, latest, desc_pct, title = parsed
                        result["feeds"].append({"url": final2, "items": n, "latest": latest,
                                                "desc_pct": desc_pct, "sample": title})
                break
    return result


def main():
    raw = os.environ.get("OUTLETS", "").strip()
    outlets = [tuple(x.split("=", 1)) for x in raw.split(",") if "=" in x] if raw else OUTLETS_DEFAULT
    results = [probe_outlet(n.strip(), h.strip()) for n, h in outlets]
    for name, url in ([] if raw else GOOGLE_NEWS):
        st, body, _ = fetch(url)
        parsed = parse_feed(body) if body else None
        r = {"name": name, "home": url, "home_status": st, "feeds": [], "tried": []}
        if parsed:
            n, latest, desc_pct, title = parsed
            r["feeds"].append({"url": url, "items": n, "latest": latest, "desc_pct": desc_pct, "sample": title})
        results.append(r)

    lines = ["## RSS 접근 시험 결과 (GitHub Actions)", "",
             "| 매체 | 홈페이지 | RSS | 기사 수 | 최신 기사 | 설명 있음 | 피드 주소 |",
             "|---|---|---|---|---|---|---|"]
    ok = 0
    for r in results:
        if r["feeds"]:
            ok += 1
            f = r["feeds"][0]
            lines.append(f"| {r['name']} | {r['home_status']} | ✅ | {f['items']} | {f['latest'][:16]} | "
                         f"{f['desc_pct']}% | {f['url']} |")
        else:
            lines.append(f"| {r['name']} | {r['home_status']} | ❌ | - | - | - | 시도 {len(r['tried'])}개 |")
    lines += ["", f"**RSS 확보: {ok} / {len(results)}**"]
    report = "\n".join(lines)
    print(report)

    with open("probe_result.json", "w", encoding="utf-8") as fp:
        json.dump(results, fp, ensure_ascii=False, indent=2)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fp:
            fp.write(report + "\n")

    # 텔레그램 시크릿이 있으면 결과를 보내 본다 (없으면 건너뜀)
    token, chats = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_IDS")
    if token and chats and os.environ.get("PROBE_NOTIFY"):
        text = f"RSS 접근 시험: {ok}/{len(results)} 확보\n" + "\n".join(
            f"{'✅' if r['feeds'] else '❌'} {r['name']}" for r in results)
        for chat in [c.strip() for c in chats.split(",") if c.strip()]:
            data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
            st, body, _ = fetch_post(
                urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data))
            print(f"텔레그램 발송 {chat}: {st}")
    return 0


def fetch_post(req):
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, r.read(), ""
    except urllib.error.HTTPError as e:
        return e.code, e.read(), ""
    except Exception as e:
        return f"ERR {type(e).__name__}", b"", ""


if __name__ == "__main__":
    sys.exit(main())
