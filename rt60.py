"""RT60 Tuner 2.0. File-backed simulation only. No device drivers."""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import os
import struct
import tempfile
import uuid


ROWS = ['Esc 1 2 3 4 5 6 7 8 9 0 - = Back', 'Tab Q W E R T Y U I O P [ ] BS',
        'Caps A S D F G H J K L ; Quote Enter', 'Shift Z X C V B N M , . / RShift',
        'Ctrl Win Alt Space RAlt Fn RWin RCtrl']
KEYS = ' '.join(ROWS).split()
SLOTS = [0, *range(17, 29), 92, *range(32, 45), 60, *range(48, 60), 76,
         *range(64, 76), *range(80, 88)]
SLOT = dict(zip(KEYS, SLOTS, strict=True))
FACTORY = bytes(1024)
DEFAULT = (150, 0, 0)
# Balanced contiguous groups from the mapped-only optimizer. Units are slots.
GROUPS = ((0, 1), (17, 6), (23, 6), (32, 6), (38, 7), (48, 6),
          (54, 7), (64, 6), (70, 7), (80, 4), (84, 4), (92, 1))
PLAN = 'GK10RT60-sim-v2-mode0/' + hashlib.sha256(repr((SLOT, GROUPS)).encode()).hexdigest()
COUNT = len(GROUPS)
RECORD = struct.Struct('<BBHHH')


class Blocked(ValueError):
    """Unexpected input or readback. Never auto-correct storage."""


def require(condition, reason):
    if not condition:
        raise Blocked(reason)


require(len(set(SLOTS)) == len(SLOT) == 61 and COUNT == 12 and
        [s for start, n in GROUPS for s in range(start, start+n)] == sorted(SLOTS) and
        all(1 <= n <= 7 and start // 64 == (start+n-1) // 64 for start, n in GROUPS),
        'Invalid group map.')


def travel(value):
    require(type(value) in (tuple, list) and len(value) == 3 and
            all(type(x) is int for x in value), 'Invalid travel fields.')
    a, p, r = value
    require(10 <= a <= 340 and ((p == r == 0) or (1 <= p <= 340 and 1 <= r <= 340)),
            'Invalid first press or Rapid Trigger distances.')
    return a, p, r


def encode(settings):
    require(set(settings) == set(KEYS), 'A complete 61-key draft is required.')
    raw = bytearray(FACTORY)
    for key, slot in SLOT.items():
        RECORD.pack_into(raw, slot * 8, 0, 0, *travel(settings[key]))
    return bytes(raw)


def decode(raw):
    if raw == FACTORY:
        return dict.fromkeys(KEYS, DEFAULT)
    require(len(raw) == 1024, 'Incomplete profile.')
    settings = {k: RECORD.unpack_from(raw, 8*s)[2:] for k, s in SLOT.items()}
    require(encode(settings) == raw, 'Unrecognized switch, flag or unused slot.')
    return settings


def preset(doc):
    require(isinstance(doc, dict) and doc.get('model') == 'GK10RT60', 'Wrong model.')
    keys = doc.get('keys')
    require(type(keys) is list and keys and all(type(k) is str and k in SLOT for k in keys)
            and len(set(keys)) == len(keys), 'Invalid key selection.')
    return keys, travel(doc.get('travel'))


def checkpoint(before, target, completed):
    """Predicted full table after exactly this prefix of the fixed plan."""
    result = bytearray(before)
    for start, count in GROUPS[:completed]:
        part = slice(start*8, (start+count)*8)
        result[part] = target[part]
    return bytes(result)


def pack(doc):
    return json.dumps(doc, sort_keys=True, separators=(',', ':')).encode()


def store(path, doc):
    """Flush the new file before replacing the previous version in place."""
    data = pack({'data': doc, 'sha256': hashlib.sha256(pack(doc)).hexdigest()})
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.pending-')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def load(path):
    try:
        require(path.stat().st_size <= 16000, 'Simulation file too large.')
        obj = json.loads(path.read_bytes())
        data = obj['data']
        require(isinstance(data, dict) and hashlib.sha256(pack(data)).hexdigest() == obj['sha256'],
                'Simulation checksum mismatch.')
        return data
    except (KeyError, TypeError, ValueError, RecursionError, OSError) as exc:
        raise Blocked(f'Cannot verify {path.name}. Reset the simulation to discard it.') from exc


@contextmanager
def exclusive(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder/'session.lock').open('a+b') as f:
        f.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise Blocked('Another Tuner session is active. Close it before continuing.') from exc
        yield


class VirtualBoard:
    def __init__(self, path):
        self.path = path
        self.writes = []
        self.reads = 0

    def initialize(self, identity):
        store(self.path, dict(identity=identity, image=FACTORY.hex()))

    def read(self, identity):
        doc = load(self.path)
        require(doc.get('identity') == identity, 'Virtual keyboard changed.')
        raw = doc.get('image')
        require(type(raw) is str and len(raw) == 2048, 'Invalid virtual memory size.')
        block = bytes.fromhex(raw)
        require(len(block) == 1024, 'Incomplete virtual memory.')
        self.reads += 1
        return block

    def update(self, identity, prior, group, data, fault):
        start, n = GROUPS[group]
        require(len(data) == 8*n and self.read(identity) == prior, 'State changed before save.')
        self.writes.append(group)
        if fault == 'ignored':
            return True
        image = bytearray(prior)
        if fault == 'erased':
            pos = (start//64)*512
            image[pos:pos+512] = b'\xff'*512
        else:
            image[start*8:(start+n)*8] = data
        store(self.path, dict(identity=identity, image=image.hex()))
        if fault == 'pause':
            raise InterruptedError('Paused after the simulated write, before verification.')
        return fault != 'lost'


class Session:
    """An idle receipt is also the trusted baseline for the next simulation."""
    def __init__(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder/'checkpoint.json'
        self.board = VirtualBoard(folder/'virtual-board.json')
        self.doc = None
        if not self.path.exists() and not self.board.path.exists():
            self.reset()

    def reset(self):
        identity = uuid.uuid4().hex
        self.board.initialize(identity)
        self._record(dict(identity=identity, plan=PLAN, baseline=FACTORY.hex(),
                          target=FACTORY.hex(), done=COUNT, pending=False))

    def _record(self, doc):
        store(self.path, doc)
        self.doc = doc

    def _validate(self, doc):
        require(doc.get('plan') == PLAN and type(doc.get('identity')) is str and
                len(doc['identity']) == 32, 'Checkpoint belongs to a different plan.')
        require(type(doc.get('done')) is int and 0 <= doc['done'] <= COUNT and
                type(doc.get('pending')) is bool, 'Invalid checkpoint position.')
        for field in ('baseline', 'target'):
            require(type(doc.get(field)) is str and len(doc[field]) == 2048,
                    'Invalid checkpoint image.')
            decode(bytes.fromhex(doc[field]))
        if doc['done'] == COUNT:
            require(not doc['pending'] and doc['baseline'] == doc['target'], 'Invalid receipt.')
        else:
            require(doc['target'] != FACTORY.hex() and doc['baseline'] != doc['target'],
                    'Invalid pending profile.')

    def _stable(self):
        first = self.board.read(self.doc['identity'])
        second = self.board.read(self.doc['identity'])
        require(first == second, 'The two full readbacks disagree. Save stopped.')
        return second

    @property
    def active(self):
        return self.doc['done'] < COUNT

    @property
    def goal(self):
        return bytes.fromhex(self.doc['target'])

    def expected(self, done):
        return checkpoint(bytes.fromhex(self.doc['baseline']), self.goal, done)

    def _credit(self):
        done = self.doc['done'] + 1
        updated = dict(self.doc, done=done, pending=False)
        if done == COUNT:
            require(self._stable() == self.goal, 'Final readback failed.')
            updated['baseline'] = updated['target']
        self._record(updated)

    def inspect(self):
        previous = self.doc
        doc = load(self.path)
        self._validate(doc)
        require(previous is None or previous == doc, 'Checkpoint changed outside this session.')
        self.doc = doc
        actual = self._stable()
        done = doc['done']
        if self.active and doc['pending'] and actual == self.expected(done+1):
            self._credit()
            return 'Recovered a completed group from two full readbacks.'
        require(actual == self.expected(done), 'Unexpected memory. Recovery stopped to preserve evidence.')
        if self.active:
            return 'Interrupted save found. The last checkpoint matches virtual memory.'
        return 'Factory simulation ready.' if actual == FACTORY else 'Saved simulation verified.'

    def start(self, settings):
        self.inspect()
        require(not self.active, 'Resume the current save first.')
        target = encode(settings)
        if target == self.goal:
            return False
        self._record(dict(self.doc, target=target.hex(), done=0, pending=False))
        return True

    def step(self, fault=None):
        """Advance one group. No recursive or timed retry on any failure."""
        require(self.active, 'No active save.')
        require(fault in (None,'before','lost','ignored','erased','pause'), 'Unknown simulation.')
        i = self.doc['done']
        require(load(self.path) == self.doc, 'Checkpoint changed.')
        old, new = self.expected(i), self.expected(i+1)
        require(self._stable() == old, 'Memory changed. Reopen to check recovery.')
        if old == new:
            self._credit()
            return 'Already matched. Skipped without writing.'
        self._record(dict(self.doc, pending=True))
        if fault == 'before':
            raise InterruptedError('Paused before the simulated write.')
        start, n = GROUPS[i]
        reply = self.board.update(self.doc['identity'], old, i, new[start*8:(start+n)*8], fault)
        actual = self._stable()
        if actual == old:
            raise InterruptedError('Storage stayed unchanged. No automatic retry.')
        require(actual == new, 'Unexpected memory after save. Automatic recovery blocked.')
        self._credit()
        return 'Verified by two full readbacks.' if reply else 'Reply lost. Two full readbacks verified the group.'
