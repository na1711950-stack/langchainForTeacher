# 2026 LangChain Personal Agent Hackathon — 5대 필수 요건 구현 매핑

> **작품명**: ClassBridge M3 (중3 상·중·하 반 보완 맞춤형 숙제 퍼스널 에이전트)  
> **운영 형태**: 단일 담임 강사 1인 승인·결정 구조 (`TCH-DEMO-01`)

---

## 1. 입력 (Input)
- **요건**: 파일 도착, 일정 변경, 예약 시각 등 이벤트를 하나 이상 받음 (실시간 연동과 로컬 이벤트 재생 동등 인정)
- **구현**:
  - 로컬 이벤트 재생 큐: `events/m3_homework/*.json` (채점·오답 알림 `grading_alert`, 카카오톡 학생 난이도 피드백 `student_feedback_submitted`, 학교별 시험범위 변경 `exam_scope_updated`)
  - 자동 감시(3초 폴링) 및 CLI 재생: `scripts/web_demo.py`, `scripts/replay_m3_homework.py`

## 2. 판단 (Judgment)
- **요건**: 핵심 작업에 **Deep Agents**를 사용하고, 읽기 도구를 하나 이상 써서 원문이나 이전 상태를 확인
- **구현**:
  - `deepagents.create_deep_agent` 기반 그래프(`src/classpulse/homework_agent.py`, `HomeworkAgentRunner`)
  - 읽기 전용 도구 2종:
    - `read_m3_2026_curriculum(unit_code)`: 2026 중3 수학(2015 개정) 단원·선수개념 조회
    - `read_student_profile_and_history(student_id)`: 학생 반(`상`/`중`/`하`)·학교·목표·이력·`learned_rules` 조회
  - 시험범위 표기(`N-M`) 모호성 판별: `disambiguate_scope_notation()` (학년 사전 확률 + 문맥 결합, 임계치 미만 시 `HOLD`)

## 3. 결과 (Output)
- **요건**: 바로 쓸 수 있는 결과를 하나 만듦 (근거가 붙은 초안 등)
- **구현**:
  - 학생 수준별 맞춤형 숙제 마크다운(`outputs/m3_homework/drafts/`, `outputs/m3_homework/assigned/`): `개념`/`기본`/`응용` 문항, 단계별 힌트, 정답/해설, 반복 오답 시 **설명 방식 전환 노트** 포함
  - 외부 채널 초안(카카오톡 `_kakao.txt`, 메일 `_email.md`, Google Drive `_drive_doc.md`) 및 단일 강사용 일일 브리핑(`outputs/m3_homework/briefings/teacher_briefing.md`)

## 4. 통제 (Control)
- **요건**: 개입할 이유가 없으면 아무것도 하지 않고(`SILENT`), 외부에 영향을 주는 행동은 **승인(HITL)**을 받은 뒤 실행
- **구현**:
  - **사전 차단 (`prefilter_alert`)**: 중복 `event_id`, 만점, 동일 유형(개념·기본·응용) 및 개수 무변화(`UNCHANGED_PERFORMANCE_PROFILE`), 진행 중(`PENDING`) 숙제 존재, `just_right` 피드백, 동일 시험범위는 LLM 호출 없이 `SILENT`
  - **보류 (`HOLD`)**: 문항 미지정(`MISSING_TARGET_PROBLEM`), 상충·모호 피드백, 난이도 상·하한 도달, 시험범위 밖(`OUT_OF_EXAM_SCOPE`), 미제출 숙제 누적(`TOO_MANY_PENDING_HOMEWORKS`) 시 AI가 보류 사유·선택지를 작성하고 `resolve_hold()`로 사용자 결정 대기
  - **서버 검증 (`validate_assignment_proposal`)**: 읽기 도구 선행·목차·문항 수·객관식/서술형 비중(`type_weights`) 검증
  - **HITL 승인 게이트 (`interrupt_on`)**: 강사 1인의 `approve` / `edit` / `reject` 후에만 부여 실행; 외부 메시지 발송은 `explicit_user_command=True`일 때만 실행(미지시 시 `BLOCKED_DRAFT_ONLY`)

## 5. 기록 (Trace & Audit)
- **요건**: 입력, 참조 근거, 도구 호출, 최종 행동이나 보류 사유를 추적 가능
- **구현**:
  - 실행 장부 및 개별 실행 기록: `outputs/m3_homework/execution_ledger.json`, `outputs/m3_homework/runs/*.json`, `outputs/m3_homework/SUMMARY.md`
  - 모든 기록에 `audit_reasoning`(`why_intervened_or_silent`, `difficulty_rationale`, `control_status`, `hold_or_silent_reason`, `citations`) 및 `tool_calls`(SHA-256 해시 포함) 저장
  - 회귀·역량 평가(`pass@3` / `pass^3` 실 LLM `google_genai:gemini-3.5-flash-lite` 기준 `1.0`): `outputs/m3_homework/eval_report.json`
