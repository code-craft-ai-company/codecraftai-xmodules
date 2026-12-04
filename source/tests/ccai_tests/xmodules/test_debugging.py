
import sys
import types
import unittest

from unittest import mock

import ccai.xmodules.debugging as debugging


class TestDebugpyWellKnownBreakpoint(unittest.TestCase):
    """
        The debugpy well-known breakpoint listens and waits for a client only when the process is
        already running under the VS Code debugger (pydevd on the stack); otherwise it only calls
        debugpy.breakpoint(). This is the intended design (MYT-882 was refuted by the owner).
    """

    def _fake_debugpy(self):
        fake = types.ModuleType("debugpy")
        fake.listen = mock.Mock()
        fake.wait_for_client = mock.Mock()
        fake.breakpoint = mock.Mock()
        return fake

    def test_does_not_listen_when_not_under_debugger(self):
        """From a terminal (no pydevd on the stack) the breakpoint does not listen or wait."""
        fake = self._fake_debugpy()
        with mock.patch.dict(sys.modules, {"debugpy": fake}), \
             mock.patch.object(debugging, "in_vscode_debugger", return_value=False):
            debugging.debugger_wellknown_breakpoint_entry(debugging.DEBUGGER.DEBUGPY, "bp", ["bp"])
        fake.listen.assert_not_called()
        fake.wait_for_client.assert_not_called()
        fake.breakpoint.assert_called_once()
        return

    def test_listens_when_under_debugger(self):
        """Under the VS Code debugger the breakpoint listens on loopback and waits for a client."""
        fake = self._fake_debugpy()
        with mock.patch.dict(sys.modules, {"debugpy": fake}), \
             mock.patch.object(debugging, "in_vscode_debugger", return_value=True):
            debugging.debugger_wellknown_breakpoint_entry(debugging.DEBUGGER.DEBUGPY, "bp", ["bp"])
        fake.listen.assert_called_once_with(("127.0.0.1", debugging.DEFAULT_DEBUG_PORT))
        fake.wait_for_client.assert_called_once()
        fake.breakpoint.assert_called_once()
        return

    def test_code_append_does_not_listen_when_not_under_debugger(self):
        """The generated breakpoint code does not listen when the generator is not under the debugger."""
        lines = []
        with mock.patch.object(debugging, "in_vscode_debugger", return_value=False):
            debugging.debugger_wellknown_breakpoint_code_append(debugging.DEBUGGER.DEBUGPY, "bp", lines, "", ["bp"])
        self.assertFalse(any("debugpy.listen(" in ln for ln in lines), lines)
        self.assertTrue(any("debugpy.breakpoint()" in ln for ln in lines), lines)
        return

    def test_code_append_listens_when_under_debugger(self):
        """The generated breakpoint code listens on loopback when the generator is under the debugger."""
        lines = []
        with mock.patch.object(debugging, "in_vscode_debugger", return_value=True):
            debugging.debugger_wellknown_breakpoint_code_append(debugging.DEBUGGER.DEBUGPY, "bp", lines, "", ["bp"])
        self.assertTrue(any('debugpy.listen(("127.0.0.1"' in ln for ln in lines), lines)
        return


if __name__ == '__main__':
    unittest.main()
