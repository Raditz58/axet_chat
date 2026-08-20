import json
import os
import shutil

APP_DIR_NAME = "AxetChatGUI"


def _detect_cli_path():
    found = shutil.which("axet-code") or shutil.which("axet-code.exe")
    if found:
        return found

    local_appdata = os.getenv("LOCALAPPDATA")
    if local_appdata:
        candidate = os.path.join(local_appdata, "axet-code", "bin", "axet-code.exe")
        if os.path.exists(candidate):
            return candidate

    return "axet-code"


DEFAULT_CONFIG = {
    "cli_path": None,
    "model": "",
    "small_model": "",
    "cwd": "",
    "system_prompt": "",
}


def _config_dir():
    base = os.getenv("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, APP_DIR_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def config_path():
    return os.path.join(_config_dir(), "config.json")


def default_workspace_dir():
    base = os.path.expanduser("~")
    path = os.path.join(base, "AxetChatWorkspace")
    os.makedirs(path, exist_ok=True)
    return path


def load_config():
    path = config_path()
    merged = dict(DEFAULT_CONFIG)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            merged.update(data)
        except (json.JSONDecodeError, OSError):
            pass

    if not merged.get("cli_path"):
        merged["cli_path"] = _detect_cli_path()

    if not merged.get("cwd"):
        merged["cwd"] = default_workspace_dir()

    return merged


def save_config(config):
    path = config_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
