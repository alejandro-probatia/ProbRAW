"""Compare ICC validation using the sRGB profile installed with Argyll."""
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from PIL import ImageCms
from probraw.cli import main
from probraw.core.external import external_tool_path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "rust/app/target/debug" / ("probraw-local.exe" if os.name == "nt" else "probraw-local")


def cases():
    rng = random.Random(8036587)
    samples = []
    for n in range(1, 137):
        samples.append(dict(patch_id=f"á-{n}", measured_rgb=[rng.random() for _ in range(3)],
                            reference_rgb=None, reference_lab=[rng.uniform(0, 100), rng.uniform(-115, 115),
                                                              rng.uniform(-119, 119)],
                            excluded_pixel_ratio=0, saturated_pixel_ratio=0))
        if n in (1, 2, 3, 4, 5, 6, 8, 13, 24, 40, 64, 120, 127, 128, 129, 136):
            yield samples.copy()
    yield [dict(samples[0], reference_lab=None)]
    yield [dict(samples[0], measured_rgb=[0, 0, 0], reference_lab=[0, 0, 0]),
           dict(samples[1], measured_rgb=[1, 1, 1], reference_lab=[100, 0, 0]),
           dict(samples[2], measured_rgb=[1e-5, .99999999991, .5])]


def verify():
    assert external_tool_path("xicclu") or external_tool_path("icclu")
    tool = Path(external_tool_path("xicclu") or external_tool_path("icclu")).resolve()
    roots = [tool.parents[1] / "ref", tool.parents[1] / "share/color/argyll/ref",
             tool.parents[1] / "share/argyll/ref", Path("/usr/share/color/argyll/ref"),
             Path("/usr/share/argyll/ref"), Path("/usr/share/color/icc/argyll")]
    profile = next((p / "sRGB.icm" for p in roots if (p / "sRGB.icm").is_file()), None)
    if not profile:
        raise SystemExit("Install the Argyll reference profiles for this test")
    data = profile.read_bytes()
    outputs = 0
    with tempfile.TemporaryDirectory(prefix="probraw-icc-") as tmp, chdir(tmp):
        Path("sRGB.icc").write_bytes(data)
        inputs = list(cases())
        for i, rows in enumerate([*inputs, inputs[0]], 1):
            if i > len(inputs):
                Path("sRGB.icc").write_bytes(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
            samples = dict(chart_name="Carta", chart_version="test", illuminant="D50", samples=rows)
            Path("data.json").write_text(json.dumps(samples), encoding="utf-8")
            args = ["validate-profile", "--profile", "sRGB.icc", "data.json", "--out", "result.json"]
            path = Path("result.json")
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                code = main(args)
            expected = path.read_bytes() if path.exists() else None
            path.unlink(missing_ok=True)
            env = dict(os.environ, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG="log")
            native = subprocess.run([BIN, *args], env=env, capture_output=True,
                                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            if native.returncode != code:
                raise AssertionError((i, native.returncode, native.stderr[:240], err.getvalue()[:240]))
            for stream, actual in [(out.getvalue(), native.stdout), (err.getvalue(), native.stderr)]:
                ref = stream.replace("\n", os.linesep).encode()
                if ref != actual:
                    pos = next((j for j, pair in enumerate(zip(ref, actual)) if pair[0] != pair[1]),
                               min(len(ref), len(actual)))
                    raise AssertionError((i, pos, ref[max(0, pos-60):pos+60], actual[max(0, pos-60):pos+60]))
            assert not Path("log").read_bytes()
            assert (path.read_bytes() if path.exists() else None) == expected
            outputs += int(expected is not None)
            path.unlink(missing_ok=True)
        assert outputs in (17, 18)  # Argyll's ICC v4 support depends on the build
        print(f"ICC: {i} exact native cases, {outputs} complete reports, {i - outputs} errors")


if __name__ == "__main__":
    verify()
