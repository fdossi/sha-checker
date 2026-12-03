# File Integrity Hash Checker

A lightweight, **zero-dependency** Windows desktop GUI utility for verifying file integrity with **SHA-256**, **SHA-512**, and **MD5** hashes. Built exclusively with the Python standard library (`tkinter`, `ttk`, `hashlib`, `ctypes`), it launches silently with `pythonw.exe` (no console window) and integrates directly into the Windows Explorer right-click menu without requiring administrator privileges.

## Features

- **Multi-Algorithm Tabs:** Switch seamlessly between **SHA-256**, **SHA-512**, and **MD5** in a tabbed interface.
- **Automatic Sidecar & Manifest Parsing:** Automatically detects companion checksum files (`.sha256`, `.sha512`, `.md5`, `.sha256sum`, `.sha512sum`, `.md5sum`, `SHA256SUMS`, `SHA512SUMS`, `MD5SUMS`, `checksums.txt`) in the same folder—including GNU, BSD, `certutil`, UTF-8 BOM, and UTF-16 PowerShell formats—and matches the exact target filename.
- **Smart Clipboard Auto-Detection:** Automatically recognizes valid SHA-256, SHA-512, or MD5 hashes (or single-line checksum entries) on your clipboard at startup, fills the expected hash field, and selects the matching algorithm tab.
- **Non-Blocking 1 MB Chunked Hashing:** Computes hashes in a cancellable background thread reading 1 MiB chunks at a time so large ISOs and installers never freeze the UI.
- **High-DPI Native Windows Styling:** Calls `SetProcessDpiAwareness` before rendering and uses the native Windows `vista` `ttk` theme with crisp `Segoe UI` and `Consolas` typography.
- **Forgiving Input Handling:** Automatically strips quotes from Windows Explorer's **Copy as path**, ignores leading/trailing whitespace and uppercase/spaced hex, and provides one-click **Copy Hash** and **Paste & Verify**.
- **Zero Third-Party Dependencies:** Uses only Python's built-in standard library—no `pip install`, no virtual environment, and no compiled binaries required.

## Prerequisites

- **Operating System:** Windows 10 or Windows 11
- **Python:** Python 3.8 or newer with `tkinter` enabled (included by default in the official [python.org](https://www.python.org/downloads/windows/) Windows installer; make sure **"tcl/tk and IDLE"** is checked during setup)

## Quick Start

1. Clone or download this repository into a permanent folder (for example, `C:\Scripts`).
2. Launch the GUI directly:

   ```powershell
   pythonw .\hash_checker.pyw
   ```

   Or pass a file path directly from the command line:

   ```powershell
   pythonw .\hash_checker.pyw "C:\Users\YourName\Downloads\installer.exe"
   ```

3. Browse for or paste a file path, enter or paste the expected hash (or click **Load Checksum...**), and press **Enter** to verify.

For detailed walkthroughs and troubleshooting, see [USER_MANUAL.md](USER_MANUAL.md).

## Windows Explorer Context Menu Integration

You can add a **Check File Hash (SHA/MD5)** item to the Windows Explorer right-click menu and add the script folder to your user `PATH` using the included PowerShell scripts. Both scripts modify only user-level (`HKCU`) registry keys and environment variables—**no administrator privileges are required**.

### Install

Open PowerShell in the folder containing `hash_checker.pyw` and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\install_windows.ps1
```

Once installed:
- On **Windows 11**, press **`Shift + Right-click`** on any file in Windows Explorer (or right-click and click **Show more options**) to invoke the full context menu and choose **Check File Hash (SHA/MD5)**. On **Windows 10**, it appears directly on a regular right-click.
- You can also launch `hash_checker.pyw` from any new terminal window or `Win + R`.

> **Tip (Windows 11):** Holding **`Shift`** while right-clicking a file opens the classic context menu directly so **Check File Hash (SHA/MD5)** is immediately visible, as shown below:

![Check File Hash (SHA/MD5) in Windows Explorer right-click menu](screenshot.png)

### Uninstall

To cleanly remove the Explorer context menu entry and remove the script folder from your user `PATH`, run:

```powershell
powershell -ExecutionPolicy Bypass -File .\uninstall_windows.ps1
```

## Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Enter` | Start hash calculation / verify the selected file |
| `Esc` | Cancel any active calculation and close the window |

## Project Files

| File | Description |
| :--- | :--- |
| `hash_checker.pyw` | Main zero-dependency Windows GUI application |
| `install_windows.ps1` | Registers the Explorer right-click menu and user `PATH` entry (no admin needed) |
| `uninstall_windows.ps1` | Removes the Explorer right-click menu and user `PATH` entry |
| `USER_MANUAL.md` | Step-by-step user guide and troubleshooting reference |
| `README.md` | Project overview and quick setup instructions |
| `screenshot.png` | Screenshot of the Windows Explorer right-click menu integration |
| `LICENSE` | MIT License |

## License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for the full license text.
