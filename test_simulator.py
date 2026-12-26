import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import rt60 as r


class SaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.board=r.Session(self.folder)
        self.profile=dict.fromkeys(r.KEYS,r.DEFAULT)
        self.image=r.encode(self.profile)

    def finish(self, session):
        while session.active:
            session.step()
        session.inspect()
        self.assertEqual(session.goal,self.image)
        self.assertEqual(session.board.read(session.doc['identity']),self.image)

    def test_all_keys(self):
        s=self.board
        self.assertTrue(s.start(self.profile))
        for i in range(12):
            reads=s.board.reads
            s.step()
            self.assertGreaterEqual(s.board.reads-reads,5)
            self.assertEqual(s.board.read(s.doc['identity']),s.expected(i+1))
        self.assertEqual(s.board.writes,list(range(12)))
        self.assertEqual(hashlib.sha256(s.goal).hexdigest(),
                         '0f7126424b054181b2df9ccddf1bd2e4822b45d8108f83abb8a22fcaa2b70798')
        self.assertFalse(s.start(self.profile))
        self.assertEqual(len(s.board.writes),12)
        self.assertEqual(sum(map(bool,s.goal)),61)

    def test_every_interruption(self):
        for fault in ['before','pause','ignored','lost','erased']:
            for i in range(12):
                with self.subTest(fault=fault,group=i):
                    s=self.board
                    s.reset()
                    s.start(self.profile)
                    for _ in range(i):s.step()
                    if fault=='lost':
                        self.assertIn('Reply lost',s.step(fault))
                    elif fault=='erased':
                        with self.assertRaises(r.Blocked):s.step(fault)
                    else:
                        with self.assertRaises(InterruptedError):s.step(fault)
                    fresh=r.Session(self.folder)
                    if fault=='erased':
                        with self.assertRaises(r.Blocked):fresh.inspect()
                        self.assertFalse(fresh.board.writes)
                        continue
                    fresh.inspect()
                    self.assertFalse(fresh.board.writes)
                    index=i+int(fault in ('pause','lost'))
                    self.assertEqual(fresh.doc['done'],index)
                    self.finish(fresh)
                    self.assertEqual(fresh.board.writes,list(range(index,12)))

    def test_close_after_each_verified_boundary(self):
        s=self.board
        s.start(self.profile)
        for i in range(12):
            s=r.Session(self.folder)
            s.inspect()
            self.assertEqual(s.doc['done'],i)
            s.step()
            self.assertEqual(s.board.writes,[i])
        self.assertFalse(s.active)
        self.finish(s)

    def test_wrong_images_and_legacy_backups(self):
        s=self.board
        for content in (r.FACTORY[:-1],b'\xff'*1024,b'\x60\x09'*512,
                        r.FACTORY[:-1]+b'\x01',b'\x04\x00\xcc'+bytes(1021)):
            r.store(s.board.path,dict(identity=s.doc['identity'],image=content.hex()))
            with self.assertRaises(r.Blocked):s.start(self.profile)
        self.assertFalse(s.board.writes)
        with self.assertRaises(r.Blocked):r.preset({'device':'legacy','settings':{}})

    def test_checkpoint_binding(self):
        s=self.board
        s.start(self.profile)
        s.step()
        initial=s.doc.copy()
        for attr,value in [('identity','0'*32),('plan','wrong'),('done',5),('pending','yes'),
                           ('done',True),('target','ee'*1024),('baseline','00'*5)]:
            r.store(s.path,dict(initial,**{attr:value}))
            fresh=r.Session(self.folder)
            with self.assertRaises(r.Blocked):fresh.inspect()
            self.assertFalse(fresh.board.writes)
        s.path.write_text('{truncated')
        with self.assertRaises(r.Blocked):r.Session(self.folder).inspect()
        s.path.unlink()
        with self.assertRaises(r.Blocked):r.Session(self.folder).inspect()

    def test_missing_virtual_memory(self):
        self.board.board.path.unlink()
        with self.assertRaises(r.Blocked):r.Session(self.folder).inspect()

    def test_no_write_before_journal(self):
        s=self.board
        s.start(self.profile)
        with patch.object(r,'store',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):s.step()
        self.assertFalse(s.board.writes)
        self.assertEqual(s.board.read(s.doc['identity']),r.FACTORY)

    def test_lost_checkpoint_after_storage(self):
        s=self.board
        s.start(self.profile)
        with patch.object(s,'_credit',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):s.step()
        fresh=r.Session(self.folder)
        fresh.inspect()
        self.assertEqual(fresh.doc['done'],1)
        self.finish(fresh)
        self.assertNotIn(0,fresh.board.writes)

    def test_readback_disagrees(self):
        s=self.board
        s.start(self.profile)
        next_image=s.expected(1)
        with patch.object(s.board,'read',side_effect=[r.FACTORY]*3+[next_image,r.FACTORY]):
            with self.assertRaises(r.Blocked):s.step()
        self.assertEqual(s.doc['done'],0)
        self.assertTrue(s.doc['pending'])
        self.assertEqual(s.board.writes,[0])

    def test_outside_group_mutation(self):
        s=self.board
        s.start(self.profile)
        orig=s.board.update
        def mutate(*args):
            orig(*args)
            r.store(s.board.path,dict(identity=s.doc['identity'],image=(s.expected(1)[:-1]+b'\x01').hex()))
            return True
        with patch.object(s.board,'update',side_effect=mutate):
            with self.assertRaises(r.Blocked):s.step()
        with self.assertRaises(r.Blocked):r.Session(self.folder).inspect()

    def test_bad_drafts(self):
        for v in [(150,0,1),(150,1,0),(0,0,0),(341,0,0),(150,341,1),(150,False,0)]:
            with self.assertRaises(r.Blocked):self.board.start(dict(self.profile,A=v))
        self.profile.pop('A')
        with self.assertRaises(r.Blocked):self.board.start(self.profile)
        self.assertFalse(self.board.board.writes)

    def test_incremental(self):
        s=self.board
        s.start(self.profile)
        self.finish(s)
        s.board.writes.clear()
        self.profile['W']=(120,10,15)
        self.image=r.encode(self.profile)
        s.start(self.profile)
        self.finish(s)
        self.assertEqual(s.board.writes,[3])
        self.assertEqual(r.decode(s.goal),self.profile)
        self.assertEqual(r.preset(dict(model='GK10RT60',keys=['W'],travel=[120,10,15])),
                         (['W'],(120,10,15)))


if __name__=='__main__':
    unittest.main()
