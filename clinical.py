"""Additional transparent, non-diagnostic clinical-practice metrics."""
import numpy as np

PROFILES = {
    '운동저하형 (파킨슨병 등)': {
        'description': '작아지는 목소리와 발화 후반부 강도 저하를 중심으로 연습합니다.',
        'primary': ['power', 'endurance', 'awareness', 'echo'],
        'cue': '충분히 또렷하게, 목에 무리가 없는 범위에서 끝까지 이어 말해요.',
    },
    '운동실조형': {
        'description': '무조건 크게 말하기보다 목표 범위에 맞추기와 안정성을 강조합니다.',
        'primary': ['power', 'switch', 'endurance', 'echo'],
        'cue': '갑작스럽게 커지지 않도록 일정하고 편안한 크기로 말해요.',
    },
    '이완형': {
        'description': '발성 피로와 호흡-발성 협응을 고려해 편안한 지속을 연습합니다.',
        'primary': ['endurance', 'awareness', 'echo', 'quality'],
        'cue': '무리하게 소리를 키우지 않고 편안한 호흡으로 이어 말해요.',
    },
    '기타 / 개별 설정': {
        'description': '치료사가 평가에 따라 목표와 과제 구성을 조정합니다.',
        'primary': ['endurance', 'power', 'echo'],
        'cue': '편안한 목소리로 천천히 연습해요.',
    },
}


def training_summary(basic, target_dbfs, tolerance_db):
    """Summary from level-based activity frames (not validated phonation segmentation)."""
    db = np.asarray(basic['dbfs'], dtype=float)
    active = np.asarray(basic['activity'], dtype=bool)
    values = db[active]
    if len(values) < 20:
        return {'within_pct': None, 'overshoot_pct': None, 'undershoot_pct': None,
                'last_half_change_db': None, 'clipped': basic['clipping_fraction'] >= .005}
    half = len(values) // 2
    return {
        'within_pct': round(float(100 * np.mean(np.abs(values-target_dbfs) <= tolerance_db)), 1),
        'overshoot_pct': round(float(100 * np.mean(values > target_dbfs + tolerance_db)), 1),
        'undershoot_pct': round(float(100 * np.mean(values < target_dbfs - tolerance_db)), 1),
        'last_half_change_db': round(float(np.median(values[half:])-np.median(values[:half])), 1),
        'clipped': basic['clipping_fraction'] >= .005,
    }


def baseline_comparison(comfortable, cued):
    """Compare two recordings from the same microphone configuration."""
    a, b = comfortable.get('median_dbfs'), cued.get('median_dbfs')
    return None if a is None or b is None else round(float(b-a), 1)


def self_assessment_agreement(rating, delta, tolerance):
    """Pedagogic agreement only, not a validated perceptual accuracy measure."""
    if delta is None or rating not in {'작았어요', '적절했어요', '너무 컸어요'}:
        return None
    actual = '작았어요' if delta < -tolerance else ('너무 컸어요' if delta > tolerance else '적절했어요')
    return rating == actual
