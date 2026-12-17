"""Recheck every byte and isolate variable fields, without accepting differences."""

import json
import sys
from collections import Counter
from pathlib import Path

from probar import save, sha, snapshot


def differences(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict) and list(a) == list(b):
        return [v for k in a for v in differences(a[k], b[k], path + "." + k)]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [
            v for x, y in zip(a, b, strict=True) for v in differences(x, y, path + "[]")
        ]
    return [] if a == b else [path]


def compare(path, case):
    p = case["python"]
    r = case["rust"]
    assert p["exit"] == r["exit"] and p["files"].keys() == r["files"].keys()
    assert p["tiff_workers"] == r["tiff_workers"]
    assert case["control"] == r
    origins = {}
    for file in ("stdout", "stderr", *p["files"]):
        stream = file in ("stdout", "stderr")
        if p[file] == r[file] if stream else p["files"][file] == r["files"][file]:
            continue

        def data(who, file=file, stream=stream):
            return (
                path / (who + "." + file if stream else who + "/" + file)
            ).read_bytes()

        left, right = data("python"), data("rust")
        if file == "stderr":
            # Keep the original digests. Attribute only the diagnostic of
            # this optional dependency, including combined worker output.
            assert (
                b'ColourUsageWarning: "Matplotlib" related API features are not available'
                in left
            )
            assert left.endswith(right)
            if right:
                left = left[: -len(right)]
            lines = left.decode("utf-8").splitlines()
            assert lines and all(
                'ColourUsageWarning: "Matplotlib" related API features are not available'
                in line
                or "colour-science.org/installation-guide" in line
                or line.strip() == "warn(*args, **kwargs)"
                for line in lines
            )
            origins[file] = ["Matplotlib"]
            continue
        assert stream or file.endswith(".json"), file
        fields = differences(json.loads(left), json.loads(right))
        assert fields, (path.name, file)
        if file.endswith(".proof.json"):
            assert set(fields) == {
                ".generated_at_utc",
                ".signature.signed_payload_sha256",
                ".signature.value",
            }
        elif file.endswith(".dng.probraw.json"):
            assert set(fields) == {
                ".created_at",
                ".updated_at",
                ".outputs[].rendered_at",
            }
        else:
            assert file in ("stdout", "output/batch_manifest.json")
            assert set(fields) == {".entries[].proof_sha256"}
        origins[file] = fields
    return origins


def inspect(root, checks):
    results = json.loads((root / "batch.json").read_bytes())
    assert sha(root / "test.pub") == results["public_key"]
    for name, row in results["cases"].items():
        folder = root / name
        assert row == json.loads((folder / "result.json").read_bytes())
        for who in ("rust", "python", "control"):
            info = row[who]
            for stream in ("stdout", "stderr"):
                assert sha(folder / (who + "." + stream)) == info[stream]
            assert snapshot(folder / who) == {**row["inputs"], **info["files"]}
        if checks:
            row["differences"] = compare(folder, row)
        else:
            row["differences"] = None
    return results


def main(base, out, additional):
    out.mkdir(parents=True)
    for name in ("antes", "actual", *additional):
        result = inspect(base / name, name != "antes")
        save(out / (name + ".json"), result)
        cases = list(result["cases"].values())
        files = Counter(Path(f).suffix for row in cases for f in row["rust"]["files"])
        print(
            name,
            len(cases),
            "exactos",
            sum(v["python"] == v["rust"] for v in cases),
            "con reloj de control",
            sum(v["control"] == v["rust"] for v in cases),
            "TIFF",
            files[".tiff"],
            "firmas",
            sum(len(v["verified"]) for v in cases),
        )


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Ejecutar Python sin -O")
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
