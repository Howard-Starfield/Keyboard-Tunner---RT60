# RT60 Tuner 2.2

A standalone Windows editor for the Lenovo GK10 RT60. Set actuation distance and Rapid Trigger press and release distances for all 61 keys or a selection. The app communicates locally over USB HID. It requires no Lenovo ID and makes no changes to Aurora.

**Hardware support is experimental.** On one RT60 running firmware 1.02, the all-key 2.00 mm preset with Rapid Trigger at 0.25 mm in both directions survived a USB reconnect. The operator confirmed W, E, A, Space and Enter worked. The 2.2 partial-key writer has only been tested offline. An earlier prototype left 44 keys unresponsive until a factory reset. Keep a second input device available.

[Support list](docs/SUPPORT.md) · [What failed and what worked](docs/HISTORY.md) · [USB protocol and recovery](docs/PROTOCOL.md) · [Contributor instructions](AGENTS.md)

## Download for Windows

[Download RT60 Tuner 2.2 for Windows x64](https://github.com/Howard-Starfield/Keyboard-Tunner---RT60/releases/download/v2.2.0/RT60-Tuner-2.2-Windows-x64.exe) · [Release notes, checksum and notices](https://github.com/Howard-Starfield/Keyboard-Tunner---RT60/releases/tag/v2.2.0)

The standalone executable is unsigned. It runs without a separate Python installation. Close Aurora, older Tuner windows and other configuration tools. Connect one supported keyboard. Opening the app sends USB read requests. Review the keyboard values and use **Preview** before choosing **Apply**.

## Code signing policy

We are seeking free code signing through [SignPath Foundation](https://signpath.org/). Version 2.2.0 remains unsigned. The [code signing policy](CODE_SIGNING.md) lists the maintainer, release approval process and how to verify a download. The [privacy statement](PRIVACY.md) explains the USB data and local backups. The desktop app has no telemetry or network service.

## Run from source

Use 64-bit Python 3.12 with Tk on Windows. The [Windows build workflow](https://github.com/Howard-Starfield/Keyboard-Tunner---RT60/actions/workflows/windows.yml) uses Python 3.12.10. Open PowerShell in the repository root. These commands create a local environment and run the offline checks.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -m unittest
.\.venv\Scripts\python.exe -B tuner.py --self-test
```

The self-test uses a temporary folder and a simulated keyboard. A normal launch automatically sends device-info and sensitivity **read requests**. Close older Tuner windows, Aurora and other configuration apps before launching. Connect one supported keyboard.

```powershell
.\.venv\Scripts\python.exe -B tuner.py
```

## Edit and apply

1. Check the connection and values in the window. **Read keyboard** refreshes the verified state. If asked, choose **No** to keep unsaved edits.
2. Choose **All 61**, **WASD**, or individual keys. Clicking one key when all are selected isolates it. Further clicks toggle membership. **Clear** clears the selection.
3. Move a slider or toggle Rapid Trigger. Edits stay pending as you change the selection. When values are mixed, changing a slider preserves the other fields. **Save preset** exports a uniform selection to a local file. **Load preset** stages its values.
4. Check **Preview** for the exact keys, values and transfer count. **Discard changes** restores the last read values on screen. **Apply** in the lower right includes **all pending edits**, even keys you have since deselected. Matching records are skipped. With zero changes, Apply is disabled.
5. Confirm only when ready. Keep the keyboard powered and connected. The app verifies a local backup, checks the entire table around each transfer and checks it again at the end.
6. Test typing, including unedited keys. After a completed save, disconnect and reconnect to the same USB port, then choose **Read keyboard** and check the values. Memory readback cannot measure actual switch travel.

At the exact factory table the first Apply is restricted to the tested 61-key preset. Individual edits unlock after initialization. On a keyboard already matched to that preset, there is no need to initialize it again. Version 2.2 accepts a valid 2.1 receipt. Version 2.1 cannot interpret a subsequent custom 2.2 receipt.

## If a save stops

Keep the original files in `%LOCALAPPDATA%\RT60 Tuner\Keyboard-v1`. **Backups** opens this folder. Each `before-*.json` contains the prior sensitivity table, target and device information. `progress.json` records the transaction position. Keep these files private and together.

Use the same keyboard, PC, Windows account and USB port. Choose **Read keyboard**. If the app can prove the exact prior or next step, it offers **Apply** to resume with confirmation or shows the completed result. If the app cannot identify the state, stop. Do not delete the journal, edit the backup or repeatedly resend a transfer.

The backup covers the sensitivity table only. The app does not reset, recalibrate or automatically roll back the device. Power loss during programming can still cause damage. If typing fails even with matching bytes, use another input device and seek model-specific recovery guidance. A factory reset can erase other settings.

## Build the standalone Windows app

```powershell
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --require-hashes -r requirements-windows.txt
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm "RT60 Tuner 2.2.spec"
.\windows\verify-build.ps1
```

The verifier checks the Windows version resource, runs the packaged offline self-test and writes the unsigned release candidate and checksum to `dist`. GitHub Actions uploads the executable from main and version-tag builds. Pull requests only run checks. The workflow never publishes or signs a release. This independent project contains no vendor firmware, installers or account credentials.

## License and third-party notices

RT60 Tuner's original code and documentation are available under the [MIT License](LICENSE). Copyright © 2026 Howard-Starfield.

Tuner imports `hid` from the `hidapi` Python package for USB communication. The [Cython binding](third_party/cython-hidapi/LICENSE-bsd.txt) credits Gary Bishop. The [native HIDAPI library](third_party/hidapi/LICENSE-bsd.txt) credits Alan Ott, Signal 11 Software. These BSD notices apply to those components. The Windows build includes both notices.

The [release](https://github.com/Howard-Starfield/Keyboard-Tunner---RT60/releases/tag/v2.2.0) includes readable copies of the bundled notices. Keep them with redistributed copies.

## Source map

| File | Responsibility |
| --- | --- |
| [tuner.py](tuner.py) | Selection, local edits, preview, consent, progress and recovery UI |
| [rt60.py](rt60.py) | Sparse key map, record codec, atomic PC file replacement, locks and virtual board |
| [usb_read.py](usb_read.py) | Interface and descriptor checks, bounded USB read requests, double snapshots |
| [live.py](live.py) | Changed runs, backup and journal validation, the only settings output, full readback |
| [test_apply.py](test_apply.py), [test_live.py](test_live.py) | Fake HID transfers, deduplication and recovery |
| [test_usb_read.py](test_usb_read.py), [test_simulator.py](test_simulator.py), [test_restart.py](test_restart.py), [smoke.py](smoke.py) | Read isolation, simulated storage faults, crash recovery and offline UI checks |
