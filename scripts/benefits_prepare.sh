#!/bin/bash
# 혜택 예약 작업의 1단계. data 브랜치 클론은 /tmp/dg, main 클론은 /tmp/app 에 있어야 한다.
# 출력 첫 줄: NAME <이름> (이어서 후보 목록) / ALREADY_DONE / SKIP
set -u
cd /tmp/dg || exit 1
N=$(TZ=Asia/Seoul date +%Y-%m-%d)
today() { python3 -c "import json;print(json.load(open('benefits/candidates.json'))['today'])" 2>/dev/null; }
if [ "$(today)" != "$N" ]; then
  echo "(후보가 오늘 것이 아님: 수집 요청 후 대기)" >&2
  gh api -X POST repos/datbull94/dg-briefing/actions/workflows/benefits-collect.yml/dispatches -f ref=main >/dev/null 2>&1 \
    || echo "(수집 요청 실패)" >&2
  for _ in $(seq 1 30); do sleep 20; git pull -q origin data 2>/dev/null; [ "$(today)" = "$N" ] && break; done
fi
if [ "$(today)" != "$N" ]; then echo "SKIP $N 후보가 10분 안에 오지 않음"; exit 0; fi
if [ -f "benefits/drafts/$N.json" ]; then echo "ALREADY_DONE $N"; exit 0; fi
echo "NAME $N"
cat benefits/candidates.txt
