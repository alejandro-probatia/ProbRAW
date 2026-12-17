"""Contrasta teclado, persistencia y sustitución del original por contenido diferente."""

import hashlib
import json


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


ACTIONS = [
    "cancel-end",
    "end",
    "home",
    "down",
    "end-up",
    "home-down",
    "end-down",
    "cancel-home",
    "home-up",
]
BASE = ["dcb", "dht", "ahd", "aahd", "vng", "ppg", "linear", "amaze"]
EXTENDED = ["modified_ahd", "afd", "vcd", "vcd_modified_ahd", "lmmse"]
WRONG_ORIGINAL = "La mochila pertenece a otro original. Revise la huella SHA-256."
ORIGINAL = "2f828c47fde9179d8d02dc3bb8cc5146707e0d15144a3c25e150428d0a137546"
REPLACEMENT = "e2fca4870d90b19f4ee063ad0156e6e1e7eb9b4c214f71f88793cbb4b4235b53"


def keyboard(data, win, beta, fixed):
    methods = BASE + (EXTENDED if win and not beta else [])
    assert data["methods"] == [[key, win or key != "amaze"] for key in methods]
    enabled = [key for key, available in data["methods"] if available]
    last, previous = enabled[-1], enabled[-2]
    assert data["closed"] == [last, "dcb"]
    # En la beta y la versión anterior de Ubuntu, Fin dejaba el foco donde estaba.
    end, up, down = (last, previous, last) if win or fixed else ("dcb", "dcb", "ahd")
    highlighted = [end, end, "dcb", "dht", up, "dht", down, "dcb", "dcb"]
    assert len(data["actions"]) == len(ACTIONS)
    start = "dcb"
    for action, focus, record in zip(
        ACTIONS, highlighted, data["actions"], strict=True
    ):
        selected = start if action.startswith("cancel-") else focus
        assert record == [action, start, start, focus, selected, selected, False]
        start = selected


def annotations(data, fixed):
    assert (
        data["annotations"].keys()
        == data["beta_writers"].keys()
        == {"MTF", "Color", "Conjunto"}
    )
    for name, row in data["annotations"].items():
        mtf, count = name != "Color", int(name != "MTF")
        assert row["source"] == (ORIGINAL if fixed else None)
        assert row["replacement"] == REPLACEMENT != ORIGINAL
        assert len(bytes.fromhex(row["hash"])) == 32
        assert row["pitch"] == (4.1 if mtf else None)
        assert row["samples"] == [["ok", 63, 42, 25]] * count
        assert row["originals"] == {
            "measurement": mtf,
            "open": True,
            "read": True,
            "samples": count,
            "stored": mtf,
        }
        rejected = {
            "open": False,
            "read": False,
            "reason": WRONG_ORIGINAL,
            "error": WRONG_ORIGINAL,
        }
        assert row["copies"] == (rejected if fixed else row["originals"])
        assert data["beta_writers"][name] == {
            "source": None,
            "replacement": REPLACEMENT,
            "same_data": True,
        }


def screenshots(folder, record):
    assert record and record == {p.name: digest(p) for p in folder.glob("*.png")}


def x11(folder, previous, current, payload):
    raw = read(folder / "raw/x11.json")
    assert raw["desktop"] == current["desktop"]
    assert raw["icc"] == payload["tools/argyll/ref/ProPhoto.icm"]
    assert raw["path"] == ["Prueba-RAW.yml", "sin dato"] and raw["reopened"] == "5"
    assert raw["steps"] == [
        {
            "demosaic_algorithm": mode,
            "demosaic_edge_quality": value,
            "false_color_suppression_steps": 0,
        }
        for mode, value in [("linear", 0), ("linear", 5), ("dcb", 5), ("dcb", 0)]
    ]
    assert len(raw["frames"]) == 9
    screenshots(folder / "raw", raw["frames"])
    for fixed, package in [(False, previous), (True, current)]:
        where = folder / ("teclas" if fixed else "teclasAntes")
        keyboard = read(where / "lista.json")
        assert keyboard["desktop"] == package["desktop"]
        assert keyboard["original"] == raw["original"] and keyboard["icc"] == raw["icc"]
        assert len(keyboard["screens"]) == 8
        screenshots(where, keyboard["screens"])
        end, up, down = ("linear", "ppg", "linear") if fixed else ("dht", "dcb", "ahd")
        assert keyboard["keys"] == [
            ["abajo", "dht", False],
            ["fin-esc", "dht", True],
            ["fin", end, not fixed],
            ["inicio", "dcb", False],
            ["fin-arriba", up, not fixed],
            ["inicio-abajo", "dht", False],
            ["fin-abajo", down, False],
            ["inicio-esc", down, True],
            ["inicio-arriba", "dcb", False],
        ]
        where = folder / ("x11" if fixed else "mtfAntes")
        trace = read(where / "x11.json")
        assert read(where / "huella.json") == {
            "original": trace["original"],
            "recorded": trace["original"] if fixed else None,
            "sidecar": trace["sidecar"][-1],
            "desktop": package["desktop"],
        }


