"""File-return adapter for write_samples_cgats, whose Python return value is None.

The original writes the current UTC time. Inject that input only for the duration
of a call, so that the complete file, including CREATED, is compared byte for
byte. The XYZ rows accompany the samples for the Rust formatter's dependency on
the colour conversion. The Python writer still converts every Lab value itself.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import tempfile
from unittest.mock import patch

from probraw.core.models import PatchSample, SampleSet
from probraw.profile import builder


def cgats_text(text: str) -> str:
    return builder._cgats_text(text)


def cgats_bytes(samples: SampleSet, created: str, xyz: list[list[float]]) -> str:
    """Write a real TI3 to an empty temporary directory and return its ASCII bytes."""
    class Clock:
        @staticmethod
        def now(tz=None):
            return datetime.fromisoformat(created).astimezone(tz)

    with tempfile.TemporaryDirectory() as folder:
        dest = Path(folder) / "nested" / "patches.ti3"
        with patch.object(builder, "datetime", Clock):
            builder.write_samples_cgats(samples, dest)
        return dest.read_bytes().decode("ascii")
