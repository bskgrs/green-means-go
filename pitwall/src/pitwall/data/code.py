"""Which code, season files and data made a cached file."""

import hashlib
from pathlib import Path

import pitwall


def fingerprint(root: Path, seasons: Path) -> str:
    """Changes with any code that forecasts, any season file and any raw table."""
    code = Path(pitwall.__file__).parent
    files = [*code.glob("*.py"), *(f for part in ("data", "models", "sim") for f in
                                   (code / part).glob("*.py")),
             *(code / "exam" / f"{name}.py" for name in ("questions", "record", "walk")),
             *seasons.glob("*.toml")]
    files += root.glob("raw/*/*.parquet")
    return hashlib.sha256(b"".join(f.read_bytes() for f in sorted(files))).hexdigest()[:16]
