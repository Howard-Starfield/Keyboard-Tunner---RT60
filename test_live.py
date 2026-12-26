"""All transport tests use an in-memory keyboard. No hid module."""
from pathlib import Path
import json
import struct
import tempfile
import unittest
from unittest.mock import patch

import live
from test_usb_read import Fake
from rt60 import Blocked, load, store, exclusive

# Independent bytes and offsets, checked against the previous offline run.
PLAN = [(0,8),(136,48),(184,48),(256,48),(304,56),(384,48),
        (432,56),(512,48),(560,56),(640,32),(672,32),(736,8)]


class Board(Fake):
    def __init__(self):
        super().__init__()
        self.raw=bytearray(1024)
        self.groups=[]
        self.fault=None
        self.at=0
        self.started=0
        self.on_send=None

    def write(self, frame):
        assert len(frame)==65 and frame[:2]==b'\x00\xaa'
        cmd,n,off,res,end,pad=struct.unpack('<BBHBBB',frame[2:9])
        assert res==pad==0
        self.sent.append(frame)
        if cmd==0x27:
            if hasattr(self,'expected'):
                i=self.expected.index((off,n))
                assert end==int(i==len(self.expected)-1)
                assert frame[9:]==self.goal[off:off+n].ljust(56,b'\0')
            else:
                i=PLAN.index((off,n))
                assert end==int(i==11)
                assert frame[9:]==(bytes.fromhex('0000c80019001900')*(n//8)).ljust(56,b'\0')
            if self.on_send:self.on_send(i)
            self.groups.append(i)
            self.reply=b'\x55'+frame[2:]
            fault=self.fault if i==self.at else None
            if fault=='before':raise OSError('disconnected')
            if fault=='short':return 64
            if fault!='ignored':self.raw[off:off+n]=frame[9:9+n]
            if fault=='lost':self.reply=b''
            if fault=='after':raise OSError('disconnected')
            if fault=='erased':self.raw[:512]=b'\xff'*512
            if fault=='wrong_ack':self.reply=b'\x55\x27'+bytes(62)
            if fault=='changed':self.info=self.info[:19]+b'\x01'+self.info[20:]
            if fault=='other':self.raw[1010]=1
        else:
            assert not any(frame[9:])
            if cmd==0x10:
                assert (off,n,end)==(0,56,0)
                self.started+=1
                data=self.info
            else:
                assert cmd==0x17 and off in range(0,1024,56)
                assert n==min(1024-off,56) and end==int(off==1008)
                data=bytes(self.raw[off:off+n])
                if self.fault=='unstable' and self.groups and self.started%2 and off==0:
                    data=bytes(n)
            self.reply=(b'\x55'+frame[2:9]+data).ljust(64,b'\0')
        return 65


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.board=Board()
        delay=patch.object(live.time,'sleep')
        delay.start()
        self.addCleanup(delay.stop)

    def run_save(self,approval=None,progress=None):
        return live._run(self.root,self.board,approval,progress)

    def test_complete(self):
        approval=self.run_save()
        self.assertEqual(self.board.groups,[])
        self.assertFalse(list(self.root.glob('*.json')))
        def verify(i):
            rec=load(self.root/'progress.json')
            self.assertTrue(rec['pending'])
            self.assertEqual(rec['done'],i)
            self.assertEqual(load(self.root/rec['backup'])['original'],'00'*1024)
        self.board.on_send=verify
        self.board.fault='lost'
        steps=[]
        result=self.run_save(approval,steps.append)
        self.assertTrue(result.complete)
        self.assertEqual(self.board.started,54)
        self.assertEqual(self.board.groups,list(range(12)))
        self.assertEqual(steps,list(range(1,13)))
        self.assertEqual(self.board.raw,live.TARGET)
        self.assertTrue(self.run_save().complete)
        self.assertTrue(self.run_save(approval).complete)
        self.assertEqual(len(self.board.groups),12)
        self.board.raw[:]=bytes(1024)
        self.assertTrue(self.run_save(self.run_save()).complete)
        self.assertEqual(len(list(self.root.glob('before-*.json'))),2)

    def test_first_save_refusals(self):
        approved=self.run_save()
        for b in (1,7,11):
            self.board.raw[:]=live.IMAGES[b]
            with self.assertRaises(Blocked):self.run_save(approved)
        self.board.raw[:]=bytes(1024)
        for i in (19,20,21,40):
            self.board.info=self.board.info[:i]+b'\x01'+self.board.info[i+1:]
            with self.assertRaises(Blocked):self.run_save(approved)
            self.board.info=Board().info
        self.board.devices[0]['serial_number']='other'
        with self.assertRaises(Blocked):self.run_save(approved)
        with exclusive(self.root):
            with self.assertRaises(Blocked):self.run_save(approved)
        self.assertFalse(self.board.groups)

    def test_io_failure(self):
        with patch.object(live,'store',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):self.run_save(self.run_save())
        self.assertFalse(self.board.groups)

    def test_every_interruption(self):
        for fault in ('after','before'):
            for i in range(12):
                with self.subTest(fault=fault,i=i):
                    self.root=Path(self.tmp.name)/(fault+str(i))
                    self.board=Board()
                    self.board.fault=fault
                    self.board.at=i
                    with self.assertRaises(OSError):self.run_save(self.run_save())
                    self.board.fault=None
                    r=self.run_save()
                    self.assertEqual(r.done,i+int(fault=='after'))
                    self.assertEqual(len(self.board.groups),i+1)
                    if not r.complete:self.assertTrue(self.run_save(r).complete)
                    expected=list(range(12))
                    if fault=='before':expected.insert(i,i)
                    self.assertEqual(self.board.groups,expected)

    def test_stop_faults(self):
        for f in ('ignored','erased','wrong_ack','unstable','short','other','changed'):
            with self.subTest(f=f):
                self.root=Path(self.tmp.name)/f
                self.board=Board()
                self.board.fault=f
                with self.assertRaises(ValueError):self.run_save(self.run_save())
                self.assertEqual(self.board.groups,[0])
                self.assertTrue(load(self.root/'progress.json')['pending'])
                self.board.fault=None
                if f in ('erased','other','changed'):
                    with self.assertRaises(Blocked):self.run_save()
                else:self.assertEqual(self.run_save().done,int(f in ('wrong_ack','unstable')))
                self.assertEqual(self.board.groups,[0])

    def test_recovery_requires_valid_files(self):
        for f in ('backup','journal','wrong_device','wrong_progress','missing','no_journal'):
            self.root=Path(self.tmp.name)/f
            self.board=Board()
            self.board.fault='after'
            self.board.at=5
            with self.assertRaises(OSError):self.run_save(self.run_save())
            path=self.root/'progress.json'
            doc=load(path)
            backup=self.root/doc['backup']
            if f=='backup':backup.write_bytes(b'{}')
            if f=='journal':path.write_bytes(b'garbage')
            if f=='wrong_device':self.board.devices[0]['serial_number']='different'
            if f=='wrong_progress':store(path,dict(doc,done=4))
            if f=='missing':backup.unlink()
            if f=='no_journal':path.unlink()
            with self.assertRaises(Blocked):self.run_save()
            self.assertEqual(len(self.board.groups),6)


if __name__=='__main__':unittest.main()
