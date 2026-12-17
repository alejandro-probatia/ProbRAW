"""CLI inputs grouped by the action exercised. All paths are relative to one temporary working directory."""

import json
from pathlib import Path


def cases(folder: Path):
    dng = "data/sensor/chart.dng"
    chart = "data/carta.tiff"
    ramp = "data/rampa.tiff"
    samples = "data/samples.json"
    rec = "data/receta.json"
    signed = "data/renders/chart.tiff"
    proof = signed + ".probraw.proof.json"
    manifest = "data/renders/batch_manifest.json"
    specs = []

    def add(name, args, files=None, env=None):
        specs.append(
            {
                "name": "ext-" + name,
                "args": args,
                "files": files or {},
                "env": {"ICC_DETERMINISTIC": "1", **(env or {})},
            }
        )

    for tag, image in (("tiff", chart), ("dng", dng), ("signed", signed)):
        add(
            "meta-" + tag,
            ["metadata", image, "--out", "meta.json"]
            + ([] if tag == "signed" else ["--no-c2pa"]),
        )
    add("meta-missing", ["metadata", "missing.tiff", "--out", "missing.json"])
    add("raw", ["raw-info", dng])
    for name in (
        "check-amaze",
        "check-tools",
        "check-color-environment",
        "check-display-profile",
        "check-c2pa",
    ):
        add(
            name,
            [name, "--out", "report.json"]
            + (
                ["--strict"]
                if name in ("check-tools", "check-color-environment")
                else []
            ),
        )
    add("tune", ["tune-performance", "--mode", "conservative", "--out", "policy.json"])
    add(
        "tune-write",
        [
            "tune-performance",
            "--mode",
            "balanced",
            "--path",
            "local/policy.json",
            "--quiet",
            "--out",
            "result.json",
        ],
    )

    # Verify an actual signed TIFF, the manifest from its batch and the matching DNG.
    for name, image, raw, doc in [
        ("ok", signed, dng, manifest),
        ("standalone", signed, dng, None),
        ("other", signed, chart, manifest),
        ("manifest", signed, dng, "other.json"),
        ("unsigned", ramp, dng, None),
        ("missing-tiff", "absent.tiff", dng, None),
        ("missing-raw", signed, "absent.dng", None),
    ]:
        add(
            "c2pa-" + name,
            ["verify-c2pa", image, "--raw", raw] + (["--manifest", doc] if doc else []),
            {"other.json": '{"entries":[]}'} if doc == "other.json" else {},
        )
    check = ["--tiff", signed, "--raw", dng]
    for name, options in [
        ("ok", [*check, "--public-key", "data/test.pub"]),
        ("no-path", []),
        ("embedded", check),
        ("wrong-tiff", ["--tiff", chart, "--raw", dng]),
        ("wrong-raw", ["--tiff", signed, "--raw", chart]),
        ("missing-tiff", ["--tiff", "absent.tiff"]),
        ("wrong-public", ["--public-key", "data/other.pub"]),
        ("ec-public", ["--public-key", "data/ec.pub"]),
        ("missing-public", ["--public-key", "absent.pub"]),
    ]:
        add("proof-" + name, ["verify-proof", proof, *options])
    for item in (
        "absent",
        "empty",
        "truncated",
        "identity",
        "modified",
        "hash",
        "invalid-key",
        "empty-public",
        "wrong-type",
    ):
        p = json.loads((folder.parent / proof).read_bytes())
        if item == "absent":
            del p["signature"]
        elif item == "empty":
            p["signature"] = {}
        elif item == "truncated":
            p["signature"]["value"] = "AA=="
        elif item == "identity":
            p["signer"]["public_key_pem"] = (folder / "other.pub").read_text(
                encoding="ascii"
            )
        elif item == "modified":
            p["signer"]["name"] = "Cambio de identidad"
        elif item == "hash":
            p["signature"]["signed_payload_sha256"] = "0" * 64
        elif item == "invalid-key":
            p["signer"]["public_key_pem"] = "invalid"
        elif item == "empty-public":
            del p["signer"]["public_key_pem"]
        elif item == "wrong-type":
            p["signer"]["public_key_pem"] = (folder / "ec.pub").read_text(
                encoding="ascii"
            )
        add(
            "alter-" + item,
            ["verify-proof", "proof.json", *check],
            {"proof.json": json.dumps(p)},
        )
    for name, value in (("padding", "AA"), ("one", "A"), ("accent", "á")):
        p = json.loads((folder.parent / proof).read_bytes())
        p["signature"]["value"] = value
        add(
            "base64-" + name,
            ["verify-proof", "proof.json", *check],
            {"proof.json": json.dumps(p)},
        )
    add(
        "key-exists",
        ["proof-keygen", "--private-key", "local.key", "--public-key", "out.pub"],
        {"local.key": "sin sustituir"},
    )
    add(
        "pub-exists",
        ["proof-keygen", "--private-key", "local.key", "--public-key", "out.pub"],
        {"out.pub": "sin sustituir"},
    )

    add("cgats", ["export-cgats", samples, "--out", "chart.ti3"])
    add(
        "icc-validate",
        [
            "validate-profile",
            samples,
            "--profile",
            "data/carta.icc",
            "--out",
            "report.json",
        ],
    )
    add(
        "icc-bad",
        [
            "validate-profile",
            samples,
            "--profile",
            "invalid.icc",
            "--out",
            "report.json",
        ],
        {"invalid.icc": "broken"},
    )
    add(
        "icc-build",
        [
            "build-profile",
            samples,
            "--out",
            "model.icc",
            "--report",
            "result.json",
            "--recipe",
            "other.json",
            "--camera",
            "QA",
            "--lens",
            "50 mm",
        ],
        {"other.json": '{"profile_engine":"inexistente"}'},
    )
    corners = ["0,0", "719,0", "719,479", "0,479"]
    for tag, opts in (
        ("manual", ["--manual-corners", *corners]),
        ("invalid", ["--manual-corners", "bad", *corners[1:]]),
        ("auto", []),
        ("rotation", []),
    ):
        add(
            "chart-" + tag,
            [
                "detect-chart",
                chart,
                "--out",
                "det.json",
                "--preview",
                "overlay.png",
                *opts,
            ],
            env={"ICC_ENABLE_ROTATION": "1"} if tag == "rotation" else {},
        )
    for tag, image, opts, rotate in (
        ("plain", "reverse", ["--manual-corners", *corners], False),
        ("flip-manual", "reverse", ["--manual-corners", *corners], True),
        ("flip", "reverse", [], True),
        (
            "skew",
            "reverse",
            ["--manual-corners", "7,12", "714,4", "701,456", "23,470"],
            True,
        ),
        ("lattice", "lattice", [], True),
        ("rotated", "rotated", [], True),
        ("correct-manual", "carta", ["--manual-corners", *corners], True),
        ("grid", "grid", [], True),
        ("inverse", "inverse", [], True),
        ("it8", "reverse", ["--chart-type", "it8", "--manual-corners", *corners], True),
    ):
        add(
            "chart-" + tag,
            [
                "detect-chart",
                "data/" + image + ".tiff",
                "--out",
                "det.json",
                "--preview",
                "overlay.png",
                *opts,
            ],
            env={"ICC_ENABLE_ROTATION": str(int(rotate))},
        )
    sample = [
        "sample-chart",
        chart,
        "--detection",
        "data/det.json",
        "--reference",
        "data/ref.json",
        "--recipe",
        "data/base.yml",
        "--out",
        "samples.json",
    ]
    add("sample", sample)
    det = json.loads((folder / "det.json").read_bytes())
    det["patches"] = []
    add(
        "no-patches",
        [v if v != "data/det.json" else "det.json" for v in sample],
        {"det.json": json.dumps(det)},
    )
    for name, changes in [
        ("base", {}),
        ("wb", {"white_balance_mode": "camera_metadata", "profiling_mode": False}),
        (
            "manual",
            {"black_level_mode": "fixed:15", "wb_multipliers": [1.25, 1.0, 1.4, 1.0]},
        ),
        ("detail", {"false_color_suppression_steps": 2, "demosaic_border": 4}),
        ("backend", {"raw_developer": "unknown"}),
        ("alias", {"raw_developer": "rawpy"}),
        ("default", {"raw_developer": ""}),
        ("unicode", {"black_level_mode": "fixed:１_５"}),
        (
            "several",
            {"demosaic_algorithm": "invalid", "libraw_highlight_mode": "other"},
        ),
        (
            "priority",
            {
                "raw_developer": "unknown",
                "demosaic_algorithm": "invalid",
                "black_level_mode": "fixed:abc",
            },
        ),
        ("demosaic", {"demosaic_algorithm": "unknown"}),
        ("highlight", {"libraw_highlight_mode": "unknown"}),
        ("black", {"black_level_mode": "fixed:bad"}),
        ("zero", {"black_level_mode": "white:-1"}),
        ("high", {"libraw_highlight_mode": "blend", "libraw_gamma_power": 1.1}),
        (
            "tone",
            {
                "output_linear": False,
                "tone_curve": "gamma:2.2",
                "profiling_mode": False,
                "exposure_compensation": 0.45,
            },
        ),
    ]:
        add(
            "dng-" + name,
            [
                "develop",
                dng,
                "--recipe",
                "recipe.json",
                "--out",
                "out.tiff",
                "--audit-linear",
                "audit.tiff",
                "--cache-dir",
                "cache",
            ],
            {"recipe.json": json.dumps(changes)},
        )
    add(
        "broken",
        ["develop", "bad.dng", "--recipe", rec, "--out", "out.tiff"],
        {"bad.dng": "truncated"},
    )
    for name, recipe, flags in [
        ("no-profile", {}, ["--no-c2pa"]),
        ("missing-profile", {}, ["--no-c2pa", "--profile", "absent.icc"]),
        ("linear", {"output_space": "srgb"}, ["--no-c2pa"]),
        (
            "linear-profile",
            {"output_space": "srgb"},
            ["--no-c2pa", "--profile", "data/carta.icc"],
        ),
        (
            "space",
            {"output_space": "invalid"},
            ["--no-c2pa", "--profile", "data/carta.icc"],
        ),
        ("no-signing", {}, ["--c2pa-sign"]),
        ("no-cert", {}, ["--c2pa-key", "absent.key"]),
        ("no-key", {}, ["--c2pa-cert", "absent.crt"]),
        (
            "missing-proof",
            {"output_space": "srgb", "output_linear": False},
            ["--no-c2pa", "--proof-key", "absent.pem"],
        ),
    ]:
        add(
            "batch-" + name,
            [
                "batch-develop",
                "data/sensor",
                "--recipe",
                "r.json",
                "--out",
                "out",
                *flags,
            ],
            {"r.json": json.dumps(recipe)},
        )
    for name, charts, extra in (
        ("missing", "missing", {}),
        ("empty", "empty", {"empty/README": "No hay capturas"}),
        ("invalid", "invalid", {"invalid/test.dng": "truncated"}),
    ):
        add(
            "auto-" + name,
            [
                "auto-profile-batch",
                "--charts",
                charts,
                "--targets",
                "data/sensor",
                "--reference",
                "data/ref.json",
                "--profile-out",
                "model.icc",
                "--recipe",
                "data/base.yml",
                "--profile-report",
                "report.json",
                "--workdir",
                "cache",
                "--out",
                "out",
                "--profile-workers",
                "1",
                "--workers",
                "1",
            ],
            extra,
        )
    assert len({s["name"] for s in specs}) == len(specs)
    return specs
