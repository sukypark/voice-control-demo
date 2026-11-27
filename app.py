"""VOICE CONTROL v7 — one-task-at-a-time clinical voice training prototype.

Free, local Streamlit + browser mic. Training acoustics are relative dBFS; not SPL.
"""
import base64
import hashlib
import html
import io
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from streamlit.components.v1 import declare_component

from analysis import analyze_wav
from advanced_analysis import stability_metrics, quality_metrics
from adaptive import assess_trial, recommend_target
from coaching import analyze_goal
from tasks import TASKS, TASK_BY_CODE

st.set_page_config(page_title='VOICE CONTROL | 발성 훈련 v11.1',page_icon='🎙️',layout='wide',initial_sidebar_state='collapsed')
recorder = declare_component('voice_control_live_v11_4', path=str(Path(__file__).resolve().parent/'live_component'))
# Use one local stylesheet. Pretendard loads when online; system Korean fonts are fallback.
st.markdown('<style>' + (Path(__file__).resolve().parent / 'styles.css').read_text(encoding='utf-8') + '</style>', unsafe_allow_html=True)

DEFAULT={'target_seconds':5, 'target_dbfs':-24., 'tolerance_db':3.,
         'stability_goal':70, 'f0_floor':75, 'f0_ceiling':500,
         'feedback_mode':'즉시 결과', 'automatic':False}
for key,value in {
    'page':'home','kind':'endurance','index':0,'settings':DEFAULT.copy(),
    'task_bank':{t.code:list(t.prompts) for t in TASKS},
    'results':[],'notes':[],'audio_history':[],'audio_cache':{},'evaluation':{},'trial_id':0,
    'review_mode':False,'pending_target':None,'selected_context':'가족과 대화',
}.items():
    if key not in st.session_state: st.session_state[key]=value
S=st.session_state


def move(page):
    S.page=page
    st.rerun()


def new_trial():
    S.trial_id+=1
    S.review_mode=False
    S.pending_target=None
    S.evaluation={}


def open_task(code):
    S.kind=code
    S.index=0
    new_trial()
    move('trial')


def mark(text):
    st.markdown(text,unsafe_allow_html=True)


def safe(s):
    return html.escape(str(s))


def get_prompts():
    return S.task_bank.get(S.kind,[]) or ['아————']


def evaluate(raw,kind):
    basic=analyze_wav(raw)
    advanced=stability_metrics(basic,tolerance_db=S.settings['tolerance_db'])
    goal=analyze_goal(basic,advanced,kind,S.settings['target_dbfs'],
                      S.settings['tolerance_db'],S.settings['target_seconds'])
    # Vowel quality indicators are only computed for sustained vowel assignments.
    q=quality_metrics(raw,pitch_floor=S.settings['f0_floor'],
                      pitch_ceiling=S.settings['f0_ceiling']) if kind in ('quality','endurance') and S.index==0 else None
    return {'basic':basic,'stable':advanced,'goal':goal,'quality':q}


