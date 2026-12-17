"""Assert both selection orders, the strict file comparison and the independent control."""

import hashlib
import json


def load(root, key):
    return json.loads((root / (key + ".json")).read_bytes())


RAW = "01_Muestra.dng"
BLUE = "02_Azul.TIF"
FIRST = "01_Muestra_v002.tiff"
SECOND = "02_Azul.tiff"
TILES = [RAW, "01_Muestra.png", BLUE, "03_dañada.JPG"]
DURATION = {"grupo", "revelada", "cola"}


def check_trial(d, reverse, cli, probe, *, long_path=False, missing_time=False):
    assert d["cli"] == cli and d["probe"] == probe and d["reverse"] == reverse
    p, r, c = (d[k] for k in ("python", "rust", "control"))
    assert p["originals"] == r["originals"] == c["originals"]
    assert len(p["originals"]) == 6
    assert p["states"] == r["states"] == c["states"]
    states = p["states"]
    assert len(states) == (15 if reverse else 13)
    assert (
        states.keys()
        == d["screens"].keys()
        == d["aligned"].keys()
        == d["elapsed"].keys()
    )
    source = states["abierta"]["folder"]
    assert source.replace("\\", "/") == "$ROOT/Ensayo/01_ORG"
    pending = states["abierta"]["session"]
    assert len(pending) == 2
    for entry, name in zip(pending, [BLUE, RAW], strict=True):
        assert entry["status"] == "pending" and entry["development_profile_id"] == "B"
        assert entry["source"].endswith(name) and not entry["output_tiff"]
    for key, state in states.items():
        assert state["active"] == (2 if key == "cola" else 1)
        assert state["count"] == "2" and state["session"] == pending
        assert state["queue"] == states["abierta"]["queue"]
        assert state["input"] == source and state["target"].endswith("02_DRV")
        folder, files = "01_ORG", TILES
        if key in ("vacia", "sinseleccion"):
            folder, files = "vacia", []
        elif key in ("subcarpeta", "retirada", "repuesta"):
            folder, files = "01_ORG/otras", [] if key == "retirada" else ["04.png"]
        assert state["folder"].replace("\\", "/") == "$ROOT/Ensayo/" + folder
        assert state["files"] == files
        assert state["prompts"] == (
            [["Info", "Selecciona uno o más archivos para el lote."]]
            if key == "sinseleccion"
            else []
        )
        if key in ("abierta", "unidades", "reabierta"):
            assert state["group"] == [RAW] and state["row"] == 0
            assert state["current"] == state["selected"] and state["current"].endswith(
                RAW
            )
        elif key in DURATION:
            assert state["group"] == ([BLUE, RAW] if reverse else [RAW, BLUE])
            assert state["row"] == (0 if reverse else 2)
            assert state["current"] == state["selected"] and state["current"].endswith(
                state["group"][-1]
            )
        else:
            assert (
                state["group"] == [] and state["row"] == -1 and state["current"] == ""
            )
            assert state["selected"] == "Sin archivo seleccionado"
        if key not in ("revelada", "cola"):
            assert not state["report"]
    assert states["reabierta"]["status"] == "Vista previa en caché: " + RAW
    if reverse:
        assert (
            states["retirada"]["status"]
            == "Archivo no encontrado, miniatura retirada: 04.png"
        )
    report = states["revelada"]["report"]
    assert report == states["cola"]["report"]
    assert report["input_files"] == 2 and not report["errors"]
    assert report["development_profile"]["id"] == ("B" if reverse else "")
    assert report["development_profile"]["name"] == (
        "Ajuste B" if reverse else "Ajustes actuales"
    )
    assert [
        o["output"].replace("\\", "/").split("/")[-1] for o in report["outputs"]
    ] == [FIRST, SECOND]
    assert p["results"] == r["results"] == c["results"]
    assert set(r["results"]) == {FIRST, SECOND}
    assert [r["results"][n]["shape"] for n in (FIRST, SECOND)] == [
        [480, 720, 3],
        [102, 138, 3],
    ]
    assert p["mtf"] == r["mtf"] == c["mtf"] == {"value": 17}
    assert r["files"] == c["files"] and len(r["files"]) == len(p["files"]) == 6
    assert (
        p["files"]["02_DRV/01_Muestra.tiff"]
        == r["files"]["02_DRV/01_Muestra.tiff"]
        == hashlib.sha256(b"preserve").hexdigest()
    )
    for name in (FIRST, SECOND):
        item = r["results"][name]
        assert (
            item["verified"]
            and item["tiff"]
            == r["files"]["02_DRV/" + name]
            == p["files"]["02_DRV/" + name]
        )
        assert len(bytes.fromhex(item["icc"])) == 32
    assert (
        set(d["direct"])
        == set(d["same_times"])
        == {
            FIRST + ".probraw.proof.json",
            SECOND + ".probraw.proof.json",
            RAW + ".probraw.json",
        }
    )
    different = 0
    for name, changes in d["direct"].items():
        assert d["same_times"][name] == []
        allowed = (
            {
                ".generated_at_utc",
                ".signature.signed_payload_sha256",
                ".signature.value",
            }
            if name.endswith(".proof.json")
            else {".outputs[0].rendered_at", ".updated_at"}
        )
        assert set(changes) <= allowed
        path = ("02_DRV/" if name.endswith(".proof.json") else "01_ORG/") + name
        assert (p["files"][path] != r["files"][path]) == bool(changes)
        different += int(bool(changes))
    for key, item in d["screens"].items():
        aligned = d["aligned"][key]
        assert item["dimensions"] == aligned["dimensions"] == [[1440, 900]] * 2
        assert aligned["rust"] == item["rust"]
        times = d["elapsed"][key]
        if long_path and key in {"subcarpeta", "retirada", "repuesta"} | DURATION:
            # Preserve the measured Windows discrepancies in the strict total.
            # The full-window result is checked again by the PNG comparator.
            assert item["pixels"] == aligned["pixels"] > 0
            assert item["bounds"] == aligned["bounds"]
            assert aligned["rgb"][0] != aligned["rgb"][1]
            if key in DURATION:
                assert times["python"] == times["control"] == "Ultimo ajuste: -- ms"
                assert times["rust"].split()[-2].isdecimal()
                assert item["bounds"][:2] == [1221, 881]
                assert item["bounds"][2] in (1398, 1399) and item["bounds"][3] == 898
            else:
                assert len(set(times.values())) == 1
                assert (
                    len(states[key]["folder"].split("Ensayo")[-1])
                    == len("01_ORG/otras") + 1
                )
                assert item["bounds"] == [52, 272, 276, 375]
            different += 1
            continue
        assert aligned["pixels"] == 0 and aligned["bounds"] is None
        assert aligned["rgb"][0] == aligned["rgb"][1]
        assert times["control"] == times["rust"]
        if item["pixels"]:
            assert key in DURATION and times["python"] != times["rust"]
            if missing_time:
                assert times["python"] == "Ultimo ajuste: -- ms"
                assert times["rust"].split()[-2].isdecimal()
                assert item["bounds"] == [1221, 881, 1398, 898]
            else:
                assert all(t.split()[-2].isdecimal() for t in times.values())
            x, y, w, h = item["bounds"]
            assert 1170 <= x < w <= 1440 and 862 <= y < h <= 900
            different += 1
        else:
            assert times["python"] == times["rust"]
    return different


