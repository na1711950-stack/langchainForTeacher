# Tests

```text
python -m unittest discover -s tests -p "test_*.py" -v
```

검증 범위:

- 시험범위 입력이 학생별 연습 세트와 가상 보조 선생님 업무표를 생성하는지
- 동일 시험범위 재입력이 `SILENT`가 되는지
- 실제 기출과 생성 변형문제가 서로 다른 목록으로 보존되는지
