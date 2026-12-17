"""Allow short Windows delays closing a just-finished worker's directory.
No retries of application code, changed comparisons or excluded bytes.
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths

base_fields = paths.explain


def fields(case, name):
    if name not in {"generic", "parallel", "batch-nef", "jpeg"}:
        return base_fields(case, name)
    result = []
    for path in (case / "python").rglob("*.json"):
        local = path.relative_to(case / "python")
        other = case / "rust" / local
        if other.is_file() and path.read_bytes() != other.read_bytes():
            changes = paths.changed_fields(
                json.loads(path.read_bytes()), json.loads(other.read_bytes())
            )
            result.extend(
                local.as_posix() + (c or ".serialization")
                for c in (changes or [".serialization"])
            )
    return result


paths.explain = fields
rename = Path.rename


def wait_for_close(self, target):
    for attempt in range(12):
        try:
            return rename(self, target)
        except PermissionError as error:
            if (
                getattr(error, "winerror", None) != 5
                or attempt == 11
                or Path(target).exists()
            ):
                raise
            time.sleep(0.25)


if __name__ == "__main__":
    Path.rename = wait_for_close
    try:
        paths.main()
    finally:
        Path.rename = rename
