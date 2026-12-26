"""Offline checks of the live editor using a memory-backed HID double."""
from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest
import live
from rt60 import KEYS, SLOT, decode, encode, load, store, Blocked
from test_live import Board


class ApplyTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.board=Board()
        self.board.raw[:]=live.TARGET
        self.base=live._run(self.folder,self.board)
        self.draft=decode(live.TARGET)
        wait=patch.object(live.time,'sleep')
        wait.start()
        self.addCleanup(wait.stop)

    def edit(self,expected,approved=None):
        self.board.expected=expected
        self.board.goal=encode(self.draft)
        return live._run(self.folder,self.board,approved or self.base,None,self.board.goal)

    def test_no_change(self):
        self.assertTrue(self.edit([]).complete)
        self.assertFalse(self.board.groups)
        self.assertFalse(list(self.folder.glob('*.json')))

    def test_v21_receipt_opens_without_rewriting(self):
        # Pin the shipped v1 file contract independently of live._journal().
        plan = 'rt60-live-v1/2df6b72a7a74c971abf904a1eb6f9fd8eca83e23878991b8a2d2f709dfc11629'
        name = 'before-20000101000000-' + '0'*32 + '.json'
        common = dict(plan=plan, device=self.base.identity, backup=name)
        store(self.folder/name, dict(common, device_info=self.board.info.hex(),
                                     original=bytes(1024).hex(), target=live.TARGET.hex()))
        store(self.folder/'progress.json', dict(common, done=12, pending=False))
        review = live._run(self.folder, self.board)
        self.assertTrue(review.complete)
        self.assertEqual(review.record, name)
        self.assertEqual(review.target, bytes(self.board.raw))
        self.assertFalse(self.board.groups)

    def test_wasd_and_repeated_edits(self):
        for k in 'WASD':self.draft[k]=(150,0,0)
        review=self.edit([(272,8),(392,24)])
        self.assertEqual(self.board.groups,[0,1])
        self.assertEqual(decode(self.board.raw),self.draft)
        self.assertEqual(load(self.folder/review.record)['original'],live.TARGET.hex())
        self.edit([],review)
        self.assertEqual(self.board.groups,[0,1])
        self.draft['W']=(200,25,25)
        again=self.edit([(272,8)],review)
        self.assertEqual(self.board.groups,[0,1,0])
        self.assertEqual(decode(self.board.raw),self.draft)
        self.assertNotEqual(review.record,again.record)
        self.assertEqual(live._run(self.folder,self.board),again)

    def test_only_changed_slots(self):
        for i,k in enumerate(KEYS):
            self.draft[k]=(150,0,0)
            groups,states=live.plan(live.TARGET,encode(self.draft))
            self.assertEqual(groups,((SLOT[k],1),))
            self.assertEqual(len(states),2)
            self.draft[k]=live.VALUES
        for k in 'AD':self.draft[k]=(185,20,40)
        self.edit([(392,8),(408,8)])
        self.assertEqual(decode(self.board.raw),self.draft)

    def test_interrupted(self):
        for k in 'AD':self.draft[k]=(185,20,40)
        self.board.fault='after'
        with self.assertRaises(OSError):self.edit([(392,8),(408,8)])
        pending=live._run(self.folder,self.board)
        self.assertEqual(pending.done,1)
        with self.assertRaises(Blocked):live._run(self.folder,self.board,pending,None,live.TARGET)
        self.board.fault=None
        self.assertTrue(self.edit([(392,8),(408,8)],pending).complete)
        self.assertEqual(self.board.groups,[0,1])

    def test_invalid_targets(self):
        for i in [0,1,8,9,1023]:
            bad=bytearray(live.TARGET)
            bad[i]=1
            with self.assertRaises(Blocked):live._run(self.folder,self.board,self.base,None,bytes(bad))
        with self.assertRaises(Blocked):live._run(self.folder,self.board,self.base,None,bytes(1024))
        self.assertFalse(self.board.groups)

    def test_stale_review(self):
        self.draft['W']=(140,0,0)
        self.board.raw[0]=1
        with self.assertRaises(Blocked):self.edit([(272,8)])
        self.assertFalse(self.board.groups)
