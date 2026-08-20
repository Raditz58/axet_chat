import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from file_ops import file_kind, read_text_for_edit, write_text_file

_EMPTY_STYLE = "background: #1b1c1f; color: #6b6e76; font-size: 13px;"


class TextEditorWidget(QWidget):
    modified_changed = Signal(bool)
    save_requested = Signal(str)

    def __init__(self, path, text, read_only_reason=None, parent=None):
        super().__init__(parent)
        self.path = path
        self._modified = False
        self._loading = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        bar = QWidget()
        bar.setStyleSheet("background: #24262b;")
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(10, 4, 10, 4)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #8a8d94; font-size: 11px;")
        bar_layout.addWidget(self.status_label)
        bar_layout.addStretch(1)

        self.save_btn = QPushButton("Kaydet (Ctrl+S)")
        self.save_btn.setFixedHeight(24)
        self.save_btn.setEnabled(False)
        self.save_btn.setStyleSheet(
            "QPushButton { color: white; background: #2f6fed; border-radius: 5px;"
            " font-size: 11px; padding: 3px 10px; }"
            "QPushButton:disabled { background: #3a3d45; color: #767a82; }"
            "QPushButton:hover:!disabled { background: #4a7ff0; }"
        )
        self.save_btn.clicked.connect(self.save)
        bar_layout.addWidget(self.save_btn)
        layout.addWidget(bar)

        self.editor = QPlainTextEdit()
        self.editor.setStyleSheet(
            "background: #1e1f23; color: #d7dae0; font-family: Consolas, monospace;"
            " font-size: 12px; border: none;"
        )
        layout.addWidget(self.editor, 1)

        self._loading = True
        self.editor.setPlainText(text or "")
        self._loading = False

        if read_only_reason:
            self.editor.setReadOnly(True)
            self.status_label.setText(read_only_reason)
            self.status_label.setStyleSheet("color: #d99a4e; font-size: 11px;")
        else:
            self.status_label.setText("Kaydedildi")
            self.editor.textChanged.connect(self._on_text_changed)

        shortcut = QShortcut(QKeySequence("Ctrl+S"), self.editor)
        shortcut.activated.connect(self.save)

    def _on_text_changed(self):
        if self._loading:
            return
        if not self._modified:
            self._modified = True
            self.save_btn.setEnabled(True)
            self.status_label.setText("Kaydedilmemiş değişiklikler")
            self.status_label.setStyleSheet("color: #e0a336; font-size: 11px;")
            self.modified_changed.emit(True)

    def is_modified(self):
        return self._modified

    def save(self):
        if not self._modified:
            return
        try:
            write_text_file(self.path, self.editor.toPlainText())
        except OSError as exc:
            QMessageBox.warning(self, "Kaydetme Hatası", f"Dosya kaydedilemedi:\n{exc}")
            return

        self._modified = False
        self.save_btn.setEnabled(False)
        self.status_label.setText("Kaydedildi")
        self.status_label.setStyleSheet("color: #8fbf8f; font-size: 11px;")
        self.modified_changed.emit(False)
        self.save_requested.emit(self.path)

    def reload_from_disk(self, text, read_only_reason=None):
        self._loading = True
        self.editor.setPlainText(text or "")
        self._loading = False
        self._modified = False
        self.save_btn.setEnabled(False)
        if not read_only_reason:
            self.status_label.setText("Kaydedildi")
            self.status_label.setStyleSheet("color: #8fbf8f; font-size: 11px;")


