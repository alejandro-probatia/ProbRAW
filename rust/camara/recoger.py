"""Fingerprint the original ICC traces before removing the private work tree."""

import hashlib
import json

from PIL import Image, ImageChops

RAW = "01_Muestra.dng.probraw.json"
SESSION = "session.json"
TIFF = "01_Muestra_v002.tiff"
PROOF = TIFF + ".probraw.proof.json"
CAMERA = "00_configuraciones/profiles/Cámara de ensayo.icc"
MODES = ("vinculado", "manual", "activar", "vincular", "generico")
ICC = "icc-cámara-de-ensayo-93f8fb0a1299"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def changes(left, right, path=""):
    if type(left) is not type(right):
        yield path
    elif isinstance(left, dict):
        for key in sorted(left.keys() | right.keys()):
            field = f"{path}.{key}"
            if key not in left or key not in right:
                yield field
            else:
                yield from changes(left[key], right[key], field)
    elif isinstance(left, list):
        if len(left) != len(right):
            yield f"{path}.length"
        for index, (a, b) in enumerate(zip(left, right)):
            yield from changes(a, b, f"{path}[{index}]")
    elif left != right:
        yield path


def images(out, name, reference="python"):
    item = {}
    files = [out / f"{side}-{name}.png" for side in (reference, "rust")]
    with Image.open(files[0]) as p, Image.open(files[1]) as r:
        assert p.size == r.size
        left, right = p.convert("RGB"), r.convert("RGB")
        delta = ImageChops.difference(left, right)
        red, green, blue = delta.split()
        mask = ImageChops.lighter(red, ImageChops.lighter(green, blue))
        item.update(
            python=digest(files[0].read_bytes()),
            rust=digest(files[1].read_bytes()),
            dimensions=[list(p.size), list(r.size)],
            pixels=sum(mask.histogram()[1:]),
            bounds=mask.getbbox(),
            rgb=[digest(obj.tobytes()) for obj in (left, right)],
        )
    return item


def document(out, label, name):
    docs = {}
    copies = {}
    for branch in ("python", "rust", "control/python"):
        data = (out / f"{branch}-{label}-{name}").read_bytes()
        doc = json.loads(data)
        key = branch.split("/")[0]
        copies[key] = doc
        if name == SESSION:
            state = doc["state"]
            values = {
                "icc": state["active_icc_profile_id"],
                "development": state["active_development_profile_id"],
                "apply": state["preview_apply_profile"],
                "profiles": len(state["icc_profiles"]),
            }
        else:
            state = doc
            values = {
                "icc": doc["adjustment_profiles"].get("icc", {}).get("id", ""),
                "development": doc["development_profile"]["id"],
                "role": doc["color_management"].get("icc_profile_role", ""),
                "geometry": doc["render_adjustments"].get("geometry"),
            }
        docs[key] = dict(
            sha256=digest(data),
            output=state["recipe"]["output_space"],
            wb=state["recipe"]["white_balance_mode"],
            **values,
        )
    for key, desc in (("python", "direct"), ("control", "same_times")):
        docs[desc] = list(changes(copies[key], copies["rust"]))
    return docs


def collect(out):
    data = (out / "report.json").read_bytes()
    report = json.loads(data)
    views = {}
    aligned = {}
    elapsed = {}
    stages = {}
    buffers = {}
    py = report["python"]["states"]
    native = report["rust"]["states"]
    assert py.keys() == native.keys() == report["screens"].keys()
    for label, item in py.items():
        # Qt has a single JSON number type in the probe. For persisted
        # files, including 90.0 degree rotations, compare the bytes above.
        views[label] = {
            "equal": item == native[label],
            "delta": list(changes(item, native[label])),
        }
        for key, peer in (("python", item), ("rust", native[label])):
            views[label][key] = {
                field: peer[field]
                for field in (
                    "options",
                    "selected",
                    "generic",
                    "existing",
                    "standard",
                    "combo",
                    "report_hash",
                    "active",
                    "count",
                )
                if field in peer
            }
        aligned[label] = images(out, label, "control/python")
        if "options" not in item:
            continue
        elapsed[label] = {
            branch.split("/")[0]: (out / f"{branch}-{label}-elapsed.txt").read_text(
                encoding="utf-8"
            )
            for branch in ("python", "rust", "control/python")
        }
        stages[label] = {name: document(out, label, name) for name in (SESSION, RAW)}
        for part in ("screen", "srgb"):
            name = label + "-" + part
            buffers[name] = images(out, name)
    result = {
        field: report[field]
        for field in ("screens", "direct", "same_times", "cli", "probe")
    }
    for branch in ("python", "rust", "control"):
        result[branch] = {
            key: report[branch][key]
            for key in (
                "profile",
                "mtf",
                "results",
                "files",
                "originals",
                "issued",
                "rendered",
            )
        }
    result.update(
        elapsed=elapsed,
        aligned=aligned,
        report_sha256=digest(data),
        views=views,
        stages=stages,
        buffers=buffers,
    )
    return result


def write(out):
    record = collect(out)
    with (out / "icc.json").open("x", encoding="utf-8", newline="\n") as dest:
        json.dump(record, dest, ensure_ascii=False, indent=2)
        dest.write("\n")
    for title, groups in (("views", record["screens"]), ("RGB", record["buffers"])):
        print(title, [(k, v["pixels"]) for k, v in groups.items() if v["pixels"]])
    for name in ("direct", "same_times"):
        print(
            name,
            {
                phase: {doc: item[name] for doc, item in files.items() if item[name]}
                for phase, files in record["stages"].items()
            },
        )
    return record
