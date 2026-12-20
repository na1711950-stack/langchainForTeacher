# LangChain·Deep Agents 연결 방안

## 현재 구현

`src/classpulse/langchain_agent.py`는 LangChain의 `@tool`로 다음 읽기 도구를 등록한다.

```text
get_exam_scope
search_drive_exam_materials
read_drive_question_catalog
get_student_state
```

`replay_langchain_agent.py`는 이 도구들을 실제로 순서대로 호출하고, 각 호출의 입력·결과 요약·최종 업무 계획을 하나의 trace 파일로 저장한다.

```text
python scripts/replay_langchain_agent.py events/001_exam_scope_created.json outputs/langchain_demo
```

## 핵심 재현 장면

```text
1. 시험범위 조회
2. 해당 학교·수학 Drive 자료 조회
3. 기출 문제 카탈로그 조회
4. 학생별 진도·취약 상태 조회
5. 기출·변형문제 세트와 가상 보조 선생님 업무표 생성
6. trace 저장
```

이 실행은 외부 API나 LLM 키가 없어도 재현된다. 따라서 제출 영상에서 같은 입력을 반복해도 동일한 결과와 도구 호출 순서를 보여줄 수 있다.

## 실제 Deep Agents 전환 지점

현재 환경에는 `langchain`, `langgraph`, `deepagents`가 설치되어 있다. API 키가 없는 로컬 재현에서는 동일한 읽기 도구 계약을 사용하는 결정적 LangChain replay를 사용하고, 운영 실행에서는 아래 `create_deep_agent` 그래프를 사용한다.

운영 연결 시에는 같은 도구 목록을 Deep Agents의 `create_deep_agent`에 주입한다.

실제 모델 실행은 API 키를 설정한 뒤 다음 명령으로 재현한다.

```text
python scripts/run_deep_agent.py events/001_exam_scope_created.json
```

결과는 `outputs/traces/deep_agent_live_result.json`에 저장되며, 이 실행에서도 Agent는 발송하지 않고 총괄 선생님 승인 대기로 끝난다.

```python
from deepagents import create_deep_agent

agent = create_deep_agent(
    model=production_model,
    tools=list(_tool_bundle().values()),
    system_prompt="""
    시험범위와 원문 자료를 먼저 읽고, 범위 밖 문제를 제외하라.
    실제 기출과 생성 변형문제를 구분하고 출처를 반드시 남겨라.
    시험 15일 전까지 개념 정리를 끝내고, 시험 14일 전부터 시험 1일 전까지 문제 제작·조합·검토를 완료하라.
    결과는 연습 세트와 가상 보조 선생님 업무표로 구조화하라.
    외부 발송은 하지 말고 총괄 선생님 승인 대기로 끝내라.
    """,
)
```

## 도구를 읽기 전용으로 제한하는 이유

- Agent는 Drive 파일, 학생 진도, 시험범위만 읽는다.
- 문제 세트 저장과 업무 배정은 서버가 수행한다.
- 카카오 발송은 총괄 선생님 승인 이후의 별도 워크플로만 수행한다.
- 모든 도구 호출은 `outputs/langchain_demo/traces/`에 남긴다.
