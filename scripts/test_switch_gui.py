import subprocess
import unittest
from unittest.mock import patch

import switch_gui as gui
from switch import check_types


class LogoutTest(unittest.TestCase):
    @patch.object(gui.time, 'sleep')
    @patch.object(gui, 'processes_running', side_effect=[True, False])
    @patch.object(gui, 'sessions', side_effect=[
        {'1': 'wayland'},
        subprocess.CalledProcessError(1, 'loginctl'),
        {'2': 'unspecified'},
        {'2': 'unspecified'},
    ])
    def test_waits_for_session_and_compositor(self, sessions, processes, sleep):
        gui.wait_for_logout('1')
        self.assertEqual(sessions.call_count, 4)
        self.assertEqual(processes.call_count, 2)

    @patch.object(gui, 'sessions', return_value={'2': 'wayland'})
    @patch.object(gui, 'processes_running')
    def test_early_login_aborts(self, processes, sessions):
        with self.assertRaisesRegex(RuntimeError, 'Another graphical session'):
            gui.wait_for_logout('1')
        processes.assert_not_called()

    def test_console_still_requires_tty_and_worker_still_rejects_gui(self):
        with self.assertRaises(RuntimeError):
            check_types(['unspecified'])
        check_types(['unspecified'], require_tty=False)
        with self.assertRaises(RuntimeError):
            check_types(['wayland'], require_tty=False)


if __name__ == '__main__':
    unittest.main()
