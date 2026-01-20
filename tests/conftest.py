"""
MeetingBot 테스트 공통 fixtures
"""

import os
import sys
import tempfile
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# 프로젝트 루트를 path에 추가
sys.path.insert(0, str(Path(__file__).parent.parent))


# ============================================================
# 디렉토리 Fixtures
# ============================================================

@pytest.fixture
def temp_dir():
    """임시 디렉토리 생성"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def temp_recordings_dir(temp_dir):
    """임시 recordings 디렉토리"""
    recordings = temp_dir / "recordings"
    recordings.mkdir()
    return recordings


@pytest.fixture
def temp_md_dir(temp_dir):
    """임시 md 디렉토리"""
    md_dir = temp_dir / "md"
    md_dir.mkdir()
    return md_dir


# ============================================================
# 오디오 파일 Fixtures
# ============================================================

@pytest.fixture
def sample_wav_file(temp_recordings_dir):
    """샘플 WAV 파일 생성"""
    wav_path = temp_recordings_dir / "recording_20240101_120000.wav"

    # 간단한 WAV 파일 생성 (1초, 16kHz, 모노)
    sample_rate = 16000
    duration = 1
    num_frames = sample_rate * duration

    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        # 무음 데이터 생성
        wf.writeframes(b'\x00\x00' * num_frames)

    return wav_path


@pytest.fixture
def multiple_wav_files(temp_recordings_dir):
    """여러 WAV 파일 생성"""
    files = []
    for i, timestamp in enumerate(["20240101_100000", "20240101_110000", "20240101_120000"]):
        wav_path = temp_recordings_dir / f"recording_{timestamp}.wav"

        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(b'\x00\x00' * 16000)

        files.append(wav_path)

    return files


# ============================================================
# PyAudio Mock Fixtures
# ============================================================

@pytest.fixture
def mock_pyaudio():
    """PyAudio Mock"""
    with patch("pyaudio.PyAudio") as mock_pa:
        instance = MagicMock()
        mock_pa.return_value = instance

        # 기본 장치 정보 설정
        instance.get_device_count.return_value = 2
        instance.get_device_info_by_index.side_effect = lambda i: {
            0: {
                "index": 0,
                "name": "Built-in Microphone",
                "maxInputChannels": 2,
                "maxOutputChannels": 0,
                "defaultSampleRate": 44100.0
            },
            1: {
                "index": 1,
                "name": "USB Microphone",
                "maxInputChannels": 1,
                "maxOutputChannels": 0,
                "defaultSampleRate": 48000.0
            }
        }.get(i, {"maxInputChannels": 0})

        instance.get_sample_size.return_value = 2  # 16-bit = 2 bytes

        # Stream mock
        mock_stream = MagicMock()
        mock_stream.read.return_value = b'\x00\x00' * 1024
        instance.open.return_value = mock_stream

        yield mock_pa, instance, mock_stream


@pytest.fixture
def mock_pyaudio_no_devices():
    """마이크 없는 PyAudio Mock"""
    with patch("pyaudio.PyAudio") as mock_pa:
        instance = MagicMock()
        mock_pa.return_value = instance

        # 입력 장치 없음
        instance.get_device_count.return_value = 1
        instance.get_device_info_by_index.return_value = {
            "index": 0,
            "name": "Speakers",
            "maxInputChannels": 0,  # 입력 채널 없음
            "maxOutputChannels": 2,
            "defaultSampleRate": 44100.0
        }

        yield mock_pa, instance


# ============================================================
# Whisper/Pyannote Mock Fixtures
# ============================================================

@pytest.fixture
def mock_whisper_model():
    """faster-whisper 모델 Mock"""
    mock_model = MagicMock()

    # Mock 세그먼트 생성
    mock_segment1 = MagicMock()
    mock_segment1.start = 0.0
    mock_segment1.end = 2.5
    mock_segment1.text = " 안녕하세요, 회의를 시작하겠습니다."

    mock_segment2 = MagicMock()
    mock_segment2.start = 3.0
    mock_segment2.end = 5.5
    mock_segment2.text = " 네, 시작하죠."

    # Mock 정보 객체
    mock_info = MagicMock()
    mock_info.language = "ko"
    mock_info.language_probability = 0.95
    mock_info.duration = 10.0

    mock_model.transcribe.return_value = (
        iter([mock_segment1, mock_segment2]),
        mock_info
    )

    return mock_model


@pytest.fixture
def mock_diarization_pipeline():
    """pyannote 화자 분리 파이프라인 Mock"""
    mock_pipeline = MagicMock()

    # Mock 화자 분리 결과
    mock_turn1 = MagicMock()
    mock_turn1.start = 0.0
    mock_turn1.end = 3.0

    mock_turn2 = MagicMock()
    mock_turn2.start = 3.0
    mock_turn2.end = 6.0

    mock_result = MagicMock()
    mock_result.itertracks.return_value = [
        (mock_turn1, None, "SPEAKER_00"),
        (mock_turn2, None, "SPEAKER_01"),
    ]

    mock_pipeline.return_value = mock_result

    return mock_pipeline


# ============================================================
# 환경 변수 Fixtures
# ============================================================

@pytest.fixture
def mock_hf_token():
    """HF_TOKEN 환경변수 Mock"""
    original = os.environ.get("HF_TOKEN")
    os.environ["HF_TOKEN"] = "test_token_12345"
    yield "test_token_12345"
    if original is None:
        os.environ.pop("HF_TOKEN", None)
    else:
        os.environ["HF_TOKEN"] = original


@pytest.fixture
def no_hf_token():
    """HF_TOKEN 환경변수 제거"""
    original = os.environ.get("HF_TOKEN")
    os.environ.pop("HF_TOKEN", None)
    yield
    if original is not None:
        os.environ["HF_TOKEN"] = original
