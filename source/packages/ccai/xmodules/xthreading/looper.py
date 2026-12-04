"""
.. module:: looper
    :platform: Darwin, Linux, Unix, Windows
    :synopsis: Module that contains a Looper for repeating a loop function useful
        for repeated, work packet or queue processing.

.. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2023, Myron W Walker"
__credits__ = []


from typing import Optional

from threading import Event, Thread

from ccai.errors.exceptions import AbstractMethodError, LooperError

from ccai.xmodules.xthreading.looperqueue import LooperQueue, LooperQueueShutdown

class Looper:
    """
        The :class:`Looper` is the worker thread for the :class:`LooperPool` object.
    """

    def __init__(self, queue:LooperQueue, name: Optional[str]=None, group: Optional[str]=None, daemon:Optional[bool]=None, **kwargs):
        """
            Initializes the :class:`Looper` with the queue it will service.

            :param queue: The :class:`LooperQueue` providing work items.
            :param name: Optional thread name.
            :param group: Optional thread group identifier.
            :param daemon: ``True`` if the thread is a daemon.
        """
        self._name = name
        self._group = group
        self._kwargs = kwargs
        self._daemon = daemon

        self._running = False
        self._thread = None

        self._queue = queue

        self._exit_gate = None

        return

    def start(self):
        """
            Method for starting the looper.
        """
        self._exit_gate = Event()

        start_gate = Event()
        start_gate.clear()

        self._thread = Thread(target=self._loop_entry, name=self._name,
            args=(start_gate, self._queue), kwargs=None, daemon=self._daemon)

        self._thread.start()

        # Wait for the thread to start before we let the start method to return
        start_gate.wait()

        return

    def thread_get_name(self):
        """
            Returns the underlying thread name.
        """
        return self._thread.name

    def thread_set_name(self, name):
        """
            Sets the underlying thread name.
        """
        self._thread.name = name
        return

    def join(self, timeout: Optional[float]=None) -> None:
        """
            Method to join the looper thread, the same as :meth:`threading.Thread.join`.

            :param timeout: Optional maximum seconds to wait for the thread to end. ``None``
                (the default) waits indefinitely.
        """
        if self._thread is None:
            raise LooperError("Looper: join called before Looper was started.") from None

        self._thread.join(timeout=timeout)
        return

    def wait_for_exit(self, timeout: Optional[float]=None) -> bool:
        """
            Method to wait for the looper thread to exit.

            :param timeout: Optional maximum seconds to wait. ``None`` (the default) waits indefinitely.

            :returns: ``True`` if the looper has exited, ``False`` if the timeout expired first.
        """
        if self._exit_gate is None:
            raise LooperError("Looper: wait_for_exit called before Looper was started.") from None

        rtnval = self._exit_gate.wait(timeout=timeout)
        return rtnval

    def loop(self, packet) -> bool: # pylint: disable=no-self-use
        """
            Method that is overloaded by derived classes in order to implement a work loop.
        """
        raise AbstractMethodError("Looper: _loop must be overloaded by derived classes.") from None

    def _loop_entry(self, start_gate: Event, queue: LooperQueue):
        """
            Protected method that serves as the thread target and that drives
            the work loop.
        """
        self._exit_gate.clear()

        self._running = True
        start_gate.set()

        try:
            while True:

                packet = queue.pop()

                # If we pop a LooperQueueShutdown from the queue
                # the queue is shut down and we should exit
                if isinstance(packet, LooperQueueShutdown):
                    break

                # We may have been woken up so we can exit
                if packet is None or not self._running:
                    break

                self.loop(packet)

                # end while True
        finally:
            # Open the exit gate however the loop ends so 'wait_for_exit' never waits on a
            # thread that is gone.  Exceptions raised by 'loop' still propagate.
            self._running = False
            self._exit_gate.set()

        return
