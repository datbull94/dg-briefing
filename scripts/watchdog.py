"""회차 발행 여부를 확인하고, 빠졌으면 어느 단계에서 멈췄는지 관리자에게 알린다. 토큰 0.

사용: python scripts/watchdog.py --data-dir data
"""
import argparse
import os
import sys
from datetime import timedelta

sys.path.insert(0, os.path.dirname(__file__))
from common import notify_admin, now_kst, read_json  # noqa: E402


SCHEDULED = {"am": (8, 13), "pm": (18, 13)}  # 감시가 원래 돌아야 하는 시각(KST)


def slot_name(now):
    """감시할 회차 이름. WATCH_SLOT(예약 실행의 원래 회차)이 있으면 지연 실행에도 그 회차를 본다.
    없으면(수동 실행) 지금 시각으로 판단한다."""
    slot = os.environ.get("WATCH_SLOT", "").strip()
    if slot not in SCHEDULED:
        return f"{now:%Y-%m-%d}-{'am' if now.hour < 12 else 'pm'}"
    h, m = SCHEDULED[slot]
    day = now.date() if (now.hour, now.minute) >= (h, m) else now.date() - timedelta(days=1)
    return f"{day:%Y-%m-%d}-{slot}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    args = ap.parse_args()
    d = args.data_dir

    now = now_kst()
    name = slot_name(now)
    if os.path.exists(os.path.join(d, "briefings", f"{name}.json")):
        print(f"{name} 정상 발행됨")
        return 0

    latest = read_json(os.path.join(d, "inbox", "LATEST.json"), {})
    if latest.get("name") == name and latest.get("status") == "empty":
        print(f"{name} 새 기사 없음: 알림 생략")
        return 0
    if latest.get("name") == name and latest.get("status") == "failed":
        print(f"{name} 수집 실패는 이미 알림")
        return 0

    if not os.path.exists(os.path.join(d, "inbox", f"{name}.json")):
        why = ("수집본이 없습니다. GitHub 예약 실행이 크게 늦었거나 실패했습니다.\n"
               "Actions → 기사 수집 → Run workflow 로 수집한 뒤, Claude 예약 작업을 지금 실행하면 됩니다.")
    elif not os.path.exists(os.path.join(d, "drafts", f"{name}.json")):
        why = ("수집은 됐지만 Claude 초안이 없습니다. 예약 작업이 실행되지 않았거나(사용 한도 등) 중간에 실패했습니다.\n"
               "Claude 예약 작업 화면에서 실행 기록을 확인하거나 지금 실행하면 됩니다.")
    else:
        why = "초안은 있지만 발행되지 않았습니다. 검증 실패 알림이 따로 왔는지 확인하세요."
    msg = f"{name} 브리핑이 아직 발행되지 않았습니다.\n{why}"
    print(msg)
    notify_admin(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
