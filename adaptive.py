"""Transparent, clinician-supervised adaptive target rules."""


def assess_trial(result, target, tolerance_pct, effort, fatigue, task):
    if task != "Voice Endurance":
        return "해당 없음"
    if result.get("longest_s", 0) < 0.6 or result.get("clipping_fraction", 0) > .01:
        return "판정 보류"
    if effort == "평가하지 않음" or fatigue == "평가하지 않음":
        return "판정 보류"
    if effort == "뚜렷함" or fatigue == "높음":
        return "휴식·재평가"
    stability = result.get("stability_pct")
    if stability is None:
        return "판정 보류"
    if result["longest_s"] >= target and stability >= tolerance_pct and result.get("interruptions", 0) == 0:
        return "목표 충족"
    return "추가 연습"


def recommend_target(records, target, min_target=2, max_target=15):
    """3 same-target, chronological saved endurance trials; clinician gate.

    - Three '목표 충족' -> +1s
    - Three '추가 연습' -> -1s
    - Any withheld / fatigue / irregular result -> no change
    """
    comparable = [r for r in records if r.get("task") == "Voice Endurance" and r.get("target_s") == target]
    tail = comparable[-3:]
    if len(tail) < 3:
        return None, "같은 목표의 저장된 수행이 3회 필요해요."
    statuses = [r.get("status") for r in tail]
    if statuses == ["목표 충족"] * 3:
        proposal = min(max_target, target + 1)
        return (proposal if proposal != target else None), "3회 연속 목표 충족: +1초 제안"
    if statuses == ["추가 연습"] * 3:
        proposal = max(min_target, target - 1)
        return (proposal if proposal != target else None), "3회 연속 추가 연습: -1초 제안"
    return None, "수행이 혼합되었거나 재평가가 필요하여 목표를 유지해요."
