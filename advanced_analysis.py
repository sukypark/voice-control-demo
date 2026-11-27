"""Extra acoustic indicators. Educational research prototype; not diagnostic."""
import io
import math
import numpy as np
import soundfile as sf


def stability_metrics(basic, tolerance_db=3.0):
    """Relative level consistency within the longest detected activity bout.

    Computes the proportion of 10-ms windows inside the longest contiguous
    activity bout that fall within +/- tolerance_db of that bout's median dBFS.
    Does not measure pitch, roughness, or clinical voice stability.
    """
    db = np.asarray(basic["dbfs"], dtype=float)
    active = np.asarray(basic["activity"], dtype=bool)
    times = np.asarray(basic["times"], dtype=float)
    answer = dict(stability_pct=None, stability_median_dbfs=None,
                  stability_spread_db=None, stability_n=0,
                  stability_times=[], stability_levels=[], stability_mask=[],
                  stability_status="분석할 만큼 충분한 연속 음성 활동이 없어요.")
    if not (len(db) == len(active) == len(times)) or len(db) == 0:
        return answer
    if not np.isfinite(db).all():
        return answer
    indices = np.flatnonzero(active)
    if not indices.size:
        return answer
    # Match the 150-ms gap-bridging approach in v5.1 activity analysis.
    hop = float(np.median(np.diff(times))) if len(times) > 1 else .01
    max_gap = max(1, round(.15 / max(hop, 1e-4)))
    bouts = np.split(indices, np.where(np.diff(indices) > max_gap)[0] + 1)
    bout = max(bouts, key=len)
    if len(bout) < max(60, round(.6 / max(hop, .001))):
        return answer
    segment = np.arange(bout[0], bout[-1] + 1)
    # Count inactive windows in the interpolated gaps as unstable.
    voiced = active[segment]
    center = float(np.median(db[segment][voiced]))
    within = voiced & (np.abs(db[segment] - center) <= float(tolerance_db))
    if np.sum(voiced) < 60:
        return answer
    actual = db[segment][voiced]
    result = 100.0 * float(np.mean(within))
    answer.update(
        stability_pct=round(result, 1),
        stability_median_dbfs=round(center, 1),
        stability_spread_db=round(float(np.percentile(actual, 90) - np.percentile(actual, 10)), 1),
        stability_n=int(len(segment)),
        stability_times=times[segment].tolist(),
        stability_levels=db[segment].tolist(),
        stability_mask=within.tolist(),
        stability_status="분석 완료: 가장 긴 음성 활동 구간의 상대 강도 변동",
    )
    return answer


def quality_metrics(wav_bytes, pitch_floor=75, pitch_ceiling=500):
    """Exploratory Praat metrics, only for sufficiently long sustained vowels.

    F0 / HNR are estimated with Parselmouth. Jitter and shimmer are returned
    only if an adequate voiced track is detected; invalid outputs -> None.
    Input: mono/stereo PCM WAV under 30s (enforced upstream).
    """
    result = dict(
        f0_median_hz=None, f0_range_hz=None, hnr_db=None,
        jitter_local_pct=None, shimmer_local_pct=None,
        voiced_fraction=None, quality_status="측정할 수 없음", quality_warning="",
    )
    try:
        import parselmouth
        from parselmouth.praat import call
    except ImportError:
        result["quality_status"] = "Parselmouth 미설치"
        result["quality_warning"] = "PowerShell에서 pip install praat-parselmouth 명령을 실행해 주세요."
        return result
    try:
        audio, sr = sf.read(io.BytesIO(wav_bytes), dtype="float64", always_2d=True)
        mono = audio.mean(axis=1)
        duration = len(mono) / sr
        if not 1.5 <= duration <= 30 or np.max(np.abs(mono)) < .005:
            result["quality_status"] = "짧거나 너무 작은 신호"
            result["quality_warning"] = "편안한 모음 /아/를 약 3~5초 이상 녹음해 주세요."
            return result
        # Only stable-vowel recordings should be submitted to this panel.
        sound = parselmouth.Sound(mono, sampling_frequency=sr)
        pitch = sound.to_pitch_ac(time_step=.01, pitch_floor=pitch_floor, pitch_ceiling=pitch_ceiling)
        values = np.asarray(pitch.selected_array["frequency"])
        valid = values[np.isfinite(values) & (values > 0)]
        voiced_fraction = len(valid) / max(1, len(values))
        result["voiced_fraction"] = round(float(voiced_fraction) * 100, 1)
        if len(valid) < 50 or voiced_fraction < .55:
            result["quality_status"] = "유효한 음도 추정이 충분하지 않음"
            result["quality_warning"] = "기식성·불규칙 음성에서는 자동 음도 추정이 실패할 수 있어요."
            return result
        result["f0_median_hz"] = round(float(np.median(valid)), 1)
        result["f0_range_hz"] = round(float(np.percentile(valid, 90) - np.percentile(valid, 10)), 1)
        hnr = sound.to_harmonicity_cc(time_step=.01, minimum_pitch=pitch_floor)
        harmonic_values = np.asarray(hnr.values).ravel()
        harmonic_values = harmonic_values[np.isfinite(harmonic_values) & (harmonic_values > -150)]
        if len(harmonic_values) >= 10:
            result["hnr_db"] = round(float(np.median(harmonic_values)), 1)
        # Jitter / shimmer: exploratory, require coherent near-periodic pulse train.
        # These measures are unreliable in severely dysphonic / connected speech.
        if voiced_fraction >= .85 and duration >= 2.0:
            try:
                pp = call(sound, "To PointProcess (periodic, cc)", pitch_floor, pitch_ceiling)
                jit = float(call(pp, "Get jitter (local)", 0, 0, 0.0001, .02, 1.3))
                shim = float(call([sound, pp], "Get shimmer (local)", 0, 0, 0.0001, .02, 1.3, 1.6))
                if np.isfinite(jit) and 0 <= jit <= 1:
                    result["jitter_local_pct"] = round(jit * 100, 3)
                if np.isfinite(shim) and 0 <= shim <= 1:
                    result["shimmer_local_pct"] = round(shim * 100, 3)
            except Exception:
                pass
        result["quality_status"] = "탐색적 분석 완료"
        result["quality_warning"] = (
            "주파수 범위 설정, 마이크, 녹음 품질 및 병적 음성에 따라 값이 크게 달라집니다. "
            "음질 중증도나 진단으로 해석하지 마세요."
        )
    except Exception as exc:
        result["quality_status"] = "음질 분석 불가"
        result["quality_warning"] = f"분석 중 예외: {type(exc).__name__}"
    return result
