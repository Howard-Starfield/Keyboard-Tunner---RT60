# From 17 working keys to a verified 61-key save

The project began because the installed Aurora client asked for a Lenovo ID whenever the operator selected a feature. The goal was to adjust actuation and Rapid Trigger locally on one GK10 RT60. The resulting Windows app talks directly to the keyboard's configuration interface. It does not patch Aurora.

**The most important failure was a byte-perfect restore that left the keyboard broken.** That incident changed what counts as success here. We check the full table, verify persistence after reconnect and record a separate human typing test. Even those checks cannot tell us the physical trigger distance.

## The first prototype and the missing keys

Before the first edit, the keyboard typed normally. Its 1,024-byte sensitivity table contained 583 nonzero bytes. Only 17 of the 61 physical key records looked like conventional settings. Those 17 contained raw actuation 204 with both Rapid Trigger fields zero. The other 44 contained out-of-range values. Another 25 unmapped slots contained data.

The prototype treated the 17 plausible records as the editable keys. After editing them, the operator reported that only the keys the program had exposed still typed. A, S and D worked. Keys from the other set stopped registering. The 44 unusual records had already been present before the edit.

| Recovery attempt | Result | Consequence for the design |
| --- | --- | --- |
| Restore the original 17 records | The entire 1,024-byte table matched the pre-edit backup. The missing keys still failed. | A backup of this table alone cannot guarantee a working keyboard. |
| Reconnect and check again | Windows saw the board, but typing was still impaired. | USB enumeration and successful reads do not prove key behavior. |
| Perform a separately authorized, model-specific Lenovo factory reset | The operator reported that all keys worked again. The table now contained 1,024 zero bytes. | Keep a reset separate from ordinary settings writes. Use an exact known baseline for initialization. |

Device information and the captured general settings matched across the working original, failed restore and working reset. The captured standard mapping was zero throughout. Partial macro and dynamic-keystroke reads were also zero. We did not have paired measurements of Fn mappings, lighting or sensor calibration.

An edit may have caused the keyboard to start using data it had previously ignored. A change elsewhere in the device could also explain the symptom. **The cause remains unresolved.** We could not establish that the 44 unusual records were calibration data. Treating them as safe settings or copying the old mixed table onto another board would repeat the original mistake.

## Establishing the model and units

The physical board was reported as Graywood. The installed Lenovo provider and a dedicated GK10RT60 definition in AULA's F99MAX 1.0.5 client agreed on 61 sparse slots. The definition used decimal IDs 14502 and 10073, equivalent to USB `38A6:2759`. This gave us a key map independent of the values stored in individual slots.

An early backup retained only 16 bytes of device information. That omitted the precision field. Recovering the longer report put the precision selector at payload byte 29, with value zero. The matching client interpreted this mode as 100 counts per millimeter. Its Custom serializer reproduced the all-key test images independently.

The two clients disagreed about switch labels. AULA grouped Graywood under an explicit option 1, while Lenovo used that number for another label. A display default and a switch byte can also differ. The reset table had zero switch and flag bytes, and the ordinary Custom edit could retain them. We preserved those bytes. A numeric Graywood ID remains unverified.

A firmware search found no verified GK10 RT60 1.02 image or recorded first successful Aurora edit. The exact controller and internal flash behavior remain open questions. No firmware extraction, flashing or calibration command is needed by the finished app.

## Why twelve groups

For ordinary edits, the inspected clients both used the same sensitivity command. Lenovo's code sent individual eight-byte records. The AULA Custom path sent all 128 records. Neither supplied the exact schedule used here. We compared alternatives in simulations using related firmware handlers and modeled flash storage.

| Transfer shape for 61 keys | Reports | Data bytes | Unmapped records sent |
| --- | ---: | ---: | ---: |
| Full table | 19 | 1,024 | 67 |
| One record per key | 61 | 488 | 0 |
| Groups spanning gaps | 11 | 520 | 4 |
| **Mapped runs within the selected boundaries** | **12** | **488** | **0** |

Each report can carry up to seven complete records. Keeping them contiguous, excluding gaps and avoiding a modeled 512-byte page crossing led to twelve groups. The eleven-report variant saved one transfer at the cost of touching four unknown slots. The comparison builds showed that updates could trigger a page erase and reprogram. Fewer reports alone do not quantify the risk of a power failure. The model does not establish the RT60's flash layout.

We exercised the relevant routines from Mini60 HE Max 1.52 and 1.56 and F75 HE 1.03 and 1.05. Those experiments tested report handling, storage, restart copying and initial threshold decoding. They did not simulate the magnetic sensors. All four comparisons could complete the proposed table and resume a simulated interrupted transfer. The comparison binaries, vendor clients, traces and emulator environment are outside this repository. The included tests independently exercise the host code against synthetic devices.

## What each version established

| Version | What changed | Evidence |
| --- | --- | --- |
| 2.0 | File-backed simulation and interrupted-save recovery | A simulated save changed PC files only. This caused confusion when the operator expected the keyboard to change. |
| 2.0.1 | Isolated USB reader | Two device reads matched the reset baseline. Both the 1.50 mm RT-off and 2.00 mm RT-on profiles passed dry runs. |
| 2.1 | One confirmed physical preset with backup, per-group verification and a journal | The authorized all-key transaction below survived a USB reconnect. |
| 2.2 | One Apply button, live selection editing, preview and changed runs | Offline tests covered separate keys, WASD, mixed values, repeated applies, cancellation and recovery. The new partial-key path has no physical trial in this record. |

## The successful physical trial

The board reported firmware 1.02, profile 0, precision 0 and axis information 0. Two initial reads agreed with the reset table. The operator authorized 2.00 mm actuation on all keys with Rapid Trigger enabled at 0.25 mm press and 0.25 mm release. The app verified the PC backup before the first transfer. All twelve groups passed and the journal ended with no pending step.

| Check | Result |
| --- | --- |
| Fresh USB handle after save | Two identical full reads. All 61 mapped records matched, all 67 other slots stayed zero. |
| Disconnect and reconnect | Windows reported a new USB arrival. Two more full reads produced the same exact target. |
| Operator typing test after reconnect | W, E, A, Space and Enter worked. |
| Physical travel and dynamic trigger response | Not instrumented. A 61-key physical typing sweep was not recorded. |

The [protocol notes](PROTOCOL.md) include the two reproducible table digests. No raw device identity, USB path or private backup is needed to reproduce those bytes.

## Investigation references

The [public AULA software catalogue](https://github.com/evren-oct/vigil-watt/blob/299047fa98cc7d48cd32ef05d30d2f36a3e87516/docs/hardware/reference/aula-sources.json#L1376-L1380) helped locate the model entry. The [AULA download catalogue](https://www.aulacn.com/index/index/driverdownload.html) and [Lenovo model information](https://m.lenovo.com.cn/wiki/product-1057934.html) were used during identification. The [Mini60 HE Max research project](https://github.com/megablue/mini60he-max-reverse-engineering) provided a comparison starting point. The observations about the RT60 save above come from the local trial. These links do not establish support for any other device.
