# MeetingBot 테스트 문서

## 개요

MeetingBot의 핵심 기능인 음성 녹음(`get_voice.py`)과 음성 변환(`transfer.py`)에 대한 자동화 테스트 문서입니다.

---

## 테스트 구조

```
MeetingBot/
├── tests/
│   ├── __init__.py           # 테스트 패키지
│   ├── conftest.py           # 공통 fixtures
│   ├── test_get_voice.py     # VoiceRecorder 단위 테스트
│   ├── test_transfer.py      # AudioTranscriber 단위 테스트
│   └── test_integration.py   # 통합 테스트
├── pyproject.toml            # pytest 설정 포함
└── test.md                   # 이 문서
```

---

## 테스트 의존성

```toml
# pyproject.toml
[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-cov>=4.1.0",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
addopts = "-v --tb=short"
```

---

## 1. 단위 테스트: get_voice.py

### 테스트 대상
| 파일 | 클래스/함수 | 위치 |
|------|-------------|------|
| `get_voice.py` | `AudioConfig` | Line 40-46 |
| `get_voice.py` | `VoiceRecorder` | Line 53-250 |
| `get_voice.py` | `get_latest_recording()` | Line 289-308 |

### 테스트 케이스 목록 (test_get_voice.py)

#### TestAudioConfig
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_audio_config_defaults` | 기본값 확인 (sample_rate=16000, channels=1, chunk_size=1024) | - |
| `test_audio_config_custom_values` | 사용자 정의 값 설정 | - |

#### TestVoiceRecorderInit
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_init_creates_output_dir` | 출력 디렉토리 자동 생성 확인 | PyAudio |
| `test_init_with_custom_config` | 사용자 정의 설정 적용 | PyAudio |
| `test_init_default_state` | 초기 상태 확인 (모든 필드 None/False/빈 리스트) | PyAudio |

#### TestListInputDevices
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_list_input_devices` | 입력 장치 목록 반환 | PyAudio |
| `test_list_input_devices_no_mic` | 마이크 없을 때 빈 목록 반환 | PyAudio |

#### TestStartRecording
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_start_recording_success` | 녹음 시작 성공 | PyAudio |
| `test_start_recording_already_recording` | 이미 녹음 중일 때 `RecordingError` 발생 | PyAudio |
| `test_start_recording_no_mic` | 마이크 없을 때 `MicrophoneNotFoundError` 발생 | PyAudio |
| `test_start_recording_stream_error` | 스트림 열기 실패 시 `RecordingError` 발생 | PyAudio |

#### TestStopRecording
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_stop_recording_saves_wav` | 녹음 중지 후 WAV 파일 저장 확인 | PyAudio |
| `test_stop_recording_not_recording` | 녹음 중이 아닐 때 `RecordingError` 발생 | PyAudio |
| `test_stop_recording_updates_last_path` | `get_last_recording()` 경로 업데이트 확인 | PyAudio |

#### TestContextManager
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_context_manager_cleanup` | `with` 문 종료 시 리소스 정리 | PyAudio |
| `test_context_manager_stops_recording` | 녹음 중 컨텍스트 종료 시 녹음 자동 중지 | PyAudio |

#### TestRecorderState
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_is_recording_false` | 녹음 전 상태 확인 | PyAudio |
| `test_is_recording_true` | 녹음 중 상태 확인 | PyAudio |
| `test_get_last_recording_none` | 녹음 전 마지막 경로 None 확인 | PyAudio |

#### TestGetLatestRecording
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_get_latest_recording_success` | 최신 녹음 파일 반환 | - |
| `test_get_latest_recording_empty_dir` | 빈 디렉토리에서 None 반환 | - |
| `test_get_latest_recording_no_dir` | 디렉토리 없을 때 None 반환 | - |
| `test_get_latest_recording_single_file` | 단일 파일 반환 | - |

---

## 2. 단위 테스트: transfer.py

### 테스트 대상
| 파일 | 클래스/함수 | 위치 |
|------|-------------|------|
| `transfer.py` | `TranscriptionConfig` | Line 38-52 |
| `transfer.py` | `TranscribedSegment` | Line 55-61 |
| `transfer.py` | `TranscriptionResult` | Line 64-73 |
| `transfer.py` | `AudioTranscriber` | Line 107-298 |
| `transfer.py` | `get_speaker_name()` | Line 83-100 |
| `transfer.py` | `format_timestamp()` | Line 305-317 |
| `transfer.py` | `format_duration()` | Line 320-332 |
| `transfer.py` | `get_language_name()` | Line 335-346 |
| `transfer.py` | `generate_markdown()` | Line 349-386 |

