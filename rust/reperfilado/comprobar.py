"""Comprueba las mediciones, la conservación de archivos y las diferencias con la beta."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "rutas"
sys.path[:0] = [str(HERE), str(RUST), str(RUST.parent)]
from manual_nativo.documentos import MANUALS, check
from rutas import comprobar as last_release

earlier = last_release.earlier

prior = earlier.prior
last, lab, pkg, history = prior.last, prior.lab, prior.pkg, prior.history
read, digest, manifest, EMPTY = prior.read, prior.digest, prior.manifest, prior.EMPTY
RELEASE = RUST / "target/reperfilado-ig31wujv"


def sources():
    for folder in (
        HERE,
        OLD,
        last_release.OLD,
        earlier.OLD,
        prior.OLD,
        prior.prior.OLD,
        last.OLD,
        last.batch.HERE,
    ):
        pkg.prior.receipts(folder, manifest(folder / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "60d4fafab21872a5270966df6174a9c71566704cd9c6f929a675c9de49c740a9"
    )
    old, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 940 and now.keys() == old.keys() | {
        "rust/rutas/SHA256SUMS",
        "rust/app/src/workflow/record.rs",
    }
    assert {k for k in old if old[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/app/src/batch.rs",
        "rust/app/src/cli.rs",
        "rust/app/src/publication.rs",
        "rust/app/src/usage.rs",
        "rust/app/src/usage/reports.rs",
        "rust/app/src/workflow.rs",
        "rust/app/src/workflow/measure.rs",
        "rust/app/src/workflow/outputs.rs",
        "rust/app/src/workflow/policy.rs",
        "rust/chart-rs/src/port.rs",
        "rust/chart-rs/src/port/sampling.rs",
    }
    pkg.prior.receipts(RUST.parent, now)


def profiling(folder, previous, current):
    doc = read(folder / "reperfilado.json")
    cases = doc["cases"]
    assert doc["current"] == current and doc["previous"] == previous
    successes = {
        "alias",
        "alias24",
        "lab-text",
        "wb-ones",
        "wb-color",
        "same",
        "training",
        "holdout",
        "recipe",
        "parallel",
        "minimal",
        "custom",
        "legacy-beta",
        "legacy-rust",
    }
    conflicts = {
        "edited",
        "edited-qa",
        "edited-icc",
        "alias-input",
        "hardlink",
        "collision",
        "tamper",
    }
    errors = {
        "local",
        "d50",
        "missing",
        "bad-json",
        "empty",
        "duplicate",
        "lab",
        "directory",
        "work-file",
        "targets",
        "bad-recipe",
        "stricter",
        "bad-capture",
    }
    assert len(cases) == 34 and cases.keys() == successes | conflicts | errors
    versions = {"legacy-beta", "legacy-rust"}
    assert {k for k, v in cases.items() if "repeat" in v} == versions | {
        "training",
        "minimal",
    }
    assert {k for k, v in cases.items() if "seed" in v} == conflicts | versions | {
        "same",
        "training",
        "holdout",
        "recipe",
        "parallel",
        "minimal",
        "custom",
        "stricter",
        "bad-capture",
    }
    checks = equal_files = files = tiffs = protected = exact = 0
    for name, row in cases.items():
        old, beta, app = [row[key] for key in ("before", "python", "actual")]
        assert row["args"][0] == "auto-profile-batch"
        assert len(row["originals"]) >= 5 and all(
            len(v) == 64 for v in row["originals"].values()
        )
        assert old["code"] == (
            0 if name == "same" else 2 if name in {"bad-capture", "stricter"} else 125
        )
        assert beta["code"] == (2 if name in errors else 0)
        assert app["code"] == (0 if name in successes else 2)
        exact += int(app == beta)
        for engine in ("seed", "before", "python", "actual", "repeat"):
            if engine not in row:
                continue
            execution = row[engine]
            assert len(execution["stdout"]) == len(execution["stderr"]) == 64
            if execution["code"]:
                assert "proof" not in execution
                continue
            proof = execution["proof"]
            assert (
                proof["verified"]
                and proof["source"] == row["originals"]["targets/a.tiff"]
            )
            assert len(proof["stdout"]) == len(proof["tiff"]) == 64
            assert proof["tiff"] in execution["writes"].values()
            checks += 1
        if "seed" in row:
            for index, key in enumerate(("seed", "actual", "repeat"), start=2):
                if not row.get(key, {}).get("proof"):
                    break
                manifest_key = "renders/batch_manifest.json"
                saved = row["preserved"]
                outputs = row[key]["writes"]
                assert all(
                    saved[k] == v
                    for k, v in outputs.items()
                    if k.startswith("renders/") and k != manifest_key
                )
                archive = f"renders/batch_manifest_v{index:03}.json"
                assert saved.get(archive, saved[manifest_key]) == outputs[manifest_key]
            assert len(saved) == 4 * (1 + (name in successes) + ("repeat" in row))
            protected += len(saved)
        if name in conflicts | errors:
            assert app["stdout"] == EMPTY and app["stderr"] != EMPTY
            if name in errors:
                assert (
                    beta["stderr"] == app["stderr"] and beta["stdout"] == app["stdout"]
                )
            else:
                assert len(beta["writes"]) > 0
            if name == "targets":
                assert len(app["writes"]) == 25 and not any(
                    k.startswith("renders/") for k in app["writes"]
                )
            elif name == "stricter":
                assert app["writes"].keys() == {
                    "camera.profile.json",
                    "profile.json",
                    "work/qa_session_report.json",
                }
            else:
                assert not app["changed"] and not app["writes"] and not app["dirs"]
            if name == "directory":
                assert len(beta["writes"]) == 6
            continue
        assert app["proof"]["tiff"] == beta["proof"]["tiff"]
        assert (
            len(row["icc"]) == 64
            and app["writes"].get("camera.icc", row["icc"])
            == beta["writes"].get("camera.icc", row["icc"])
            == row["icc"]
        )
        tiffs += 1
        if name in versions:
            assert not any(p.startswith("work/") for p in app["changed"])
            assert (
                app["scientific"] == "work/probraw_v003/recipe_profile_scientific.yml"
            )
            assert "work/probraw_v003" in app["dirs"]
        else:
            assert (
                app["scientific"]
                == beta["scientific"]
                == "work/recipe_profile_scientific.yml"
            )
            assert set(row["reports"]) <= {
                ".profile.metadata.session_profile_status.generated_at",
                ".profile_status.generated_at",
                ".profile_status.valid_until",
                ".profile.metadata.session_profile_status.valid_until",
                ".batch_manifest.entries[0].proof_sha256",
            }
        if "repeat" in row:
            again = row["repeat"]
            assert again["code"] == 0 and again["scientific"] == app["scientific"]
            assert again["proof"]["tiff"] == app["proof"]["tiff"]
        measured = row["measurements"]
        assert len(measured) == {"parallel": 30, "custom": 13}.get(name, 22)
        for key, entry in measured.items():
            files += 1
            assert len(entry["rust"]) == len(entry["python"]) == 64
            if key == "development_profile.json" and name in versions:
                assert entry["python"] != entry["rust"]
                assert set(entry["fields"]) == {
                    ".profile_recipe_path",
                    ".render_recipe_path",
                }
            else:
                assert entry["rust"] == entry["python"]
                equal_files += 1
    assert cases["minimal"]["args"][-2:] == ["--profile-artifacts", "minimal"]
    assert len(cases["minimal"]["actual"]["writes"]) == 18
    assert len(cases["training"]["actual"]["writes"]) == 24
    assert (checks, protected, tiffs, files, equal_files) == (58, 124, 14, 307, 305)
    print(
        folder.name,
        "·",
        exact,
        "de 34 salidas completas iguales. Se resolvieron 31 códigos 125. Coinciden 14 TIFF y 14 ICC. Hay 58 verificaciones de Proof y 7 conflictos protegidos.",
    )
    return len(cases) - exact


def controlled(folder):
    results = read(folder / "control.json")
    comparison = read(folder / "reperfilado.json")
    assert (
        results["previous"] == comparison["previous"]
        and results["current"] == comparison["current"]
    )
    successes = {k for k, v in comparison["cases"].items() if v["actual"]["code"] == 0}
    assert results["cases"].keys() == successes and len(successes) == 14
    for name, entry in results["cases"].items():
        assert entry["args"] == comparison["cases"][name]["args"]
        beta, app = entry["python"], entry["rust"]
        assert app["code"] == beta["code"] == 0 and app["stderr"] == beta["stderr"]
        assert app["proof"] == beta["proof"] and app["proof"]["verified"]
        assert sorted(k for k in app if app[k] != beta[k]) == entry["differences"]
        assert (
            sorted(
                k
                for k in app["writes"].keys() | beta["writes"].keys()
                if app["writes"].get(k) != beta["writes"].get(k)
            )
            == entry["files"]
        )
        if name in ("legacy-beta", "legacy-rust"):
            assert entry["differences"] == [
                "changed",
                "dirs",
                "scientific",
                "stdout",
                "writes",
            ]
            assert len(entry["reports"]) == 14
            assert all(
                k.endswith(("_path", "aggregated_samples", "validation_samples"))
                for k in entry["reports"]
            )
            assert {s for s in entry["files"] if not s.startswith("work/")} == {
                "camera.profile.json",
                "profile.json",
                "renders/batch_manifest_v002.json",
            }
        elif "seed" in entry:
            assert entry["differences"] == ["writes"] and entry["files"] == [
                "renders/batch_manifest_v002.json"
            ]
        else:
            assert not entry["differences"] and not entry["files"]
        if "seed" in entry:
            assert (
                app["writes"]["renders/batch_manifest_v002.json"]
                == entry["seed"]["writes"]["renders/batch_manifest.json"]
            )
    print(
        folder.name,
        "· Con la misma hora coinciden 14 Proof y 12 informes. Se preservan nueve manifiestos adicionales.",
    )


def cross():
    base = HERE / "results"
    results = read(base / "sistemas.json")
    systems = ("windows", "linux")
    commands = {}
    for system in systems:
        folder = base / system
        checks = read(folder / "reperfilado.json")["cases"]
        assert results.keys() == {
            k for k, v in checks.items() if v["actual"]["code"] == 0
        }
        exe = "tools/argyll/bin/colprof" + (".exe" if system == "windows" else "")
        doc = read(folder / "tables.json")
        assert doc["executable"] == manifest(folder / "payload.sha256")[exe]
        assert doc["cases"].keys() == {"alias", "training", "parallel"}
        commands[system] = doc["cases"]
        assert {results[k][system]["camera"] for k in doc["cases"]} == {
            item[system]["camera"] for item in results.values()
        }
        for name, case in results.items():
            assert case[system]["icc"] == case[system]["camera"] == checks[name]["icc"]
            pin = checks[name]["actual"]["proof"]
            assert (case[system]["file"], case[system]["source"]) == (
                pin["tiff"],
                pin["source"],
            )
    assert len(results) == 14
    peak = 0
    for name, case in results.items():
        win, linux = case["windows"], case["linux"]
        assert win.keys() == linux.keys()
        assert {k for k in win if win[k] != linux[k]} == {"camera", "icc", "file"}
        assert case["delta"] == {"pixels": 0, "max": [0, 0, 0], "sum": 0}
        profile = case["profile"]
        assert profile["platform"] == ["MSFT", "*nix"]
        xyz = profile["xyz_delta_s15fixed16"]
        assert xyz.keys() == {"rXYZ", "bXYZ", "gXYZ", "wtpt", "bkpt"}
        assert all(len(a) == 3 for a in xyz.values())
        assert set(profile["different"]) == {"CIED", "DevD", "targ"} | {
            k for k, row in xyz.items() if any(row)
        }
        peak = max(peak, max(abs(v) for row in xyz.values() for v in row))
    assert peak == 43
    for name in commands["windows"]:
        for origin in systems:
            w, l = (commands[k][name][origin] for k in systems)
            assert w["table"] == l["table"] and len(w["table"]) == 64
            assert w["source"] == l["source"] == results[name][origin]["camera"]
            assert (
                w["tags"]
                == l["tags"]
                == commands[origin][name][origin]["first"]["tags"]
            )
            for row in (w, l):
                assert row["first"]["tags"] == row["again"]["tags"]
            a, b = w["first"]["tags"], l["first"]["tags"]
            assert a.keys() == b.keys()
            assert {k for k in a if a[k] != b[k]} == set(
                results[name]["profile"]["different"]
            ) - {"targ", "DevD", "CIED"}
    print(
        "En 14 TIFF coinciden los valores RGB entre sistemas. Los ICC difieren. Las diferencias XYZ se reproducen en las seis tablas idénticas con colprof."
    )
    return len(results)


def independent(folder, cli):
    data = read(folder / "auto.json")
    cases = data["cases"]
    assert data["cli_sha256"] == cli
    assert cases.keys() == {
        "initial_rejection",
        "broken",
        "damaged_capture",
        "damaged_holdout",
        "training_rejection",
        "accepted",
        "held_out",
        "validation_failure",
        "inconclusive",
        "custom_paths",
        "without_calibration",
        "expired",
        "mixed",
        "raw_target",
        "empty_targets",
        "default_model",
    }
    for case in cases.values():
        assert (
            case["delegations"] == 0
            and case["originals_unchanged"]
            and case["expected_outcome"]
        )
        assert (
            not case["controlled_differences"] and case["native"] == case["controlled"]
        )
        assert case["proof_count"] == int(case["native"]["exit"] == 0)
        assert bool(case["direct_differences"]) == (case["native"] != case["direct"])
    delta = sum(bool(c["direct_differences"]) for c in cases.values())
    print(
        folder.name,
        "·",
        16 - delta,
        "de 16 cotejos directos exactos. Con las mismas horas coinciden los 16.",
    )
    return delta


def paired(folder, before, after):
    pairs = read(folder / "parejas.json")
    visual = read(folder / "visual.json")
    assert pairs.keys() == {"1800x1020", "1440x900", "1366x768", "1280x700"}
    areas = read(folder / "areas.json")
    assert areas.keys() == pairs.keys()
    changed = strips = 0
    for size, entry in pairs.items():
        shot = visual[entry["actual"]]
        assert entry["before"] == before and entry["after"] == after
        assert entry["requested"] == size
        assert (
            entry["beta"] == shot["python"]
            and entry["native"] == entry["previous"] == shot["native"]
        )
        assert entry["old_differences"] == entry["differences"] == shot["differences"]
        prefixes = ("",) if size == entry["actual"] else ("", "compact/")
        assert entry["frames"].keys() == {
            f"{p}native{i}.png" for p in prefixes for i in range(8)
        }
        assert entry["frames"].keys() == areas[size].keys()
        for file, s in entry["frames"].items():
            section = areas[size][file]
            assert (
                section["outside"] == 0
                and 0 <= section["status"] <= 750
                and section["strip"] in (0, 5408)
            )
            assert sum(section.values()) == s["pixels"]
            strips += int(bool(section["strip"]))
            assert bool(s["pixels"]) == bool(s["bounds"]) == (s["before"] != s["after"])
            if not s["pixels"]:
                continue
            changed += 1
    assert strips == 2 and changed == (11 if folder.name == "windows" else 9)
    print(
        folder.name,
        "· Se conservan las 25 posiciones de Rust por tamaño.",
        48 - changed,
        "de 48 capturas idénticas a la versión anterior.",
    )


def design(folder):
    from mandos.comprobar import PANELS

    scenes = read(folder / "visual.json")
    old = read(earlier.OLD / "results" / folder.name / "visual.json")
    zones = read(folder / "zonas.json")
    assert old.keys() == scenes.keys() == zones.keys() and len(scenes) == 4
    for size, scene in scenes.items():
        assert (
            scene["requested"] == size
            and len(scene["native"]) == len(scene["python"]) == 25
        )
        assert (
            scene["native"].keys()
            == scene["python"].keys()
            == old[size]["native"].keys()
        )
        assert set(scene["differences"]) == PANELS
        assert {
            k for k in scene["native"] if scene["native"][k] != scene["python"][k]
        } == set(scene["differences"])
        for key in scene["differences"]:
            assert scene["differences"][key] == [
                scene["python"][key],
                scene["native"][key],
            ]
            if key in PANELS:
                assert scene["differences"][key] == old[size]["differences"][key]
        assert scene["native"]["dir_tree"] == old[size]["native"]["dir_tree"]
        difference = [
            a - b
            for a, b in zip(
                scene["native"]["dir_tree"], scene["python"]["dir_tree"], strict=True
            )
        ]
        assert difference == [0, 0, 0, 0]
        assert scene["rgb"] == old[size]["rgb"]
        for v in scene["rgb"].values():
            assert v["different"] == 0 and v["python_sha256"] == v["native_sha256"]
        cases = scene["windows"]
        assert len(cases) == 12 and cases.keys() == zones[size].keys()
        assert {k for k, v in cases.items() if not v["different_pixels"]} == {"0", "2"}
        for tag, shot in cases.items():
            assert shot["size"] == [int(x) for x in size.split("x")]
            assert zones[size][tag]["count"] == shot["different_pixels"]
            assert zones[size][tag]["viewer"] == 0
        report = scene["lab"]
        assert (
            report["actions"] and report["decode"] and report["after_reference_refresh"]
        )
        lab.lab_differences(report)
        assert report["visual"].keys() == old[size]["lab"]["visual"].keys()
        assert (
            report["differences"] == old[size]["lab"]["differences"]
            and len(report["differences"]) == 17
        )
    lab.verify_zoom(folder)
    print(
        folder.name,
        "· 8 de 48 ventanas completas idénticas.",
    )


def frames():
    for system, label, base in (
        ("windows", "Windows", ""),
        ("linux", "Ubuntu", "ubuntu/"),
    ):
        for size, shot in read(HERE / "results" / system / "visual.json").items():
            for key, pair in shot["windows"].items():
                yield (
                    label + " · Escritorio",
                    size,
                    key,
                    base + system + "/" + size + "/{}-" + key + ".png",
                    pair["python_sha256"],
                    pair["rust_sha256"],
                    pair["different_pixels"],
                )


def validate(system, hashes, packages):
    folder = HERE / "results" / system
    old = OLD / "results" / system
    win = system == "windows"
    filename = "probraw-ui" + (".exe" if win else "")
    payload, ancestor = [manifest(d / "payload.sha256") for d in (folder, old)]
    assert ancestor.keys() == payload.keys() and {
        k for k in ancestor if ancestor[k] != payload[k]
    } == {filename, "probraw" + (".exe" if win else "")}
    assert check(system, payload) == {
        **{k: [21, 13] for k in MANUALS},
        "LEEME.md": [2, 0],
    }
    records = read(folder / "packages.json")
    assert records.keys() == pkg.PACKAGES[system].keys()
    previous = next(iter(read(old / "packages.json").values()))["run"]
    current = {
        **previous,
        "manifest": digest(folder / "payload.sha256"),
        "desktop": payload[filename],
        "cli": payload["probraw" + (".exe" if win else "")],
    }
    assert len(payload) == current["files"] == (695 if win else 221)
    for kind, name in pkg.PACKAGES[system].items():
        assert records[kind] == {"sha256": hashes[name], "run": current}
        if packages and kind != "deb":
            pkg.prior.archive(RELEASE / name, payload)
    if win:
        from diseno.instalador import inspect

        installers = read(folder / "instalador.json")
        built = installers["original"]
        assert (
            built["installer"] == hashes[pkg.SETUP] and built["zip"] == hashes[pkg.WIN]
        )
        assert (
            built["files"] == len(payload) + 1
            and built["manifest"] == current["manifest"]
        )
        assert built["installer"] != installers["second"]["installer"]
        assert {**installers["second"], "installer": built["installer"]} == built
        if packages:
            assert (
                inspect(
                    RELEASE / pkg.WIN, RELEASE / pkg.SETUP, folder / "payload.sha256"
                )
                == built
            )
        print(
            "Windows · Bloque de datos del instalador reproducido desde el ZIP.",
            built["bytes"],
            "bytes.",
        )
    if not win:
        files = {**payload, "SHA256SUMS": current["manifest"]}
        if packages:
            pkg.debian(RELEASE / pkg.DEB, files, folder / "control")
        last.install(
            folder, records["deb"], RELEASE / pkg.DEB if packages else None, files
        )
    lines = read(folder / "autonomia.json")
    assert lines == read(old / "autonomia.json")
    assert (
        current["cli"] != previous["cli"] and current["desktop"] != previous["desktop"]
    )
    assert "Native matches: 40/40 (20 successful, 20 expected errors)" in lines
    assert sum("all 4 files matched byte for byte" in line for line in lines) == 8
    assert sum("exact saved session" in line for line in lines) == 6
    assert (
        f"Standalone checks passed with {5 if win else 8} pinned libraries and 23 command switches"
        in lines
    )
    console = read(folder / "consola.json")
    ui = read(folder / "escritorio.json")
    assert ui == read(old / "escritorio.json")
    assert console["clippy"] and ui["clippy"]
    assert len(set(console["normal"])) == len(console["normal"]) == (82 if win else 83)
    assert len(set(console["chart"])) == len(console["chart"]) == 5
    if not win:
        last_release.keyboard(folder)
    controlled(folder)
    design(folder)
    paired(folder, previous["desktop"], current["desktop"])
    return (
        history.earlier.direct(folder),
        prior.balances(folder, previous["cli"], current["cli"]),
        profiling(folder, previous["cli"], current["cli"]),
        independent(folder, current["cli"]),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    prior.check_sessions()
    hashes = manifest(HERE / "paquetes.sha256")
    previous = manifest(OLD / "paquetes.sha256")
    assert set(hashes) == set(previous)
    assert {k for k in previous if previous[k] != hashes[k]} == {
        pkg.WIN,
        pkg.LINUX,
        pkg.DEB,
        pkg.SETUP,
        lab.HTML,
    }
    if args.packages:
        pkg.prior.receipts(RELEASE, hashes)
    differences = [validate(s, hashes, args.packages) for s in ("windows", "linux")]
    assert [v[:3] for v in differences] == [(5, 15, 21), (4, 15, 20)]
    print("Antecedente documentado de la revisión de rutas.")
    drift = last_release.systems()
    drift += cross()
    rows = list(frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
    if args.packages:
        lab.viewer.check(RELEASE / lab.HTML, rows)
        lab.check_gallery(RELEASE / lab.HTML, HERE / "results")
        lab.galeria.render(RELEASE / lab.galeria.GALLERY)
        lab.pantallas.HERE = prior.prior.prior.OLD
        lab.pantallas.render(RELEASE / lab.pantallas.HTML)
    if args.strict and (
        drift
        or any(n for pair in differences for n in pair)
        or any(row[-1] for row in rows)
    ):
        print(
            "Pendientes de revisión las mediciones, los archivos anteriores, las rutas, los lotes, las muestras, los perfiles ICC, las diferencias de ProPhoto entre sistemas, las sesiones, las recetas, los informes, los mensajes, las salidas y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
