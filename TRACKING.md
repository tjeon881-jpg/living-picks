# 살림픽 전환 추적 — 무엇을 잴 수 있고, 무엇을 못 재나 (2026-12-17)

정적 GitHub Pages에는 서버가 없다. 그래서 퍼널의 모든 칸을 잴 수 없고, **못 재는 칸을 0으로 채우면 안 된다**.
판정 기준은 `RULES.md` §7-1 상태값(`measured` / `partial` / `unmeasurable` / `not_collected`)이다.

## 퍼널과 측정 상태

| 단계 | 무엇으로 재나 | 상태 | 비고 |
| --- | --- | --- | --- |
| 스레드 글 노출 | 플랫폼 인사이트(조회) | `partial` | 앱/웹에서 보이는 범위만. 스크린샷으로 기록 |
| 프로필 방문 | 스레드 프로필 통계 | `unmeasurable` (현재) | 유료/앱 전용일 수 있음. 확인되면 `measured`로 올린다 |
| 살림픽 방문 | URL의 `utm_source` | `partial` | **유입 출처만** 구분 가능. 총 방문자·순방문자는 서버 없이 불가 |
| 상품 버튼 클릭 | 방문자 브라우저의 `localStorage` | `partial` | 그 브라우저에서만 남는다. 중앙 집계 불가 |
| 쿠팡 인정 클릭·주문 | 쿠팡 파트너스 리포트 | `not_collected` | 대표님 폰 확인 몫. 확인 전 0 아님 |
| 실제 입금 | 파트너스 정산 | `not_collected` | 확정 전까지 미확인 |

## 링크 규칙

1. **프로필 링크 하나**를 쓴다: `https://tjeon881-jpg.github.io/living-picks/`
2. 게시 글 본문에는 링크를 넣지 않는다(스레드 규칙: 정보 글 링크 0개, 구매 글은 `link.coupang.com` 1개).
3. 유입 출처를 나눠야 하면 **프로필 링크에 파라미터**를 붙인다(허용값은 `guides.json` `tracking.utm.allow` 가 원본):
   `.../living-picks/?utm_source=threads&utm_medium=social&utm_campaign=winter-humidifier&utm_content=cta-B`
   - 단, 프로필 링크는 한 번에 하나만 걸 수 있으므로 **편별 캠페인 구분은 불가**하다. 편 구분은 `utm_content`(cta-A|cta-B|cta-C), 출처는 `utm_source`(threads|instagram)로 나눈다. 캠페인 값은 '기간·니치' 단위로만 쓴다.
4. 상품 카드 링크는 `items.json`의 `partner_link`만 쓴다(추측 금지). 링크가 없으면 카드를 열지 않는다.

## UTM 파라미터 가이드 (2026-12-23 보강)

| 파라미터 | 허용값 | 언제 바꾸나 |
| --- | --- | --- |
| `utm_source` | `threads`, `instagram` | 프로필 링크를 거는 채널 |
| `utm_medium` | `social` | 고정 |
| `utm_campaign` | `winter-humidifier` | 니치·기간 캠페인(현재: 겨울 가습기 1호) |
| `utm_content` | `cta-A`, `cta-B`, `cta-C` | 스레드·인스타 CTA 변형(`threads_muse_dispatch.py` `CTA_VARIANTS`) |

- 링크 6개(2 출처 × 3 CTA)는 `python3 ai-revenue/living-picks-site/build.py --utm-guide` 로 그대로 뽑는다.
- **클라이언트 기록**: `index.html` 하단의 `<!-- 유입 추적(UTM): 시작/끝 -->` 블록(build.py 가 `guides.json` 으로 다시 만듦)이
  주소의 UTM 4개를 **허용목록과 대조해 통과한 값만** `localStorage` (`livingpicks_utm_v1` — first/last) 에 남긴다.
  상품 카드(`rel~="sponsored"`) 클릭은 `livingpicks_clicks_v1` 에 최대 30건(시각·href·utm)만 남긴다.
  **외부 전송·쿠키·개인 식별 0** — 방문자 브라우저 밖으로 나가지 않는다.
- 허용목록 밖 값(`utm_source=evil` 등)은 버린다(저장 안 함). 페이지 개인정보 문구도 이 사실에 맞춰 갱신했다.
- `build.py --check` 는 이 블록이 `guides.json` `tracking.utm` 과 맞는지도 함께 검사한다.

## 하지 않는 것

- 방문자 수를 추정으로 채우기, 클릭 0을 '수요 없음'으로 단정하기, 구매자 개인 추적.
- 외부 분석 도구(GA 등) 추가 — 계정·정책 변경이 필요하므로 대표님 승인 사항.

> 쿠팡 파트너스 대가성 문구는 페이지 최상단에 고정한다: “이 페이지의 링크는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.” (삭제 금지)

## 언제 갱신하나

- `python3 scripts/threads_metrics.py`가 스레드 쪽 숫자를 `ai-revenue/threads-queue/metrics.json`에 남긴다.
- `python3 ai-revenue/scripts/weekly_monetization_gate.py`가 주간 집계·문턱 판정을 `ai-revenue/threads-queue/metrics-weekly.json`에 남긴다(실측 없으면 null).
- `python3 scripts/pipeline_status.py`가 이 표의 상태를 `pipeline/status/pipeline.json`에 반영하고, 허브 🛠 파이프라인 탭이 보여 준다.
