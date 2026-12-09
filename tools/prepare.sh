#!/bin/bash
# Claude 예약 작업의 1단계. data 브랜치 클론 안에서 실행한다.
# 이번 회차 수집본이 없으면 수집을 요청하고 최대 10분 기다린다.
# 출력 첫 줄: NAME <이름> (이어서 후보 목록) / ALREADY_DONE / SKIP
set -u
cd "$(dirname "$0")/.."
H=$(TZ=Asia/Seoul date +%H)
E=$(TZ=Asia/Seoul date +%Y-%m-%d)-$([ "$((10#$H))" -lt 12 ] && echo am || echo pm)
latest() { python3 -c "import json;d=json.load(open('inbox/LATEST.json'));print(d['$1'])" 2>/dev/null; }

if [ "$(latest name)" != "$E" ]; then
  echo "($E 수집본 없음: 수집 요청 후 대기)" >&2
  gh api -X POST repos/datbull94/dg-briefing/actions/workflows/collect.yml/dispatches -f ref=main >/dev/null 2>&1 \
    || echo "(수집 요청 실패: 예약 수집을 기다림)" >&2
  for _ in $(seq 1 30); do
    sleep 20
    git pull -q origin data 2>/dev/null
    [ "$(latest name)" = "$E" ] && break
  done
fi

if [ "$(latest name)" != "$E" ]; then echo "SKIP $E 수집본이 10분 안에 오지 않음"; exit 0; fi
if [ "$(latest status)" != "ok" ]; then echo "SKIP $E 상태=$(latest status)"; exit 0; fi
if [ -f "drafts/$E.json" ]; then echo "ALREADY_DONE $E"; exit 0; fi
echo "NAME $E"
cat "inbox/$E.txt"
