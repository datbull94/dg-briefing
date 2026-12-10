#!/bin/bash
# Claude 예약 작업의 마지막 단계: 초안 형식 확인 후 data 브랜치에 푸시.
# 사용: bash tools/submit.sh <이름>
set -eu
cd "$(dirname "$0")/.."
N="$1"
python3 - "$N" <<'EOF'
import json, re, sys
n = sys.argv[1]
d = json.load(open(f"drafts/{n}.json", encoding="utf-8"))
inbox = json.load(open(f"inbox/{n}.json", encoding="utf-8"))
ks = {c["k"]: c for c in inbox["clusters"]}
cats = {"행정·정치", "경제·산업", "부동산·개발", "교통", "사건·사고", "교육", "문화·생활"}
regs = {"대구", "경북", "대구·경북"}

def copied_span(summary, sources, n=20):
    # 서버(scripts/publish.py)와 같은 기준: 공백 빼고 20자 이상 원문 설명과 같으면 거부
    s = re.sub(r"\s+", "", summary)
    for src in sources:
        src = re.sub(r"\s+", "", src)
        for i in range(0, max(0, len(s) - n + 1)):
            if s[i:i + n] in src:
                return s[i:i + n]
    return None

errs = []
if not str(d.get("headline", "")).strip(): errs.append("headline 없음")
if not d.get("top") or len(d["top"]) > 5: errs.append("top 은 1~5건")
if len(d.get("briefs", [])) > 10: errs.append("briefs 는 최대 10건")
for i, x in enumerate(d.get("top", []) + d.get("briefs", []), 1):
    if x.get("category") not in cats: errs.append(f"{i}번 category 값 오류: {x.get('category')}")
    if x.get("region") not in regs: errs.append(f"{i}번 region 값 오류: {x.get('region')}")
for i, t in enumerate(d.get("top", []), 1):
    k = t.get("k"); k = k if isinstance(k, list) else [k]
    if not k or any(x not in ks for x in k): errs.append(f"주요 {i}: 없는 번호 {k}")
    if not str(t.get("title", "")).strip(): errs.append(f"주요 {i}: 제목 없음")
    summ = str(t.get("summary", ""))
    if len(summ) > 220: errs.append(f"주요 {i}: 요약 {len(summ)}자 (최대 220)")
    span = copied_span(summ, [a["desc"] for x in k if x in ks for a in ks[x]["articles"]])
    if span: errs.append(f"주요 {i}: 원문 설명과 20자 이상 같음 '{span}' → summary 를 다른 표현으로 다시 쓸 것")
if errs:
    print("고칠 것:", "; ".join(errs)); sys.exit(1)
print("형식·원문 겹침 확인 완료")
EOF
git add drafts
git -c user.name="Claude" -c user.email="noreply@anthropic.com" commit -qm "초안: $N"
git push -q origin HEAD:data || { git pull --rebase -q origin data && git push -q origin HEAD:data; }
echo "푸시 완료: $N"
