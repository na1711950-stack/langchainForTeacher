# 3분 시연 영상 대본 — ClassBridge M3

- **0:00 ~ 0:30 | 사용자와 문제**:
  - *"학원은 상·중·하 반은 나누지만 개인별 오답과 학교별 시험범위·교과서 차이까지는 챙기기 어렵습니다. ClassBridge M3는 단일 강사 1인을 위한 맞춤형 숙제 에이전트입니다."*
  - `python scripts/web_demo.py` 실행 후 `http://127.0.0.1:8765` 화면(6단계 파이프라인 + 학생 상태 + 실행 장부) 보여주기
- **0:30 ~ 1:20 | 정상 작동 & 침묵**:
  - `01_mid_track_repeat_wrong` 자동 실행 → Deep Agents가 목차·이력 조회 → `AWAITING_APPROVAL` → 강사 **승인** 클릭 → `ASSIGNED` (카톡/메일/Drive는 초안만 저장)
  - `02_perfect_score_silent` / `04_active_homework_duplicate` → LLM 호출 없이 `SILENT`로 조용히 넘어가는 장면 강조
- **1:20 ~ 2:20 | 거절 · 정정 · 보류 중 핵심 장면**:
  - `05_high_track_reject_feedback` → 강사 **거절(취소 + 규칙 학습)** 클릭 → 이후 유사 알림 시 비중(`3:1`)·1문항으로 자동 반영
  - `12_feedback_hold_missing_question` → AI가 보류 사유와 선택지 작성(`HOLD`) → 강사가 선택지 클릭해 결정(`HOLD_RESOLVED`)
- **2:20 ~ 3:00 | 결과 & 추적**:
  - 오른쪽 **실행 장부**에 `ASSIGNED` / `SILENT` / `REJECTED` / `HOLD_RESOLVED`가 근거와 함께 모두 남는 화면으로 마무리
