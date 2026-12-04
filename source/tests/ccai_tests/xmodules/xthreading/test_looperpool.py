import threading
import unittest
import time

from ccai.errors.exceptions import LooperError
from ccai.xmodules.xthreading.looper import Looper
from ccai.xmodules.xthreading.looperqueue import LooperQueueShutdown
from ccai.xmodules.xthreading.looperpool import LooperPool


# Upper bound on any wait for a worker thread; a stuck worker fails the test
# instead of hanging the run.
THREAD_JOIN_TIMEOUT = 5


class DummyLooper(Looper):
    def __init__(self, queue, processed, **kwargs):
        super().__init__(queue, **kwargs)
        self.processed = processed

    def loop(self, packet):
        self.processed.append(packet)

    def join(self):
        self._thread.join(timeout=THREAD_JOIN_TIMEOUT)


class PlainLooper(Looper):
    """A looper that relies on the base class 'join', the way LooperPool.shutdown uses it."""

    def __init__(self, queue, processed=None, **kwargs):
        super().__init__(queue, **kwargs)
        self.processed = processed if processed is not None else []

    def loop(self, packet):
        self.processed.append(packet)


def _run_with_timeout(func, timeout=THREAD_JOIN_TIMEOUT):
    """Run func in a daemon thread; return (finished, exception)."""
    result = {"exc": None}

    def target():
        try:
            func()
        except BaseException as xcpt:  # noqa: B036 - record any failure for the assertion
            result["exc"] = xcpt

    th = threading.Thread(target=target, daemon=True)
    th.start()
    th.join(timeout)
    return (not th.is_alive(), result["exc"])


class TestLooperPool(unittest.TestCase):
    def _stop_pool(self, pool):
        pool._running = False
        for _ in pool._threads:
            pool._queue.push_work(LooperQueueShutdown())
        for looper in pool._threads:
            looper.join()
            self.assertFalse(looper._thread.is_alive())

    def test_pool_starts_and_scales(self):
        processed = []
        pool = LooperPool(DummyLooper, group_name='grp', min_loopers=1, max_loopers=2,
                          highwater=1, daemon=True, processed=processed)
        pool.start_pool()
        time.sleep(0.1)
        self.assertEqual(len(pool._threads), 1)
        pool.push_work('one')
        pool.push_work('two')
        deadline = time.monotonic() + THREAD_JOIN_TIMEOUT
        while len(processed) < 2:
            if time.monotonic() > deadline:
                self.fail(f"Pool did not process both packets within {THREAD_JOIN_TIMEOUT} seconds: {processed!r}")
            time.sleep(0.05)
        self.assertEqual(set(processed), {'one', 'two'})
        self.assertEqual(len(pool._threads), 2)
        self._stop_pool(pool)

    def test_start_twice_and_push_after_stop(self):
        processed = []
        pool = LooperPool(DummyLooper, group_name='grp', min_loopers=1, max_loopers=1,
                          highwater=1, daemon=True, processed=processed)
        pool.start_pool()
        with self.assertRaises(LooperError):
            pool.start_pool()
        self._stop_pool(pool)
        with self.assertRaises(LooperError):
            pool.push_work('late')

    def test_shutdown_stops_all_workers(self):
        """MYT-145: LooperPool.shutdown must not raise and must stop every worker."""
        pool = LooperPool(PlainLooper, group_name='myt-145', min_loopers=2, max_loopers=2,
                          highwater=100, daemon=True)
        pool.start_pool()
        loopers = list(pool._threads)

        finished, exc = _run_with_timeout(pool.shutdown)
        self.assertIsNone(exc, "shutdown raised %r" % exc)
        self.assertTrue(finished, "shutdown did not return")
        self.assertEqual([lp._thread.is_alive() for lp in loopers], [False, False])

    def test_push_work_packets_processes_all(self):
        """MYT-544 via LooperPool: all pushed packets are processed."""
        processed = []
        pool = LooperPool(PlainLooper, group_name='myt-544', min_loopers=1, max_loopers=1,
                          highwater=100, daemon=True, processed=processed)
        pool.start_pool()
        pool.push_work_packets(["a", "b", "c", "d"])

        deadline = time.monotonic() + THREAD_JOIN_TIMEOUT
        while len(processed) < 4 and time.monotonic() < deadline:
            time.sleep(0.05)

        self._stop_pool(pool)

        self.assertEqual(processed, ["a", "b", "c", "d"])


if __name__ == '__main__':
    unittest.main()
