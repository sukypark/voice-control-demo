# VOICE CONTROL — 온라인 데모 배포용

무료 Python/Streamlit 기반 발성 중재 **교육용 프로토타입**입니다. 환자 실명, 실제 환자 녹음, 민감한 기록은 사용하지 마세요. 공개 저장소에는 코드만 업로드하세요.

## 배포 단계 (GitHub + Streamlit Community Cloud)

1. https://github.com 에 로그인/가입 후 **New repository**를 선택합니다.
2. Repository name에 `voice-control-demo` 등을 입력하고 **Public**을 선택한 후 만듭니다.
3. 새 저장소의 **Add file → Upload files**를 누르고, 이 폴더의 **파일과 `live_component` 및 `.streamlit` 폴더 내부 내용**을 저장소에 올립니다. 폴더 전체를 한 겹 더 감싸 올리지 마세요. 루트에 `app.py`와 `requirements.txt`가 보여야 합니다. `.streamlit` 폴더 업로드를 생략해도 앱은 작동하지만 기본 테마를 사용합니다.
4. **Commit changes**를 누릅니다.
5. https://share.streamlit.io 에 로그인하고 GitHub 계정을 연결합니다.
6. **Create app / Deploy an app**에서 저장소를 선택하고 **Main file path**를 `app.py`로 지정합니다.
7. **Advanced settings**에서 **Python 3.12**를 선택하고 배포합니다.
8. 배포가 성공하면 `https://선택한주소.streamlit.app` 형태의 링크를 받습니다.

## 접속 및 테스트

- 태블릿/노트북의 Chrome, Edge, Safari에서 **HTTPS 배포 주소**로 접속합니다.
- 브라우저의 마이크 접근 권한을 승인합니다.
- 실시간 녹음이 분석 화면으로 직접 연결되지 않으면 **WAV 저장 → 파일 분석** 경로를 이용합니다.
- Streamlit Community Cloud는 세션 상태를 재시작 시 보존하지 않습니다. **종료 전 CSV를 저장**하세요.
- 공개 데모 서버이므로 실제 환자의 음성, 이름, 건강 기록을 업로드하지 마세요. 치료용 상용 배포나 환자 데이터 운영에는 별도의 개인정보·접근통제 설계가 필요합니다.

## 로컬 실행(선택)

```powershell
py -V:3.12-64 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## 주의

음성 강도는 보정되지 않은 상대 dBFS로, 임상 dB SPL이 아닙니다. F0, jitter/shimmer, HNR 지표는 상황에 따라 추정 오류가 있습니다. 교육·연구 시연용으로만 사용하세요.
