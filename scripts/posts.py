"""인스타 게시물별 원문 링크 기록 (사이트의 '게시물 원문' 칸에 쓰인다).

인스타그램은 캡션·댓글의 링크를 누를 수 없어서, 카드마다 같은 번호로 원문 링크를 사이트에 모아 둔다.
data 브랜치 posts/<id>.json 과 posts/index.json(최근 120개)에 저장한다. 커밋은 각 워크플로가 한다.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from common import now_kst, read_json, write_json  # noqa: E402

LABELS = {"briefing-am": "아침 뉴스", "briefing-pm": "저녁 뉴스", "benefits": "혜택", "top5": "이번 주 TOP5",
          "traffic": "교통", "deadline": "마감 혜택", "weekend": "주말 행사", "housing": "청약"}


def record(data_dir, post_id, kind, title, items):
    """items: [{"title": ..., "links": [{"label": ..., "url": ...}]}] — 카드 번호 순서 그대로."""
    try:
        pdir = os.path.join(data_dir, "posts")
        os.makedirs(pdir, exist_ok=True)
        clean = [{"title": it.get("title", ""),
                  "links": [l for l in it.get("links", []) if str(l.get("url", "")).startswith(("http://", "https://"))][:4]}
                 for it in items]
        post = {"id": post_id, "kind": kind, "label": LABELS.get(kind, kind), "title": title,
                "date": now_kst().date().isoformat(), "createdAt": now_kst().isoformat(), "items": clean}
        write_json(os.path.join(pdir, f"{post_id}.json"), post)
        index = [p for p in read_json(os.path.join(pdir, "index.json"), []) if p.get("id") != post_id]
        index.insert(0, {k: post[k] for k in ("id", "kind", "label", "title", "date")} | {"file": f"{post_id}.json"})
        write_json(os.path.join(pdir, "index.json"), index[:120])
        print(f"게시물 원문 기록: {post_id} ({len(clean)}개)")
    except Exception as err:  # 기록 실패가 카드 발송을 막지 않게 한다
        print(f"게시물 원문 기록 실패: {type(err).__name__}: {err}")


def rebuild_index(pdir):
    """posts/*.json 파일들로 index.json을 다시 만든다 (동시에 저장하다 부딪혀도 안전하게)."""
    import glob
    import json
    posts = []
    for f in glob.glob(os.path.join(pdir, "*.json")):
        if os.path.basename(f) == "index.json":
            continue
        try:
            p = json.load(open(f, encoding="utf-8"))
            posts.append(p)
        except Exception:
            continue
    posts.sort(key=lambda p: p.get("createdAt", ""), reverse=True)
    index = [{k: p.get(k) for k in ("id", "kind", "label", "title", "date")} | {"file": f"{p['id']}.json"} for p in posts[:120]]
    write_json(os.path.join(pdir, "index.json"), index)
    print(f"게시물 목록 다시 만듦: {len(index)}개")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--rebuild":
        rebuild_index(sys.argv[2])