def store_record(raw,analysis):
    signature=hashlib.sha256(raw).hexdigest()
    if any(row['hash']==signature for row in S.results):
        st.info('이 녹음은 이미 저장했어요.')
        return
    b=analysis['basic']; a=analysis['stable']; g=analysis['goal']; q=analysis['quality'] or {}
    eff=S.evaluation.get('effort','평가하지 않음')
    fatigue=S.evaluation.get('fatigue','평가하지 않음')
    status=assess_trial({**b,**a},S.settings['target_seconds'],S.settings['stability_goal'],
                        eff,fatigue,'Voice Endurance' if S.kind=='endurance' else S.kind)
    row={
        'date':datetime.now().strftime('%Y-%m-%d %H:%M'), 'task':TASK_BY_CODE[S.kind].title,
        'kind':S.kind,'question':S.index+1,'prompt':get_prompts()[S.index],
        'target_s':S.settings['target_seconds'],'target_dbfs':S.settings['target_dbfs'],
        'longest_s':b['longest_s'],'active_s':b['active_s'],
        'interruptions':b['interruptions'],'level_change_db':b['level_change_db'],
        'median_dbfs':b['median_dbfs'],'stability_pct':a['stability_pct'],
        'within_pct':g['within_pct'],'f0_median_hz':q.get('f0_median_hz'),
        'hnr_db':q.get('hnr_db'),'jitter_pct':q.get('jitter_local_pct'),
        'shimmer_pct':q.get('shimmer_local_pct'),
        'self_rating':S.evaluation.get('self_rating',''),
        'effort':eff,'fatigue':fatigue,'status':status,
        'context':S.selected_context if S.kind=='echo' else '',
        'hash':signature,
    }
    S.results.append(row)
    S.audio_history.append({'label':f"{row['date']} · {row['task']} · 문항 {row['question']}",'data':raw})
    if S.kind=='endurance':
        proposal,msg=recommend_target([dict(r,task='Voice Endurance' if r['kind']=='endurance' else r['task']) for r in S.results],S.settings['target_seconds'])
        if proposal is not None:
            if S.settings['automatic'] and eff=='관찰되지 않음' and fatigue=='낮음':
                S.settings['target_seconds']=proposal
                st.info(f'다음 목표를 {proposal}초로 변경했어요. 치료사가 확인해 주세요.')
            else:
                S.pending_target=proposal
                st.info(f'치료사 목표 변경 제안: {proposal}초 ({msg}). 치료사 화면에서 적용할 수 있어요.')
    st.success('연습 결과가 저장됐어요.')


def analysis_panel(raw,kind,cache_key):
    if cache_key not in S.audio_cache or S.audio_cache[cache_key].get('hash')!=hashlib.sha256(raw).hexdigest():
        try:
            S.audio_cache[cache_key]={'raw':raw,'hash':hashlib.sha256(raw).hexdigest(),'analysis':evaluate(raw,kind)}
        except Exception as e:
            st.error(f'분석 오류: {type(e).__name__}: {e}')
            return
    data=S.audio_cache[cache_key]
    b=data['analysis']['basic']; a=data['analysis']['stable']; g=data['analysis']['goal']; q=data['analysis']['quality']
    st.audio(raw,format='audio/wav')
    if kind=='awareness':
        # A patient's self-rating is obtained before revealing measured intensity.
        if 'self_rating' not in S.evaluation:
            st.markdown('### 내 목소리는 어땠나요?')
            rating=st.radio('방금 내 목소리를 선택해 주세요.', ['작았어요','적절했어요','너무 컸어요'],horizontal=True,index=None,key=f'self_{cache_key}')
            if st.button('결과 확인하기',disabled=rating is None,type='primary',width='stretch'):
                S.evaluation['self_rating']=rating
                st.rerun()
            return
    if S.settings['feedback_mode']=='피드백 없음' and not S.review_mode:
        st.info('이번에는 도움 없이 연습했어요. 준비되면 결과를 확인해 보세요.')
        if st.button('결과 확인하기',type='primary',width='stretch'):
            S.review_mode=True
            st.rerun()
        return
    mark(f'<div class="feedback">{safe(g["message"])}</div>')
    if kind=='endurance':
        st.progress(min(1.,b['longest_s']/max(1,S.settings['target_seconds'])),text=f'목표 {S.settings["target_seconds"]}초 · 연속 활동 {b["longest_s"]:.1f}초')
    elif kind in ('power','awareness'):
        st.metric('목표와의 차이', '측정 불가' if g['delta_db'] is None else f'{g["delta_db"]:+.1f} dB')
    elif kind=='switch':
        st.metric('후반 − 전반 상대 강도', '측정 불가' if g['switch_db'] is None else f'{g["switch_db"]:+.1f} dB')
    elif kind=='echo':
        st.info('말 명료도와 실제 의사소통 성공 여부는 치료사의 청취 확인이 필요해요.')
    elif kind=='quality':
        st.info('음질 평가는 아래의 치료사 상세 분석과 청지각적 평가를 함께 활용해요.')

    c1,c2=st.columns(2)
    c1.metric('목소리 유지 시간',f'{b["longest_s"]:.1f}초')
    c2.metric('목소리 안정성', '측정 불가' if a['stability_pct'] is None else f'{a["stability_pct"]:.0f}%')
    with st.expander('자세한 분석 보기 · 치료사용'):
        c1,c2=st.columns(2)
        c1.metric('중단 추정',f'{b["interruptions"]}회')
        c2.metric('전·후반 강도 변화','측정 불가' if b['level_change_db'] is None else f'{b["level_change_db"]:+.1f} dB')
        st.line_chart(pd.DataFrame({'시간 (초)':b['times'],'상대 강도 (dBFS)':b['dbfs']}).set_index('시간 (초)'),height=230)
        st.caption('dBFS는 녹음장치의 디지털 상대 강도이며, 보정된 dB SPL이 아닙니다.')
        if q:
            st.write('**Praat 기반 음질 관련 지표 (탐색적)**')
            d1,d2=st.columns(2)
            d1.metric('F0 중앙값','—' if q['f0_median_hz'] is None else f'{q["f0_median_hz"]:.1f} Hz')
            d2.metric('HNR','—' if q['hnr_db'] is None else f'{q["hnr_db"]:.1f} dB')
            d1,d2=st.columns(2)
            d1.metric('Jitter','—' if q['jitter_local_pct'] is None else f'{q["jitter_local_pct"]:.2f}%')
            d2.metric('Shimmer','—' if q['shimmer_local_pct'] is None else f'{q["shimmer_local_pct"]:.2f}%')
            st.caption(q.get('quality_warning') or q.get('quality_status',''))
    if kind=='awareness':
        st.info('나의 평가: '+S.evaluation.get('self_rating','미평가'))
    if kind in ('endurance','power'):
        S.evaluation['effort']=st.selectbox('치료사가 관찰한 발성 노력',['평가하지 않음','관찰되지 않음','경도','뚜렷함'],key=f'effort_{cache_key}')
        S.evaluation['fatigue']=st.selectbox('피로 수준',['평가하지 않음','낮음','보통','높음'],key=f'fatigue_{cache_key}')
    c1,c2=st.columns(2)
    with c1:
        st.download_button('WAV 저장',raw,file_name=f'voice_control_{S.kind}_{S.index+1}.wav',mime='audio/wav',width='stretch')
    with c2:
        if st.button('결과 저장하기',type='primary',width='stretch',key=f'save_{cache_key}'):
            store_record(raw,data['analysis'])


