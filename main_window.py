import os
import shutil

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import file_ops
from change_review_dialog import ChangeReviewDialog
from chat_widgets import AssistantMessageWidget, MessageBubble
from config import load_config, save_config
from file_panel import FileExplorerPanel
from settings_dialog import SettingsDialog
from viewer_tabs import TabbedViewer
from workers import ChatWorker


class ChatInput(QTextEdit):
    def __init__(self, on_send, parent=None):
        super().__init__(parent)
        self.on_send = on_send
        self.setFixedHeight(64)
        self.setPlaceholderText("Mesajınızı yazın... (Enter: gönder, Shift+Enter: yeni satır)")

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and not (event.modifiers() & Qt.ShiftModifier):
            self.on_send()
            return
        super().keyPressEvent(event)


class ChatWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("aXet Chat")
        self.resize(1180, 860)

        self.config = load_config()
        self.history = []
        self.worker = None
        self.current_assistant_widget = None
        self._pending_sandboxes = set()

        splitter = QSplitter()
        self.setCentralWidget(splitter)

        self.file_panel = FileExplorerPanel(self.config.get("cwd"))
        self.file_panel.workspace_changed.connect(self._on_workspace_changed)
        self.file_panel.file_double_clicked.connect(self._on_file_open_requested)
        self.file_panel.file_deleted.connect(self._on_file_deleted)
        splitter.addWidget(self.file_panel)

        self.viewer = TabbedViewer()
        splitter.addWidget(self.viewer)

        chat_container = QWidget()
        root = QVBoxLayout(chat_container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        top_bar = QWidget()
        top_bar.setStyleSheet("background: #202124;")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(14, 10, 14, 10)
        title = QPushButton("aXet Chat")
        title.setEnabled(False)
        title.setStyleSheet("color: white; font-weight: bold; font-size: 14px; border: none; background: transparent;")
        top_layout.addWidget(title)
        top_layout.addStretch(1)
        settings_btn = QPushButton("Ayarlar")
        settings_btn.setStyleSheet(
            "QPushButton { color: #dddddd; background: #33353b; border-radius: 6px; padding: 4px 12px; }"
            "QPushButton:hover { background: #45474e; }"
        )
        settings_btn.clicked.connect(self.open_settings)
        top_layout.addWidget(settings_btn)
        root.addWidget(top_bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("background: #1b1c1f; border: none;")
        self.messages_container = QWidget()
        self.messages_layout = QVBoxLayout(self.messages_container)
        self.messages_layout.setContentsMargins(6, 10, 6, 10)
        self.messages_layout.setSpacing(4)
        self.messages_layout.addStretch(1)
        self.scroll.setWidget(self.messages_container)
        root.addWidget(self.scroll, 1)

        bottom_bar = QWidget()
        bottom_bar.setStyleSheet("background: #202124;")
        bottom_layout = QHBoxLayout(bottom_bar)
        bottom_layout.setContentsMargins(14, 10, 14, 14)

        self.input_box = ChatInput(self.send_message)
        self.input_box.setStyleSheet(
            "background: #2c2e33; color: white; border-radius: 8px; padding: 8px; font-size: 13px;"
        )
        bottom_layout.addWidget(self.input_box, 1)

        self.send_btn = QPushButton("Gönder")
        self.send_btn.setFixedHeight(64)
        self.send_btn.setFixedWidth(90)
        self.send_btn.setStyleSheet(
            "QPushButton { background: #2f6fed; color: white; border-radius: 8px; font-size: 13px; }"
            "QPushButton:hover { background: #4a7ff0; }"
            "QPushButton:disabled { background: #4a4c52; color: #9a9a9a; }"
        )
        self.send_btn.clicked.connect(self.send_message)
        bottom_layout.addWidget(self.send_btn)

        root.addWidget(bottom_bar)

        splitter.addWidget(chat_container)
        splitter.setSizes([260, 380, 640])
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 1)

        self._check_cli_available()

    def open_settings(self):
        dialog = SettingsDialog(self.config, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.config = dialog.result_config()
            save_config(self.config)
            if self.config.get("cwd") and self.config["cwd"] != self.file_panel.workspace_dir:
                self.file_panel.set_workspace(self.config["cwd"])

    def _on_workspace_changed(self, path):
        self.config["cwd"] = path
        save_config(self.config)

    def _on_file_open_requested(self, path):
        self.viewer.open_file(path)

    def _on_file_deleted(self, path):
        pass

    def _check_cli_available(self):
        cli_path = self.config.get("cli_path") or ""
        found = os.path.isfile(cli_path) or shutil.which(cli_path) is not None
        if not found:
            self._add_widget(
                MessageBubble(
                    "axet-code çalıştırılabilir dosyası bulunamadı. Lütfen sağ üstteki"
                    " 'Ayarlar' butonundan axet-code.exe yolunu ayarlayın ve"
                    " oturumunuzun açık olduğundan emin olun (axet-code login).",
                    is_user=False,
                )
            )

    def _add_widget(self, widget):
        self.messages_layout.insertWidget(self.messages_layout.count() - 1, widget)
        self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum())

    def send_message(self):
        text = self.input_box.toPlainText().strip()
        if not text or self.worker is not None:
            return

        self.input_box.clear()
        self._add_widget(MessageBubble(text, is_user=True))
        self.history.append({"role": "user", "content": text})

        assistant_widget = AssistantMessageWidget()
        self.current_assistant_widget = assistant_widget
        self._add_widget(assistant_widget)

        self.send_btn.setEnabled(False)

        self.worker = ChatWorker(self.config, list(self.history))
        self.worker.thinking_chunk.connect(self._on_thinking_chunk)
        self.worker.content_chunk.connect(self._on_content_chunk)
        self.worker.changes_ready.connect(self._on_changes_ready)
        self.worker.finished_ok.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_thinking_chunk(self, text):
        if self.current_assistant_widget:
            self.current_assistant_widget.append_thinking(text)
            self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum())

    def _on_content_chunk(self, text):
        if self.current_assistant_widget:
            self.current_assistant_widget.append_answer(text)
            self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum())

    def _on_changes_ready(self, changes, sandbox_dir, real_dir, sandbox_parent):
        widget = self.current_assistant_widget
        if widget is None:
            file_ops.cleanup_sandbox(sandbox_parent)
            return

        self._pending_sandboxes.add(sandbox_parent)

        def on_click():
            self._review_changes(widget, changes, sandbox_dir, real_dir, sandbox_parent)

        widget.show_pending_changes(len(changes), on_click)

    def _review_changes(self, widget, changes, sandbox_dir, real_dir, sandbox_parent):
        dialog = ChangeReviewDialog(changes, self)
        result = dialog.exec()

        if result == QDialog.DialogCode.Accepted:
            added = [c["path"] for c in changes if c["status"] == "added"]
            modified = [c["path"] for c in changes if c["status"] == "modified"]
            deleted = [c["path"] for c in changes if c["status"] == "deleted"]
            try:
                file_ops.apply_changes(sandbox_dir, real_dir, added, modified, deleted)
            except OSError as exc:
                self._add_widget(MessageBubble(f"Değişiklikler uygulanamadı: {exc}", is_user=False))
            else:
                widget.mark_changes_applied(len(changes))
                self.file_panel.refresh()
                if changes:
                    self.file_panel.highlight_file(changes[0]["path"])
                for change in changes:
                    self.viewer.refresh_path(os.path.join(real_dir, change["path"]))
                self.file_panel.set_status(f"Son onaylanan değişiklik: {len(changes)} dosya güncellendi.")
        else:
            widget.mark_changes_rejected()
            self.file_panel.set_status("Son değişiklik teklifi reddedildi, dosyalar değiştirilmedi.")

        file_ops.cleanup_sandbox(sandbox_parent)
        self._pending_sandboxes.discard(sandbox_parent)

    def _on_finished(self):
        if self.current_assistant_widget:
            self.current_assistant_widget.finalize()
            answer = self.current_assistant_widget.full_answer_text()
            if answer.strip():
                self.history.append({"role": "assistant", "content": answer})
        self._cleanup_worker()

    def _on_failed(self, message):
        if self.current_assistant_widget:
            self.current_assistant_widget.set_error(f"İstek başarısız: {message}")
        self._cleanup_worker()

    def _cleanup_worker(self):
        self.worker = None
        self.current_assistant_widget = None
        self.send_btn.setEnabled(True)

    def closeEvent(self, event):
        for sandbox_parent in list(self._pending_sandboxes):
            file_ops.cleanup_sandbox(sandbox_parent)
        self._pending_sandboxes.clear()
        super().closeEvent(event)
