# ClassPulse 데이터 계약

## 실행 장부 레코드

```json
{
  "run_id": "RUN-001",
  "event_id": "EVT-DRIVE-001",
  "event_type": "exam_scope_created",
  "source": "teacher_manual_request",
  "canonical_exam_key": "SCHOOL-A-001:수학:2027-01-20:MATH-FUNC,MATH-EQ",
  "previous_state_hash": "sha256:old",
  "current_state_hash": "sha256:new",
  "decision": "PROCESS",
  "references": ["exam_scope.json", "drive_catalog.json"],
  "tool_calls": [],
  "blocked_reason": null,
  "approval": "PENDING"
}
```

## 연습 세트

```json
{
  "practice_set_id": "PS-MATH-MID-2027-01-STU-001",
  "exam_id": "MATH-MID-2027-01",
  "student_id": "STU-001",
  "past_question_ids": ["DRIVE-Q-101"],
  "derived_question_ids": ["GEN-Q-201"],
  "source_refs": ["DRIVE-FILE-001#page=3"],
  "scope_verified": true,
  "answer_verified": false,
  "status": "PENDING_LEAD_REVIEW"
}
```

## 서버 검증 결과

```json
{
  "validation_status": "PASS | HOLD",
  "checks": {
    "source_exists": true,
    "scope_verified": true,
    "answer_verified": true,
    "not_duplicate": true,
    "lead_approval_required": true
  },
  "errors": []
}
```

## 일정·긴급 알림

```json
{
  "concept_review_end": "2027-01-05",
  "problem_prep_start": "2027-01-06",
  "problem_prep_deadline": "2027-01-19",
  "review_deadline": "2027-01-19",
  "status": "ON_TRACK | EMERGENCY",
  "alerts": []
}
```

모의문제 준비 마감일을 넘겼거나 남은 작업을 마감일까지 완료할 수 없으면 `EMERGENCY_SCHEDULE_ALERT`를 생성한다.

## HITL 결정 이력

```json
{
  "event_type": "HITL_DECISION",
  "plan_id": "PLAN-MATH-MID-2027-01-1",
  "action": "approve | reject | cancel",
  "actor": "lead_teacher",
  "at": "2026-12-13T13:27:25+00:00",
  "result_status": "APPROVED | REJECTED | CANCELLED"
}
```
