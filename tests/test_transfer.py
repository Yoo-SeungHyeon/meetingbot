"""
transfer.py (AudioTranscriber) 단위 테스트
"""

from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from transfer import (
    TranscriptionConfig,
    TranscribedSegment,
    TranscriptionResult,
    AudioTranscriber,
    ModelLoadError,
    AudioProcessingError,
    get_speaker_name,
    format_timestamp,
    format_duration,
    get_language_name,
    generate_markdown,
)


# ============================================================
# TranscriptionConfig 테스트
# ============================================================

class TestTranscriptionConfig:
    """TranscriptionConfig 설정 클래스 테스트"""

    def test_transcription_config_defaults(self, no_hf_token):
        """기본값 확인"""
        config = TranscriptionConfig()

        assert config.whisper_model_path == "./models/faster-whisper-large-v3-turbo-ct2"
        assert config.pyannote_model_id == "pyannote/speaker-diarization-3.1"
        assert config.min_speakers == 1
        assert config.max_speakers == 8
        assert config.output_dir == "./md"
        assert config.merge_threshold == 2.0

    def test_transcription_config_hf_token_from_env(self, mock_hf_token):
        """환경변수에서 HF 토큰 로드"""
        config = TranscriptionConfig()
        assert config.hf_token == "test_token_12345"

    def test_transcription_config_hf_token_explicit(self, no_hf_token):
        """명시적 HF 토큰 설정"""
        config = TranscriptionConfig(hf_token="explicit_token")
        assert config.hf_token == "explicit_token"


# ============================================================
# 헬퍼 함수 테스트
# ============================================================

class TestGetSpeakerName:
    """get_speaker_name 함수 테스트"""

    def test_speaker_00(self):
        """SPEAKER_00 -> 화자A"""
        assert get_speaker_name("SPEAKER_00") == "화자A"

    def test_speaker_01(self):
        """SPEAKER_01 -> 화자B"""
        assert get_speaker_name("SPEAKER_01") == "화자B"

    def test_speaker_07(self):
        """SPEAKER_07 -> 화자H"""
        assert get_speaker_name("SPEAKER_07") == "화자H"

    def test_speaker_out_of_range(self):
        """범위 초과 시 원본 반환"""
        assert get_speaker_name("SPEAKER_99") == "SPEAKER_99"

    def test_invalid_format(self):
        """잘못된 형식 시 원본 반환"""
        assert get_speaker_name("Unknown") == "Unknown"
        assert get_speaker_name("") == ""


class TestFormatTimestamp:
    """format_timestamp 함수 테스트"""

    def test_format_zero(self):
        """0초"""
        assert format_timestamp(0) == "[00:00]"

    def test_format_seconds(self):
        """초 단위"""
        assert format_timestamp(45) == "[00:45]"

    def test_format_minutes(self):
        """분 단위"""
        assert format_timestamp(125) == "[02:05]"

    def test_format_float(self):
        """소수점 초"""
        assert format_timestamp(90.5) == "[01:30]"


class TestFormatDuration:
    """format_duration 함수 테스트"""

    def test_format_zero(self):
        """0초"""
        assert format_duration(0) == "00:00"

    def test_format_minutes(self):
        """분 단위"""
        assert format_duration(325) == "05:25"


class TestGetLanguageName:
    """get_language_name 함수 테스트"""

    def test_korean(self):
        """한국어"""
        assert get_language_name("ko") == "한국어"

    def test_english(self):
        """영어"""
        assert get_language_name("en") == "영어"

    def test_unknown(self):
        """알 수 없는 언어"""
        assert get_language_name("xyz") == "xyz"


# ============================================================
# generate_markdown 테스트
# ============================================================

