# File Integrity Hash Checker — User Manual

Welcome to **File Integrity Hash Checker**! This guide walks you through verifying downloaded files on Windows using **SHA-256**, **SHA-512**, or **MD5** checksums—step by step, with no command-line expertise required.

---

## Table of Contents

1. [Before You Start](#before-you-start)
2. [Method 1: Check a File via the Windows Explorer Right-Click Menu](#method-1-check-a-file-via-the-windows-explorer-right-click-menu)
3. [Method 2: Launch Manually and Browse or Paste a File Path](#method-2-launch-manually-and-browse-or-paste-a-file-path)
4. [Method 3: Verify Against Downloaded Checksum Files](#method-3-verify-against-downloaded-checksum-files)
5. [Understanding Results](#understanding-results)
6. [Tips & Keyboard Shortcuts](#tips--keyboard-shortcuts)
7. [Troubleshooting](#troubleshooting)

---

## Before You Start

- Make sure **Python 3.8 or later** is installed on Windows (with `tkinter` enabled, which is included by default in the official Python installer).
- Keep `hash_checker.pyw` in a permanent folder such as `C:\Scripts`.
- If you want the right-click Explorer menu (Method 1), run `install_windows.ps1` once from PowerShell:

  ```powershell
  powershell -ExecutionPolicy Bypass -File .\install_windows.ps1
  ```

---

## Method 1: Check a File via the Windows Explorer Right-Click Menu

This is the fastest way to verify a file right after downloading it.

1. **(Optional Pro Tip):** Copy the official hash from the download website first (`Ctrl + C`). The app will automatically detect it from your clipboard and switch to the right algorithm tab (**SHA-256**, **SHA-512**, or **MD5**).
2. Open **File Explorer** and locate the file you want to check (for example, an installer `.exe`, `.msi`, `.zip`, or `.iso`).
3. Right-click the file:
   - **Windows 10:** Click **Check File Hash (SHA/MD5)** directly in the menu.
   - **Windows 11:** Press **`Shift + Right-click`** on the file (or right-click and choose **Show more options**), then click **Check File Hash (SHA/MD5)**.
4. The File Integrity Hash Checker window opens with your file path already loaded and begins calculating the hash immediately in the background.
   - If a matching sidecar checksum file (such as `myfile.iso.sha256` or `SHA256SUMS`) is in the same folder, it is loaded automatically.
   - Otherwise, if you copied a hash beforehand, it is auto-pasted from your clipboard.
5. If you have not pasted the expected hash yet:
   - Copy the expected hash from the publisher's website and click **Paste & Verify**, **or**
   - Paste it into the **Original / Expected Hash** box and press **`Enter`**.
6. Read the colored status message at the bottom of the window. Press **`Esc`** when finished to close the app.

---

## Method 2: Launch Manually and Browse or Paste a File Path

You can open the app anytime without using the right-click menu.

### Launching the App
- Double-click `hash_checker.pyw` in File Explorer, **or**
- Press **`Win + R`**, type `hash_checker.pyw`, and press **`Enter`** (after running `install_windows.ps1`), **or**
- Run `pythonw hash_checker.pyw` from PowerShell or Command Prompt.

### Selecting Your File (Two Ways)
1. **Using the Browse Button:**
   - Click **Browse...** next to the **File Path** box.
   - Choose the file you want to verify and click **Open**.
   - Hash calculation begins automatically.
2. **Pasting a File Path (Including Windows "Copy as path" Quotes):**
   - In Windows Explorer, select your file and click **Copy as path** (or press **`Ctrl + Shift + C`** on Windows 11).
   - Windows copies paths wrapped in double quotes, like `"C:\Users\Alex\Downloads\setup.exe"`.
   - Paste that directly into the **File Path** box (`Ctrl + V`)—you do **not** need to delete the quotes. The app automatically strips surrounding double quotes (`"`), single quotes (`'`), and extra spaces.
   - Press **`Enter`** or click **Verify SHA-256** (or switch tabs to **SHA-512** / **MD5** first).

### Entering the Expected Hash
- Paste the publisher's hash into **Original / Expected Hash** and press **`Enter`**, or click **Paste & Verify** to paste directly from your clipboard and compare in one click.
- Uppercase letters, leading/trailing spaces, and spaces between hex groups (such as Windows `certutil` output) are handled automatically.
- To share or save the calculated hash without comparing it to an expected hash, leave the expected hash box empty and click **Copy Hash** once calculation finishes.

---

## Method 3: Verify Against Downloaded Checksum Files

Many open-source projects (Linux distributions, security tools, archive releases) provide downloadable checksum files such as `.sha256`, `.sha512`, `.md5`, `SHA256SUMS`, `SHA512SUMS`, `MD5SUMS`, or `checksums.txt`.

### Option A: Automatic Detection (Zero Extra Clicks)
1. Save the checksum file in the **same folder** as the file you downloaded. Supported automatic filenames include:
   - Sidecar files matching your file: `<filename>.sha256`, `<filename>.sha512`, `<filename>.md5`, `.sha256sum`, `.sha512sum`, `.md5sum`, `.sha256sums`, `.sha512sums`, `.md5sums`, `<filename>.txt`, or `<stem>.sha256`
   - Multi-file manifest files in the same folder: `SHA256SUMS`, `SHA256SUMS.txt`, `SHA512SUMS`, `SHA512SUMS.txt`, `MD5SUMS`, `MD5SUMS.txt`, `sha256.txt`, `sha512.txt`, `md5.txt`, `checksums.txt`, `CHECKSUMS`
2. Open your target file using **Method 1** (right-click) or **Method 2** (**Browse...**).
3. The app automatically scans the checksum file, finds the exact line for your file's name (ignoring comments and avoiding false matches like `app.exe.sig` vs. `app.exe`), switches to the matching algorithm tab, and shows `(loaded from checksum file)` in the status line.

### Option B: Manual Selection via "Load Checksum..."
Use this if the checksum file has a custom filename or is stored in a different folder:

1. First, select or paste your **target file** in the **File Path** box (this is especially important for multi-line manifest files like `SHA256SUMS` so the app knows which filename to look up).
2. Click **Load Checksum...** next to the **Original / Expected Hash** field.
3. Choose the `.sha256`, `.sha512`, `.md5`, `.txt`, or manifest file (select **All files (`*.*`)** in the file dialog if the file has no extension, such as `SHA256SUMS`).
4. The app automatically detects the hash format (GNU coreutils, BSD `SHA256 (file) = ...`, PowerShell UTF-16, or Windows `certutil`), selects the matching algorithm tab, populates the expected hash, and runs verification immediately.

---

## Understanding Results

The status banner at the bottom of the window uses clear color coding:

| Status | Color | What It Means |
| :--- | :--- | :--- |
| **`MATCH: File is authentic and intact.`** | **Green** | The calculated hash matches the expected hash character for character. The file has not been corrupted or altered since that checksum was generated. |
| **`MISMATCH: Hashes do NOT match!`** | **Red** | The calculated hash is **different** from the expected hash. If the hash length matches a different algorithm (for example, an MD5 hash pasted into the SHA-256 tab), the app adds a helpful hint. |
| **`Calculated <ALGO>! Paste the original hash above and press Enter.`** | **Blue** | No expected hash was provided yet. The file's hash was computed and is ready to copy with **Copy Hash** or compare against a pasted hash. |
| **`Calculating <ALGO>... please wait.`** | **Gray** | The file is currently being read in 1 MB chunks in the background. Large multi-gigabyte files may take several seconds. |
| **`Error: ...`** | **Red** | Something prevented reading the file (see below). |

### Common Error Messages
- **`Error: File not found at that path.`** — Check for typos or verify the file has not been moved or deleted.
- **`Error: Path points to a folder, not a file.`** — You pasted or passed a directory path; select an individual file instead.
- **`Error: Permission denied or file is locked by another process.`** — Another program (such as a browser still finishing a download, an installer, or antivirus scanner) currently holds an exclusive lock on the file, or your account lacks read permission. Wait for the download/process to finish and try again.

### What Should You Do If a Hash Mismatches?
**Do NOT run, extract, or open the file** until you know why the hashes differ:

1. **Check the algorithm tab:** Verify you selected the same algorithm (**SHA-256**, **SHA-512**, or **MD5**) that the publisher provided.
2. **Check the filename & version:** Make sure you copied the hash for the exact file you downloaded (for example, `x64` vs. `arm64`, or version `2.1` vs. `2.0`).
3. **Re-download the file:** Most mismatches happen because a download was interrupted or corrupted in transit. Delete the bad file, download it again, and re-verify.
4. **Stay safe if it still mismatches:** If a fresh download from the same link still does not match the official checksum, treat the file as potentially tampered with or broken—delete it and contact the software publisher or use an official mirror.

---

## Tips & Keyboard Shortcuts

- **`Enter`:** Starts verification from anywhere in the window.
- **`Esc`:** Cancels any in-progress calculation and closes the window.
- **Switching Tabs:** Clicking **SHA-256**, **SHA-512**, or **MD5** automatically cancels any running hash calculation and recalculates the current file using the newly selected algorithm.
- **Clear Button:** Cancels any running calculation and resets all fields so you can verify another file cleanly.

---

## Troubleshooting

### 1. `pythonw.exe` Is Missing or Double-Clicking `.pyw` Does Nothing
- **Symptom:** Running `install_windows.ps1` reports that `pythonw.exe` could not be found, or right-clicking a file shows an error or does nothing.
- **Fix:**
  1. Download and install Python 3.8+ from [python.org/downloads/windows](https://www.python.org/downloads/windows/).
  2. During installation, check **"Add python.exe to PATH"** and ensure **"tcl/tk and IDLE"** is enabled (checked by default).
  3. Avoid relying solely on the empty Windows Store app-execution stubs (`%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe`). If Windows Store aliases interfere, open **Settings > Apps > Advanced app settings > App execution aliases** and turn **off** the aliases for `python.exe` and `python3.exe`.
  4. Verify in a new PowerShell window:
     ```powershell
     where.exe pythonw
     ```
     You should see a real Python installation path (such as `C:\Users\<You>\AppData\Local\Programs\Python\Python312\pythonw.exe`). Then re-run `install_windows.ps1`.
  5. If you use **Conda / Miniconda**, make sure the Conda environment containing `pythonw.exe` is on your `PATH` when running `install_windows.ps1`.

### 2. Right-Click Menu Item Does Not Appear Directly on Windows 11
- **Symptom:** After running `install_windows.ps1` on Windows 11, right-clicking a file does not immediately show **Check File Hash (SHA/MD5)**.
- **Why:** Windows 11 uses a compact modern context menu by default and hides classic shell entries under **Show more options**.
- **Fixes:**
  - **Quick shortcut (no system changes):** Hold **`Shift` while right-clicking** any file (`Shift + Right-click`) to open the full menu immediately, or click **Show more options** at the bottom of the compact menu.
  - **Restore the classic full right-click menu permanently (optional):** Uncomment the Windows 11 classic menu snippet at the bottom of `install_windows.ps1` and run it (then restart Windows Explorer or sign out and back in).

### 3. Blurry Text or Awkward Window Scaling (High-DPI Displays)
- **Symptom:** Text looks slightly blurry or oversized/undersized on 4K, 150%, or multi-monitor setups with mixed scaling.
- **Why:** `hash_checker.pyw` enables System High-DPI awareness (`SetProcessDpiAwareness(1)`) automatically on startup, which renders crisply on your primary monitor's DPI. However, dragging a Tkinter window across two monitors with *different* DPI scale factors (for example, a 150% laptop screen and a 100% external monitor) can still look blurry on the secondary screen due to Windows System-DPI behavior.
- **Fixes:**
  - Launch the app on the monitor where you plan to view it, or sign out and back in after changing Windows display scaling settings.
  - If you prefer Windows compatibility scaling for `pythonw.exe`, locate your `pythonw.exe`, right-click it, choose **Properties > Compatibility > Change high DPI settings**, and test **Override high DPI scaling behavior** set to **Application**.
