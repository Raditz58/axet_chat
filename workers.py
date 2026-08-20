import os
import subprocess
import sys
import threading

from PySide6.QtCore import QThread, Signal

import file_ops
from config import default_workspace_dir

_CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def build_transcript(history, system_prompt=None):
    parts = []
    if system_prompt and system_prompt.strip():
        parts.append(f"[Ek talimat]\n{system_prompt.strip()}\n")
    for msg in history:
        role = "Kullanıcı" if msg["role"] == "user" else "Asistan"
        parts.append(f"{role}: {msg['content']}")
    parts.append("Asistan:")
    return "\n\n".join(parts)


def list_models(cli_path, timeout=20):
    try:
        result = subprocess.run(
            [cli_path, "models"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=_CREATE_NO_WINDOW,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"axet-code çalıştırılabilir dosyası bulunamadı: {cli_path}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Model listesi alınırken zaman aşımı oluştu.") from exc

    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(detail or "Model listesi alınamadı.")

    models = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return models


class ModelsWorker(QThread):
    models_loaded = Signal(list)
    failed = Signal(str)

    def __init__(self, cli_path, parent=None):
        super().__init__(parent)
        self.cli_path = cli_path

    def run(self):
        try:
            models = list_models(self.cli_path)
        except RuntimeError as exc:
            self.failed.emit(str(exc))
            return
        self.models_loaded.emit(models)


class ChatWorker(QThread):
    thinking_chunk = Signal(str)
    content_chunk = Signal(str)
    changes_ready = Signal(object, str, str, str)
    finished_ok = Signal()
    failed = Signal(str)

    def __init__(self, config, history, parent=None):
        super().__init__(parent)
        self.config = config
        self.history = history
        self.process = None
        self._stop = False

    def stop(self):
        self._stop = True
        if self.process is not None:
            try:
                self.process.terminate()
            except OSError:
                pass

    def run(self):
        prompt = build_transcript(self.history, self.config.get("system_prompt"))
        cli_path = self.config.get("cli_path") or "axet-code"
        workspace_dir = self.config.get("cwd") or default_workspace_dir()
        os.makedirs(workspace_dir, exist_ok=True)

        use_sandbox = file_ops.count_files(workspace_dir) <= file_ops.LARGE_PROJECT_FILE_LIMIT

        sandbox_parent = None
        sandbox_dir = None
        snapshot_before = None

        if use_sandbox:
            snapshot_before = file_ops.snapshot_dir(workspace_dir)
            sandbox_parent, sandbox_dir = file_ops.make_sandbox(workspace_dir)
            run_dir = sandbox_dir
        else:
            run_dir = workspace_dir
            self.thinking_chunk.emit(
                "[Bilgi] Proje çok büyük olduğu için bu çalıştırmada değişiklik onay"
                " adımı atlanıyor, dosyalar doğrudan çalışma dizininde değiştirilecek.\n"
            )

        base_args = [cli_path, "run", "--verbose", "-c", run_dir]

        model_args = []
        model = self.config.get("model")
        small_model = self.config.get("small_model")
        if model:
            model_args += ["-m", model]
        if small_model:
            model_args += ["--small-model", small_model]

        try:
            stdout_data, stderr_data, returncode = self._execute(base_args + model_args + [prompt])
        except FileNotFoundError:
            self._cleanup_sandbox_if_any(sandbox_parent)
            self.failed.emit(f"axet-code çalıştırılabilir dosyası bulunamadı: {cli_path}")
            return
        except OSError as exc:
            self._cleanup_sandbox_if_any(sandbox_parent)
            self.failed.emit(str(exc))
            return

        if self._stop:
            self._cleanup_sandbox_if_any(sandbox_parent)
            return

        if model_args and returncode == 2 and "panic:" in (stderr_data or ""):
            self.thinking_chunk.emit(
                "[Uyarı] Seçili model ile çalıştırma başarısız oldu, varsayılan model deneniyor...\n"
            )
            try:
                stdout_data, stderr_data, returncode = self._execute(base_args + [prompt])
            except (FileNotFoundError, OSError) as exc:
                self._cleanup_sandbox_if_any(sandbox_parent)
                self.failed.emit(str(exc))
                return

        if self._stop:
            self._cleanup_sandbox_if_any(sandbox_parent)
            return

        if returncode != 0:
            self._cleanup_sandbox_if_any(sandbox_parent)
            detail = (stderr_data or stdout_data or "").strip()
            self.failed.emit(detail or f"axet-code komutu hata ile sonuçlandı (çıkış kodu {returncode}).")
            return

        text = (stdout_data or "").strip()
        if not text:
            self._cleanup_sandbox_if_any(sandbox_parent)
            self.failed.emit("axet-code'dan yanıt alınamadı.")
            return

        if use_sandbox:
            snapshot_after = file_ops.snapshot_dir(sandbox_dir)
            added, modified, deleted = file_ops.diff_snapshots(snapshot_before, snapshot_after)
            if added or modified or deleted:
                changes = file_ops.build_change_details(sandbox_dir, workspace_dir, added, modified, deleted)
                self.changes_ready.emit(changes, sandbox_dir, workspace_dir, sandbox_parent)
            else:
                file_ops.cleanup_sandbox(sandbox_parent)

        chunk_size = 4
        i = 0
        while i < len(text) and not self._stop:
            self.content_chunk.emit(text[i:i + chunk_size])
            i += chunk_size
            self.msleep(8)

        if self._stop:
            return

        self.finished_ok.emit()

    def _cleanup_sandbox_if_any(self, sandbox_parent):
        if sandbox_parent:
            file_ops.cleanup_sandbox(sandbox_parent)

    def _execute(self, args):
        self.process = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_CREATE_NO_WINDOW,
        )

        stderr_lines = []

        def read_stderr():
            for line in self.process.stderr:
                if self._stop:
                    break
                stderr_lines.append(line)
                self.thinking_chunk.emit(line if line.endswith("\n") else line + "\n")

        stderr_thread = threading.Thread(target=read_stderr, daemon=True)
        stderr_thread.start()

        stdout_data = self.process.stdout.read()
        self.process.wait()
        stderr_thread.join(timeout=2)

        return stdout_data, "".join(stderr_lines), self.process.returncode
