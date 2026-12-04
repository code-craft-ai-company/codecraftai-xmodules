
import sys
import types
import unittest

from unittest import mock

import ccai.xmodules.debugging as debugging


class TestDebugpyWellKnownBreakpoint(unittest.TestCase):

    def _fake_debugpy(self):
        fake = types.ModuleType("debugpy")
        fake.listen = mock.Mock()
        fake.wait_for_client = mock.Mock()
        fake.breakpoint = mock.Mock()
        return fake

    def test_listens_when_not_already_under_debugger(self):
        """MYT-882: from a terminal (no pydevd on the stack) the breakpoint listens and waits for a client."""
        fake = self._fake_debugpy()
        with mock.patch.dict(sys.modules, {"debugpy": fake}), \
             mock.patch.object(debugging, "in_vscode_debugger", return_value=False):
            debugging.debugger_wellknown_breakpoint_entry(debugging.DEBUGGER.DEBUGPY, "bp", ["bp"])
        fake.listen.assert_called_once_with(("127.0.0.1", debugging.DEFAULT_DEBUG_PORT))
        fake.wait_for_client.assert_called_once()
        fake.breakpoint.assert_called_once()
        return

    def test_breaks_without_listening_when_under_debugger(self):
        """MYT-882: with a debugger already attached the breakpoint stops in it without listening."""
        fake = self._fake_debugpy()
        with mock.patch.dict(sys.modules, {"debugpy": fake}), \
             mock.patch.object(debugging, "in_vscode_debugger", return_value=True):
            debugging.debugger_wellknown_breakpoint_entry(debugging.DEBUGGER.DEBUGPY, "bp", ["bp"])
        fake.listen.assert_not_called()
        fake.wait_for_client.assert_not_called()
        fake.breakpoint.assert_called_once()
        return

    def test_code_append_listens_when_not_already_under_debugger(self):
        """MYT-882: the generated breakpoint code also listens when no debugger is attached."""
        lines = []
        with mock.patch.object(debugging, "in_vscode_debugger", return_value=False):
            debugging.debugger_wellknown_breakpoint_code_append(debugging.DEBUGGER.DEBUGPY, "bp", lines, "", ["bp"])
        self.assertTrue(any("debugpy.listen(" in ln for ln in lines), lines)
        return

    def test_code_append_does_not_listen_when_under_debugger(self):
        """MYT-882: the generated breakpoint code does not listen when a debugger is attached."""
        lines = []
        with mock.patch.object(debugging, "in_vscode_debugger", return_value=True):
            debugging.debugger_wellknown_breakpoint_code_append(debugging.DEBUGGER.DEBUGPY, "bp", lines, "", ["bp"])
        self.assertFalse(any("debugpy.listen(" in ln for ln in lines), lines)
        self.assertTrue(any("debugpy.breakpoint()" in ln for ln in lines), lines)
        return


if __name__ == '__main__':
    unittest.main()
