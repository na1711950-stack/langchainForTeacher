# Source implementation plan

구현 순서는 다음과 같습니다.

1. `scope_filter`: 시험범위 버전과 범위 밖 단원 검사
2. `input_adapters`: 선생님 요청·학생 요청·공유 캘린더·카카오 봇·Google Drive 이벤트 정규화
3. `academy_tools`: 학교·반·학생·단원 진도·알림 이력 조회
4. `drive_tools`: 학교·연도·중간/기말·수학 기준 Drive 기출·해설 조회
5. `study_agent`: LangChain/Deep Agents 학생별 위험도·다음 행동 판단
6. `notification_builder`: 학생별 카카오 알림 초안·학습 체크리스트 생성
7. `kakao_notifier`: `mock` payload 저장 또는 실제 알림톡/비즈메시지 API 호출
8. `hitl_store`: 선생님 승인 후 발송 결과와 상태 저장
9. `trace_logger`: 도구 호출·근거·판정·API 응답·결과 기록

Agent가 직접 파일이나 상태를 임의로 바꾸지 않도록 조회 도구와 승인 후 쓰기 도구를 분리한다.

실제 발송 어댑터는 API 키를 코드에 넣지 않고 `KAKAO_MODE`, 제공사 URL, 템플릿 코드, 인증 토큰을 환경변수로 받는다. 키가 없으면 자동으로 mock 모드에서 멈춘다.
