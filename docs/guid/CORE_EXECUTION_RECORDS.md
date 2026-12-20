# 핵심 실행 기록 7건 (행동 · 침묵 · 보류 · 승인 거절 · 정정 사례)

> 원본 실행 로그: `outputs/m3_homework/SUMMARY.md`, `outputs/m3_homework/runs/*.json`, `outputs/m3_homework/execution_ledger.json`

| # | 유형 | Run ID | 입력 이벤트 | 최종 판정 | LLM 호출 | 참조 근거 & 사유 |
| :-: | :--- | :--- | :--- | :--- | :---: | :--- |
| 1 | **행동 (정상 승인)** | `M3-EVT-M3-01-MID-REPEAT` | `01_mid_track_repeat_wrong.json` (중반 서연, `M3-U3` 60점, 오답 2문항) | **`ASSIGNED`** (`APPROVED_NO_EXTERNAL_SEND`) | `True` | `read_m3_2026_curriculum` + `read_student_profile_and_history` 조회 → 반복 오답 2회 감지, 설명 방식 전환(`단계별 힌트`→`유사 예제`) 후 강사 승인(`approve`)으로 숙제 부여 (카톡·메일·Drive는 초안만 저장) |
| 2 | **침묵 (만점)** | `M3-EVT-M3-02-PERFECT-SILENT` | `02_perfect_score_silent.json` (상반 민재, `M3-U1` 100점, 오답 0개) | **`SILENT`** | `False` | `prefilter_alert()`에서 `NO_WRONG_ANSWERS` 판정 → LLM 호출 없이 무개입 종료 |
| 3 | **침묵 (1회 단순 실수)** | `M3-EVT-M3-03-CARELESS-SILENT` | `03_single_careless_mistake.json` (상반 민재, `M3-U1` 95점, 첫 1회 오답) | **`SILENT`** | `True` | Deep Agents가 `accuracy=0.95`, `wrong_streak=0` 확인 후 `SINGLE_CARELESS_ERROR` 판정 → 숙제 출제 없이 침묵 |
| 4 | **침묵 (중복 숙제 진행 중)** | `M3-EVT-M3-04-ACTIVE-DUP` | `04_active_homework_duplicate.json` (하반 도윤, `M3-U2` 이미 `PENDING`) | **`SILENT`** | `False` | `prefilter_alert()`에서 `ACTIVE_HOMEWORK_EXISTS` 감지 → LLM 호출 없이 중복 출제 차단 |
| 5 | **승인 거절 + 학습** | `M3-EVT-M3-05-HIGH-REJECT` | `05_high_track_reject_feedback.json` (상반 민재, `M3-U4` 65점) | **`REJECTED`** | `True` | 강사가 *"내신 직전 객관식/단답형 비중(3:1), 1문항만"* 사유로 거절 → `learned_rules` 저장 → 후속 이벤트(`05B`)부터 1문항·`3:1` 비중 자동 반영 |
| 6 | **정정 후 승인** | `M3-EVT-M3-06-LOW-PREREQ` | `06_low_track_prerequisite.json` (하반 도윤, `M3-U3` 45점) | **`ASSIGNED_EDITED`** | `True` | 강사가 `edit`로 문항 수를 1문항으로 축소·제목 정정 후 부여 완료 |
| 7 | **보류 + 사용자 결정** | `M3-EVT-M3-12-HOLD-MISSING-Q` | `12_feedback_hold_missing_question.json` (*"선생님 이거 너무 어려워요"*, 문항번호 없음) | **`HOLD`** → **`HOLD_RESOLVED`** | `True` | 대상 문항 미지정(`MISSING_TARGET_PROBLEM`)으로 AI가 보류 사유·선택지 작성 → 강사가 *"학생에게 대상 문항 번호 재확인 요청"* 선택 |
