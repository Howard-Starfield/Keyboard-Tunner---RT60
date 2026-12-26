# Privacy statement

RT60 Tuner is a local Windows desktop application. It does not require an account, contact a remote service, send analytics, upload backups, check for updates or send crash reports. It does not monitor typing or record keystrokes. No information is transmitted to networked systems by the app unless you explicitly direct a file operation there.

## What the application accesses

- On startup and when you choose **Read keyboard**, the application enumerates matching USB HID interfaces and reads the supported keyboard's device information and sensitivity table. It uses the report descriptor, firmware and mode fields to check compatibility.
- The save logic combines the HID path, serial number if present and device information into a local SHA-256 identifier. This helps bind recovery to the same keyboard. A hash can still link related records. Treat backups as private.
- Edits and previews are local. **Apply** requires confirmation before the application sends settings to the keyboard. The app saves the current table, target table and device information to support verification and recovery.

## Files and retention

| Location | Contents |
| --- | --- |
| `%LOCALAPPDATA%\RT60 Tuner\Keyboard-v1` | Backup files, device information, hashed device reference, progress journal and session lock |
| `%LOCALAPPDATA%\RT60 Tuner\Simulator-v2` | Session lock and any simulation state from earlier versions |
| Location you choose for a preset | Keyboard model, selected key names and travel settings |

Local files remain until you remove them. They are not encrypted by Tuner. Use Windows account and storage protections appropriate for your PC. Choosing a network drive or synchronized folder for a preset can share it through your storage provider. The app does not manage that provider.

After closing Tuner, you can remove saved presets and application files yourself. **Keep the journal and matching backups while using a custom profile or recovering a save.** Deleting them may prevent the app from recognizing the current keyboard state. Deleting PC files does not reset onboard memory.

## Downloads, signing and support

[GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) hosts the repository, downloads, build runs and public issues. The proposed [SignPath](https://signpath.io/privacy-policy) signing process concerns the project's build artifacts and maintainer accounts. An installed copy of Tuner does not connect to either service. Windows may perform its own security or certificate checks under your system settings.

For questions, contact [Howard-Starfield](https://github.com/Howard-Starfield) through the [project](https://github.com/Howard-Starfield/Keyboard-Tunner---RT60). Public issues are visible to others. Remove serial numbers, USB paths, account names, local paths and device-specific files before sharing a report. Do not attach raw backups, journals or USB captures.
