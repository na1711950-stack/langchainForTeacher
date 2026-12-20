# Personal Agent Harness Blueprint (재사용 가능한 퍼스널 에이전트 하네스)

비슷한 퍼스널 AI 에이전트(업무·학습·생활 자동화) 프로젝트를 시작할 때 그대로 복제해 **도메인 데이터와 규칙만 갈아끼워 쓰는 6단계 하네스**입니다.

---

## 1. 하네스 6단계 코어 구조

1. **수집 (`events/*.json` / 웹훅)**: 로컬 이벤트 재생 또는 외부 채널(카톡·메일·Drive·캘린더) 입력을 공통 이벤트 스키마(`event_id`, `type`, `payload`)로 정규화
2. **장부 (`HomeworkStateStore` 패턴)**: `students_state.json`(대상 상태) + `processed_events.json`(중복/범위/고정값) + `execution_ledger.json`(감사 로그)
3. **사전 차단 (`prefilter_alert`)**: 중복 `event_id`, 무변화(`UNCHANGED_PERFORMANCE_PROFILE`), 진행 중 작업(`ACTIVE_HOMEWORK_EXISTS`)은 **LLM 호출 없이 `SILENT`**
4. **LLM 판단 (`deepagents.create_deep_agent`)**: 읽기 전용 도구(`@tool`)로 원문·이력을 먼저 조회한 뒤, 판단 또는 `HOLD`(AI 보류 사유 + 선택지) 생성
5. **서버 검증 (`validate_assignment_proposal`)**: 읽기 도구 선행·범위·비중·규칙 준수를 결정론적 코드로 재검증 (실패 시 `HOLD`)
6. **알림 & HITL (`interrupt_on` + `dispatch_external_message` + `build_teacher_briefing`)**:
   - 외부 영향 행동은 `approve` / `edit` / `reject`(`learned_rules` 학습) 후에만 실행
   - 카톡·메일·Drive는 `drafts/` 초안 전용, `explicit_user_command=True`일 때만 발송

---

## 2. 새 프로젝트에 적용할 때 교체할 3가지

| 교체 대상 | 현재 파일 (중3 수학 예시) | 새 프로젝트에서 바꿀 내용 |
| :--- | :--- | :--- |
| **기준 데이터** | `data/academy/m3_curriculum_2026.json`, `m3_question_bank.json` | 새 도메인의 기준 목차·규정·카탈로그 JSON |
| **정책 · 대상 프로필** | `data/academy/m3_teacher_policy.json`, `m3_students.json` | 승인권자 정책(임계치·비중) 및 사용자 프로필 |
| **읽기/쓰기 도구** | `src/classpulse/homework_agent.py` 내 `@tool` 4종 | 새 도메인 조회 도구(읽기 전용) + HITL 게이트 쓰기 도구 |

---

## 3. 기본 탑재된 품질 · 시연 · 보안 하네스

- **회귀 · 역량 평가 (`scripts/eval_m3_agent.py`)**: `pass@k` & `pass^k` 측정 (오프라인 모의 모델 + `--model` 실 LLM 교차 검증)
- **3분 시연 웹 대시보드 (`scripts/web_demo.py`)**: 6단계 파이프라인 시각화 + 3초 자동 감시 + 깜박임 자동 승인 + 실시간 실행 장부
- **제출/배포 전 보안 검사 (`scripts/check_submission_clean.py`)**: 코드·출력물 내 API 키/토큰 누출 0건 자동 검증
