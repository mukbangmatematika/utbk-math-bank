"""Application error logging to a rotating local log file."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOGGER_NAME = "utbk"
_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def get_log_file_path(storage_dir: Path) -> Path:
    """Logs live next to storage: data/logs/app.log."""
    return (storage_dir.parent / "logs" / "app.log").resolve()


def setup_logging(storage_dir: Path) -> Path:
    """Attach a single rotating file handler (5 x 2 MB) to the 'utbk' logger."""
    log_file = get_log_file_path(storage_dir)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)

    for handler in list(logger.handlers):
        if isinstance(handler, RotatingFileHandler):
            if Path(handler.baseFilename).resolve() == log_file:
                return log_file
            logger.removeHandler(handler)
            handler.close()

    file_handler = RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter(_FORMAT))
    logger.addHandler(file_handler)
    return log_file


def tail_log(log_file: Path, lines: int = 200) -> list[str]:
    """Return the last N lines of the log file."""
    if not log_file.exists():
        return []
    with log_file.open("r", encoding="utf-8", errors="replace") as fh:
        content = fh.readlines()
    return [line.rstrip("\n") for line in content[-max(1, min(lines, 2000)):]]
