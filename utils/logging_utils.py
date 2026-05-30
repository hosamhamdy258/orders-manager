import atexit
import logging
import queue
import threading
from logging.handlers import QueueHandler, QueueListener

_lock = threading.Lock()
_active_listener = None


class _CloseConnectionsRecord:
    """Log record that signals the listener thread to close DB connections if still opened."""

    pass


class LoggingQueue(QueueHandler):
    """Custom log queue that ensures dynamic handlers and graceful shutdown."""

    def __init__(self, handlers=None, respect_handler_level=True, drop_when_full=True):
        log_queue: queue.Queue = queue.Queue(maxsize=10_000)
        super().__init__(log_queue)
        self._handlers_config = handlers or {"root": []}
        self._respect_handler_level = respect_handler_level

    def start_listener(self):
        global _active_listener
        with _lock:
            if _active_listener is not None:
                # If the existing listener is bound to a different queue
                # (e.g. Django reloaded settings and created a new handler),
                # stop the stale listener so we can start a fresh one.
                if _active_listener.queue is self.queue:
                    return
                try:
                    _active_listener.graceful_shutdown()
                except Exception:
                    pass
                _active_listener = None

            resolved_handlers = self._resolve_handlers()
            _active_listener = CustomQueueListener(self.queue, handlers=resolved_handlers, respect_handler_level=self._respect_handler_level)
            _active_listener.start()
            atexit.register(_shutdown_listener)

    def _resolve_handlers(self):
        resolved_handlers = {}
        for logger_name, handler_names in self._handlers_config.items():
            resolved_handlers[logger_name] = [h for h in (logging.getHandlerByName(n) for n in handler_names) if isinstance(h, logging.Handler)]
        return resolved_handlers


def _shutdown_listener():
    global _active_listener
    with _lock:
        if _active_listener is None:
            return
        try:
            _active_listener.graceful_shutdown()
        except Exception:
            pass
        finally:
            _active_listener = None


class CustomQueueListener(QueueListener):
    def __init__(self, queue, handlers, respect_handler_level=True):
        super().__init__(queue, handlers, respect_handler_level=respect_handler_level)
        self.handlers = handlers

    def handle(self, record):
        if isinstance(record, _CloseConnectionsRecord):
            self._close_db_connections()
            return

        record = self.prepare(record)
        handlers = self._resolve_route(record.name)
        if handlers:
            for handler in handlers:
                if not self.respect_handler_level:
                    process = True
                else:
                    process = record.levelno >= handler.level
                if process:
                    handler.handle(record)

    def _resolve_route(self, logger_name):
        """Walk logger hierarchy to find the most specific matching route."""

        name = logger_name
        while name:
            if name in self.handlers:
                return self.handlers[name]
            if "." not in name:
                break
            name = name.rsplit(".", 1)[0]
        return self.handlers.get("root", [])

    def _close_db_connections(self):
        """Close all Django DB connections from the listener thread."""
        try:
            from django.db import connections

            connections.close_all()
        except Exception:
            pass

    def graceful_shutdown(self):
        """Drain the queue, close DB connections, then stop the listener."""
        try:
            self.queue.put_nowait(_CloseConnectionsRecord())
        except Exception:
            pass
        self.stop()
        self._close_db_connections()
