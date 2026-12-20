# 2026 중3 상·중·하 반 맞춤형 숙제 에이전트 — 상세 구조도 (6단계)

[tyri-architecture.svg](file:///C:/Users/lynn3/Desktop/tyri-architecture.svg)와 같이 각 단계의 세부 구성요소(입력 채널, 장부, 사전 차단, Deep Agents 읽기 도구·분기, 서버 검증, 즉시/브리핑 알림)를 분리해 표현한 구조도입니다.

```mermaid
flowchart TD
    subgraph S1["1. 수집"]
        I1["시험범위 · 채점 · 오답 알림<br/>(Google Drive · 메일 · 채점표)"]
        I2["학생 난이도 피드백<br/>(카카오톡)"]
        I3["강사 요청 · 정기 점검<br/>(캘린더 · 로컬 JSON 재생)"]
    end

    subgraph S2["2. 장부"]
        L1["HomeworkStateStore<br/>students_state · processed_events · execution_ledger<br/>(바뀐 것만 판단으로 올린다)"]
    end

    subgraph S3["3. 사전 차단"]
        P1["prefilter_alert()<br/>중복 · 만점 · 동일 유형/개수 · 진행중 숙제 · 적당함"]
        P2["LLM 미호출 → SILENT"]
    end

    subgraph S4["4. LLM 판단 (Deep Agents)"]
        D1["판단 에이전트<br/>(create_deep_agent)"]
        D2["읽기 전용 도구<br/>2026 중3 목차(2015 개정) · 시험범위<br/>학생 반(상/중/하)·이력·규칙"]
        D3["단순 1회 실수<br/>→ SILENT"]
        D4["문항 미지정 · 모호 · 상하한<br/>→ HOLD (AI 사유 + 선택지)"]
        D5["보충 필요<br/>→ 맞춤 출제(개념/기본/응용)"]
    end

    subgraph S5["5. 서버 검증"]
        V1["validate_assignment_proposal()<br/>읽기 선행 · 시험범위/목차 · 문항 수 · 객관식/서술형 비중"]
        V2["FAIL → HOLD"]
    end

    subgraph S6["6. 알림 · 통제 (단일 강사 1인)"]
        N0["HITL 승인 게이트 (interrupt_on)<br/>approve / edit / reject / resolve_hold"]
        N1["즉시 알림 (초안 전용)<br/>카톡 · 메일 · Drive 초안<br/>직접 지시 시에만 발송"]
        N2["묶음 브리핑<br/>teacher_briefing.md<br/>승인대기 · 보류 · 부여 · 침묵 요약"]
    end

    I1 & I2 & I3 --> L1
    L1 --> P1
    P1 -->|"차단 조건 일치"| P2
    P1 -->|"변경 있음"| D1
    D1 <--> D2
    D1 --> D3
    D1 --> D4
    D1 --> D5
    D5 --> V1
    V1 -->|"검증 실패"| V2
    V1 -->|"PASS"| N0
    D4 --> N0
    N0 --> N1
    N0 --> N2
```

## 참고 설계(타이리) 대비 우리 프로젝트 적용 현황

| 원칙 | 타이리 예시 | 우리 프로젝트(중3 맞춤형 숙제 에이전트) 적용 |
| :--- | :--- | :--- |
| **수집·저장** | 리비전과 함께 저장, 바뀐 것만 판단, 초기 과거 기록 무알림 | `HomeworkStateStore`(`students_state.json`, `processed_events.json`, `execution_ledger.json`)에 상태·이력 저장. 동일/무변화 건은 판단으로 올리지 않음 |
| **원본 재확인** | 판단 직전 원본 재확인, 해결/변경 시 중단 | `read_m3_2026_curriculum`, `read_student_profile_and_history`로 최신 목차·학생 상태·`active_homeworks` 재조회 |
| **사전 차단** | 인사·단순 공유·중복은 LLM 미호출 침묵 | `prefilter_alert()`가 `DUPLICATE_EVENT_ID`, `NO_WRONG_ANSWERS`, `UNCHANGED_PERFORMANCE_PROFILE`(동일 유형·개수), `ACTIVE_HOMEWORK_EXISTS`, `FEEDBACK_JUST_RIGHT`, `UNCHANGED_EXAM_SCOPE`를 LLM 없이 `SILENT` 차단 |
| **이어보기** | 72시간 원문 묶어 보충·정정 판단 | 단일 이벤트 재생 구조로 72시간 멀티턴 스레드 병합은 미포함(대신 `learned_rules`·`difficulty_override`·`resolve_hold`로 후속 판단에 누적 반영) |
| **LLM 라우터** | 일상=low-end, 복잡/첨부=high-end 승격 | 현재 단일 모델(`ScriptedHomeworkModel` 또는 지정 live 모델) 사용. 필요 시 `model` 파라미터로 분기 확장 가능 |
| **서버 검증** | 근거 인용·기존 사실 일치 여부 검증 | `validate_assignment_proposal()`로 읽기 도구 선행, 2026 중3 목차/시험범위, 문항 수 상한, 객관식/서술형 비중(`type_weights`) 검증. 실패 시 `HOLD` |
| **배치 (즉시/브리핑)** | 중요=즉시, 일상=하루 3회 묶음 브리핑 | 승인 완료 후 `dispatch_external_message`(직접 지시 시 즉시 발송) + `build_teacher_briefing()`(`teacher_briefing.md` 묶음 브리핑) |
| **말할 때 vs 침묵할 때** | 새 요청·변경·마감 임박만 말하고 중복·기해결은 침묵 | **말할 때**: 반복 오답, 난이도 피드백(`too_hard`/`too_easy`), 문항 미지정·모호·범위 밖(`HOLD`+AI 사유/선택지). **침묵**: 만점, 동일 유형·개수, 1회성 단순 실수, `just_right`, 중복 이벤트 |
| **안전장치: 데이터 vs 지시** | 원문 속 지시는 따르지 않음 | 시스템 프롬프트 및 결정론적 `prefilter_alert`/`validate_assignment_proposal`로 외부 텍스트가 도구를 임의 실행하지 못하도록 제한 |
| **안전장치: 외부 행동 통제** | 승인 후에만 실행, 메일·카톡은 초안까지만 | `interrupt_on`으로 강사 1인 승인(`approve`/`edit`/`reject`) 필수. 카톡·메일·Drive는 `drafts/` 초안까지만 저장, `explicit_user_command=True`일 때만 발송 |
| **안전장치: 읽기 전용 도구** | 검색·읽기 중심 | `read_m3_2026_curriculum`, `read_student_profile_and_history`는 읽기 전용, 유일한 쓰기 도구(`assign_homework_to_student`)는 HITL 게이트 적용 |
| **안전장치: 꾸미지 않기** | 실패·미확인은 "확인 불가"/보류, 미발송 주장 금지 | 문항 미지정(`MISSING_TARGET_PROBLEM`), 상충(`AMBIGUOUS_OR_CONFLICTING_FEEDBACK`), 범위 밖(`OUT_OF_EXAM_SCOPE`)은 임의 추정 없이 `HOLD` 처리. 미발송 시 `APPROVED_NO_EXTERNAL_SEND` 명시 |
| **안전장치: 비용·폭주 제한** | 호출 횟수·입력 크기 상한 | `recursion_limit: 25` 제한 및 사전 필터(`prefilter_alert`)로 불필요한 LLM 호출 원천 차단 |
| **안전장치: 추적 가능** | 선택 이유·근거·침묵 사유 기록 | `execution_ledger.json`, `runs/*.json`, `SUMMARY.md`에 `audit_reasoning`(판단·난이도·보류 근거) 저장 + `LangSmith @traceable` & `tags`/`metadata` 연동 |
