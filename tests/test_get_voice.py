"""
get_voice.py (VoiceRecorder) 단위 테스트
"""

import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from get_voice import (
    AudioConfig,
    VoiceRecorder,
    MicrophoneNotFoundError,
    RecordingError,
    get_latest_recording,
)


# ============================================================
# AudioConfig 테스트
# ============================================================

class TestAudioConfig:
    """AudioConfig 설정 클래스 테스트"""

    def test_audio_config_defaults(self):
        """기본값 확인"""
        config = AudioConfig()
        assert config.sample_rate == 16000
        assert config.channels == 1
        assert config.chunk_size == 1024
        # format은 pyaudio.paInt16 상수 (8)

    def test_audio_config_custom_values(self):
        """사용자 정의 값 설정"""
        config = AudioConfig(sample_rate=44100, channels=2, chunk_size=2048)
        assert config.sample_rate == 44100
        assert config.channels == 2
        assert config.chunk_size == 2048


# ============================================================
# VoiceRecorder 초기화 테스트
# ============================================================

class TestVoiceRecorderInit:
    """VoiceRecorder 초기화 테스트"""

    def test_init_creates_output_dir(self, temp_dir, mock_pyaudio):
        """출력 디렉토리 생성 확인"""
        output_dir = temp_dir / "new_recordings"
        assert not output_dir.exists()

        recorder = VoiceRecorder(output_dir=str(output_dir))
        assert output_dir.exists()

    def test_init_with_custom_config(self, temp_recordings_dir, mock_pyaudio):
        """사용자 정의 설정 적용"""
        config = AudioConfig(sample_rate=44100)
        recorder = VoiceRecorder(config=config, output_dir=str(temp_recordings_dir))

        assert recorder.config.sample_rate == 44100

    def test_init_default_state(self, temp_recordings_dir, mock_pyaudio):
        """초기 상태 확인"""
        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))

        assert recorder._pyaudio is None
        assert recorder._stream is None
        assert recorder._frames == []
        assert recorder._recording is False
        assert recorder._record_thread is None
        assert recorder._last_recording_path is None


# ============================================================
# 장치 목록 테스트
# ============================================================

class TestListInputDevices:
    """list_input_devices 메서드 테스트"""

    def test_list_input_devices(self, temp_recordings_dir, mock_pyaudio):
        """입력 장치 목록 반환"""
        _, mock_instance, _ = mock_pyaudio

        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))
        devices = recorder.list_input_devices()

        assert len(devices) == 2
        assert devices[0]["name"] == "Built-in Microphone"
        assert devices[1]["name"] == "USB Microphone"
        assert devices[0]["channels"] == 2
        assert devices[1]["channels"] == 1

    def test_list_input_devices_no_mic(self, temp_recordings_dir, mock_pyaudio_no_devices):
        """마이크 없을 때 빈 목록"""
        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))
        devices = recorder.list_input_devices()

        assert devices == []


# ============================================================
# 녹음 시작 테스트
# ============================================================

class TestStartRecording:
    """start_recording 메서드 테스트"""

    def test_start_recording_success(self, temp_recordings_dir, mock_pyaudio):
        """녹음 시작 성공"""
        _, mock_instance, mock_stream = mock_pyaudio

        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))
        recorder.start_recording()

        assert recorder._recording is True
        assert recorder._stream is mock_stream
        assert mock_instance.open.called

        # 정리
        recorder._recording = False
        if recorder._record_thread:
            recorder._record_thread.join(timeout=1)

    def test_start_recording_already_recording(self, temp_recordings_dir, mock_pyaudio):
        """이미 녹음 중일 때 예외"""
        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))
        recorder._recording = True

        with pytest.raises(RecordingError, match="이미 녹음 중"):
            recorder.start_recording()

    def test_start_recording_no_mic(self, temp_recordings_dir, mock_pyaudio_no_devices):
        """마이크 없을 때 예외"""
        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))

        with pytest.raises(MicrophoneNotFoundError, match="마이크가 없습니다"):
            recorder.start_recording()

    def test_start_recording_stream_error(self, temp_recordings_dir, mock_pyaudio):
        """스트림 열기 실패 시 예외"""
        _, mock_instance, _ = mock_pyaudio
        mock_instance.open.side_effect = Exception("Stream error")

        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))

        with pytest.raises(RecordingError, match="스트림을 열 수 없습니다"):
            recorder.start_recording()


