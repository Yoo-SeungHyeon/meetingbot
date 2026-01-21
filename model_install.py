"""
deepdml/faster-whisper-large-v3-turbo-ct2 및 pyannote 모델을 설치하는 파일
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from huggingface_hub import snapshot_download

# .env 파일에서 환경변수 로드
load_dotenv()


# faster-whisper 모델 설정
MODEL_REPO_ID = "deepdml/faster-whisper-large-v3-turbo-ct2"
MODEL_LOCAL_DIR = Path("./models/faster-whisper-large-v3-turbo-ct2")

# pyannote 모델 설정
PYANNOTE_MODEL_ID = "pyannote/speaker-diarization-3.1"


def download_model():
    """Hugging Face Hub에서 모델을 다운로드합니다."""
    # models 폴더 생성 (없으면)
    MODEL_LOCAL_DIR.parent.mkdir(parents=True, exist_ok=True)

    # 모델이 이미 존재하는지 확인 (config.json 파일로 판단)
    config_file = MODEL_LOCAL_DIR / "config.json"
    if config_file.exists():
        print(f"모델이 이미 존재합니다: {MODEL_LOCAL_DIR}")
        return

    print(f"모델 다운로드 시작: {MODEL_REPO_ID}")
    print(f"저장 경로: {MODEL_LOCAL_DIR}")

    # snapshot_download로 전체 모델 다운로드
    snapshot_download(
        repo_id=MODEL_REPO_ID,
        local_dir=MODEL_LOCAL_DIR,
    )

    print(f"모델 다운로드 완료: {MODEL_LOCAL_DIR}")


def download_pyannote_model(hf_token: str | None = None) -> bool:
    """
    pyannote 화자 분리 모델 다운로드

    Args:
        hf_token: HuggingFace 토큰 (None이면 환경변수 HF_TOKEN 사용)

    Returns:
        다운로드 성공 여부
    """
    # HuggingFace 캐시 디렉토리에서 모델 존재 확인
    cache_dir = Path.home() / ".cache" / "huggingface" / "hub"
    model_cache_name = "models--pyannote--speaker-diarization-3.1"
    model_cache_path = cache_dir / model_cache_name

    if model_cache_path.exists():
        print(f"pyannote 모델이 이미 존재합니다: {model_cache_path}")
        return True

    # 토큰 확인
    token = hf_token or os.environ.get("HF_TOKEN")
    if not token:
        print("경고: HF_TOKEN이 설정되지 않았습니다.")
        print("pyannote 모델을 다운로드하려면 HuggingFace 토큰이 필요합니다.")
        print("1. https://huggingface.co/settings/tokens 에서 토큰 생성")
        print("2. https://huggingface.co/pyannote/speaker-diarization-3.1 에서 사용 동의")
        print("3. 환경변수 설정: set HF_TOKEN=your_token_here (Windows)")
        return False

    try:
        from pyannote.audio import Pipeline

        print(f"pyannote 모델 다운로드 시작: {PYANNOTE_MODEL_ID}")
        print("(최초 실행 시 몇 분 소요될 수 있습니다...)")

        # 모델 다운로드 (HuggingFace 캐시에 저장됨)
        Pipeline.from_pretrained(
            PYANNOTE_MODEL_ID,
            use_auth_token=token
        )

        print("pyannote 모델 다운로드 완료!")
        return True

    except ImportError:
        print("오류: pyannote-audio가 설치되지 않았습니다.")
        print("먼저 'uv sync'를 실행하여 의존성을 설치하세요.")
        return False
    except Exception as e:
        print(f"pyannote 모델 다운로드 실패: {e}")
        return False


if __name__ == "__main__":
    print("=" * 50)
    print("MeetingBot 모델 설치")
    print("=" * 50)

    # faster-whisper 모델 다운로드
    print("\n[1/2] faster-whisper 모델 다운로드")
    download_model()

    # pyannote 모델 다운로드
    print("\n[2/2] pyannote 화자 분리 모델 다운로드")
    download_pyannote_model()

    print("\n" + "=" * 50)
    print("모델 설치 완료!")
    print("=" * 50)