### 테스트 케이스 목록 (test_transfer.py)

#### TestTranscriptionConfig
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_transcription_config_defaults` | 기본값 확인 | HF_TOKEN 제거 |
| `test_transcription_config_hf_token_from_env` | 환경변수에서 HF 토큰 로드 | HF_TOKEN 설정 |
| `test_transcription_config_hf_token_explicit` | 명시적 토큰 설정 | HF_TOKEN 제거 |

#### TestGetSpeakerName
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_speaker_00` | SPEAKER_00 → 화자A 변환 | - |
| `test_speaker_01` | SPEAKER_01 → 화자B 변환 | - |
| `test_speaker_07` | SPEAKER_07 → 화자H 변환 | - |
| `test_speaker_out_of_range` | 범위 초과 시 원본 반환 | - |
| `test_invalid_format` | 잘못된 형식 시 원본 반환 | - |

#### TestFormatTimestamp
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_format_zero` | 0초 → [00:00] | - |
| `test_format_seconds` | 45초 → [00:45] | - |
| `test_format_minutes` | 125초 → [02:05] | - |
| `test_format_float` | 90.5초 → [01:30] | - |

#### TestFormatDuration
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_format_zero` | 0초 → 00:00 | - |
| `test_format_minutes` | 325초 → 05:25 | - |

#### TestGetLanguageName
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_korean` | ko → 한국어 | - |
| `test_english` | en → 영어 | - |
| `test_unknown` | 알 수 없는 코드 → 원본 반환 | - |

#### TestGenerateMarkdown
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_generate_markdown_basic` | 기본 마크다운 형식 생성 | - |
| `test_generate_markdown_empty_segments` | 빈 세그먼트 처리 | - |

#### TestAudioTranscriberInit
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_init_creates_output_dir` | 출력 디렉토리 생성 | HF_TOKEN |
| `test_init_default_state` | 초기 상태 확인 | HF_TOKEN |

#### TestModelLoading
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_load_whisper_model_not_found` | 모델 없을 때 `ModelLoadError` 발생 | HF_TOKEN |
| `test_load_diarization_no_token` | HF 토큰 없을 때 `ModelLoadError` 발생 | HF_TOKEN 제거 |

#### TestTranscribe
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_transcribe_file_not_found` | 파일 없을 때 `AudioProcessingError` 발생 | HF_TOKEN |
| `test_transcribe_success` | 전체 변환 성공 | WhisperModel, Pipeline, HF_TOKEN |

#### TestMergeConsecutiveSegments
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_merge_empty` | 빈 리스트 처리 | HF_TOKEN |
| `test_merge_single` | 단일 세그먼트 처리 | HF_TOKEN |
| `test_merge_same_speaker` | 같은 화자 연속 발화 병합 | HF_TOKEN |
| `test_no_merge_different_speaker` | 다른 화자는 병합 안함 | HF_TOKEN |
| `test_no_merge_large_gap` | 시간 간격 크면 병합 안함 | HF_TOKEN |

#### TestTranscribedSegment
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_segment_creation` | 세그먼트 생성 확인 | - |
| `test_segment_default_speaker` | 기본 화자 "Unknown" 확인 | - |

#### TestTranscriptionResult
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_result_defaults` | 기본값 확인 | - |
| `test_result_with_values` | 값 설정 확인 | - |

---

## 3. 통합 테스트: test_integration.py

### 테스트 시나리오

#### TestFullPipeline (전체 파이프라인)
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_record_and_transcribe_pipeline` | 녹음 → WAV 저장 → 변환 → Markdown 저장 전체 흐름 | PyAudio, WhisperModel, Pipeline, HF_TOKEN |
| `test_pipeline_with_no_recording` | 녹음 파일 없을 때 처리 | - |

#### TestRecordingToFile (녹음 → 파일)
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_recording_creates_valid_wav` | 유효한 WAV 파일 생성 확인 | PyAudio |
| `test_multiple_recordings` | 여러 번 녹음 후 최신 파일 확인 | PyAudio |

#### TestTranscriptionToMarkdown (변환 → Markdown)
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_save_markdown_creates_file` | Markdown 파일 생성 확인 | - |
| `test_markdown_content_format` | Markdown 내용 형식 검증 | - |

#### TestErrorHandling (에러 처리)
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_transcribe_nonexistent_file` | 존재하지 않는 파일 변환 시 예외 | HF_TOKEN |
| `test_recording_cleanup_on_error` | 녹음 중 에러 시 리소스 정리 | PyAudio |

