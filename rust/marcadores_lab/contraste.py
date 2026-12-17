"""Independent RGB -> Lab and CIEDE2000 replay using the packaged source profile."""

import ctypes as c
import hashlib
import json
import math
import sys
from pathlib import Path

Triple = c.c_double * 3
ptr = c.c_void_p
uint = c.c_uint32
dll = c.CDLL("liblcms2.so.2")


def function(name, result, *args):
    call = getattr(dll, name)
    call.argtypes = args
    call.restype = result
    return call


open_profile = function("cmsOpenProfileFromMem", ptr, ptr, uint)
open_lab = function("cmsCreateLab4Profile", ptr, ptr)
create = function("cmsCreateTransform", ptr, ptr, uint, ptr, uint, uint, uint)
apply = function("cmsDoTransform", None, ptr, ptr, ptr, uint)
close = function("cmsCloseProfile", c.c_int, ptr)
release = function("cmsDeleteTransform", None, ptr)
de00 = function(
    "cmsCIE2000DeltaE", c.c_double, ptr, ptr, c.c_double, c.c_double, c.c_double
)


def check(state, transform, profile):
    values = []
    for row in state["rows"]:
        assert row["icc_sha256"] == profile
        lab = Triple()
        apply(transform, Triple(*row["rgb"]), lab, 1)
        values.append(list(lab))

    def metrics(values):
        reference = [
            p
            for p, row in zip(values, state["rows"], strict=True)
            if row["group"] == state["reference"]
        ]
        center = [math.fsum(a) / len(reference) for a in zip(*reference)]
        expected = []
        for lab in values:
            delta = de00(Triple(*lab), Triple(*center), 1, 1, 1)
            dc = math.hypot(*lab[1:]) - math.hypot(*center[1:])
            expected.append(
                [f"{math.dist(lab, center):.2f}", f"{delta:.2f}", f"{dc:+.2f}"]
            )
        return expected

    return {
        "lab": values,
        "converted": metrics(values),
        "expected": metrics([row["lab"] for row in state["rows"]]),
    }


def calculate(folder, profile, output):
    data = profile.read_bytes()
    signature = hashlib.sha256(data).hexdigest()
    src = open_profile(data, len(data))
    dst = open_lab(None)
    assert src and dst
    try:
        # TYPE_RGB_DBL -> TYPE_Lab_DBL. Relative colorimetric, no cache/optimizer.
        floating = (1 << 22) | (3 << 3)
        transform = create(
            src, floating | (4 << 16), dst, floating | (10 << 16), 1, 0x140
        )
        assert transform
        try:
            report = {
                "lcms": dll.cmsGetEncodedCMMversion(),
                "icc": signature,
                "runs": {},
            }
            for key in ("actual", "beta", "anterior"):
                for kind in ("tiff", "nef"):
                    name = f"{key}-{kind}"
                    content = (folder / (name + ".json")).read_bytes()
                    states = json.loads(content)["states"]
                    expected = {
                        k: check(s, transform, signature) for k, s in states.items()
                    }
                    report["runs"][name] = {
                        "sha256": hashlib.sha256(content).hexdigest(),
                        "states": expected,
                    }
                    mismatch = {
                        k: sum(
                            x != y
                            for a, b in zip(
                                expected[k]["expected"], s["table"], strict=True
                            )
                            for x, y in zip(a, b[12:], strict=True)
                        )
                        for k, s in states.items()
                    }
                    error = max(
                        abs(x - y)
                        for k, s in states.items()
                        for p, q in zip(expected[k]["lab"], s["rows"], strict=True)
                        for x, y in zip(p, q["lab"], strict=True)
                    )
                    print(
                        folder.name,
                        name,
                        error,
                        {k: v for k, v in mismatch.items() if v},
                    )
        finally:
            release(transform)
    finally:
        close(src)
        close(dst)
    with output.open("x", encoding="utf8", newline="\n") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("RESULTADOS PERFIL PROCESADO")
    calculate(*map(Path, sys.argv[1:]))
