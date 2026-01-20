"""
마이크로 목소리를 입력받는 파일
PyAudio를 사용한 실시간 마이크 음성 입력 기능
"""

import os
import wave
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import pyaudio


# ============================================================
# 예외 클래스
# ============================================================

class VoiceRecorderError(Exception):
    """음성 녹음기 기본 예외 클래스"""
    pass


class MicrophoneNotFoundError(VoiceRecorderError):
    """마이크를 찾을 수 없을 때 발생하는 예외"""
    pass


class RecordingError(VoiceRecorderError):
    """녹음 중 오류가 발생했을 때 발생하는 예외"""
    pass


# ============================================================
# 오디오 설정
# ============================================================

@dataclass
class AudioConfig:
    """오디오 녹음 설정"""
    sample_rate: int = 16000  # Whisper 모델 표준
    channels: int = 1  # 모노 (음성 인식에 적합)
    chunk_size: int = 1024  # 지연/CPU 균형
    format: int = pyaudio.paInt16  # 16비트 PCM (WAV 호환성)


# ============================================================
# VoiceRecorder 클래스
# ============================================================

class VoiceRecorder:
    """실시간 마이크 음성 녹음 클래스"""

    def __init__(
        self,
        config: Optional[AudioConfig] = None,
        output_dir: str = "./recordings"
    ):
        """
        VoiceRecorder 초기화

        Args:
            config: 오디오 설정 (기본값 사용 시 None)
            output_dir: 녹음 파일 저장 디렉토리
        """
        self.config = config or AudioConfig()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._pyaudio: Optional[pyaudio.PyAudio] = None
        self._stream: Optional[pyaudio.Stream] = None
        self._frames: list[bytes] = []
        self._recording = False
        self._record_thread: Optional[threading.Thread] = None
        self._last_recording_path: Optional[Path] = None

    def _init_pyaudio(self) -> None:
        """PyAudio 인스턴스 초기화"""
        if self._pyaudio is None:
            self._pyaudio = pyaudio.PyAudio()

    def list_input_devices(self) -> list[dict]:
        """
        사용 가능한 입력 장치(마이크) 목록 반환

        Returns:
            입력 장치 정보 딕셔너리 리스트
        """
        self._init_pyaudio()
        devices = []
        for i in range(self._pyaudio.get_device_count()):
            device_info = self._pyaudio.get_device_info_by_index(i)
            if device_info["maxInputChannels"] > 0:
                devices.append({
                    "index": i,
                    "name": device_info["name"],
                    "channels": device_info["maxInputChannels"],
                    "sample_rate": int(device_info["defaultSampleRate"])
                })
        return devices

    def start_recording(self, device_index: Optional[int] = None) -> None:
        """
        녹음 시작

        Args:
            device_index: 사용할 마이크 인덱스 (None이면 기본 장치)

        Raises:
            MicrophoneNotFoundError: 마이크를 찾을 수 없을 때
            RecordingError: 이미 녹음 중일 때
        """
        if self._recording:
            raise RecordingError("이미 녹음 중입니다.")

        self._init_pyaudio()

        # 마이크 확인
        devices = self.list_input_devices()
        if not devices:
            raise MicrophoneNotFoundError("사용 가능한 마이크가 없습니다.")

        # 스트림 열기
        try:
            self._stream = self._pyaudio.open(
                format=self.config.format,
                channels=self.config.channels,
                rate=self.config.sample_rate,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=self.config.chunk_size
            )
        except Exception as e:
            raise RecordingError(f"오디오 스트림을 열 수 없습니다: {e}")

        self._frames = []
        self._recording = True

        # 녹음 스레드 시작
        self._record_thread = threading.Thread(target=self._record_loop)
        self._record_thread.start()

    def _record_loop(self) -> None:
        """녹음 루프 (별도 스레드에서 실행)"""
        while self._recording:
            try:
                data = self._stream.read(
                    self.config.chunk_size,
                    exception_on_overflow=False
                )
                self._frames.append(data)
            except Exception:
                break

    def stop_recording(self) -> Path:
        """
        녹음 중지 및 WAV 파일 저장

        Returns:
            저장된 WAV 파일 경로

        Raises:
            RecordingError: 녹음 중이 아닐 때
        """
        if not self._recording:
            raise RecordingError("녹음 중이 아닙니다.")

        self._recording = False

        # 스레드 종료 대기
        if self._record_thread:
            self._record_thread.join(timeout=2.0)
            self._record_thread = None

        # 스트림 정리
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
            self._stream = None

        # WAV 파일 저장
        file_path = self._save_wav()
        self._last_recording_path = file_path

        return file_path

    def _save_wav(self) -> Path:
        """
        수집된 프레임을 WAV 파일로 저장

        Returns:
            저장된 파일 경로
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = self.output_dir / f"recording_{timestamp}.wav"

        with wave.open(str(file_path), "wb") as wf:
            wf.setnchannels(self.config.channels)
            wf.setsampwidth(
                self._pyaudio.get_sample_size(self.config.format)
            )
            wf.setframerate(self.config.sample_rate)
            wf.writeframes(b"".join(self._frames))

        return file_path

    def is_recording(self) -> bool:
        """
        현재 녹음 중인지 확인

        Returns:
            녹음 중이면 True
        """
        return self._recording

    def get_last_recording(self) -> Optional[Path]:
        """
        마지막 녹음 파일 경로 반환

        Returns:
            마지막 녹음 파일 경로 (없으면 None)
        """
        return self._last_recording_path

    def cleanup(self) -> None:
        """리소스 정리"""
        if self._recording:
            self._recording = False
            if self._record_thread:
                self._record_thread.join(timeout=2.0)

        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
            self._stream = None

        if self._pyaudio:
            self._pyaudio.terminate()
            self._pyaudio = None

    def __enter__(self):
        """컨텍스트 매니저 진입"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """컨텍스트 매니저 종료"""
        self.cleanup()
        return False


# ============================================================
# 헬퍼 함수
# ============================================================

def record_meeting(
    duration: Optional[float] = None,
    output_dir: str = "./recordings"
) -> Path:
    """
    간편 녹음 함수

    Args:
        duration: 녹음 시간(초). None이면 Enter 키 입력까지 녹음
        output_dir: 저장 디렉토리

    Returns:
        저장된 WAV 파일 경로
    """
    import time

    with VoiceRecorder(output_dir=output_dir) as recorder:
        print("녹음을 시작합니다...")
        recorder.start_recording()

        if duration:
            time.sleep(duration)
        else:
            input("녹음 중... Enter 키를 누르면 녹음이 종료됩니다.\n")

        print("녹음을 종료합니다...")
        file_path = recorder.stop_recording()
        print(f"녹음 파일 저장됨: {file_path}")

    return file_path


def get_latest_recording(recordings_dir: str = "./recordings") -> Optional[Path]:
    """
    최신 녹음 파일 경로 반환 (transfer.py 인터페이스)

    Args:
        recordings_dir: 녹음 파일 디렉토리

    Returns:
        최신 WAV 파일 경로 (없으면 None)
    """
    recordings_path = Path(recordings_dir)
    if not recordings_path.exists():
        return None

    wav_files = list(recordings_path.glob("recording_*.wav"))
    if not wav_files:
        return None

    # 파일명 기준 정렬 (타임스탬프 포함)
    return max(wav_files, key=lambda p: p.name)


# ============================================================
# 테스트 코드
# ============================================================

if __name__ == "__main__":
    import time

    print("=" * 50)
    print("VoiceRecorder 테스트")
    print("=" * 50)

    with VoiceRecorder() as recorder:
        # 마이크 목록 출력
        print("\n사용 가능한 마이크:")
        devices = recorder.list_input_devices()
        for device in devices:
            print(f"  [{device['index']}] {device['name']}")

        if not devices:
            print("마이크를 찾을 수 없습니다.")
            exit(1)

        # 5초 테스트 녹음
        print("\n5초 동안 테스트 녹음을 진행합니다...")
        recorder.start_recording()

        for i in range(5, 0, -1):
            print(f"  녹음 중... {i}초 남음")
            time.sleep(1)

        file_path = recorder.stop_recording()
        print(f"\n녹음 완료: {file_path}")
        print(f"파일 크기: {file_path.stat().st_size:,} bytes")

    # 최신 녹음 파일 확인
    latest = get_latest_recording()
    print(f"\n최신 녹음 파일: {latest}")

    print("\n테스트 완료!")
