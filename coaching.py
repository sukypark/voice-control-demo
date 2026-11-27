"""Transparent, non-diagnostic task-specific feedback rules."""
import numpy as np


def analyze_goal(basic, stable, kind, target_dbfs, tolerance_db, target_seconds):
    """Target values are *relative digital* dBFS, not calibrated SPL.

    In power, use central active frame level to avoid treating spikes as success.
    In switch, compare two chronological halves of detected activity as a rough proxy;
    recordings should contain two intentional repetitions separated by a pause.
    """
    levels = np.asarray(basic['dbfs'], dtype=float)
    active = np.asarray(basic['activity'], dtype=bool)
    vals = levels[active]
    info = {'eligible': len(vals) >= 20, 'center_dbfs': None,
            'within_pct': None, 'delta_db': None, 'switch_db': None,
            'success': None, 'message': ''}
    if len(vals) < 20:
        info['message'] = '충분한 음성 활동이 검출되지 않았어요. 마이크와 주변 소음을 확인해 주세요.'
        return info
    center = float(np.median(vals))
    within = float(100 * np.mean(np.abs(vals - target_dbfs) <= tolerance_db))
    info.update(center_dbfs=round(center, 1), within_pct=round(within, 1),
                delta_db=round(center-target_dbfs,1))
    if kind == 'power':
        info['success'] = abs(center-target_dbfs) <= tolerance_db
        info['message'] = ('목표 범위에 가까운 음성이에요.' if info['success'] else
                           '목표 범위와 차이가 있어요. 편안한 발성으로 다시 시도해 보세요.')
    elif kind == 'endurance':
        ratio = stable.get('stability_pct')
        info['success'] = bool(basic['longest_s'] >= target_seconds and ratio is not None and ratio >= 70)
        info['message'] = ('시간과 강도 안정성의 연습 기준을 충족했어요.' if info['success'] else
                           '발성 지속시간과 강도 유지 상태를 함께 확인해 보세요.')
    elif kind == 'switch':
        half = len(vals)//2
        change = float(np.median(vals[half:]) - np.median(vals[:half]))
        info['switch_db'] = round(change,1)
        info['message'] = '두 구간의 강도 차이를 추정했어요. 의도한 조절 여부는 녹음을 듣고 확인해 주세요.'
    elif kind == 'awareness':
        info['message'] = '자기평가와 측정된 상대 강도를 비교해 보세요.'
    elif kind == 'echo':
        info['message'] = '상대 강도만으로 문장 명료도를 평가할 수 없어요. 치료사가 듣고 확인해 주세요.'
    else:
        info['message'] = '녹음한 발성을 재생하고 음질 관련 지표를 참고해 보세요.'
    return info
