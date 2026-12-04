
import io
import logging
import pickle
import unittest

from ccai.xmodules.xlogging.enhancedloggers import EnhancedLogger, getEnhancedLogger
from ccai.xmodules.xlogging.swappablehooks import SWAPPABLE_HOOKS


class TestEnhancedLogger(unittest.TestCase):

    def setUp(self):
        self._orig_stdout_hook = SWAPPABLE_HOOKS.HOOK_SYS_STDOUT
        SWAPPABLE_HOOKS.HOOK_SYS_STDOUT = io.StringIO()
        return

    def tearDown(self):
        SWAPPABLE_HOOKS.HOOK_SYS_STDOUT = self._orig_stdout_hook
        return

    def test_section_marker_reaches_handlers(self):
        """MYT-846: section() markers reach a handler on a DEBUG logger."""
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.setLevel(logging.DEBUG)
        base = logging.getLogger("ccai_tests.myt846")
        base.propagate = False
        base.setLevel(logging.DEBUG)
        base.addHandler(handler)
        try:
            EnhancedLogger(base).section("PHASE ONE")
        finally:
            base.removeHandler(handler)
        self.assertIn("PHASE ONE", stream.getvalue())
        return

    def test_pickle_roundtrip_keeps_enhanced_logger(self):
        """MYT-847: unpickling an EnhancedLogger yields an EnhancedLogger."""
        restored = pickle.loads(pickle.dumps(getEnhancedLogger("ccai_tests.myt847")))
        self.assertIsInstance(restored, EnhancedLogger)
        return

    def test_pickle_roundtrip_keeps_logger_name(self):
        """MYT-847: unpickling an EnhancedLogger wraps the logger with the same name."""
        restored = pickle.loads(pickle.dumps(getEnhancedLogger("ccai_tests.myt847")))
        self.assertIs(restored._logger, logging.getLogger("ccai_tests.myt847"))
        return

    def test_pickle_roundtrip_root_logger(self):
        """MYT-847: unpickling the root EnhancedLogger wraps the root logger."""
        restored = pickle.loads(pickle.dumps(getEnhancedLogger()))
        self.assertIs(restored._logger, logging.getLogger())
        return


if __name__ == '__main__':
    unittest.main()
