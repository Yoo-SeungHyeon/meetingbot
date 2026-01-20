# MeetingBot

마이크로 회의를 녹음하고 자동으로 Markdown 형식의 회의록을 생성하는 도구입니다.

## 주요 기능

- 실시간 마이크 녹음
- faster-whisper를 활용한 음성-텍스트 변환 (STT)
- pyannote-audio를 활용한 화자 분리
- Markdown 형식 회의록 자동 생성

## 요구 사항

- Python 3.12.10 이상
- Windows / macOS / Linux
- 마이크
- HuggingFace 계정 (pyannote 모델 다운로드용)

## pyenv 설치

프로젝트는 Python 3.12.10을 사용합니다. pyenv를 사용하여 Python 버전을 관리하는 것을 권장합니다.

### Windows (pyenv-win)

PowerShell을 관리자 권한으로 실행하고 다음 명령어를 입력합니다:

```powershell
# pyenv-win 설치
Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/pyenv-win/pyenv-win/master/pyenv-win/install-pyenv-win.ps1" -OutFile "./install-pyenv-win.ps1"; &"./install-pyenv-win.ps1"

# PowerShell 재시작 후 Python 설치
pyenv install 3.12.10
pyenv global 3.12.10
```

### macOS (Homebrew)

```bash
# Homebrew로 pyenv 설치
brew update
brew install pyenv

# 쉘 설정 (~/.zshrc 또는 ~/.bashrc에 추가)
echo 'export PYENV_ROOT="$HOME/.pyenv"' >> ~/.zshrc
echo 'command -v pyenv >/dev/null || export PATH="$PYENV_ROOT/bin:$PATH"' >> ~/.zshrc
echo 'eval "$(pyenv init -)"' >> ~/.zshrc

# 쉘 재시작 후 Python 설치
pyenv install 3.12.10
pyenv global 3.12.10
```

### Linux (Ubuntu/Debian)

```bash
# 의존성 설치
sudo apt update
sudo apt install -y make build-essential libssl-dev zlib1g-dev \
  libbz2-dev libreadline-dev libsqlite3-dev wget curl llvm \
  libncursesw5-dev xz-utils tk-dev libxml2-dev libxmlsec1-dev \
  libffi-dev liblzma-dev

# pyenv 설치
curl https://pyenv.run | bash

# 쉘 설정 (~/.bashrc에 추가)
echo 'export PYENV_ROOT="$HOME/.pyenv"' >> ~/.bashrc
echo 'command -v pyenv >/dev/null || export PATH="$PYENV_ROOT/bin:$PATH"' >> ~/.bashrc
echo 'eval "$(pyenv init -)"' >> ~/.bashrc

# 쉘 재시작 후 Python 설치
pyenv install 3.12.10
pyenv global 3.12.10
```

## uv 설치

uv는 빠른 Python 패키지 관리자입니다.

### Windows (PowerShell)

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### macOS / Linux

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## 프로젝트 설치 및 환경 설정

### 1. 저장소 클론

```bash
git clone <repository-url>
cd MeetingBot
```

### 2. 의존성 설치

```bash
uv sync
```

### 3. 환경 변수 설정

```bash
cp .env.example .env
```

`.env` 파일을 열고 HuggingFace 토큰을 입력합니다:

```
HF_TOKEN=hf_your_token_here
```

### 4. HuggingFace 토큰 발급 방법

