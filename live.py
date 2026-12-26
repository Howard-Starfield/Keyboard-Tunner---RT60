"""Verified GK10 RT60 edits with per-transaction backup and replay detection."""
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from hashlib import sha256
import os
import re
import struct
import time
import uuid

from rt60 import (Blocked, COUNT, FACTORY, GROUPS, KEYS, checkpoint, encode,
                  exclusive, load, pack, require, store, decode)
from usb_read import connected, stable

VALUES = (200, 25, 25)
TARGET = encode(dict.fromkeys(KEYS, VALUES))
DIGEST = 'a4774415032817b9e54c91b9977c48af425975f4fb6649678bf2095ce0405b1c'
require(sha256(TARGET).hexdigest() == DIGEST and FACTORY == bytes(1024),
        'Live preset integrity check failed.')
PLAN = 'rt60-live-v1/' + sha256(pack([DIGEST, GROUPS])).hexdigest()
IMAGES = tuple(checkpoint(FACTORY, TARGET, i) for i in range(COUNT+1))
require(len(set(IMAGES)) == COUNT+1 and IMAGES[-1] == TARGET, 'Invalid live schedule.')


def plan(before, target):
    """Return changed runs within the 12 tested group boundaries."""
    require(type(before) is bytes and type(target) is bytes and target != FACTORY,
            'A complete, nonzero target is required.')
    decode(before)
    decode(target)
    require(before != FACTORY or target == TARGET, 'Initialize factory memory with the verified 2.00 mm preset first.')
    groups=[]
    images=[before]
    for start, count in GROUPS:
        stop=start+count
        pos=start
        while pos<stop:
            if before[pos*8:pos*8+8]==target[pos*8:pos*8+8]:
                pos+=1
                continue
            first=pos
            while pos<stop and before[pos*8:pos*8+8]!=target[pos*8:pos*8+8]:
                pos+=1
            groups.append((first,pos-first))
            last=images[-1]
            images.append(last[:first*8]+target[first*8:pos*8]+last[pos*8:])
    require(images[-1]==target, 'Invalid change plan.')
    return tuple(groups),tuple(images)


@dataclass(frozen=True)
class Review:
    identity: str
    info: bytes
    done: int
    record: str | None
    pending: bool = False
    before: bytes = FACTORY
    target: bytes = TARGET

    @property
    def groups(self):
        return plan(self.before,self.target)[0]

    @property
    def format(self):
        if self.before==FACTORY and self.target==TARGET:return PLAN
        return 'rt60-live-v2/'+sha256(pack([self.before.hex(),self.target.hex(),self.groups])).hexdigest()

    @property
    def complete(self):
        return self.done == len(self.groups)


def _load(path):
    try:
        return load(path)
    except Blocked as exc:
        raise Blocked(f'Cannot validate {path.name}. Keep the live backup and checkpoint intact.') from exc


def _persist(path, doc):
    store(path, doc)
    require(_load(path) == doc, 'Cannot verify the saved PC file. Stopped.')


def _original(review):
    return dict(plan=review.format, device=review.identity, device_info=review.info.hex(),
                original=review.before.hex(), target=review.target.hex(), backup=review.record)


def _journal(review):
    return dict(plan=review.format, device=review.identity, backup=review.record,
                done=review.done, pending=review.pending)


def _validate_disk(folder, review):
    require(_load(folder/'progress.json') == _journal(review),
            'Live checkpoint changed. Check the keyboard again.')
    require(_load(folder/review.record) == _original(review),
            'The original sensitivity backup differs. Save blocked.')


def _snapshot(handle):
    info, image = stable(handle)
    require(info[19:22] == bytes(3), 'Only profile 0 and the recorded factory axis setting are supported.')
    return info, image


