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

from threading import Condition, RLock, Semaphore

from ccai.errors.exceptions import LooperError


class LooperQueueShutdown:
    """
        The :class:`LooperShutdown` object provides a mechanism to tell :class:`Looper` threads
        the queue is shutdown and to exit.
    """

class LooperQueue:
    """
        The :class:`LooperQueue` provides an encapsulation of a queue, semaphore, and lock combination
        to be utilized and passed as one object.  Makes it easy to share the queue, semaphore, and
        lock between the :class:`LooperPool` and the :class:`Looper` threaded objects.
    """

    def __init__(self):
        """
            Creates an empty :class:`LooperQueue` instance.
        """
        self._queue = []
        self._queue_available = Semaphore(value=0)
        self._queue_lock = RLock()
        self._queue_drained = Condition(self._queue_lock)
        self._queue_shutdown = None
        return

    def push_work(self, packet: object):
        """
            Pushes a work packet for the :class:`LooperPool` threads to work on.
        """
        available = 0

        self._queue_lock.acquire()
        try:
            if self._queue_shutdown is not None:
                raise LooperError("The queue has been shutdown, no more work is allowed to be queued.") from None

            self._queue.append(packet)
            self._queue_available.release()

            available = len(self._queue)
        finally:
            self._queue_lock.release()

        return available

    def push_work_packets(self, packets: list):
        """
            Pushes a list of work packets for the :class:`LooperPool` threads to work on.
        """

        available = 0

        self._queue_lock.acquire()
        try:
            if self._queue_shutdown is not None:
                raise LooperError("The queue has been shutdown, no more work is allowed to be queued.") from None

            self._queue.extend(packets)
            if len(packets) > 0:
                # One release per packet so every packet can be popped.
                self._queue_available.release(len(packets))

            available = len(self._queue)
        finally:
            self._queue_lock.release()

        return available

    def pop(self):
        """
            Remove the next work packet from the :class:`LooperQueue` work queue.
        """
        packet= None

        self._queue_available.acquire()
        self._queue_lock.acquire()
        try:
            if len(self._queue) > 0:
                packet = self._queue.pop(0)

                if self._queue_shutdown is not None and len(self._queue) == 0:
                    self._queue_drained.notify_all()
        finally:
            self._queue_lock.release()

        return packet

    def shutdown_and_wait(self, notices: int, *, timeout: Optional[float]=None) -> bool:
        """
            Starts the queue shutdown and waits for the last work item to be removed
            from the queue.

            Appends ``notices`` :class:`LooperQueueShutdown` packets behind any queued work, one
            for each worker that should exit, refuses any further work, and then waits until every
            packet, the notices included, has been popped.  A worker that pops a notice exits its
            loop, so once the queue has drained every notified worker is on its way out.

            :param notices: The number of :class:`LooperQueueShutdown` notices to queue, normally
                            the number of workers servicing the queue.
            :param timeout: Optional maximum seconds to wait for the queue to drain. ``None``
                            (the default) waits indefinitely.

            :returns: ``True`` if the queue drained, ``False`` if the timeout expired first.
        """

        self._queue_lock.acquire()
        try:
            for _ in range(0, notices):
                self._queue.append(LooperQueueShutdown())

            if notices > 0:
                self._queue_available.release(notices)

            self._queue_shutdown = True

            rtnval = self._queue_drained.wait_for(lambda: len(self._queue) == 0, timeout=timeout)
        finally:
            self._queue_lock.release()

        return rtnval