def verify(folder, previous, current, payload):
    win = folder.name == "windows"
    beta, old, now = (
        read(folder / (file + ".json")) for file in ("beta", "anterior", "actual")
    )
    assert beta["original"] == old["original"] == now["original"] == ORIGINAL
    keyboard(beta, win, True, False)
    for fixed, package, data in [(False, previous, old), (True, current, now)]:
        assert data["desktop"] == package["desktop"] and data["cli"] == package["cli"]
        assert (
            len(bytes.fromhex(data["probe"])) == 32 and data["probe"] != data["desktop"]
        )
        keyboard(data, win, False, fixed)
        annotations(data, fixed)
    assert now["probe"] != old["probe"]
    assert (old["actions"] == now["actions"]) == win
    if not win:
        assert old["actions"] == beta["actions"]
        x11(folder, previous, current, payload)
    print(
        folder.name,
        "· 9 secuencias con lista abierta y 2 con lista cerrada. Original recuperado 3/3, sustitución rechazada 3/3.",
    )
    return sum(
        record["source"] != now["beta_writers"][name]["source"]
        for name, record in now["annotations"].items()
    ) + int(not win and beta["actions"] != now["actions"])


def content(folder):
    report = read(folder / "contenido.json")
    assert report.keys() == {"windows", "linux", "cross"}

    def hashes(platform, revision):
        return {
            k: v["hash"]
            for k, v in read(folder / platform / (revision + ".json"))[
                "annotations"
            ].items()
        }

    numerical = {
        "mtf_analysis.curves.mtf[].modulation": 43,
        "mtf_analysis.curves.mtf_extended[].modulation": 98,
    }
    for name in (
        "energy",
        "energy_ratio",
        "mean_modulation",
        "peak_modulation",
        "rms_modulation",
    ):
        numerical["mtf_analysis.summary.post_nyquist." + name] = 1
    for platform, pairs in report.items():
        cross = platform == "cross"
        left = hashes("windows", "actual") if cross else hashes(platform, "anterior")
        right = hashes("linux" if cross else platform, "actual")
        assert pairs.keys() == left.keys() == right.keys()
        for case, record in pairs.items():
            assert record["hashes"] == [left[case], right[case]]
            assert left[case] != right[case] and not record["same_bytes"]
            fields = {"source.mtime_ns", "source.path"}
            if not cross:
                fields |= {"created_at", "updated_at", "source.sha256"}
            if case != "Color":
                fields.add("mtf_analysis.summary.source")
                if not cross:
                    fields.add("mtf_analysis.summary.measured_at")
            if case != "MTF":
                fields |= {
                    "color_samples.source_key",
                    "color_samples.source_path",
                    "color_samples.samples[].source_path",
                }
                if cross:
                    fields |= {
                        "color_samples.samples[].source_profile",
                        "color_samples.samples[].monitor_profile",
                    }
            changed = record["differences"]
            expected = {path: {"count": 1} for path in fields}
            if cross and case != "Color":
                for key, count in numerical.items():
                    value = changed[key]["max_abs"]
                    assert 0 < value <= 1.1102230246251565e-16
                    expected[key] = {"count": count, "max_abs": value}
                assert (
                    max(changed[k]["max_abs"] for k in numerical)
                    == 1.1102230246251565e-16
                )
            assert changed == expected
    print(
        "Mochilas. Mediciones intactas en la misma plataforma. Entre sistemas difieren 43 valores de la curva MTF, 98 de la extendida y cinco del resumen."
    )
    return sum(numerical.values())
