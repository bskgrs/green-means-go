"""Which code, season files and data made a cached file."""

import hashlib
from pathlib import Path

import pitwall


def fingerprint(root: Path, seasons: Path, *more: str, whole: bool = False) -> str:
    """Changes with any code that forecasts, any season file and any raw table.

    `more` names further modules of `exam` that made the file; `whole` takes every module.
    """
    code = Path(pitwall.__file__).parent
    files = [*code.rglob("*.py")] if whole else [
        *code.glob("*.py"),
        *(f for part in ("data", "models", "sim") for f in (code / part).glob("*.py")),
        *(code / "exam" / f"{name}.py" for name in (
            "questions", "record", "resume", "run", "select", "walk", *more))]
    files += seasons.glob("*.toml")
    files += root.glob("raw/*/*.parquet")
    return hashlib.sha256(b"".join(f.read_bytes() for f in sorted(files))).hexdigest()[:16]
