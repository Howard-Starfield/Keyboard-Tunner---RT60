"""GK10 RT60 monitoring. The only public hardware operation is inspect_usb().

No caller-provided opcode, data, offset or transport from the simulator.
The board requires a HID output request for each read. All request payloads
are zero and every header is from a fixed, validated set.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import struct

from rt60 import FACTORY, SLOT

_DESC = bytes.fromhex('0668ff0961a1010962150026ff007508954081020963150026ff00750895409102c0')
_INFO = bytes.fromhex('aa10380000000000')
_TABLE = tuple(struct.pack('<BBBHBBB', 0xaa, 0x17, min(56, 1024-i),
                           i, 0, int(i == 1008), 0) for i in range(0, 1024, 56))
_RESET_HASH = '5f70bf18a086007016e948b04aed3b82103a36bea41755b6cddfaf10ace3c6ef'


class ReadError(ValueError):
    pass


def _check(ok, message):
    if not ok:
        raise ReadError(message)


def _request(handle, header):
    _check(header == _INFO or header in _TABLE, 'Unsupported query.')
    frame = b'\0' + header + bytes(56)
    _check(len(frame) == 65 and frame[1] == 0xaa and frame[2] in (0x10, 0x17)
           and not any(frame[9:]), 'Invalid query frame.')
    # Windows HID report zero. This transmits a GET request only.
    _check(handle.write(frame) == 65, 'Read request failed. No comparison made.')
    reply = bytes(handle.read(64, 750))
    _check(len(reply) == 64 and reply[:8] == b'\x55' + header[1:],
           'Unexpected, incomplete or missing reply. Close other keyboard tools and check again.')
    return reply[8:8+header[2]]


def _snapshot(handle):
    info = _request(handle, _INFO)
    _check(info[4:8] == bytes.fromhex('a6385927'), 'Device information does not match GK10 RT60.')
    _check(info[8:10] == b'\x02\x01' and info[29:31] == b'\0\0',
           'Firmware or precision differs from the recorded RT60 1.02. Comparison blocked.')
    image = b''.join(_request(handle, header) for header in _TABLE)
    _check(len(image) == 1024, 'Incomplete sensitivity memory.')
    return info, image


@dataclass(frozen=True)
class Comparison:
    time: str
    info: bytes
    image: bytes

    @property
    def changed_slots(self):
        return tuple(i for i in range(128)
                     if self.image[8*i:8*i+8] != FACTORY[8*i:8*i+8])

    @property
    def changed_keys(self):
        changed = set(self.changed_slots)
        return tuple(k for k,s in SLOT.items() if s in changed)

    def summary(self):
        keys = self.changed_keys
        slots = self.changed_slots
        return {'checked_at': self.time, 'device': 'GK10 RT60', 'usb_id': '38A6:2759',
                'firmware': '1.02', 'precision': self.info[29], 'profile': self.info[19],
                'axis_info': int.from_bytes(self.info[20:22], 'little'),
                'identical_full_reads': 2, 'table_bytes': len(self.image),
                'matches_factory_table': self.image == FACTORY,
                'different_bytes': sum(a != b for a,b in zip(self.image, FACTORY)),
                'mapped_keys_matching': 61-len(keys),
                'unmapped_slots_matching': 67-(len(slots)-len(keys)),
                'changed_keys': list(keys), 'changed_slots': list(slots),
                'factory_sha256': _RESET_HASH, 'observed_sha256': sha256(self.image).hexdigest()}


@contextmanager
def connected(driver):
    _check(len(FACTORY) == 1024 and sha256(FACTORY).hexdigest() == _RESET_HASH,
           'Factory reference check failed.')
    matches = [d for d in driver.enumerate(0x38a6, 0x2759)
               if (d.get('vendor_id'), d.get('product_id'), d.get('usage_page'), d.get('usage'),
                   d.get('interface_number'), d.get('product_string')) ==
               (0x38a6, 0x2759, 0xff68, 97, 2, 'GK10RT60')]
    _check(len(matches) == 1, 'Connect exactly one GK10 RT60 with its vendor interface available.')
    handle = driver.device()
    try:
        handle.open_path(matches[0]['path'])
        _check(bytes(handle.get_report_descriptor()) == _DESC, 'Unexpected report descriptor. Query blocked.')
        yield handle, matches[0]
    finally:
        handle.close()


def stable(handle):
    first = _snapshot(handle)
    second = _snapshot(handle)
    _check(first == second, 'The two reads differ. No reliable comparison is available.')
    return second


def _inspect(driver):
    with connected(driver) as (handle, _):
        return Comparison(datetime.now().astimezone().isoformat(timespec='seconds'), *stable(handle))


def inspect_usb():
    import hid
    return _inspect(hid)
