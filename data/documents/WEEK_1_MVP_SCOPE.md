# ClassPulse 일주일 MVP 범위

## 핵심

학원 선생님이 시험범위를 등록하면 Google Drive에서 해당 학교 기출을 찾고, 범위·학생 상태에 맞는 실제 기출과 기출 기반 예상·변형문제 연습 세트를 구성한다. 카카오는 승인된 연습 계획을 학생에게 안내하는 채널이다.

## 실행 흐름

```text
exam_scope_created
→ 시험범위 조회
→ Google Drive 기출·정답·해설 조회
→ 문제 추출·시험범위 매칭
→ 반 학생 조회
→ 학생별 단원 진도·오답·알림 이력 조회
→ 범위 안 미학습·취약 단원 판정
→ 실제 기출 + 기출 기반 예상·변형문제 연습 세트 생성
→ 학생별 카카오 알림 초안 생성
→ 선생님 승인·수정·거절
→ 발송 시뮬레이션과 이력 저장
```

## 최소 판정

- 풀이 기록 없음: `NOT_STARTED`
- 최근 정답률 60% 미만: `WEAK`
- 최근 7일 내 같은 알림: `SILENT`
- 시험범위 밖 단원: 개입하지 않음
- 수신 동의·연락처 누락: `HOLD`

## LangChain 활용

Agent가 다음 도구를 실제로 호출한다.

```text
get_exam_scope
get_class_students
get_student_profile
get_unit_progress
get_notification_history
```

결과는 학생별 `risk_units`, 실제 기출 `past_question_ids`, 생성 문제 `derived_question_ids`, 출처, 학습 체크리스트, 카카오 메시지 초안으로 구조화한다. 실제 카카오 API 발송은 제외하고 JSON payload와 승인·발송 시뮬레이션 로그까지 구현한다.

## 최종 데모

시험범위가 `함수·방정식·확률`로 등록되면 Drive에서 해당 학교 기출을 찾아 민수의 미학습 `확률`과 취약 `함수`에 맞는 실제 기출과 기출 기반 예상·변형문제를 묶는다. 동일 이벤트 재실행 시 문제 세트와 알림을 중복 생성하지 않는다.
