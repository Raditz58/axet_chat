from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QSplitter,
    QVBoxLayout,
)

from file_ops import build_unified_diff

_STATUS_PREFIX = {
    "added": "🟢 Eklendi",
    "modified": "🟡 Değiştirildi",
    "deleted": "🔴 Silinecek",
}


class ChangeReviewDialog(QDialog):
    def __init__(self, changes, parent=None):
        super().__init__(parent)
        self.changes = changes
        self.setWindowTitle("Dosya Değişikliklerini Onayla")
        self.resize(760, 520)

        layout = QVBoxLayout(self)

        info = QLabel(
            f"Yapay zeka çalışma dizininizde {len(changes)} dosya değişikliği yapmak istiyor."
            " Onaylarsanız gerçek proje klasörünüze uygulanacak, reddederseniz hiçbir şey"
            " değişmeyecek."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: #dddddd; font-size: 12px;")
        layout.addWidget(info)

        splitter = QSplitter()
        layout.addWidget(splitter, 1)

        self.file_list = QListWidget()
        for change in changes:
            prefix = _STATUS_PREFIX.get(change["status"], change["status"])
            item = QListWidgetItem(f"{prefix}  {change['path']}")
            item.setData(1000, change)
            self.file_list.addItem(item)
        self.file_list.currentItemChanged.connect(self._on_selection_changed)
        splitter.addWidget(self.file_list)

        self.diff_view = QPlainTextEdit()
        self.diff_view.setReadOnly(True)
        self.diff_view.setStyleSheet(
            "background: #1e1f23; color: #d7dae0; font-family: Consolas, monospace; font-size: 12px;"
        )
        splitter.addWidget(self.diff_view)
        splitter.setSizes([260, 500])

        button_row = QHBoxLayout()
        button_row.addStretch(1)
        buttons = QDialogButtonBox()
        self.approve_btn = buttons.addButton("Onayla ve Uygula", QDialogButtonBox.AcceptRole)
        self.reject_btn = buttons.addButton("Reddet", QDialogButtonBox.RejectRole)
        self.approve_btn.setStyleSheet(
            "background: #2f6fed; color: white; padding: 6px 16px; border-radius: 6px;"
        )
        self.reject_btn.setStyleSheet(
            "background: #4a4c52; color: white; padding: 6px 16px; border-radius: 6px;"
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if changes:
            self.file_list.setCurrentRow(0)

    def _on_selection_changed(self, current, _previous):
        if current is None:
            self.diff_view.setPlainText("")
            return
        change = current.data(1000)
        self.diff_view.setPlainText(build_unified_diff(change))
