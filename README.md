# 대구경북 뉴스 브리핑

대구·경북 기사를 하루 두 번 모아 요약하고, 웹사이트와 텔레그램으로 전달합니다.

## 동작 순서

| 시각 (KST) | 하는 일 | 실행 위치 | AI 사용량 |
|---|---|---|---|
| 06:47 / 16:47 | RSS 수집 → 기간·지역 필터 → 같은 사건 묶기 → `inbox/` 커밋 | GitHub Actions (`collect.yml`) | 없음 |
| 07:25 / 17:25 | `inbox/*.txt` 만 읽고 분류·요약 → `drafts/` 커밋 | Claude 예약 작업 | 있음 (이 단계만) |
| 초안 푸시 직후 | 검증 → 링크 채워 `briefings/` 생성 → `index.json` 갱신 → 텔레그램 발송 | GitHub Actions (`publish.yml`, data 브랜치) | 없음 |
| 접속할 때 | data 브랜치의 JSON을 읽어 표시 | Netlify (`index.html`) | 없음 |

Claude에게는 URL 없이 묶음 번호만 넘기고, 링크와 매체 정보는 발행 단계에서 채웁니다. 이렇게 하면 읽고 쓰는 양이 크게 줄어듭니다.

## 브랜치

- `main`: 사이트(`index.html`, `netlify.toml`), 수집·발행 스크립트, 설정. Netlify가 배포합니다.
- `data`: `inbox/`(수집 결과), `drafts/`(Claude 초안), `briefings/`(최종 브리핑), 발행 워크플로. 배포 대상이 아닙니다.

## 설정 값

저장소 Settings → Secrets and variables → Actions

| 종류 | 이름 | 내용 |
|---|---|---|
| Secret | `TELEGRAM_BOT_TOKEN` | BotFather가 준 봇 토큰 |
| Secret | `TELEGRAM_CHAT_IDS` | 받을 곳. 여러 곳이면 쉼표로 구분 (예: `123456789,-1001234567890`) |
| Secret | `TELEGRAM_ADMIN_ID` | (선택) 수집 실패·검증 실패 알림을 받을 본인 chat_id. 없으면 `TELEGRAM_CHAT_IDS`의 첫 번째 |
| Variable | `SITE_URL` | (선택) Netlify 주소. 넣으면 텔레그램 메시지에 "전체 보기" 링크가 붙음 |

## 매체 바꾸기

`config/feeds.json`의 `feeds`를 고칩니다. `press`가 `null`이면 구글 뉴스 검색 피드로 취급해 제목 끝의 매체명을 떼어 냅니다.
지역 키워드, 제외할 제목 패턴(포토·부고·사설 등), 최대 묶음 수도 같은 파일에 있습니다.

## 운영 규칙

- 정상 피드가 3개 미만이면 수집 실패로 보고 관리자에게만 알립니다.
- 피드는 정상인데 기사가 없으면 그 회차는 건너뜁니다.
- 기사가 1건이라도 있으면 발행합니다. `[단독]`, `[특종]`, `[속보]`는 앞에 둡니다.
- 대상 기간은 직전 회차가 끝난 시각부터이며 최대 24시간입니다.
- 요약에 원문 소개글이 20자 이상 그대로 들어가면 발행하지 않고 관리자에게 알립니다.
- 이미 발행한 회차의 초안을 고쳐 다시 푸시하면 브리핑만 갱신하고 텔레그램은 다시 보내지 않습니다.

## 수동 실행

- 수집: Actions → 기사 수집 → Run workflow (회차 선택 가능)
- 다시 발행: data 브랜치의 Actions → 브리핑 발행 → Run workflow (초안 경로 입력)