class TestGenerateMarkdown:
    """generate_markdown 함수 테스트"""

    def test_generate_markdown_basic(self):
        """기본 마크다운 생성"""
        result = TranscriptionResult(
            segments=[
                TranscribedSegment(start=0.0, end=2.5, text="안녕하세요.", speaker="화자A"),
                TranscribedSegment(start=3.0, end=5.5, text="반갑습니다.", speaker="화자B"),
            ],
            language="ko",
            language_probability=0.95,
            duration=60.0,
            speakers=["화자A", "화자B"],
            audio_path="recording.wav",
            created_at=datetime(2024, 1, 15, 14, 30, 0)
        )

        md = generate_markdown(result)

        assert "# 회의록" in md
        assert "**날짜**: 2024-01-15 14:30:00" in md
        assert "**파일**: recording.wav" in md
        assert "**총 시간**: 01:00" in md
        assert "**참석자**: 화자A, 화자B (2명)" in md
        assert "**언어**: 한국어 (신뢰도: 95.0%)" in md
        assert "[00:00] **화자A**: 안녕하세요." in md
        assert "[00:03] **화자B**: 반갑습니다." in md

    def test_generate_markdown_empty_segments(self):
        """빈 세그먼트"""
        result = TranscriptionResult(
            segments=[],
            language="ko",
            language_probability=0.9,
            duration=0.0,
            speakers=[],
            audio_path="empty.wav",
            created_at=datetime(2024, 1, 1, 0, 0, 0)
        )

        md = generate_markdown(result)

        assert "# 회의록" in md
        assert "## 내용" in md


# ============================================================
# AudioTranscriber 초기화 테스트
# ============================================================

class TestAudioTranscriberInit:
    """AudioTranscriber 초기화 테스트"""

    def test_init_creates_output_dir(self, temp_dir, mock_hf_token):
        """출력 디렉토리 생성"""
        output_dir = temp_dir / "new_md"
        config = TranscriptionConfig(output_dir=str(output_dir))

        transcriber = AudioTranscriber(config)

        assert output_dir.exists()

    def test_init_default_state(self, temp_md_dir, mock_hf_token):
        """초기 상태 확인"""
        config = TranscriptionConfig(output_dir=str(temp_md_dir))
        transcriber = AudioTranscriber(config)

        assert transcriber._whisper_model is None
        assert transcriber._diarization_pipeline is None


# ============================================================
# 모델 로딩 테스트
# ============================================================

class TestModelLoading:
    """모델 로딩 테스트"""

    def test_load_whisper_model_not_found(self, temp_md_dir, mock_hf_token):
        """Whisper 모델 없을 때 예외"""
        config = TranscriptionConfig(
            whisper_model_path="./nonexistent_model",
            output_dir=str(temp_md_dir)
        )
        transcriber = AudioTranscriber(config)

        with pytest.raises(ModelLoadError, match="모델을 찾을 수 없습니다"):
            transcriber._load_whisper_model()

    def test_load_diarization_no_token(self, temp_md_dir, no_hf_token):
        """HF 토큰 없을 때 예외"""
        config = TranscriptionConfig(output_dir=str(temp_md_dir))
        transcriber = AudioTranscriber(config)

        with pytest.raises(ModelLoadError, match="토큰이 설정되지 않았습니다"):
            transcriber._load_diarization_pipeline()


# ============================================================
# transcribe 테스트
# ============================================================

class TestTranscribe:
    """transcribe 메서드 테스트"""

    def test_transcribe_file_not_found(self, temp_md_dir, mock_hf_token):
        """오디오 파일 없을 때 예외"""
        config = TranscriptionConfig(output_dir=str(temp_md_dir))
        transcriber = AudioTranscriber(config)

        with pytest.raises(AudioProcessingError, match="파일을 찾을 수 없습니다"):
            transcriber.transcribe("nonexistent.wav")

    def test_transcribe_success(
        self,
        sample_wav_file,
        temp_md_dir,
        mock_hf_token,
        mock_whisper_model,
        mock_diarization_pipeline
    ):
        """전체 변환 성공 (mock)"""
        config = TranscriptionConfig(output_dir=str(temp_md_dir))
        transcriber = AudioTranscriber(config)

        # Mock 모델 주입
        transcriber._whisper_model = mock_whisper_model
        transcriber._diarization_pipeline = mock_diarization_pipeline

        result = transcriber.transcribe(sample_wav_file)

        assert result.language == "ko"
        assert result.language_probability == 0.95
        assert result.duration == 10.0
        assert len(result.segments) > 0
        assert str(sample_wav_file) in result.audio_path


