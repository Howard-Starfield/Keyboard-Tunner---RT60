"""Process-level crash test in a private temporary directory only."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from rt60 import DEFAULT, KEYS, Session, encode, exclusive


class Restart(unittest.TestCase):
    def test_abrupt_child_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            result=subprocess.run([sys.executable,'-B','-c',"""
import os,sys
from pathlib import Path
from rt60 import Session,exclusive,DEFAULT,KEYS
folder=Path(sys.argv[1])
with exclusive(folder):
    s=Session(folder)
    s.start(dict.fromkeys(KEYS,DEFAULT))
    for i in range(5):
        s.step()
    s._credit=lambda:os._exit(73)
    s.step()
""",tmp],cwd=Path(__file__).parent,timeout=60)
            self.assertEqual(result.returncode,73)
            with exclusive(folder):
                s=Session(folder)
                s.inspect()
                self.assertEqual(s.doc['done'],6)
                self.assertFalse(s.board.writes)
                while s.active:s.step()
                self.assertEqual(s.board.writes,list(range(6,12)))
                self.assertEqual(s.goal,encode(dict.fromkeys(KEYS,DEFAULT)))
