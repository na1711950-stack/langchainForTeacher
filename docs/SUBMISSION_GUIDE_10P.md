# ClassBridge M3 — 2026 LangChain Personal Agent Hackathon 10쪽 설명서

---

## 1 / 10 | 표지
**ClassBridge M3 — 중3 상·중·하 반 보완 맞춤형 숙제 퍼스널 에이전트**  
> 대화로 업무를 요청하고, 학생 오답·카카오톡 피드백·시험범위 변경이 오면 먼저 감지해 맞춤 숙제와 채널 초안까지 준비하는 단일 강사용 에이전트

- **대상**: 중학교 3학년 수학 상·중·하 반을 혼자 운영하는 학원 담임 강사 1인 (`TCH-DEMO-01`)
- **핵심 기능**: 강사 대화 요청, 자동 감시(사전 차단 · 변경 감지), 일일 브리핑, HITL 승인/정정/거절
- **기반**: `LangChain Deep Agents` (`deepagents.create_deep_agent`), `LangGraph` (`MemorySaver`, `interrupt_on`), `Google Gemini` (`gemini-3.5-flash-lite`)

---

## 2 / 10 | 개요 & 요구 사항별 구현
학원은 **상·중·하 반**으로 나눌 수는 있어도 학생 개개인 맞춤형 과외처럼 오답·풀이 진척도·학교별 교과서 차이를 추적해 보충 숙제를 내주지는 못합니다. `ClassBridge M3`는 새 사실이 생겼을 때만 개입해 맞춤 숙제와 초안을 준비합니다.

| 요구 사항 | 구현 내용 |
| :--- | :--- |
| **사용자** | 단일 담임 강사 1인(`TCH-DEMO-01`), 상·중·하 반 학생 프로필(`m3_students.json`) |
| **입력** | 로컬 이벤트 재생(`events/m3_homework/*.json`), 3초 자동 감시 폴링, 강사 대화 입력(`/api/chat`) |
| **판단** | `Deep Agents`가 읽기 도구 2종(`2026 중3 목차`, `학생 프로필·이력`) 조회 후 맞춤 출제 또는 `HOLD` |
| **결과** | `개념`/`기본`/`응용` 맞춤 숙제, 설명 전환 노트, 카톡·메일·Drive 초안, 일일 브리핑 |
| **통제** | 무변화·중복·만점은 LLM 미호출 `SILENT`, 부여는 강사 HITL 승인(`approve`/`edit`/`reject`) 후 실행 |
| **기록** | 입력·도구 호출(SHA-256)·참조 근거·보류 사유를 `execution_ledger.json`·`runs/*.json`에 저장 |

---

## 3 / 10 | 서비스 구성
브라우저 대시보드(`scripts/web_demo.py`)와 Python 단일 서버로 구성했습니다.
- **1. 수집**: 시험범위·채점·오답 알림(Drive·메일·채점표), 학생 난이도 피드백(카카오톡), 강사 대화 요청
- **2. 장부**: `HomeworkStateStore` (`students_state.json`, `processed_events.json`, `execution_ledger.json`)
- **3. 사전 차단**: `prefilter_alert()` — 중복, 만점, 동일 유형·개수(`UNCHANGED_PERFORMANCE_PROFILE`), 진행 중 숙제 `SILENT`
- **4. LLM 판단**: `Deep Agents` (`create_deep_agent`) + 읽기 도구 2종
- **5. 서버 검증**: `validate_assignment_proposal()` — 읽기 선행, 2026 중3 목차/학교별 범위, 문항 수, 유형 비중 검증
- **6. 알림 · 통제**: HITL 승인 게이트 + 초안 전용(`BLOCKED_DRAFT_ONLY`) + 일일 브리핑(`teacher_briefing.md`)

---

