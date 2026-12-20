# 공고 평가기준 충족 점검

| 기준 | 현재 충족 상태 | 구현 증거 | 남은 보완 |
| --- | --- | --- | --- |
| 실제 유용성 30 | 부분 충족 → 핵심 MVP 구현 중 | 학교별 기출·예상문제 세트와 가상 보조 선생님 업무표를 생성 | 실제 Drive 파일 파서와 학생 전달용 링크 연결 |
| 판단 정확성 25 | 부분 충족 | `canonical_exam_key` 중복 침묵, 범위·학생 위험도 기반 우선순위 | 해결된 문제 세트와 범위 변경 재검증 테스트 추가 |
| 작업 완수 20 | 부분 충족 | `replay_langchain_agent.py`가 LangChain 읽기 도구 4개를 호출하고 업무표·연습 세트·trace까지 재생, `create_deep_agent` 그래프 구성 테스트 통과 | `GOOGLE_API_KEY` 설정 후 실제 모델 호출 재현 |
| 개인화 15 | 충족 | 학생별 미학습·취약 단원에 따라 기출 세트와 업무 우선순위가 달라짐 | 선생님별 선호 작업량 반영 |
| 통제·추적 10 | 부분 충족 | 실행 장부, 근거 파일, tool call, 승인·거절 스크립트 | 실제 Kakao provider 응답·취소 webhook 연결 |

## 현재 재현 명령

```text
python scripts/replay_event.py events/001_exam_scope_created.json
python scripts/replay_event.py events/002_duplicate_exam_scope.json
python scripts/replay_langchain_agent.py events/001_exam_scope_created.json outputs/langchain_demo
python scripts/approve_plan.py PLAN-MATH-MID-2027-01-1 approve
```

첫 번째 실행은 연습 세트·업무 일정표·교사용 초안을 만들고, 두 번째 실행은 `SILENT`가 된다. 세 번째 실행은 자료 조회부터 결과까지의 LangChain trace를 생성한다. 카카오 payload는 검증과 총괄 선생님 승인 이후에만 생성된다.
