# Keyboard support list

This is a list of exact configurations. An entry applies only to the listed operation. See the [test history](HISTORY.md) for the difference between seeing stored bytes and confirming key behavior.

| Model and transport | Layout and firmware | Operation | Evidence | Availability |
| --- | --- | --- | --- | --- |
| Lenovo GK10 RT60, wired USB, `38A6:2759` | 61 keys, Graywood reported, 1.02 | Device info and sensitivity read | Two identical reads on the physical board, repeated after reconnect | Enabled |
| Same RT60 | Same variant | Factory to 2.00 mm with Rapid Trigger press and release both 0.25 mm | 12 groups verified on one physical board using 2.1. All 61 records persisted after reconnect. W, E, A, Space and Enter worked. | Enabled as the only first save |
| Same RT60 | Same variant | Custom edits, changed runs and skipping duplicates in 2.2 | Offline tests and related-firmware simulations. No physical partial-save trial in this record. | Experimental after initialization |
| Same RT60 | Same variant | Resume after interruption | Fault injection and simulated recovery only | Experimental with matching files |
| Other firmware, layouts, transports and keyboards | Unknown | Any settings write | Unverified | Unsupported |

**Connection gates.** Windows x64, `GK10RT60` product string, interface 2, usage page `0xFF68`, usage `0x61`, exact report descriptor, firmware bytes `02 01`, profile 0, axis information 0, precision 0 and legacy flag 0. Numeric switch ID, internal controller, flash geometry, physical actuation accuracy and mechanical Rapid Trigger distances are unconfirmed.

Mini60 HE Max 1.52 and 1.56 and F75 HE 1.03 and 1.05 were comparison firmware builds. None is supported by this app. The app does not configure lighting, macros, key assignments, calibration or firmware updates.

## Adding a row

Follow the [contributor checklist](../AGENTS.md). Use separate rows for read-only support, specific writes and recovery where evidence differs. Link a sanitized test report and a reproducible fixture or test. Include any failed attempts that restrict the supported state.

| Field | What to record |
| --- | --- |
| Identity | Model, switch or layout revision, transport, VID/PID, interface and report contract |
| Scope | Tested firmware and mode fields, permitted starting state, exact operation and limits |
| Offline evidence | Tests and known bytes, including refusal and recovery cases |
| Physical evidence | Tested version, authorized settings, unused regions, fresh reads, reconnect, keys tried and measured travel if available |
| Availability | Unsupported, read-only, experimental or enabled for the stated operation |
| Unknowns | Missing evidence, conflicting observations and conditions that block use |