def next_question():
    """Change trial from a button callback, before Streamlit redraws widgets."""
    prompts=get_prompts()
    if S.index < len(prompts)-1:
        S.index+=1
        new_trial()


def previous_question():
    if S.index > 0:
        S.index-=1
        new_trial()


def finish_questions():
    S.page='finished'


def trial_navigation(location, idx, prompts):
    """Navigation stays above AND below the recorder, even after audio reruns."""
    left,right=st.columns(2,gap='small')
    with left:
        st.button('← 이전 문항', key=f'prev_{location}_{S.kind}_{idx}',
                  disabled=idx==0, width='stretch',on_click=previous_question)
    with right:
        if idx+1<len(prompts):
            st.button('다음 문항 →',type='primary',width='stretch',
                      key=f'next_{location}_{S.kind}_{idx}',on_click=next_question)
        else:
            st.button('연습 마치기 ✓',type='primary',width='stretch',
                      key=f'finish_{location}_{S.kind}_{idx}',on_click=finish_questions)


mark('<div class="brand"><strong><i class="mark">◖</i>VOICE CONTROL</strong><span>나만의 목소리 연습</span></div>')

if S.page=='home':
    mark('<div class="hero"><div class="hero-icon">♬</div><h1>오늘도 좋은 목소리로<br>시작해 볼까요?</h1><p>내 속도에 맞춰, 편안하게 연습해요.</p></div>')
    if st.button('연습 시작하기',type='primary',width='stretch',key='go_choose'):
        move('choose')
    mark('<div class="section">무엇을 연습해 볼까요?</div>')
    featured=[('endurance','🌿','목소리 오래 내기','목소리를 길게 유지해요','a'),('power','🎯','목표 목소리 찾기','알맞은 크기로 소리 내요','b')]
    columns=st.columns(2,gap='small')
    for col,(code,icon,name,desc,variant) in zip(columns,featured):
        with col:
            mark(f'<div class="programcard {variant}"><div class="symbol">{icon}</div><div class="name">{name}</div><div class="desc">{desc}</div></div>')
            if st.button('이 연습 시작하기',key=f'feature_{code}',width='stretch'):
                open_task(code)
    mark('<div class="infonote">🎧 <b>연습한 목소리를 다시 들어볼 수 있어요.</b><br>녹음하고, 들어보고, 조금씩 바꿔 보세요.</div>')
    with st.expander('다른 연습도 살펴보기'):
        others=[t for t in TASKS if t.code not in ('endurance','power')]
        for t in others:
            with st.container(border=True):
                left,right=st.columns([3.3,1],vertical_alignment='center')
                with left:
                    st.markdown(f'**{t.icon} {t.title}**')
                    st.caption(t.subtitle)
                with right:
                    if st.button('시작',key=f'home_{t.code}',width='stretch'):
                        open_task(t.code)
    mark(f'<div class="soft">이번 실행에서 저장한 결과 <b>{len(S.results)}개</b> · 목표 발성 시간 <b>{S.settings["target_seconds"]}초</b></div>')