class TabbedViewer(QTabWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTabsClosable(True)
        self.setMovable(True)
        self.setDocumentMode(True)
        self.setStyleSheet(
            "QTabWidget::pane { border: none; background: #1b1c1f; }"
            "QTabBar::tab { background: #202124; color: #b7b9be; padding: 6px 12px;"
            " border: none; margin-right: 1px; }"
            "QTabBar::tab:selected { background: #2c2e33; color: white; }"
        )
        self.tabCloseRequested.connect(self._on_close_requested)

        self._open_paths = {}

        self._placeholder = QLabel("Bir dosya seçin veya çift tıklayın")
        self._placeholder.setAlignment(Qt.AlignCenter)
        self._placeholder.setStyleSheet(_EMPTY_STYLE)

    def open_file(self, path):
        norm = os.path.normcase(os.path.abspath(path))
        if norm in self._open_paths:
            self.setCurrentIndex(self._open_paths[norm])
            return

        widget = self._build_viewer(path)
        index = self.addTab(widget, os.path.basename(path))
        self.setTabToolTip(index, path)
        self._open_paths[norm] = index
        self.setCurrentIndex(index)

        if isinstance(widget, TextEditorWidget):
            widget.modified_changed.connect(lambda mod, w=widget: self._on_modified_changed(w, mod))

    def _tab_index_for_widget(self, widget):
        for i in range(self.count()):
            if self.widget(i) is widget:
                return i
        return -1

    def _on_modified_changed(self, widget, modified):
        index = self._tab_index_for_widget(widget)
        if index < 0:
            return
        base_name = os.path.basename(widget.path)
        self.setTabText(index, ("● " if modified else "") + base_name)

    def _reload_tab(self, index, path):
        widget = self._build_viewer(path)
        old_widget = self.widget(index)
        self.removeTab(index)
        self.insertTab(index, widget, os.path.basename(path))
        self.setTabToolTip(index, path)
        self.setCurrentIndex(index)
        if old_widget:
            old_widget.deleteLater()
        if isinstance(widget, TextEditorWidget):
            widget.modified_changed.connect(lambda mod, w=widget: self._on_modified_changed(w, mod))

    def refresh_path(self, path):
        norm = os.path.normcase(os.path.abspath(path))
        if norm not in self._open_paths:
            return
        index = self._open_paths[norm]
        widget = self.widget(index)
        if isinstance(widget, TextEditorWidget) and widget.is_modified():
            answer = QMessageBox.question(
                self,
                "Dosya Dışarıdan Değişti",
                f"'{os.path.basename(path)}' dosyası yapay zeka tarafından güncellendi,"
                " ancak sekmede kaydedilmemiş değişiklikleriniz var. Diskteki yeni"
                " içerikle değiştirilsin mi? (Kendi değişiklikleriniz kaybolur)",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self._reload_tab(index, path)

    def _on_close_requested(self, index):
        widget = self.widget(index)
        if isinstance(widget, TextEditorWidget) and widget.is_modified():
            answer = QMessageBox.question(
                self,
                "Kaydedilmemiş Değişiklikler",
                f"'{os.path.basename(widget.path)}' dosyasında kaydedilmemiş"
                " değişiklikler var. Kapatmadan önce kaydetmek ister misiniz?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                return
            if answer == QMessageBox.StandardButton.Save:
                widget.save()

        self._close_tab(index)

    def _close_tab(self, index):
        widget = self.widget(index)
        self.removeTab(index)
        if widget:
            widget.deleteLater()

        to_remove = None
        for norm, idx in self._open_paths.items():
            if idx == index:
                to_remove = norm
        if to_remove:
            del self._open_paths[to_remove]

        for norm, idx in list(self._open_paths.items()):
            if idx > index:
                self._open_paths[norm] = idx - 1

    def _build_viewer(self, path):
        if not os.path.isfile(path):
            return self._error_widget(f"Dosya bulunamadı:\n{path}")

        kind = file_kind(path)
        try:
            if kind == "image":
                return self._build_image_viewer(path)
            if kind == "svg":
                return self._build_svg_viewer(path)
            if kind == "pdf":
                return self._build_pdf_viewer(path)
            return self._build_text_viewer(path)
        except Exception as exc:  # noqa: BLE001
            return self._error_widget(f"Dosya açılamadı:\n{exc}")

    def _build_image_viewer(self, path):
        pixmap = QPixmap(path)
        if pixmap.isNull():
            return self._error_widget("Görsel yüklenemedi veya desteklenmeyen format.")

        label = QLabel()
        label.setPixmap(pixmap)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("background: #1b1c1f;")

        scroll = QScrollArea()
        scroll.setWidget(label)
        scroll.setWidgetResizable(False)
        scroll.setAlignment(Qt.AlignCenter)
        scroll.setStyleSheet("background: #1b1c1f; border: none;")
        return scroll

    def _build_svg_viewer(self, path):
        svg = QSvgWidget(path)
        svg.setStyleSheet("background: white;")
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(svg)
        return container

    def _build_pdf_viewer(self, path):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)

        document = QPdfDocument(container)
        document.load(path)

        view = QPdfView(container)
        view.setDocument(document)
        view.setPageMode(QPdfView.PageMode.MultiPage)
        view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        view.setStyleSheet("background: #3a3d45;")
        layout.addWidget(view)

        container._pdf_document = document
        return container

    def _build_text_viewer(self, path):
        text, is_binary, too_large = read_text_for_edit(path)
        if is_binary:
            return self._error_widget("[İkili dosya - metin olarak düzenlenemiyor]")

        read_only_reason = None
        if too_large:
            read_only_reason = "Dosya çok büyük - salt okunur (kaydetme devre dışı)"

        return TextEditorWidget(path, text or "", read_only_reason=read_only_reason)

    def _error_widget(self, message):
        label = QLabel(message)
        label.setAlignment(Qt.AlignCenter)
        label.setWordWrap(True)
        label.setStyleSheet(_EMPTY_STYLE)
        return label
