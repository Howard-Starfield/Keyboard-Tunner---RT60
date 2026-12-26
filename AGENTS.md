# Working on RT60 Tuner

Start with [the support list](docs/SUPPORT.md), [the incident history](docs/HISTORY.md) and [the current protocol](docs/PROTOCOL.md). This is a hardware configuration tool. A successful transfer can leave keys unusable. Protect the user's current working state.

## Boundaries for agents and contributors

- Work offline by default. Use the unit tests and `tuner.py --self-test`. Starting the normal app sends USB queries. A read needs an output report, so a request for no traffic excludes reads as well.
- Get explicit permission for the specific device and settings before a physical write. A request to implement, build, simulate, document or publish a feature gives no permission to exercise it on hardware. Keep the app's preview and default-No confirmation. Never add automatic settings writes at startup or on reconnect.
- Keep the read allowlist in `usb_read.py` separate from the sole settings output in `live.py`. No arbitrary command console, unsupported opcode probing, blind retries, automatic reset, calibration, firmware updates or guessed activation commands.
- Keep captures, serial numbers, device paths, machine identifiers, backups, receipts, vendor programs and firmware outside Git. Use synthetic examples and anonymous aggregate results. Verify the staged file list before publishing.
- Do not change the tested device gates to make one failing test pass. If a user reports missing keys, stop writes, preserve evidence and distinguish typing behavior from table readback.

## Adding a keyboard or firmware revision

Update [docs/SUPPORT.md](docs/SUPPORT.md) in the same change. Each row identifies one model, hardware or layout variant, firmware and transport. Keep read, write, reconnect and physical-key evidence separate. Record unsupported and unknown fields explicitly.

1. **Identify the variant.** Record VID/PID, product string, interface number, usage page and usage, report descriptor, report size and ID, firmware bytes, precision, profile and any axis or layout selector. Reject ambiguous matches. Shared VID/PID, marketing names and similar firmware families are insufficient.
2. **Start with a read-only implementation.** Give the variant its own matcher and known read headers. Test missing, duplicate and wrong interfaces, wrong descriptor or firmware, stale replies, bad offsets and inconsistent full reads. A new variant stays read-only until its write behavior is separately supported.
3. **Prove the table layout.** Establish slot map, record width, endianness, units, bounds, flags, switch and reserved bytes, factory representation and any profile activation behavior. Explain how the client or device observations establish each field. Verify every key maps once. Never infer writable records from plausible values, transplant the RT60 zero table or equate a UI switch index with a firmware ID.
4. **Isolate the implementation.** For a second model, select the matching profile before parsing or planning. Keep the model's codec, read and write shapes, fixture builders, backup namespace and transaction version together. Reject cross-model presets and recovery files. Preserve 2.1 receipts and 2.2 custom plans or provide an explicit tested migration. Never reinterpret an old journal using a new map.
5. **Prove every transfer offline.** Test one changed key at every position, all keys, disjoint keys, unchanged input, reserved data, malformed records and boundary splits. Compare exact wire bytes against independently specified examples. Make Preview and Apply use the same planner. Show that unrelated bytes never change. Verify that an identical second Apply sends no settings.
6. **Prove interrupted recovery.** Persist and validate the backup before output. Record the pending step before sending it. Revalidate device identity, active mode and the full expected state. Test disconnects before and after every group, bad or missing replies, storage unchanged despite acknowledgment, unanticipated edits, partial erasure, corrupt or missing files, disk failure, duplicate clients and a stale confirmation. Only credit an exact successor. Require confirmation to continue an exact predecessor. Stop on anything else.
7. **Record the limits of the evidence.** For a separately authorized physical trial, arrange spare input and a verified recovery route first. Record the baseline, precise requested values, completed groups, untouched regions, fresh-handle readback, reconnect readback and which edited and unedited keys were physically tested. Record trigger measurements separately. Never label a model as hardware-verified from a simulator or a different board.

## Checks before submission

Run from the repository root with the environment in [README.md](README.md).

```powershell
.\.venv\Scripts\python.exe -B -m unittest
.\.venv\Scripts\python.exe -B tuner.py --self-test
git diff --check
git diff --cached --check
git diff --cached --name-only
```

For UI, USB dependency or packaging changes, also build and run the packaged offline self-test in the README. Report the checks that actually ran, anything untested and whether a physical keyboard was accessed. Include regressions for new failure modes and update the history if a finding overturns an older assumption.

## Release integrity

Follow the [code signing policy](CODE_SIGNING.md). Review changes to the workflow, PyInstaller spec, pinned dependencies, version resource and verifier together. Keep the Windows wheel hashes in `requirements-windows.txt` in sync with the direct requirements. For each version bump, update both Windows version fields, filenames, expected metadata and matching tag. Keep untrusted builds isolated from signing. Never commit credentials or mark a release signed until its final signature and timestamp are verified. Update the [privacy statement](PRIVACY.md) when data access, storage or networking changes.