def _review(folder, handle, device):
    info, image = _snapshot(handle)
    identity = sha256(pack([os.fsencode(device['path']).hex(), device.get('serial_number'),
                            info.hex()])).hexdigest()
    result = Review(identity, info, 0, None)
    journal = folder/'progress.json'
    if not journal.exists():
        if image == TARGET:
            return replace(result, done=COUNT)
        require(image == FACTORY, 'Unknown starting table. A first save requires the exact factory table.')
        return result
    doc = _load(journal)
    name, done, pending = doc.get('backup'), doc.get('done'), doc.get('pending')
    require(type(name) is str and re.fullmatch(r'before-[0-9]{14}-[0-9a-f]{32}\.json', name)
            and type(done) is int and 0 <= done <= 61 and type(pending) is bool, 'Invalid live checkpoint. Recovery blocked.')
    backup = _load(folder/name)
    require(all(type(backup.get(k)) is str and len(backup[k])==2048 for k in ('original','target')),
            'Invalid backup data.')
    before,target=(bytes.fromhex(backup[k]) for k in ('original','target'))
    groups,images=plan(before,target)
    require(groups and done<=len(groups) and (done<len(groups) or not pending), 'Invalid saved position.')
    saved = replace(result, record=name, done=done, pending=pending,before=before,target=target)
    require(identity == doc.get('device'), 'Device or connection changed. Use the original keyboard and USB port.')
    _validate_disk(folder, saved)
    if saved.complete and image == FACTORY:
        # A previous finished transaction followed by a verified factory reset.
        return result
    if pending and image == images[done+1]:
        saved = replace(saved, done=done+1, pending=False)
        _persist(journal, _journal(saved))
    require(image == images[saved.done],
            'Memory differs from the recorded step. No automatic repair. Keep your backup.')
    return saved


def _begin(folder, review):
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    review = replace(review, record=f'before-{stamp}-{uuid.uuid4().hex}.json')
    backup = folder/review.record
    require(not backup.exists(), 'Backup already exists.')
    _persist(backup, _original(review))
    _persist(folder/'progress.json', _journal(review))
    _validate_disk(folder, review)
    return review


def _send_group(handle, review):
    # This is the only settings output. The entire report is constructed here.
    start, count = review.groups[review.done]
    pos, size = start*8, count*8
    data = review.target[pos:pos+size]
    require(len(data)==size and 1 <= count <= 7 and all(data[k:k+2]==bytes(2) for k in range(0,size,8)),
            'Invalid mapped group.')
    header = struct.pack('<BBBHBBB', 0xaa, 0x27, size, pos, 0, int(review.done+1 == len(review.groups)), 0)
    frame = b'\0' + header + data.ljust(56, b'\0')
    require(handle.write(frame) == 65, 'Incomplete transfer. Recheck before resuming.')
    time.sleep(0.12)
    reply = bytes(handle.read(64, 750))
    # A timeout is ambiguous. Only two matching full reads can credit the group.
    require(not reply or (len(reply) == 64 and reply[:8] == b'\x55' + header[1:]),
            'Unexpected write reply. Stopped without retry. Check again.')


def _run(folder, driver, approved=None, progress=None, target=None):
    with exclusive(folder), connected(driver) as (handle, device):
        review = _review(folder, handle, device)
        if approved is None:
            return review
        require(isinstance(approved, Review) and approved.identity==review.identity and approved.info==review.info,
                'Different keyboard or connection. Read the keyboard again.')
        if review.complete and (target is None or target==review.target):
            return review
        require(approved == review,
                'Device or memory changed since review. Recheck before saving.')
        if review.complete:
            plan(review.target,target)
            review=Review(review.identity,review.info,0,None,False,review.target,target)
        else:
            require(target is None or target==review.target,'Only the reviewed recovery target is permitted.')
        if review.record is None:
            review = _begin(folder, review)
        groups,images=plan(review.before,review.target)
        journal = folder/'progress.json'
        while not review.complete:
            i = review.done
            _validate_disk(folder, review)
            require(_snapshot(handle) == (review.info, images[i]),
                    'Memory or device information changed before a group. Stopped.')
            review = replace(review, pending=True)
            _persist(journal, _journal(review))
            _validate_disk(folder, review)
            _send_group(handle, review)
            info, actual = _snapshot(handle)
            require(info == review.info, 'Device information changed during save. Stopped.')
            require(actual != images[i], 'Group stayed unchanged. No automatic retry. Recheck before resuming.')
            require(actual == images[i+1], 'Unexpected table after a group. Stopped without automatic repair.')
            if i+1 == len(groups):
                require(_snapshot(handle) == (review.info, review.target), 'Final verification failed.')
            _validate_disk(folder, review)
            review = replace(review, done=i+1, pending=False)
            _persist(journal, _journal(review))
            if progress:
                progress(review.done)
        return review


def check(folder):
    import hid
    return _run(folder, hid)


def save(folder, approved, progress, target):
    import hid
    require(isinstance(approved, Review) and type(target) is bytes, 'A fresh review is required.')
    return _run(folder, hid, approved, progress, target)
