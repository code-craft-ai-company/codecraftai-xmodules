
"""
.. module:: looperqueue
    :platform: Darwin, Linux, Unix, Windows
    :synopsis: Module that contains a :class:`LooperQueue` which provides a thread-safe queue for
        for the :class:`Looper` and :class:`LooperPool`.

.. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2023, Myron W Walker"
__credits__ = []


from typing import Optional

import threading
import time

from ccai.errors.exceptions import SemanticError

class ReadWriteLock:
    """
        The :class:`ReadWriteLock` implements a lock with read/write semantics that allows multiple
        readers threads to hold read access to the lock at a time or that allows a single writer to
        hold write access to the lock.

        Writers are preferred: once a writer is waiting, threads that do not already hold read
        access wait until the writer has had its turn.  All state is guarded by one condition
        variable and every release wakes all waiters so each can re-check its own condition.
    """


    def __init__(self):
        """
            Initializes the :class:`ReadWriteLock`.
        """
        self._lock = threading.Condition(threading.Lock())

        # Maps a reader thread id to the number of read holds that thread has.
        self._readers = {}
        self._writer = None
        self._writers_waiting = 0
        return

    def acquire_read(self, timeout: Optional[float]=None) -> None:
        """
            Method called by a thread to acquire read access on the :class:`ReadWriteLock`.

            :param timeout: Optional maximum seconds to wait for the lock. ``None``
                (the default) waits indefinitely.

            :raises TimeoutError: If read access was not granted within ``timeout`` seconds.
        """
        tid = threading.get_ident()
        start_time = time.time()

        def can_read():
            # A thread that already holds read access is not held back by waiting writers,
            # otherwise it would deadlock against a writer that is waiting on it.
            readable = self._writer is None and (self._writers_waiting == 0 or tid in self._readers)
            return readable

        with self._lock:
            if not self._lock.wait_for(can_read, timeout=timeout):
                now_time = time.time()
                elapsed = now_time - start_time
                errmsg = "Timeout waiting to acquire read lock. start=%d end=%d elapsed=%d" % (start_time, now_time, elapsed)
                raise TimeoutError(errmsg)

            self._readers[tid] = self._readers.get(tid, 0) + 1

        return

    def acquire_write(self, timeout: Optional[float]=None) -> None:
        """
            Method called by a thread to acquire write access on the :class:`ReadWriteLock`.

            :param timeout: Optional maximum seconds to wait for the lock. ``None``
                (the default) waits indefinitely.

            :raises TimeoutError: If write access was not granted within ``timeout`` seconds.
        """
        tid = threading.get_ident()
        start_time = time.time()

        def can_write():
            writable = self._writer is None and len(self._readers) == 0
            return writable

        with self._lock:
            # Count ourselves as waiting so new readers hold off until we have had our turn.
            self._writers_waiting += 1
            try:
                acquired = self._lock.wait_for(can_write, timeout=timeout)
            finally:
                self._writers_waiting -= 1

            if not acquired:
                # Readers that held off for us can go ahead now.
                self._lock.notify_all()

                now_time = time.time()
                elapsed = now_time - start_time
                errmsg = "Timeout waiting to acquire write lock. start=%d end=%d elapesed=%d" % (start_time, now_time, elapsed)
                raise TimeoutError(errmsg)

            self._writer = tid

        return

    def release_read(self):
        """
            Method called by a thread to release read access on the :class:`ReadWriteLock`.
        """
        tid = threading.get_ident()

        with self._lock:
            if tid not in self._readers:
                raise SemanticError("Thread id(%d) attempting to release read lock when it was not owned." % tid) from None

            self._readers[tid] -= 1
            if self._readers[tid] == 0:
                del self._readers[tid]

            self._lock.notify_all()

        return

    def release_write(self):
        """
            Method called by a thread to release write access on the :class:`ReadWriteLock`.
        """
        tid = threading.get_ident()

        with self._lock:
            if self._writer != tid:
                raise SemanticError("Thread id(%d) attempting to release write lock when it was not owned." % tid) from None

            self._writer = None

            self._lock.notify_all()

        return
