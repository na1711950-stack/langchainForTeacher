# ClassPulse 상태 전이

```text
RECEIVED
  ├─ duplicate / no meaningful change ─→ SILENT
  ├─ missing school/scope/contact ────→ HOLD
  └─ new exam or new revision ────────→ PROCESSING

PROCESSING
  ├─ source or scope validation fail ─→ HOLD
  └─ validated draft ────────────────→ PENDING_LEAD_REVIEW

PENDING_LEAD_REVIEW
  ├─ teacher rejects ────────────────→ REJECTED
  ├─ teacher requests changes ───────→ REVISION_REQUIRED
  ├─ teacher cancels ────────────────→ CANCELLED_BEFORE_SEND
  └─ teacher approves ───────────────→ APPROVED

APPROVED
  ├─ mock adapter ───────────────────→ SENT_SIMULATED
  ├─ real adapter success ───────────→ SENT
  └─ provider error ─────────────────→ SEND_FAILED

SENT
  └─ teacher cancels / provider cancel → CANCELLED
```

`SILENT`와 `HOLD`도 실행 장부에 남긴다. 다만 학생에게 문제 세트나 카카오 메시지를 만들지 않는다.
