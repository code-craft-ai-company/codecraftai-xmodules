import threading
import unittest

from ccai.errors.exceptions import LooperError
from ccai.xmodules.xthreading.looperqueue import LooperQueue, LooperQueueShutdown


# Upper bound on any wait for a helper thread; a stuck thread fails the test
# instead of hanging the run.
THREAD_JOIN_TIMEOUT = 3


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


class TestLooperQueue(unittest.TestCase):
    def test_push_and_pop_single(self):
        queue = LooperQueue()
        queue.push_work('a')
        self.assertEqual(queue.pop(), 'a')

    def test_push_work_packets_returns_count(self):
        queue = LooperQueue()
        available = queue.push_work_packets(['x', 'y'])
        self.assertEqual(available, 2)
        self.assertEqual(queue.pop(), 'x')

    def test_push_after_shutdown_raises(self):
        queue = LooperQueue()
        # No worker pops the notice, so bound the wait for the queue to drain.
        queue.shutdown_and_wait(1, timeout=0.1)
        with self.assertRaises(LooperError):
            queue.push_work('late')

    def test_push_work_packets_wakes_one_pop_per_packet(self):
        """MYT-544: every packet pushed with push_work_packets must be poppable."""
        queue = LooperQueue()
        queue.push_work_packets(["a", "b", "c", "d"])

        popped = []

        def pop_four():
            for _ in range(4):
                popped.append(queue.pop())

        finished, exc = _run_with_timeout(pop_four)
        self.assertIsNone(exc)
        self.assertTrue(finished, "only %r could be popped" % popped)
        self.assertEqual(popped, ["a", "b", "c", "d"])

    def test_shutdown_and_wait_with_two_notices(self):
        """MYT-849: shutdown_and_wait(2) must not raise and must wake two workers."""
        queue = LooperQueue()
        got = []

        def worker():
            got.append(queue.pop())

        workers = [threading.Thread(target=worker, daemon=True) for _ in range(2)]
        for th in workers:
            th.start()

        finished, exc = _run_with_timeout(lambda: queue.shutdown_and_wait(2))
        self.assertIsNone(exc, "shutdown_and_wait(2) raised %r" % exc)
        self.assertTrue(finished)

        for th in workers:
            th.join(THREAD_JOIN_TIMEOUT)
        self.assertEqual(len(got), 2)
        self.assertTrue(all(isinstance(p, LooperQueueShutdown) for p in got))

    def test_shutdown_and_wait_times_out_without_workers(self):
        """MYT-849: with nobody popping, shutdown_and_wait returns False after its timeout."""
        queue = LooperQueue()
        self.assertFalse(queue.shutdown_and_wait(1, timeout=0.2))


if __name__ == '__main__':
    unittest.main()
