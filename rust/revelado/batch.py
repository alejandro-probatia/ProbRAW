"""Exercise both states of the batch adjustments checkbox with a local TSA."""

import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

import tifffile

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST / "signing"))
import gui


def build():
    template = (RUST / "functional/actions.inc").read_text("utf8")
    prefix = template[: template.index("    tabs->setCurrentIndex(1);")]
    code = (RUST / "signing/dialog.inc").read_text("utf8")
    marker = "    colors.ev->setValue(-25);"
    assert code.count(marker) == 1
    code = code.replace(marker, (HERE / "batch.inc").read_text("utf8"))
    with tempfile.TemporaryDirectory() as temp:
        (Path(temp) / "actions.inc").write_text(prefix + code, encoding="utf8")
        gui.probe.HERE = Path(temp)
        gui.probe.compile_probe()


def test(base):
    base.mkdir(parents=True, exist_ok=False)
    _, _, info = gui.identity()
    info.update(probe_sha256=gui.sha(gui.probe.PROBE), cases={})
    with gui.authority(base) as server:
        for label, enabled in (("on", True), ("off", False)):
            # Use two separate sessions with identical inputs and identical edits.
            os.environ["QA_BATCH_EDITS"] = label
            dest = base / label
            case = gui.case(dest, False, server)
            assert case["delegations"] == 0 and case["originals_unchanged"]
            image = dest / "results/batch/02.tiff"
            obj = json.loads(Path(str(image) + ".probraw.proof.json").read_bytes())
            render = obj["process"]["render_settings"]
            flags = render["render_adjustments"]
            assert render["context"]["apply_adjustments"] is enabled
            assert flags["applied"] is enabled
            if not enabled:
                assert flags == {"applied": False}
            loaded = tifffile.imread(image)
            baseline = tifffile.imread(dest / "results/raw.tiff")
            if enabled:
                assert loaded.shape[1] * 2 == baseline.shape[1]
            else:
                assert loaded.shape == baseline.shape
                assert loaded.tobytes() == baseline.tobytes()
            info["cases"][label] = dict(
                apply=enabled,
                shape=list(loaded.shape),
                tone=json.loads((dest / "results/probe.json").read_bytes())["tone"],
                original_shape=list(baseline.shape),
                rgb_sha256=hashlib.sha256(loaded.tobytes()).hexdigest(),
                baseline_sha256=hashlib.sha256(baseline.tobytes()).hexdigest(),
                source_sha256=obj["subject"]["source_raw"]["sha256"],
                applied=flags["applied"],
                verified=case["outputs"]["batch/02.tiff"],
                stamps=case["stamps"],
                originals_unchanged=case["originals_unchanged"],
                delegations=case["delegations"],
            )
            print(label, loaded.shape, enabled, flush=True)
    for field in ("source_sha256", "baseline_sha256"):
        assert info["cases"]["on"][field] == info["cases"]["off"][field]
    (base / "batch.json").write_text(
        json.dumps(info, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Ejecutar sin -O")
    if "--reuse" not in sys.argv[2:]:
        build()
    test(Path(sys.argv[1]).resolve())
