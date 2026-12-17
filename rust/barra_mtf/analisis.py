"""Keep raw hashes and diagnose the actual clipboard, overwrite and CSV exports."""

import csv
import hashlib
import io
import json
import sys
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rows(data):
    # Count the extra CR separately. Keep the original bytes for direct comparison.
    text = data.replace(b"\r\r\n", b"\r\n").decode("utf8")
    return list(csv.reader(io.StringIO(text, newline="")))


def capture(path):
    result = {}
    for side in ("python", "rust"):
        data = result[side] = {}
        for case in ("medida", "cambio", "mapeo"):
            for p in sorted((path / case).glob(side + "-*.txt")):
                raw = p.read_bytes()
                report = data[case + "/" + p.stem.split("-", 1)[1]] = {
                    "sha256": sha(raw),
                    "bytes": len(raw),
                }
                if not raw:
                    continue
                value = json.loads(raw)
                s = value["summary"]
                stamp = s["measured_at"]
                report.update(
                    {k: s[k] for k in ("roi", "pixel_pitch_um", "measured_at", "mtf50")}
                )
                report["curves"] = {
                    k: sha(json.dumps(v, ensure_ascii=False).encode())
                    for k, v in value["curves"].items()
                }
                assert raw.count(stamp.encode()) == 1
                report["except_time"] = sha(raw.replace(stamp.encode(), b"<time>"))
        for tag in ("rechazar", "aceptar", "original"):
            raw = (path / "destino" / (side + "-" + tag + ".bin")).read_bytes()
            data["destino/" + tag] = {
                "sha256": sha(raw),
                "bytes": len(raw),
                "csv": raw.startswith(b"section,index,x,y,key,value"),
            }
        for tag in ("exportar", "datos"):
            raw = (path / "medida" / (side + "-" + tag + ".bin")).read_bytes()
            records = rows(raw)
            (row,) = [
                r for r in records if r[0] == "summary" and r[-2] == "measured_at"
            ]
            stamp = json.loads(row[-1])
            assert raw.count(stamp.encode()) == 1
            data["csv/" + tag] = {
                "sha256": sha(raw),
                "bytes": len(raw),
                "extra_cr": raw.count(b"\r\r\n"),
                "crlf": raw.count(b"\r\n"),
                "count": len(records),
                "measured_at": stamp,
                "except_time_and_cr": sha(
                    raw.replace(b"\r\r\n", b"\r\n").replace(stamp.encode(), b"<time>")
                ),
            }
    for tag in ("exportar", "datos"):
        beta, actual = [
            rows((path / "medida" / (side + "-" + tag + ".bin")).read_bytes())
            for side in ("python", "rust")
        ]
        result[tag] = [
            [i, a[0], a[-2]]
            for i, (a, b) in enumerate(zip(beta, actual, strict=True), 1)
            if a != b
        ]
    return result


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        raise SystemExit("DIRECTORIO DE RECORRIDOS")
    print(json.dumps(capture(Path(sys.argv[1])), indent=2))