def check(folder, cli):
    probe = load(folder, "acciones")["probe"]
    earlier = load(folder, "carpetas_inicio")
    previous = load(folder, "edicion_camara")
    assert earlier["cli"] == previous["cli"]
    assert earlier["probe"] != probe and earlier["settling"]["probe"] != probe
    assert all(earlier["screens"][k]["pixels"] for k in ("grupo", "revelada", "cola"))
    assert earlier["profile"] == ["", "B"] and not any(earlier["tiff_equal"])
    assert earlier["selection"] == [[RAW, BLUE], [RAW]]
    assert earlier["settling"]["retorno"]["pixels"] > 0
    count = 0
    for reverse, key in [(False, "carpetas"), (True, "carpetas_inversa")]:
        d = load(folder, key)
        count += check_trial(d, reverse, cli, probe)
    print(
        f"{folder.name} · Carpetas y selección. 28 estados idénticos, 4 TIFF y 2 informes de lote exactos. {count} diferencias directas entre documentos y capturas. Repetición con tiempos comunes exacta."
    )
    if folder.name == "windows":
        for reverse, key in [
            (False, "carpetas_larga"),
            (True, "carpetas_larga_inversa"),
        ]:
            d = load(folder, key)
            count += check_trial(d, reverse, cli, probe, long_path=True)
            assert sum(bool(row["pixels"]) for row in d["aligned"].values()) == (
                6 if reverse else 4
            )
        print(
            "Windows · Ruta larga. 28 estados idénticos y 4 TIFF exactos. Se conservan 4 diferencias de altura y 6 del tiempo sin indicar en la referencia."
        )
    return count
