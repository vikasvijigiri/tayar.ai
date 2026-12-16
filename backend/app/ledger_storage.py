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


def _read_snapshot(path: Path) -> bytes:
    """Read only a regular ledger file; never follow an attacker-created link."""
    if not path.exists() and not path.is_symlink():
        raise FileNotFoundError(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Ledger snapshot path is not a regular file")
    with path.open("rb") as stream:
        return stream.read(10_000_001)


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
            if _read_snapshot(target) != blob:
                raise ValueError("Immutable snapshot conflict") from None
        try:
            dir_fd = os.open(directory, os.O_RDONLY)
        except OSError:
            # Windows does not support opening directories as fsync handles;
            # the file itself was already flushed above. Linux/macOS retain
            # the directory-entry durability guarantee and fail closed.
            if os.name != "nt":
                raise
        else:
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
    finally:
        os.unlink(name)
    return target


def load(directory: Path, key: bytes, generation: int, digest: str) -> list[dict]:
    target = snapshot_path(directory, generation, digest)
    blob = _read_snapshot(target)
    return verify(blob, key, generation, digest)