#### TestSpeakerDiarization (화자 분리)
| 테스트 함수 | 설명 | Mock 필요 |
|-------------|------|-----------|
| `test_multiple_speakers_in_result` | 여러 화자 결과 포함 확인 | WhisperModel, Pipeline, HF_TOKEN |
| `test_speaker_segments_ordered` | 세그먼트 시간순 정렬 확인 | WhisperModel, Pipeline, HF_TOKEN |

---

## 4. Mock 객체 정리 (conftest.py)

### 디렉토리 Fixtures
| Fixture | 설명 |
|---------|------|
| `temp_dir` | 임시 디렉토리 (테스트 후 자동 삭제) |
| `temp_recordings_dir` | 임시 recordings 디렉토리 |
| `temp_md_dir` | 임시 md 디렉토리 |

### 오디오 파일 Fixtures
| Fixture | 설명 |
|---------|------|
| `sample_wav_file` | 1초짜리 샘플 WAV 파일 생성 |
| `multiple_wav_files` | 여러 타임스탬프의 WAV 파일 생성 |

### PyAudio Mock Fixtures
| Fixture | 설명 |
|---------|------|
| `mock_pyaudio` | 마이크 2개가 있는 PyAudio Mock |
| `mock_pyaudio_no_devices` | 마이크가 없는 PyAudio Mock |

### Whisper/Pyannote Mock Fixtures
| Fixture | 설명 |
|---------|------|
| `mock_whisper_model` | faster-whisper 모델 Mock (2개 세그먼트 반환) |
| `mock_diarization_pipeline` | pyannote 화자 분리 파이프라인 Mock (2명 화자) |

### 환경 변수 Fixtures
| Fixture | 설명 |
|---------|------|
| `mock_hf_token` | HF_TOKEN 환경변수를 "test_token_12345"로 설정 |
| `no_hf_token` | HF_TOKEN 환경변수 제거 |

---

## 5. Mock이 필요한 이유

| 대상 | 이유 |
|------|------|
| `pyaudio.PyAudio` | 실제 마이크 하드웨어 필요, CI/CD 환경에서 불가 |
| `faster_whisper.WhisperModel` | GPU/대용량 모델 파일 필요, 실행 시간 오래 걸림 |
| `pyannote.audio.Pipeline` | HuggingFace 토큰/네트워크 필요, 실행 시간 오래 걸림 |
| `HF_TOKEN` 환경변수 | 실제 토큰 없이 테스트 가능하도록 |

---

## 6. 테스트 실행 방법

### 전체 테스트 실행
```bash
uv run pytest -v
```

### 특정 파일만 실행
```bash
uv run pytest tests/test_get_voice.py -v
uv run pytest tests/test_transfer.py -v
uv run pytest tests/test_integration.py -v
```

### 커버리지 포함 실행
```bash
uv run pytest --cov --cov-report=term-missing
```

### 특정 테스트만 실행
```bash
uv run pytest -v -k "test_start_recording"
```

---

## 7. 테스트 범위 요약

| 영역 | 테스트 수 | 커버리지 목표 |
|------|----------|--------------|
| AudioConfig | 2 | 100% |
| VoiceRecorder | 16 | 90%+ |
| get_latest_recording | 4 | 100% |
| TranscriptionConfig | 3 | 100% |
| 헬퍼 함수 (format_*, get_*) | 11 | 100% |
| AudioTranscriber | 10 | 80%+ |
| 데이터 클래스 | 4 | 100% |
| 통합 테스트 | 8 | - |
| **총계** | **58** | - |

---

## 8. 수동 테스트 체크리스트

### 사전 조건
- [ ] `.env` 파일에 HF_TOKEN 설정 확인
- [ ] 마이크 연결 확인
- [ ] `models/` 디렉토리에 faster-whisper 모델 존재 확인

### GUI 기능 테스트
| 단계 | 테스트 항목 | 예상 결과 |
|------|-------------|-----------|
| 1 | `uv run python main.py` 실행 | GUI 창 표시, "모델 확인 중..." 상태 |
| 2 | 모델 로딩 완료 대기 | "녹음 준비됨" 상태, 버튼 활성화 |
| 3 | "녹음 시작" 클릭 | 버튼 "녹음 종료"로 변경, 시간 표시 |
| 4 | 5초간 음성 입력 후 "녹음 종료" 클릭 | WAV 저장, "변환 중..." 상태 |
| 5 | 변환 완료 대기 | Markdown 생성, "녹음 준비됨" 복귀 |
| 6 | 창 닫기 | 정상 종료 |

### 출력 파일 확인
- [ ] `recordings/recording_*.wav` 파일 생성
- [ ] `md/*.md` 파일 생성 (회의록 형식)
