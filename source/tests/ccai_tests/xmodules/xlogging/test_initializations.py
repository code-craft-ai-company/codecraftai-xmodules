
import io
import logging
import tempfile
import unittest

from ccai.xmodules.xlogging.initializations import reinitialize_logging_to_standard_file
from ccai.xmodules.xlogging.parameters import LoggingLocation
from ccai.xmodules.xlogging.swappablehooks import SWAPPABLE_HOOKS


class TestLoggingInitialization(unittest.TestCase):

    def setUp(self):
        root = logging.getLogger()
        self._orig_root_level = root.level
        self._orig_root_handlers = list(root.handlers)
        self._orig_stdout_hook = SWAPPABLE_HOOKS.HOOK_SYS_STDOUT
        self._orig_stderr_hook = SWAPPABLE_HOOKS.HOOK_SYS_STDERR
        self._stdout = io.StringIO()
        SWAPPABLE_HOOKS.HOOK_SYS_STDOUT = self._stdout
        SWAPPABLE_HOOKS.HOOK_SYS_STDERR = io.StringIO()
        self._tmpdir = tempfile.TemporaryDirectory()
        return

    def tearDown(self):
        root = logging.getLogger()
        for handler in list(root.handlers):
            root.removeHandler(handler)
            handler.close()
        for handler in self._orig_root_handlers:
            root.addHandler(handler)
        root.setLevel(self._orig_root_level)
        SWAPPABLE_HOOKS.HOOK_SYS_STDOUT = self._orig_stdout_hook
        SWAPPABLE_HOOKS.HOOK_SYS_STDERR = self._orig_stderr_hook
        self._tmpdir.cleanup()
        return

    def test_console_level_more_verbose_than_file_level(self):
        """MYT-848: console DEBUG with file INFO shows DEBUG records on the console."""
        location = LoggingLocation(self._tmpdir.name, "myt848")
        reinitialize_logging_to_standard_file(location, console_level=logging.DEBUG, file_level=logging.INFO)
        logging.getLogger("ccai_tests.myt848").debug("DEBUG-RECORD")
        self.assertIn("DEBUG-RECORD", self._stdout.getvalue())
        return

    def test_file_level_still_filters_file_records(self):
        """MYT-848: the logfile keeps its own level when the console is more verbose."""
        location = LoggingLocation(self._tmpdir.name, "myt848file")
        logfile, _ = reinitialize_logging_to_standard_file(location, console_level="DEBUG", file_level="INFO")
        logging.getLogger("ccai_tests.myt848").debug("DEBUG-RECORD")
        for handler in logging.getLogger().handlers:
            handler.flush()
        with open(logfile, "r") as lfh:
            content = lfh.read()
        self.assertNotIn("DEBUG-RECORD", content)
        return


if __name__ == '__main__':
    unittest.main()
