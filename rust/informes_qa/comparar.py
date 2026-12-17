"""Compara el texto de los paneles con los archivos y los flujos completos de consola."""

import hashlib
import json
import sys
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(beta, previous, after, console, output):
    report = {}
    for case in ["tres", "inversa", "sin_media", "empate", "métricas", "repetir"]:
        reference = (beta / (case + "-output.txt")).read_bytes()
        other = (previous / (case + "-detail.txt")).read_bytes()
        current = (after / (case + "-output.txt")).read_bytes()
        assert current == reference
        assert (
            json.dumps(json.loads(reference), ensure_ascii=False, indent=2).encode()
            == reference
        )
        doc = json.loads(reference)
        raw = (console / case / "rust/resultado.json").read_bytes()
        assert json.loads(raw) == doc
        streams = {}
        for key in ("stdout", "stderr", "resultado.json"):
            payload = (console / case / "rust" / key).read_bytes()
            assert payload == (console / case / "python" / key).read_bytes()
            streams[key] = sha(payload)
        old = json.loads(other)
        fields = []

        def changed(a, b, path="", fields=fields):
            if a == b:
                return
            if isinstance(a, dict) and isinstance(b, dict):
                assert a.keys() == b.keys()
                for k in a:
                    changed(a[k], b[k], path + "." + k if path else k)
            elif isinstance(a, list) and isinstance(b, list):
                for i, (x, y) in enumerate(zip(a, b, strict=True)):
                    changed(x, y, f"{path}[{i}]")
            else:
                assert (
                    path.endswith(("report_path", "baseline_report"))
                    and a.replace("/", "\\") == b
                )
                fields.append(path)

        changed(old, doc)

        def label(x):
            return x["label"] if x else None

        report[case] = {
            "before": sha(other),
            "current": sha(current),
            "reference": sha(reference),
            "cli": streams,
            "before_differences": fields,
            "order": [d["label"] for d in doc["sessions"]],
            "baseline": Path(doc["baseline_report"]).name,
            "best": label(doc["best_validation_mean_delta_e2000"]),
            "worst": label(doc["worst_validation_mean_delta_e2000"]),
            "counts": doc["status_counts"],
            "deltas": [
                [
                    v["status_changed"],
                    v["new_failed_checks"],
                    v["resolved_failed_checks"],
                    v["validation_mean_delta_e2000_delta"],
                ]
                for v in doc["deltas_vs_baseline"]
            ],
        }
    with output.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 6:
        raise SystemExit("BETA ANTERIOR ACTUAL CONSOLA SALIDA.json")
    run(*(Path(k) for k in sys.argv[1:]))
