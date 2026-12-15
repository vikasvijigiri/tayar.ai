"""Immutable signed snapshot persistence on an independently mounted filesystem."""
import os
import re
import tempfile
from pathlib import Path

from app.restore_ledger import verify


def snapshot_path(directory: Path, generation: int, digest: str) -> Path:
    if type(generation) is not int or generation < 1 or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid snapshot identifier")
    if not directory.is_dir():
        raise ValueError("Ledger volume unavailable")
    return directory / f"{generation}-{digest}.ledger"


def persist(directory: Path, blob: bytes, key: bytes, generation: int, digest: str) -> Path:
    verify(blob, key, generation, digest)
    target = snapshot_path(directory, generation, digest)
    fd, name = tempfile.mkstemp(dir=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(blob)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(name, target)
        except FileExistsError:
            if target.read_bytes() != blob:
                raise ValueError("Immutable snapshot conflict") from None
        dir_fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    finally:
        os.unlink(name)
    return target


def load(directory: Path, key: bytes, generation: int, digest: str) -> list[dict]:
    target = snapshot_path(directory, generation, digest)
    with target.open("rb") as stream:
        blob = stream.read(10_000_001)
    return verify(blob, key, generation, digest)
