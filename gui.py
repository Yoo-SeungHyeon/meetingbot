"""
MeetingBot tkinter GUI
회의 녹음 및 변환 GUI 애플리케이션
"""

import queue
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

import tkinter as tk
from tkinter import scrolledtext


# ============================================================
# OutputRedirector - stdout을 Queue로 리다이렉트
# ============================================================

class OutputRedirector:
    """stdout을 Queue로 리다이렉트하여 GUI에 표시"""

    def __init__(self, output_queue: queue.Queue):
        self.queue = output_queue
        self.original_stdout = sys.stdout

    def write(self, text: str):
        if text.strip():  # 빈 문자열 무시
            self.queue.put(text)
        # 원본 stdout에도 출력 (디버깅용)
        self.original_stdout.write(text)

    def flush(self):
        self.original_stdout.flush()


# ============================================================
# MeetingBotApp - 메인 애플리케이션
# ============================================================

class MeetingBotApp:
    """MeetingBot GUI 애플리케이션"""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("MeetingBot")
        self.root.geometry("500x400")
        self.root.resizable(True, True)

        # 상태 변수
        self._is_recording = False
        self._models_ready = False
        self._recording_start_time: Optional[datetime] = None
        self._recorder = None
        self._last_saved_file: Optional[str] = None

        # 출력 큐 및 리다이렉터
        self._output_queue: queue.Queue = queue.Queue()
        self._redirector = OutputRedirector(self._output_queue)
        sys.stdout = self._redirector

        # UI 생성
        self._create_widgets()

        # 큐 폴링 시작
        self._poll_output_queue()

        # 모델 검증 시작
        self._verify_models_async()

    def _create_widgets(self):
        """UI 위젯 생성"""
        # 상단 제목
        title_label = tk.Label(
            self.root,
            text="MeetingBot",
            font=("Arial", 16, "bold")
        )
        title_label.pack(pady=10)

        # 상태 표시
        self._status_var = tk.StringVar(value="모델 확인 중...")
        self._status_label = tk.Label(
            self.root,
            textvariable=self._status_var,
            font=("Arial", 12)
        )
        self._status_label.pack(pady=5)

        # 로그 영역
        log_frame = tk.Frame(self.root)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self._log_text = scrolledtext.ScrolledText(
            log_frame,
            height=12,
            font=("Consolas", 9),
            state=tk.DISABLED
        )
        self._log_text.pack(fill=tk.BOTH, expand=True)

        # 녹음 버튼
        self._record_button = tk.Button(
            self.root,
            text="녹음 시작",
            font=("Arial", 12),
            width=20,
            height=2,
            command=self._on_record_button_click,
            state=tk.DISABLED  # 모델 확인 전 비활성화
        )
        self._record_button.pack(pady=10)

        # 마지막 저장 파일 표시
        self._last_saved_var = tk.StringVar(value="")
        self._last_saved_label = tk.Label(
            self.root,
            textvariable=self._last_saved_var,
            font=("Arial", 9),
            fg="gray"
        )
        self._last_saved_label.pack(pady=5)

    def _log(self, message: str):
        """로그 영역에 메시지 추가"""
        self._log_text.configure(state=tk.NORMAL)
        self._log_text.insert(tk.END, message + "\n")
        self._log_text.see(tk.END)
        self._log_text.configure(state=tk.DISABLED)

    def _poll_output_queue(self):
        """출력 큐를 폴링하여 로그에 표시"""
        while True:
            try:
                message = self._output_queue.get_nowait()
                self._log(message.strip())
            except queue.Empty:
                break

        # 100ms 후 다시 폴링
        self.root.after(100, self._poll_output_queue)

    # ============================================================
    # 모델 검증
    # ============================================================

    def _verify_models_async(self):
        """백그라운드 스레드에서 모델 검증"""
        thread = threading.Thread(target=self._verify_models, daemon=True)
        thread.start()

    def _verify_models(self):
        """모델 다운로드/확인"""
        try:
            from model_install import download_model, download_pyannote_model

            self._log("=" * 40)
            self._log("모델 확인 시작")
            self._log("=" * 40)

            # faster-whisper 모델
            self._log("\n[1/2] faster-whisper 모델 확인...")
            download_model()

            # pyannote 모델
            self._log("\n[2/2] pyannote 모델 확인...")
            download_pyannote_model()

            self._log("\n" + "=" * 40)
            self._log("모델 확인 완료!")
            self._log("=" * 40)

            # UI 업데이트 (메인 스레드에서)
            self.root.after(0, self._on_models_ready)

        except Exception as e:
            self._log(f"\n오류: {e}")
            error_msg = str(e)  # 미리 문자열로 변환하여 저장
            self.root.after(0, lambda msg=error_msg: self._status_var.set(f"모델 오류: {msg}"))

    def _on_models_ready(self):
        """모델 준비 완료 시 호출"""
        self._models_ready = True
        self._status_var.set("녹음 준비됨")
        self._record_button.configure(state=tk.NORMAL)

    # ============================================================
    # 녹음 기능
    # ============================================================

    def _on_record_button_click(self):
        """녹음 버튼 클릭 시 토글"""
        if self._is_recording:
            self._stop_recording()
        else:
            self._start_recording()

    def _start_recording(self):
        """녹음 시작"""
        try:
            from get_voice import VoiceRecorder

            self._recorder = VoiceRecorder()
            self._recorder.start_recording()

            self._is_recording = True
            self._recording_start_time = datetime.now()

            self._record_button.configure(text="녹음 종료")
            self._log("\n녹음 시작!")

            # 경과 시간 업데이트 시작
            self._update_recording_time()

        except Exception as e:
            self._log(f"녹음 시작 오류: {e}")
            self._status_var.set(f"오류: {e}")

    def _stop_recording(self):
        """녹음 종료 및 변환 시작"""
        if not self._recorder:
            return

        try:
            self._is_recording = False
            wav_path = self._recorder.stop_recording()
            self._recorder.cleanup()
            self._recorder = None

            self._log(f"\n녹음 종료: {wav_path}")
            self._record_button.configure(text="녹음 시작", state=tk.DISABLED)
            self._status_var.set("변환 중...")

            # 변환 시작 (백그라운드)
            self._transcribe_async(wav_path)

        except Exception as e:
            self._log(f"녹음 종료 오류: {e}")
            self._status_var.set(f"오류: {e}")
            self._record_button.configure(text="녹음 시작", state=tk.NORMAL)

    def _update_recording_time(self):
        """녹음 시간 실시간 업데이트"""
        if not self._is_recording or not self._recording_start_time:
            return

        elapsed = datetime.now() - self._recording_start_time
        hours, remainder = divmod(int(elapsed.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)

        time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        self._status_var.set(f"녹음 중 {time_str}")

        # 1초 후 다시 업데이트
        self.root.after(1000, self._update_recording_time)

    # ============================================================
    # 변환 기능
    # ============================================================

    def _transcribe_async(self, wav_path: Path):
        """백그라운드에서 변환 실행"""
        thread = threading.Thread(
            target=self._transcribe,
            args=(wav_path,),
            daemon=True
        )
        thread.start()

    def _transcribe(self, wav_path: Path):
        """WAV 파일을 텍스트로 변환"""
        try:
            from transfer import AudioTranscriber, generate_markdown

            self._log("\n" + "=" * 40)
            self._log("변환 시작")
            self._log("=" * 40)

            # 변환 수행
            transcriber = AudioTranscriber()
            result = transcriber.transcribe(wav_path)

            # 파일명 생성: YYYY-MM-DD-HH-MM-SS.md
            timestamp = datetime.now().strftime("%Y-%m-%d-%H-%M-%S")
            output_dir = Path("./md")
            output_dir.mkdir(parents=True, exist_ok=True)

            md_path = output_dir / f"{timestamp}.md"
            markdown = generate_markdown(result)
            md_path.write_text(markdown, encoding="utf-8")

            self._last_saved_file = str(md_path)

            self._log(f"\n회의록 저장됨: {md_path}")
            self._log("=" * 40)

            # UI 업데이트 (메인 스레드에서)
            self.root.after(0, self._on_transcribe_complete)

        except Exception as e:
            self._log(f"\n변환 오류: {e}")
            error_msg = str(e)  # 미리 문자열로 변환하여 저장
            self.root.after(0, lambda msg=error_msg: self._on_transcribe_error(msg))

    def _on_transcribe_complete(self):
        """변환 완료 시 호출"""
        self._status_var.set("녹음 준비됨")
        self._record_button.configure(state=tk.NORMAL)

        if self._last_saved_file:
            filename = Path(self._last_saved_file).name
            self._last_saved_var.set(f"마지막 저장: {filename}")

    def _on_transcribe_error(self, error: str):
        """변환 오류 시 호출"""
        self._status_var.set(f"변환 오류: {error}")
        self._record_button.configure(state=tk.NORMAL)

    def cleanup(self):
        """리소스 정리"""
        # stdout 복원
        sys.stdout = self._redirector.original_stdout

        # 녹음 중이면 중지
        if self._recorder:
            self._recorder.cleanup()


# ============================================================
# 메인 함수
# ============================================================

def main():
    """GUI 애플리케이션 실행"""
    root = tk.Tk()
    app = MeetingBotApp(root)

    def on_closing():
        app.cleanup()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()
