"""Zero-dependency Windows GUI file integrity checker (SHA-256, SHA-512, MD5).

Supports Windows Explorer context menu integration, automatic sidecar and
manifest checksum parsing, smart clipboard hash detection, and non-blocking
1 MB chunked hashing in a native High-DPI Tkinter interface.
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import re
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List, Optional, Set, Tuple

# Enable crisp High-DPI rendering on Windows before creating the Tk window.
if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

CHUNK_SIZE = 1024 * 1024  # 1 MiB
MAX_CHECKSUM_FILE_BYTES = 5 * 1024 * 1024  # 5 MiB safety cap

ALGORITHMS: Dict[str, Dict[str, Any]] = {
    "SHA-256": {
        "name": "sha256",
        "length": 64,
        "regex": re.compile(r"^[a-fA-F0-9]{64}$"),
        "extract": re.compile(r"(?<![a-fA-F0-9])([a-fA-F0-9]{64})(?![a-fA-F0-9])"),
        "extensions": (".sha256", ".sha256sum", ".sha256sums", ".txt"),
    },
    "SHA-512": {
        "name": "sha512",
        "length": 128,
        "regex": re.compile(r"^[a-fA-F0-9]{128}$"),
        "extract": re.compile(r"(?<![a-fA-F0-9])([a-fA-F0-9]{128})(?![a-fA-F0-9])"),
        "extensions": (".sha512", ".sha512sum", ".sha512sums", ".txt"),
    },
    "MD5": {
        "name": "md5",
        "length": 32,
        "regex": re.compile(r"^[a-fA-F0-9]{32}$"),
        "extract": re.compile(r"(?<![a-fA-F0-9])([a-fA-F0-9]{32})(?![a-fA-F0-9])"),
        "extensions": (".md5", ".md5sum", ".md5sums", ".txt"),
    },
}

# Check longest digests first when auto-detecting algorithm from arbitrary text.
ALGO_DETECTION_ORDER: Tuple[str, ...] = ("SHA-512", "SHA-256", "MD5")
VALID_HEX_LENGTHS: Dict[int, str] = {
    spec["length"]: label for label, spec in ALGORITHMS.items()
}


def normalize_filepath(raw_path: str) -> str:
    """Clean whitespace and surrounding quotes from a pasted or CLI path."""
    cleaned = raw_path.strip()
    while len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ('"', "'"):
        cleaned = cleaned[1:-1].strip()
    if cleaned.startswith("~"):
        cleaned = os.path.expanduser(cleaned)
    return cleaned


def normalize_hash_input(raw_text: str) -> str:
    """Normalize pasted or typed hash text into lowercase compact hex if valid."""
    stripped = raw_text.strip()
    if not stripped:
        return ""
    compact = re.sub(r"\s+", "", stripped)
    if re.fullmatch(r"[a-fA-F0-9]+", compact):
        return compact.lower()
    return stripped.lower()


def detect_hash_in_text(raw_text: str) -> Optional[Tuple[str, str]]:
    """Detect a SHA-512, SHA-256, or MD5 hash from raw text or a single line.

    Returns a ``(algo_label, lowercase_hash)`` tuple if detected, else ``None``.
    """
    stripped = raw_text.strip()
    if not stripped:
        return None

    # 1. Exact hex string (allowing internal spaces such as certutil output).
    compact = re.sub(r"\s+", "", stripped)
    if re.fullmatch(r"[a-fA-F0-9]+", compact):
        algo = VALID_HEX_LENGTHS.get(len(compact))
        if algo:
            return algo, compact.lower()
        return None

    # 2. Single-line checksum format (e.g. "<hash>  file" or "SHA256 (f) = <hash>").
    lines = [line.strip() for line in stripped.splitlines() if line.strip()]
    if len(lines) == 1:
        line = lines[0]
        for algo_label in ALGO_DETECTION_ORDER:
            match = ALGORITHMS[algo_label]["extract"].search(line)
            if match:
                return algo_label, match.group(1).lower()

    return None


def read_text_safely(filepath: str) -> str:
    """Read a checksum text file, handling UTF-8, UTF-8 BOM, and UTF-16."""
    if os.path.getsize(filepath) > MAX_CHECKSUM_FILE_BYTES:
        raise ValueError("Checksum file exceeds 5 MB size limit.")

    with open(filepath, "rb") as raw_file:
        data = raw_file.read()

    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig", errors="replace")
    if b"\x00" in data[:256]:
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8", errors="replace")


def _line_matches_filename(line: str, target_filename: str, hash_span: Tuple[int, int]) -> bool:
    """Check whether a checksum line references ``target_filename`` accurately."""
    target_lower = target_filename.lower()
    remainder = (line[: hash_span[0]] + " " + line[hash_span[1] :]).strip()
    if not remainder:
        return False

    # BSD format: SHA256 (filename.iso) = <hash>
    bsd_match = re.search(r"\((.+?)\)\s*=", line)
    if bsd_match:
        candidate = bsd_match.group(1).strip().strip('"').strip("'")
        if os.path.basename(candidate.replace("\\", "/")).lower() == target_lower:
            return True

    # GNU / PowerShell / generic format: <hash> [* ]path/to/filename
    cleaned = remainder.lstrip("=* \t").strip().strip('"').strip("'")
    if cleaned:
        normalized = cleaned.replace("\\", "/")
        if os.path.basename(normalized).lower() == target_lower:
            return True

    # Token-level check for whitespace-separated columns without matching prefixes
    # like "app.exe.sig" when looking for "app.exe".
    for token in re.split(r"\s+", remainder):
        token_clean = token.strip("()\"'*=:,;").replace("\\", "/")
        if token_clean and os.path.basename(token_clean).lower() == target_lower:
            return True

    return False


def parse_checksum_file(
    checksum_path: str,
    target_filename: str,
    spec: Dict[str, Any],
) -> Tuple[str, int]:
    """Extract a matching hash from a checksum file for the given algorithm.

    Returns ``(hash_value, total_hashes_found)``. When multiple hashes exist
    and none match ``target_filename``, returns ``("", count)``.
    """
    try:
        content = read_text_safely(checksum_path)
    except (OSError, ValueError):
        return "", 0

    lines = [
        line.strip()
        for line in content.splitlines()
        if line.strip() and not line.lstrip().startswith(("#", ";"))
    ]
    if not lines:
        return "", 0

    extracted_entries: List[Tuple[str, str, Tuple[int, int]]] = []
    for line in lines:
        match = spec["extract"].search(line)
        if match:
            extracted_entries.append((line, match.group(1).lower(), match.span(1)))

    if not extracted_entries:
        # Handle certutil-style hashes that contain spaces between hex bytes.
        for line in lines:
            compact = re.sub(r"\s+", "", line)
            if spec["regex"].match(compact):
                extracted_entries.append((line, compact.lower(), (0, len(line))))

    if not extracted_entries:
        return "", 0

    # First pass: exact filename match inside multi-line manifests.
    if target_filename:
        for line, digest, span in extracted_entries:
            if _line_matches_filename(line, target_filename, span):
                return digest, len(extracted_entries)

    # Second pass: single-hash file fallback (raw hash or certutil output).
    unique_digests = {entry[1] for entry in extracted_entries}
    if len(unique_digests) == 1:
        return extracted_entries[0][1], 1

    return "", len(extracted_entries)


class HashCheckerApp:
    """Main Tkinter GUI controller for the File Integrity Hash Checker."""

    def __init__(self, root: tk.Tk, initial_file: str = "") -> None:
        self.root = root
        self.root.title("File Integrity Hash Checker")
        self.root.resizable(False, False)

        self._configure_styles()

        self.root.configure(background="#f9f9f9")
        self.root.columnconfigure(0, weight=1)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<Escape>", lambda _event: self._on_close())
        self.root.bind("<Return>", self._on_return_key)
        self.root.bind("<KP_Enter>", self._on_return_key)

        normalized_initial = normalize_filepath(initial_file)

        self.current_algo: str = "SHA-256"
        self.filepath_var = tk.StringVar(value=normalized_initial)
        self.expected_hash_var = tk.StringVar()
        self.calculated_hash_var = tk.StringVar(value="—")
        self.status_var = tk.StringVar(
            value="Select or paste a file path to begin."
        )

        self.auto_source_note: str = ""
        self._last_auto_hash: str = ""
        self._suppress_tab_event: bool = False
        self._job_id: int = 0
        self._cancel_event = threading.Event()
        self._copy_reset_after_id: Optional[str] = None
        self._closing: bool = False

        self._build_ui()
        self._detect_initial_inputs(normalized_initial, allow_clipboard_overwrite=True)
        self._center_window()

        if normalized_initial and os.path.isfile(normalized_initial):
            self.hash_entry.focus_set()
            self.start_verification()
        elif normalized_initial:
            self.start_verification()
        else:
            self.file_entry.focus_set()

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        if "vista" in style.theme_names():
            style.theme_use("vista")

        style.configure("TFrame", background="#f9f9f9")
        style.configure("TNotebook", background="#f9f9f9")
        style.configure(
            "TNotebook.Tab", font=("Segoe UI", 9, "bold"), padding=(14, 5)
        )
        style.configure(
            "Header.TLabel",
            font=("Segoe UI", 10, "bold"),
            background="#f9f9f9",
            foreground="#1f1f1f",
        )
        style.configure(
            "Sub.TLabel",
            font=("Segoe UI", 9, "bold"),
            background="#f9f9f9",
            foreground="#333333",
        )
        style.configure("TButton", font=("Segoe UI", 9), padding=(10, 5))
        style.configure(
            "Accent.TButton", font=("Segoe UI", 9, "bold"), padding=(12, 5)
        )

    def _center_window(self) -> None:
        self.root.update_idletasks()
        width = max(self.root.winfo_width(), self.root.winfo_reqwidth())
        height = max(self.root.winfo_height(), self.root.winfo_reqheight())
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        pos_x = max(0, (screen_w - width) // 2)
        pos_y = max(0, (screen_h - height) // 2)
        self.root.geometry(f"+{pos_x}+{pos_y}")

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=20)
        outer.grid(row=0, column=0, sticky="nsew")
        outer.columnconfigure(0, weight=1)

        # Algorithm Tabs
        self.notebook = ttk.Notebook(outer)
        self.notebook.grid(
            row=0, column=0, columnspan=2, sticky="we", pady=(0, 14)
        )

        for label in ALGORITHMS:
            tab_frame = ttk.Frame(self.notebook, height=1)
            self.notebook.add(tab_frame, text=label)

        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        # File Path
        ttk.Label(
            outer,
            text="File Path (paste path or click Browse):",
            style="Header.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 5))

        self.file_entry = ttk.Entry(
            outer,
            textvariable=self.filepath_var,
            font=("Consolas", 10),
            width=58,
        )
        self.file_entry.grid(row=2, column=0, sticky="we", padx=(0, 8), ipady=3)

        browse_btn = ttk.Button(
            outer, text="Browse...", width=15, command=self.browse_file
        )
        browse_btn.grid(row=2, column=1, sticky="e")

        # Expected Hash
        self.expected_label = ttk.Label(
            outer,
            text="Original / Expected SHA-256 Hash:",
            style="Header.TLabel",
        )
        self.expected_label.grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(16, 5)
        )

        self.hash_entry = ttk.Entry(
            outer,
            textvariable=self.expected_hash_var,
            font=("Consolas", 10),
            width=58,
        )
        self.hash_entry.grid(row=4, column=0, sticky="we", padx=(0, 8), ipady=3)

        load_hash_btn = ttk.Button(
            outer,
            text="Load Checksum...",
            width=15,
            command=self.load_checksum_file,
        )
        load_hash_btn.grid(row=4, column=1, sticky="e")

        # Action Buttons
        btn_frame = ttk.Frame(outer)
        btn_frame.grid(row=5, column=0, columnspan=2, sticky="w", pady=(16, 16))

        self.verify_btn = ttk.Button(
            btn_frame,
            text="Verify SHA-256",
            style="Accent.TButton",
            command=self.start_verification,
        )
        self.verify_btn.pack(side="left", padx=(0, 8))

        paste_btn = ttk.Button(
            btn_frame, text="Paste & Verify", command=self.paste_and_verify
        )
        paste_btn.pack(side="left", padx=(0, 8))

        clear_btn = ttk.Button(
            btn_frame, text="Clear", command=self.clear_fields
        )
        clear_btn.pack(side="left")

        # Calculated Hash Output + Copy Button
        self.calc_label = ttk.Label(
            outer, text="Calculated SHA-256:", style="Sub.TLabel"
        )
        self.calc_label.grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(0, 4)
        )

        calc_entry = ttk.Entry(
            outer,
            textvariable=self.calculated_hash_var,
            font=("Consolas", 9),
            state="readonly",
            width=58,
        )
        calc_entry.grid(
            row=7, column=0, sticky="we", padx=(0, 8), pady=(0, 12), ipady=3
        )

        self.copy_btn = ttk.Button(
            outer,
            text="Copy Hash",
            width=15,
            command=self.copy_calculated_hash,
        )
        self.copy_btn.grid(row=7, column=1, sticky="e", pady=(0, 12))

        # Status Banner
        self.status_label = tk.Label(
            outer,
            textvariable=self.status_var,
            font=("Segoe UI", 10, "bold"),
            bg="#f9f9f9",
            fg="#333333",
            anchor="w",
            justify="left",
            wraplength=560,
        )
        self.status_label.grid(row=8, column=0, columnspan=2, sticky="we")

    def _on_close(self) -> None:
        self._closing = True
        self._cancel_active_job()
        if self._copy_reset_after_id is not None:
            try:
                self.root.after_cancel(self._copy_reset_after_id)
            except tk.TclError:
                pass
            self._copy_reset_after_id = None
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def _on_return_key(self, _event: tk.Event) -> None:
        if str(self.verify_btn.cget("state")) != "disabled":
            self.start_verification()

    def _cancel_active_job(self) -> None:
        self._job_id += 1
        self._cancel_event.set()
        self._cancel_event = threading.Event()

    def _apply_algorithm_ui(self, algo_label: str) -> None:
        self.current_algo = algo_label
        self.expected_label.config(
            text=f"Original / Expected {algo_label} Hash:"
        )
        self.verify_btn.config(text=f"Verify {algo_label}")
        self.calc_label.config(text=f"Calculated {algo_label}:")

    def _select_tab(self, algo_label: str) -> None:
        tabs = list(ALGORITHMS.keys())
        if algo_label not in tabs:
            return
        self._apply_algorithm_ui(algo_label)
        target_index = tabs.index(algo_label)
        current_tab = self.notebook.select()
        if current_tab and self.notebook.index(current_tab) == target_index:
            return
        self._suppress_tab_event = True
        try:
            self.notebook.select(target_index)
            self.root.update_idletasks()
        finally:
            self._suppress_tab_event = False

    def _on_tab_changed(self, _event: tk.Event) -> None:
        if self._suppress_tab_event:
            return

        current_tab = self.notebook.select()
        if not current_tab:
            return
        selected_idx = self.notebook.index(current_tab)
        new_algo = list(ALGORITHMS.keys())[selected_idx]
        if new_algo == self.current_algo:
            return

        self._apply_algorithm_ui(new_algo)
        raw_path = normalize_filepath(self.filepath_var.get())
        if raw_path and os.path.isfile(raw_path):
            self.start_verification()
        else:
            self._cancel_active_job()
            self.verify_btn.config(state="normal")
            self.calculated_hash_var.set("—")

    def _set_auto_expected_hash(self, digest: str, source_note: str) -> None:
        self.expected_hash_var.set(digest)
        self.auto_source_note = source_note
        self._last_auto_hash = digest

    def _detect_initial_inputs(
        self, filepath: str, allow_clipboard_overwrite: bool
    ) -> None:
        # 1. Check for a matching sidecar or manifest checksum file next to file.
        if filepath and os.path.isfile(filepath):
            for algo_label, spec in ALGORITHMS.items():
                found = self._find_sidecar_hash(filepath, spec)
                if found:
                    self._set_auto_expected_hash(
                        found, " (loaded from checksum file)"
                    )
                    self._select_tab(algo_label)
                    return

        # 2. Otherwise inspect clipboard if allowed or expected hash is empty.
        if not allow_clipboard_overwrite and self.expected_hash_var.get().strip():
            return

        try:
            clip_text = self.root.clipboard_get()
        except tk.TclError:
            return

        detected = detect_hash_in_text(clip_text)
        if detected:
            algo_label, digest = detected
            self._set_auto_expected_hash(digest, " (auto-pasted from clipboard)")
            self._select_tab(algo_label)

    def _find_sidecar_hash(self, target_file: str, spec: Dict[str, Any]) -> str:
        folder = os.path.dirname(os.path.abspath(target_file))
        base_name = os.path.basename(target_file)
        stem, _ext = os.path.splitext(target_file)

        candidates: List[str] = [target_file + ext for ext in spec["extensions"]]
        # Also support stem-based sidecars (e.g., archive.sha256 for archive.zip).
        for ext in spec["extensions"]:
            if ext != ".txt":
                candidates.append(stem + ext)

        algo_upper = spec["name"].upper()
        manifest_names = [
            f"{algo_upper}SUMS",
            f"{algo_upper}SUMS.txt",
            f"{algo_upper}SUM",
            f"{spec['name']}.txt",
            f"checksums.{spec['name']}",
            "checksums.txt",
            "CHECKSUMS",
        ]
        candidates.extend(os.path.join(folder, name) for name in manifest_names)

        target_abs = os.path.abspath(target_file).lower()
        seen: Set[str] = set()
        for candidate in candidates:
            cand_abs = os.path.abspath(candidate)
            cand_key = cand_abs.lower()
            if cand_key == target_abs or cand_key in seen:
                continue
            seen.add(cand_key)
            if os.path.isfile(cand_abs):
                parsed, _count = parse_checksum_file(cand_abs, base_name, spec)
                if parsed:
                    return parsed
        return ""

    def load_checksum_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Select checksum file",
            filetypes=[
                (
                    "Checksum files",
                    "*.sha256 *.sha512 *.md5 *.sha256sum *.sha512sum "
                    "*.md5sum *.sha256sums *.sha512sums *.md5sums *.txt",
                ),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return

        current_file = normalize_filepath(self.filepath_var.get())
        target_name = os.path.basename(current_file) if current_file else ""
        multi_hash_found = False

        for algo_label in ALGO_DETECTION_ORDER:
            spec = ALGORITHMS[algo_label]
            parsed, count = parse_checksum_file(path, target_name, spec)
            if parsed:
                self._set_auto_expected_hash(
                    parsed, f" (from {os.path.basename(path)})"
                )
                self._select_tab(algo_label)
                if current_file and os.path.isfile(current_file):
                    self.start_verification()
                else:
                    self.status_label.config(fg="#0052a3")
                    self.status_var.set(
                        f"Loaded {algo_label} hash from "
                        f"{os.path.basename(path)}. Select a file to verify."
                    )
                return
            if count > 1:
                multi_hash_found = True

        if multi_hash_found and not target_name:
            messagebox.showwarning(
                "Target File Required",
                "That checksum file contains multiple hashes.\n\n"
                "Please select or paste the target file path first so the "
                "matching checksum entry can be located.",
            )
        elif multi_hash_found:
            messagebox.showwarning(
                "Filename Not Found in Checksum File",
                f"Found multiple hashes in {os.path.basename(path)}, but no "
                f"entry matched '{target_name}'.",
            )
        else:
            messagebox.showwarning(
                "No Hash Found",
                "Could not find a valid SHA-256, SHA-512, or MD5 hash inside "
                "that file.",
            )

    def browse_file(self) -> None:
        path = filedialog.askopenfilename(title="Select file to check")
        if not path:
            return
        self.filepath_var.set(path)
        self.auto_source_note = ""
        self._last_auto_hash = ""
        self._detect_initial_inputs(path, allow_clipboard_overwrite=False)
        self.start_verification()

    def paste_and_verify(self) -> None:
        try:
            clip_text = self.root.clipboard_get().strip()
        except tk.TclError:
            messagebox.showwarning(
                "Empty Clipboard", "No text found on your clipboard."
            )
            return

        if not clip_text:
            messagebox.showwarning(
                "Empty Clipboard", "Your clipboard contains only whitespace."
            )
            return

        self.auto_source_note = ""
        self._last_auto_hash = ""

        detected = detect_hash_in_text(clip_text)
        if detected:
            algo_label, digest = detected
            self.expected_hash_var.set(digest)
            self._select_tab(algo_label)
        else:
            self.expected_hash_var.set(clip_text)

        self.start_verification()

    def copy_calculated_hash(self) -> None:
        digest = self.calculated_hash_var.get()
        if not digest or digest in ("—", "Computing..."):
            return

        self.root.clipboard_clear()
        self.root.clipboard_append(digest)
        self.root.update_idletasks()
        self.copy_btn.config(text="Copied!")

        if self._copy_reset_after_id is not None:
            try:
                self.root.after_cancel(self._copy_reset_after_id)
            except tk.TclError:
                pass
        self._copy_reset_after_id = self.root.after(1500, self._reset_copy_btn)

    def _reset_copy_btn(self) -> None:
        self._copy_reset_after_id = None
        if not self._closing:
            try:
                self.copy_btn.config(text="Copy Hash")
            except tk.TclError:
                pass

    def clear_fields(self) -> None:
        self._cancel_active_job()
        self.verify_btn.config(state="normal")
        self.filepath_var.set("")
        self.expected_hash_var.set("")
        self.calculated_hash_var.set("—")
        self.auto_source_note = ""
        self._last_auto_hash = ""
        self.status_label.config(fg="#333333")
        self.status_var.set("Select or paste a file path to begin.")
        self.file_entry.focus_set()

    def start_verification(self) -> None:
        raw_path = normalize_filepath(self.filepath_var.get())
        self.filepath_var.set(raw_path)

        if not raw_path:
            messagebox.showwarning(
                "Missing File",
                "Please paste a file path or click Browse to select a file.",
            )
            return

        if os.path.isdir(raw_path):
            self._cancel_active_job()
            self.verify_btn.config(state="normal")
            self.calculated_hash_var.set("—")
            self.status_label.config(fg="#b00020")
            self.status_var.set(
                "Error: Path points to a folder, not a file."
            )
            return

        if not os.path.isfile(raw_path):
            self._cancel_active_job()
            self.verify_btn.config(state="normal")
            self.calculated_hash_var.set("—")
            self.status_label.config(fg="#b00020")
            self.status_var.set("Error: File not found at that path.")
            return

        self._cancel_active_job()
        job_id = self._job_id
        cancel_event = self._cancel_event
        algo_label = self.current_algo
        algo_name = ALGORITHMS[algo_label]["name"]

        self.verify_btn.config(state="disabled")
        self.status_label.config(fg="#555555")
        self.status_var.set(f"Calculating {algo_label}... please wait.")
        self.calculated_hash_var.set("Computing...")

        worker = threading.Thread(
            target=self._compute_hash_worker,
            args=(job_id, raw_path, algo_label, algo_name, cancel_event),
            daemon=True,
        )
        worker.start()

    def _schedule_ui(self, callback: Any, *args: Any) -> None:
        if self._closing:
            return
        try:
            self.root.after(0, callback, *args)
        except (tk.TclError, RuntimeError):
            pass

    def _compute_hash_worker(
        self,
        job_id: int,
        filepath: str,
        algo_label: str,
        algo_name: str,
        cancel_event: threading.Event,
    ) -> None:
        try:
            hasher = hashlib.new(algo_name)
            with open(filepath, "rb") as target_file:
                while True:
                    if cancel_event.is_set():
                        return
                    chunk = target_file.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    hasher.update(chunk)

            if cancel_event.is_set():
                return

            digest = hasher.hexdigest().lower()
            self._schedule_ui(self._update_result, job_id, algo_label, digest)
        except PermissionError:
            if not cancel_event.is_set():
                self._schedule_ui(
                    self._handle_error,
                    job_id,
                    "Permission denied or file is locked by another process.",
                )
        except OSError as exc:
            if not cancel_event.is_set():
                detail = exc.strerror or str(exc)
                self._schedule_ui(
                    self._handle_error,
                    job_id,
                    f"Unable to read file ({detail}).",
                )
        except Exception as exc:
            if not cancel_event.is_set():
                self._schedule_ui(self._handle_error, job_id, str(exc))

    def _update_result(
        self, job_id: int, algo_label: str, digest: str
    ) -> None:
        if self._closing or job_id != self._job_id:
            return

        self.calculated_hash_var.set(digest)
        self.verify_btn.config(state="normal")

        expected_raw = self.expected_hash_var.get()
        expected = normalize_hash_input(expected_raw)

        # Keep auto-source note only if the expected hash wasn't manually changed.
        note = (
            self.auto_source_note
            if expected and expected == self._last_auto_hash
            else ""
        )

        if not expected:
            self.status_label.config(fg="#0052a3")
            self.status_var.set(
                f"Calculated {algo_label}! Paste the original hash above and "
                "press Enter."
            )
            return

        if digest == expected:
            self.status_label.config(fg="#137333")
            self.status_var.set(
                f"MATCH: File is authentic and intact{note}."
            )
            return

        # Provide a helpful hint if expected hash looks like another algorithm.
        hint = ""
        if re.fullmatch(r"[a-f0-9]+", expected):
            other_algo = VALID_HEX_LENGTHS.get(len(expected))
            if other_algo and other_algo != algo_label:
                hint = f" (expected hash looks like {other_algo})"
            elif len(expected) != ALGORITHMS[algo_label]["length"]:
                expected_len = ALGORITHMS[algo_label]["length"]
                hint = (
                    f" (expected {expected_len} hex chars for {algo_label}, "
                    f"got {len(expected)})"
                )

        self.status_label.config(fg="#b00020")
        self.status_var.set(
            f"MISMATCH: Hashes do NOT match{note}{hint}!"
        )

    def _handle_error(self, job_id: int, error_msg: str) -> None:
        if self._closing or job_id != self._job_id:
            return
        self.verify_btn.config(state="normal")
        self.calculated_hash_var.set("—")
        self.status_label.config(fg="#b00020")
        self.status_var.set(f"Error: {error_msg}")


def main() -> None:
    passed_file = sys.argv[1] if len(sys.argv) > 1 else ""
    root = tk.Tk()
    HashCheckerApp(root, initial_file=passed_file)
    root.mainloop()


if __name__ == "__main__":
    main()
