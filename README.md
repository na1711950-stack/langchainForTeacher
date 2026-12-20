# ClassPulse

학원 수학 선생님이 담당 학생들의 학교별 내신 시험범위를 관리하면, Google Drive의 해당 학교 기출과 기출 기반 예상·변형문제를 범위에 맞춰 구성하고 학생별 연습 세트와 카카오 안내 초안을 준비하는 교사용 에이전트입니다.

구체적인 공고 요건별 구현 순서는 [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)에 정리했습니다.
수집부터 장부·사전차단·Deep Agents·서버검증·승인 후 카카오까지의 기술 구조는 [`docs/technical-prd/`](docs/technical-prd/)에 정리했습니다.

## 대표 데모

```text
선생님이 학교별 내신 수학 시험범위를 직접 등록하거나
학생이 직접 요청하거나
선생님·학생 직접 요청, 공유 캘린더·학생 카카오톡에서 시험범위 수신
→ 입력과 학생별 이전 상태·알림 이력 저장
→ Google Drive 기출·해설 자료 조회
→ 시험범위에 맞는 실제 기출·기출 기반 예상·변형문제 세트 구성
→ 중복·범위 밖·기해결 건 사전 차단
→ 학생별 풀이·오답·출석 자료 조회
→ 원문 재확인
→ 시험범위 중 미학습·취약 단원 판정
→ 학생별 연습 세트·학습 안내와 카카오 알림 초안 생성
→ 근거 검증
→ 선생님 승인 후 발송 시뮬레이션
```

## MVP 범위

- 선생님 1명, 반 1개, 시험 1개
- 학교별 수학 시험범위 단원 등록
- 학생별 단원별 풀이 결과와 마지막 학습일 조회
- 특정 단원을 아직 풀지 않았거나 반복해서 틀린 학생 감지
- 시험범위에 맞는 실제 기출 문제와 기출 기반 예상·변형문제 세트 구성
- 학생별 연습 세트와 카카오 알림 문구 생성
- 같은 알림 재발송 방지
- 같은 학교가 중복 입력되면 학교 단위로 한 번만 처리
- 입력·참조 근거·판정·승인 결과 trace 기록
- 선생님 승인 전에는 실제 발송·학생 상태 변경 금지

카카오 발송은 `KakaoNotifier` 어댑터로 분리합니다. 기본 `KAKAO_MODE=mock`은 payload와 발송 결과를 로컬에 저장하고, 계정·템플릿·API 자격이 준비되면 `KAKAO_MODE=real`에서 실제 알림톡/비즈메시지 제공사 API를 호출합니다. 일반 카카오톡 메시지 API는 별도 사용자 권한·친구 관계가 필요하므로 학원 공지의 기본 경로로 사용하지 않습니다.

## 폴더 구조

- `data/academy/`: 선생님, 반, 학생, 시험범위, 풀이 샘플, 문제 카탈로그
- `data/academy/virtual_teachers.json`: 기출 큐레이터·변형문제 담당 가상 보조 선생님과 작업량
- `data/documents/ACADEMY_VARIABLES_RESEARCH.md`: 학원·시험·학생·카카오 발송 변수 조사
- `events/`: 시험범위 등록·풀이 결과 이벤트
- `src/`: 범위 필터, 학생 위험도 판정, LangChain 도구, Agent, 알림 payload
- `docs/technical-prd/`: 기술 PRD, 전체 구조도, 데이터 계약, 상태 전이
- `outputs/`: 연습 세트, 카카오 알림 초안, 교사용 요약, 승인·발송 로그
- `tests/`: 미학습 단원, 반복 오답, 중복 알림, 승인 시나리오

## 빠른 시작 (설치 및 실행)

```bash
git clone https://github.com/na1711950-stack/langchainForTeacher.git
cd langchainForTeacher
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# 3분 시연용 로컬 웹 대시보드 실행
python scripts/web_demo.py
```

## 현재 로컬 재생

```text
python scripts/replay_event.py events/001_exam_scope_created.json
python scripts/replay_event.py events/002_duplicate_exam_scope.json
python scripts/approve_plan.py PLAN-MATH-MID-2027-01-1 approve
python scripts/approve_plan.py PLAN-MATH-MID-2027-01-1 reject|cancel
```

## ClassBridge M3 (2026 중3 상·중·하 반 맞춤형 숙제 에이전트) 실행 명령어

```powershell
# 1. 단위 · 통합 테스트 (전체)
python -m unittest discover -s tests -v

# 2. 3분 시연용 로컬 웹 대시보드 (자동 감시 폴링)
python scripts/web_demo.py

# 3. 골든 시나리오 일괄 재생 (오프라인 / 실 LLM)
python scripts/replay_m3_homework.py --demo
python scripts/replay_m3_homework.py --demo --model google_genai:gemini-3.5-flash-lite

# 4. Anthropic 스타일 회귀·역량 평가 (pass@3 / pass^3)
python scripts/eval_m3_agent.py --k 3 --model google_genai:gemini-3.5-flash-lite

# 5. 제출 전 API 키/토큰 누출 보안 점검
python scripts/check_submission_clean.py
```

승인 전 생성 문제의 출처·범위·정답 검증이 끝나지 않으면 `HOLD`로 멈추며, 거절·취소는 실행 장부와 승인 이력에 기록한다.

이전 자격증·패션 데이터는 보관 자료이며 현재 실행 경로에서는 사용하지 않습니다.
