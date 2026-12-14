import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import switch as sw


class SwitchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.base = self.home / 'store'
        self.base.mkdir()
        self.s = sw.Store(self.home, self.base, ['cfg', 'only_fork', 'only_clean', 'missing'])
        for root, name in [(self.home, 'fork'), (self.base/'clean', 'clean')]:
            (root/'cfg').mkdir(parents=True)
            (root/'cfg/file').write_text(name)
        (self.home/'only_fork').symlink_to('absent')
        (self.base/'clean/only_clean').write_text('new')
        self.s.save({'active': 'fork'})

    def test_roundtrip(self):
        self.s.switch('clean')
        self.assertFalse((self.home/'cfg').is_symlink())
        self.assertEqual((self.home/'cfg/file').read_text(), 'clean')
        self.assertFalse(os.path.lexists(self.home/'only_fork'))
        (self.home/'cfg/file').write_text('edited')
        self.s.switch('fork')
        self.assertEqual((self.home/'cfg/file').read_text(), 'fork')
        self.assertEqual(os.readlink(self.home/'only_fork'), 'absent')
        self.assertFalse((self.home/'only_clean').exists())
        self.s.switch('clean')
        self.assertEqual((self.home/'cfg/file').read_text(), 'edited')

    def test_crash_after_each_rename(self):
        for n in range(1,5):
            def crash(a,b):
                nonlocal calls
                sw_move(a,b)
                calls += 1
                if calls == n:
                    raise SystemExit()
            calls = 0
            sw_move = sw.move
            with patch.object(sw, 'move', crash), self.assertRaises(SystemExit):
                self.s.switch('clean')
            self.s.recover()
            self.assertEqual(self.s.state(), {'active':'fork'})
            self.assertEqual((self.home/'cfg/file').read_text(), 'fork')
            self.assertEqual((self.base/'clean/cfg/file').read_text(), 'clean')
            self.assertTrue((self.home/'only_fork').is_symlink())

    def test_failure_rolls_back(self):
        def fail():
            raise RuntimeError('reload failed')
        with self.assertRaises(RuntimeError):
            self.s.switch('clean', fail)
        self.assertEqual(self.s.state(), {'active':'fork'})
        self.assertEqual((self.home/'cfg/file').read_text(), 'fork')

    def test_collision(self):
        (self.base/'fork').mkdir()
        (self.base/'fork/cfg').write_text('external')
        with self.assertRaises(RuntimeError):
            self.s.switch('clean')
        self.assertEqual((self.base/'fork/cfg').read_text(), 'external')
        self.assertEqual((self.home/'cfg/file').read_text(), 'fork')

    def test_unknown_session_or_gui_blocks(self):
        for types in (['wayland'], ['tty','wayland'], ['tty','x11'], [], ['']):
            with self.assertRaises(RuntimeError):
                sw.check_types(types)
        sw.check_types(['tty', 'unspecified'])

    def test_recovery_preserves_unexpected_file(self):
        with self.assertRaises(SystemExit):
            self.s.switch('clean', lambda: sys.exit())
        with self.assertRaises(RuntimeError):
            (self.home/'only_fork').write_text('created while interrupted')
            self.s.recover()
        self.assertEqual((self.home/'only_fork').read_text(), 'created while interrupted')
        self.assertIn('pending', self.s.state())
        (self.home/'only_fork').rename(self.home/'preserved')
        self.s.recover()
        self.assertTrue((self.home/'only_fork').is_symlink())

if __name__ == '__main__':
    unittest.main()
