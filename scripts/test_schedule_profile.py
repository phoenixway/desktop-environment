import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import schedule_profile as queue
from switch import Store


class QueueTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.store = Store(home, home / 'profiles', [])
        self.store.base.mkdir()
        self.store.save({'active': 'fork'})

    @patch.object(queue, 'check_profile')
    def test_queue_and_cancel_leave_active_profile_alone(self, check):
        queue.schedule(self.store, 'clean')
        self.assertEqual(queue.queued(self.store), 'clean')
        self.assertEqual(self.store.state(), {'active': 'fork'})
        queue.schedule(self.store, 'fork')
        self.assertIsNone(queue.queued(self.store))

    @patch.object(queue, 'check_profile')
    @patch.object(queue, 'offline')
    @patch.object(queue, 'output', side_effect=['sddm-autologin', *['not-found'] * len(queue.UNITS)])
    @patch.object(queue, 'apply_profile')
    def test_request_survives_failure_and_clears_only_after_success(self, apply, output, offline, check):
        queue.schedule(self.store, 'clean')
        apply.side_effect = RuntimeError('switch failed')
        with self.assertRaisesRegex(RuntimeError, 'switch failed'):
            queue.apply_at_login(self.store, '42')
        self.assertEqual(queue.queued(self.store), 'clean')
        output.side_effect = ['sddm-autologin', *['not-found'] * len(queue.UNITS)]
        apply.side_effect = None
        queue.apply_at_login(self.store, '42')
        apply.assert_called_with(self.store, 'clean', require_tty=False, login_session='42')
        self.assertIsNone(queue.queued(self.store))
