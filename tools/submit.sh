#!/bin/bash
# Claude 예약 작업의 마지막 단계: 초안 형식 확인 후 data 브랜치에 푸시.
# 사용: bash tools/submit.sh <이름>
set -eu
cd "$(dirname "$0")/.."
N="$1"
python3 - "$N" <<'EOF'
import json, sys
n = sys.argv[1]
d = json.load(open(f"drafts/{n}.json", encoding="utf-8"))
cats = {"행정·정치", "경제·산업", "부동산·개발", "교통", "사건·사고", "교육", "문화·생활"}
regs = {"대구", "경북", "대구·경북"}
errs = []
if not d.get("top") or len(d["top"]) > 5: errs.append("top 은 1~5건")
if len(d.get("briefs", [])) > 10: errs.append("briefs 는 최대 10건")
for i, x in enumerate(d.get("top", []) + d.get("briefs", []), 1):
    if x.get("category") not in cats: errs.append(f"{i}번 category 값 오류: {x.get('category')}")
    if x.get("region") not in regs: errs.append(f"{i}번 region 값 오류: {x.get('region')}")
if errs:
    print("고칠 것:", "; ".join(errs)); sys.exit(1)
print("형식 확인 완료")
EOF
git add drafts
git -c user.name="Claude" -c user.email="noreply@anthropic.com" commit -qm "초안: $N"
git push -q origin HEAD:data || { git pull --rebase -q origin data && git push -q origin HEAD:data; }
echo "푸시 완료: $N"
