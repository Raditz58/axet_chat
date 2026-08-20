import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCompleter,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QWidget,
)

from workers import ModelsWorker

def friendly_model_name(raw_id):
    provider, _, rest = raw_id.partition("/")
    lower = rest.lower()

    if "claude" in lower or "anthropic" in provider.lower():
        name = rest
        name = re.sub(r"^eu\.anthropic\.", "", name)
        name = re.sub(r"^anthropic\.", "", name)
        name = re.sub(r"-\d{8}-v\d+:\d+$", "", name)
        tokens = name.split("-")
        words = []
        for tok in tokens:
            if tok.isdigit() and words and words[-1].replace(".", "").isdigit():
                words[-1] = f"{words[-1]}.{tok}"
            elif tok.isdigit():
                words.append(tok)
            else:
                words.append(tok.capitalize())
        return " ".join(words)

    if provider.lower() == "openai":
        tokens = rest.split("-")
        out = []
        for idx, tok in enumerate(tokens):
            if idx == 0 and tok.lower() == "gpt":
                out.append("GPT")
            elif re.match(r"^\d", tok):
                out.append(tok)
            else:
                out.append(tok.capitalize())

        if len(out) >= 2:
            head = f"{out[0]}-{out[1]}"
            tail = out[2:]
            if tail and all(t.isdigit() for t in tail):
                return f"{head} ({'-'.join(tail)})"
            if tail:
                return f"{head} {' '.join(tail)}"
            return head
        return " ".join(out)

    return raw_id


def group_key(raw_id):
    provider = raw_id.split("/", 1)[0].lower()
    if "anthropic" in provider or "claude" in raw_id.lower():
        return 0
    if "openai" in provider:
        return 1
    return 2


class SettingsDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.setWindowTitle("aXet Chat - Ayarlar")
        self.setMinimumWidth(480)
        self.config = config
        self.models_worker = None

        layout = QFormLayout(self)

        cli_row = QWidget()
        cli_layout = QHBoxLayout(cli_row)
        cli_layout.setContentsMargins(0, 0, 0, 0)
        self.cli_path_edit = QLineEdit(config.get("cli_path", ""))
        cli_layout.addWidget(self.cli_path_edit)
        cli_browse = QPushButton("Gözat")
        cli_browse.clicked.connect(self._browse_cli)
        cli_layout.addWidget(cli_browse)
        layout.addRow("axet-code.exe yolu:", cli_row)

        model_row = QWidget()
        model_layout = QHBoxLayout(model_row)
        model_layout.setContentsMargins(0, 0, 0, 0)
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.setInsertPolicy(QComboBox.NoInsert)
        model_layout.addWidget(self.model_combo, 1)
        refresh_btn = QPushButton("Yenile")
        refresh_btn.clicked.connect(self._load_models)
        model_layout.addWidget(refresh_btn)
        layout.addRow("Model:", model_row)

        self.small_model_combo = QComboBox()
        self.small_model_combo.setEditable(True)
        self.small_model_combo.setInsertPolicy(QComboBox.NoInsert)
        layout.addRow("Küçük model (opsiyonel):", self.small_model_combo)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #888888; font-size: 11px;")
        layout.addRow("", self.status_label)

        cwd_row = QWidget()
        cwd_layout = QHBoxLayout(cwd_row)
        cwd_layout.setContentsMargins(0, 0, 0, 0)
        self.cwd_edit = QLineEdit(config.get("cwd", ""))
        self.cwd_edit.setPlaceholderText("Boş bırakılabilir")
        cwd_layout.addWidget(self.cwd_edit)
        cwd_browse = QPushButton("Gözat")
        cwd_browse.clicked.connect(self._browse_cwd)
        cwd_layout.addWidget(cwd_browse)
        layout.addRow("Çalışma dizini (opsiyonel):", cwd_row)

        self.system_prompt_edit = QPlainTextEdit(config.get("system_prompt", ""))
        self.system_prompt_edit.setFixedHeight(70)
        self.system_prompt_edit.setPlaceholderText("Her isteğe eklenecek ek talimat (opsiyonel)")
        layout.addRow("Ek talimat (opsiyonel):", self.system_prompt_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self._populate_saved_selection()
        self._load_models()

    def _browse_cli(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "axet-code.exe seç", "", "Çalıştırılabilir dosya (*.exe);;Tüm dosyalar (*)"
        )
        if path:
            self.cli_path_edit.setText(path)

    def _browse_cwd(self):
        path = QFileDialog.getExistingDirectory(self, "Çalışma dizini seç")
        if path:
            self.cwd_edit.setText(path)

    def _populate_saved_selection(self):
        saved_model = self.config.get("model") or ""
        saved_small = self.config.get("small_model") or ""
        if saved_model:
            self.model_combo.addItem(friendly_model_name(saved_model), saved_model)
        self.small_model_combo.addItem("(Varsayılan)", "")
        if saved_small:
            self.small_model_combo.addItem(friendly_model_name(saved_small), saved_small)

    def _fill_combo(self, combo, models, saved_raw_id, has_default_item=False):
        combo.clear()
        if has_default_item:
            combo.addItem("(Varsayılan)", "")

        ordered = sorted(models, key=lambda m: (group_key(m), friendly_model_name(m).lower()))
        for raw_id in ordered:
            combo.addItem(friendly_model_name(raw_id), raw_id)

        completer = QCompleter([combo.itemText(i) for i in range(combo.count())], combo)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        combo.setCompleter(completer)

        if saved_raw_id:
            idx = combo.findData(saved_raw_id)
            if idx < 0:
                idx = combo.findText(friendly_model_name(saved_raw_id))
            if idx >= 0:
                combo.setCurrentIndex(idx)
            else:
                combo.setEditText(saved_raw_id)
        elif not has_default_item and combo.count() > 0:
            combo.setCurrentIndex(0)

    def _load_models(self):
        cli_path = self.cli_path_edit.text().strip() or "axet-code"
        self.status_label.setText("Modeller yükleniyor...")
        self.model_combo.setEnabled(False)
        self.small_model_combo.setEnabled(False)

        self.models_worker = ModelsWorker(cli_path, self)
        self.models_worker.models_loaded.connect(self._on_models_loaded)
        self.models_worker.failed.connect(self._on_models_failed)
        self.models_worker.start()

    def _on_models_loaded(self, models):
        saved_model = self.config.get("model") or ""
        saved_small = self.config.get("small_model") or ""

        self._fill_combo(self.model_combo, models, saved_model)
        self._fill_combo(self.small_model_combo, models, saved_small, has_default_item=True)

        self.model_combo.setEnabled(True)
        self.small_model_combo.setEnabled(True)

        claude_count = sum(1 for m in models if group_key(m) == 0)
        self.status_label.setText(
            f"{len(models)} model bulundu ({claude_count} Claude, {len(models) - claude_count} diğer)."
        )

    def _on_models_failed(self, message):
        self.model_combo.setEnabled(True)
        self.small_model_combo.setEnabled(True)
        self.status_label.setText(f"Modeller yüklenemedi: {message}")

    def _combo_value(self, combo):
        idx = combo.currentIndex()
        text = combo.currentText().strip()
        if idx >= 0 and combo.itemText(idx) == text:
            data = combo.itemData(idx)
            if data:
                return data
        return text

    def result_config(self):
        model_value = self._combo_value(self.model_combo)
        small_value = self._combo_value(self.small_model_combo)
        if small_value == "(Varsayılan)":
            small_value = ""

        self.config.update(
            {
                "cli_path": self.cli_path_edit.text().strip(),
                "model": model_value,
                "small_model": small_value,
                "cwd": self.cwd_edit.text().strip(),
                "system_prompt": self.system_prompt_edit.toPlainText(),
            }
        )
        return self.config
