import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFileSystemModel,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)


class FileExplorerPanel(QWidget):
    workspace_changed = Signal(str)
    file_double_clicked = Signal(str)
    file_deleted = Signal(str)

    def __init__(self, workspace_dir, parent=None):
        super().__init__(parent)
        self.workspace_dir = workspace_dir
        self.setMinimumWidth(220)
        self.setMaximumWidth(380)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(6)

        title_row = QHBoxLayout()
        title = QLabel("Proje Dizini")
        title.setStyleSheet("color: #cfcfcf; font-weight: bold; font-size: 12px;")
        title_row.addWidget(title)
        title_row.addStretch(1)

        new_file_btn = QPushButton("📄+")
        new_file_btn.setToolTip("Yeni dosya")
        new_folder_btn = QPushButton("📁+")
        new_folder_btn.setToolTip("Yeni klasör")
        refresh_btn = QPushButton("⟳")
        refresh_btn.setToolTip("Yenile")
        for btn in (new_file_btn, new_folder_btn, refresh_btn):
            btn.setFixedSize(28, 22)
            btn.setStyleSheet(
                "QPushButton { color: #dddddd; background: #33353b; border-radius: 4px; font-size: 11px; }"
                "QPushButton:hover { background: #45474e; }"
            )
            title_row.addWidget(btn)
        new_file_btn.clicked.connect(self._create_new_file)
        new_folder_btn.clicked.connect(self._create_new_folder)
        refresh_btn.clicked.connect(self.refresh)
        root.addLayout(title_row)

        path_row = QHBoxLayout()
        self.path_edit = QLineEdit(workspace_dir)
        self.path_edit.setReadOnly(True)
        self.path_edit.setStyleSheet(
            "background: #24262b; color: #a9adb8; font-size: 11px; border: none; padding: 4px;"
        )
        path_row.addWidget(self.path_edit)
        browse_btn = QPushButton("Değiştir")
        browse_btn.setFixedWidth(70)
        browse_btn.clicked.connect(self._browse_workspace)
        path_row.addWidget(browse_btn)
        root.addLayout(path_row)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #7f9fdf; font-size: 11px;")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

        self.model = QFileSystemModel()
        self.model.setRootPath(workspace_dir)
        self.model.setReadOnly(False)

        self.tree = QTreeView()
        self.tree.setModel(self.model)
        self.tree.setRootIndex(self.model.index(workspace_dir))
        for col in (1, 2, 3):
            self.tree.hideColumn(col)
        self.tree.setHeaderHidden(True)
        self.tree.setStyleSheet(
            "QTreeView { background: #202124; color: #d7dae0; border: none; font-size: 12px; }"
            "QTreeView::item:selected { background: #2f6fed; }"
        )
        self.tree.setDragEnabled(True)
        self.tree.setAcceptDrops(True)
        self.tree.setDropIndicatorShown(True)
        self.tree.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.tree.setEditTriggers(QAbstractItemView.EditTrigger.EditKeyPressed)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_context_menu)
        self.tree.doubleClicked.connect(self._on_double_clicked)
        root.addWidget(self.tree, 1)

    def _browse_workspace(self):
        path = QFileDialog.getExistingDirectory(self, "Proje dizini seç", self.workspace_dir)
        if path:
            self.set_workspace(path)
            self.workspace_changed.emit(path)

    def set_workspace(self, path):
        self.workspace_dir = path
        os.makedirs(path, exist_ok=True)
        self.path_edit.setText(path)
        self.model.setRootPath(path)
        self.tree.setRootIndex(self.model.index(path))

    def refresh(self):
        self.model.setRootPath("")
        self.model.setRootPath(self.workspace_dir)
        self.tree.setRootIndex(self.model.index(self.workspace_dir))

    def _on_double_clicked(self, index):
        path = self.model.filePath(index)
        if os.path.isfile(path):
            self.file_double_clicked.emit(path)

    def _current_dir_for_new_item(self):
        index = self.tree.currentIndex()
        if not index.isValid():
            return self.workspace_dir
        path = self.model.filePath(index)
        if os.path.isdir(path):
            return path
        return os.path.dirname(path)

    def _create_new_file(self):
        target_dir = self._current_dir_for_new_item()
        name, ok = QInputDialog.getText(self, "Yeni Dosya", "Dosya adı:")
        if not ok or not name.strip():
            return
        full_path = os.path.join(target_dir, name.strip())
        if os.path.exists(full_path):
            QMessageBox.warning(self, "Hata", "Bu ad ile bir dosya/klasör zaten var.")
            return
        try:
            with open(full_path, "w", encoding="utf-8"):
                pass
        except OSError as exc:
            QMessageBox.warning(self, "Hata", f"Dosya oluşturulamadı: {exc}")
            return
        self.refresh()
        index = self.model.index(full_path)
        if index.isValid():
            self.tree.setCurrentIndex(index)
            self.tree.scrollTo(index)
        self.file_double_clicked.emit(full_path)

    def _create_new_folder(self):
        target_dir = self._current_dir_for_new_item()
        name, ok = QInputDialog.getText(self, "Yeni Klasör", "Klasör adı:")
        if not ok or not name.strip():
            return
        full_path = os.path.join(target_dir, name.strip())
        if os.path.exists(full_path):
            QMessageBox.warning(self, "Hata", "Bu ad ile bir dosya/klasör zaten var.")
            return
        try:
            os.makedirs(full_path)
        except OSError as exc:
            QMessageBox.warning(self, "Hata", f"Klasör oluşturulamadı: {exc}")
            return
        self.refresh()
        index = self.model.index(full_path)
        if index.isValid():
            self.tree.setCurrentIndex(index)
            self.tree.scrollTo(index)

    def _show_context_menu(self, pos):
        index = self.tree.indexAt(pos)
        menu = QMenu(self)

        new_file_action = menu.addAction("📄 Yeni Dosya")
        new_folder_action = menu.addAction("📁 Yeni Klasör")
        menu.addSeparator()

        rename_action = None
        delete_action = None
        if index.isValid():
            rename_action = menu.addAction("✏️ Yeniden Adlandır")
            delete_action = menu.addAction("🗑️ Sil")
            menu.addSeparator()

        refresh_action = menu.addAction("⟳ Yenile")

        chosen = menu.exec(self.tree.viewport().mapToGlobal(pos))
        if chosen is None:
            return

        if chosen == new_file_action:
            if index.isValid():
                self.tree.setCurrentIndex(index)
            self._create_new_file()
        elif chosen == new_folder_action:
            if index.isValid():
                self.tree.setCurrentIndex(index)
            self._create_new_folder()
        elif rename_action is not None and chosen == rename_action:
            self.tree.setCurrentIndex(index)
            self.tree.edit(index)
        elif delete_action is not None and chosen == delete_action:
            self._delete_path(index)
        elif chosen == refresh_action:
            self.refresh()

    def _delete_path(self, index):
        path = self.model.filePath(index)
        name = os.path.basename(path)
        is_dir = os.path.isdir(path)
        kind = "klasörü" if is_dir else "dosyayı"

        confirm = QMessageBox.question(
            self,
            "Silme Onayı",
            f"'{name}' {kind} silmek istediğinize emin misiniz?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if confirm != QMessageBox.Yes:
            return

        success = self.model.remove(index) if not is_dir else self._remove_dir_recursive(path)
        if not success:
            QMessageBox.warning(self, "Hata", f"'{name}' silinemedi.")
            return

        self.file_deleted.emit(path)
        self.refresh()

    def _remove_dir_recursive(self, path):
        import shutil

        try:
            shutil.rmtree(path)
            return True
        except OSError:
            return False

    def highlight_file(self, relpath):
        full_path = os.path.join(self.workspace_dir, relpath)
        index = self.model.index(full_path)
        if index.isValid():
            self.tree.setCurrentIndex(index)
            self.tree.scrollTo(index)

    def set_status(self, text):
        self.status_label.setText(text)
