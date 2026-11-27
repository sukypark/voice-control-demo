"""Editable, one-prompt-at-a-time training bank matching the provided application plan."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Task:
    code: str
    title: str
    icon: str
    subtitle: str
    prompts: tuple[str, ...]
    instruction: str
    mode: str

TASKS = [
    Task('power','알맞은 목소리 크기 찾기','🎯','목소리 크기를 알맞게 맞춰요',
         ('아—','안녕하세요.','여기 있어요.'),
         '목에 힘을 주지 않으면서 목표 범위에 가까운 목소리로 말해 보세요.','power'),
    Task('endurance','목소리 오래 내기','🌿','목소리를 길게 이어가요',
         ('아————','오늘은 날씨가 좋습니다.','저는 오늘 산책을 했습니다.'),
         '편안하게 발성하고, 끝부분까지 목소리를 이어가 보세요.','endurance'),
    Task('switch','목소리 크기 바꾸기','🎚️','크고 작은 목소리를 구분해서 연습해요',
         ('첫 번째는 편안하게, 두 번째는 조금 더 또렷하게 “아”','“괜찮아요”를 편안하게 한 번, 또렷하게 한 번'),
         '한 녹음 안에서 편안한 발성 → 조금 더 또렷한 발성 순서로 말해 보세요.','switch'),
    Task('awareness','내 목소리 확인하기','🪞','녹음한 목소리를 듣고 스스로 평가해요',
         ('안녕하세요.','오늘은 몸이 괜찮아요.','저는 집에서 쉬었어요.'),
         '발성한 뒤 결과를 보기 전에 스스로 음성 강도를 평가해 보세요.','awareness'),
    Task('echo','생활 속 말하기','💬','가족, 전화, 병원에서 말해요',
         ('물 좀 주세요.','전화 다시 드릴게요.','진료 예약을 확인하고 싶어요.'),
         '상황에 알맞게 자연스럽고 명료하게 말해 보세요.','echo'),
    Task('quality','목소리 듣고 비교하기','🎧','녹음한 목소리를 다시 들어봐요',
         ('아————','이————','우————'),
         '모음을 편안하게 지속해 보세요. 치료사는 음향 지표를 참고해 주세요.','quality'),
]
TASK_BY_CODE = {task.code: task for task in TASKS}
