
import logging
import threading
import time
import unittest

from datetime import timedelta

from ccai.waiting.waitmodel import TimeoutContext

import ccai.xmodules.xlogging.monitoredscope as monitoredscope_module

from ccai.xmodules.xlogging.monitoredscope import MonitoredScope
from ccai.xmodules.xlogging.scopemonitor import ScopeMonitor


MONITORED_SCOPE_LOGGER = "ccai.xmodules.xlogging.monitoredscope"


def _reset_scope_monitor_singleton(interval):
    """Give each test a fresh ScopeMonitor singleton with a short tick interval."""
    existing = ScopeMonitor.instance
    if existing is not None:
        timer = getattr(existing, "_timer", None)
        if timer is not None:
            timer.cancel()
    ScopeMonitor.instance = None
    ScopeMonitor.initialized = False
    ScopeMonitor.SCOPE_MONITOR_INTERVAL = interval
    monitoredscope_module.global_scope_monitor = None
    return


class _ListHandler(logging.Handler):

    def __init__(self):
        super().__init__(level=logging.DEBUG)
        self.messages = []
        return

    def emit(self, record):
        self.messages.append(record.getMessage())
        return


class TestMonitoredScopeTimeoutContext(unittest.TestCase):

    def setUp(self):
        self._orig_interval = ScopeMonitor.SCOPE_MONITOR_INTERVAL
        _reset_scope_monitor_singleton(0.1)
        return

    def tearDown(self):
        _reset_scope_monitor_singleton(self._orig_interval)
        return

    def test_enter_does_not_restart_caller_timeout_context(self):
        """MYT-143: entering a scope must not push out the caller's deadline."""
        toctx = TimeoutContext(1.0, 0.05)
        toctx.mark_begin()
        original_end = toctx.end_time

        time.sleep(0.1)
        with MonitoredScope("MYT-143", "message", toctx, notify_delay=timedelta(seconds=60)):
            pass

        self.assertEqual(toctx.end_time, original_end)
        return

    def test_retry_loop_shape_times_out(self):
        """MYT-143: a retry loop sharing one timeout context across scopes stops after the timeout."""
        toctx = TimeoutContext(0.5, 0.05)
        toctx.mark_begin()

        timed_out = False
        guard = time.monotonic() + 3.0
        while time.monotonic() < guard:
            with MonitoredScope("MYT-143-LOOP", "message", toctx, notify_delay=timedelta(seconds=60)):
                pass  # fast-failing command body
            if toctx.final_attempt:
                timed_out = True
                break
            elif not toctx.should_continue():
                toctx.mark_final_attempt()
            time.sleep(toctx.interval)

        self.assertTrue(timed_out, "retry loop never reached its final attempt within 3s for a 0.5s timeout")
        return

    def test_scope_end_time_measured_from_entry(self):
        """MYT-143: the scope's own end time is its entry time plus the context timeout."""
        toctx = TimeoutContext(2.0, 0.05)
        before = monitoredscope_module.datetime.now()
        with MonitoredScope("MYT-143-END", "message", toctx, notify_delay=timedelta(seconds=60)) as mscope:
            pass
        after = monitoredscope_module.datetime.now()

        self.assertGreaterEqual(mscope.end_time, before + timedelta(seconds=2.0))
        self.assertLessEqual(mscope.end_time, after + timedelta(seconds=2.0))
        return


class TestMonitoredScopeNotifyDelay(unittest.TestCase):

    def test_numeric_notify_delay_is_seconds(self):
        """MYT-343: a numeric notify_delay is taken as seconds."""
        mscope = MonitoredScope("MYT-343", "message", TimeoutContext(1.0, 0.05), notify_delay=30)
        self.assertEqual(mscope._notify_delay, timedelta(seconds=30))
        return

    def test_invalid_notify_delay_is_rejected(self):
        """MYT-343: a notify_delay that is neither a timedelta nor a number is rejected at construction."""
        with self.assertRaises(TypeError):
            MonitoredScope("MYT-343", "message", TimeoutContext(1.0, 0.05), notify_delay="30")
        return


class TestScopeMonitor(unittest.TestCase):

    def setUp(self):
        self._orig_interval = ScopeMonitor.SCOPE_MONITOR_INTERVAL
        _reset_scope_monitor_singleton(0.1)

        self._handler = _ListHandler()
        self._logger = logging.getLogger(MONITORED_SCOPE_LOGGER)
        self._logger.addHandler(self._handler)
        self._orig_level = self._logger.level
        self._logger.setLevel(logging.DEBUG)

        self._thread_errors = []
        self._orig_excepthook = threading.excepthook

        def hook(args):
            self._thread_errors.append(repr(args.exc_value))

        threading.excepthook = hook
        return

    def tearDown(self):
        threading.excepthook = self._orig_excepthook
        self._logger.removeHandler(self._handler)
        self._logger.setLevel(self._orig_level)
        _reset_scope_monitor_singleton(self._orig_interval)
        return

    def test_blocked_scope_is_reported_after_first_tick(self):
        """MYT-144: a scope that blocks after the monitor's first tick must still be reported."""
        # First scope keeps the first tick from finding anything expired.
        quick_ctx = TimeoutContext(0.5, 0.05)
        with MonitoredScope("FIRST", "first", quick_ctx, notify_delay=timedelta(seconds=0.5)):
            pass

        time.sleep(0.3)  # the first timer tick has run by now

        blocked_ctx = TimeoutContext(0.2, 0.05)
        with MonitoredScope("BLOCKED", "blocked", blocked_ctx, notify_delay=timedelta(seconds=0.2)):
            time.sleep(1.5)

        reported = [m for m in self._handler.messages if "MonitoredScope(BLOCKED)" in m]
        self.assertTrue(reported, "blocked scope was never reported: %r" % self._handler.messages)
        return

    def test_exited_scopes_are_removed_from_monitor(self):
        """MYT-144: exited scopes must not stay in ScopeMonitor._monitors forever."""
        for _ in range(20):
            toctx = TimeoutContext(0.05, 0.01)
            with MonitoredScope("LEAK", "leak", toctx, notify_delay=timedelta(seconds=10)):
                pass

        time.sleep(0.5)
        monitor = monitoredscope_module.global_scope_monitor
        self.assertEqual(len(monitor._monitors), 0)
        return

    def test_exited_scope_is_not_reported_as_timeout(self):
        """MYT-542: a scope that exited normally must not be logged as a timeout."""
        toctx = TimeoutContext(0.05, 0.01)
        with MonitoredScope("QUICK", "quick", toctx, notify_delay=timedelta(seconds=0.05)):
            pass

        time.sleep(0.6)
        reported = [m for m in self._handler.messages if "MonitoredScope(QUICK)" in m]
        self.assertEqual(reported, [])
        return

    def test_tick_does_not_raise_when_last_monitor_removed(self):
        """MYT-542: removing the last monitor must not raise IndexError in the timer thread."""
        toctx = TimeoutContext(0.05, 0.01)
        with MonitoredScope("LAST", "last", toctx, notify_delay=timedelta(seconds=0.05)):
            pass

        time.sleep(0.6)
        self.assertEqual(self._thread_errors, [])
        return

    def test_numeric_notify_delay_is_accepted(self):
        """MYT-343: callers pass aspects.monitor_delay as seconds; the monitor thread must not fail."""
        toctx = TimeoutContext(0.05, 0.01)
        with MonitoredScope("NUMERIC", "numeric", toctx, notify_delay=0.05):
            pass

        time.sleep(0.6)
        self.assertEqual(self._thread_errors, [])
        return


if __name__ == '__main__':
    unittest.main()
