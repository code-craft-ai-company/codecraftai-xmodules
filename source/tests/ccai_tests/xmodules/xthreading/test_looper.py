import time
import unittest

from ccai.xmodules.xthreading.looper import Looper
from ccai.xmodules.xthreading.looperqueue import LooperQueue, LooperQueueShutdown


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


class TestLooper(unittest.TestCase):
    def test_looper_processes_packets_and_names(self):
        processed = []
        queue = LooperQueue()
        looper = DummyLooper(queue, processed, name='initial')
        looper.start()
        self.assertEqual(looper.thread_get_name(), 'initial')
        looper.thread_set_name('changed')
        self.assertEqual(looper.thread_get_name(), 'changed')
        queue.push_work('work')
        queue.push_work(LooperQueueShutdown())
        looper.join()
        self.assertFalse(looper._thread.is_alive())
        self.assertEqual(processed, ['work'])


class PlainLooper(Looper):
    """A looper that relies on the base class 'join'."""

    def loop(self, packet):
        return


class TestLooperExitGate(unittest.TestCase):

    def test_wait_for_exit_returns_after_thread_exits(self):
        """MYT-543: wait_for_exit must return as soon as the looper thread has ended."""
        queue = LooperQueue()
        looper = PlainLooper(queue, name='myt-543', daemon=True)
        looper.start()
        queue.push_work(LooperQueueShutdown())
        looper._thread.join(THREAD_JOIN_TIMEOUT)
        self.assertFalse(looper._thread.is_alive())

        start = time.monotonic()
        looper.wait_for_exit(timeout=2)
        elapsed = time.monotonic() - start
        self.assertLess(elapsed, 1.0, "wait_for_exit blocked for its full timeout after the thread exited")

    def test_wait_for_exit_reports_exit(self):
        """MYT-543: wait_for_exit returns True once the looper has exited."""
        queue = LooperQueue()
        looper = PlainLooper(queue, name='myt-543-rtn', daemon=True)
        looper.start()
        queue.push_work(LooperQueueShutdown())
        self.assertTrue(looper.wait_for_exit(timeout=THREAD_JOIN_TIMEOUT))


class TestLooperJoin(unittest.TestCase):

    def test_join_waits_for_thread_exit(self):
        """MYT-145: Looper provides join() so LooperPool.shutdown can join its workers."""
        queue = LooperQueue()
        looper = PlainLooper(queue, name='myt-145-join', daemon=True)
        looper.start()
        queue.push_work(LooperQueueShutdown())
        looper.join(timeout=THREAD_JOIN_TIMEOUT)
        self.assertFalse(looper._thread.is_alive())


if __name__ == '__main__':
    unittest.main()