## 4 / 10 | 대화형 비서 & 일일 브리핑
- **강사 대화 요청 (`/api/chat`)**: 웹 UI 상단 채팅창에서 *"오늘 결정할 게 있어?"*, *"2-2까지 시험범위래요"*, *"서연이 이차방정식 숙제 내줘"*처럼 자연어로 요청 가능
- **일일 브리핑 (`build_teacher_briefing`)**: 승인 대기(`AWAITING_APPROVAL`), 강사 결정 필요 보류(`HOLD`), 부여 완료(`ASSIGNED`), 침묵(`SILENT`) 건수를 묶어 [teacher_briefing.md](file:///C:/Users/lynn3/Desktop/langchainproject/outputs/m3_homework/briefings/teacher_briefing.md)로 요약

---

## 5 / 10 | 변경 감시 & 도입 전후 비교

### 필요성
- 학원은 상·중·하 반으로 나눌 수는 있어도 학생 개개인의 오답·풀이 진척도를 매번 추적하기 어려움
- 학교별·교과서(`비상교육`/`천재교육`)별 시험범위와 문항 수가 수시로 바뀜
- 동일한 오답 유형이나 만점·중복 알림이 반복 수신되어 불필요한 확인 피로가 발생함

### 도입 전후 비교
| 상황 | 도입 전 | 도입 후 |
| :--- | :--- | :--- |
| **반복 오답 도착** | 반 공통 숙제만 배부 | 학생 반·목표·풀이 진척도 기반 맞춤 숙제 + 설명 전환 노트 생성 |
| **동일 유형·개수 재수신** | 다시 읽고 중복 확인 | `UNCHANGED_PERFORMANCE_PROFILE` → LLM 미호출 `SILENT` |
| **문항 미지정 · 모호 피드백** | 강사가 일일이 재질문 | AI가 `HOLD` 보류 사유 + 선택지 작성 후 강사 결정 대기 |
| **학교별 시험범위 변경** | 수작업으로 문항 제외 | `school_id`·교과서별 범위 필터 + D-14~4 모의고사 균등 배분 |
| **정정 · 거절** | 구두로만 수정 지시 | `edit`/`reject` 시 `learned_rules`에 저장되어 다음 출제부터 자동 반영 |

### 적용 사례
| 반 / 학교 | 학생(가상) | 감시 대상 | 감지한 변경 사례 |
| :--- | :--- | :--- | :--- |
| **중반 · 천재교육** | 서연 (`SCH-B`) | 이차방정식(`M3-U3`) 오답 누적 | 2회 누적 감지 → 설명 방식을 `단계별 힌트`에서 `유사 예제`로 전환 |
| **상반 · 비상교육** | 민재 (`SCH-A`) | 시험 D-2 직전 오답 | 신규 심화 대신 기존 오답 복습(`기본/medium`)으로 자동 전환 |
| **하반 · 비상교육** | 도윤 (`SCH-A`) | 카톡 피드백 · 미제출 누적 | `PENDING` 2건 누적 또는 문항 미지정 시 `HOLD` + 강사 선택지 제시 |

### 처리 절차
`이벤트(채점·카톡·범위)` → `사전 차단(무변화·중복 LLM 미호출 SILENT)` → `Deep Agents(읽기 도구 2종 조회)` → `서버 검증(목차·비중·규칙 확인)` → `강사 1인 결정(승인/정정/거절/보류 선택)` → `장부(students_state · execution_ledger) 반영`

---

## 6 / 10 | Deep Agents 활용
- **읽기 전용 도구**: `read_m3_2026_curriculum(unit_code)`, `read_student_profile_and_history(student_id)`
- **쓰기 도구 (HITL 게이트)**: `assign_homework_to_student(...)` — `interrupt_on={"assign_homework_to_student": {"allowed_decisions": ["approve", "edit", "reject"]}}`
- **시기별 & 진척도별 전략**:
  - `D-15 이상` (평소 취약 보충) / `D-14~4` (모의고사 균등 배분) / `D-3 이내` (오답 복습) / `D+N` (다음 시험 전환)
  - `blank` / `partial_setup` / `calculation_mistake`에 따라 `단계별 힌트` · `유사 예제` · `실수 교정` 전환

---

## 7 / 10 | 대표 사례
- **사용자**: 가상학생 서연(`STU-M3-MID-01`, 중반, `SCH-B` 천재교육)
- **입력**: `M3-U3` 이차방정식 채점 알림 (60점, 오답 2문항, 누적 2회)
- **판단**: `Deep Agents`가 목차·이력 조회 → 반복 오답 감지 → 설명 방식을 `단계별 힌트`에서 `유사 예제·쉬운 숫자 비유`로 전환
- **결과**: 맞춤 2문항 + 힌트 + 해설 + 카톡/메일/Drive 초안 생성 → 강사 승인(`approve`) 후 `ASSIGNED` (외부 발송은 직접 지시 전 `BLOCKED_DRAFT_ONLY`)

---

## 8 / 10 | 알림 판단과 통제 · 서버 검증
- **말할 때**: 반복 오답, 난이도 피드백(`too_hard`/`too_easy`), 문항 미지정·모호·범위 밖·미제출 누적(`HOLD`)
- **침묵할 때**: 중복 `event_id`, 만점(`NO_WRONG_ANSWERS`), 동일 유형·개수(`UNCHANGED_PERFORMANCE_PROFILE`), 1회성 단순 실수(`SINGLE_CARELESS_ERROR`), `just_right`
- **서버 검증 (`validate_assignment_proposal`)**: 읽기 도구 선행, 2026 중3 목차 범위, 문항 수 상한, 객관식/서술형 비중(`type_weights`) 검증 실패 시 `HOLD`

---

## 9 / 10 | 개인화와 판단 정확성 (`pass@3` / `pass^3`)
- **단위·통합 테스트**: `test_m3_homework.py` **23개 테스트 전체 통과** (전체 스위트 43개 통과)
- **실 LLM (`google_genai:gemini-3.5-flash-lite`, $k=3$) 평가 결과** ([eval_report.json](file:///C:/Users/lynn3/Desktop/langchainproject/outputs/m3_homework/eval_report.json)):
  - **회귀 평가 5종** (`사전차단`, `동일유형침묵`, `HITL초안전용`, `범위밖보류`, `프롬프트인젝션방어`): **`pass^3 = 1.0`**
  - **역량 평가 3종** (`거절규칙학습`, `문항미지정HOLD`, `D-3복습모드`): **`pass@3 = 1.0`, `pass^3 = 1.0`**

---

## 10 / 10 | 재현 방법과 한계
```powershell
python -m unittest discover -s tests -v
python scripts/web_demo.py                 # http://127.0.0.1:8765
python scripts/replay_m3_homework.py --demo --model google_genai:gemini-3.5-flash-lite
python scripts/check_submission_clean.py   # API 키/토큰 0건 검증
```
- **기존 자산 vs 신규 구현**: 기존 `ClassPulse` 파이프라인(`balance.py`, `monitor.py`) 위에 중3 맞춤형 숙제 에이전트(`homework_agent.py`), 웹 대시보드(`web_demo.py`), `pass@k`/`pass^k` 평가기(`eval_m3_agent.py`), 보안 점검(`check_submission_clean.py`)을 신규 구현
- **알려진 한계**: 문항 은행은 프로토타입용 샘플 14문항이며, 카톡·메일·Drive 발송은 로컬 초안 저장 및 mock 발송까지 검증함
