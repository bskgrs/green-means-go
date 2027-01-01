"""Long work that was cut off goes on where it stopped.

A file is either whole or not there: it is written beside its place, flushed to the disk and only
then renamed. What is found is therefore finished and is used as it is, never made again.
"""

import fcntl
import json
import os
import pickle
import secrets
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path

LIBRARIES = ("numpy", "polars", "scikit-learn", "torch")  # another version, other numbers


def write_whole(path: Path, content: bytes | Callable) -> None:
    """`content`: the bytes, or a function that writes them to the open file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(f"{path.name}.{os.getpid()}.draft")  # two processes never share one
    with draft.open("wb") as file:
        content(file) if callable(content) else file.write(content)
        file.flush()
        os.fsync(file.fileno())
    draft.replace(path)
    folder = os.open(path.parent, os.O_RDONLY)  # the new name has to outlive a power cut as well
    try:
        os.fsync(folder)
    finally:
        os.close(folder)


def keep(path: Path, value: object) -> None:
    """Protocol 5 streams large arrays; the default one holds a second copy of all of them."""
    write_whole(path, lambda file: pickle.dump(value, file, protocol=5))


def kept(path: Path) -> object:
    with path.open("rb") as file:
        return pickle.load(file)


def once(path: Path | None, make: Callable, *given) -> object:
    """`make(*given)`, or what it gave before. Without a path nothing is kept."""
    if path is None:
        return make(*given)
    if not path.exists():
        keep(path, make(*given))
    return kept(path)


@contextmanager
def alone(folder: Path) -> Iterator[None]:
    """Nobody else works in `folder` meanwhile. The lock goes with the process, however it ends."""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "lock").open("w") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(f"Another run is at work in {folder}.") from None
        yield


def begin(stamp: Path, made_by: str, *kept_in: Path) -> None:
    """Results are begun once. They go on only with the same code, data and libraries and with the
    work kept so far: without it every race would be asked again. Each folder in `kept_in` holds a
    random mark, and the stamp beside the results names them all."""
    marks = [folder / "begun" for folder in kept_in]
    if not stamp.exists():
        for mark in marks:
            if not mark.exists():
                write_whole(mark, secrets.token_hex(8).encode())
    now = {"made_by": made_by, "libraries": {name: version(name) for name in LIBRARIES},
           "kept": [mark.read_text() if mark.exists() else None for mark in marks]}
    if not stamp.exists():
        write_whole(stamp, json.dumps(now).encode())
        stamp.chmod(0o444)
    if json.loads(stamp.read_text()) != now:
        raise RuntimeError(f"{stamp.parent} was begun with other code, data, libraries or "
                           "another choice, or what it had kept is gone. Use another folder and "
                           "report both.")
