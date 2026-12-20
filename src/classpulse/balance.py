"""Read-only, deterministic scope and blueprint checks; never sends messages."""
from collections import Counter
from datetime import date, timedelta
import hashlib
import json
import math


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def evaluate_pack(pack, scope_version=1):
    matches = [s for s in pack["scopes"] if s["version"] == scope_version]
    if len(matches) != 1 or type(scope_version) is not int:
        raise ValueError("시험범위 버전이 없거나 중복입니다.")
    scope = matches[0]
    allowed = set(scope["unit_ids"])
    known = set(pack["units"])
    if not allowed or not allowed <= known:
        raise ValueError("시험범위에 알 수 없는 단원이 있거나 범위가 비어 있습니다.")
    policy = pack["policy"]
    if (not finite_number(policy['tolerance']) or not 0 <= policy["tolerance"] <= 1
            or type(policy['target_count']) is not int or policy['target_count'] <= 0
            or not finite_number(policy['target_points']) or policy['target_points'] <= 0
            or not finite_number(policy['max_minutes']) or policy['max_minutes'] <= 0):
        raise ValueError("유효하지 않은 균형 기준")
    catalog = {q["id"]: q for q in pack["questions"]}
    if len(catalog) != len(pack["questions"]):
        raise ValueError("문항 카탈로그 ID 중복")
    included, excluded, warnings, seen = [], [], [], set()

    def warn(code, **details):
        warnings.append({"code": code, **details})

    for qid in pack["selected_question_ids"]:
        if qid in seen:
            warn("DUPLICATE_QUESTION", question_id=qid)
            continue
        seen.add(qid)
        q = catalog.get(qid)
        if not q:
            warn("MISSING_QUESTION", question_id=qid)
            continue
        units = set(q.get("unit_ids", []))
        if (not units or not units <= known or q.get("primary_unit") not in units
                or q.get("difficulty") not in {"easy", "medium", "hard"}
                or q.get("type") not in {"short", "constructed"}
                or not finite_number(q.get("points")) or q["points"] <= 0
                or not finite_number(q.get("minutes")) or q["minutes"] <= 0):
            warn("INVALID_METADATA", question_id=qid)
            continue
        if not units <= allowed:
            excluded.append({"question_id": qid, "outside_units": sorted(units-allowed), "source": scope["source"]})
        else:
            included.append(q)
    if excluded:
        warn("OUT_OF_SCOPE", question_ids=[q["question_id"] for q in excluded])
    n = len(included)
    if n != policy["target_count"]:
        warn("QUESTION_COUNT", actual=n, target=policy["target_count"], shortage=max(0, policy["target_count"]-n))
    distributions = {}
    for field, weights in [("primary_unit", policy["unit_weights"]), ("difficulty", policy["difficulty_weights"]), ("type", policy["type_weights"])]:
        if field == "primary_unit":
            if not allowed <= set(weights):
                raise ValueError("범위 내 단원별 목표 가중치가 필요합니다.")
            weights = {k: weights[k] for k in allowed}
        valid_labels = known if field == 'primary_unit' else ({'easy','medium','hard'} if field == 'difficulty' else {'short','constructed'})
        if not set(weights) <= valid_labels or not weights or any(not finite_number(v) or v < 0 for v in weights.values()) or sum(weights.values()) <= 0:
            raise ValueError("유효하지 않은 목표 가중치")
        counts = Counter(q[field] for q in included)
        distributions[field] = dict(counts)
        for label in sorted(set(weights) | set(counts)):
            target = weights.get(label, 0) / sum(weights.values())
            actual = counts[label]/n if n else 0
            if abs(actual-target) > policy["tolerance"] + 1e-9:
                warn("BALANCE", dimension=field, label=label, actual_count=counts[label], actual_ratio=round(actual, 4), target_ratio=round(target, 4))
    points = sum(q["points"] for q in included)
    minutes = sum(q["minutes"] for q in included)
    if points != policy["target_points"]:
        warn("POINT_TOTAL", actual=points, target=policy["target_points"])
    if minutes > policy["max_minutes"]:
        warn("TIME_BUDGET", actual=minutes, maximum=policy["max_minutes"])
    deadline = date.fromisoformat(pack["exam"]["exam_date"])-timedelta(days=14)
    if date.fromisoformat(scope["as_of"]) > deadline:
        warn("LATE_REVISION", deadline=deadline.isoformat(), action="배포 전 수정·재검토 우선 처리")
    fingerprint = hashlib.sha256(json.dumps({"pack": pack, "version": scope_version}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return {"exam_id": pack["exam"]["exam_id"], "scope_version": scope_version,
            "input_sha256": fingerprint, "source": scope["source"],
            "included_question_ids": [q["id"] for q in included], "excluded": excluded,
            "distributions": distributions, "total_points": points, "estimated_minutes": minutes,
            "ready_deadline": deadline.isoformat(), "warnings": warnings,
            "balance_status": "WARNING" if warnings else "PASS",
            "approval": "PENDING_TEACHER_REVIEW", "external_action": "NONE"}
