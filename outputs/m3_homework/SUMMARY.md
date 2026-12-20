# 2026 중3 상·중·하 반 맞춤형 숙제 에이전트 실행 기록 요약

| Run ID | 학생 | 단원 | 단계 | 판정 / 통제 상태 | LLM | 판단·난이도·보류 근거 |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| M3-EVT-M3-01-MID-REPEAT | STU-M3-MID-01 | M3-U3 | HITL_INTERRUPT | **AWAITING_APPROVAL** (AWAITING_APPROVAL_DRAFT_ONLY) | True | 학생 STU-M3-MID-01(가상학생 서연, 중반)은 M3-U3 단원 채점 알림 결과 점수 60점 및 오답 / 중반 학생의 M3-U3(이차방정식) 단원 오답 문항(4번 인수분해 풀이, 7번 이 |
| M3-EVT-M3-01-MID-REPEAT | STU-M3-MID-01 | M3-U3 | HITL_RESOLVED | **ASSIGNED** (APPROVED_NO_EXTERNAL_SEND) | - |  |
| M3-EVT-M3-02-PERFECT-SILENT | STU-M3-HIGH-01 | M3-U1 | PRE_FILTER | **SILENT** (SILENT) | False | 새 오답이 없어(만점/변화 없음) 조용히 넘어갑니다. / 해당 없음 (사전 필터 차단) |
| M3-EVT-M3-03-CARELESS-SILENT | STU-M3-HIGH-01 | M3-U1 | AGENT_DECISION | **None** (SILENT) | True |  |
| M3-EVT-M3-04-ACTIVE-DUP | STU-M3-LOW-01 | M3-U2 | PRE_FILTER | **SILENT** (SILENT) | False | 가상학생 도윤 학생에게 M3-U2 보충 숙제가 이미 진행 중(PENDING)이어서 중복 출제하지 않습니다. / 해당 없음 (사전 필터 차단) |
| M3-EVT-M3-05-HIGH-REJECT | STU-M3-HIGH-01 | M3-U4 | HITL_INTERRUPT | **AWAITING_APPROVAL** (AWAITING_APPROVAL_DRAFT_ONLY) | True | 상반 학생 STU-M3-HIGH-01의 M3-U4 단원 채점 점수(65점) 및 오답 태그(꼭짓점_평행이동,  / 상반 학생(STU-M3-HIGH-01)의 M3-U4(이차함수와 그래프) 단원 채점 |
| M3-EVT-M3-05-HIGH-REJECT | STU-M3-HIGH-01 | M3-U4 | HITL_RESOLVED | **REJECTED** (REJECTED) | - |  |
| M3-EVT-M3-05B-HIGH-AFTER-REJECT | STU-M3-HIGH-01 | M3-U4 | HITL_INTERRUPT | **AWAITING_APPROVAL** (AWAITING_APPROVAL_DRAFT_ONLY) | True | 상반 학생 민재의 M3-U4 단원 채점 결과 70점 및 오답 문항 9번(최댓값_범위) 피드백에 따른 맞춤형  / 상반 학생(STU-M3-HIGH-01)의 M3-U4(이차함수와 그래프) 채점 점수 |
| M3-EVT-M3-05B-HIGH-AFTER-REJECT | STU-M3-HIGH-01 | M3-U4 | HITL_RESOLVED | **ASSIGNED** (APPROVED_NO_EXTERNAL_SEND) | - |  |
| M3-EVT-M3-06-LOW-PREREQ | STU-M3-LOW-01 | M3-U3 | HITL_INTERRUPT | **AWAITING_APPROVAL** (AWAITING_APPROVAL_DRAFT_ONLY) | True | STU-M3-LOW-01 학생은 하반이며 최근 채점 결과 45점으로 인수분해 풀이 및 근의 공식 오답이 누적 / STU-M3-LOW-01 학생은 하반이며 M3-U3(이차방정식) 단원의 채점 결과 |
| M3-EVT-M3-06-LOW-PREREQ | STU-M3-LOW-01 | M3-U3 | HITL_RESOLVED | **ASSIGNED_EDITED** (APPROVED_NO_EXTERNAL_SEND) | - |  |
| M3-EVT-M3-07-TOO-HARD-FEEDBACK | STU-M3-MID-01 | M3-U4 | HITL_INTERRUPT | **AWAITING_APPROVAL** (AWAITING_APPROVAL_DRAFT_ONLY) | True | 학생(STU-M3-MID-01)의 이차함수 평행이동 난이도 피드백('too_hard', 문항 M3H-U4-M / 중반 학생(STU-M3-MID-01)이 M3-U4(이차함수와 그래프) '이차함수 |
| M3-EVT-M3-07-TOO-HARD-FEEDBACK | STU-M3-MID-01 | M3-U4 | HITL_RESOLVED | **ASSIGNED** (APPROVED_NO_EXTERNAL_SEND) | - |  |
| M3-EVT-M3-07-TOO-HARD-FEEDBACK | - | - | kakao | **BLOCKED_DRAFT_ONLY** (BLOCKED_DRAFT_ONLY) | - | 메시지 발송은 사용자가 직접 지시할 때만 실행합니다. 초안만 유지합니다. |
| M3-EVT-M3-08-HOLD-FLOOR | STU-M3-LOW-01 | M3-U4 | HITL_INTERRUPT | **AWAITING_APPROVAL** (AWAITING_APPROVAL_DRAFT_ONLY) | True | 학생 피드백(too_hard) 반영 및 M3-U3 선수개념 연계, 하반 눈높이에 맞춘 개념 중심 2문항 보완 / 하반 학생(STU-M3-LOW-01)이 M3-U4 단원 'M3H-U4-E01' 문 |
| M3-EVT-M3-09-HOLD-CEILING | STU-M3-HIGH-01 | M3-U4 | HITL_INTERRUPT | **AWAITING_APPROVAL** (AWAITING_APPROVAL_DRAFT_ONLY) | True | STU-M3-HIGH-01 학생의 '응용 문제도 너무 쉬워요' 피드백을 반영하여 심화 응용(고1 선행 연계  / 학생(STU-M3-HIGH-01)이 기존 응용 문제(M3H-U4-H01)에 대해 |
| M3-EVT-M3-10-HOLD-AMBIGUOUS | STU-M3-MID-01 | M3-U3 | HITL_INTERRUPT | **AWAITING_APPROVAL** (AWAITING_APPROVAL_DRAFT_ONLY) | True | 학생이 서술형 풀이의 복잡성에 부담을 느껴 '혼합/모호함(mixed_or_ambiguous)' 피드백을 남겼 / 학생(STU-M3-MID-01, 중반)이 M3-U3 이차방정식 단원의 서술형/혼합 |
| M3-EVT-M3-11-HOLD-PENDING-CONFLICT | STU-M3-LOW-01 | M3-U2 | HITL_INTERRUPT | **AWAITING_APPROVAL** (AWAITING_APPROVAL_DRAFT_ONLY) | True | 학생 피드백(too_hard) 및 오답 누적에 따른 난이도 하향 조정 및 개념 보완 숙제 부여 / 하반 학생(STU-M3-LOW-01)이 M3-U2 인수분해 문항(M3H-U2-E0 |
| M3-EVT-M3-12-HOLD-MISSING-Q | STU-M3-MID-01 | M3-U4 | PRE_FILTER | **SILENT** (SILENT) | False | 직전과 동일한 난이도 피드백이므로 중복 조정하지 않습니다. / 해당 없음 (사전 필터 차단) |
