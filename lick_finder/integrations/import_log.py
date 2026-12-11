"""The log of a database import: to the console and to
`<data dir>/logs/db_import_<YYYYMMDD_HHMMSS>.log`. Old logs are kept."""

import logging
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

log = logging.getLogger("lick_finder.db_import")


@contextmanager
def import_log(data_dir: Path, name: str) -> Iterator[logging.Logger]:
    """Log the run called `name`: its start and end, and any error in full."""
    folder = Path(data_dir) / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"db_import_{datetime.now():%Y%m%d_%H%M%S}.log"
    to_file = logging.FileHandler(path, encoding="utf-8")
    to_file.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    to_out = logging.StreamHandler(sys.stdout)  # progress and counts
    to_out.addFilter(lambda record: record.levelno < logging.WARNING)
    to_err = logging.StreamHandler(sys.stderr)  # refusals and errors
    to_err.setLevel(logging.WARNING)
    handlers = [to_file, to_out, to_err]
    for handler in handlers[1:]:
        handler.setFormatter(logging.Formatter("%(message)s"))
    log.setLevel(logging.INFO)
    log.propagate = False
    for handler in handlers:
        log.addHandler(handler)
    try:
        log.info("%s: started", name)
        yield log
        log.info("%s: finished", name)
    except Exception:
        log.exception("%s: failed", name)
        raise
    finally:
        for handler in handlers:
            log.removeHandler(handler)
            handler.close()
