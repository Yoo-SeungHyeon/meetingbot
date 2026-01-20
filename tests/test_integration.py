"""
통합 테스트: 녹음 → 변환 전체 파이프라인
"""

import time
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from get_voice import VoiceRecorder, get_latest_recording
from transfer import (
    AudioTranscriber,
    TranscriptionConfig,
    TranscriptionResult,
    TranscribedSegment,
    generate_markdown,
    save_markdown,
)


# ============================================================
# 전체 파이프라인 테스트
# ============================================================

class TestFullPipeline:
    """녹음 → 변환 전체 파이프라인 테스트"""

    def test_record_and_transcribe_pipeline(
        self,
        temp_dir,
        mock_pyaudio,
        mock_whisper_model,
        mock_diarization_pipeline,
        mock_hf_token
    ):
        """전체 파이프라인 성공 시나리오"""
        recordings_dir = temp_dir / "recordings"
        md_dir = temp_dir / "md"

        # 1. 녹음 시작/종료
        with VoiceRecorder(output_dir=str(recordings_dir)) as recorder:
            recorder.start_recording()
            time.sleep(0.1)  # 짧은 녹음
            wav_path = recorder.stop_recording()

        # WAV 파일 생성 확인
        assert wav_path.exists()
        assert wav_path.suffix == ".wav"

        # 2. 최신 녹음 파일 조회
        latest = get_latest_recording(str(recordings_dir))
        assert latest == wav_path

        # 3. 변환 (mock)
        config = TranscriptionConfig(output_dir=str(md_dir))
        transcriber = AudioTranscriber(config)
        transcriber._whisper_model = mock_whisper_model
        transcriber._diarization_pipeline = mock_diarization_pipeline

        result = transcriber.transcribe(latest)

        # 변환 결과 확인
        assert result.language == "ko"
        assert len(result.segments) > 0

        # 4. Markdown 저장
        md_path = save_markdown(result, str(md_dir))

        assert md_path.exists()
        assert md_path.suffix == ".md"

        # Markdown 내용 확인
        content = md_path.read_text(encoding="utf-8")
        assert "# 회의록" in content
        assert "화자" in content

    def test_pipeline_with_no_recording(self, temp_dir):
        """녹음 파일 없을 때"""
        recordings_dir = temp_dir / "recordings"
        recordings_dir.mkdir()

        latest = get_latest_recording(str(recordings_dir))
        assert latest is None


# ============================================================
# 녹음 → 파일 저장 테스트
# ============================================================

class TestRecordingToFile:
    """녹음 후 파일 저장 테스트"""

    def test_recording_creates_valid_wav(self, temp_recordings_dir, mock_pyaudio):
        """유효한 WAV 파일 생성"""
        import wave

        with VoiceRecorder(output_dir=str(temp_recordings_dir)) as recorder:
            recorder.start_recording()
            time.sleep(0.1)
            wav_path = recorder.stop_recording()

        # WAV 파일 유효성 확인
        with wave.open(str(wav_path), "rb") as wf:
            assert wf.getnchannels() == 1
            assert wf.getframerate() == 16000
            assert wf.getsampwidth() == 2

    def test_multiple_recordings(self, temp_recordings_dir, mock_pyaudio):
        """여러 번 녹음"""
        paths = []

        with VoiceRecorder(output_dir=str(temp_recordings_dir)) as recorder:
            for _ in range(3):
                recorder.start_recording()
                time.sleep(0.05)
                path = recorder.stop_recording()
                paths.append(path)
                time.sleep(0.01)  # 파일명 구분을 위한 짧은 대기

        # 모든 파일 생성 확인
        for path in paths:
            assert path.exists()

        # 최신 파일 확인
        latest = get_latest_recording(str(temp_recordings_dir))
        assert latest == paths[-1]


# ============================================================
# 변환 결과 → Markdown 저장 테스트
# ============================================================

