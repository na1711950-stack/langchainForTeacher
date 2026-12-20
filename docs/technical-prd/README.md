# ClassPulse 기술 설계 문서

이 폴더는 학원 수학 선생님이 학교별 내신 시험범위에 맞춰 실제 기출과 기출 기반 예상·변형문제를 준비하는 MVP의 실행 구조를 정의한다.

## 문서 목록

- [`TECHNICAL_PRD.md`](TECHNICAL_PRD.md): 수집부터 카카오 안내까지의 전체 기술 PRD
- [`ARCHITECTURE.md`](ARCHITECTURE.md): 컴포넌트 구조와 데이터 흐름도
- [`DATA_CONTRACT.md`](DATA_CONTRACT.md): 이벤트, 상태 이력, 문제 세트, 알림 계약
- [`STATE_MACHINE.md`](STATE_MACHINE.md): 중복·보류·승인·발송 상태 전이
- [`EVALUATION_CHECK.md`](EVALUATION_CHECK.md): 대회 평가기준별 충족 상태와 재현 명령
- [`LANGCHAIN_DEEP_AGENTS.md`](LANGCHAIN_DEEP_AGENTS.md): LangChain 도구 연결과 Deep Agents 전환 지점

## 핵심 원칙

1. 수집기는 원문을 저장하지만 판단하지 않는다.
2. 장부는 회계 장부가 아니라 이벤트·이전 상태·처리 결과를 재현하는 실행 이력이다.
3. 사전차단은 LLM보다 먼저 실행해 중복·범위 밖·해결 건을 조용히 종료한다.
4. LLM은 기출 검색 결과와 학생 상태를 바탕으로 연습 세트를 구성하되, 출처를 만들지 않는다.
5. 서버 검증이 통과한 결과만 총괄 선생님 승인 화면으로 올린다.
6. 카카오 발송은 승인 이후에만 실행하며, MVP에서는 동일 payload의 mock 발송으로 재현한다.
