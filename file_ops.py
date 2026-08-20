import difflib
import os
import shutil
import tempfile

IGNORE_NAMES = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".idea",
    ".vscode",
    "dist",
    "build",
    ".mypy_cache",
    ".pytest_cache",
    ".axet-code",
}

MAX_PREVIEW_BYTES = 200_000
LARGE_PROJECT_FILE_LIMIT = 3000

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".ico"}
SVG_EXTENSIONS = {".svg"}
PDF_EXTENSIONS = {".pdf"}


def file_kind(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in SVG_EXTENSIONS:
        return "svg"
    if ext in IMAGE_EXTENSIONS:
        return "image"
    if ext in PDF_EXTENSIONS:
        return "pdf"
    return "text"


def _prune_dirs(dirnames):
    dirnames[:] = [d for d in dirnames if d not in IGNORE_NAMES]


def count_files(root):
    total = 0
    for dirpath, dirnames, filenames in os.walk(root):
        _prune_dirs(dirnames)
        total += len(filenames)
        if total > LARGE_PROJECT_FILE_LIMIT:
            return total
    return total


def snapshot_dir(root):
    snapshot = {}
    if not os.path.isdir(root):
        return snapshot
    for dirpath, dirnames, filenames in os.walk(root):
        _prune_dirs(dirnames)
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace("\\", "/")
            try:
                stat = os.stat(full)
            except OSError:
                continue
            snapshot[rel] = (stat.st_size, int(stat.st_mtime_ns))
    return snapshot


def diff_snapshots(before, after):
    before_keys = set(before.keys())
    after_keys = set(after.keys())

    added = sorted(after_keys - before_keys)
    deleted = sorted(before_keys - after_keys)
    modified = sorted(
        k for k in (before_keys & after_keys) if before[k] != after[k]
    )
    return added, modified, deleted


def make_sandbox(real_dir):
    parent = tempfile.mkdtemp(prefix="axetchat_")
    sandbox_dir = os.path.join(parent, "workspace")
    if os.path.isdir(real_dir):
        shutil.copytree(
            real_dir,
            sandbox_dir,
            ignore=shutil.ignore_patterns(*IGNORE_NAMES),
        )
    else:
        os.makedirs(sandbox_dir, exist_ok=True)
    return parent, sandbox_dir


def cleanup_sandbox(sandbox_parent):
    shutil.rmtree(sandbox_parent, ignore_errors=True)


def read_text_preview(path, max_bytes=MAX_PREVIEW_BYTES):
    try:
        size = os.path.getsize(path)
    except OSError:
        return None, False
    try:
        with open(path, "rb") as f:
            raw = f.read(max_bytes)
    except OSError:
        return None, False

    if b"\x00" in raw:
        return None, True

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("utf-8", errors="replace")

    truncated = size > len(raw)
    if truncated:
        text += "\n\n... [dosya kısaltıldı] ..."
    return text, False


MAX_EDITABLE_BYTES = 5_000_000


def read_text_for_edit(path, max_bytes=MAX_EDITABLE_BYTES):
    try:
        size = os.path.getsize(path)
    except OSError:
        return None, False, False
    try:
        with open(path, "rb") as f:
            raw = f.read(max_bytes + 1)
    except OSError:
        return None, False, False

    if b"\x00" in raw:
        return None, True, False

    too_large = len(raw) > max_bytes
    if too_large:
        raw = raw[:max_bytes]

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("utf-8", errors="replace")

    return text, False, too_large


def write_text_file(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def build_change_details(sandbox_dir, real_dir, added, modified, deleted):
    changes = []

    for rel in added:
        text, is_binary = read_text_preview(os.path.join(sandbox_dir, rel))
        changes.append(
            {
                "path": rel,
                "status": "added",
                "old_text": None,
                "new_text": text,
                "binary": is_binary,
            }
        )

    for rel in modified:
        old_text, old_binary = read_text_preview(os.path.join(real_dir, rel))
        new_text, new_binary = read_text_preview(os.path.join(sandbox_dir, rel))
        changes.append(
            {
                "path": rel,
                "status": "modified",
                "old_text": old_text,
                "new_text": new_text,
                "binary": old_binary or new_binary,
            }
        )

    for rel in deleted:
        old_text, old_binary = read_text_preview(os.path.join(real_dir, rel))
        changes.append(
            {
                "path": rel,
                "status": "deleted",
                "old_text": old_text,
                "new_text": None,
                "binary": old_binary,
            }
        )

    changes.sort(key=lambda c: c["path"])
    return changes


def build_unified_diff(change):
    path = change["path"]
    old_text = change.get("old_text") or ""
    new_text = change.get("new_text") or ""

    if change["binary"]:
        return "[İkili veya çok büyük dosya - önizleme yok]"

    if change["status"] == "added":
        return f"+++ Yeni dosya: {path}\n\n{new_text}"
    if change["status"] == "deleted":
        return f"--- Silinecek dosya: {path}\n\n{old_text}"

    diff_lines = difflib.unified_diff(
        old_text.splitlines(keepends=True),
        new_text.splitlines(keepends=True),
        fromfile=f"a/{path}",
        tofile=f"b/{path}",
    )
    text = "".join(diff_lines)
    return text or "(İçerik aynı görünüyor)"


def apply_changes(sandbox_dir, real_dir, added, modified, deleted):
    for rel in added + modified:
        src = os.path.join(sandbox_dir, rel)
        dst = os.path.join(real_dir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)

    for rel in deleted:
        dst = os.path.join(real_dir, rel)
        if os.path.exists(dst):
            try:
                os.remove(dst)
            except OSError:
                pass
