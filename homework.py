"""Session-based, shareable home practice plans. No user or audio data in links."""
import base64
import json
import zlib
import hashlib
from datetime import datetime
from zoneinfo import ZoneInfo

TASK_CODES = {'power', 'endurance', 'switch', 'awareness', 'echo', 'quality'}

def today_korea():
    return datetime.now(ZoneInfo('Asia/Seoul')).date().isoformat()

def clean_plan(plan):
    if not isinstance(plan, dict):
        raise ValueError('숙제 형식이 올바르지 않아요.')
    items = plan.get('items')
    if not isinstance(items, list) or not 1 <= len(items) <= 8:
        raise ValueError('숙제는 1~8개로 만들어 주세요.')
    cleaned = []
    for obj in items:
        if not isinstance(obj, dict) or obj.get('code') not in TASK_CODES:
            raise ValueError('알 수 없는 연습 종류예요.')
        prompt = str(obj.get('prompt', '')).strip()
        count = obj.get('count')
        if not prompt or len(prompt) > 160 or type(count) is not int or not 1 <= count <= 20:
            raise ValueError('문항은 160자 이하, 반복 횟수는 1~20회여야 해요.')
        cleaned.append({'code': obj['code'], 'prompt': prompt, 'count': count})
    label = str(plan.get('title', '오늘의 목소리 숙제')).strip() or '오늘의 목소리 숙제'
    note = str(plan.get('note', '')).strip()
    date = str(plan.get('date', today_korea()))
    if len(label) > 60 or len(note) > 240 or len(date) != 10:
        raise ValueError('숙제 제목이나 안내문이 너무 길어요.')
    try: datetime.strptime(date, '%Y-%m-%d')
    except ValueError as exc: raise ValueError('숙제 날짜가 올바르지 않아요.') from exc
    setting = plan.get('settings', {})
    if not isinstance(setting, dict):
        raise ValueError('목표 설정 형식이 올바르지 않아요.')
    try:
        target = float(setting.get('target_dbfs', -24.0))
        tol = float(setting.get('tolerance_db', 3.0))
        seconds = int(setting.get('target_seconds', 5))
        feedback = str(setting.get('feedback_mode', '즉시 결과'))
    except (TypeError, ValueError) as exc:
        raise ValueError('숙제 목표 설정을 확인해 주세요.') from exc
    if not (-60 <= target <= -1 and 1 <= tol <= 10 and 2 <= seconds <= 15 and feedback in ('즉시 결과','결과 확인 후','피드백 없음')):
        raise ValueError('숙제 목표 설정 범위를 확인해 주세요.')
    settings = {'target_dbfs':round(target,1),'tolerance_db':round(tol,1),'target_seconds':seconds,'feedback_mode':feedback}
    return {'v': 1, 'title': label, 'date': date, 'note': note, 'settings':settings, 'items': cleaned}

def encode_plan(plan):
    raw = json.dumps(clean_plan(plan), ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return base64.urlsafe_b64encode(zlib.compress(raw, level=9)).decode('ascii').rstrip('=')

def decode_plan(token):
    if not isinstance(token, str) or len(token) > 8000:
        raise ValueError('숙제 링크가 너무 길어요.')
    try:
        compressed = base64.urlsafe_b64decode(token + '=' * (-len(token) % 4))
        data = zlib.decompressobj()
        raw = data.decompress(compressed, 6000)
        if data.unconsumed_tail or not data.eof or len(raw) >= 6000:
            raise ValueError('숙제 링크의 데이터 크기가 너무 커요.')
        return clean_plan(json.loads(raw.decode('utf-8')))
    except (ValueError, zlib.error, UnicodeDecodeError, TypeError) as exc:
        raise ValueError('숙제 링크를 읽을 수 없어요.') from exc

def plan_id(plan):
    return hashlib.sha256(encode_plan(plan).encode('ascii')).hexdigest()[:16]

def completed(plan, progress, i):
    return min(int(progress.get(str(i), 0)), int(plan['items'][i]['count']))

def totals(plan, progress):
    done = sum(completed(plan, progress, i) for i in range(len(plan['items'])))
    target = sum(x['count'] for x in plan['items'])
    return done, target
