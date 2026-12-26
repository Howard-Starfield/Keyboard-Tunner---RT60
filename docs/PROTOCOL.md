# GK10 RT60 1.02 protocol and recovery

These are implementation notes for the [tested variant](SUPPORT.md). They describe the limited reports used by Tuner. They are not a general-purpose specification for other keyboards.

## Read contract

[usb_read.py](../usb_read.py) binds exactly one matching vendor interface and checks its full report descriptor before sending any query. The device uses a 64-byte report. The Windows HID output buffer starts with a separate zero report ID, making 65 bytes total. The 64-byte reply begins with the response marker.

| Header byte | Meaning |
| --- | --- |
| 0 | `AA` request or `55` reply |
| 1 | `10` device info, `17` sensitivity read or `27` sensitivity update, all hexadecimal |
| 2 | Payload length in bytes, at most 56 |
| 3–4 | Little-endian byte offset within the table |
| 5 | Zero |
| 6 | Final part marker on the last table read or last planned update |
| 7 | Zero |

The reader permits only fixed headers and zero query data. It checks length and the echoed header. Each snapshot consists of one device-info request and 19 table reads, comprising 18 chunks of 56 bytes and one of 16. Two snapshots must match in full, including device info.

Device-info offsets count from the payload after the eight-byte header. Bytes 4–7 identify the USB model, 8–9 the firmware, 19 the profile, 20–21 the axis metadata, 29 the precision selector and 30 the frame mode. See [the gates](SUPPORT.md) for accepted values. The save path additionally binds the Windows device path, serial number if present and full device info to the local receipt. The path may change if the keyboard moves ports. Identical serial-less devices can be difficult to distinguish.

## Records and positions

[rt60.py](../rt60.py) defines the map in `ROWS` and `SLOTS`. There are 128 eight-byte slots, or 1,024 bytes in total. The key order in the UI is not the storage order.

| Field offset | Width | Interpretation in the tested mode |
| --- | ---: | --- |
| 0 | 1 | Raw switch byte, retained at zero |
| 1 | 1 | Flags, retained at zero |
| 2 | 2 | Actuation in hundredths of a millimeter |
| 4 | 2 | Rapid Trigger press distance in the same units |
| 6 | 2 | Rapid Trigger release distance in the same units |

The record layout is little-endian `<BBHHH`. All 61 mapped records of the verified preset are `00 00 C8 00 19 00 19 00`. The remaining 67 are zero. The editor accepts actuation counts 10–340. Both Rapid Trigger values must be zero for off or each in 1–340 for on. A fully zero factory image is a special case. The virtual board's 1.50 mm fallback is a simulation default. Physical factory travel was never established.

| Reproducible table | SHA-256 |
| --- | --- |
| 1,024 zero bytes | `5f70bf18a086007016e948b04aed3b82103a36bea41755b6cddfaf10ace3c6ef` |
| 61 keys at 200, 25, 25 counts | `a4774415032817b9e54c91b9977c48af425975f4fb6649678bf2095ce0405b1c` |

Reconstruct both tables without opening a device by running this Python from the repository root.

```python
from hashlib import sha256
from rt60 import FACTORY, KEYS, encode
from live import DIGEST, plan

target = encode(dict.fromkeys(KEYS, (200, 25, 25)))
groups, images = plan(FACTORY, target)
assert len(groups) == 12 and images[-1] == target
assert sha256(target).hexdigest() == DIGEST
print(sha256(FACTORY).hexdigest(), DIGEST)
```

## Transfer planning

The full plan uses the following inclusive slot ranges, in order.

```text
0     17–22  23–28  32–37  38–44  48–53
54–60 64–69  70–76  80–83  84–87  92
```

[live.plan](../live.py) validates the complete starting and target images before extracting changed runs within each boundary. It never bridges an unchanged slot. W is slot 34, so a W-only edit occupies eight bytes starting at offset 272. A, S and D occupy slots 49–51. WASD can therefore use two updates. Editing A and D alone uses two separate updates, leaving S out. Some sparse changes can require more than twelve runs. Every run has at most seven records.

The planner returns each expected intermediate table. The preview and writer use this same plan. A new first save accepts only the exact factory table and the verified preset. Without a journal an already matching preset is also recognized. Other custom profiles require a matching backup and journal. The live editor rejects unknown switch bytes, flags, unmapped data, invalid travel or an unrecognized starting image.

## Save state machine

1. Review two matching reads. Show the change summary, request confirmation and recheck on a fresh handle. A changed device or unexpected table stops the operation.
2. Create and verify an original-table backup on the PC. Store a journal binding the plan, device reference, backup filename, completed count and pending flag. The file helper writes a temporary file, flushes and synchronizes it, then replaces the destination. A checksum detects accidental changes. It provides no authentication against deliberate file modification.
3. Before each group, validate the files and check two full reads against the expected predecessor. Persist and verify `pending=true` before sending the group. The transfer takes its data from the validated target.
4. A malformed reply stops the transfer. A missing reply is ambiguous. Even with a matching reply, use two complete reads to decide what happened. If the exact successor is present, advance once. If the predecessor remains, stop without resending. If neither matches, stop and preserve evidence.
5. Require two further matching full reads at the final target before recording normal completion. Checkpoint each verified step. A reconnect check is a separate observation.

A read after an interruption can reconcile a pending group by crediting an exact successor without another settings write. An exact predecessor permits a confirmed resume. A checkpoint mismatch, unreadable backup, unrecognized identity or divergent table blocks recovery. Flash changes are not atomic. The device could lose power partway through an internal page operation. A PC journal cannot recover arbitrary erased data.

## What the tests cover

- [USB reader](../test_usb_read.py) checks the permitted queries, descriptor and identity gates, reply shape and read stability.
- [Live transport](../test_live.py) uses a synthetic board to check exact reports, backup ordering, all 24 before/after interruption points for the full plan, missing replies, faults and recovery refusal.
- [Apply tests](../test_apply.py) cover the 2.1 receipt, every single-key location, WASD and disjoint changes, repeated edits, invalid targets and interrupted partial saves.
- [Simulator](../test_simulator.py) and [restart tests](../test_restart.py) exercise local storage faults and abrupt process exit. The [offline window check](../smoke.py) replaces device operations with test doubles.

The [history](HISTORY.md) separately documents the physical trial and external comparisons. Successful table verification does not prove key scanning, calibrated travel, power-loss tolerance or another model's compatibility.
