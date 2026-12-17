"""Verify the stored files, the six curves, real timestamps and whole window pixels."""

import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from recuperacion.auditar import compare


def digest(data):
    return hashlib.sha256(data).hexdigest()


def content(value):
    return digest(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    )


def summarize(summary):
    # The source path is private. Keep its exact hash to detect path separator
    # differences and show only the known filename of the generated TIFF.
    source = summary["source"]
    fields = {k: v for k, v in summary.items() if k not in ("source", "measured_at")}
    return {
        "source": digest(source.encode()),
        "filename": source.replace("\\", "/").rsplit("/", 1)[1],
        "measured_at": summary["measured_at"],
        "fields": fields,
        "values": content(fields),
    }


def clipboard(file):
    raw = file.read_bytes()
    item = {"bytes": digest(raw)}
    if raw:
        data = json.loads(raw)
        summary = data["summary"]
        item.update(summarize(summary))
        item["except_time"] = digest(
            raw.replace(summary["measured_at"].encode(), b"$TIME")
        )
        item["curves"] = {
            name: {"count": len(samples), "hash": content(samples)}
            for name, samples in data["curves"].items()
        }
    return item


def series_point(section, x, y, extra, value, pitch):
    # Reconstruct the JSON point from a serialized row, including the physical
    # axis that is implicit for the extended MTF series in the six-column CSV.
    if section in ("esf", "lsf"):
        assert not extra and not value
        return {
            "distance_px": float(x),
            "signal" if section == "esf" else "derivative": float(y),
        }
    if section in ("mtf", "mtf_extended"):
        frequency = float(x)
        assert pitch == 4.0
        result = {
            "frequency_cycles_per_pixel": frequency,
            "modulation": float(y),
            "frequency_lp_per_mm": frequency * (1000 / pitch),
        }
        if section == "mtf":
            assert extra == "frequency_lp_per_mm" and float(value) == result[extra]
        else:
            assert extra == "post_nyquist" and value == str(frequency > 0.5)
            result[extra] = value == "True"
        return result
    assert (
        section in ("chromatic_aberration", "chromatic_aberration_pixels")
        and extra == "rgb"
    )
    rgb = json.loads(value)
    assert set(rgb) == {"red", "green", "blue"}
    result = {"distance_px": float(x), **rgb}
    if section == "chromatic_aberration":
        result["difference"] = float(y)
    else:
        assert not y
    return result


def written(file):
    raw = file.read_bytes()
    item = {"bytes": digest(raw)}
    if not raw.startswith(b"section,"):
        return item
    item["double_cr"] = raw.count(b"\r\r\n")
    item["empty"] = sum(
        1 for line in csv.reader(io.StringIO(raw.decode(), newline="")) if not line
    )
    rows = raw.replace(b"\r\r\n", b"\r\n")
    lines = list(csv.reader(io.StringIO(rows.decode(), newline="")))
    assert lines.pop(0) == ["section", "index", "x", "y", "key", "value"]
    assert all(len(line) == 6 for line in lines)
    fields = {
        key: json.loads(value)
        for section, _, _, _, key, value in lines
        if section == "summary"
    }
    item.update(summarize(fields))
    item["records"] = 1 + len(lines)
    time = fields["measured_at"].encode()
    item["except_time"] = digest(raw.replace(time, b"$TIME"))
    item["except_time_and_eol"] = digest(rows.replace(time, b"$TIME"))
    series = {}
    for section, index, x, y, extra, value in lines:
        if section == "summary":
            assert not x and not y and not index
            continue
        points = series.setdefault(section, [])
        assert int(index) == len(points)
        points.append(
            series_point(section, x, y, extra, value, fields["pixel_pitch_um"])
        )
    item["samples"] = {name: len(points) for name, points in series.items()}
    item["curves"] = {
        name: {"count": len(points), "hash": content(points)}
        for name, points in series.items()
    }
    return item


def collect(folder):
    run = json.loads((folder / "ensayo.json").read_bytes())
    run["windows"] = {}
    for item in run["plan"]:
        label = item["label"]
        run["windows"][label] = compare(folder, label + ".png")
        for side in ("python", "rust"):
            state = run[side]["states"][label]
            name = side + "-" + label
            copy = folder / (name + ".txt")
            out = folder / (name + ".bin")
            if copy.exists():
                state["clipboard"] = clipboard(copy)
            if out.exists():
                state["written"] = written(out)
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    for name in ("panel", "medida", "cambio", "mapeo", "destino"):
        data = {"current": collect(args.folder / ("caso-" + name))}
        if args.previous:
            data["previous"] = collect(args.previous / ("base-" + name))
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        assert not any(
            token in text
            for token in (
                "Users\\",
                "/home/",
                "REPOSITORIOS",
                "AppData",
                "/mnt/",
                "/tmp/",
            )
        )
        (args.out / (name + ".json")).write_text(text, encoding="utf-8", newline="\n")
        for kind, run in data.items():
            windows = run["windows"]
            print(
                name,
                kind,
                len(windows),
                [k for k, v in windows.items() if not v.get("different", 1)],
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    main()
