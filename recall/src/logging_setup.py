"""
Shared logger configuration.

Why: print() gives no timestamps, no severity levels, and no way to
turn noise down in production. A real logger fixes all three and
makes debugging a bad answer (which chunk was retrieved, which embed
call failed) possible after the fact instead of only live in a terminal.
"""

import logging


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        # Already configured (e.g. imported twice) — don't duplicate handlers.
        return logger

    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger
