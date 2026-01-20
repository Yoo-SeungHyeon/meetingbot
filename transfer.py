"""
WAV 파일을 Markdown 회의록으로 변환하는 파일
faster-whisper (STT) + pyannote-audio (화자 분리) 사용
"""

import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from faster_whisper import WhisperModel

# .env 파일에서 환경변수 로드
load_dotenv()

# huggingface_hub 호환성 패치 (pyannote-audio가 구버전 API 사용)
import huggingface_hub
_original_hf_hub_download = huggingface_hub.hf_hub_download

def _patched_hf_hub_download(*args, **kwargs):
    # use_auth_token -> token 변환
    if "use_auth_token" in kwargs:
        kwargs["token"] = kwargs.pop("use_auth_token")
    return _original_hf_hub_download(*args, **kwargs)

huggingface_hub.hf_hub_download = _patched_hf_hub_download


# ============================================================
# 예외 클래스
# ============================================================

class TranscriptionError(Exception):
    """변환 기본 예외 클래스"""
    pass


class ModelLoadError(TranscriptionError):
    """모델 로딩 실패 예외"""
    pass


class AudioProcessingError(TranscriptionError):
    """오디오 처리 실패 예외"""
    pass


# ============================================================
# 설정 및 데이터 클래스
# ============================================================

@dataclass
class TranscriptionConfig:
    """변환 설정"""
    whisper_model_path: str = "./models/faster-whisper-large-v3-turbo-ct2"
    pyannote_model_id: str = "pyannote/speaker-diarization-3.1"
    hf_token: Optional[str] = None
    min_speakers: int = 1
    max_speakers: int = 8
    output_dir: str = "./md"
    merge_threshold: float = 2.0  # 같은 화자 병합 임계값 (초)

    def __post_init__(self):
        # HF 토큰이 없으면 환경변수에서 가져오기
        if self.hf_token is None:
            self.hf_token = os.environ.get("HF_TOKEN")


@dataclass
class TranscribedSegment:
    """개별 발화 세그먼트"""
    start: float  # 시작 시간 (초)
    end: float  # 종료 시간 (초)
    text: str  # 변환된 텍스트
    speaker: str = "Unknown"  # 화자 ID


@dataclass
class TranscriptionResult:
    """전체 변환 결과"""
    segments: list[TranscribedSegment] = field(default_factory=list)
    language: str = "unknown"
    language_probability: float = 0.0
    duration: float = 0.0
    speakers: list[str] = field(default_factory=list)
    audio_path: str = ""
    created_at: datetime = field(default_factory=datetime.now)


# ============================================================
# 화자 이름 변환
# ============================================================

SPEAKER_NAMES = ["화자A", "화자B", "화자C", "화자D", "화자E", "화자F", "화자G", "화자H"]


def get_speaker_name(speaker_id: str) -> str:
    """
    pyannote 화자 ID를 한글 화자 이름으로 변환

    Args:
        speaker_id: pyannote 화자 ID (예: "SPEAKER_00")

    Returns:
        한글 화자 이름 (예: "화자A")
    """
    try:
        # "SPEAKER_00" -> 0
        idx = int(speaker_id.split("_")[-1])
        if 0 <= idx < len(SPEAKER_NAMES):
            return SPEAKER_NAMES[idx]
    except (ValueError, IndexError):
        pass
    return speaker_id


# ============================================================
# AudioTranscriber 클래스
# ============================================================

class AudioTranscriber:
    """faster-whisper + pyannote 통합 변환기"""

    def __init__(self, config: Optional[TranscriptionConfig] = None):
        """
        AudioTranscriber 초기화

        Args:
            config: 변환 설정 (기본값 사용 시 None)
        """
        self.config = config or TranscriptionConfig()
        self._whisper_model: Optional[WhisperModel] = None
        self._diarization_pipeline = None

        # 출력 디렉토리 생성
        Path(self.config.output_dir).mkdir(parents=True, exist_ok=True)

    def _load_whisper_model(self) -> WhisperModel:
        """faster-whisper 모델 로드"""
        if self._whisper_model is None:
            model_path = Path(self.config.whisper_model_path)
            if not model_path.exists():
                raise ModelLoadError(
                    f"Whisper 모델을 찾을 수 없습니다: {model_path}\n"
                    "먼저 'python model_install.py'를 실행하세요."
                )

            # CUDA 가용성 먼저 확인 (Segmentation fault 방지)
            device = "cpu"
            compute_type = "int8"

            try:
                import torch
                if torch.cuda.is_available():
                    device = "cuda"
                    compute_type = "float16"
            except ImportError:
                pass

            self._whisper_model = WhisperModel(
                str(model_path),
                device=device,
                compute_type=compute_type
            )

        return self._whisper_model

    def _load_diarization_pipeline(self):
        """pyannote 화자 분리 파이프라인 로드"""
        if self._diarization_pipeline is None:
            if not self.config.hf_token:
                raise ModelLoadError(
                    "HuggingFace 토큰이 설정되지 않았습니다.\n"
                    "환경변수 HF_TOKEN을 설정하거나 config.hf_token에 토큰을 전달하세요."
                )

            try:
                from pyannote.audio import Pipeline

                self._diarization_pipeline = Pipeline.from_pretrained(
                    self.config.pyannote_model_id
                )

                # GPU 사용 가능하면 GPU로 이동
                try:
                    import torch
                    if torch.cuda.is_available():
                        self._diarization_pipeline.to(torch.device("cuda"))
                except Exception:
                    pass

            except Exception as e:
                raise ModelLoadError(f"pyannote 모델 로드 실패: {e}")

        return self._diarization_pipeline

    def transcribe(self, audio_path: str | Path) -> TranscriptionResult:
        """
        오디오 파일을 텍스트로 변환

        Args:
            audio_path: WAV 파일 경로

        Returns:
            TranscriptionResult 객체
        """
        audio_path = Path(audio_path)
        if not audio_path.exists():
            raise AudioProcessingError(f"오디오 파일을 찾을 수 없습니다: {audio_path}")

        print(f"변환 시작: {audio_path.name}")

        # 1. faster-whisper로 STT 수행
        print("  [1/3] 음성 인식 중...")
        whisper_model = self._load_whisper_model()
        segments_generator, info = whisper_model.transcribe(
            str(audio_path),
            beam_size=5,
            word_timestamps=True
        )

        # 세그먼트를 리스트로 변환
        whisper_segments = list(segments_generator)

        # 2. pyannote로 화자 분리 수행
        print("  [2/3] 화자 분리 중...")
        diarization_pipeline = self._load_diarization_pipeline()
        diarization = diarization_pipeline(
            str(audio_path),
            min_speakers=self.config.min_speakers,
            max_speakers=self.config.max_speakers
        )

        # 3. 화자-텍스트 병합
        print("  [3/3] 결과 병합 중...")
        transcribed_segments = self._merge_segments(whisper_segments, diarization)

        # 결과 생성
        speakers = list(set(seg.speaker for seg in transcribed_segments))
        speakers.sort()

        result = TranscriptionResult(
            segments=transcribed_segments,
            language=info.language,
            language_probability=info.language_probability,
            duration=info.duration,
            speakers=speakers,
            audio_path=str(audio_path),
            created_at=datetime.now()
        )

        print(f"변환 완료! (언어: {info.language}, 화자: {len(speakers)}명)")
        return result

    def _merge_segments(self, whisper_segments, diarization) -> list[TranscribedSegment]:
        """
        whisper 세그먼트와 pyannote 화자 정보 병합

        Args:
            whisper_segments: faster-whisper 세그먼트 리스트
            diarization: pyannote 화자 분리 결과

        Returns:
            병합된 TranscribedSegment 리스트
        """
        segments = []

        for ws in whisper_segments:
            # 세그먼트 중간 시점 계산
            mid_time = (ws.start + ws.end) / 2

            # 해당 시점의 화자 찾기
            speaker = "Unknown"
            for turn, _, spk in diarization.itertracks(yield_label=True):
                if turn.start <= mid_time <= turn.end:
                    speaker = get_speaker_name(spk)
                    break

            segments.append(TranscribedSegment(
                start=ws.start,
                end=ws.end,
                text=ws.text.strip(),
                speaker=speaker
            ))

        # 연속된 같은 화자 세그먼트 병합
        merged = self._merge_consecutive_segments(segments)
        return merged

    def _merge_consecutive_segments(
        self,
        segments: list[TranscribedSegment]
    ) -> list[TranscribedSegment]:
        """연속된 같은 화자 세그먼트 병합"""
        if not segments:
            return []

        merged = [segments[0]]

        for seg in segments[1:]:
            last = merged[-1]

            # 같은 화자이고 시간 간격이 임계값 이내면 병합
            if (seg.speaker == last.speaker and
                    seg.start - last.end <= self.config.merge_threshold):
                merged[-1] = TranscribedSegment(
                    start=last.start,
                    end=seg.end,
                    text=f"{last.text} {seg.text}",
                    speaker=last.speaker
                )
            else:
                merged.append(seg)

        return merged


