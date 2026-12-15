"""Keeps registered secrets out of log records, tracebacks included (SETTINGS-002)."""

import logging
import threading

_secrets: set[str] = set()
_lock = threading.Lock()
_installed = False


def register(secret: str) -> None:
    with _lock:
        _secrets.add(secret)
    install()


def forget(secret: str) -> None:
    with _lock:
        _secrets.discard(secret)


def redact(text: str) -> str:
    for secret in list(_secrets):
        text = text.replace(secret, "[redacted]")
    return text


def install() -> None:
    """Wrap the log-record factory once: every record is redacted at creation, whichever handler sees it."""
    global _installed
    if _installed:
        return
    _installed = True
    previous = logging.getLogRecordFactory()

    def factory(*args, **kwargs):  # type: ignore[no-untyped-def]
        record = previous(*args, **kwargs)
        if _secrets:
            record.msg = redact(record.getMessage())
            record.args = None
            if record.exc_info and record.exc_info[0] is not None:
                record.exc_text = redact(
                    logging.Formatter().formatException(record.exc_info)
                )
        return record

    logging.setLogRecordFactory(factory)
