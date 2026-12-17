"""Verify the public records for the ProbRAW Windows beta. Never launch an installed program."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
WINDOWS = RUST / "apertura_windows"
RESULTS = WINDOWS / "results/windows"
sys.path.insert(0, str(RUST))
from apertura_windows import comprobar as qa


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(f"No coincide la evidencia de {label}")


def public_path(path):
    # The original identifier 'con' is a reserved device name in Git for Windows.
    return path.with_name("con_ajustes.json") if path.name == "con.json" else path


def verify_records(build):
    inventory = WINDOWS / "SHA256SUMS"
    require(digest(inventory) == build["evidencia"]["sha256"], "apertura")
    rows = qa.manifest(inventory)
    private = {"analisis.html"} | {
        f"results/windows/capturas/{case}-{side}.png"
        for case in qa.SHOTS for side in ("antes", "actual")
    }
    require(len(rows) == 85 and len(private) == 17 and private <= rows.keys(), "inventario")
    for name in rows.keys() - private:
        require(digest(public_path(WINDOWS / name)) == rows[name], name)
    sources = read(WINDOWS / "sources.json")
    # Original documentation and metadata were updated after packaging.
    native = {
        file: checksum for file, checksum in sources.items()
        if file.startswith("rust/") and file.endswith(
            (".rs", ".h", ".inc", ".cpp", ".c", "Cargo.toml", "Cargo.lock")
        )
    }
    require(len(native) == 397, "fuentes nativas registradas")
    for name, checksum in native.items():
        require(digest(RUST.parent / name) == checksum, name)
    print("397 fuentes y ficheros de Cargo. 68 registros públicos de apertura. 17 elementos visuales locales.")


def recordings(build, current):
    for name, count in (("argumentos", 1492), ("procesos", 32)):
        data = build["consola"][name]["registros"]
        require(data["cli_sha256"] == current["cli"], "consola de " + name)
        tests = data["tests"]
        items = tests.values() if isinstance(tests, dict) else tests
        require(len(items) == count and all(t["python"] == t["rust"] for t in items), name)
    tests = read(RESULTS / "escritorio.json")
    require(len(set(tests["normal"])) == 187 and len(set(tests["nef"])) == 2, "escritorio")
    require(set(tests["normal"]).isdisjoint(tests["nef"]) and tests["clippy"], "NEF y Clippy")
    require("Native matches: 40/40 (20 successful, 20 expected errors)"
            in read(RESULTS / "autonomia.json"), "40 casos")
    contrast = read(RESULTS / "contraste.json")
    reports = {}
    for key, counts in (("actual", (15, 112, 60, 2, 20)), ("antes", (15, 112, 60, 2, 20)),
                        ("python", (5, 15, 5, 0, 5))):
        series = reports[key] = {}
        for case, results in contrast[key].items():
            data = series[case] = read(public_path(RESULTS / key / (case + ".json")))
            require(data["cli"] == current["cli"], case)
            if key == "actual":
                require(data["desktop"] == current["desktop"], "interfaz")
            require(data["originals"] == reports["actual"][case]["originals"], case)
            require(data["outputs"].keys() == results.keys(), case)
            for filename, result in results.items():
                output = data["outputs"][filename]
                require(output["verified"] and output["source"] == result["requested"] == result["origin"],
                        case + "/" + filename)
                require(data["originals"][output["source"]] == output["original"], filename)
            for label, saved in data["png"].items():
                require(saved["rgb"] == data["screens"][label + "-srgb.png"]["rgb"], label)
        totals = tuple(sum(len(v.get(k, {})) for v in series.values())
                       for k in ("states", "outputs", "batch", "png"))
        require((len(series), *totals) == counts, key)
    actual, prior = reports["actual"], reports["antes"]
    qa.compare_files(actual, prior, reports["python"], contrast)
    qa.editing(actual, prior, contrast["aritmetica"])
    qa.profiles(actual, prior)
    qa.regression(current)
    qa.queue(current)
    print("Se cotejaron los registros de la beta. No se repitieron las interacciones con el escritorio.")


def verify_install(build, current, directory):
    manifest = RESULTS / "payload.sha256"
    files = qa.manifest(manifest)
    setup = read(HERE / "instalacion.json")
    measured = setup["pruebas"]
    require(qa.manifest(WINDOWS / "paquetes.sha256") == build["paquetes"], "paquetes")
    require(setup["instalador_sha256"] == build["paquetes"][qa.pkg.SETUP], "instalador")
    require(len(files) == measured["checked"] == 695, "inventario instalado")
    require(digest(manifest) == measured["manifest"] == current["manifest"], "manifiesto")
    for name, key in (("probraw.exe", "cli"), ("probraw-ui.exe", "desktop")):
        require(files[name] == measured[key] == current[key] == build["ejecutables"][name], name)
    require(setup["salida"] == 0 and measured["editor"] == current["editor"], "editor instalado")
    require(measured["amaze"] == "ok" and measured["c2pa"], "AMaZE y C2PA")
    if directory is not None:
        root = directory.resolve(strict=True)
        require(digest(root / "SHA256SUMS") == digest(manifest), "manifiesto de la instalación")
        for name, checksum in files.items():
            path = (root / name).resolve(strict=True)
            require(path.is_relative_to(root) and digest(path) == checksum, name)
        print("Verificados en disco los 695 archivos de la instalación y su manifiesto.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instalacion", type=Path, help="Carpeta de la instalación de Windows")
    args = parser.parse_args()
    checks = qa.manifest(HERE / "SHA256SUMS")
    require(set(checks) == {"compilacion.json", "instalacion.json", "repeticion.json"}, "registros")
    for name, checksum in checks.items():
        require(digest(HERE / name) == checksum, name)
    build = read(HERE / "compilacion.json")
    verify_records(build)
    rerun = read(HERE / "repeticion.json")
    require(rerun["controles"] == read(RESULTS / "autonomia.json"), "repetición desde Git")
    require(rerun["pruebas"] == {"normal": 187, "nef": 2}, "pruebas repetidas")
    require(rerun["formato"] and rerun["clippy"], "formato y Clippy")
    require(build["controles"]["estricto"] == 1, "estado de equivalencia")
    current = read(RESULTS / "packages.json")["zip"]["run"]
    recordings(build, current)
    verify_install(build, current, args.instalacion)
    print("Registros coherentes. La equivalencia estricta sigue pendiente.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    main()