# ============================================================
# _merge_consecutive_segments 테스트
# ============================================================

class TestMergeConsecutiveSegments:
    """_merge_consecutive_segments 메서드 테스트"""

    def test_merge_empty(self, temp_md_dir, mock_hf_token):
        """빈 리스트"""
        config = TranscriptionConfig(output_dir=str(temp_md_dir))
        transcriber = AudioTranscriber(config)

        result = transcriber._merge_consecutive_segments([])
        assert result == []

    def test_merge_single(self, temp_md_dir, mock_hf_token):
        """단일 세그먼트"""
        config = TranscriptionConfig(output_dir=str(temp_md_dir))
        transcriber = AudioTranscriber(config)

        segments = [TranscribedSegment(start=0, end=5, text="Hello", speaker="화자A")]
        result = transcriber._merge_consecutive_segments(segments)

        assert len(result) == 1
        assert result[0].text == "Hello"

    def test_merge_same_speaker(self, temp_md_dir, mock_hf_token):
        """같은 화자 병합"""
        config = TranscriptionConfig(output_dir=str(temp_md_dir), merge_threshold=2.0)
        transcriber = AudioTranscriber(config)

        segments = [
            TranscribedSegment(start=0, end=2, text="Hello", speaker="화자A"),
            TranscribedSegment(start=2.5, end=4, text="world", speaker="화자A"),  # 0.5초 간격
        ]
        result = transcriber._merge_consecutive_segments(segments)

        assert len(result) == 1
        assert result[0].text == "Hello world"
        assert result[0].start == 0
        assert result[0].end == 4

    def test_no_merge_different_speaker(self, temp_md_dir, mock_hf_token):
        """다른 화자는 병합 안함"""
        config = TranscriptionConfig(output_dir=str(temp_md_dir))
        transcriber = AudioTranscriber(config)

        segments = [
            TranscribedSegment(start=0, end=2, text="Hello", speaker="화자A"),
            TranscribedSegment(start=2.5, end=4, text="Hi", speaker="화자B"),
        ]
        result = transcriber._merge_consecutive_segments(segments)

        assert len(result) == 2

    def test_no_merge_large_gap(self, temp_md_dir, mock_hf_token):
        """시간 간격 크면 병합 안함"""
        config = TranscriptionConfig(output_dir=str(temp_md_dir), merge_threshold=2.0)
        transcriber = AudioTranscriber(config)

        segments = [
            TranscribedSegment(start=0, end=2, text="Hello", speaker="화자A"),
            TranscribedSegment(start=5, end=7, text="world", speaker="화자A"),  # 3초 간격
        ]
        result = transcriber._merge_consecutive_segments(segments)

        assert len(result) == 2


# ============================================================
# TranscribedSegment 데이터 클래스 테스트
# ============================================================

class TestTranscribedSegment:
    """TranscribedSegment 데이터 클래스 테스트"""

    def test_segment_creation(self):
        """세그먼트 생성"""
        seg = TranscribedSegment(start=1.5, end=3.5, text="테스트", speaker="화자A")

        assert seg.start == 1.5
        assert seg.end == 3.5
        assert seg.text == "테스트"
        assert seg.speaker == "화자A"

    def test_segment_default_speaker(self):
        """기본 화자"""
        seg = TranscribedSegment(start=0, end=1, text="테스트")
        assert seg.speaker == "Unknown"


# ============================================================
# TranscriptionResult 데이터 클래스 테스트
# ============================================================

class TestTranscriptionResult:
    """TranscriptionResult 데이터 클래스 테스트"""

    def test_result_defaults(self):
        """기본값"""
        result = TranscriptionResult()

        assert result.segments == []
        assert result.language == "unknown"
        assert result.language_probability == 0.0
        assert result.duration == 0.0
        assert result.speakers == []
        assert result.audio_path == ""
        assert isinstance(result.created_at, datetime)

    def test_result_with_values(self):
        """값 설정"""
        result = TranscriptionResult(
            language="en",
            duration=120.5,
            speakers=["화자A"]
        )

        assert result.language == "en"
        assert result.duration == 120.5
        assert result.speakers == ["화자A"]
