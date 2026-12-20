# ClassPulse 구조도

## 전체 구조

```mermaid
flowchart LR
  I[입력 채널\n선생님·학생·캘린더·카카오·Drive] --> C[수집 어댑터]
  C --> L[실행 장부\nevent_log / source_registry / state_history]
  L --> G{사전차단}
  G -->|SILENT| S[침묵 기록]
  G -->|HOLD| H[선생님 확인 대기]
  G -->|PROCESS| R[원문 재확인]
  R --> A[LangChain Deep Agents]
  A --> T[Drive·학생·시험범위 읽기 도구]
  T --> P[기출·예상/변형문제 세트 초안]
  P --> V[서버 검증\n출처·범위·정답·중복]
  V -->|실패| H
  V -->|통과| AP[총괄 선생님 승인]
  AP -->|거절/수정| H
  AP -->|승인| K[KakaoNotifier\nmock/real]
  K --> O[연습 세트·알림·trace 저장]
```

## 폴더와 책임

```text
src/
├── ingest/          # 입력 채널별 수집·원문 보존
├── ledger/          # event_log, source_registry, state_history
├── filters/         # 사전차단과 dedupe
├── tools/           # Drive·시험·학생 조회 도구
├── agent/           # Deep Agents 판단과 구조화 출력
├── validation/      # 서버 검증
├── workflow/        # 총괄 선생님 승인·거절
├── outputs/         # practice_set과 Kakao payload 생성
└── trace/           # 실행별 근거·도구 호출·결과 기록
```

## 실행 시퀀스

```mermaid
sequenceDiagram
  participant Source as 입력원
  participant Ingest as 수집기
  participant Ledger as 장부
  participant Gate as 사전차단
  participant Agent as Deep Agents
  participant Server as 서버검증
  participant Teacher as 총괄 선생님
  participant Kakao as 카카오
  Source->>Ingest: 시험범위/파일/학생 요청
  Ingest->>Ledger: 원문·revision·source 저장
  Ledger->>Gate: 이전 상태·dedupe 조회
  Gate-->>Ledger: SILENT/HOLD 또는 PROCESS
  Gate->>Agent: 최신 원문과 읽기 도구 제공
  Agent->>Server: 문제 세트 초안·근거 제출
  Server-->>Teacher: 검증된 연습 세트와 카카오 초안
  Teacher->>Server: 승인/수정/거절
  Server->>Kakao: 승인된 payload만 발송
  Kakao-->>Ledger: 메시지 ID·성공/실패 저장
```
