"""Offline 1:1 viewer, with measured complete windows. No masks or threshold."""

from pathlib import Path
import base64, json, hashlib, sys
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
SIZES = ("1800x1020", "1440x900", "1366x768")
VIEWS = ("0", "1", "2", "3", "5", "6", "7")
LAB = ("ab", "curve", "empty", "table", "cards")


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def capture(folder, label, expected):
    files = [folder / f"{p}{label}.png" for p in ("python", "native")]
    with Image.open(files[0]) as left, Image.open(files[1]) as right:
        assert left.size == right.size
        pixels = left.width * left.height
        r, g, b = ImageChops.difference(
            left.convert("RGB"), right.convert("RGB")
        ).split()
        delta = ImageChops.lighter(ImageChops.lighter(r, g), b)
        count = pixels - delta.histogram()[0]
        record = {"size": list(left.size), "pixels": pixels, "different_pixels": count}
    assert (
        expected.get("different_pixels", expected.get("changed")) == count
        and expected["pixels"] == pixels
    )
    if "size" in expected:
        assert expected["size"] == record["size"]
    full = {}
    for k, path in zip(("python", "rust"), files, strict=True):
        content = path.read_bytes()
        record[k + "_sha256"] = sha(content)
        full[k] = "data:image/png;base64," + base64.b64encode(content).decode()
    return record, {**record, **full}


def bundle(results, dest, paths):
    sessions = []
    for n, name in enumerate(("windows", "linux", "sharedqt")):
        folder = results / name
        folder.mkdir(exist_ok=True, parents=True)
        layout, lab = paths[n * 2 : n * 2 + 2]
        reports = {}
        pairs = {}
        for size in SIZES:
            record = json.loads((layout / size / "comparison.json").read_bytes())
            assert not record["differences"] and record["native"] == record["python"]
            assert len(record["native"]) == 25
            assert not any(v["different"] for v in record["rgb"].values())
            lab_record = json.loads((lab / size / "lab.json").read_bytes())
            assert (
                lab_record["actions"]
                and lab_record["decode"]
                and lab_record["after_reference_refresh"]
            )
            for key in VIEWS:
                record["windows"][key], pairs[f"{size}-{key}"] = capture(
                    layout / size, key, record["windows"][key]
                )
            for key in LAB:
                record["windows"][key], pairs[f"{size}-{key}"] = capture(
                    lab / size, "samples_" + key, lab_record["visual"][key]
                )
            record["lab"] = lab_record
            reports[size] = record
            print(
                name,
                size,
                [record["windows"][key]["different_pixels"] for key in (*VIEWS, *LAB)],
            )
        (folder / "visual.json").write_text(
            json.dumps(reports, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        sessions.append(pairs)
    html = (HERE.parent / "signing/viewer.html.in").read_text(encoding="utf-8")
    html = html.replace(
        "<option>Windows</option><option>Linux · WSL2</option><option>Linux · Qt compartido</option>",
        "<option>Windows · Qt 6.11.0</option><option>WSL2 · Qt 6.2.4</option><option>WSL2 · Qt 6.11.0</option>",
    )
    selector = '<option value="s">Firma / C2PA</option>'
    assert html.count(selector) == 1
    html = html.replace(
        selector,
        '<option value="ab">Comparación A/B</option><option value="curve">Curva tonal</option><option value="empty">Cuentagotas Lab</option><option value="table">Lab · Tabla</option><option value="cards">Lab · Fichas</option>',
    )
    html = html.replace('  size.disabled=view==="s";', "").replace(
        'view==="s"?"s":', ""
    )
    html = html.replace(
        "Capturas de una sesión de prueba",
        "Pruebas fuera de pantalla · A/B, curva y Lab usan una compilación instrumentada",
    )
    dest.write_text(
        html.replace("__DATA__", json.dumps(sessions)), encoding="utf-8", newline="\n"
    )
    print(dest, sha(dest.read_bytes()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = [Path(v).resolve() for v in sys.argv[1:]]
    if len(args) != 8:
        raise SystemExit(
            "visual.py RESULTADOS HTML WIN WIN_LAB LINUX LINUX_LAB QT_COMUN QT_COMUN_LAB"
        )
    bundle(*args[:2], args[2:])
