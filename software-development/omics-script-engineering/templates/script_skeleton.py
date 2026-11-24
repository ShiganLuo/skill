#!/usr/bin/env python3
"""One-line summary of what the script does.

Longer description: inputs, what is produced, and any data-format notes.

Self-contained by design: works unchanged under Omics/src/ AND under
modules/<tool>/bin/ (modules.md 脚本撰写规范 #0 — a module bin script
imports nothing from outside its own module directory). setup_logger
below is copied verbatim from src/common/util/LogUtil.py; an Omics/src/
script may instead import it via the sys.path bootstrap.

Usage:
    python script_name.py -i table.tsv -o results/ -l log/script.log
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import List, Optional, Sequence, TextIO

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
DEFAULT_RETRIES = 3
BACKOFF_BASE = 10
BACKOFF_MAX = 300


# Copied verbatim from src/common/util/LogUtil.py — module bin scripts are
# self-contained (modules.md 脚本撰写规范 #0), so no src.common import.
def setup_logger(
    logger_name: str,
    level: int = logging.INFO,
    log_file: Optional[str] = None,
    stream: Optional[TextIO] = None,
) -> logging.Logger:
    """Create and configure a logger with stream/file handlers.

    Parameters
    ----------
    logger_name : str
        Logger name.
    level : int, default=logging.INFO
        Logging level.
    log_file : Optional[str], default=None
        Optional log file path. If provided, file logging is enabled.
    stream : Optional[TextIO], default=None
        Console output stream for the stream handler. None keeps the
        logging default (sys.stderr); pass sys.stdout to log to stdout.

    Returns
    -------
    logging.Logger
        Configured logger instance.
    """
    logger = logging.getLogger(logger_name)
    logger.propagate = True
    logger.setLevel(level)
    logger.handlers.clear()

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler(stream)
    stream_handler.setLevel(level)
    stream_handler.setFormatter(fmt)
    logger.addHandler(stream_handler)

    return logger


logger = setup_logger("ScriptName", stream=sys.stdout)


# ---------------------------------------------------------------------------
# Core functions (pure logic, no CLI concerns)
# ---------------------------------------------------------------------------
def do_work(item: str, retries: int = DEFAULT_RETRIES) -> bool:
    """Process one item with retries.

    Parameters
    ----------
    item : str
        Unit of work.
    retries : int
        Maximum attempts (exponential backoff between attempts).

    Returns
    -------
    bool
        True on success, False if all attempts failed.
    """
    raise NotImplementedError


# ---------------------------------------------------------------------------
# argparse
# ---------------------------------------------------------------------------
def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="script_name.py",
        description="...",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("-i", "--input", type=Path, required=True, help="input table")
    p.add_argument("-o", "--outdir", type=Path, required=True, help="output directory")
    p.add_argument("-l", "--log", type=Path, default=None,
                   help="log file path (default: log to stdout)")
    p.add_argument("-r", "--retries", type=int, default=DEFAULT_RETRIES, help="max attempts per item")
    p.add_argument("-n", "--dry-run", action="store_true", help="only log the plan")
    return p.parse_args(argv)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main(argv: Optional[Sequence[str]] = None) -> int:
    global logger
    args = parse_args(argv)
    if args.log is not None:
        # setup_logger does not mkdir; the call site owns parent creation.
        args.log.parent.mkdir(parents=True, exist_ok=True)
    logger = setup_logger("ScriptName", log_file=str(args.log) if args.log else None,
                          stream=sys.stdout)
    logger.info(f"Command: {' '.join(sys.argv)}")

    if args.dry_run:
        logger.info("[DRY-RUN] nothing executed")
        return 0

    failed: List[str] = []
    # ... run do_work per item, collect failures ...
    if failed:
        failed_file = args.outdir / "failed.txt"
        args.outdir.mkdir(parents=True, exist_ok=True)
        with open(failed_file, "w", encoding="utf-8") as fh:
            fh.write("\n".join(sorted(failed)) + "\n")
        logger.error(f"{len(failed)} items failed; list: {failed_file}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
