# ClassPulse 구현 계획

상세한 단계별 책임과 구조도는 [`docs/technical-prd/`](docs/technical-prd/)를 기준으로 구현한다.

## 목표

학원 수학 선생님이 여러 학교의 내신 시험범위와 기출 자료를 관리하면, 범위에 맞는 실제 기출과 기출 기반 예상·변형문제를 학생별 연습 세트로 구성하고, 카카오 안내를 선생님 승인 후 전달한다.

## 공고 최소 요건 매핑

| 공고 요건 | ClassPulse 구현 | 확인 방법 |
| --- | --- | --- |
| 사용자 | 총괄 학원 수학 선생님 1명 | `data/academy/teacher_profile.json` |
| 목표 | 학교별 내신 기출 탐색·문제 구성 시간을 줄이고 학생별 연습을 준비 | 프로필의 `goal` |
| 선호 | 카카오 알림, 학생별 간결한 안내, 승인 필수 | 프로필의 `preferences` |
| 입력 | 선생님·학생 요청, 공유 캘린더, 카카오 봇, Google Drive | `events/*.json` |
| 판단 | Deep Agents가 학교·시험범위·학생 이력을 조회해 다음 행동 판단 | Agent trace |
| 읽기 도구 | 시험범위·학생·진도·Drive·알림 이력 도구 | tool call 기록 |
| LangChain 연결 | `@tool` 읽기 도구를 순서대로 호출하고 trace·업무계획까지 연결 | `scripts/replay_langchain_agent.py` |
| 결과 | 학생별 실제 기출·예상/변형문제 연습 세트 + 카카오 메시지 초안 | `outputs/practice_sets/`, `outputs/notifications/kakao/*.json` |
| 자동 계획 | 시험 임박도·학생 위험도·범위 우선순위에 따른 가상 보조 선생님 업무·마감일 배정표 | `outputs/practice_sets/PLAN-*.json` |
| 통제 | 선생님 승인 전 발송 금지, 중복·범위 밖은 침묵 | 골든 시나리오 |
| 기록 | 입력·근거·도구 호출·판정·승인·API 결과 저장 | `outputs/logs/`, `outputs/traces/` |

## 구현 순서

### 1. 데이터 모델과 저장소

이번 주에는 SQLite 대신 JSON 파일 저장으로 시작한다. 중요한 것은 저장소 종류가 아니라 입력과 이전 상태를 재현하는 것이다.

```text
src/domain/models.py
  TeacherProfile
  ExamScope
  Student
  UnitProgress
  DriveMaterial
  NotificationRecord
  AgentDecision

src/storage/json_store.py
  load_exam_scope()
  load_students_by_school()
  load_unit_progress()
  load_notification_history()
  append_decision_log()
```

### 2. 입력 어댑터와 정규화

모든 입력을 동일한 `NormalizedExamScopeEvent`로 변환한다.

```text
src/ingest/normalizer.py
  normalize_teacher_request()
  normalize_student_request()
  normalize_calendar_event()
  normalize_kakao_message()
  normalize_drive_upload()
```

필수 정규화 값:

```text
school_id
subject = 수학
exam_date
exam_type = 중간고사 | 기말고사
scope_units
source
source_id
scope_version
```

### 3. 사전 필터

LLM보다 먼저 실행한다.

```text
src/filters/pre_filter.py
```

규칙:

1. 같은 `event_id`면 `SILENT_DUPLICATE`
2. 같은 `school_id + subject + exam_date + normalized_scope`면 하나로 병합
3. 범위 밖 단원은 제외
4. 이미 해결된 알림은 제외
5. 학생 수신 동의·연락처가 없으면 `HOLD`
6. 학생 상태가 변하지 않았으면 Agent 호출 금지

### 4. LangChain·Deep Agents 연결

읽기 도구는 모두 조회 전용으로 만든다.

```text
src/tools/academy_tools.py
  get_exam_scope(school_id, exam_id)
  get_class_students(class_id, school_id)
  get_student_profile(student_id, school_id)
  get_unit_progress(student_id, unit_ids)
  get_notification_history(student_id, exam_id)

src/tools/drive_tools.py
  search_drive_exam_materials(school_id, year, term, subject)
  get_drive_file_metadata(file_id)
  read_drive_file(file_id)
  get_drive_file_revision(file_id, revision_id)
  extract_questions_from_material(file_id)
  match_questions_to_scope(exam_id, question_ids)
  build_practice_set(student_id, exam_id)
  generate_derived_questions(question_ids)
```

```text
src/agent/classpulse_agent.py
  Deep Agents 입력:
  - 정규화된 시험범위
  - 학교·시험·학생 목록
  - 단원별 진도와 오답
  - 최근 알림 이력
  - Drive 기출·해설 근거

  출력:
  - SILENT | HOLD | PREPARE_PRACTICE_SET
  - 학생별 위험 단원
  - 실제 기출·기출 기반 예상/변형문제 세트
  - 가상 보조 선생님별 담당 업무와 마감일
  - 각 문제의 출처·범위·정답 검증 결과
  - 근거
  - 체크리스트
  - 카카오 메시지 초안
```

### 5. 결과와 HITL

```text
src/outputs/notification_builder.py
src/outputs/kakao_notifier.py
src/workflow/approval.py
```

처리 순서:

```text
Agent 초안
→ 문제 출처·범위·정답 검증
→ 총괄 선생님 연습 세트 검토
→ 승인/수정/거절
→ KakaoNotifier mock 또는 real 호출
→ 발송 결과 저장
```

보조 선생님은 Drive 자료를 올릴 수 있지만, 시험범위 확정과 학생 알림 발송은 총괄 선생님만 승인한다.

### 6. 추적과 재현

```text
src/trace/run_trace.py
scripts/replay_event.py
```

각 실행에 다음을 저장한다.

```json
{
  "run_id": "RUN-001",
  "event_id": "EVT-SCOPE-MATH-MID-2027-01-V1",
  "input_source": "teacher_manual_request",
  "references": ["exam_scope.json", "unit_progress.json", "notification_history.json"],
  "tool_calls": ["get_exam_scope", "get_unit_progress", "get_notification_history"],
    "decision": "PREPARE_PRACTICE_SET",
  "approval": "PENDING",
  "artifacts": ["practice_set_STU-001.json", "work_plan.json", "teacher_summary.md", "STU-001_kakao.json"],
  "blocked_reason": null
}
```

## 핵심 골든 테스트 5건

1. **정상 작동**: 시험범위 등록 → Drive 기출 매칭 → 실제 기출+기출 기반 예상/변형문제 세트 → 카카오 초안 생성
2. **자동 업무 배정**: 시험범위 등록 → 위험 단원 우선순위 → 기출 담당/변형문제 담당 가상 선생님 배정 → 일정표 생성
3. **중복 침묵**: 같은 범위가 캘린더·카카오·Drive에서 반복 입력 → 한 번만 처리
4. **해결 건 침묵**: 학생이 단원을 보완함 → 원문 재확인 후 알림 미생성
5. **보류**: 학생 카카오 메시지에 학교·시험일이 없음 → `HOLD`, 선생님 확인 요청
6. **승인·거절**: 총괄 선생님 승인 시 `SENT_SIMULATED`, 거절 시 발송 없이 사유 기록

## 구현 완료 정의

- `python scripts/replay_event.py events/001_exam_scope_created.json` 한 번으로 전체 흐름 실행
- `python scripts/replay_langchain_agent.py events/001_exam_scope_created.json outputs/langchain_demo`로 자료 조회부터 결과까지의 LangChain trace 재현
- `python scripts/approve_plan.py PLAN-MATH-MID-2027-01-1 approve|reject`로 총괄 선생님 승인·거절 재현
- Deep Agents가 최소 3개 읽기 도구를 호출
- 결과에 학생별 실제 기출·예상/변형문제, 출처 근거와 카카오 메시지 초안 포함
- 실제 기출과 생성 문제를 `past_question`/`derived_question`으로 명확히 구분
- 중복·해결·보류 사례는 메시지를 만들지 않음
- 승인 전 `KakaoNotifier` 호출 없음
- 로그에서 입력, 참조 자료, 도구 호출, 결정, 승인 결과를 재현 가능

## 일주일 일정

| 일차 | 구현 결과 |
| --- | --- |
| 1 | 데이터 모델·JSON Store·입력 이벤트 정규화 |
| 2 | 사전 필터·학교/시험범위 중복 제거 |
| 3 | LangChain 읽기 도구와 Deep Agents 연결 |
| 4 | Drive 기출 추출·범위 매칭·학생별 연습 세트와 가상 보조 선생님 업무표 생성 |
| 5 | 총괄 선생님 승인·거절·mock 발송 |
| 6 | 기출·예상문제 근거 검증·총괄 승인·Google Drive trace |
| 7 | 골든 테스트·README·3분 영상 |