# ============================================================
# 녹음 중지 테스트
# ============================================================

class TestStopRecording:
    """stop_recording 메서드 테스트"""

    def test_stop_recording_saves_wav(self, temp_recordings_dir, mock_pyaudio):
        """녹음 중지 후 WAV 저장"""
        _, mock_instance, mock_stream = mock_pyaudio

        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))
        recorder.start_recording()

        # 짧은 녹음 시간
        time.sleep(0.1)

        wav_path = recorder.stop_recording()

        assert wav_path.exists()
        assert wav_path.suffix == ".wav"
        assert wav_path.parent == temp_recordings_dir
        assert "recording_" in wav_path.name

    def test_stop_recording_not_recording(self, temp_recordings_dir, mock_pyaudio):
        """녹음 중이 아닐 때 예외"""
        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))

        with pytest.raises(RecordingError, match="녹음 중이 아닙니다"):
            recorder.stop_recording()

    def test_stop_recording_updates_last_path(self, temp_recordings_dir, mock_pyaudio):
        """마지막 녹음 경로 업데이트"""
        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))
        recorder.start_recording()

        time.sleep(0.1)
        wav_path = recorder.stop_recording()

        assert recorder.get_last_recording() == wav_path


# ============================================================
# 컨텍스트 매니저 테스트
# ============================================================

class TestContextManager:
    """컨텍스트 매니저 테스트"""

    def test_context_manager_cleanup(self, temp_recordings_dir, mock_pyaudio):
        """컨텍스트 종료 시 정리"""
        _, mock_instance, _ = mock_pyaudio

        with VoiceRecorder(output_dir=str(temp_recordings_dir)) as recorder:
            # PyAudio 초기화
            recorder.list_input_devices()
            assert recorder._pyaudio is not None

        # 종료 후 정리됨
        assert recorder._pyaudio is None
        mock_instance.terminate.assert_called_once()

    def test_context_manager_stops_recording(self, temp_recordings_dir, mock_pyaudio):
        """녹음 중 컨텍스트 종료 시 녹음 중지"""
        with VoiceRecorder(output_dir=str(temp_recordings_dir)) as recorder:
            recorder.start_recording()
            assert recorder._recording is True

        # 종료 후 녹음 중지
        assert recorder._recording is False


# ============================================================
# 상태 조회 테스트
# ============================================================

class TestRecorderState:
    """녹음 상태 조회 테스트"""

    def test_is_recording_false(self, temp_recordings_dir, mock_pyaudio):
        """녹음 전 상태"""
        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))
        assert recorder.is_recording() is False

    def test_is_recording_true(self, temp_recordings_dir, mock_pyaudio):
        """녹음 중 상태"""
        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))
        recorder.start_recording()

        assert recorder.is_recording() is True

        # 정리
        recorder._recording = False
        if recorder._record_thread:
            recorder._record_thread.join(timeout=1)

    def test_get_last_recording_none(self, temp_recordings_dir, mock_pyaudio):
        """녹음 전 마지막 경로 None"""
        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))
        assert recorder.get_last_recording() is None


# ============================================================
# get_latest_recording 함수 테스트
# ============================================================

class TestGetLatestRecording:
    """get_latest_recording 헬퍼 함수 테스트"""

    def test_get_latest_recording_success(self, multiple_wav_files, temp_recordings_dir):
        """최신 녹음 파일 반환"""
        latest = get_latest_recording(str(temp_recordings_dir))

        # 가장 최신 타임스탬프 파일
        assert latest is not None
        assert "20240101_120000" in latest.name

    def test_get_latest_recording_empty_dir(self, temp_recordings_dir):
        """빈 디렉토리"""
        latest = get_latest_recording(str(temp_recordings_dir))
        assert latest is None

    def test_get_latest_recording_no_dir(self, temp_dir):
        """디렉토리 없음"""
        latest = get_latest_recording(str(temp_dir / "nonexistent"))
        assert latest is None

    def test_get_latest_recording_single_file(self, sample_wav_file, temp_recordings_dir):
        """단일 파일"""
        latest = get_latest_recording(str(temp_recordings_dir))
        assert latest == sample_wav_file
