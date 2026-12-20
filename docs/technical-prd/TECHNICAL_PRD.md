# ClassPulse 기술 PRD

## 1. 목적

시험범위가 들어오면 해당 학교의 Google Drive 기출·정답·해설을 조회하고, 범위에 맞는 실제 기출과 기출 기반 예상·변형문제를 학생별 연습 세트로 구성한다. 카카오 메시지는 문제 세트를 학생에게 안내하기 위한 승인 후 전달 수단이다.

추가로 시스템은 시험일까지 남은 시간, 범위 우선순위, 학생별 미학습·취약 상태를 보고 “누가 무엇을 언제까지 할지”를 묻지 않고 업무 계획으로 만든다. 개념 정리는 시험 15일 전까지 끝내고, 문제 제작·조합·검토는 시험 14일 전부터 시험 1일 전까지 완료한다.

## 2. 사용자와 입력

- 주 사용자: 여러 학교의 내신 수학을 준비시키는 총괄 학원 선생님
- 협업 사용자: 학교별 기출과 해설을 올리는 보조 선생님
- 입력 채널: 선생님 직접 요청, 학생 직접 요청, 공유 캘린더, 학생 카카오톡 봇, Google Drive 파일 업로드
- 기준 키: `school_id + subject + exam_date + normalized_scope`

## 3. 처리 파이프라인

```text
수집
  → 원문·revision 저장
장부
  → event_log·source_registry·state_history 기록
사전차단
  → 중복·범위 밖·기해결·불완전 입력 차단
원문 재확인
  → 시험범위·Drive 파일·학생 상태 최신본 조회
LLM 판단
  → 기출 선택·학생별 매칭·기출 기반 예상/변형문제 구성
서버검증
  → 출처·범위·정답·중복·권한·승인 상태 검증
결과
  → 총괄 선생님 검토용 연습 세트와 카카오 초안
알림
  → 승인 후 Kakao mock/real adapter 실행
``` 

## 4. 단계별 책임

| 단계 | 담당 | 읽기/쓰기 | 통과 조건 |
| --- | --- | --- | --- |
| 수집 | 입력 어댑터 | 카카오·캘린더·Drive·직접 요청 읽기, 원문 저장 | 원문과 source_id가 보존됨 |
| 장부 | 애플리케이션 | 이벤트·이전 상태·처리 결과 기록 | 같은 이벤트를 재현할 수 있음 |
| 사전차단 | 서버 규칙 | 장부·시험·학생·자료 메타데이터 조회 | 새롭고 처리 가치가 있는 사건만 통과 |
| LLM 판단 | LangChain Deep Agents | 시험범위·학생 진도·기출·해설 조회 | 구조화된 연습 세트 초안 생성 |
| 서버검증 | 서버 규칙 | 원문·문제 카탈로그·승인 이력 재조회 | 근거와 결과가 일치함 |
| 알림 | 승인 워크플로 | 승인 결과와 카카오 payload 기록 | 승인된 경우에만 호출 |

## 4.1 가상 보조 선생님 업무 배정

| 가상 담당 | 업무 | 입력 | 결과 |
| --- | --- | --- | --- |
| 기출 큐레이터 | 학교별 기출 검색, 범위 매칭, 출처 확인 | 시험범위·Drive 자료 | `past_question` 후보와 출처 |
| 변형문제 담당 | 우선 단원의 기출 기반 예상·변형문제 작성 | 승인된 기출·학생 위험 단원 | `derived_question` 초안 |
| 총괄 선생님 | 세트·정답·일정 검토 | 검증 결과·업무표 | 승인·수정·거절 |

업무 우선순위는 `시험 임박도 → 미학습 여부 → 반복 오답 → 시험범위 priority` 순서로 정렬한다. 동일 단원의 기출 정리 작업이 끝나야 변형문제 생성 작업을 배정하며, 모든 제작·조합·검토 task의 최종 마감은 시험 1일 전이다.

```text
시험범위 이벤트
→ 위험 단원별 업무 생성
→ 기출 큐레이터 배정
→ 기출 확인 완료
→ 변형문제 담당 배정
→ 총괄 선생님 일정표에 마감일 표시
```

## 5. 문제 세트 규칙

- 실제 기출은 `origin=past_question`, `material_id`, `source_ref`를 필수로 한다.
- 생성 문제는 `origin=derived_question`, `derived_from`, `label=GENERATED_DERIVED`를 필수로 한다.
- 시험범위 밖 문제, 출처 없는 문제, 정답 검증 실패 문제는 세트에 넣지 않고 `HOLD`로 보낸다.
- 보조 선생님 업로드 자료는 총괄 선생님 승인 전까지 `CANDIDATE_SOURCE`다.
- 같은 `exam_id + student_id + question_signature + revision_id`는 중복 생성하지 않는다.

## 6. Deep Agents 도구 계약

```text
get_exam_scope(exam_id)
search_drive_exam_materials(school_id, year, term, subject)
read_drive_file(file_id, revision_id)
extract_questions_from_material(file_id)
match_questions_to_scope(exam_id, question_ids)
get_student_profile(student_id, school_id)
get_unit_progress(student_id, unit_ids)
get_recent_wrong_answers(student_id, unit_ids)
build_practice_set(student_id, exam_id)
generate_derived_questions(question_ids)
get_notification_history(student_id, exam_id)
```

모든 도구는 읽기 전용이다. 문제 세트 저장, 승인 변경, 카카오 발송은 Agent가 직접 하지 않고 서버 워크플로가 수행한다.

## 7. 승인과 알림

```text
Agent 초안
→ 서버 검증
→ 총괄 선생님 검토
→ 승인/수정/거절
→ practice_set 저장
→ KakaoNotifier mock 또는 real
→ provider_message_id·상태·실패 사유 기록
```

거절은 `REJECTED`, 발송 전 취소는 `CANCELLED_BEFORE_SEND`, 발송 후 취소 요청은 기존 payload의 상태를 `CANCELLED`로 갱신하고 취소 주체·시각·사유를 장부에 추가한다. 어떤 상태든 원래 근거와 이전 상태를 삭제하지 않는다.

학생에게는 내부 위험도나 LLM 판단 원문을 보내지 않고, 승인된 학습 범위·문제 세트 링크·간단한 다음 행동만 보낸다.

## 8. MVP 제한

- 실제 Drive·Kakao 인증이 없는 환경은 로컬 이벤트 재생과 mock adapter로 재현한다.
- 문제 생성은 1개 기출에서 1개 변형문제까지로 제한한다.
- OCR이 필요한 이미지형 문제는 자동 생성하지 않고 `HOLD`로 기록한다.
- PostgreSQL 없이 JSON Store로 시작하되, `event_id`, `revision_id`, `dedupe_key` 계약은 유지한다.
