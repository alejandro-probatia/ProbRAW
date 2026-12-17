"""Comprobaciones de la distribución y del panel, además de la comparación con la beta."""

import hashlib
import json
from pathlib import Path

from consola_rutas import evidencia
from formulario_raw import galeria

OLD = Path(__file__).resolve().parents[1] / "consola_rutas/results"


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def raw(folder, previous, current):
    win = folder.name == "windows"
    beta, old, now = [read(folder / (name + ".json")) for name in galeria.SIDES]
    assert beta["chart"] == old["chart"] == now["chart"]
    for probe, obj in [(old, previous), (now, current)]:
        assert probe["desktop"] == obj["desktop"] and probe["cli"] == obj["cli"]
        assert len(probe["probe"]) == 64 and probe["side"] == "rust"
    replay = read(folder.parent / "repetir_sonda.json")[folder.name]
    assert replay["before"] == old["probe"] != replay["rebuild"]
    assert len(replay["rebuild"]) == 64 and set(replay["identical"]) == set(old) - {
        "probe"
    }
    assert now["probe"] != old["probe"]
    methods = now["methods"]
    assert methods[:7] == beta["methods"][:7]
    assert len(methods) == (13 if win else 8)
    assert methods[7][0] == "amaze" and methods[7][2] is win
    if win:
        assert methods[:8] == beta["methods"] and now["about"] == "Activo"
        assert [r[0] for r in methods[8:]] == [
            "modified_ahd",
            "afd",
            "vcd",
            "vcd_modified_ahd",
            "lmmse",
        ]
    else:
        assert "LibRaw" in methods[7][1] and now["about"] == "No activo (LibRaw)"
    active = [(id, label) for id, label, enabled in methods if enabled]
    assert now["switches"] == [
        [id, id, id, label, label, True, True] for id, label in active
    ]
    assert now["keys"] == [[k, k, True] for k in (active[-1][0], "dcb")]
    for i, (a, b, c) in enumerate(
        zip(beta["series"], old["series"], now["series"], strict=True)
    ):
        assert a["width"] == b["width"] == c["width"] == galeria.WIDTHS[i]
        assert a["methodId"] == b["methodId"] == c["methodId"] == "dcb"
        assert a["edgeValue"] == b["edgeValue"] == c["edgeValue"] == 0
        assert c["scroll"] == 0 and c["viewport"] == c["page"]
        assert a["scroll"] == max(0, (468 if win else 673) - a["width"])
        if c["width"] == 370:
            assert not a["buttons"][-1]["hit"] and not a["clear"][3]
            for field in ["recipe", "method", "border"]:
                assert a[field][1::2] == c[field][1::2]
        if not a["scroll"]:
            assert all(a[key] == c[key] for key in galeria.CONTROLS)
            assert [v["box"] for v in a["buttons"]] == [v["box"] for v in c["buttons"]]
        for key in galeria.CONTROLS:
            x, y, w, h = c[key]
            assert 0 <= x < x + w <= c["page"] and 0 <= y < y + h <= c["height"]
        for item in c["buttons"]:
            assert item["active"] and item["hit"] and item["box"][2] >= item["min"]
            assert item["label"] == item["tooltip"] == item["name"]
        box, w, h, hit = c["clear"]
        assert hit and box[2:] == [w, h] == [22, 18]
        for _label, rect, wrapped, height, width in c["labels"]:
            if wrapped:
                assert rect[3] >= height
            else:
                assert rect[2] >= width
    assert len(now["raw"]) == 10 and len(now["sizes"]) == 12
    for width, record in now["raw"].items():
        assert (
            int(width) == record["dim"][0] and not record["dim"][-2] and record["last"]
        )
        assert len(record["walk"]) == 32
        for step in record["walk"]:
            assert all(step[:2]) and step[2:4] == step[4:6] and not step[-1]
    for record in now["sizes"].values():
        assert record["last"] and not record["extra"] and not record["rows"]
        assert len(record["walk"]) == 28 and len(record["access"]) == 10
        for step in record["walk"] + record["access"]:
            assert all(step[:2]) and step[2:4] == step[4:6]
    assert beta["wheel"]["edge-hover"]["values"] == [0, 1]
    assert now["wheel"]["edge-hover"]["values"] == [0, 0]
    assert now["wheel"]["edge-focus"]["values"] == [0, 1]
    assert len(now["wheel"]) == 14
    for key, r in now["wheel"].items():
        assert r["enabled"] and (r["focus"] == key.endswith("-focus"))
        assert (r["values"][0] != r["values"][1]) == r["focus"]
    print(
        folder.name,
        "· 13 anchuras sin desbordamiento, 320 pasos RAW, 336 de Nitidez y",
        len(active),
        "métodos activos.",
    )


