
import unittest
import threading
import time

from ccai.xmodules.xthreading.readwritelock import ReadWriteLock
from ccai.errors.exceptions import SemanticError


# Upper bound on any wait for a helper thread; a stuck thread fails the test
# instead of hanging the run.
THREAD_JOIN_TIMEOUT = 5

class TestReadWriteLock(unittest.TestCase):

    def test_readers_and_writer(self):
        lock = ReadWriteLock()
        order = []
        
        def reader():
            lock.acquire_read(timeout=1)
            order.append('r_acq')
            time.sleep(0.1)
            order.append('r_rel')
            lock.release_read()
        
        def writer():
            time.sleep(0.02)
            lock.acquire_write(timeout=1)
            order.append('w_acq')
            lock.release_write()
            order.append('w_rel')
        
        t1 = threading.Thread(target=reader)
        t2 = threading.Thread(target=reader)
        tw = threading.Thread(target=writer)
        
        t1.start()
        t2.start()
        tw.start()
        
        t1.join(timeout=THREAD_JOIN_TIMEOUT)
        t2.join(timeout=THREAD_JOIN_TIMEOUT)
        tw.join(timeout=THREAD_JOIN_TIMEOUT)
        self.assertFalse(t1.is_alive())
        self.assertFalse(t2.is_alive())
        self.assertFalse(tw.is_alive())
        
        # writer should acquire after readers released
        self.assertGreater(order.index('w_acq'), order.index('r_rel'))

        return

    def test_release_without_ownership(self):
        
        lock = ReadWriteLock()
        
        with self.assertRaises(SemanticError):
            lock.release_read()
        
        with self.assertRaises(SemanticError):
            lock.release_write()
        
        return

    def test_waiting_writer_acquires_when_reader_releases(self):
        """MYT-545: a writer waiting on readers must be woken by release_read."""
        lock = ReadWriteLock()
        lock.acquire_read()

        acquired = threading.Event()

        def writer():
            lock.acquire_write()
            acquired.set()

        th = threading.Thread(target=writer, daemon=True)
        th.start()
        time.sleep(0.2)

        lock.release_read()
        self.assertTrue(acquired.wait(THREAD_JOIN_TIMEOUT), "writer never acquired after the reader released")

    def test_reader_acquires_after_writer_timeout(self):
        """MYT-850: a timed-out acquire_write must not leave the lock closed to readers."""
        lock = ReadWriteLock()
        lock.acquire_read()

        writer_result = {}

        def writer():
            try:
                lock.acquire_write(timeout=0.2)
            except TimeoutError as toerr:
                writer_result["exc"] = toerr

        wth = threading.Thread(target=writer, daemon=True)
        wth.start()
        wth.join(THREAD_JOIN_TIMEOUT)
        self.assertFalse(wth.is_alive())
        self.assertIsInstance(writer_result.get("exc"), TimeoutError)

        lock.release_read()

        reader_done = threading.Event()

        def reader():
            lock.acquire_read(timeout=1)
            reader_done.set()

        rth = threading.Thread(target=reader, daemon=True)
        rth.start()
        self.assertTrue(reader_done.wait(THREAD_JOIN_TIMEOUT), "acquire_read hung on a free lock after a writer timeout")

    def test_release_read_by_non_owner_is_rejected(self):
        """MYT-850: a thread that already released its read lock must not release another reader's."""
        lock = ReadWriteLock()
        lock.acquire_read()
        lock.release_read()

        other_has_read = threading.Event()
        let_other_go = threading.Event()

        def other_reader():
            lock.acquire_read()
            other_has_read.set()
            let_other_go.wait(THREAD_JOIN_TIMEOUT)

        th = threading.Thread(target=other_reader, daemon=True)
        th.start()
        self.assertTrue(other_has_read.wait(THREAD_JOIN_TIMEOUT))
        try:
            with self.assertRaises(SemanticError):
                lock.release_read()
        finally:
            let_other_go.set()
            th.join(THREAD_JOIN_TIMEOUT)


if __name__ == '__main__':
    unittest.main()