1. [HuggingFace](https://huggingface.co)에 가입/로그인합니다.
2. [토큰 설정 페이지](https://huggingface.co/settings/tokens)에서 새 토큰을 생성합니다.
   - Token type: `Read` 권한이면 충분합니다.
3. [pyannote/speaker-diarization-3.1](https://huggingface.co/pyannote/speaker-diarization-3.1) 모델 페이지에서 사용 동의(License Agreement)를 완료합니다.
4. 생성한 토큰을 `.env` 파일에 입력합니다.

### 5. 모델 다운로드

```bash
uv run python model_install.py
```

이 명령어는 다음 모델을 다운로드합니다:
- **faster-whisper-large-v3-turbo-ct2**: 음성 인식 모델 (`./models/` 폴더에 저장)
- **pyannote/speaker-diarization-3.1**: 화자 분리 모델 (HuggingFace 캐시에 저장)

## 사용 방법

### GUI 실행

```bash
uv run python main.py
```

### 사용 순서

1. 프로그램이 시작되면 모델을 자동으로 확인/로드합니다.
2. "녹음 준비됨" 상태가 되면 **녹음 시작** 버튼을 클릭합니다.
3. 회의를 진행합니다.
4. 회의가 끝나면 **녹음 종료** 버튼을 클릭합니다.
5. 자동으로 음성 인식과 화자 분리가 진행됩니다.
6. 완료되면 `./md/` 폴더에 Markdown 회의록이 저장됩니다.

## 회의록 출력 형식

생성된 회의록은 다음과 같은 Markdown 형식입니다:

```markdown
# 회의록

**날짜**: 2025-01-20 14:30:00
**파일**: recording_20250120_143000.wav
**총 시간**: 15:30
**참석자**: 화자A, 화자B (2명)
**언어**: 한국어 (신뢰도: 98.5%)

---

## 내용

[00:05] **화자A**: 안녕하세요, 오늘 회의를 시작하겠습니다.

[00:12] **화자B**: 네, 안녕하세요.

[00:18] **화자A**: 첫 번째 안건부터 논의해 보겠습니다.
```

## 프로젝트 구조

```
MeetingBot/
├── main.py              # 진입점 (GUI 실행)
├── gui.py               # tkinter GUI 애플리케이션
├── get_voice.py         # 마이크 녹음 모듈
├── transfer.py          # STT + 화자 분리 + Markdown 생성
├── model_install.py     # 모델 다운로드 스크립트
├── pyproject.toml       # 프로젝트 설정 및 의존성
├── .env.example         # 환경 변수 예시
├── .env                 # 환경 변수 (직접 생성)
├── models/              # faster-whisper 모델 저장 폴더
├── recordings/          # 녹음 파일 저장 폴더
├── md/                  # 회의록 저장 폴더
└── tests/               # 테스트 코드
```

## 문제 해결

### PyAudio 설치 오류

#### Windows

```powershell
# pipwin을 사용한 설치
pip install pipwin
pipwin install pyaudio
```

또는 [비공식 바이너리](https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio)에서 `.whl` 파일을 다운로드하여 설치합니다.

#### macOS

```bash
brew install portaudio
pip install pyaudio
```

#### Linux (Ubuntu/Debian)

```bash
sudo apt install portaudio19-dev python3-pyaudio
pip install pyaudio
```

### HuggingFace 토큰/모델 동의 오류

- `401 Unauthorized` 오류: 토큰이 올바르게 설정되었는지 확인합니다.
- `403 Forbidden` 오류: [pyannote 모델 페이지](https://huggingface.co/pyannote/speaker-diarization-3.1)에서 사용 동의를 완료했는지 확인합니다.
- 토큰 권한: `Read` 권한 이상이 필요합니다.

### CUDA 관련 이슈

- **CUDA 없이 사용**: 프로그램은 자동으로 CPU 모드로 동작합니다. 성능이 느릴 수 있습니다.
- **CUDA 사용 시**: NVIDIA GPU와 적절한 CUDA 버전이 설치되어 있으면 자동으로 GPU를 활용합니다.
- **torch 버전 충돌**: `pyproject.toml`에서 torch 버전이 `>=2.0.0,<2.6.0`으로 제한되어 있습니다.

### 마이크가 인식되지 않는 경우

- 시스템 설정에서 마이크 권한이 허용되어 있는지 확인합니다.
- 다른 애플리케이션이 마이크를 사용 중이 아닌지 확인합니다.
- Windows: 설정 → 개인 정보 → 마이크에서 앱 접근 허용

## 개발 가이드

### 테스트 실행

```bash
uv run pytest
```

커버리지 포함:

```bash
uv run pytest --cov
```

### 의존성 추가

```bash
# 런타임 의존성 추가
uv add <package-name>

# 개발 의존성 추가
uv add --dev <package-name>
```

## 라이선스

MIT License

## 참고 자료

- [faster-whisper](https://github.com/SYSTRAN/faster-whisper): OpenAI Whisper의 CTranslate2 구현
- [pyannote-audio](https://github.com/pyannote/pyannote-audio): 화자 분리 도구
- [PyAudio](https://people.csail.mit.edu/hubert/pyaudio/): PortAudio의 Python 바인딩
- [uv](https://github.com/astral-sh/uv): 빠른 Python 패키지 관리자
