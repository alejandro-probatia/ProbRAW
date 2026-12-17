"""Observe the original file writer with JSON inputs and a supplied UTC instant."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from probraw.chart.sampling import sampleset_from_json
from probraw.profile import builder


def cgats_text(text: str) -> str:
    """Use the same rules for the descriptor and the optional metadata."""
    return builder._cgats_text(text)


def cgats_bytes(samples: dict, created_us: int) -> str:
    """Return the exact bytes emitted by write_samples_cgats as ASCII text.

    Read the original SampleSet JSON through the same entry point as export-cgats.
    CREATED is an external dependency. The epoch count preserves the full
    datetime precision, including a zero fractional part. Neither transformed
    coordinates nor preformatted values are part of the input.
    """
    class Clock:
        @staticmethod
        def now(tz=None):
            epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
            elapsed = timedelta(microseconds=created_us)
            instant = epoch + elapsed
            return instant.astimezone(tz)

    with tempfile.TemporaryDirectory(prefix="cgats-") as name:
        root = Path(name)
        source = root / "samples.json"
        source.write_text(json.dumps(samples), encoding="utf-8")
        dataset = sampleset_from_json(source)
        target = root / "export" / "samples.ti3"
        with patch.object(builder, "datetime", Clock):
            builder.write_samples_cgats(dataset, target)
        data = target.read_bytes()
        return data.decode("ascii")