class TestTranscriptionToMarkdown:
    """변환 결과 Markdown 저장 테스트"""

    def test_save_markdown_creates_file(self, temp_md_dir):
        """Markdown 파일 생성"""
        result = TranscriptionResult(
            segments=[
                TranscribedSegment(start=0, end=5, text="테스트 발화입니다.", speaker="화자A"),
            ],
            language="ko",
            language_probability=0.98,
            duration=30.0,
            speakers=["화자A"],
            audio_path="recording_20240101_120000.wav",
            created_at=datetime(2024, 1, 1, 12, 0, 0)
        )

        md_path = save_markdown(result, str(temp_md_dir))

        assert md_path.exists()
        assert md_path.name == "recording_20240101_120000.md"

    def test_markdown_content_format(self, temp_md_dir):
        """Markdown 내용 형식 확인"""
        result = TranscriptionResult(
            segments=[
                TranscribedSegment(start=0, end=2.5, text="안녕하세요.", speaker="화자A"),
                TranscribedSegment(start=3, end=5, text="반갑습니다.", speaker="화자B"),
            ],
            language="ko",
            language_probability=0.95,
            duration=60.0,
            speakers=["화자A", "화자B"],
            audio_path="test.wav",
            created_at=datetime(2024, 6, 15, 9, 30, 0)
        )

        md_content = generate_markdown(result)

        # 필수 섹션 확인
        assert "# 회의록" in md_content
        assert "**날짜**:" in md_content
        assert "**파일**:" in md_content
        assert "**총 시간**:" in md_content
        assert "**참석자**:" in md_content
        assert "**언어**:" in md_content
        assert "## 내용" in md_content

        # 발화 내용 확인
        assert "[00:00] **화자A**: 안녕하세요." in md_content
        assert "[00:03] **화자B**: 반갑습니다." in md_content


# ============================================================
# 에러 처리 통합 테스트
# ============================================================

class TestErrorHandling:
    """에러 처리 통합 테스트"""

    def test_transcribe_nonexistent_file(self, temp_md_dir, mock_hf_token):
        """존재하지 않는 파일 변환 시도"""
        from transfer import AudioProcessingError

        config = TranscriptionConfig(output_dir=str(temp_md_dir))
        transcriber = AudioTranscriber(config)

        with pytest.raises(AudioProcessingError):
            transcriber.transcribe("nonexistent.wav")

    def test_recording_cleanup_on_error(self, temp_recordings_dir, mock_pyaudio):
        """녹음 중 에러 발생 시 정리"""
        _, mock_instance, mock_stream = mock_pyaudio

        recorder = VoiceRecorder(output_dir=str(temp_recordings_dir))

        try:
            recorder.start_recording()
            # 강제로 녹음 중단 (에러 시뮬레이션)
            recorder._recording = False
            if recorder._record_thread:
                recorder._record_thread.join(timeout=1)
        finally:
            recorder.cleanup()

        assert recorder._pyaudio is None
        assert recorder._stream is None


# ============================================================
# 화자 분리 결과 통합 테스트
# ============================================================

class TestSpeakerDiarization:
    """화자 분리 결과 통합 테스트"""

    def test_multiple_speakers_in_result(
        self,
        sample_wav_file,
        temp_md_dir,
        mock_hf_token,
        mock_whisper_model,
        mock_diarization_pipeline
    ):
        """여러 화자가 결과에 포함"""
        config = TranscriptionConfig(output_dir=str(temp_md_dir))
        transcriber = AudioTranscriber(config)
        transcriber._whisper_model = mock_whisper_model
        transcriber._diarization_pipeline = mock_diarization_pipeline

        result = transcriber.transcribe(sample_wav_file)

        # 화자 정보 확인
        assert len(result.speakers) > 0
        for speaker in result.speakers:
            assert "화자" in speaker or speaker == "Unknown"

    def test_speaker_segments_ordered(
        self,
        sample_wav_file,
        temp_md_dir,
        mock_hf_token,
        mock_whisper_model,
        mock_diarization_pipeline
    ):
        """세그먼트가 시간순 정렬"""
        config = TranscriptionConfig(output_dir=str(temp_md_dir))
        transcriber = AudioTranscriber(config)
        transcriber._whisper_model = mock_whisper_model
        transcriber._diarization_pipeline = mock_diarization_pipeline

        result = transcriber.transcribe(sample_wav_file)

        # 시간순 확인
        for i in range(len(result.segments) - 1):
            assert result.segments[i].start <= result.segments[i + 1].start
