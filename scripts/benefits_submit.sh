#!/bin/bash
# 혜택 예약 작업의 마지막 단계: 초안 검사 후 data 브랜치에 올리고 카드 워크플로를 호출한다.
# 사용: bash /tmp/app/scripts/benefits_submit.sh <이름>
set -eu
N="$1"
cd /tmp/dg
python3 /tmp/app/scripts/benefits_check.py "benefits/drafts/$N.json" benefits/items.json "$N"
python3 - "$N" <<'EOF'
import json, sys
n = sys.argv[1]
d = json.load(open(f"benefits/drafts/{n}.json", encoding="utf-8"))
try: seen = set(json.load(open("benefits/seen.json", encoding="utf-8")))
except FileNotFoundError: seen = set()
seen.update(c["key"] for c in d["cards"])
json.dump(sorted(seen), open("benefits/seen.json", "w", encoding="utf-8"), ensure_ascii=False)
EOF
git add benefits/drafts benefits/seen.json
git -c user.name="Claude" -c user.email="noreply@anthropic.com" commit -qm "혜택 초안: $N"
git push -q origin HEAD:data || { git pull --rebase -q origin data && git push -q origin HEAD:data; }
gh api -X POST repos/datbull94/dg-briefing/actions/workflows/benefits-cards.yml/dispatches -f ref=main -f "inputs[name]=$N" >/dev/null
echo "푸시 완료, 카드 작업 호출: $N"