elif S.page=='choose':
    mark('<div class="kicker">나에게 맞는 연습</div>')
    mark('<div class="trial-title">어떤 연습을 해볼까요?</div>')
    st.caption('한 가지를 골라 차근차근 시작해요.')
    for num,t in enumerate(TASKS,1):
        with st.container(border=True):
            a,b=st.columns([3.7,1],vertical_alignment='center')
            with a:
                st.markdown(f'**{t.icon} {t.title}**')
                st.caption(t.subtitle)
            with b:
                if st.button('시작 →',key=f'choose_{t.code}',type='primary' if num==1 else 'secondary',width='stretch'):
                    open_task(t.code)
    if st.button('저장한 녹음 불러오기',width='stretch'):
        move('upload')

elif S.page=='trial':
    task=TASK_BY_CODE[S.kind]
    prompts=get_prompts()
    idx=S.index
    mark(f'<div class="kicker">오늘의 목소리 연습</div>')
    mark(f'<div class="trial-title">{safe(task.title)}</div>')
    mark(f'<div class="progressline">{idx+1} / {len(prompts)} 번째 연습</div>')
    st.progress((idx+1)/len(prompts))
    mark(f'<div class="prompt"><div class="pill">문항 {idx+1}</div><div class="word">{safe(prompts[idx])}</div><div class="guide">{safe(task.instruction)}</div></div>')
    trial_navigation('top',idx,prompts)
    if S.kind=='echo':
        S.selected_context=st.selectbox('연습 상황',['가족과 대화','전화 통화','병원 방문'],key='echo_context')
    mark('<div class="eyebrow">목소리를 녹음해 보세요</div>')
    value=recorder(key=f'live_{S.kind}_{S.trial_id}',default=None)
    raw=None
    if isinstance(value,str):
        try:value=json.loads(value)
        except (ValueError,TypeError):value=None
    if isinstance(value,dict) and value.get('wav_base64'):
        try:raw=base64.b64decode(value['wav_base64'],validate=True)
        except (ValueError,TypeError):st.warning('녹음 전달에 실패했어요. 아래 기본 녹음 또는 파일 분석을 이용해 주세요.')
    # Keep alternate methods in one collapsible area: the patient sees only one primary task.
    with st.expander('녹음이 잘 안 되나요?'):
        fallback=st.audio_input('다른 방법으로 녹음하기',sample_rate=16000,key=f'fallback_{S.trial_id}')
        if fallback is not None:raw=fallback.getvalue()
        uploaded=st.file_uploader('저장한 녹음 불러오기',type=['wav'],key=f'upload_{S.trial_id}')
        if uploaded is not None:raw=uploaded.getvalue()
    if raw:
        mark('<div class="eyebrow">이번 연습은 어땠나요?</div>')
        analysis_panel(raw,S.kind,f'{S.kind}_{S.trial_id}')
    else:
        mark('<div class="soft">녹음이 끝나면 결과를 확인할 수 있어요. 결과가 보이지 않을 때는 <b>녹음 저장</b> 후 ‘녹음 불러오기’를 이용해 주세요.</div>')
    st.write('')
    trial_navigation('bottom',idx,prompts)

