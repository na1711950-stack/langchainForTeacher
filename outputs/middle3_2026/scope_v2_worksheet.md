# 중3 1학기 수학 — 범위 v2

전 문항은 프로토타입용 자체 작성 예제. 실제 학교 기출 아님. 난도는 임시 라벨이며 교사 검토 필요.

교사 검토 전 초안 / 외부 발송 없음

검토 완료 목표: 2026-06-22

## 문제

1. [Q05, 5점] x²-5x+6=0을 푸시오.

2. [Q06, 5점] 2x²+3x-2=0을 푸시오.

3. [Q09, 5점] y=2(x-1)²+3의 꼭짓점과 축의 방정식을 구하시오.

4. [Q10, 5점] 꼭짓점이 (2,-1)이고 점 (0,7)을 지나는 이차함수를 구하고, 그 그래프의 y축과의 교점을 설명하시오.

## 정답·해설 (교사용)

- Q05: x=2 또는 x=3 — (x-2)(x-3)=0.

- Q06: x=1/2 또는 x=-2 — (2x-1)(x+2)=0.

- Q09: 꼭짓점 (1,3), 축 x=1 — y=a(x-p)²+q의 꼭짓점은 (p,q)이다.

- Q10: y=2(x-2)²-1, 교점 (0,7) — 7=4a-1이므로 a=2. x=0을 대입하면 y=7.

## 경고 및 제외 근거

```json
{
  "excluded": [
    {
      "question_id": "Q07",
      "outside_units": [
        "APPLICATION"
      ],
      "source": "가상 학교 정정 공지 v2: 이차방정식 활용 제외"
    },
    {
      "question_id": "Q08",
      "outside_units": [
        "APPLICATION"
      ],
      "source": "가상 학교 정정 공지 v2: 이차방정식 활용 제외"
    }
  ],
  "warnings": [
    {
      "code": "OUT_OF_SCOPE",
      "question_ids": [
        "Q07",
        "Q08"
      ]
    },
    {
      "code": "QUESTION_COUNT",
      "actual": 4,
      "target": 6,
      "shortage": 2
    },
    {
      "code": "BALANCE",
      "dimension": "difficulty",
      "label": "easy",
      "actual_count": 2,
      "actual_ratio": 0.5,
      "target_ratio": 0.3333
    },
    {
      "code": "POINT_TOTAL",
      "actual": 20,
      "target": 30
    },
    {
      "code": "LATE_REVISION",
      "deadline": "2026-06-22",
      "action": "배포 전 수정·재검토 우선 처리"
    }
  ]
}
```
