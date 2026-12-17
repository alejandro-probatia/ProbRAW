"""Offline inspection of the selected macOS inputs. Never load a target binary."""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from mac_deps import RAW_PATH, fetch, validated_raw, require, digest

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST))
from native_libraries import mac_libraries


def symbols(prefix):
    pattern = re.compile(r'b"(' + prefix + r'\w+)\\0"')
    keys = {
        s
        for source in ("app/src", "c2pa-io/src")
        for p in (RUST / source).rglob("*.rs")
        for s in pattern.findall(p.read_text(encoding="utf-8"))
    }
    # These three entry points are used only on Windows or by SDK 0.80.
    return keys - {"libraw_open_wfile", "c2pa_string_free", "c2pa_manifest_bytes_free"}


def tool(*command):
    return subprocess.check_output(command, text=True)


def inspect(path, arch, role, root):
    llvm = shutil.which("llvm-objdump")
    if llvm:
        listing = tool(llvm, "--macho", "--dylibs-used", str(path))
    else:
        listing = tool("otool", "-L", str(path))
    # The first dylib line describes LC_ID_DYLIB of the library itself.
    rows = listing.splitlines()
    require(len(rows) >= 2 and path.name in rows[0], path)
    deps = []
    for line in rows[2:]:
        dep = line.strip().split(" (compatibility version")[0]
        if dep.startswith(("/usr/lib/", "/System/Library/")):
            continue
        require(dep.startswith("@loader_path/"), f"Dependencia sin resolver {dep}")
        local = (path.parent / dep.removeprefix("@loader_path/")).resolve()
        require(local.is_relative_to(root) and local.is_file(), dep)
        deps.append(local.relative_to(root).as_posix())
    with path.open("rb") as f:
        header = f.read(8)
        # Some Fortran dependencies use a fat container even for one slice.
        if header[:4] == bytes.fromhex("cafebabe"):
            require(
                int.from_bytes(header[4:], "big") == 1,
                "Se esperaba una sola arquitectura",
            )
            table = f.read(20)
            f.seek(int.from_bytes(table[8:12], "big"))
            header = f.read(8)
            require(table[:4] == header[4:][::-1], path)
    require(
        header[:4] == bytes.fromhex("cffaedfe"),
        f"Se necesita una biblioteca Mach-O de 64 bits {path.name}",
    )
    require(
        int.from_bytes(header[4:], "little")
        == {"x86_64": 0x1000007, "arm64": 0x100000C}[arch],
        path,
    )
    result = dict(kind=role, sha256=digest(path), dependencies=deps)
    if role != "dependency":
        expected = symbols({"raw": "libraw_", "blas": "scipy_", "c2pa": "c2pa_"}[role])
        require(expected, "Sin símbolos declarados")
        nm = shutil.which("llvm-nm")
        output = (
            tool(nm, "-g", "--defined-only", path) if nm else tool("nm", "-gU", path)
        )
        available = {
            line.split()[-1].removeprefix("_")
            for line in output.splitlines()
            if line.strip()
        }
        require(
            not expected - available,
            f"Símbolos ausentes {sorted(expected - available)}",
        )
        result["symbols"] = sorted(expected)
    return result


def audit(deps, inputs, arch):
    folder = inputs / ("macos-" + arch)
    wheels = fetch(folder, arch, True)
    result = dict(files={f.name: digest(f) for f in wheels}, libraries={})
    if arch == "x86_64":
        receipt = folder / "intel-abi.json"
        if receipt.is_file():
            name = json.loads(receipt.read_bytes())["wheel"]
            require(Path(name).name == name and name.startswith("rawpy-0.28.0-"), name)
            wheels.append(folder / name)
    with tempfile.TemporaryDirectory() as temp:
        target = Path(temp).resolve()
        for wheel in wheels:
            if wheel.suffix != ".whl":
                continue
            with zipfile.ZipFile(wheel) as z:
                for file in z.namelist():
                    if file.endswith(".dylib"):
                        require(
                            not file.startswith("/") and ".." not in Path(file).parts,
                            file,
                        )
                        z.extract(file, target)
        raw = target / RAW_PATH
        if raw.is_file():
            validated_raw(raw, deps, arch, "0.28.0", (0, 22, 2))
            libs = list(mac_libraries(raw.parent, target / "numpy"))
            result["raw"] = "inspected"
        else:
            require(arch == "x86_64", "Falta LibRaw")
            libs = [
                (
                    "blas"
                    if p.name.startswith("libscipy_openblas64_")
                    else "dependency",
                    p,
                    p.relative_to(target).as_posix(),
                )
                for p in sorted((target / "numpy/.dylibs").glob("*.dylib"))
            ]
            result["raw"] = "source_only"
        libs.append(
            ("c2pa", target / "c2pa/libs/libc2pa_c.dylib", "c2pa/libc2pa_c.dylib")
        )
        stage = target / "distribution"
        for role, src, name in libs:
            dest = stage / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        for role, src, name in libs:
            result["libraries"][name] = inspect(stage / name, arch, role, stage)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deps", type=Path)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--arch", choices=("arm64", "x86_64"), nargs="+", default=["arm64", "x86_64"]
    )
    args = parser.parse_args()
    report = {}
    for arch in args.arch:
        data = audit(args.deps, args.inputs, arch)
        report[arch] = data
        print(
            arch,
            data["raw"],
            len(data["libraries"]),
            {
                r["kind"]: len(r["symbols"])
                for r in data["libraries"].values()
                if "symbols" in r
            },
        )
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
