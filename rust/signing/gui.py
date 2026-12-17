"""Exercise the real signature preferences and both export actions offscreen."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from compare import (
    HERE,
    ROOT,
    authority,
    c2pa,
    identity,
    make_dng,
    settings,
    sha,
    verify,
)
from cryptography.hazmat.primitives import serialization
import desktop_probe as probe
from probraw.metadata_viewer import metadata_display_sections, metadata_sections_text


def build():
    with tempfile.TemporaryDirectory() as tmp:
        template = (HERE.parent / "functional/actions.inc").read_text("utf8")
        prefix = template[: template.index("    tabs->setCurrentIndex(1);")]
        code = prefix + (HERE / "dialog.inc").read_text("utf8")
        (Path(tmp) / "actions.inc").write_text(code, encoding="utf8")
        probe.HERE = Path(tmp)
        probe.compile_probe()


def check_displays(dest):
    result = {}
    for name in ("quick", "signed", "gps"):
        sample = json.loads((dest / (name + ".view.json")).read_bytes())
        payload = json.loads(sample.pop("payload"))
        if name == "signed":
            assert payload["c2pa"]["status"] == "ok"
            assert payload["probraw_proof"]["status"] == "ok"
            assert payload["file"]["basename"] == "single.tiff"
        elif name == "quick":
            assert payload["c2pa"]["status"] == "skipped"
            assert payload["file"]["basename"] == "02.dng"
        assert sample.pop("labels") == ["Resumen", "EXIF", "GPS", "C2PA", "Todo"]
        assert sample.pop("all") == metadata_sections_text(payload)["all"]
        expected = metadata_display_sections(payload)
        for panel, groups in expected.items():
            actual = sample[panel]
            assert len(groups) == len(actual), (name, panel, len(groups), len(actual))
            for gi, (e, g) in enumerate(zip(groups, actual, strict=True)):
                assert e["title"] == g["title"], (name, panel, gi, "title")
                for ri, (py, rs) in enumerate(zip(e["items"], g["items"], strict=True)):
                    assert py == rs, (
                        name,
                        panel,
                        gi,
                        ri,
                        py["label"],
                        rs["label"],
                        len(py["value"]),
                        len(rs["value"]),
                    )
        assert sample == expected
        result[name] = {
            "sha256": sha(dest / (name + ".view.json")),
            "panels": 5,
            "groups": sum(len(g) for g in expected.values()),
            "rows": sum(
                len(g["items"]) for groups in expected.values() for g in groups
            ),
            "json_equal": True,
            "fields_equal": True,
        }
    return result


def camera_data():
    gps = {
        "GPS:GPSLatitude": -39.7364237,
        "GPS:GPSLongitude": -0.000065,
        "GPS:GPSAltitude": 0.0,
        "GPS:GPSTimeStamp": "13:14:15",
    }
    raw = {
        "EXIF:Make": "Cámara",
        "EXIF:ExposureTime": 0.003125,
        "EXIF:FNumber": 2.76,
        "EXIF:FocalLength": 42.5,
        "EXIF:ISO": 1200,
        "EXIF:ImageWidth": 2460,
        "File:ImageHeight": 3744,
        "Composite:Megapixels": 9.21024,
        "EXIF:SerialNumber": "0007",
        "EXIF:Flash": False,
    }
    return {
        "file": {"size_bytes": 7733927, "basename": "ejemplo.nef"},
        "exif_gps": {
            "gps": gps,
            "all": {**gps, **raw},
            "groups": {"EXIF": raw, "GPS": gps},
        },
        "probraw_proof": {
            "status": "failed",
            "signature_valid": False,
            "signature_error": "prueba",
        },
        "c2pa": {"status": "absent_or_invalid", "reason": "sin datos"},
    }


def case(out, manual, server):
    demo = out / "test"
    dest = out / "results"
    dest.mkdir(parents=True)
    raw = demo / "session/01_ORG"
    raw.mkdir(parents=True)
    shutil.copyfile(ROOT / "rust/fixtures/images/ramp.tiff", raw / "01.tiff")
    make_dng(raw / "02.dng")
    (demo / "example.json").write_text(json.dumps(camera_data()), encoding="utf8")
    before = {p: sha(p) for p in raw.iterdir()}
    env = settings(out)
    env.update(
        HOME=str(out),
        USERPROFILE=str(out),
        PROBRAW_NATIVE_ONLY="1",
        RUST_ANYTHING_FALLBACK_LOG=str(out / "native.log"),
        QA_TIMESTAMP=server.url + "/stamp",
        NO_PROXY="127.0.0.1,localhost",
        no_proxy="127.0.0.1,localhost",
    )
    for k in ("QA_CERT", "QA_KEY", "QA_EXTERNAL", "QA_PASSWORD"):
        env.pop(k, None)
    if manual:
        creds = c2pa.ensure_local_c2pa_identity(base_dir=out / "example")
        password = os.urandom(24).hex()
        key = Path(creds["private_key"])
        pem = serialization.load_pem_private_key(key.read_bytes(), password=None)
        key.write_bytes(
            pem.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.BestAvailableEncryption(password.encode()),
            )
        )
        env.update(
            QA_CERT=creds["cert_chain"],
            QA_KEY=str(key),
            QA_PASSWORD=password,
            QA_EXTERNAL="1",
        )
    env["PATH"] = os.pathsep.join(
        part
        for part in env["PATH"].split(os.pathsep)
        if part and not shutil.which("python", path=part)
    )
    initial = server.stamps
    proc = subprocess.run(
        [probe.PROBE, "--check-layout-offscreen", demo, "1800x1020", dest],
        cwd=out,
        env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        timeout=195,
        capture_output=True,
    )
    (out / "probe.log").write_bytes(proc.stdout + proc.stderr)
    assert proc.returncode == 0, (proc.returncode, proc.stderr[-440:])
    measured = json.loads((dest / "probe.json").read_bytes())
    assert (
        measured["row"] == "done"
        and measured["masked"]
        and not measured["window_shown"]
    )
    assert measured["prefs_saved"] and measured["algorithms"] == [
        "ps256",
        "ps384",
        "es256",
        "es384",
    ]
    assert (measured["dialog_width"], measured["dialog_height"]) == (760, 620)
    assert measured["stays_open"]
    assert server.stamps - initial == 3
    if manual:
        assert all(
            password.encode() not in p.read_bytes()
            for p in (out / "settings").rglob("*")
            if p.is_file()
        )
        assert not (out / "home/c2pa").exists()
    assert all(sha(p) == before[p] for p in before)
    outputs = {}
    cli, _, _ = identity()
    for path, source, kind in [
        ("single.tiff", "01.tiff", "gui_single_develop"),
        ("raw.tiff", "02.dng", "gui_single_develop"),
        ("batch/02.tiff", "02.dng", "gui_batch_develop"),
    ]:
        original = raw / source
        image = dest / path
        proof = Path(str(image) + ".probraw.proof.json")
        data = json.loads(proof.read_bytes())
        assert data["c2pa"]["embedded"] and data["subject"]["output_tiff"][
            "sha256"
        ] == sha(image)
        assert data["c2pa"]["status"].get("identity") == (
            None if manual else "local_self_issued"
        )
        render = data["process"]["render_settings"]
        assert render["context"]["entrypoint"] == kind
        store = c2pa.C2PAPythonClient().read_manifest_store(image)
        link = c2pa.extract_raw_link_assertion(store)
        assert (
            link["raw_identity"]["sha256"] == before[original]
            and link["render_settings"] == render
        )
        assert (
            link["probraw"]["session_id"]
            and link["probraw"]["technical_manifest_sha256"]
        )
        command = ["verify-c2pa", image, "--raw", original]
        if kind == "gui_batch_develop":
            manifest = dest / "batch/batch_manifest.json"
            absent = None
        else:
            # A single export has a Proof file, not a batch manifest.
            # The original verifier requires an external report for status ok.
            result = c2pa.verify_c2pa_raw_link(signed_tiff=image, source_raw=original)
            assert (
                result["c2pa_signature_valid"] and result["raw_matches_c2pa_assertion"]
            )
            assert result["render_settings_hash"]["ok"]
            assert (
                result["external_manifest"]["reason"]
                == "external_manifest_not_provided"
            )
            absent = verify(cli, env, command, 2)
            manifest = out / (image.name + ".test-report.json")
            manifest.write_text(
                json.dumps(
                    {
                        "entries": [
                            {
                                "output_tiff": str(image),
                                "source_sha256": data["subject"]["source_raw"][
                                    "sha256"
                                ],
                                "output_sha256": data["subject"]["output_tiff"][
                                    "sha256"
                                ],
                            }
                        ]
                    }
                ),
                encoding="utf8",
            )
        command += ["--manifest", manifest]
        outputs[path] = {
            "no_external_report": absent,
            "report": "test_from_proof" if absent else "batch_manifest",
            "sha256": sha(image),
            "proof": verify(
                cli, env, ["verify-proof", proof, "--tiff", image, "--raw", original], 0
            ),
            "c2pa": verify(cli, env, command, 0),
            "entrypoint": kind,
        }
    side = json.loads((raw / "02.dng.probraw.json").read_bytes())
    assert len(side["outputs"]) == 2
    assert not (out / "native.log").read_bytes()
    return {
        "observed": measured,
        "metadata": check_displays(dest),
        "outputs": outputs,
        "originals_unchanged": True,
        "secret_absent": True if manual else None,
        "stamps": server.stamps - initial,
        "delegations": 0,
        "sidecar_outputs": len(side["outputs"]),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--reuse", action="store_true")
    options = parser.parse_args()
    base = options.out.resolve()
    base.mkdir(parents=True, exist_ok=False)
    if not options.reuse:
        build()
    _, _, report = identity()
    report.update(
        probe_sha256=sha(probe.PROBE),
        source_sha256=sha(ROOT / "rust/desktop/src/widgets.cpp"),
        actions_sha256=sha(HERE / "dialog.inc"),
        tests={},
    )
    with authority(base) as server:
        for label in ("local", "external"):
            report["tests"][label] = case(base / label, label == "external", server)
            print(label, report["tests"][label]["observed"], flush=True)
    (base / "gui.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
        newline="\n",
    )


if __name__ == "__main__":
    if __debug__:
        main()
    else:
        raise SystemExit("Ejecutar sin -O")
