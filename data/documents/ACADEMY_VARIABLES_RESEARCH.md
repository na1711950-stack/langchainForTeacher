# ClassPulse 학원 시험 알림 변수 조사

## 결론

학생에게 알림을 보낼지 결정하는 핵심은 점수 하나가 아니다. `학교`, `시험범위`, `시험일까지 남은 기간`, `단원별 학습 상태`, `최근 알림 이력`, `수신 가능 상태`를 함께 봐야 한다.

## MVP 필수 변수

```text
exam_date
school_id
school_name
scope_version
scope_units
student_id
class_id
notification_consent
contact
attempt_count
correct_rate
last_studied_at
status
days_to_exam
dedupe_key
last_sent_at
teacher_approval
delivery_status
provider_message_id
error_code
```

## 실제 판정 예시

| 상황 | 판정 |
| --- | --- |
| 학교별 수학 범위에 포함됐지만 풀이 0건 | `NOT_STARTED` |
| 최근 3회 정답률 60% 미만 | `WEAK` |
| 시험 3일 전이고 미학습 단원 존재 | `HIGH_PRIORITY` |
| 최근 7일 안에 같은 알림 발송 | `SILENT_DUPLICATE` |
| 범위 버전이 이전과 동일하고 학생 상태도 동일 | `NO_CHANGE` |
| 수신 동의·연락처 없음 | `HOLD` |
| 같은 `school_id`가 입력 목록에 여러 번 존재 | 학교 기준으로 1회만 처리 |
| 카카오 API 쿼터·권한·템플릿 검증 실패 | `HOLD_PROVIDER_ERROR` |

## MVP에서 제외할 변수

출결률, 과제 제출, 학생 선호 시간, 보호자 수신 구분, 최근 점수 추세는 유용하지만 일주일 MVP의 핵심 판단에는 넣지 않는다. 먼저 `school_id + exam_id + scope_version + student_id + unit_id`를 정확히 연결한다.

## 카카오 발송 관련 변수

카카오톡 메시지 API는 서비스 사용자와 친구 관계, 수신자 식별자, 사용 권한 및 쿼터를 고려해야 한다. 따라서 단순히 전화번호만 저장하는 구조로 실제 API를 호출하지 않는다. [카카오톡 메시지 API 이해하기](https://developers.kakao.com/docs/ko/kakaotalk-message/common), [카카오톡 메시지 REST API](https://developers.kakao.com/docs/ko/kakaotalk-message/rest-api)

실제 발송 어댑터는 다음 결과를 저장한다.

```json
{
  "provider": "kakao_alimtalk",
  "template_code": "ACADEMY_STUDY_REMINDER_01",
  "recipient_ref": "student_or_guardian_ref",
  "status": "SENT_SIMULATED",
  "provider_message_id": null,
  "error_code": null,
  "sent_at": "2026-12-13T18:00:00+09:00"
}
```
