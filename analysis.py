"""VoiceBridge educational acoustic indicators; not a diagnostic measurement."""
import io
import numpy as np
import soundfile as sf
from scipy.ndimage import median_filter


def analyze_wav(wav_bytes, frame_ms=30, hop_ms=10):
    audio, sr = sf.read(io.BytesIO(wav_bytes), dtype='float32', always_2d=True)
    if audio.size == 0 or sr <= 0:
        raise ValueError('빈 오디오 파일입니다.')
    y = audio.mean(axis=1)
    if not np.isfinite(y).all():
        raise ValueError('음성 데이터가 올바르지 않습니다.')
    if len(y) / sr > 120:
        raise ValueError('120초 이하의 녹음만 분석할 수 있습니다.')
    frame = max(1, round(sr * frame_ms / 1000))
    hop = max(1, round(sr * hop_ms / 1000))
    starts = np.arange(0, max(1, len(y) - frame + 1), hop)
    rms = np.array([np.sqrt(np.mean(y[s:min(s + frame, len(y))] ** 2)) for s in starts])
    db = 20 * np.log10(np.maximum(rms, 1e-8)) # dBFS, NOT dB SPL
    times = (starts + frame / 2) / sr
    peak = float(np.max(db))
    # Level-based activity indicator only; voicing is NOT verified.
    threshold = max(-45.0, peak - 25.0)
    activity = db >= threshold
    activity = median_filter(activity.astype(np.uint8), size=5).astype(bool)
    if np.max(np.abs(y)) < 0.002 or peak < -55:
        activity[:] = False
    idx = np.flatnonzero(activity)
    total = float(len(y) / sr)
    hop_sec = hop / sr
    if len(idx):
        # Breaks between active runs: 150 ms+; very brief level dips are ignored.
        max_gap = max(1, round(0.15 / hop_sec))
        groups = np.split(idx, np.flatnonzero(np.diff(idx) > max_gap) + 1)
        runs = [(int(g[0]), int(g[-1])) for g in groups if len(g)]
        longest = max((b-a+1)*hop_sec for a,b in runs)
        start = max(0, times[runs[0][0]] - frame_ms/2000)
        end = min(total, times[runs[-1][1]] + frame_ms/2000)
        interruptions = max(0, len(runs)-1)
        active_time = min(total, sum((b-a+1)*hop_sec for a,b in runs))
        active_dbs = db[activity]
        middle = len(active_dbs)//2
        half = max(1, middle)
        change = float(np.median(active_dbs[-half:]) - np.median(active_dbs[:half])) if len(active_dbs)>4 else None
        median = float(np.median(active_dbs))
    else:
        longest = active_time = 0.0
        start = end = None
        interruptions = 0
        change = median = None
    return {
        'recording_s': round(total, 2), 'detected_s': round(float(end-start), 2) if start is not None else 0.0,
        'active_s': round(active_time, 2), 'longest_s': round(float(longest), 2),
        'interruptions': interruptions, 'level_change_db': round(change, 1) if change is not None else None,
        'median_dbfs': round(median, 1) if median is not None else None,
        'threshold_dbfs': round(threshold, 1), 'times': times, 'dbfs': db,
        'activity': activity, 'peak_amplitude': float(np.max(np.abs(y))), 'sample_rate': sr,
        'clipping_fraction': float(np.mean(np.abs(y) >= 0.99)),
    }