# ============================================================
# 헬퍼 함수
# ============================================================

def format_timestamp(seconds: float) -> str:
    """
    초를 [MM:SS] 형식으로 변환

    Args:
        seconds: 시간 (초)

    Returns:
        "[MM:SS]" 형식 문자열
    """
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"[{minutes:02d}:{secs:02d}]"


def format_duration(seconds: float) -> str:
    """
    초를 MM:SS 형식으로 변환

    Args:
        seconds: 시간 (초)

    Returns:
        "MM:SS" 형식 문자열
    """
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes:02d}:{secs:02d}"


def get_language_name(code: str) -> str:
    """언어 코드를 한글 이름으로 변환"""
    languages = {
        "ko": "한국어",
        "en": "영어",
        "ja": "일본어",
        "zh": "중국어",
        "es": "스페인어",
        "fr": "프랑스어",
        "de": "독일어",
    }
    return languages.get(code, code)


def generate_markdown(result: TranscriptionResult) -> str:
    """
    TranscriptionResult를 Markdown 형식으로 변환

    Args:
        result: 변환 결과

    Returns:
        Markdown 형식 문자열
    """
    audio_filename = Path(result.audio_path).name
    date_str = result.created_at.strftime("%Y-%m-%d %H:%M:%S")
    duration_str = format_duration(result.duration)
    speakers_str = ", ".join(result.speakers)
    language_name = get_language_name(result.language)
    confidence = result.language_probability * 100

    lines = [
        "# 회의록",
        "",
        f"**날짜**: {date_str}",
        f"**파일**: {audio_filename}",
        f"**총 시간**: {duration_str}",
        f"**참석자**: {speakers_str} ({len(result.speakers)}명)",
        f"**언어**: {language_name} (신뢰도: {confidence:.1f}%)",
        "",
        "---",
        "",
        "## 내용",
        "",
    ]

    for seg in result.segments:
        timestamp = format_timestamp(seg.start)
        lines.append(f"{timestamp} **{seg.speaker}**: {seg.text}")
        lines.append("")

    return "\n".join(lines)


def save_markdown(result: TranscriptionResult, output_dir: str = "./md") -> Path:
    """
    변환 결과를 Markdown 파일로 저장

    Args:
        result: 변환 결과
        output_dir: 출력 디렉토리

    Returns:
        저장된 파일 경로
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 파일명 생성 (원본 파일명 기반)
    audio_name = Path(result.audio_path).stem
    md_path = output_path / f"{audio_name}.md"

    markdown = generate_markdown(result)
    md_path.write_text(markdown, encoding="utf-8")

    return md_path


def transcribe_recording(
    audio_path: str | Path,
    config: Optional[TranscriptionConfig] = None
) -> Path:
    """
    단일 파일 변환 및 저장

    Args:
        audio_path: WAV 파일 경로
        config: 변환 설정

    Returns:
        저장된 Markdown 파일 경로
    """
    transcriber = AudioTranscriber(config)
    result = transcriber.transcribe(audio_path)
    md_path = save_markdown(result, transcriber.config.output_dir)
    print(f"회의록 저장됨: {md_path}")
    return md_path


def transcribe_latest_recording(
    recordings_dir: str = "./recordings",
    config: Optional[TranscriptionConfig] = None
) -> Optional[Path]:
    """
    최신 녹음 파일 변환 (get_voice.py 연동)

    Args:
        recordings_dir: 녹음 파일 디렉토리
        config: 변환 설정

    Returns:
        저장된 Markdown 파일 경로 (녹음 파일 없으면 None)
    """
    from get_voice import get_latest_recording

    latest = get_latest_recording(recordings_dir)
    if latest is None:
        print("변환할 녹음 파일이 없습니다.")
        return None

    return transcribe_recording(latest, config)


# ============================================================
# 테스트 코드
# ============================================================

if __name__ == "__main__":
    print("=" * 50)
    print("MeetingBot 음성 변환 테스트")
    print("=" * 50)

    # 최신 녹음 파일 변환
    result = transcribe_latest_recording()

    if result:
        print(f"\n변환 완료!")
        print(f"회의록 파일: {result}")

        # 생성된 Markdown 내용 출력
        print("\n" + "=" * 50)
        print("생성된 회의록 미리보기:")
        print("=" * 50)
        print(result.read_text(encoding="utf-8")[:1000])
        if result.stat().st_size > 1000:
            print("... (생략)")
    else:
        print("\n변환할 녹음 파일이 없습니다.")
        print("먼저 'python get_voice.py'로 녹음을 진행하세요.")
