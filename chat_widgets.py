from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class MessageBubble(QFrame):
    def __init__(self, text, is_user, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 4, 8, 4)

        bubble = QFrame()
        bubble.setObjectName("userBubble" if is_user else "assistantBubble")
        bubble.setStyleSheet(
            "#userBubble { background: #2f6fed; border-radius: 10px; }"
            "#assistantBubble { background: #3a3d45; border-radius: 10px; }"
        )
        bubble.setMaximumWidth(560)

        inner = QVBoxLayout(bubble)
        inner.setContentsMargins(12, 8, 12, 8)

        self.label = QLabel(text)
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.label.setStyleSheet("color: white; font-size: 13px;")
        inner.addWidget(self.label)

        if is_user:
            outer.addStretch(1)
            outer.addWidget(bubble)
        else:
            outer.addWidget(bubble)
            outer.addStretch(1)

    def set_text(self, text):
        self.label.setText(text)

    def append_text(self, chunk):
        self.label.setText(self.label.text() + chunk)


class AssistantMessageWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)

        self._thinking_text = ""
        self._answer_text = ""
        self._dot_count = 0
        self._thinking_done = False

        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 4, 8, 4)

        bubble = QFrame()
        bubble.setObjectName("assistantBubble")
        bubble.setStyleSheet("#assistantBubble { background: #3a3d45; border-radius: 10px; }")
        bubble.setMaximumWidth(560)

        inner = QVBoxLayout(bubble)
        inner.setContentsMargins(12, 8, 12, 8)
        inner.setSpacing(6)

        header = QHBoxLayout()
        self.status_label = QLabel("Düşünüyor")
        self.status_label.setStyleSheet("color: #bbbbbb; font-style: italic; font-size: 12px;")
        header.addWidget(self.status_label)
        header.addStretch(1)

        self.detail_btn = QPushButton("Detay Gör")
        self.detail_btn.setCheckable(True)
        self.detail_btn.setFixedHeight(22)
        self.detail_btn.setStyleSheet(
            "QPushButton { color: #cfcfcf; background: #2a2c33; border: 1px solid #50525a;"
            " border-radius: 6px; font-size: 11px; padding: 2px 8px; }"
            "QPushButton:checked { background: #50525a; }"
        )
        self.detail_btn.toggled.connect(self._toggle_details)
        header.addWidget(self.detail_btn)
        inner.addLayout(header)

        self.thinking_view = QTextEdit()
        self.thinking_view.setReadOnly(True)
        self.thinking_view.setVisible(False)
        self.thinking_view.setStyleSheet(
            "background: #24262b; color: #a9adb8; font-size: 12px; border: none;"
        )
        self.thinking_view.setFixedHeight(140)
        inner.addWidget(self.thinking_view)

        self.answer_label = QLabel("")
        self.answer_label.setWordWrap(True)
        self.answer_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.answer_label.setStyleSheet("color: white; font-size: 13px;")
        inner.addWidget(self.answer_label)

        self.changes_btn = QPushButton("")
        self.changes_btn.setVisible(False)
        self.changes_btn.setFixedHeight(26)
        self.changes_btn.setStyleSheet(
            "QPushButton { color: white; background: #c9862b; border-radius: 6px;"
            " font-size: 12px; padding: 4px 10px; text-align: left; }"
            "QPushButton:hover { background: #d9942f; }"
        )
        inner.addWidget(self.changes_btn)

        outer.addWidget(bubble)
        outer.addStretch(1)

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(450)
        self._anim_timer.timeout.connect(self._animate_dots)
        self._anim_timer.start()

    def _animate_dots(self):
        if self._thinking_done:
            return
        self._dot_count = (self._dot_count + 1) % 4
        self.status_label.setText("Düşünüyor" + "." * self._dot_count)

    def _toggle_details(self, checked):
        self.thinking_view.setVisible(checked)
        self.detail_btn.setText("Detayı Gizle" if checked else "Detay Gör")

    def append_thinking(self, chunk):
        self._thinking_text += chunk
        self.thinking_view.setPlainText(self._thinking_text)
        self.thinking_view.verticalScrollBar().setValue(
            self.thinking_view.verticalScrollBar().maximum()
        )
        self.detail_btn.setEnabled(True)

    def append_answer(self, chunk):
        if not self._thinking_done:
            self._mark_thinking_done()
        self._answer_text += chunk
        self.answer_label.setText(self._answer_text)

    def _mark_thinking_done(self):
        self._thinking_done = True
        self._anim_timer.stop()
        if self._thinking_text.strip():
            self.status_label.setText("Düşünce süreci tamamlandı")
        else:
            self.status_label.setText("")
            self.detail_btn.setVisible(False)

    def finalize(self):
        if not self._thinking_done:
            self._mark_thinking_done()
        if not self._answer_text.strip():
            self.answer_label.setText("(yanıt alınamadı)")

    def set_error(self, message):
        self._anim_timer.stop()
        self.status_label.setText("Hata")
        self.status_label.setStyleSheet("color: #ff6b6b; font-size: 12px;")
        self.answer_label.setText(message)
        self.answer_label.setStyleSheet("color: #ff8a8a; font-size: 13px;")
        self.detail_btn.setVisible(False)

    def full_answer_text(self):
        return self._answer_text

    def show_pending_changes(self, count, on_click):
        self.changes_btn.setText(f"📁 {count} dosya değişikliği bekliyor — İncele ve Onayla")
        self.changes_btn.setStyleSheet(
            "QPushButton { color: white; background: #c9862b; border-radius: 6px;"
            " font-size: 12px; padding: 4px 10px; text-align: left; }"
            "QPushButton:hover { background: #d9942f; }"
        )
        self.changes_btn.setVisible(True)
        self.changes_btn.clicked.connect(on_click)

    def mark_changes_applied(self, count):
        self.changes_btn.setText(f"✅ Uygulandı ({count} dosya değişti)")
        self.changes_btn.setStyleSheet(
            "QPushButton { color: #cfe8cf; background: #2f4a30; border-radius: 6px;"
            " font-size: 12px; padding: 4px 10px; text-align: left; }"
        )
        self.changes_btn.setEnabled(False)

    def mark_changes_rejected(self):
        self.changes_btn.setText("🚫 Değişiklikler reddedildi, dosyalar değiştirilmedi")
        self.changes_btn.setStyleSheet(
            "QPushButton { color: #e8cfcf; background: #4a2f2f; border-radius: 6px;"
            " font-size: 12px; padding: 4px 10px; text-align: left; }"
        )
        self.changes_btn.setEnabled(False)