def profiles(folder, previous, current, payload):
    cases = read(folder / "perfiles.json")
    win = folder.name == "windows"
    assert cases["previous"] == previous["cli"] and cases["cli"] == current["cli"]
    assert set(cases["cases"]) == {"prophoto_rgb", "srgb", "adobe_rgb"}
    for space, group in cases["cases"].items():
        before = group["previous"]
        control = group["current"]
        assert control == group["prior_explicit"] == group["explicit"]
        assert (
            before["source"] == control["source"]
            and control["exit"] == control["checked"] == 0
        )
        assert control["shape"] == [480, 720, 3]
        assert control["profile"] == control["icc"] == control["stored"]
        ref = {
            "prophoto_rgb": "ProPhoto.icm",
            "srgb": "sRGB.icm",
            "adobe_rgb": "ClayRGB1998.icm",
        }[space]
        assert control["packaged"] == payload["tools/argyll/ref/" + ref]
        if win and space == "adobe_rgb":
            assert control["name"] == "AdobeRGB1998.icc"
        else:
            assert control["name"] == ref and control["profile"] == control["packaged"]
        assert {len(control[k]) for k in ("source", "profile", "tiff", "linear")} == {
            64
        }
        assert set(control["files"]) == {
            "Carta.tiff",
            "Carta.tiff.probraw.proof.json",
            "_linear_audit/Carta.scene_linear.tiff",
            "_profiles/" + control["name"],
            "batch_manifest.json",
        }
        if win:
            assert before == control
        else:
            assert before["exit"] == 125 and "tiff" not in before
    if not win:
        folder = folder / "raw"
        record = read(folder / "x11.json")
        assert (
            record["desktop"] == current["desktop"]
            and record["original"] == control["source"]
        )
        assert record["icc"] == payload["tools/argyll/ref/ProPhoto.icm"]
        assert (
            record["path"] == ["Prueba-RAW.yml", "sin dato"]
            and record["reopened"] == "5"
        )
        assert record["steps"] == [
            {
                "demosaic_algorithm": m,
                "demosaic_edge_quality": q,
                "false_color_suppression_steps": 0,
            }
            for m, q in [("linear", 0), ("linear", 5), ("dcb", 5), ("dcb", 0)]
        ]
        assert record["frames"] == {
            name + ".png": digest(folder / (name + ".png"))
            for name in [
                "inicio",
                "lista",
                "ruta",
                "borrada",
                "lineal",
                "borde",
                "reabrir",
                "dcb",
                "restablecer",
            ]
        }
    print(
        "Perfiles · 3/3 resultados automáticos idénticos al control explícito en ambas revisiones, incluidas las huellas del TIFF y del lineal."
    )


def cli(folder, previous, current):
    old = OLD / folder.name
    win = folder.name == "windows"
    report = read(folder / "consola.json")
    past = read(old / "consola.json")
    assert report["nef"] == past["nef"] and report["clippy"] and len(report["nef"]) == 1
    assert set(report["normal"]) == set(past["normal"]) | {
        "standard::tests::relocatable_profiles_respect_overrides_and_absolute_paths"
    }
    assert len(report["normal"]) == (89 if win else 90)
    for name, count in [("arguments", 1492), ("processes", 32)]:
        data = read(folder / (name + ".json"))
        assert data["cli_sha256"] == current["cli"]
        rows = data["tests"]
        assert len(rows) == count
        if name == "processes":
            rows = rows.values()
        else:
            assert len({(r["columns"], *r["args"]) for r in rows}) == count
        assert all(
            r["rust"] == r["python"] and r["rust"]["exit"] in (0, 2) for r in rows
        )
    evidence = read(folder / "pruebas.json")
    baseline = read(old / "pruebas.json")
    assert evidence["before"] == previous["cli"] and evidence["cli"] == current["cli"]
    assert evidence["plan"] == baseline["plan"] and len(evidence["cases"]) == 79
    changed = set()
    unstable = {"check-c2pa-repetida", "check-c2pa-espacio"} | (
        {"meta-espacio", "meta-igual"} if win else set()
    )
    for k, row in evidence["cases"].items():
        a, b, c = [row[i] for i in ["python", "before", "rust"]]
        assert c["status"] == b["status"] == baseline["cases"][k]["rust"][
            "status"
        ] and c["status"] in (0, 2)
        if b != c:
            assert k in unstable
        if a != c:
            changed.add(k)
        if evidence["plan"][k].get("protect") or k == "no-finito":
            assert c["status"] == 2 and not c["changes"] and not c["outputs"]
        if k == "mtf-temporal":
            assert c["changes"] == {"antes.npz": a["changes"]["antes.npz"]}
        if k == "mtf-directorio":
            assert not c["outputs"]
    assert changed == {
        k for k, r in baseline["cases"].items() if r["python"] != r["rust"]
    }
    evidencia.verify_regions(evidence["cases"])
    evidencia.repetitions(folder, current["cli"])
    direct = read(folder / "direct.json")
    assert len(direct) == 91
    differences = set()
    tiffs = 0
    for key, row in direct.items():
        a, c = row["python"], row["rust"]
        assert a["status"] == c["status"] and c["status"] in (0, 2)
        assert a["stderr"] == c["stderr"] and a["changed"] == c["changed"] == []
        assert a["outputs"].keys() == c["outputs"].keys()
        if a != c:
            differences.add(key)
        for name, hash_ in c["outputs"].items():
            if name.lower().endswith((".tiff", ".tif")):
                assert hash_ == a["outputs"][name]
                tiffs += 1
    assert tiffs == 19
    assert differences == {
        "ext-tune",
        "ext-tune-write",
        "ext-check-c2pa",
        "ext-cgats",
    } | ({"ext-meta-signed"} if win else set())
    fields = read(folder / "campos.json")
    prior = read(old / "campos.json")
    if win:
        order = fields.pop("ext-meta-signed/meta.json")
        assert len(order) == 2 and all(
            item.endswith(f"actions[{i}].parameters.<orden>")
            for i, item in enumerate(order)
        )
        prior.pop("ext-meta-signed/meta.json")
    assert fields == prior
    print(
        folder.name,
        "· 1492 argumentos y 32 procesos coinciden. Resultados exactos",
        79 - len(changed),
        "de 79 y",
        91 - len(differences),
        "de 91. TIFF iguales",
        tiffs,
    )
    return len(differences), len(changed)