elif S.page=='finished':
    mark('<div class="trial-title">오늘의 연습을 마쳤어요!</div>')
    mark('<div class="prompt"><div class="word">참 잘하셨어요!</div><div class="guide">오늘의 목소리를 돌아보고, 다음에도 편안하게 연습해요.</div></div>')
    st.metric('전체 저장된 회기 기록',len(S.results))
    if st.button('다른 연습하기',type='primary',width='stretch'):move('choose')
    if st.button('홈으로',width='stretch'):move('home')

elif S.page=='upload':
    mark('<div class="trial-title">녹음 다시 살펴보기</div>')
    st.caption('저장해 둔 목소리를 선택해 주세요.')
    chosen=st.selectbox('어떤 연습이었나요?',[t.title for t in TASKS])
    selected=next(t.code for t in TASKS if t.title==chosen)
    wav=st.file_uploader('녹음 파일 선택하기',type=['wav'],key='standalone_wav')
    if wav:
        if selected!=S.kind: S.kind=selected; S.index=0;new_trial()
        analysis_panel(wav.getvalue(),selected,'standalone_'+hashlib.sha256(wav.getvalue()).hexdigest()[:12])

elif S.page=='therapist':
    st.markdown('## 치료사 관리')
    st.caption('환자 화면에는 쉬운 한글 이름이 표시됩니다. 치료사 화면에서는 과제 유형과 목표를 설정할 수 있어요.')
    st.caption('목표와 연습 기록을 확인하고 조절할 수 있어요.')
    with st.expander('① 기초선 및 목표 설정',expanded=True):
        st.warning('마이크 보정이 없으므로 목표값은 절대 dB SPL이 아닌 상대적인 dBFS입니다. 동일한 장치·거리·입력 설정에서만 비교하세요.')
        st.info('기초선 녹음을 한 뒤 아래 측정 기능을 사용해 상대 강도를 확인할 수 있어요.')
        baseline=st.audio_input('기초선 녹음 (편안한 /아/)',sample_rate=16000,key='baseline')
        if baseline:
            try:
                b=analyze_wav(baseline.getvalue())
                st.metric('기초선 중앙 강도','—' if b['median_dbfs'] is None else f'{b["median_dbfs"]:.1f} dBFS')
                if b['median_dbfs'] is not None and st.button('기초선을 목표 참고값으로 설정'):
                    S.settings['target_dbfs']=float(b['median_dbfs'])
                    st.rerun()
            except Exception as e: st.error(f'기초선 분석 오류: {e}')
        S.settings['target_dbfs']=st.number_input('상대 강도 목표 (dBFS)',min_value=-60.,max_value=-1.,step=1.,value=float(S.settings['target_dbfs']))
        S.settings['tolerance_db']=st.slider('허용 범위 (± dB)',1.,10.,float(S.settings['tolerance_db']),.5)
        S.settings['target_seconds']=st.slider('발성 지속 목표 (초)',2,15,int(S.settings['target_seconds']))
        S.settings['stability_goal']=st.slider('안정성 비율 연습 기준 (%)',40,95,int(S.settings['stability_goal']),5)
        S.settings['feedback_mode']=st.selectbox('피드백 제공 방식',['즉시 결과','피드백 없음'],index=['즉시 결과','피드백 없음'].index(S.settings['feedback_mode']))
        S.settings['automatic']=st.checkbox('동일 목표 3회 성공 시 자동 난이도 조절 허용 (치료사 감독)',value=S.settings['automatic'])
        st.caption('기준값은 교육용 예시이며 임상적으로 검증된 절단값이 아닙니다.')
    with st.expander('② 문항 편집'):
        selected=st.selectbox('훈련 선택',[t.code for t in TASKS],format_func=lambda code:TASK_BY_CODE[code].title)
        current='\n'.join(S.task_bank[selected])
        updated=st.text_area('한 줄에 문항 하나씩 입력하세요',value=current,height=150,key=f'editor_{selected}')
        if st.button('이 훈련의 문항 저장',type='primary'):
            values=[p.strip() for p in updated.splitlines() if p.strip()]
            if values:
                S.task_bank[selected]=values
                st.success(f'{len(values)}개 문항 저장 완료')
            else:st.error('문항을 하나 이상 입력해 주세요.')
    with st.expander('③ 음질 분석 설정'):
        S.settings['f0_floor']=st.slider('F0 분석 하한 (Hz)',50,200,int(S.settings['f0_floor']),5)
        S.settings['f0_ceiling']=st.slider('F0 분석 상한 (Hz)',250,700,int(S.settings['f0_ceiling']),10)
        st.caption('지터·시머·HNR은 모음 지속발성에서만 탐색적으로 해석합니다. CPP와 실시간 F0는 이번 버전에 구현하지 않았습니다.')
    with st.expander('④ 자동 난이도 제안'):
        proposal,msg=recommend_target([dict(r,task='Voice Endurance' if r['kind']=='endurance' else r['task']) for r in S.results],S.settings['target_seconds'])
        st.write(msg)
        if proposal is not None and st.button(f'목표 {proposal}초로 변경하기'):
            S.settings['target_seconds']=proposal;st.success('목표를 변경했어요.')
    st.markdown('### 회기별 기록')
    if S.results:
        df=pd.DataFrame(S.results).drop(columns=['hash'])
        st.dataframe(df,width='stretch',hide_index=True)
        chart=df[df['kind']=='endurance']
        if len(chart)>0:
            st.line_chart(chart[['longest_s','stability_pct']].reset_index(drop=True),height=220)
        st.download_button('회기 결과 CSV 저장',df.to_csv(index=False).encode('utf-8-sig'),file_name='voice_control_sessions.csv',mime='text/csv',width='stretch')
    else:st.info('아직 저장된 결과가 없어요. 문항 결과에서 기록 저장을 눌러 주세요.')
    with st.expander('⑤ 이전 녹음 듣고 비교하기'):
        st.caption('현재 실행 세션에서 기록한 녹음을 선택해 다시 들을 수 있어요. 종료하면 메모리에서 사라집니다.')
        if S.audio_history:
            labels=[x['label'] for x in S.audio_history]
            a=st.selectbox('첫 번째 녹음',range(len(labels)),format_func=lambda i:labels[i],key='replay_a')
            b=st.selectbox('두 번째 녹음',range(len(labels)),format_func=lambda i:labels[i],index=max(0,len(labels)-1),key='replay_b')
            st.audio(S.audio_history[a]['data'],format='audio/wav')
            st.audio(S.audio_history[b]['data'],format='audio/wav')
        else:st.info('먼저 한 문항 이상 녹음 결과를 기록해 주세요.')
    with st.expander('⑥ 치료사 관찰 메모'):
        memo=st.text_area('말 명료도, 발성 노력, 피로, 단서 제공 등을 기록하세요.')
        if st.button('메모 추가',type='primary'):
            S.notes.append({'date':datetime.now().strftime('%Y-%m-%d %H:%M'),'memo':memo})
            st.success('메모를 추가했어요.')
        if S.notes:
            st.dataframe(pd.DataFrame(S.notes),hide_index=True,width='stretch')
            st.download_button('관찰 메모 CSV',pd.DataFrame(S.notes).to_csv(index=False).encode('utf-8-sig'),'voice_control_notes.csv',mime='text/csv')
    if st.button('저장한 WAV 파일 분석 화면 열기',width='stretch'):move('upload')

# Persistent, real navigation (not decorative HTML buttons).
with st.container(key='bottom_nav'):
    navcols=st.columns(4,gap='small')
    for col,label,route in zip(navcols,['⌂  홈','◉  연습','▤  기록','⚙  치료사'],['home','choose','upload','therapist']):
        with col:
            is_active=S.page==route or (S.page=='trial' and route=='choose')
            if st.button(label,type='primary' if is_active else 'secondary',key=f'nav_{route}',width='stretch'):
                move(route)

st.divider()
st.caption('VOICE CONTROL v11.2 · 교육용 로컬 프로토타입 | 마이크 보정 없이 절대 dB SPL은 측정하지 않습니다. 결과는 진단이나 치료 효과의 단독 근거가 아닙니다. 종료 전 CSV를 내려받으세요.')
